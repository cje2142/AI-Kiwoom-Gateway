"""Fail-closed Windows filesystem identity and ACL observation.

This module is deliberately an observation/verification layer only. It never
changes ACLs, creates identities, grants rights, or modifies installation
roots. A successful result requires native Windows APIs and explicit policy
identities supplied by an independently authenticated deployment context.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path


class WindowsSecurityError(RuntimeError):
    """Windows filesystem security evidence is unavailable or unacceptable."""


@dataclass(frozen=True, slots=True)
class FileIdentity:
    volume_serial: int
    file_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.volume_serial, int) or self.volume_serial < 0:
            raise ValueError("volume serial is invalid")
        if not isinstance(self.file_id, str) or not re.fullmatch(r"[0-9a-f]{32}", self.file_id):
            raise ValueError("128-bit file ID must be 32 lowercase hexadecimal characters")


@dataclass(frozen=True, slots=True)
class AceObservation:
    sid: str
    ace_type: str
    mask: int
    inherited: bool


@dataclass(frozen=True, slots=True)
class AclPolicy:
    system_sid: str
    administrators_sid: str
    installer_sid: str
    writer_sid: str
    allowed_owner_sids: frozenset[str]
    installer_write_mask: int
    writer_forbidden_mask: int
    untrusted_forbidden_mask: int
    reject_deny_aces: bool = True


@dataclass(frozen=True, slots=True)
class AclObservation:
    owner_sid: str
    dacl_present: bool
    dacl_protected: bool
    aces: tuple[AceObservation, ...]
    descriptor_sha256: str


@dataclass(frozen=True, slots=True)
class VerifiedDirectory:
    canonical_path: str
    identity: FileIdentity
    acl: AclObservation
    parent_identities: tuple[FileIdentity, ...]


@dataclass(frozen=True, slots=True)
class AuthenticatedWindowsRootBinding:
    """Root binding supplied by an independently authenticated deployment bootstrap.

    This value object does not authenticate itself. Its creator must bind all
    fields to the approved offline Trust Root before passing it to Writer.
    """

    install_root_id: str
    inventory_filesystem_identity: str
    expected_identity: FileIdentity
    acl_policy: AclPolicy

    def __post_init__(self) -> None:
        if not isinstance(self.install_root_id, str) or not self.install_root_id.strip():
            raise ValueError("authenticated install_root_id is required")
        if not isinstance(self.inventory_filesystem_identity, str) or not self.inventory_filesystem_identity.strip():
            raise ValueError("authenticated inventory filesystem identity is required")
        if not isinstance(self.expected_identity, FileIdentity):
            raise ValueError("authenticated Windows file identity is required")
        if not isinstance(self.acl_policy, AclPolicy):
            raise ValueError("authenticated Windows ACL policy is required")


# Windows access masks (standard + file-specific rights).
FILE_READ_DATA = 0x0001
FILE_WRITE_DATA = 0x0002
FILE_APPEND_DATA = 0x0004
FILE_READ_EA = 0x0008
FILE_WRITE_EA = 0x0010
FILE_EXECUTE = 0x0020
FILE_DELETE_CHILD = 0x0040
FILE_READ_ATTRIBUTES = 0x0080
FILE_WRITE_ATTRIBUTES = 0x0100
DELETE = 0x00010000
READ_CONTROL = 0x00020000
WRITE_DAC = 0x00040000
WRITE_OWNER = 0x00080000
SYNCHRONIZE = 0x00100000
GENERIC_ALL = 0x10000000
GENERIC_EXECUTE = 0x20000000
GENERIC_WRITE = 0x40000000
GENERIC_READ = 0x80000000
WRITE_LIKE = (
    FILE_WRITE_DATA | FILE_APPEND_DATA | FILE_WRITE_EA | FILE_WRITE_ATTRIBUTES
    | FILE_DELETE_CHILD | DELETE | WRITE_DAC | WRITE_OWNER
    | GENERIC_ALL | GENERIC_WRITE
)
READ_EXECUTE = (
    FILE_READ_DATA | FILE_READ_EA | FILE_EXECUTE | FILE_READ_ATTRIBUTES
    | READ_CONTROL | SYNCHRONIZE | GENERIC_READ | GENERIC_EXECUTE
)
REPARSE_ATTRIBUTE = 0x400


def _require_windows() -> None:
    if sys.platform != "win32":
        raise WindowsSecurityError("Windows native security inspection requires Windows")


def _winerror(operation: str) -> WindowsSecurityError:
    err = ctypes.get_last_error()
    return WindowsSecurityError(f"{operation} failed with Win32 error {err}")


def _open_handle(path: str, *, directory: bool = False, read_data: bool = False, read_control: bool = False):
    _require_windows()
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    create_file.restype = wintypes.HANDLE
    desired_access = 0x0080 | (READ_CONTROL if read_control else 0) | (0x80000000 if read_data else 0)
    share_read = 0x1
    share_write = 0x2
    share_delete = 0x4
    open_existing = 3
    backup_semantics = 0x02000000
    open_reparse_point = 0x00200000
    flags = open_reparse_point | (backup_semantics if directory else 0)
    handle = create_file(
        path, desired_access, share_read | share_write | share_delete,
        None, open_existing, flags, None,
    )
    invalid = ctypes.c_void_p(-1).value
    if handle == invalid:
        raise _winerror("CreateFileW")
    return kernel32, handle


def _close_handle(kernel32, handle) -> None:
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [ctypes.c_void_p]
    close_handle.restype = ctypes.c_int
    if not close_handle(handle):
        raise _winerror("CloseHandle")


def _read_file_identity(path: str, *, directory: bool = False) -> tuple[FileIdentity, int]:
    """Read volume serial + FILE_ID_128 from a no-follow Windows handle."""
    _require_windows()
    from ctypes import wintypes

    class FILE_ID_128(ctypes.Structure):
        _fields_ = [("Identifier", ctypes.c_ubyte * 16)]

    class FILE_ID_INFO(ctypes.Structure):
        _fields_ = [("VolumeSerialNumber", ctypes.c_ulonglong), ("FileId", FILE_ID_128)]

    class FILE_ATTRIBUTE_TAG_INFO(ctypes.Structure):
        _fields_ = [("FileAttributes", wintypes.DWORD), ("ReparseTag", wintypes.DWORD)]

    kernel32, handle = _open_handle(path, directory=directory)
    try:
        get_info = kernel32.GetFileInformationByHandleEx
        get_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        get_info.restype = wintypes.BOOL
        file_id_info = FILE_ID_INFO()
        # FileIdInfo = 18
        if not get_info(handle, 18, ctypes.byref(file_id_info), ctypes.sizeof(file_id_info)):
            raise _winerror("GetFileInformationByHandleEx(FileIdInfo)")
        tag_info = FILE_ATTRIBUTE_TAG_INFO()
        # FileAttributeTagInfo = 9
        if not get_info(handle, 9, ctypes.byref(tag_info), ctypes.sizeof(tag_info)):
            raise _winerror("GetFileInformationByHandleEx(FileAttributeTagInfo)")
        identity = FileIdentity(
            int(file_id_info.VolumeSerialNumber),
            bytes(file_id_info.FileId.Identifier).hex(),
        )
        return identity, int(tag_info.FileAttributes)
    finally:
        _close_handle(kernel32, handle)


def _sid_string(sid_pointer) -> str:
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    convert = advapi32.ConvertSidToStringSidW
    convert.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]
    convert.restype = ctypes.c_int
    value = ctypes.c_wchar_p()
    if not convert(sid_pointer, ctypes.byref(value)):
        raise _winerror("ConvertSidToStringSidW")
    if not value.value:
        raise WindowsSecurityError("SID conversion returned an empty SID")
    try:
        return value.value
    finally:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        local_free = kernel32.LocalFree
        local_free.argtypes = [ctypes.c_void_p]
        local_free.restype = ctypes.c_void_p
        local_free(ctypes.cast(value, ctypes.c_void_p))


def _read_acl(path: str) -> AclObservation:
    """Read owner and DACL using GetSecurityInfo; absent/null DACL is rejected."""
    _require_windows()
    from ctypes import wintypes

    kernel32, handle = _open_handle(path, directory=True, read_control=True)
    try:
        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
        get_security = advapi32.GetSecurityInfo
        get_security.argtypes = [
            wintypes.HANDLE, ctypes.c_int, wintypes.DWORD,
            ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        get_security.restype = wintypes.DWORD
        owner = ctypes.c_void_p()
        group = ctypes.c_void_p()
        dacl = ctypes.c_void_p()
        sacl = ctypes.c_void_p()
        descriptor = ctypes.c_void_p()
        result = get_security(
            handle, 1, 0x1 | 0x4, ctypes.byref(owner), ctypes.byref(group),
            ctypes.byref(dacl), ctypes.byref(sacl), ctypes.byref(descriptor),
        )
        if result != 0:
            raise WindowsSecurityError(f"GetSecurityInfo failed with Win32 error {result}")
        try:
            if not descriptor.value or not owner.value:
                raise WindowsSecurityError("security descriptor or owner SID is unavailable")
            if not dacl.value:
                raise WindowsSecurityError("NULL or absent DACL is not acceptable")
            owner_sid = _sid_string(owner)
            is_valid = advapi32.IsValidAcl
            is_valid.argtypes = [ctypes.c_void_p]
            is_valid.restype = wintypes.BOOL
            if not is_valid(dacl):
                raise WindowsSecurityError("DACL is malformed")
            raw = ctypes.string_at(dacl, 8)
            ace_count = int.from_bytes(raw[4:6], "little")
            if ace_count > 4096:
                raise WindowsSecurityError("DACL ACE count exceeds safety bound")
            aces: list[AceObservation] = []
            get_ace = advapi32.GetAce
            get_ace.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)]
            get_ace.restype = wintypes.BOOL
            for index in range(ace_count):
                ace_ptr = ctypes.c_void_p()
                if not get_ace(dacl, index, ctypes.byref(ace_ptr)):
                    raise _winerror("GetAce")
                header = ctypes.string_at(ace_ptr, 8)
                ace_type, flags = header[0], header[1]
                ace_size = int.from_bytes(header[2:4], "little")
                if ace_size < 8 or ace_size > 65535:
                    raise WindowsSecurityError("ACE size is invalid")
                # ACCESS_ALLOWED_ACE_TYPE / ACCESS_DENIED_ACE_TYPE only.
                # Object/callback/mandatory-label/unknown ACE types fail closed.
                if ace_type not in (0, 1):
                    raise WindowsSecurityError(f"unsupported ACE type {ace_type}")
                mask = int.from_bytes(header[4:8], "little")
                sid_ptr = ctypes.c_void_p(ace_ptr.value + 8)
                sid = _sid_string(sid_ptr)
                aces.append(AceObservation(
                    sid=sid,
                    ace_type="ALLOW" if ace_type == 0 else "DENY",
                    mask=mask,
                    inherited=bool(flags & 0x10),
                ))
            control = ctypes.c_ushort()
            control_arg = wintypes.DWORD()
            get_control = advapi32.GetSecurityDescriptorControl
            get_control.argtypes = [
                ctypes.c_void_p, ctypes.POINTER(ctypes.c_ushort),
                ctypes.POINTER(wintypes.DWORD),
            ]
            get_control.restype = wintypes.BOOL
            if not get_control(descriptor, ctypes.byref(control), ctypes.byref(control_arg)):
                raise _winerror("GetSecurityDescriptorControl")
            protected = bool(control.value & 0x1000)
            get_length = advapi32.GetSecurityDescriptorLength
            get_length.argtypes = [ctypes.c_void_p]
            get_length.restype = wintypes.DWORD
            descriptor_length = int(get_length(descriptor))
            if descriptor_length <= 0 or descriptor_length > 1024 * 1024:
                raise WindowsSecurityError("security descriptor length is invalid")
            descriptor_digest = hashlib.sha256(
                ctypes.string_at(descriptor, descriptor_length)
            ).hexdigest()
            return AclObservation(
                owner_sid=owner_sid,
                dacl_present=True,
                dacl_protected=protected,
                aces=tuple(aces),
                descriptor_sha256=descriptor_digest,
            )
        finally:
            if descriptor.value:
                local_free = kernel32.LocalFree
                local_free.argtypes = [ctypes.c_void_p]
                local_free.restype = ctypes.c_void_p
                local_free(descriptor)
    finally:
        _close_handle(kernel32, handle)


def verify_acl(observation: AclObservation, policy: AclPolicy) -> None:
    """Conservatively verify owner and every allow/deny ACE against explicit SIDs."""
    if observation.owner_sid not in policy.allowed_owner_sids:
        raise WindowsSecurityError("installation root owner SID is not allowlisted")
    if not observation.dacl_present:
        raise WindowsSecurityError("DACL is unavailable")
    if not observation.dacl_protected:
        raise WindowsSecurityError("DACL is not protected from inherited ACE drift")
    # SYSTEM and Administrators receive only the explicit installer mask;
    # never treat GENERIC_ALL/GENERIC_WRITE as acceptable by default.
    allowed = {
        policy.system_sid: policy.installer_write_mask,
        policy.administrators_sid: policy.installer_write_mask,
        policy.installer_sid: policy.installer_write_mask,
        policy.writer_sid: READ_EXECUTE,
    }
    seen_aces: set[tuple[str, str, int, bool]] = set()
    for ace in observation.aces:
        ace_key = (ace.sid, ace.ace_type, ace.mask, ace.inherited)
        if ace_key in seen_aces:
            raise WindowsSecurityError("duplicate ACL ACE detected")
        seen_aces.add(ace_key)
        if ace.sid not in allowed:
            raise WindowsSecurityError(f"unknown ACL principal: {ace.sid}")
        if ace.ace_type == "DENY" and policy.reject_deny_aces:
            raise WindowsSecurityError("deny ACE present; explicit policy review required")
        if ace.ace_type != "ALLOW":
            raise WindowsSecurityError("unsupported ACE semantics")
        if ace.mask & ~int(allowed[ace.sid]):
            principal = "Writer" if ace.sid == policy.writer_sid else ace.sid
            raise WindowsSecurityError(f"{principal} ACL principal grants rights outside its allowlist")


def _assert_no_reparse_path(path: Path) -> tuple[FileIdentity, ...]:
    """Check each component using a no-follow handle and retain its file ID."""
    _require_windows()
    absolute = Path(os.path.abspath(path))
    parts = list(reversed([absolute, *absolute.parents]))
    identities: list[FileIdentity] = []
    for item in parts:
        identity, attributes = _read_file_identity(str(item), directory=True)
        if attributes & REPARSE_ATTRIBUTE:
            raise WindowsSecurityError(f"reparse point in install-root ancestry: {item}")
        identities.append(identity)
    return tuple(identities)


def _verify_ancestor_acl(observation: AclObservation, policy: AclPolicy) -> None:
    """Ancestors must not grant write/control rights to Writer or unknown SIDs."""
    if observation.owner_sid not in policy.allowed_owner_sids:
        raise WindowsSecurityError("ancestor directory owner SID is not allowlisted")
    if not observation.dacl_present or not observation.dacl_protected:
        raise WindowsSecurityError("ancestor directory DACL is absent or inheritable")
    verify_acl(observation, policy)
    allowed = {
        policy.system_sid: policy.installer_write_mask,
        policy.administrators_sid: policy.installer_write_mask,
        policy.installer_sid: policy.installer_write_mask,
        policy.writer_sid: READ_EXECUTE,
    }
    for ace in observation.aces:
        if ace.sid not in allowed:
            raise WindowsSecurityError(f"unknown ancestor ACL principal: {ace.sid}")
        if ace.ace_type != "ALLOW":
            raise WindowsSecurityError("deny or unsupported ancestor ACE is not accepted")
        if ace.mask & ~allowed[ace.sid]:
            raise WindowsSecurityError("ancestor ACL grants rights outside allowlist")
        if ace.sid == policy.writer_sid and ace.mask & policy.writer_forbidden_mask:
            raise WindowsSecurityError("Writer can modify an ancestor directory")


def verify_windows_install_root(path: str | os.PathLike[str], policy: AclPolicy) -> VerifiedDirectory:
    """Verify root and ancestors; failures never degrade into diagnostic PASS."""
    _require_windows()
    raw = os.fspath(path)
    if not isinstance(raw, str) or not raw:
        raise WindowsSecurityError("install root path is invalid")
    for sid in (
        policy.system_sid, policy.administrators_sid, policy.installer_sid,
        policy.writer_sid, *tuple(policy.allowed_owner_sids),
    ):
        if not isinstance(sid, str) or not re.fullmatch(r"S-1-(?:[0-9]+-)*[0-9]+", sid):
            raise WindowsSecurityError("ACL policy contains an invalid or missing SID")
    if policy.installer_write_mask < 0 or policy.writer_forbidden_mask < 0:
        raise WindowsSecurityError("ACL policy access masks must be non-negative")
    if raw.startswith(("\\\\", "\\\\?\\", "\\\\.\\")):
        raise WindowsSecurityError("UNC/device namespace paths are prohibited")
    if re.match(r"^[A-Za-z]:[^\\/]", raw):
        raise WindowsSecurityError("drive-relative paths are prohibited")
    drive_absolute = bool(re.match(r"^[A-Za-z]:[\\/]", raw))
    path_without_drive = raw[2:] if drive_absolute else raw
    if ":" in path_without_drive:
        raise WindowsSecurityError("alternate data stream paths are prohibited")
    root = Path(raw)
    if not root.is_absolute():
        raise WindowsSecurityError("install root must be an absolute directory")
    if not os.path.lexists(raw):
        raise WindowsSecurityError("install root does not exist")
    # Never call resolve() for the trust decision: it follows links. Each
    # component is opened with FILE_FLAG_OPEN_REPARSE_POINT and inspected.
    identities = _assert_no_reparse_path(root)
    canonical_path = os.path.abspath(raw)
    root_identity, root_attributes = _read_file_identity(canonical_path, directory=True)
    if root_attributes & REPARSE_ATTRIBUTE:
        raise WindowsSecurityError("install root is a reparse point")
    if not (root_attributes & 0x10):
        raise WindowsSecurityError("install root is not a directory")
    acl = _read_acl(canonical_path)
    verify_acl(acl, policy)
    parents = list(Path(canonical_path).parents)
    for parent in parents:
        _verify_ancestor_acl(_read_acl(str(parent)), policy)
    root_after, attrs_after = _read_file_identity(canonical_path, directory=True)
    if attrs_after & REPARSE_ATTRIBUTE or not identity_matches(root_identity, root_after):
        raise WindowsSecurityError("install root identity changed during ACL verification")
    parent_ids_after = []
    for parent in parents:
        identity, attributes = _read_file_identity(str(parent), directory=True)
        if attributes & REPARSE_ATTRIBUTE:
            raise WindowsSecurityError("ancestor became a reparse point during verification")
        parent_ids_after.append(identity)
    original_parent_ids = list(reversed(identities[:-1]))
    if parent_ids_after != original_parent_ids:
        raise WindowsSecurityError("ancestor identity changed during ACL verification")
    return VerifiedDirectory(
        canonical_path=canonical_path,
        identity=root_identity,
        acl=acl,
        parent_identities=tuple(original_parent_ids),
    )


def identity_matches(first: FileIdentity, second: FileIdentity) -> bool:
    return first.volume_serial == second.volume_serial and first.file_id == second.file_id


def hash_open_file_stable(path: str | os.PathLike[str], *, maximum_bytes: int = 512 * 1024 * 1024) -> tuple[FileIdentity, str, int]:
    """Hash bytes read from a stable no-follow Windows handle."""
    _require_windows()
    if maximum_bytes < 0:
        raise ValueError("maximum_bytes must be non-negative")
    raw = os.fspath(path)
    kernel32, handle = _open_handle(raw, directory=False, read_data=True)
    try:
        from ctypes import wintypes

        class FILE_ID_128(ctypes.Structure):
            _fields_ = [("Identifier", ctypes.c_ubyte * 16)]

        class FILE_ID_INFO(ctypes.Structure):
            _fields_ = [("VolumeSerialNumber", ctypes.c_ulonglong), ("FileId", FILE_ID_128)]

        class FILE_ATTRIBUTE_TAG_INFO(ctypes.Structure):
            _fields_ = [("FileAttributes", wintypes.DWORD), ("ReparseTag", wintypes.DWORD)]

        get_info = kernel32.GetFileInformationByHandleEx
        get_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        get_info.restype = wintypes.BOOL

        def read_handle_identity() -> tuple[FileIdentity, int]:
            file_info = FILE_ID_INFO()
            tag_info = FILE_ATTRIBUTE_TAG_INFO()
            if not get_info(handle, 18, ctypes.byref(file_info), ctypes.sizeof(file_info)):
                raise _winerror("GetFileInformationByHandleEx(FileIdInfo)")
            if not get_info(handle, 9, ctypes.byref(tag_info), ctypes.sizeof(tag_info)):
                raise _winerror("GetFileInformationByHandleEx(FileAttributeTagInfo)")
            return (
                FileIdentity(
                    int(file_info.VolumeSerialNumber),
                    bytes(file_info.FileId.Identifier).hex(),
                ),
                int(tag_info.FileAttributes),
            )

        identity_before, attributes_before = read_handle_identity()
        if attributes_before & REPARSE_ATTRIBUTE:
            raise WindowsSecurityError("file is a reparse point")

        duplicate = wintypes.HANDLE()
        get_current_process = kernel32.GetCurrentProcess
        get_current_process.restype = wintypes.HANDLE
        current = get_current_process()
        duplicate_handle = kernel32.DuplicateHandle
        duplicate_handle.argtypes = [
            wintypes.HANDLE, wintypes.HANDLE, wintypes.HANDLE,
            ctypes.POINTER(wintypes.HANDLE), wintypes.DWORD, wintypes.BOOL, wintypes.DWORD,
        ]
        duplicate_handle.restype = wintypes.BOOL
        if not duplicate_handle(current, handle, current, ctypes.byref(duplicate), 0, False, 2):
            raise _winerror("DuplicateHandle")

        import msvcrt
        fd = msvcrt.open_osfhandle(int(duplicate.value), os.O_RDONLY | os.O_BINARY)
        with os.fdopen(fd, "rb", closefd=True) as stream:
            digest = hashlib.sha256()
            total = 0
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > maximum_bytes:
                    raise WindowsSecurityError("file exceeds configured hash size bound")
                digest.update(chunk)

        identity_after, attributes_after = read_handle_identity()
        if attributes_after & REPARSE_ATTRIBUTE or not identity_matches(identity_before, identity_after):
            raise WindowsSecurityError("file identity changed during hashing")
        path_identity, path_attributes = _read_file_identity(raw, directory=False)
        if path_attributes & REPARSE_ATTRIBUTE or not identity_matches(identity_before, path_identity):
            raise WindowsSecurityError("file path was replaced during hashing")
        return identity_before, digest.hexdigest(), total
    finally:
        _close_handle(kernel32, handle)
