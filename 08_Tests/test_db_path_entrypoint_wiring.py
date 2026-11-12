from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_writer_uses_explicit_operational_root_and_canonical_shared_db_path():
    source = (REPO_ROOT / "09_Validation/tools/capture_market_snapshot_production_readonly.py").read_text(encoding="utf-8")
    assert "default=CANONICAL_DB_RELATIVE_PATH" in source
    assert '"--db-root"' in source
    assert 'resolve_operational_db_path(args.db_root, args.db)' in source
    assert "Path(__file__).resolve().parents[2]" not in source
    assert "db_path.parent.mkdir(parents=True, exist_ok=True)" in source


def test_consumer_uses_explicit_operational_root_instead_of_source_worktree_root():
    source = (REPO_ROOT / "09_Validation/tools/run_consumer_api.py").read_text(encoding="utf-8")
    assert "from ai_kiwoom_gateway.storage.db_path import resolve_operational_db_path" in source
    assert '"--market-capture-db-root"' in source
    assert "resolve_operational_db_path(" in source
    assert "args.market_capture_db_root" in source
    assert "args.market_capture_db," in source
    assert "Path(__file__).resolve().parents[2]" not in source
    assert "database_path=market_capture_db_path" in source


def test_operational_root_validation_requires_gateway_checkout_markers():
    source = (REPO_ROOT / "04_Core/src/ai_kiwoom_gateway/storage/db_path.py").read_text(encoding="utf-8")
    assert 'Path("10_Ops") / "config" / "ops_config_v0.1.json"' in source
    assert 'Path("03_Config") / "gateway_config.example.json"' in source
    assert 'root / ".git"' in source
    assert "APPROVED_OPERATIONAL_GATEWAY_ROOT = Path(r" in source
    assert "AI-Kiwoom-Gateway" in source
    common = (REPO_ROOT / "10_Ops/scripts/Ops.Common.ps1").read_text(encoding="utf-8-sig")
    assert '[IO.Path]::GetFullPath("D:\\chatgpr\\AI-Kiwoom-Gateway")' in common


def test_market_capture_consumer_reader_remains_sqlite_read_only():
    source = (REPO_ROOT / "04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py").read_text(encoding="utf-8")
    assert 'self.database_path.as_uri() + "?mode=ro"' in source
    assert source.count('conn.execute("PRAGMA query_only = ON")') >= 2
