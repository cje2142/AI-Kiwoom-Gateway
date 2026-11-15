from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_writer_capture_uses_canonical_repository_relative_resolver():
    source = (REPO_ROOT / "09_Validation/tools/capture_market_snapshot_production_readonly.py").read_text(encoding="utf-8")
    assert "default=CANONICAL_DB_RELATIVE_PATH" in source
    assert "resolve_repo_relative_db_path(repo_root, args.db)" in source


def test_consumer_uses_same_canonical_repository_relative_resolver():
    source = (REPO_ROOT / "09_Validation/tools/run_consumer_api.py").read_text(encoding="utf-8")
    assert "resolve_repo_relative_db_path(repo_root, args.market_capture_db)" in source
    assert "database_path=market_capture_db_path" in source


def test_ops_start_validates_resolved_path_and_passes_canonical_relative_value():
    source = (REPO_ROOT / "10_Ops/scripts/start_gateway.ps1").read_text(encoding="utf-8")
    assert "$captureDatabase = Resolve-RepoRelativeDbPath $repo $databaseRelativePath" in source
    assert '"--market-capture-db", $databaseRelativePath' in source
