import importlib.util
import sqlite3
from pathlib import Path

import pytest

from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_consumer_uses_validated_canonical_operational_root():
    source = (REPO_ROOT / "09_Validation/tools/run_consumer_api.py").read_text(encoding="utf-8")
    normalized = " ".join(source.split())
    assert "resolve_operational_db_path( args.market_capture_db, args.market_capture_operational_data_root, )" in normalized
    assert "database_path=market_capture_db_path" in normalized


def test_consumer_bridge_opt_out_is_independent_of_market_poller():
    source = (REPO_ROOT / "09_Validation/tools/run_consumer_api.py").read_text(encoding="utf-8")
    normalized = " ".join(source.split())
    assert "if not args.disable_openapi_bridges:" in normalized
    assert "if market_poller is not None:" in normalized
    assert "OPENAPI_BRIDGES=DISABLED_BY_FLAG" in normalized



def test_writer_uses_same_operational_root_and_preflights_credentials_first():
    source = (REPO_ROOT / "09_Validation/tools/capture_market_snapshot_production_readonly.py").read_text(encoding="utf-8")
    normalized = " ".join(source.split())
    assert "resolve_operational_db_path( args.db, args.operational_data_root )" in normalized
    assert "database_identity = store.main_database_identity()" in normalized
    assert '"database_identity": database_identity' in normalized
    assert source.index("secrets.get_app_key()") < source.index("run_dir.mkdir(")
    assert source.index("secrets.get_app_secret()") < source.index("SQLiteStore.open(db_path, require_existing=True)")



def test_writer_requires_existing_raw_schema_without_initializing_it():
    source = (REPO_ROOT / "09_Validation/tools/capture_market_snapshot_production_readonly.py").read_text(encoding="utf-8")
    normalized = " ".join(source.split())
    assert "SQLiteStore.open(db_path, require_existing=True)" in normalized
    assert "_require_existing_raw_schema( store )" in normalized
    assert "store.initialize_schema" not in source


def test_writer_schema_preflight_rejects_empty_existing_database(tmp_path):
    runner_path = REPO_ROOT / "09_Validation/tools/capture_market_snapshot_production_readonly.py"
    spec = importlib.util.spec_from_file_location("gateway_production_capture", runner_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    database = tmp_path / "existing-but-uninitialized.sqlite3"
    connection = sqlite3.connect(database)
    connection.close()

    store = SQLiteStore.open(database, require_existing=True)
    try:
        with pytest.raises(RuntimeError, match="existing Raw DB schema is incomplete"):
            module._require_existing_raw_schema(store)
    finally:
        store.close()
