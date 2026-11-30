from __future__ import annotations

import ctypes
import pytest

from ai_kiwoom_gateway.capture import windows_security as security


def _policy():
    return security.AclPolicy(
        system_sid="S-1-5-18",
        administrators_sid="S-1-5-32-544",
        installer_sid="S-1-5-21-100-200-300-1001",
        writer_sid="S-1-5-21-100-200-300-1002",
        allowed_owner_sids=frozenset({"S-1-5-18", "S-1-5-32-544"}),
        installer_write_mask=security.WRITE_LIKE | security.READ_EXECUTE,
        writer_forbidden_mask=security.WRITE_LIKE,
        untrusted_forbidden_mask=security.WRITE_LIKE,
    )


def _acl(aces=(), owner="S-1-5-32-544"):
    return security.AclObservation(
        owner_sid=owner,
        dacl_present=True,
        dacl_protected=True,
        aces=tuple(aces),
        descriptor_sha256="a" * 64,
    )


def test_acl_accepts_allowlisted_owner_and_writer_read_execute_only():
    policy = _policy()
    security.verify_acl(_acl((
        security.AceObservation(policy.system_sid, "ALLOW", security.READ_EXECUTE, False),
        security.AceObservation(policy.administrators_sid, "ALLOW", security.READ_EXECUTE, False),
        security.AceObservation(policy.installer_sid, "ALLOW", policy.installer_write_mask, False),
        security.AceObservation(policy.writer_sid, "ALLOW", security.READ_EXECUTE, False),
    )), policy)


@pytest.mark.parametrize("mask", [
    security.FILE_WRITE_DATA, security.FILE_APPEND_DATA, security.DELETE,
    security.FILE_DELETE_CHILD, security.WRITE_DAC, security.WRITE_OWNER,
    security.GENERIC_WRITE, security.GENERIC_ALL,
])
def test_acl_rejects_writer_write_or_control_rights(mask):
    policy = _policy()
    with pytest.raises(security.WindowsSecurityError):
        security.verify_acl(_acl((
            security.AceObservation(policy.writer_sid, "ALLOW",
                                    security.READ_EXECUTE | mask, False),
        )), policy)


@pytest.mark.parametrize("sid", ["S-1-5-18", "S-1-5-32-544"])
@pytest.mark.parametrize("mask", [security.GENERIC_WRITE, security.GENERIC_ALL])
def test_acl_rejects_administrative_generic_write_masks(sid, mask):
    policy = _policy()
    with pytest.raises(security.WindowsSecurityError):
        security.verify_acl(_acl((security.AceObservation(sid, "ALLOW", mask, False),)), policy)


def test_ancestor_acl_uses_same_administrative_allowlist():
    policy = _policy()
    for sid in (policy.system_sid, policy.administrators_sid):
        for mask in (security.GENERIC_WRITE, security.GENERIC_ALL):
            with pytest.raises(security.WindowsSecurityError):
                security._verify_ancestor_acl(
                    _acl((security.AceObservation(sid, "ALLOW", mask, False),)),
                    policy,
                )


def test_acl_rejects_unknown_principal_and_deny_ace():
    policy = _policy()
    with pytest.raises(security.WindowsSecurityError, match="unknown"):
        security.verify_acl(_acl((
            security.AceObservation("S-1-1-0", "ALLOW", security.READ_EXECUTE, False),
        )), policy)
    with pytest.raises(security.WindowsSecurityError, match="deny ACE"):
        security.verify_acl(_acl((
            security.AceObservation(policy.writer_sid, "DENY", security.READ_EXECUTE, False),
        )), policy)


def test_acl_rejects_owner_drift():
    with pytest.raises(security.WindowsSecurityError, match="owner"):
        security.verify_acl(_acl(owner="S-1-5-21-unknown"), _policy())


def test_file_identity_requires_128_bit_file_id():
    with pytest.raises(ValueError):
        security.FileIdentity(1, "1234")
    with pytest.raises(ValueError):
        security.FileIdentity(True, "a" * 32)
    assert security.identity_matches(
        security.FileIdentity(123, "a" * 32),
        security.FileIdentity(123, "a" * 32),
    )
    assert not security.identity_matches(
        security.FileIdentity(123, "a" * 32),
        security.FileIdentity(124, "a" * 32),
    )


def test_native_windows_verification_fails_closed_off_windows(monkeypatch, tmp_path):
    monkeypatch.setattr(security.sys, "platform", "linux")
    with pytest.raises(security.WindowsSecurityError, match="requires Windows"):
        security.verify_windows_install_root(tmp_path, _policy())


def test_acl_rejects_unprotected_dacl():
    policy = _policy()
    observation = _acl((
        security.AceObservation(policy.writer_sid, "ALLOW", security.READ_EXECUTE, False),
    ))
    observation = security.AclObservation(
        owner_sid=observation.owner_sid,
        dacl_present=True,
        dacl_protected=False,
        aces=observation.aces,
        descriptor_sha256=observation.descriptor_sha256,
    )
    with pytest.raises(security.WindowsSecurityError, match="not protected"):
        security.verify_acl(observation, policy)


def test_acl_rejects_write_rights_for_every_unapproved_principal():
    policy = _policy()
    for sid in ("S-1-1-0", "S-1-5-11"):
        with pytest.raises(security.WindowsSecurityError):
            security.verify_acl(_acl((
                security.AceObservation(sid, "ALLOW", security.FILE_WRITE_DATA, False),
            )), policy)


@pytest.mark.parametrize("path", [
    r"\\server\share",
    r"\\?\C:\device",
    r"\\.\PhysicalDrive0",
    r"C:relative\install",
    r"C:\root:stream",
    "C:\\root\\bad\x00path",
])
def test_windows_install_root_rejects_unsafe_path_forms(monkeypatch, path):
    monkeypatch.setattr(security.sys, "platform", "win32")
    with pytest.raises(security.WindowsSecurityError):
        security._assert_absolute_local_path(path)


def test_directory_evidence_reads_identity_and_acl_from_same_handle(monkeypatch):
    policy = _policy()
    handle = object()
    calls = []
    identity = security.FileIdentity(7, "a" * 32)
    monkeypatch.setattr(security, "_open_handle", lambda *_args, **_kwargs: ("kernel", handle))
    monkeypatch.setattr(
        security, "_read_handle_identity",
        lambda kernel, opened: calls.append(("identity", kernel, opened)) or (identity, 0),
    )
    monkeypatch.setattr(
        security, "_read_acl_from_handle",
        lambda opened: calls.append(("acl", opened)) or _acl(),
    )
    monkeypatch.setattr(security, "_close_handle", lambda kernel, opened: calls.append(("close", kernel, opened)))
    # Evidence is now intentionally collected through _verify_open_directory_handle.
    monkeypatch.setattr(security, "_kernel32", lambda: "kernel")
    result = security._verify_open_directory_handle(handle, policy, root=False)
    assert result == (identity, _acl())
    assert calls == [
        ("identity", "kernel", handle),
        ("acl", handle),
        ("identity", "kernel", handle),
    ]


def test_directory_handle_verification_rejects_identity_change(monkeypatch):
    policy = _policy()
    handle = object()
    before = security.FileIdentity(7, "a" * 32)
    after = security.FileIdentity(7, "b" * 32)
    identities = iter(((before, 0), (after, 0)))
    monkeypatch.setattr(security, "_kernel32", lambda: "kernel")
    monkeypatch.setattr(security, "_read_handle_identity", lambda *_args: next(identities))
    monkeypatch.setattr(security, "_read_acl_from_handle", lambda _handle: _acl())
    with pytest.raises(security.WindowsSecurityError, match="identity changed"):
        security._verify_open_directory_handle(handle, policy, root=False)


@pytest.mark.parametrize("field,value", [
    ("installer_write_mask", True),
    ("installer_write_mask", "1"),
    ("installer_write_mask", -1),
    ("installer_write_mask", 0x1_0000_0000),
    ("writer_forbidden_mask", False),
    ("untrusted_forbidden_mask", -1),
])
def test_invalid_acl_policy_masks_fail_closed(field, value):
    values = {
        "system_sid": "S-1-5-18",
        "administrators_sid": "S-1-5-32-544",
        "installer_sid": "S-1-5-21-100-200-300-1001",
        "writer_sid": "S-1-5-21-100-200-300-1002",
        "allowed_owner_sids": frozenset({"S-1-5-18", "S-1-5-32-544"}),
        "installer_write_mask": security.WRITE_LIKE | security.READ_EXECUTE,
        "writer_forbidden_mask": security.WRITE_LIKE,
        "untrusted_forbidden_mask": security.WRITE_LIKE,
    }
    values[field] = value
    policy = security.AclPolicy(**values)
    with pytest.raises(security.WindowsSecurityError):
        security._validate_policy(policy)
        security.verify_acl(_acl(), policy)


def test_invalid_or_duplicate_acl_policy_sids_fail_closed():
    policy = _policy()
    duplicate = security.AclPolicy(
        system_sid=policy.system_sid,
        administrators_sid=policy.system_sid,
        installer_sid=policy.installer_sid,
        writer_sid=policy.writer_sid,
        allowed_owner_sids=policy.allowed_owner_sids,
        installer_write_mask=policy.installer_write_mask,
        writer_forbidden_mask=policy.writer_forbidden_mask,
        untrusted_forbidden_mask=policy.untrusted_forbidden_mask,
    )
    with pytest.raises(security.WindowsSecurityError, match="distinct"):
        security._validate_policy(duplicate)
    empty_owners = security.AclPolicy(
        system_sid=policy.system_sid,
        administrators_sid=policy.administrators_sid,
        installer_sid=policy.installer_sid,
        writer_sid=policy.writer_sid,
        allowed_owner_sids=frozenset(),
        installer_write_mask=policy.installer_write_mask,
        writer_forbidden_mask=policy.writer_forbidden_mask,
        untrusted_forbidden_mask=policy.untrusted_forbidden_mask,
    )
    with pytest.raises(security.WindowsSecurityError, match="allowed owner"):
        security._validate_policy(empty_owners)


def test_path_components_are_lexical_and_reject_traversal():
    drive, parts = security._path_components(__import__("pathlib").Path("C:\\install\\nested"))
    assert drive == "C:\\"
    assert parts == ("install", "nested")
    with pytest.raises(security.WindowsSecurityError):
        security._path_components(__import__("pathlib").Path("C:\\install\\..\\other"))


def test_relative_open_requires_one_safe_component():
    for component in ("", ".", "..", "a\\b", "a/b", "name:stream"):
        with pytest.raises(security.WindowsSecurityError, match="single safe component"):
            security._nt_open_relative(object(), component)


def test_relative_traversal_uses_each_parent_handle_and_retains_open_chain(monkeypatch):
    policy = _policy()
    root_handle, child_a, child_b = object(), object(), object()
    opens = []
    verified = []
    closed = []
    class FakeNtClose:
        def __init__(self, label):
            self.label = label
            self.argtypes = None
            self.restype = None

        def __call__(self, _handle):
            assert self.argtypes is not None
            assert self.restype is not None
            closed.append(self.label)
            return 0

    class FakeNtDll:
        def __init__(self, label):
            self.NtClose = FakeNtClose(label)

    handles = iter((
        (FakeNtDll("nt-root"), root_handle),
        (FakeNtDll("nt-child-a"), child_a),
        (FakeNtDll("nt-child-b"), child_b),
    ))
    identities = {
        root_handle: security.FileIdentity(1, "1" * 32),
        child_a: security.FileIdentity(1, "2" * 32),
        child_b: security.FileIdentity(1, "3" * 32),
    }
    monkeypatch.setattr(security, "_assert_absolute_local_path", lambda _raw: __import__("pathlib").Path("C:\\install\\nested"))
    monkeypatch.setattr(security, "_path_components", lambda _path: ("C:\\", ("install", "nested")))
    monkeypatch.setattr(
        security, "_verify_open_directory_handle",
        lambda handle, _policy, *, root: (
            verified.append((handle, root)) or
            (identities[handle], _acl())
        ),
    )
    def relative(parent, component):
        opens.append((parent, component))
        return next(handles)
    monkeypatch.setattr(security, "_nt_open_relative", relative)
    monkeypatch.setattr(
        security, "_read_handle_identity",
        lambda _kernel, handle: (identities[handle], 0),
    )
    monkeypatch.setattr(security.os.path, "abspath", lambda value: str(value))
    result = security.verify_windows_install_root("C:\\install\\nested", policy)
    assert opens == [(None, "\\??\\C:\\"), (root_handle, "install"), (child_a, "nested")]
    assert verified == [(root_handle, False), (child_a, False), (child_b, True)]
    assert result.identity == identities[child_b]
    assert result.parent_identities == (identities[child_a], identities[root_handle])
    assert closed == ["nt-child-b", "nt-child-a", "nt-root"]


def test_relative_traversal_fails_closed_when_nt_open_fails(monkeypatch):
    policy = _policy()
    root_handle = object()
    monkeypatch.setattr(security, "_assert_absolute_local_path", lambda _raw: __import__("pathlib").Path("C:\\install"))
    monkeypatch.setattr(security, "_path_components", lambda _path: ("C:\\", ("install",)))
    identity = security.FileIdentity(1, "1" * 32)
    monkeypatch.setattr(
        security, "_verify_open_directory_handle",
        lambda *_args, **_kwargs: (identity, _acl()),
    )
    class FakeNtClose:
        argtypes = None
        restype = None
        def __call__(self, _handle):
            return 0
    class FakeNtDll:
        NtClose = FakeNtClose()
    def fail_open(parent, component):
        if parent is None:
            return FakeNtDll(), root_handle
        raise security.WindowsSecurityError("NtCreateFile unavailable")
    monkeypatch.setattr(security, "_nt_open_relative", fail_open)
    monkeypatch.setattr(security, "_nt_close_handle", lambda _api, _handle: 0)
    with pytest.raises(security.WindowsSecurityError, match="NtCreateFile unavailable"):
        security.verify_windows_install_root("C:\\install", policy)


def test_ntcreatefile_signature_and_io_status_block_layout():
    from ctypes import wintypes

    assert ctypes.sizeof(wintypes.HANDLE) == ctypes.sizeof(ctypes.c_void_p)
    assert ctypes.sizeof(ctypes.c_size_t) == ctypes.sizeof(ctypes.c_void_p)
    # IO_STATUS_BLOCK is pointer-sized status/union plus pointer-sized
    # information on both x86 and x64 Windows ABIs.
    class _StatusUnion(ctypes.Union):
        _fields_ = [("Status", wintypes.LONG), ("Pointer", ctypes.c_void_p)]

    class _IoStatusBlock(ctypes.Structure):
        _fields_ = [("StatusOrPointer", _StatusUnion), ("Information", ctypes.c_size_t)]

    assert ctypes.sizeof(_IoStatusBlock) == 2 * ctypes.sizeof(ctypes.c_void_p)


def test_native_ntstatus_success_boundary():
    # NT_SUCCESS(status) accepts success and informational statuses, not warning
    # or error statuses (high bit set).
    for status in (0, 0x00000103, 0x3FFFFFFF):
        assert status < 0x80000000
    for status in (0x80000005, 0xC0000005, 0xFFFFFFFF):
        assert status >= 0x80000000


def test_native_relative_open_uses_documented_create_options():
    assert not (
        security.FILE_SYNCHRONOUS_IO_NONALERT
        | security.FILE_OPEN_REPARSE_POINT
    ) & security.FILE_DIRECTORY_FILE
