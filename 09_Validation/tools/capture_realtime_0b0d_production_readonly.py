"""Bounded 0B/0D production read-only WebSocket validation."""

from __future__ import annotations

import argparse
import asyncio
import json

from realtime_0b0d_validation_common import PRODUCTION, run_bounded_validation


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", default="005930")
    parser.add_argument("--types", default="0B,0D")
    parser.add_argument("--real-frames", type=int, default=20)
    parser.add_argument("--timeout-sec", type=float, default=10)
    parser.add_argument("--max-runtime-sec", type=float, default=60)
    parser.add_argument("--future-tolerance-sec", type=float, default=5)
    parser.add_argument("--max-age-sec", type=float, default=15)
    parser.add_argument("--ack-read-only-production", action="store_true")
    return parser.parse_args()


async def run() -> int:
    args = parse_args()
    if not args.ack_read_only_production:
        raise SystemExit("production validation requires --ack-read-only-production")
    endpoints = tuple(dict.fromkeys(x.strip() for x in args.types.split(",") if x.strip()))
    code, summary = await run_bounded_validation(
        environment=PRODUCTION,
        symbol=args.symbol,
        endpoints=endpoints,
        real_frames=args.real_frames,
        timeout_sec=args.timeout_sec,
        max_runtime_sec=args.max_runtime_sec,
        future_tolerance_sec=args.future_tolerance_sec,
        max_age_sec=args.max_age_sec,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run()))
