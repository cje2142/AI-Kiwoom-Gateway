"""Offline audit for a Paper/Shadow Runtime run."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ai_kiwoom_gateway.runtime.shadow import audit_shadow_run


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir")
    args = parser.parse_args()
    result = audit_shadow_run(Path(args.run_dir))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
