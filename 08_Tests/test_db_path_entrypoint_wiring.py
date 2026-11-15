from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_consumer_uses_same_canonical_repository_relative_resolver():
    source = (REPO_ROOT / "09_Validation/tools/run_consumer_api.py").read_text(encoding="utf-8")
    assert "resolve_repo_relative_db_path(repo_root, args.market_capture_db)" in source
    assert "database_path=market_capture_db_path" in source


def test_consumer_bridge_opt_out_is_independent_of_market_poller():
    source = (REPO_ROOT / "09_Validation/tools/run_consumer_api.py").read_text(encoding="utf-8")
    assert "if not args.disable_openapi_bridges:" in source
    assert "if market_poller is not None:" in source
    assert "OPENAPI_BRIDGES=DISABLED_BY_FLAG" in source
