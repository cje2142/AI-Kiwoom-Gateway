"""CLI entry point for the finite Issue #22 market capture feed runner."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "04_Core" / "src"))

from ai_kiwoom_gateway.consumer.bounded_market_capture_feed import main

if __name__ == "__main__":
    raise SystemExit(main())
