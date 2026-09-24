"""Bounded localhost Consumer Bundle recorder for Paper/Shadow Runtime."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from ai_kiwoom_gateway.runtime.shadow import ShadowRunRecorder
from ai_kiwoom_gateway.runtime.shadow_client import (
    ShadowSubscription,
    capture_bundle_stream,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="ws://127.0.0.1:18766")
    parser.add_argument(
        "--asset",
        required=True,
        choices=["stock", "futures", "market", "sector"],
    )
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--max-messages", type=int, default=20)
    parser.add_argument("--timeout-seconds", type=float, default=60.0)
    parser.add_argument(
        "--output-root",
        default="runtime_data/shadow",
    )
    return parser.parse_args()


async def _main_async(args: argparse.Namespace) -> int:
    recorder = ShadowRunRecorder(root=Path(args.output_root))
    try:
        count = await capture_bundle_stream(
            base_url=args.base_url,
            subscription=ShadowSubscription(args.asset, args.symbol),
            recorder=recorder,
            max_messages=args.max_messages,
            timeout_seconds=args.timeout_seconds,
        )
    finally:
        summary = recorder.close()
    print(json.dumps({
        "status": "SHADOW_BUNDLE_CAPTURE_COMPLETE",
        "run_id": recorder.run_id,
        "captured_bundle_count": count if "count" in locals() else 0,
        "run_dir": str(recorder.run_dir),
        "execution_enabled": False,
        "execution_attempt_count": summary["execution_attempt_count"],
    }, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    return asyncio.run(_main_async(parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
