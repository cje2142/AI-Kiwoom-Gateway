"""Run the localhost-only Consumer API."""

from __future__ import annotations

import argparse

import uvicorn

from ai_kiwoom_gateway.consumer.app import create_app


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18766)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.bind not in {"127.0.0.1", "localhost"}:
        raise SystemExit(
            "Consumer API v0.1 is localhost-only; "
            "use 127.0.0.1 or localhost"
        )
    if not 1024 <= args.port <= 65535:
        raise SystemExit("port must be between 1024 and 65535")

    uvicorn.run(
        create_app(),
        host=args.bind,
        port=args.port,
        log_level="info",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
