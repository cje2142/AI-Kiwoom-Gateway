"""Bounded Production read-only capture for Market Snapshot source validation.

Captures KOSPI and KOSDAQ from:
- ka90005 PROGRAM_FLOW
- ka20001 MARKET_INDEX_BREADTH
- ka10051 MARKET_INVESTOR_FLOW

Safety:
- read-only endpoints only
- execution_enabled=False
- explicit --ack-read-only-production required
- Environment credentials remain the default; Windows Credential Manager is explicit opt-in with no fallback
- Raw payloads stay under runtime_data/ by default
"""

from __future__ import annotations

import argparse
import asyncio
import json
import platform
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.endpoint_registry import get_endpoint
from ai_kiwoom_gateway.collectors.rest.ka10051 import build_ka10051_request
from ai_kiwoom_gateway.collectors.rest.ka20001 import build_ka20001_request
from ai_kiwoom_gateway.collectors.rest.ka90005 import build_ka90005_request
from ai_kiwoom_gateway.errors import EndpointNotAllowedError
from ai_kiwoom_gateway.capture.provider_provenance import (
    ProviderArtifactPolicy,
    ProviderInstallationContext,
    ProviderInstallationReceiptSource,
    ProviderInstallationReceiptTrust,
    ProviderInstallationState,
)
from ai_kiwoom_gateway.capture.provider_provenance import (
    ProviderArtifactPolicy,
    ProviderInstallationContext,
    ProviderInstallationReceiptSource,
    ProviderInstallationReceiptTrust,
    ProviderInstallationState,
)
from ai_kiwoom_gateway.capture.manifest_signing import (
    ManifestSigner,
    ManifestSignerProvider,
    ManifestSignerProviderError,
    ManifestTrustRegistry,
    resolve_manifest_signer,
    sign_writer_manifest,
)
from aws_kms_writer_provider.provider import WriterComposition, create_writer_composition
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport
from ai_kiwoom_gateway.validation.secret_provider_selection import (
    add_secret_provider_argument,
    create_secret_provider,
)

PRODUCTION_BASE_URL = "https://api.kiwoom.com"
TOKEN_PATH = "/oauth2/token"
_ALLOWED = {"ka90005", "ka20001", "ka10051"}
_SEOUL = ZoneInfo("Asia/Seoul")


def validation_resolver(source_endpoint: str, execution_enabled: bool):
    if execution_enabled:
        raise EndpointNotAllowedError("execution must remain disabled")
    if source_endpoint not in _ALLOWED:
        raise EndpointNotAllowedError(f"endpoint not allowed: {source_endpoint}")
    spec = get_endpoint(source_endpoint)
    if not spec.read_only:
        raise EndpointNotAllowedError(f"{source_endpoint} is not read-only")
    if spec.verification != "SPEC_VERIFIED":
        raise EndpointNotAllowedError(
            f"{source_endpoint} must be SPEC_VERIFIED, got {spec.verification}"
        )
    return replace(spec, enabled=True)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--db")
    p.add_argument("--manifest")
    p.add_argument(
        "--writer-code-identity",
        required=True,
        help="Exact immutable Writer source/build identity to bind into the signed manifest.",
    )
    p.add_argument("--ack-read-only-production", action="store_true")
    add_secret_provider_argument(p)
    return p.parse_args()


def _summary(endpoint: str, market: str, payload: dict) -> dict:
    out = {
        "endpoint": endpoint,
        "market": market,
        "return_code": payload.get("return_code"),
        "return_msg": payload.get("return_msg"),
    }
    if endpoint == "ka90005":
        rows = payload.get("prm_trde_trnsn")
        out["row_count"] = len(rows) if isinstance(rows, list) else None
    elif endpoint == "ka20001":
        for key in (
            "cur_prc", "pred_pre_sig", "pred_pre", "flu_rt",
            "trde_frmatn_stk_num", "upl", "rising", "stdns", "fall", "lst",
        ):
            out[key] = payload.get(key)
    elif endpoint == "ka10051":
        rows = payload.get("inds_netprps")
        out["row_count"] = len(rows) if isinstance(rows, list) else None
        if isinstance(rows, list):
            aggregate_code = "001" if market == "KOSPI" else "101"
            aggregate = [
                row for row in rows
                if isinstance(row, dict) and str(row.get("inds_cd")) == aggregate_code
            ]
            if len(aggregate) == 1:
                row = aggregate[0]
                out["aggregate_code"] = row.get("inds_cd")
                out["aggregate_name"] = row.get("inds_nm")
                out["aggregate_flow_native"] = {
                    "foreign": row.get("frgnr_netprps"),
                    "institution": row.get("orgn_netprps"),
                    "individual": row.get("ind_netprps"),
                }
    return out


async def run(
    args: argparse.Namespace,
    *,
    manifest_signer_provider: ManifestSignerProvider | None = None,
    manifest_trust_registry: ManifestTrustRegistry | None = None,
) -> int:
    if not args.ack_read_only_production:
        raise SystemExit(
            "production validation requires --ack-read-only-production"
        )
    if not isinstance(args.writer_code_identity, str) or not args.writer_code_identity.strip():
        raise SystemExit("an immutable Writer code identity is required; fail closed")
    try:
        if manifest_trust_registry is None:
            raise ManifestSignerProviderError("independent Writer Manifest trust registry is required")
        manifest_signer: ManifestSigner = resolve_manifest_signer(
            manifest_signer_provider,
            trust_registry=manifest_trust_registry,
        )
    except ManifestSignerProviderError as exc:
        raise SystemExit(str(exc)) from exc

    # Constructing the provider does not retrieve credentials. Actual credential
    # reads occur only when the issuer requests app key/secret after explicit ack.
    secrets = create_secret_provider(args.secret_provider)

    if args.db and args.manifest:
        db_path = Path(args.db)
        manifest_path = Path(args.manifest)
    else:
        now = datetime.now(timezone.utc)
        stamp = now.strftime("%Y%m%dT%H%M%SZ")
        run_dir = Path("runtime_data") / "validation" / f"market_snapshot_production_{stamp}"
        run_dir.mkdir(parents=True, exist_ok=True)
        db_path = Path(args.db) if args.db else run_dir / "raw.sqlite3"
        manifest_path = Path(args.manifest) if args.manifest else run_dir / "manifest.json"
    date_kst = datetime.now(_SEOUL).strftime("%Y%m%d")

    transport = HttpxRestTransport()
    store = SQLiteStore.open(db_path)
    database_identity = store.main_database_identity()
    writer: StorageWriter | None = None
    captures: list[dict] = []
    try:
        store.initialize_schema("04_Core/storage/schema_v0.1.sql")
        session_id = f"market-snapshot-production-{uuid4()}"
        store.create_session(
            session_id=session_id,
            gateway_version="0.1.0",
            gateway_commit=None,
            config_hash="market-snapshot-production-validation-v0.1",
            host_instance_id=platform.node() or "unknown-host",
        )
        issuer = KiwoomTokenIssuer(
            base_url=PRODUCTION_BASE_URL,
            token_path=TOKEN_PATH,
            transport=transport,
            secrets=secrets,
            timeout_sec=10,
        )
        token_manager = TokenManager(issuer, refresh_safety_margin_sec=300)
        allocator = StoreSequenceAllocator(store.connection, range_size=100)
        writer = StorageWriter(store, allocator)
        await writer.start()
        collector = BaseRestCollector(
            base_url=PRODUCTION_BASE_URL,
            collector_id="market-snapshot-production-readonly-validation",
            session_id=session_id,
            timeout_sec=10,
            token_manager=token_manager,
            transport=transport,
            storage_writer=writer,
            endpoint_resolver=validation_resolver,
            execution_enabled=False,
        )

        requests = []
        for market in ("KOSPI", "KOSDAQ"):
            requests.extend([
                (market, build_ka90005_request(
                    date=date_kst, market=market, stex_tp="1",
                    amt_qty_tp="1", min_tic_tp="1",
                    capture_reason="MARKET_SNAPSHOT_PRODUCTION_VALIDATION",
                )),
                (market, build_ka20001_request(
                    market=market,
                    capture_reason="MARKET_SNAPSHOT_PRODUCTION_VALIDATION",
                )),
                (market, build_ka10051_request(
                    market=market, basis="amount", stex_tp="1",
                    capture_reason="MARKET_SNAPSHOT_PRODUCTION_VALIDATION",
                )),
            ])

        for market, request in requests:
            ack = await collector.collect(request)
            item = {
                "market": market,
                "endpoint": request.source_endpoint,
                "status": ack.status,
                "capture_id": ack.capture_id,
                "store_sequence": ack.store_sequence,
            }
            if ack.status != "PERSISTED":
                item["error_code"] = ack.error_code
                captures.append(item)
                continue
            # Do not read Raw payload content back; the capture acknowledgement
            # and Writer physical identity are recorded in the manifest.
            item["payload_content_readback"] = False
            captures.append(item)
        ok = len(captures) == 6 and all(
            item["status"] == "PERSISTED"
            and item.get("capture_id")
            and item.get("store_sequence") is not None
            for item in captures
        )
        result = {
            "manifest_schema_version": 1,
            "status": (
                "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS"
                if ok else "MARKET_SNAPSHOT_RAW_PERSISTENCE_INCOMPLETE"
            ),
            "environment": "PRODUCTION",
            "read_only": True,
            "execution_enabled": False,
            "session_id": session_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "db_path": database_identity["database_path"],
            "database_identity": database_identity,
            "writer_code_identity": args.writer_code_identity,
            "payload_content_readback": False,
            "capture_date_kst": date_kst,
            "captures": captures,
            "direct_runtime_auto_promotion": False,
        }
        signed_result = sign_writer_manifest(result, manifest_signer)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(signed_result, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        store.finish_session(
            session_id=session_id,
            status="CLOSED",
            notes=(
                "capture completed successfully"
                if ok
                else "capture incomplete; one or more read-only collectors did not persist valid payloads"
            ),
        )
        print(json.dumps({"manifest": str(manifest_path), **signed_result}, ensure_ascii=False, indent=2))
        return 0 if ok else 2
    except BaseException as exc:
        if "session_id" in locals():
            try:
                store.finish_session(
                    session_id=session_id,
                    status="CRASHED",
                    notes=f"{type(exc).__name__}: capture failed before successful completion",
                )
            except Exception:
                pass
        raise
    finally:
        if writer is not None:
            await writer.stop()
        store.close()
        await transport.aclose()


def main(
    *,
    composition: WriterComposition | None = None,
    manifest_trust_registry: ManifestTrustRegistry | None = None,
    provider_artifact_policy: ProviderArtifactPolicy | None = None,
    provider_installation_context: ProviderInstallationContext | None = None,
    provider_installation_receipt_source: ProviderInstallationReceiptSource | None = None,
    provider_installation_receipt_trust: ProviderInstallationReceiptTrust | None = None,
    provider_installation_state: ProviderInstallationState | None = None,
) -> int:
    args = parse_args()
    if not args.ack_read_only_production:
        raise SystemExit("production validation requires --ack-read-only-production")
    try:
        if composition is not None:
            writer_composition = composition
        else:
            if manifest_trust_registry is not None:
                from aws_kms_writer_provider.provider import WriterReceiptVerificationAdapters

                writer_composition = WriterComposition(
                    manifest_signer_provider_factory=None,
                    manifest_trust_registry=manifest_trust_registry,
                    receipt_adapters=WriterReceiptVerificationAdapters(
                        receipt_source=provider_installation_receipt_source,
                        receipt_trust=provider_installation_receipt_trust,
                        installation_state=provider_installation_state,
                    ),
                )
                provider = load_manifest_signer_provider(
                    policy=provider_artifact_policy,
                    installation_context=provider_installation_context,
                    receipt_source=provider_installation_receipt_source,
                    receipt_trust=provider_installation_receipt_trust,
                    installation_state=provider_installation_state,
                )
            else:
                if provider_artifact_policy is None or provider_installation_context is None:
                    raise ManifestSignerProviderError(
                        "deployment Provider policy and installation context are required; fail closed"
                    )
                writer_composition = create_writer_composition()
                provider = writer_composition.load_manifest_signer_provider(
                    policy=provider_artifact_policy,
                    installation_context=provider_installation_context,
                )

        if composition is not None:
            if (
                writer_composition.manifest_trust_registry is None
                or writer_composition.receipt_adapters is None
                or writer_composition.receipt_adapters.receipt_source is None
                or writer_composition.receipt_adapters.receipt_trust is None
                or writer_composition.receipt_adapters.installation_state is None
            ):
                raise ManifestSignerProviderError(
                    "Writer Composition trust and Receipt adapters are incomplete; fail closed"
                )
            if provider_artifact_policy is None or provider_installation_context is None:
                raise ManifestSignerProviderError(
                    "deployment Provider policy and installation context are required; fail closed"
                )
            provider = writer_composition.load_manifest_signer_provider(
                policy=provider_artifact_policy,
                installation_context=provider_installation_context,
            )
    except ManifestSignerProviderError as exc:
        raise SystemExit(str(exc)) from exc
    return asyncio.run(
        run(
            args,
            manifest_signer_provider=provider,
            manifest_trust_registry=writer_composition.manifest_trust_registry,
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
