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
        security.AceObservation("S-1-5-18", "ALLOW", security.READ_EXECUTE, False),
        security.AceObservation("S-1-5-32-544", "ALLOW", security.READ_EXECUTE, False),
        security.AceObservation("S-1-5-21-100-200-300-1001", "ALLOW",
                                policy.installer_write_mask, False),
        security.AceObservation("S-1-5-21-100-200-300-1002", "ALLOW",
                                security.READ_EXECUTE, False),
    )), policy)


@pytest.mark.parametrize("mask", [
    security.FILE_WRITE_DATA, security.FILE_APPEND_DATA, security.DELETE,
    security.FILE_DELETE_CHILD, security.WRITE_DAC, security.WRITE_OWNER,
    security.GENERIC_WRITE, security.GENERIC_ALL,
])
def test_acl_rejects_writer_write_or_control_rights(mask):
    policy = _policy()
    with pytest.raises(security.WindowsSecurityError, match="Writer"):
        security.verify_acl(_acl((
            security.AceObservation(policy.writer_sid, "ALLOW",
                                    security.READ_EXECUTE | mask, False),
        )), policy)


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
