from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / "09_Validation" / "tools" / "run_consumer_api.py"


def test_capture_database_arguments_require_manifest_and_explicit_cursor():
    tree = ast.parse(RUNNER.read_text(encoding="utf-8"))
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_argument"]
    names = {c.args[0].value for c in calls if c.args and isinstance(c.args[0], ast.Constant)}
    assert "--market-capture-db" in names
    assert "--market-capture-manifest" in names
    assert "--market-capture-start-after-sequence" in names


def test_consumer_manifest_and_database_are_opt_in():
    source = RUNNER.read_text(encoding="utf-8")
    assert 'if args.market_capture_db:' in source
    assert 'if not args.market_capture_manifest:' in source
    assert 'expected_database_identity=expected_database_identity' in source
