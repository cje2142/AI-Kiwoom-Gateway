from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_writer_defaults_to_and_resolves_the_canonical_shared_db_path():
    source = (REPO_ROOT / "09_Validation/tools/capture_market_snapshot_production_readonly.py").read_text(encoding="utf-8")
    assert "default=CANONICAL_DB_RELATIVE_PATH" in source
    assert "resolve_repo_relative_db_path(repo_root, args.db)" in source
    assert "db_path.parent.mkdir(parents=True, exist_ok=True)" in source


def test_consumer_resolves_cli_db_with_the_shared_canonical_resolver():
    source = (REPO_ROOT / "09_Validation/tools/run_consumer_api.py").read_text(encoding="utf-8")
    assert "from ai_kiwoom_gateway.storage.db_path import resolve_repo_relative_db_path" in source
    assert "resolve_repo_relative_db_path(repo_root, args.market_capture_db)" in source
    assert "database_path=market_capture_db_path" in source


def test_ops_checks_resolved_file_but_passes_canonical_relative_path_to_consumer():
    source = (REPO_ROOT / "10_Ops/scripts/start_gateway.ps1").read_text(encoding="utf-8")
    assert "$captureDatabase = Resolve-RepoRelativeDbPath $repo $databaseRelativePath" in source
    assert '"--market-capture-db", $databaseRelativePath' in source
