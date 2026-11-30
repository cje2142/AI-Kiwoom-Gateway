from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ai_kiwoom_gateway.capture.provider_inventory import (
    InstalledInventoryError,
    build_installed_inventory,
    canonical_inventory_bytes,
    installed_inventory_sha256,
    load_inventory_json,
    verify_installed_inventory,
)


TARGET = {
    "python_implementation": "CPython",
    "python_version": "3.12.10",
    "abi": "cp312",
    "platform": "win_amd64",
    "os_build": "Windows-11-test",
    "filesystem_identity": "synthetic-volume-01",
}
ENTRY_POINT = {
    "group": "ai_kiwoom_gateway.writer_manifest_signer_provider",
    "name": "test-provider",
    "value": "test_provider.factory:create_provider",
}


def _build(root: Path):
    return build_installed_inventory(
        root,
        installation_id="install-test-01",
        target_id="target-test-01",
        install_root_id="root-test-01",
        distribution_name="test-provider",
        distribution_version="1.0.0",
        wheel_sha256="a" * 64,
        target=TARGET,
        entry_point=ENTRY_POINT,
        generated_at=datetime(2026, 11, 30, tzinfo=timezone.utc),
    )


def test_builds_sorted_inventory_including_dist_info_and_verifies_bytes(tmp_path):
    (tmp_path / "z_module.py").write_text("VALUE = 2\n", encoding="utf-8")
    metadata = tmp_path / "test_provider-1.0.0.dist-info"
    metadata.mkdir()
    (metadata / "METADATA").write_text("Name: test-provider\nVersion: 1.0.0\n", encoding="utf-8")
    (metadata / "entry_points.txt").write_text(
        f"[{ENTRY_POINT['group']}]\n{ENTRY_POINT['name']} = {ENTRY_POINT['value']}\n",
        encoding="utf-8",
    )

    inventory = _build(tmp_path)
    paths = [item["path"] for item in inventory["files"]]

    assert paths == sorted(paths, key=lambda value: value.encode("utf-8"))
    assert "test_provider-1.0.0.dist-info/METADATA" in paths
    assert inventory["summary"]["file_count"] == len(paths)
    assert inventory["summary"]["total_bytes"] == sum(item["size"] for item in inventory["files"])

    digest = installed_inventory_sha256(inventory)
    verify_installed_inventory(tmp_path, inventory, expected_sha256=digest)
    verify_installed_inventory(
        tmp_path, canonical_inventory_bytes(inventory), expected_sha256=digest
    )


def test_rejects_changed_installed_file(tmp_path):
    target = tmp_path / "module.py"
    target.write_text("VALUE = 1\n", encoding="utf-8")
    inventory = _build(tmp_path)
    digest = installed_inventory_sha256(inventory)

    target.write_text("VALUE = 2\n", encoding="utf-8")

    with pytest.raises(InstalledInventoryError, match="differs from signed inventory"):
        verify_installed_inventory(tmp_path, inventory, expected_sha256=digest)


def test_rejects_inventory_digest_mismatch(tmp_path):
    (tmp_path / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
    inventory = _build(tmp_path)

    with pytest.raises(InstalledInventoryError, match="digest"):
        verify_installed_inventory(tmp_path, inventory, expected_sha256="b" * 64)


@pytest.mark.parametrize(
    "path",
    [
        "../escape.py",
        "pkg/../escape.py",
        r"pkg\module.py",
        "pkg/file.py:stream",
        "CON.txt",
        "pkg/NUL",
        "pkg/trailing.",
        "pkg/trailing ",
        "/absolute.py",
    ],
)
def test_rejects_windows_unsafe_inventory_paths(tmp_path, path):
    (tmp_path / "module.py").write_text("x", encoding="utf-8")
    inventory = _build(tmp_path)
    inventory["files"][0]["path"] = path
    inventory["files"].sort(key=lambda item: item["path"].encode("utf-8"))
    inventory["summary"]["file_count"] = len(inventory["files"])

    with pytest.raises(InstalledInventoryError):
        canonical_inventory_bytes(inventory)


def test_rejects_casefold_colliding_paths(tmp_path):
    upper = tmp_path / "Module.py"
    lower = tmp_path / "module.py"
    upper.write_text("one", encoding="utf-8")
    lower.write_text("two", encoding="utf-8")
    if not upper.exists() or not lower.exists() or upper.samefile(lower):
        pytest.skip("host filesystem is case-insensitive")

    with pytest.raises(InstalledInventoryError, match="collision"):
        _build(tmp_path)


def test_rejects_non_nfc_paths(tmp_path):
    decomposed = "cafe\u0301.py"
    (tmp_path / decomposed).write_text("x", encoding="utf-8")

    with pytest.raises(InstalledInventoryError, match="NFC"):
        _build(tmp_path)


def test_rejects_symlink_files(tmp_path):
    target = tmp_path / "target.py"
    target.write_text("x", encoding="utf-8")
    link = tmp_path / "link.py"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is unavailable on this host")

    with pytest.raises(InstalledInventoryError, match="symlink"):
        _build(tmp_path)



def test_rejects_added_file_after_inventory_was_signed(tmp_path):
    (tmp_path / "module.py").write_text("VALUE = 1\\n", encoding="utf-8")
    inventory = _build(tmp_path)
    digest = installed_inventory_sha256(inventory)
    (tmp_path / "unexpected.py").write_text("UNEXPECTED = True\\n", encoding="utf-8")

    with pytest.raises(InstalledInventoryError, match="differs from signed inventory"):
        verify_installed_inventory(tmp_path, inventory, expected_sha256=digest)


def test_rejects_removed_file_after_inventory_was_signed(tmp_path):
    module = tmp_path / "module.py"
    module.write_text("VALUE = 1\\n", encoding="utf-8")
    inventory = _build(tmp_path)
    digest = installed_inventory_sha256(inventory)
    module.unlink()

    with pytest.raises(InstalledInventoryError):
        verify_installed_inventory(tmp_path, inventory, expected_sha256=digest)


def test_rejects_symlink_directories(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    (target / "module.py").write_text("x", encoding="utf-8")
    link = tmp_path / "linked"
    try:
        link.symlink_to(target, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlink creation is unavailable on this host")

    with pytest.raises(InstalledInventoryError, match="symlink"):
        _build(tmp_path)


def test_rejects_hard_linked_files(tmp_path):
    source = tmp_path / "source.py"
    source.write_text("x", encoding="utf-8")
    alias = tmp_path / "alias.py"
    try:
        os.link(source, alias)
    except OSError:
        pytest.skip("hard-link creation is unavailable on this host")

    with pytest.raises(InstalledInventoryError, match="hard-linked"):
        _build(tmp_path)


def test_rejects_empty_installation_root(tmp_path):
    with pytest.raises(InstalledInventoryError, match="at least one file"):
        _build(tmp_path)


def test_rejects_duplicate_json_keys_and_floats():
    with pytest.raises(InstalledInventoryError, match="duplicate key"):
        load_inventory_json('{"schema":"x","schema":"y"}')

    with pytest.raises(InstalledInventoryError, match="floating-point"):
        load_inventory_json('{"schema":"x","value":1.5}')


def test_rejects_summary_tampering(tmp_path):
    (tmp_path / "module.py").write_text("x", encoding="utf-8")
    inventory = _build(tmp_path)
    inventory["summary"]["total_bytes"] += 1

    with pytest.raises(InstalledInventoryError, match="summary.total_bytes"):
        canonical_inventory_bytes(inventory)
