from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_consumer_uses_same_canonical_repository_relative_resolver():
    source = (REPO_ROOT / "09_Validation/tools/run_consumer_api.py").read_text(encoding="utf-8")
    normalized = " ".join(source.split())
    assert "resolve_repo_relative_db_path( repo_root, args.market_capture_db )" in normalized
    assert "database_path=market_capture_db_path" in normalized
