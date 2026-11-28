"""Run the localhost-only Consumer API with read-only event bridges."""
from __future__ import annotations

import argparse
import asyncio
import os
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    SQLiteMarketCapturePoller,
)
from ai_kiwoom_gateway.consumer.openapi_futures_bridge import OpenApiFuturesConsumerBridge
from ai_kiwoom_gateway.consumer.openapi_stock_bridge import OpenApiStockConsumerBridge
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.consumer.trust_snapshot import (
    ConsumerTrustContext,
    ConsumerTrustError,
    VerifiedConsumerTrustSnapshot,
)
from ai_kiwoom_gateway.capture.manifest_signing import (
    ManifestVerificationError,
    load_manifest_json,
    verify_writer_manifest,
)
from ai_kiwoom_gateway.storage.sqlite_identity import VerifiedDatabaseIdentity
from ai_kiwoom_gateway.storage.db_path import resolve_repo_relative_db_path


TrustContextFactory = Callable[[], ConsumerTrustContext]


def _unavailable_trust_context_factory() -> ConsumerTrustContext:
    """Default production seam: no provider is configured in this repository."""
    raise ConsumerTrustError(
        "N2-E Consumer Trust provider is not configured; Market Capture is unavailable"
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18766)
    parser.add_argument("--adapter-base-url", default="http://127.0.0.1:18765")
    parser.add_argument(
        "--market-capture-db",
        default=None,
        help="Optional existing Raw capture SQLite DB to read in read-only mode.",
    )
    parser.add_argument(
        "--market-capture-manifest",
        default=None,
        help="Required signed Writer manifest containing expected SQLite physical identity.",
    )
    # These legacy options are retained only to emit an explicit fail-closed
    # migration error. They never supply N2-E trust.
    parser.add_argument(
        "--market-capture-manifest-trusted-key",
        action="append",
        default=[],
        metavar="KEY_ID=PATH",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--market-capture-manifest-revoked-key",
        action="append",
        default=[],
        metavar="KEY_ID",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--market-capture-max-age-sec",
        type=float,
        default=None,
        help="Required positive received_at age bound when --market-capture-db is supplied.",
    )
    parser.add_argument(
        "--market-capture-start-after-sequence",
        type=int,
        default=None,
        help=(
            "Required non-negative store_sequence cursor when --market-capture-db "
            "is supplied. No automatic historical backfill or durable checkpoint."
        ),
    )
    parser.add_argument(
        "--market-capture-poll-sec",
        type=float,
        default=1.0,
        help="Read-only capture poll interval (minimum 0.2 seconds).",
    )
    return parser.parse_args(argv)


def _load_expected_database_identity(
    manifest_path: str | Path,
    *,
    pinned_public_keys: Mapping[str, bytes] | None = None,
    revoked_key_ids: frozenset[str] = frozenset(),
    expected_database_path: str | Path | None = None,
    trust_context: ConsumerTrustContext | None = None,
    verified_consumer_trust: VerifiedConsumerTrustSnapshot | None = None,
) -> VerifiedDatabaseIdentity:
    """Load and verify a Writer Manifest using Consumer-owned trust only.

    The optional verified snapshot is produced once by the Runner and reused
    for app status plus Manifest key resolution. Revision CAS remains inside
    verify_writer_manifest and therefore happens only after Manifest checks.
    """
    if trust_context is None or verified_consumer_trust is None:
        raise SystemExit(
            "N2-E Consumer Trust Context and authenticated Snapshot are required"
        )
    try:
        manifest = load_manifest_json(Path(manifest_path).read_text(encoding="utf-8"))
        identity = verify_writer_manifest(
            manifest,
            trust_context=trust_context,
            verified_consumer_trust=verified_consumer_trust,
        )
    except (OSError, ManifestVerificationError) as exc:
        raise SystemExit(
            "market capture Writer manifest failed Consumer trust, signature or schema verification"
        ) from exc
    if expected_database_path is not None:
        writer_path = os.path.normcase(
            os.fspath(Path(identity["database_path"]).expanduser().resolve(strict=False))
        )
        consumer_path = os.path.normcase(
            os.fspath(Path(expected_database_path).expanduser().resolve(strict=False))
        )
        if writer_path != consumer_path:
            raise SystemExit(
                "Writer manifest database path does not match canonical Consumer database path"
            )
    return identity


def build_consumer_runtime(
    args: argparse.Namespace,
    *,
    trust_context_factory: TrustContextFactory = _unavailable_trust_context_factory,
    runtime_factory: Callable[[], ConsumerRuntime] = ConsumerRuntime,
    app_factory: Callable[..., FastAPI] = create_app,
    poller_factory: Callable[..., SQLiteMarketCapturePoller] = SQLiteMarketCapturePoller,
    manifest_loader: Callable[[str], Mapping[str, Any]] | None = None,
) -> tuple[FastAPI, Any, Any, SQLiteMarketCapturePoller | None]:
    """Compose the Consumer app; dependency factories are test-only injection seams.

    On the Market Capture path, trust is resolved before Manifest access and
    before a poller can be constructed. The public CLI defaults to an
    unavailable provider until a separately approved deployment composition
    installs a real provider.
    """
    market_capture_requested = bool(args.market_capture_db)
    if market_capture_requested:
        if args.market_capture_max_age_sec is None or args.market_capture_max_age_sec <= 0:
            raise SystemExit(
                "--market-capture-max-age-sec must be positive with --market-capture-db"
            )
        if (
            args.market_capture_start_after_sequence is None
            or args.market_capture_start_after_sequence < 0
        ):
            raise SystemExit(
                "--market-capture-start-after-sequence must be non-negative with --market-capture-db"
            )
        if args.market_capture_poll_sec < 0.2:
            raise SystemExit("--market-capture-poll-sec must be at least 0.2")
        if not args.market_capture_manifest:
            raise SystemExit("--market-capture-manifest is required with --market-capture-db")
        if args.market_capture_manifest_trusted_key or args.market_capture_manifest_revoked_key:
            raise SystemExit(
                "legacy pinned Writer keys cannot authorize N2-E Market Capture; "
                "configure an approved ConsumerTrustContext provider"
            )

        try:
            context = trust_context_factory()
        except ConsumerTrustError as exc:
            raise SystemExit(str(exc)) from exc
        except Exception as exc:
            raise SystemExit("Consumer Trust Context provider failed closed") from exc
        if not isinstance(context, ConsumerTrustContext):
            raise SystemExit("Consumer Trust Context provider returned an invalid context")

        try:
            verified_consumer_trust = context.read_verified_snapshot()
        except ConsumerTrustError as exc:
            raise SystemExit("Consumer Trust Snapshot authentication failed") from exc

        repo_root = Path(__file__).resolve().parents[2]
        market_capture_db_path = resolve_repo_relative_db_path(
            repo_root, args.market_capture_db
        )
        loader = manifest_loader or (
            lambda path: load_manifest_json(Path(path).read_text(encoding="utf-8"))
        )
        try:
            manifest = loader(args.market_capture_manifest)
            identity = verify_writer_manifest(
                manifest,
                trust_context=context,
                verified_consumer_trust=verified_consumer_trust,
            )
        except (OSError, ManifestVerificationError, ConsumerTrustError) as exc:
            raise SystemExit(
                "market capture Writer manifest failed Consumer trust, signature or schema verification"
            ) from exc
        writer_path = os.path.normcase(
            os.fspath(Path(identity["database_path"]).expanduser().resolve(strict=False))
        )
        consumer_path = os.path.normcase(
            os.fspath(Path(market_capture_db_path).expanduser().resolve(strict=False))
        )
        if writer_path != consumer_path:
            raise SystemExit(
                "Writer manifest database path does not match canonical Consumer database path"
            )
    else:
        if (
            args.market_capture_max_age_sec is not None
            or args.market_capture_start_after_sequence is not None
            or args.market_capture_manifest is not None
            or args.market_capture_manifest_trusted_key
            or args.market_capture_manifest_revoked_key
        ):
            raise SystemExit(
                "Market Capture manifest, age and sequence options require --market-capture-db"
            )
        context = None
        verified_consumer_trust = None
        market_capture_db_path = None
        identity = None

    runtime = runtime_factory()
    app = app_factory(
        runtime,
        trust_context=context,
        verified_consumer_trust=verified_consumer_trust,
    )
    bridge = OpenApiFuturesConsumerBridge(
        runtime,
        adapter_base_url=args.adapter_base_url,
    )
    stock_bridge = OpenApiStockConsumerBridge(
        runtime,
        adapter_base_url=args.adapter_base_url,
    )
    poller = None
    if market_capture_requested:
        ingestor = MarketCaptureConsumerIngestor(runtime)
        poller = poller_factory(
            ingestor,
            database_path=market_capture_db_path,
            max_age_seconds=args.market_capture_max_age_sec,
            start_after_sequence=args.market_capture_start_after_sequence,
            poll_interval_seconds=args.market_capture_poll_sec,
            expected_database_identity=identity,
        )
        app.state.market_capture_ingestor = ingestor
        app.state.market_capture_poller = poller
    else:
        app.state.market_capture_ingestor = None
        app.state.market_capture_poller = None

    @app.on_event("startup")
    async def _start_bridge() -> None:
        app.state.openapi_futures_bridge_task = asyncio.create_task(bridge.run())
        app.state.openapi_stock_bridge_task = asyncio.create_task(stock_bridge.run())
        if poller is not None:
            app.state.market_capture_poller_task = asyncio.create_task(poller.run())

    @app.on_event("shutdown")
    async def _stop_bridge() -> None:
        bridge.stop()
        stock_bridge.stop()
        futures_task = getattr(app.state, "openapi_futures_bridge_task", None)
        stock_task = getattr(app.state, "openapi_stock_bridge_task", None)
        if poller is not None:
            poller.stop()
        market_task = getattr(app.state, "market_capture_poller_task", None)
        if futures_task is not None:
            await futures_task
        if stock_task is not None:
            await stock_task
        if market_task is not None:
            await market_task

    return app, bridge, stock_bridge, poller


def main(
    *,
    argv: list[str] | None = None,
    trust_context_factory: TrustContextFactory = _unavailable_trust_context_factory,
    app_runner: Callable[..., Any] = uvicorn.run,
) -> int:
    args = parse_args(argv)
    if args.bind not in {"127.0.0.1", "localhost"}:
        raise SystemExit("Consumer API v0.1 is localhost-only; use 127.0.0.1 or localhost")
    if not 1024 <= args.port <= 65535:
        raise SystemExit("port must be between 1024 and 65535")
    app, _, _, _ = build_consumer_runtime(
        args,
        trust_context_factory=trust_context_factory,
    )
    app_runner(app, host=args.bind, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
