from __future__ import annotations

import ntpath

import pytest

from ai_kiwoom_gateway.runtime.storage_path_policy import (
    StoragePathError,
    StorageTargetState,
    validate_storage_target,
)


class FakeInspector:
    def __init__(self, *, directories=(), files=(), reparse=(), volume="VOL-1"):
        self.directories = {ntpath.normcase(ntpath.normpath(p)) for p in directories}
        self.files = {ntpath.normcase(ntpath.normpath(p)) for p in files}
        self.reparse = {ntpath.normcase(ntpath.normpath(p)) for p in reparse}
        self.volume = volume
        self.calls = []

    def is_directory(self, path):
        self.calls.append(("is_directory", path))
        return ntpath.normcase(ntpath.normpath(path)) in self.directories

    def exists(self, path):
        self.calls.append(("exists", path))
        key = ntpath.normcase(ntpath.normpath(path))
        return key in self.directories or key in self.files or key in self.reparse

    def is_reparse_point(self, path):
        self.calls.append(("is_reparse_point", path))
        return ntpath.normcase(ntpath.normpath(path)) in self.reparse

    def volume_identity(self, path):
        self.calls.append(("volume_identity", path))
        return self.volume


ROOT = r"D:\GatewayStorage\Futures"
REPO = r"D:\chatgpr\AI-Kiwoom-Gateway"
LEGACY = r"D:\chatgpr\AI-Kiwoom-Gateway\runtime_data\market_capture\market_raw.sqlite3"


def inspector(root=ROOT, *, files=(), reparse=(), volume="VOL-1"):
    return FakeInspector(directories=(root,), files=files, reparse=reparse, volume=volume)


def call(policy_inspector, **overrides):
    args = dict(
        environment="VALIDATION",
        approved_root=ROOT,
        repository_root=REPO,
        forbidden_database_paths=(LEGACY,),
        expected_volume_identity="VOL-1",
        inspector=policy_inspector,
    )
    args.update(overrides)
    return validate_storage_target(**args)


def test_valid_existing_root_derives_only_expected_children():
    result = call(inspector())
    assert result.database_path == ntpath.join(ROOT, "storage_raw.sqlite3")
    assert result.realtime_root == ntpath.join(ROOT, "raw_segments")
    assert result.state is StorageTargetState.ABSENT_REQUIRES_ACTIVATION
    assert not result.database_exists


@pytest.mark.parametrize("path", ["relative\\folder", r"D:relative", r"\\server\share\db", r"\\?\D:\device"])
def test_rejects_non_local_or_non_absolute_paths(path):
    with pytest.raises(StoragePathError):
        call(inspector(), approved_root=path)


def test_rejects_unknown_environment_and_missing_volume_identity():
    with pytest.raises(StoragePathError, match="environment"):
        call(inspector(), environment="")
    with pytest.raises(StoragePathError, match="expected_volume_identity"):
        call(inspector(), expected_volume_identity="")


def test_rejects_root_inside_repository_or_repository_ancestor():
    with pytest.raises(StoragePathError, match="outside"):
        call(inspector(), approved_root=ntpath.join(REPO, "runtime_data"))
    with pytest.raises(StoragePathError, match="outside"):
        call(inspector(), approved_root=r"D:\chatgpr")


def test_rejects_missing_root_without_creating_it():
    fake = FakeInspector(volume="VOL-1")
    with pytest.raises(StoragePathError, match="already exist"):
        call(fake)
    assert not any(name in {"mkdir", "create"} for name, *_ in fake.calls)


def test_rejects_root_that_is_a_file():
    fake = FakeInspector(files=(ROOT,), volume="VOL-1")
    with pytest.raises(StoragePathError, match="already exist"):
        call(fake)


def test_rejects_reparse_point_in_existing_root_ancestry():
    fake = FakeInspector(
        directories=(ROOT, r"D:\GatewayStorage"),
        reparse=(r"D:\GatewayStorage",),
        volume="VOL-1",
    )
    with pytest.raises(StoragePathError, match="reparse-point"):
        call(fake)


def test_rejects_reparse_point_that_could_escape_approved_root():
    realtime = ntpath.join(ROOT, "raw_segments")
    fake = inspector(ROOT, reparse=(realtime,))
    with pytest.raises(StoragePathError, match="reparse-point"):
        call(fake)


def test_rejects_volume_identity_mismatch():
    with pytest.raises(StoragePathError, match="volume identity"):
        call(inspector(volume="OTHER"), expected_volume_identity="VOL-1")


def test_rejects_legacy_database_alias():
    # Keep the test root outside the repository so this reaches the explicit
    # forbidden-database alias guard rather than the earlier root-separation gate.
    validation_root = r"E:\GatewayStorage\LegacyAliasCase"
    fake = inspector(validation_root)
    forbidden = ntpath.join(validation_root, "storage_raw.sqlite3")
    with pytest.raises(StoragePathError, match="forbidden"):
        call(fake, approved_root=validation_root, forbidden_database_paths=(forbidden,))


def test_rejects_storage_root_inside_forbidden_legacy_root():
    forbidden_root = r"E:\LegacyStorage"
    candidate_root = ntpath.join(forbidden_root, "Futures")
    fake = inspector(candidate_root)
    forbidden_database = ntpath.join(forbidden_root, "market_raw.sqlite3")
    with pytest.raises(StoragePathError, match="forbidden"):
        call(
            fake,
            approved_root=candidate_root,
            forbidden_database_paths=(forbidden_database,),
        )


@pytest.mark.parametrize(
    "path",
    [ntpath.join(ROOT, "..", "Sibling"), ntpath.join(ROOT, ".", "Futures")],
)
def test_rejects_dot_segments_before_path_normalization(path):
    with pytest.raises(StoragePathError, match="dot-segment"):
        call(inspector(), approved_root=path)


def test_existing_database_is_reported_but_not_opened():
    db = ntpath.join(ROOT, "storage_raw.sqlite3")
    fake = inspector(files=(db,))
    result = call(fake)
    assert result.database_exists is True
    assert result.state is StorageTargetState.EXISTS_REQUIRES_GATE_A
    # The fake inspector only records metadata probes; no API can open SQLite.
    assert all(name in {"is_directory", "exists", "is_reparse_point", "volume_identity"}
               for name, *_ in fake.calls)
    assert not any(name in {"open", "sqlite_open", "connect", "create", "write"}
                   for name, *_ in fake.calls)


def test_path_policy_performs_no_filesystem_mutation_or_sqlite_open():
    fake = inspector()
    call(fake)
    assert all(name in {"is_directory", "exists", "is_reparse_point", "volume_identity"} for name, *_ in fake.calls)


def test_realtime_root_must_be_directory_if_present():
    realtime = ntpath.join(ROOT, "raw_segments")
    fake = inspector(files=(realtime,))
    with pytest.raises(StoragePathError, match="realtime_root"):
        call(fake)


def test_database_path_case_insensitive_alias_is_rejected():
    fake = inspector()
    alias = ntpath.join(ROOT.upper(), "STORAGE_RAW.SQLITE3")
    with pytest.raises(StoragePathError, match="forbidden"):
        call(fake, forbidden_database_paths=(alias,))


def test_database_and_segment_paths_cannot_be_overridden_independently():
    fake = inspector()
    with pytest.raises(TypeError):
        call(fake, database_path=ntpath.join(ROOT, "alternate.sqlite3"))
    with pytest.raises(TypeError):
        call(fake, realtime_root=ntpath.join(ROOT, "alternate_segments"))
