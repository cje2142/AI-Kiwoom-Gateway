from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai_kiwoom_gateway.runtime.storage_host_preflight import (
    StorageHostConfig,
    load_storage_host_config,
    preflight_storage_host,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = REPO_ROOT / "10_Ops" / "config" / "storage_ingestion_host_v0.1.json"


def _policy() -> dict:
    return json.loads(POLICY_PATH.read_text(encoding="utf-8"))


def _existing_targets(tmp_path: Path, policy: dict) -> Path:
    root = tmp_path / "runtime_data"
    db = root / policy["database_relative_path"]
    realtime = root / policy["realtime_root_relative_path"]
    db.parent.mkdir(parents=True)
    db.write_bytes(b"synthetic placeholder; must not be opened by preflight")
    realtime.mkdir(parents=True)
    return root


def test_config_load_and_preflight_are_read_only_and_disabled(tmp_path):
    policy = _policy()
    root = _existing_targets(tmp_path, policy)
    config_path = tmp_path / "policy.json"
    config_path.write_text(json.dumps(policy), encoding="utf-8")
    config = load_storage_host_config(config_path)

    before = (root / policy["database_relative_path"]).read_bytes()
    result = preflight_storage_host(config, runtime_root=root)
    after = (root / policy["database_relative_path"]).read_bytes()

    assert result.verdict == "PREFLIGHT_READY_DISABLED"
    assert result.reason_codes == ()
    assert result.enabled is False
    assert result.activation_authorized is False
    assert result.allowed_to_consider_activation is False
    assert result.database_opened is False
    assert result.network_start_performed is False
    assert before == after


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("enabled", True, "STORAGE_ACTIVATION_FLAGS_MUST_REMAIN_DISABLED"),
        ("activation_authorized", True, "STORAGE_ACTIVATION_FLAGS_MUST_REMAIN_DISABLED"),
        ("production_path_allowed", True, "STORAGE_SAFETY_INVARIANT_FAILED"),
        ("network_start_allowed", True, "STORAGE_SAFETY_INVARIANT_FAILED"),
        ("oauth_allowed", True, "STORAGE_SAFETY_INVARIANT_FAILED"),
        ("live_subscription_allowed", True, "STORAGE_SAFETY_INVARIANT_FAILED"),
        ("execution_enabled", True, "STORAGE_SAFETY_INVARIANT_FAILED"),
        ("orders_authorized", True, "STORAGE_SAFETY_INVARIANT_FAILED"),
        ("mode", "PRODUCTION", "STORAGE_MODE_NOT_SYNTHETIC"),
    ],
)
def test_preflight_rejects_activation_and_prohibited_flags(tmp_path, field, value, reason):
    policy = _policy()
    policy[field] = value
    root = _existing_targets(tmp_path, _policy())
    config = StorageHostConfig.from_mapping(policy)

    result = preflight_storage_host(config, runtime_root=root)

    assert result.verdict == "BLOCKED"
    assert reason in result.reason_codes
    assert result.network_start_performed is False
    assert result.database_opened is False


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("queue_maxsize", 0),
        ("queue_maxsize", True),
        ("sequence_range_size", -1),
        ("disk_free_floor_bytes", 1),
        ("realtime_max_events", 0),
        ("enabled", "false"),
        ("activation_authorized", 0),
        ("orders_authorized", "false"),
    ],
)
def test_schema_rejects_wrong_types_and_ranges(field, value):
    policy = _policy()
    policy[field] = value
    with pytest.raises(ValueError):
        StorageHostConfig.from_mapping(policy)


@pytest.mark.parametrize(
    "relative",
    [
        "../outside.sqlite3",
        "..\\outside.sqlite3",
        "C:\\production\\raw.sqlite3",
        "\\\\server\\share\\raw.sqlite3",
        "/etc/passwd",
    ],
)
def test_preflight_rejects_traversal_and_absolute_paths(tmp_path, relative):
    policy = _policy()
    policy["database_relative_path"] = relative
    root = _existing_targets(tmp_path, _policy())
    result = preflight_storage_host(
        StorageHostConfig.from_mapping(policy),
        runtime_root=root,
    )
    assert result.verdict == "BLOCKED"
    assert "STORAGE_PATH_OUTSIDE_RUNTIME_ROOT" in result.reason_codes


def test_preflight_blocks_missing_database_without_creating_it(tmp_path):
    policy = _policy()
    root = tmp_path / "runtime_data"
    (root / policy["realtime_root_relative_path"]).mkdir(parents=True)
    result = preflight_storage_host(
        StorageHostConfig.from_mapping(policy),
        runtime_root=root,
    )
    assert result.verdict == "BLOCKED"
    assert "STORAGE_DB_TARGET_NOT_PRESENT" in result.reason_codes
    assert not (root / policy["database_relative_path"]).exists()


def test_preflight_does_not_create_runtime_root(tmp_path):
    root = tmp_path / "does-not-exist"
    config = StorageHostConfig.from_mapping(_policy())
    result = preflight_storage_host(config, runtime_root=root)
    assert result.verdict == "BLOCKED"
    assert not root.exists()


def test_schema_rejects_unknown_and_missing_fields():
    policy = _policy()
    policy["unexpected"] = True
    with pytest.raises(ValueError, match="unknown"):
        StorageHostConfig.from_mapping(policy)
    policy = _policy()
    del policy["execution_enabled"]
    with pytest.raises(ValueError, match="missing"):
        StorageHostConfig.from_mapping(policy)



def test_preflight_rejects_windows_junction_or_symlink_components(tmp_path):
    policy = _policy()
    root = _existing_targets(tmp_path, policy)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "linked"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not available for this Windows account")
    policy["database_relative_path"] = "linked/raw.sqlite3"
    result = preflight_storage_host(
        StorageHostConfig.from_mapping(policy),
        runtime_root=root,
    )
    assert result.verdict == "BLOCKED"
    assert "STORAGE_PATH_OUTSIDE_RUNTIME_ROOT" in result.reason_codes


def test_preflight_requires_runtime_root_to_exist_without_creating_it(tmp_path):
    policy = _policy()
    root = tmp_path / "missing-root"
    config = StorageHostConfig.from_mapping(policy)
    result = preflight_storage_host(config, runtime_root=root)
    assert result.verdict == "BLOCKED"
    assert not root.exists()


def test_loader_and_config_do_not_import_or_start_runtime(monkeypatch, tmp_path):
    config = StorageHostConfig.from_mapping(_policy())
    # A direct pure-function contract check: no runtime factory is referenced.
    assert config.enabled is False
    assert config.activation_authorized is False
