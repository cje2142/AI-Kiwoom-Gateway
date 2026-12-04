from __future__ import annotations

import hashlib
import json
import os
import platform
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ai_kiwoom_gateway.runtime.c4_5a_manifest_validator import (
    APPROVAL_SCHEMA,
    MANIFEST_SCHEMA,
    ManifestValidationResult,
    canonical_json_bytes,
    validate_manifest_files,
)


REPO = "cje2142/AI-Kiwoom-Gateway"
# The validator checks the expected repository revision using a Git SHA.
# Keep a synthetic valid SHA for fixture data; tests pass this same value
# explicitly unless they are exercising a deliberate identity mismatch.
COMMIT = "a" * 40


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_identity(root: Path, name: str, payload: bytes) -> tuple[str, str]:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return name, _sha(payload)


def _fixture(tmp_path: Path):
    # Nested fixtures (e.g. tmp_path / "second") must establish their root.
    tmp_path.mkdir(parents=True, exist_ok=True)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    manifest_dir = tmp_path / "approval-input"
    manifest_dir.mkdir()
    run_parent = tmp_path / "approved-test-runs"
    run_parent.mkdir()

    harness_path, harness_sha = _write_identity(repo_root, "tests/harness.py", b"# c4-5a test harness\n")
    schema_path, schema_sha = _write_identity(repo_root, "schema/schema.sql", b"CREATE TABLE example(id INTEGER);\n")
    config_path, config_sha = _write_identity(repo_root, "config/synthetic.json", b'{"mode":"SYNTHETIC_ONLY"}\n')

    manifest = {
        "schema": MANIFEST_SCHEMA,
        "run_id": "c45a-test-run-0001",
        "repository": REPO,
        "commit_sha": COMMIT,
        "harness_path": harness_path,
        "harness_sha256": harness_sha,
        "python_executable": str(Path(sys.executable).absolute()),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "python_architecture": "64" if sys.maxsize > 2**32 else "32",
        "test_root_parent": str(run_parent.absolute()),
        "session_id": "c45a-session-0001",
        "host_instance_id": "c45a-host-0001",
        "sqlite_relative_path": "storage/raw.sqlite3",
        "realtime_root_relative_path": "segments",
        "schema_path": schema_path,
        "schema_sha256": schema_sha,
        "config_path": config_path,
        "config_sha256": config_sha,
        "mode": "SYNTHETIC_ONLY",
        "transport_profile": "FAKE_ONLY",
        "transport_classes": ["FakeRestTransport", "FakeRealtimeTransport"],
        "safety": {
            "production_path_allowed": False,
            "network_start_allowed": False,
            "oauth_allowed": False,
            "credential_lookup_allowed": False,
            "live_subscription_allowed": False,
            "adapter_consumer_access_allowed": False,
            "production_db_allowed": False,
            "execution_enabled": False,
            "orders_authorized": False,
            "auto_recovery_allowed": False,
            "retention_apply_allowed": False,
            "ops_integration_allowed": False,
        },
        "limits": {
            "queue_maxsize": 8,
            "sequence_range_size": 8,
            "realtime_max_events": 10,
            "max_rest_requests": 2,
            "max_realtime_frames": 1,
        },
        "disk_free_floor_bytes": 1024 * 1024 * 1024,
        "expected_files": ["storage/raw.sqlite3", "segments"],
        "timeouts": {"startup_sec": 10, "operation_sec": 10, "shutdown_sec": 10},
        "approval_id": "approval-c45a-0001",
        "evidence_relative_path": "evidence",
        "non_interference_statement": "NO_LIVE_PROCESSES_NETWORK_CREDENTIALS_PRODUCTION_DB_OR_ORDERS",
    }
    digest = _sha(canonical_json_bytes(manifest))
    approval = {
        "schema": APPROVAL_SCHEMA,
        "approval_id": manifest["approval_id"],
        "manifest_sha256": digest,
        "repository": REPO,
        "commit_sha": COMMIT,
        "run_id": manifest["run_id"],
        "approved_action": "ONE_LOCAL_SYNTHETIC_TEST_RUN",
        "max_runs": 1,
        "approved_by": "test-operator",
        "approved_at_utc": "2026-12-04T00:00:00Z",
        "expires_at_utc": "2026-12-04T01:00:00Z",
    }
    manifest_file = manifest_dir / "manifest.json"
    approval_file = manifest_dir / "approval.json"
    manifest_file.write_bytes(canonical_json_bytes(manifest))
    approval_file.write_bytes(canonical_json_bytes(approval))
    return repo_root, run_parent, manifest, approval, manifest_file, approval_file


def _validate(fixture):
    repo_root, _run_parent, manifest, _approval, manifest_file, approval_file = fixture
    return validate_manifest_files(
        manifest_path=manifest_file,
        approval_path=approval_file,
        repository_root=repo_root,
        expected_repository=manifest["repository"],
        expected_commit_sha=manifest["commit_sha"],
        validation_time_utc=datetime(2026, 12, 4, 0, 30, tzinfo=timezone.utc),
    )


def test_git_commit_sha1_and_content_sha256_are_distinct_contracts(tmp_path):
    fixture = _fixture(tmp_path)
    repo_root, _parent, manifest, approval, mf, af = fixture

    # A syntactically valid 40-hex Git object ID is accepted as an identity
    # value, while a different valid Git SHA is reported as an identity mismatch.
    mismatch = validate_manifest_files(
        manifest_path=mf, approval_path=af, repository_root=repo_root,
        expected_repository=manifest["repository"], expected_commit_sha="b" * 40,
        validation_time_utc=datetime(2026, 12, 4, 0, 30, tzinfo=timezone.utc),
    )
    assert mismatch.reason_codes == ("COMMIT_IDENTITY_MISMATCH",)

    # A malformed Git SHA is rejected as a commit-ID format error.
    malformed = validate_manifest_files(
        manifest_path=mf, approval_path=af, repository_root=repo_root,
        expected_repository=manifest["repository"], expected_commit_sha="g" * 40,
        validation_time_utc=datetime(2026, 12, 4, 0, 30, tzinfo=timezone.utc),
    )
    assert malformed.reason_codes == ("COMMIT_SHA_INVALID",)

    # Content/approval digests remain 64-hex SHA-256 values.
    approval["manifest_sha256"] = "0" * 64
    af.write_bytes(canonical_json_bytes(approval))
    digest_mismatch = _validate(fixture)
    assert digest_mismatch.reason_codes == ("APPROVAL_MANIFEST_DIGEST_MISMATCH",)


def test_valid_manifest_binds_exactly_one_approval_and_has_no_side_effects(tmp_path):
    fixture = _fixture(tmp_path)
    repo_root, run_parent, manifest, _approval, manifest_file, approval_file = fixture
    before = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*"))
    result = _validate(fixture)
    after = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*"))

    assert result.verdict == "PREFLIGHT_READY_FOR_APPROVED_TEST"
    assert result.ready_for_test_review is True
    assert result.activation_authorized is False
    assert result.approval_verified is True
    assert result.code_identity_verified is True
    assert result.schema_identity_verified is True
    assert result.config_identity_verified is True
    assert result.side_effects_performed is False
    assert result.runtime_constructed is False
    assert result.database_opened is False
    assert result.network_started is False
    assert before == after
    assert not (run_parent / manifest["run_id"]).exists()


@pytest.mark.parametrize("mutator,reason", [
    (lambda m: m.update({"network_start_allowed": True}), "MANIFEST_KEYS_INVALID"),
    (lambda m: m["safety"].update({"network_start_allowed": True}), "SAFETY_FLAG_NOT_FALSE"),
    (lambda m: m["limits"].update({"max_rest_requests": 101}), "LIMIT_OUT_OF_RANGE"),
    (lambda m: m.update({"unknown": True}), "MANIFEST_KEYS_INVALID"),
    (lambda m: m.update({"mode": "PRODUCTION"}), "MODE_NOT_SYNTHETIC"),
    (lambda m: m.update({"transport_profile": "DEFAULT_HTTP"}), "TRANSPORT_PROFILE_NOT_FAKE_ONLY"),
])
def test_manifest_safety_schema_transport_and_bounds_fail_closed(tmp_path, mutator, reason):
    fixture = _fixture(tmp_path)
    _repo, _parent, manifest, _approval, manifest_file, _approval_file = fixture
    mutator(manifest)
    manifest_file.write_bytes(canonical_json_bytes(manifest))
    result = _validate(fixture)
    assert result.verdict == "BLOCKED"
    assert reason in result.reason_codes
    assert result.side_effects_performed is False
    assert result.activation_authorized is False


def test_approval_digest_mismatch_blocks_without_creating_run_root(tmp_path):
    fixture = _fixture(tmp_path)
    _repo, run_parent, manifest, approval, manifest_file, approval_file = fixture
    approval["manifest_sha256"] = "0" * 64
    approval_file.write_bytes(canonical_json_bytes(approval))
    result = _validate(fixture)
    assert result.verdict == "BLOCKED"
    assert "APPROVAL_MANIFEST_DIGEST_MISMATCH" in result.reason_codes
    assert not (run_parent / manifest["run_id"]).exists()


def test_code_or_schema_hash_mismatch_blocks(tmp_path):
    fixture = _fixture(tmp_path)
    repo_root, _parent, manifest, _approval, _mf, _af = fixture
    (repo_root / manifest["harness_path"]).write_bytes(b"modified")
    result = _validate(fixture)
    assert result.verdict == "BLOCKED"
    assert "HARNESS_IDENTITY_MISMATCH" in result.reason_codes


@pytest.mark.parametrize("relative", [
    "../escape.sqlite3",
    "C:/outside.sqlite3",
    "//server/share/file.sqlite3",
    "storage/../outside.sqlite3",
    "segments\\outside",
])
def test_traversal_absolute_drive_unc_and_backslash_paths_block(tmp_path, relative):
    fixture = _fixture(tmp_path)
    _repo, _parent, manifest, _approval, manifest_file, approval_file = fixture
    manifest["sqlite_relative_path"] = relative
    manifest_file.write_bytes(canonical_json_bytes(manifest))
    digest = _sha(canonical_json_bytes(manifest))
    approval = json.loads(approval_file.read_text(encoding="utf-8"))
    approval["manifest_sha256"] = digest
    approval_file.write_bytes(canonical_json_bytes(approval))
    result = _validate(fixture)
    assert result.verdict == "BLOCKED"
    assert "SQLITE_PATH_INVALID" in result.reason_codes


def test_existing_target_and_symlink_components_block(tmp_path, monkeypatch):
    fixture = _fixture(tmp_path)
    _repo, run_parent, manifest, _approval, manifest_file, approval_file = fixture
    run_root = run_parent / manifest["run_id"]
    run_root.mkdir()
    (run_root / "storage").mkdir()
    (run_root / "storage" / "raw.sqlite3").touch()
    result = _validate(fixture)
    assert result.verdict == "BLOCKED"
    assert "TARGET_ALREADY_EXISTS" in result.reason_codes

    # Do not require Windows Developer Mode or SeCreateSymbolicLinkPrivilege.
    # Simulate the filesystem metadata returned for a symlink component so
    # the validator's fail-closed symlink branch is exercised deterministically.
    fixture2 = _fixture(tmp_path / "second")
    _repo2, parent2, manifest2, _approval2, mf2, af2 = fixture2
    root2 = parent2 / manifest2["run_id"]
    linked = root2 / "linked"
    manifest2["sqlite_relative_path"] = "linked/raw.sqlite3"
    mf2.write_bytes(canonical_json_bytes(manifest2))
    approval2 = json.loads(af2.read_text(encoding="utf-8"))
    approval2["manifest_sha256"] = _sha(canonical_json_bytes(manifest2))
    af2.write_bytes(canonical_json_bytes(approval2))

    from types import SimpleNamespace
    original_lstat = Path.lstat

    def fake_lstat(path):
        if path == linked:
            return SimpleNamespace(st_mode=stat.S_IFLNK)
        return original_lstat(path)

    monkeypatch.setattr(Path, "lstat", fake_lstat)
    result2 = _validate(fixture2)
    assert result2.verdict == "BLOCKED"
    assert "PATH_SYMLINK_OR_REPARSE_POINT" in result2.reason_codes


def test_commit_python_identity_and_parent_inside_repo_must_match(tmp_path):
    fixture = _fixture(tmp_path)
    repo_root, run_parent, manifest, _approval, mf, af = fixture
    result = validate_manifest_files(
        manifest_path=mf, approval_path=af, repository_root=repo_root,
        expected_repository=REPO, expected_commit_sha="b" * 40,
        validation_time_utc=datetime(2026, 12, 4, 0, 30, tzinfo=timezone.utc),
    )
    assert result.verdict == "BLOCKED"
    assert "COMMIT_IDENTITY_MISMATCH" in result.reason_codes

    manifest["test_root_parent"] = str(repo_root / "inside")
    (repo_root / "inside").mkdir()
    mf.write_bytes(canonical_json_bytes(manifest))
    approval = json.loads(af.read_text(encoding="utf-8"))
    approval["manifest_sha256"] = _sha(canonical_json_bytes(manifest))
    af.write_bytes(canonical_json_bytes(approval))
    result2 = _validate(fixture)
    assert result2.verdict == "BLOCKED"
    assert "TEST_ROOT_INSIDE_REPOSITORY" in result2.reason_codes

    # The repository root itself is also inside the prohibited boundary.
    manifest["test_root_parent"] = str(repo_root)
    mf.write_bytes(canonical_json_bytes(manifest))
    approval["manifest_sha256"] = _sha(canonical_json_bytes(manifest))
    af.write_bytes(canonical_json_bytes(approval))
    result3 = _validate(fixture)
    assert result3.verdict == "BLOCKED"
    assert "TEST_ROOT_INSIDE_REPOSITORY" in result3.reason_codes

    # The repository root itself is also inside the prohibited boundary.
    manifest["test_root_parent"] = str(repo_root)
    mf.write_bytes(canonical_json_bytes(manifest))
    approval["manifest_sha256"] = _sha(canonical_json_bytes(manifest))
    af.write_bytes(canonical_json_bytes(approval))
    result3 = _validate(fixture)
    assert result3.verdict == "BLOCKED"
    assert "TEST_ROOT_INSIDE_REPOSITORY" in result3.reason_codes

def test_expired_and_not_yet_valid_approval_block(tmp_path):
    fixture = _fixture(tmp_path)
    repo_root, _parent, manifest, approval, mf, af = fixture

    expired = validate_manifest_files(
        manifest_path=mf, approval_path=af, repository_root=repo_root,
        expected_repository=manifest["repository"], expected_commit_sha=manifest["commit_sha"],
        validation_time_utc=datetime(2026, 12, 4, 2, 0, tzinfo=timezone.utc),
    )
    assert expired.verdict == "BLOCKED"
    assert "APPROVAL_EXPIRED" in expired.reason_codes

    approval["approved_at_utc"] = "2026-12-04T01:00:00Z"
    approval["expires_at_utc"] = "2026-12-04T02:00:00Z"
    af.write_bytes(canonical_json_bytes(approval))
    future = validate_manifest_files(
        manifest_path=mf, approval_path=af, repository_root=repo_root,
        expected_repository=manifest["repository"], expected_commit_sha=manifest["commit_sha"],
        validation_time_utc=datetime(2026, 12, 4, 0, 30, tzinfo=timezone.utc),
    )
    assert future.verdict == "BLOCKED"
    assert "APPROVAL_NOT_YET_VALID" in future.reason_codes


def test_manifest_requires_exact_fake_transport_allowlist_and_no_boolean_coercion(tmp_path):
    fixture = _fixture(tmp_path)
    _repo, _parent, manifest, approval, mf, af = fixture
    manifest["transport_classes"] = ["FakeRestTransport", "DefaultHttpTransport"]
    mf.write_bytes(canonical_json_bytes(manifest))
    approval["manifest_sha256"] = _sha(canonical_json_bytes(manifest))
    af.write_bytes(canonical_json_bytes(approval))
    result = _validate(fixture)
    assert result.verdict == "BLOCKED"
    assert "TRANSPORT_CLASS_NOT_ALLOWED" in result.reason_codes

    manifest["transport_classes"] = ["FakeRestTransport", "FakeRealtimeTransport"]
    manifest["safety"]["execution_enabled"] = 0
    mf.write_bytes(canonical_json_bytes(manifest))
    approval["manifest_sha256"] = _sha(canonical_json_bytes(manifest))
    af.write_bytes(canonical_json_bytes(approval))
    result2 = _validate(fixture)
    assert result2.verdict == "BLOCKED"
    assert "SAFETY_FLAG_NOT_FALSE" in result2.reason_codes

def test_test_root_parent_rejects_symlink_in_ancestor(tmp_path):
    fixture = _fixture(tmp_path)
    repo_root, _run_parent, manifest, approval, mf, af = fixture
    real_parent = tmp_path / "external-real" / "runs"
    real_parent.mkdir(parents=True)
    linked_ancestor = tmp_path / "external-link"
    try:
        linked_ancestor.symlink_to(real_parent.parent, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlink creation is unavailable on this platform")

    manifest["test_root_parent"] = str(linked_ancestor / "runs")
    mf.write_bytes(canonical_json_bytes(manifest))
    approval["manifest_sha256"] = _sha(canonical_json_bytes(manifest))
    af.write_bytes(canonical_json_bytes(approval))
    result = _validate(fixture)
    assert result.verdict == "BLOCKED"
    assert "TEST_ROOT_PARENT_LINKED" in result.reason_codes


def test_reparse_point_attribute_is_detected():
    from ai_kiwoom_gateway.runtime.c4_5a_manifest_validator import _has_reparse_attribute

    fake_info = type("StatWithReparse", (), {"st_file_attributes": 0x400})()
    assert _has_reparse_attribute(fake_info) is True
