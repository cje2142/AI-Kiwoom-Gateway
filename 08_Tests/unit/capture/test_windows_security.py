from __future__ import annotations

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


@pytest.mark.parametrize("sid", [security_sid for security_sid in ("S-1-5-18", "S-1-5-32-544")])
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
    r"\\\\server\\share",
    r"\\\\?\\C:\\device",
    r"\\\\.\\PhysicalDrive0",
    r"C:relative\\install",
    r"C:\\root:stream",
    "C:\\root\\bad\x00path",
])
def test_windows_install_root_rejects_unsafe_path_forms(monkeypatch, path):
    monkeypatch.setattr(security.sys, "platform", "win32")
    with pytest.raises(security.WindowsSecurityError):
        security._assert_absolute_local_path(path)


def test_directory_evidence_reads_identity_and_acl_from_same_handle(monkeypatch, tmp_path):
    policy = _policy()
    handle = object()
    calls = []

    monkeypatch.setattr(security, "_open_handle", lambda *_args, **_kwargs: ("kernel", handle))
    identity = security.FileIdentity(7, "a" * 32)
    monkeypatch.setattr(
        security, "_read_handle_identity",
        lambda kernel, opened: calls.append(("identity", kernel, opened)) or (identity, 0),
    )
    monkeypatch.setattr(
        security, "_read_acl_from_handle",
        lambda opened: calls.append(("acl", opened)) or _acl(),
    )
    monkeypatch.setattr(security, "_close_handle", lambda kernel, opened: calls.append(("close", kernel, opened)))

    result = security._read_directory_evidence(tmp_path, policy)
    assert result == (identity, _acl())
    assert calls == [
        ("identity", "kernel", handle),
        ("acl", handle),
        ("identity", "kernel", handle),
        ("close", "kernel", handle),
    ]


def test_directory_evidence_rejects_identity_change_on_same_handle(monkeypatch, tmp_path):
    policy = _policy()
    handle = object()
    before = security.FileIdentity(7, "a" * 32)
    after = security.FileIdentity(7, "b" * 32)
    identities = iter(((before, 0), (after, 0)))
    monkeypatch.setattr(security, "_open_handle", lambda *_args, **_kwargs: ("kernel", handle))
    monkeypatch.setattr(security, "_read_handle_identity", lambda *_args: next(identities))
    monkeypatch.setattr(security, "_read_acl_from_handle", lambda _handle: _acl())
    monkeypatch.setattr(security, "_close_handle", lambda *_args: None)
    with pytest.raises(security.WindowsSecurityError, match="identity changed"):
        security._read_directory_evidence(tmp_path, policy)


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


def test_directory_evidence_reads_identity_and_acl_from_same_handle(monkeypatch, tmp_path):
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
    result = security._read_directory_evidence(tmp_path, policy)
    assert result == (identity, _acl())
    assert calls == [
        ("identity", "kernel", handle),
        ("acl", handle),
        ("identity", "kernel", handle),
        ("close", "kernel", handle),
    ]


def test_directory_evidence_rejects_identity_change_on_same_handle(monkeypatch, tmp_path):
    policy = _policy()
    handle = object()
    before = security.FileIdentity(7, "a" * 32)
    after = security.FileIdentity(7, "b" * 32)
    identities = iter(((before, 0), (after, 0)))
    monkeypatch.setattr(security, "_open_handle", lambda *_args, **_kwargs: ("kernel", handle))
    monkeypatch.setattr(security, "_read_handle_identity", lambda *_args: next(identities))
    monkeypatch.setattr(security, "_read_acl_from_handle", lambda _handle: _acl())
    monkeypatch.setattr(security, "_close_handle", lambda *_args: None)
    with pytest.raises(security.WindowsSecurityError, match="identity changed"):
        security._read_directory_evidence(tmp_path, policy)
