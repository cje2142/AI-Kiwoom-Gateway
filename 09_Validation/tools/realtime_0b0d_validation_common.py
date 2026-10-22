"""Shared bounded 0B/0D runtime validation implementation."""

from __future__ import annotations

import asyncio
import json
import platform
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
from ai_kiwoom_gateway.config.secrets import EnvironmentSecretProvider
from ai_kiwoom_gateway.storage.realtime_catalog_writer import RealtimeSegmentStorageWriter
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport
from ai_kiwoom_gateway.transport.realtime_websocket import KiwoomRealtimeWebSocketTransport
from ai_kiwoom_gateway.validation.realtime_audit import (
    audit_realtime_records,
    load_segment_records,
    validate_runtime_plan,
)


@dataclass(frozen=True)
class RuntimeEnvironment:
    name: str
    http_base_url: str
    websocket_base_url: str
    app_key_env: str
    app_secret_env: str


DEMO = RuntimeEnvironment(
    name="DEMO",
    http_base_url="https://mockapi.kiwoom.com",
    websocket_base_url="wss://mockapi.kiwoom.com:10000",
    app_key_env="APP_KEY_MOCK",
    app_secret_env="APP_SECRET_MOCK",
)

PRODUCTION = RuntimeEnvironment(
    name="PRODUCTION",
    http_base_url="https://api.kiwoom.com",
    websocket_base_url="wss://api.kiwoom.com:10000",
    app_key_env="KIWOOM_APP_KEY",
    app_secret_env="KIWOOM_APP_SECRET",
)


async def run_bounded_validation(
    *,
    environment: RuntimeEnvironment,
    symbol: str,
    endpoints: tuple[str, ...],
    real_frames: int,
    timeout_sec: float,
    max_runtime_sec: float,
    future_tolerance_sec: float,
    max_age_sec: float,
) -> tuple[int, dict]:
    validate_runtime_plan(
        real_frames=real_frames,
        timeout_sec=timeout_sec,
        max_runtime_sec=max_runtime_sec,
    )
    cleanup_timeout_sec = min(3.0, timeout_sec)
    capture_timeout_sec = max_runtime_sec - cleanup_timeout_sec
    if capture_timeout_sec <= 0:
        raise ValueError("max_runtime_sec must exceed the cleanup timeout")
    if not symbol.strip():
        raise ValueError("symbol is required")
    if not endpoints or any(value not in {"0B", "0D"} for value in endpoints):
        raise ValueError("endpoints must contain only 0B and/or 0D")

    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    session_id = f"realtime-{environment.name.lower()}-{uuid4()}"
    db_path = Path("runtime_data") / "validation" / f"realtime_0b0d_{environment.name.lower()}_{stamp}.sqlite3"
    raw_root = Path("runtime_data") / "raw" / "realtime"
    manifest_path = Path("runtime_data") / "validation" / f"realtime_0b0d_{environment.name.lower()}_{stamp}.json"
    db_path.parent.mkdir(parents=True, exist_ok=True)

    store = SQLiteStore.open(db_path)
    http_transport = HttpxRestTransport()
    runner: RealtimeSubscriptionRunner | None = None
    subscription: RealtimeSubscription | None = None
    segment_writer: RealtimeSegmentStorageWriter | None = None
    run_status = "NOT_STARTED"
    unsubscribe_status = "NOT_ATTEMPTED"
    processed = 0
    runtime_error: str | None = None

    try:
        store.initialize_schema("04_Core/storage/schema_v0.1.sql")
        store.create_session(
            session_id=session_id,
            gateway_version="0.1.0",
            gateway_commit=None,
            config_hash="realtime-0b0d-bounded-validation-v0.1",
            host_instance_id=platform.node() or "unknown-host",
        )
        allocator = StoreSequenceAllocator(store.connection, range_size=1000)
        segment_writer = RealtimeSegmentStorageWriter(
            store=store,
            allocator=allocator,
            root=raw_root,
            max_events=1000,
        )
        collector = BaseRealtimeCollector(
            collector_id=f"kiwoom-realtime-{environment.name.lower()}-validation",
            session_id=session_id,
            storage_submitter=segment_writer.submit,
            execution_enabled=False,
        )

        secrets = EnvironmentSecretProvider(
            app_key_env=environment.app_key_env,
            app_secret_env=environment.app_secret_env,
        )
        issuer = KiwoomTokenIssuer(
            base_url=environment.http_base_url,
            token_path="/oauth2/token",
            transport=http_transport,
            secrets=secrets,
            timeout_sec=timeout_sec,
        )
        token_manager = TokenManager(issuer, refresh_safety_margin_sec=300)

        async def token_provider() -> str:
            token = await token_manager.get_valid_token()
            return token.token

        websocket = KiwoomRealtimeWebSocketTransport(
            base_url=environment.websocket_base_url,
            timeout_sec=timeout_sec,
        )
        runner = RealtimeSubscriptionRunner(
            transport=websocket,
            collector=collector,
            token_provider=token_provider,
            max_reconnect_attempts=0,
        )
        subscription = RealtimeSubscription(
            subscription_id=f"validation-{uuid4()}",
            symbols=(symbol,),
            source_endpoints=endpoints,
        )

        try:
            processed = await asyncio.wait_for(
                runner.run(
                    subscription=subscription,
                    max_frames=real_frames,
                    require_registration_ack=True,
                ),
                timeout=capture_timeout_sec,
            )
            run_status = "BOUNDED_CAPTURE_COMPLETE"
        except TimeoutError:
            run_status = "BOUNDED_CAPTURE_TIMEOUT"
        except Exception as exc:
            run_status = "BOUNDED_CAPTURE_ERROR"
            runtime_error = type(exc).__name__
    finally:
        if runner is not None:
            try:
                cleanup_ok = await runner.close(
                    subscription=subscription,
                    require_remove_ack=subscription is not None,
                    cleanup_timeout_sec=cleanup_timeout_sec,
                )
                unsubscribe_status = (
                    "REMOVE_ACK_CONFIRMED" if cleanup_ok and subscription is not None
                    else "NOT_REQUIRED" if cleanup_ok
                    else "REMOVE_ACK_FAILED"
                )
                if not cleanup_ok:
                    run_status = "BOUNDED_CAPTURE_CLEANUP_FAILED"
                    runtime_error = runtime_error or "RemoveAcknowledgementMissing"
            except Exception:
                unsubscribe_status = "REMOVE_ACK_FAILED"
                run_status = "BOUNDED_CAPTURE_CLEANUP_FAILED"
                runtime_error = runtime_error or "CleanupException"
        if segment_writer is not None:
            segment_writer.close_all()
        await http_transport.aclose()

    segments = [dict(row) for row in store.list_raw_segments(session_id)]
    segment_paths = [row["file_path"] for row in segments]
    records = load_segment_records(segment_paths)
    audit = audit_realtime_records(
        records,
        expected_endpoints=endpoints,
        future_tolerance_sec=future_tolerance_sec,
        max_age_sec=max_age_sec,
    )

    manifest = {
        "validation_version": "realtime-0b0d-bounded-v0.1",
        "environment": environment.name,
        "read_only": True,
        "execution_enabled": False,
        "session_id": session_id,
        "symbol": symbol,
        "endpoints": list(endpoints),
        "requested_real_frames": real_frames,
        "processed_real_frames": processed,
        "run_status": run_status,
        "runtime_error_type": runtime_error,
        "unsubscribe_status": unsubscribe_status,
        "segment_count": len(segments),
        "segments": [
            {
                "segment_id": row["segment_id"],
                "source_endpoint": row["source_endpoint"],
                "symbol": row["symbol"],
                "file_path": row["file_path"],
                "first_store_sequence": row["first_store_sequence"],
                "last_store_sequence": row["last_store_sequence"],
                "event_count": row["event_count"],
                "file_size_bytes": row["file_size_bytes"],
                "segment_sha256": row["segment_sha256"],
                "status": row["status"],
            }
            for row in segments
        ],
        "audit": audit,
        "direct_runtime_auto_promotion": False,
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    store.close()

    summary = {
        "status": run_status,
        "environment": environment.name,
        "read_only": True,
        "execution_enabled": False,
        "symbol": symbol,
        "endpoints": list(endpoints),
        "processed_real_frames": processed,
        "segment_count": len(segments),
        "manifest_path": str(manifest_path),
        "audit_status": audit["status"],
        "direct_runtime_candidate": audit["direct_runtime_candidate"],
        "direct_runtime_auto_promotion": False,
        "runtime_error_type": runtime_error,
        "unsubscribe_status": unsubscribe_status,
    }
    exit_code = 0 if run_status == "BOUNDED_CAPTURE_COMPLETE" and unsubscribe_status == "REMOVE_ACK_CONFIRMED" else 3
    return exit_code, summary
