"""Run one Consumer Bundle through a local Master Shadow Adapter."""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

from ai_kiwoom_gateway.runtime.master_process import (
    MasterProcessConfig,
    process_bundle_with_master,
)
from ai_kiwoom_gateway.runtime.shadow import (
    ShadowRunRecorder,
    audit_shadow_run,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--master",
        required=True,
        choices=["AI_MARKET_MASTER", "AI_TRADING_MASTER"],
    )
    parser.add_argument("--bundle-json", required=True)
    parser.add_argument(
        "--adapter-script",
        required=True,
        help="Path to the Master adapter Python script",
    )
    parser.add_argument("--adapter-cwd")
    parser.add_argument("--timeout-seconds", type=float, default=15.0)
    parser.add_argument(
        "--output-root",
        default="runtime_data/shadow",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    bundle_path = Path(args.bundle_json)
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    script = Path(args.adapter_script).resolve()
    cwd = Path(args.adapter_cwd).resolve() if args.adapter_cwd else script.parent

    recorder = ShadowRunRecorder(root=Path(args.output_root))
    try:
        locked, decision = process_bundle_with_master(
            recorder=recorder,
            config=MasterProcessConfig(
                master=args.master,
                argv=(sys.executable, str(script)),
                cwd=cwd,
                timeout_seconds=args.timeout_seconds,
            ),
            bundle=bundle,
        )
    finally:
        summary = recorder.close()

    audit = audit_shadow_run(recorder.run_dir)
    print(json.dumps({
        "status": "SHADOW_MASTER_ADAPTER_COMPLETE",
        "run_id": recorder.run_id,
        "master": args.master,
        "bundle_sha256": locked["bundle_sha256"],
        "decision_record_sha256": decision["record_sha256"],
        "adapter_status": decision["decision_payload"]["adapter_status"],
        "master_execution_performed": decision["decision_payload"][
            "master_execution_performed"
        ],
        "execution_enabled": False,
        "audit_status": audit["status"],
        "run_dir": str(recorder.run_dir),
        "record_count": summary["record_count"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
