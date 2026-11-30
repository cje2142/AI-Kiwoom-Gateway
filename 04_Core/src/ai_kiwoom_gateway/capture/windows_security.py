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
        if isinstance(self.volume_serial, bool) or not isinstance(self.volume_serial, int) or not 0 <= self.volume_serial <= 0xFFFFFFFFFFFFFFFF:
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


# Win32 access and attribute constants.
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
DIRECTORY_ATTRIBUTE = 0x10
FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
FILE_READ_ATTRIBUTES_ACCESS = 0x00000080
FILE_TRAVERSE_ACCESS = 0x00000020
FILE_READ_DATA_ACCESS = 0x80000000
FILE_SHARE_READ = 0x1
FILE_SHARE_WRITE = 0x2
FILE_SHARE_DELETE = 0x4
OPEN_EXISTING = 3
FILE_ID_INFO_CLASS = 18
FILE_ATTRIBUTE_TAG_INFO_CLASS = 9
SE_FILE_OBJECT = 1
OWNER_SECURITY_INFORMATION = 0x1
DACL_SECURITY_INFORMATION = 0x4
SE_DACL_PROTECTED = 0x1000

# Native NT definitions. RootDirectory is the already-verified parent HANDLE;
# ObjectName is a single child component, never a fully-qualified path.
OBJ_CASE_INSENSITIVE = 0x00000040
FILE_OPEN = 0x00000001
FILE_DIRECTORY_FILE = 0x00000001
FILE_SYNCHRONOUS_IO_NONALERT = 0x00000020
FILE_OPEN_REPARSE_POINT = 0x00200000
FILE_READ_ATTRIBUTES_NT = 0x00000080
FILE_READ_CONTROL_NT = 0x00020000
FILE_SHARE_READ_NT = 0x00000001
FILE_SHARE_WRITE_NT = 0x00000002
FILE_SHARE_DELETE_NT = 0x00000004
NT_SUCCESS_LIMIT = 0x80000000


def _require_windows() -> None:
    if sys.platform != "win32":
        raise WindowsSecurityError("Windows native security inspection requires Windows")


def _winerror(operation: str) -> WindowsSecurityError:
    return WindowsSecurityError(f"{operation} failed with Win32 error {ctypes.get_last_error()}")


def _kernel32():
    _require_windows()
    return ctypes.WinDLL("kernel32", use_last_error=True)


def _open_handle(path: str, *, directory: bool = False, read_data: bool = False):
    """Open an existing path without following its final reparse point."""
    from ctypes import wintypes

    kernel32 = _kernel32()
    create_file = kernel32.CreateFileW
    create_file.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    create_file.restype = wintypes.HANDLE
    access = FILE_READ_ATTRIBUTES_ACCESS | FILE_TRAVERSE_ACCESS | SYNCHRONIZE | (FILE_READ_DATA_ACCESS if read_data else 0)
    flags = FILE_FLAG_OPEN_REPARSE_POINT
    if directory:
        flags |= FILE_FLAG_BACKUP_SEMANTICS
    handle = create_file(
        path, access, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        None, OPEN_EXISTING, flags, None,
    )
    if handle == wintypes.HANDLE(-1).value:
        raise _winerror("CreateFileW")
    return kernel32, handle


def _close_handle(kernel32, handle) -> None:
    if not kernel32.CloseHandle(handle):
        raise _winerror("CloseHandle")


def _nt_close_handle(ntdll, handle) -> int:
    """Close an NtCreateFile handle with a pointer-sized HANDLE argument."""
    from ctypes import wintypes

    close_file = ntdll.NtClose
    close_file.argtypes = [wintypes.HANDLE]
    close_file.restype = wintypes.LONG
    return int(close_file(handle))


def _read_handle_identity(kernel32, handle) -> tuple[FileIdentity, int]:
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
    file_id_info = FILE_ID_INFO()
    if not get_info(handle, FILE_ID_INFO_CLASS, ctypes.byref(file_id_info), ctypes.sizeof(file_id_info)):
        raise _winerror("GetFileInformationByHandleEx(FileIdInfo)")
    tag_info = FILE_ATTRIBUTE_TAG_INFO()
    if not get_info(handle, FILE_ATTRIBUTE_TAG_INFO_CLASS, ctypes.byref(tag_info), ctypes.sizeof(tag_info)):
        raise _winerror("GetFileInformationByHandleEx(FileAttributeTagInfo)")
    return (
        FileIdentity(
            int(file_id_info.VolumeSerialNumber),
            bytes(file_id_info.FileId.Identifier).hex(),
        ),
        int(tag_info.FileAttributes),
    )


def _sid_string(advapi32, sid_pointer) -> str:
    from ctypes import wintypes

    convert = advapi32.ConvertSidToStringSidW
    convert.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    convert.restype = wintypes.BOOL
    value = wintypes.LPWSTR()
    if not convert(sid_pointer, ctypes.byref(value)):
        raise _winerror("ConvertSidToStringSidW")
    try:
        if not value.value:
            raise WindowsSecurityError("SID conversion returned an empty value")
        return value.value
    finally:
        kernel32 = _kernel32()
        local_free = kernel32.LocalFree
        local_free.argtypes = [wintypes.HLOCAL]
        local_free.restype = wintypes.HLOCAL
        local_free(value)


def _read_acl_from_handle(handle) -> AclObservation:
    """Read and parse owner/DACL from the same still-open directory handle."""
    from ctypes import wintypes

    kernel32 = _kernel32()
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
        handle, SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
        ctypes.byref(owner), ctypes.byref(group), ctypes.byref(dacl), ctypes.byref(sacl),
        ctypes.byref(descriptor),
    )
    if result != 0:
        raise WindowsSecurityError(f"GetSecurityInfo failed with Win32 error {result}")
    try:
        if not descriptor.value or not owner.value:
            raise WindowsSecurityError("security descriptor or owner SID is unavailable")
        if not dacl.value:
            raise WindowsSecurityError("NULL or absent DACL is not acceptable")
        owner_sid = _sid_string(advapi32, owner)
        is_valid = advapi32.IsValidAcl
        is_valid.argtypes = [ctypes.c_void_p]
        is_valid.restype = wintypes.BOOL
        if not is_valid(dacl):
            raise WindowsSecurityError("DACL is malformed")
        raw_acl_header = ctypes.string_at(dacl, 8)
        ace_count = int.from_bytes(raw_acl_header[4:6], "little")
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
            if ace_type not in (0, 1):
                raise WindowsSecurityError(f"unsupported ACE type {ace_type}")
            mask = int.from_bytes(header[4:8], "little")
            sid = _sid_string(advapi32, ctypes.c_void_p(ace_ptr.value + 8))
            aces.append(AceObservation(
                sid=sid,
                ace_type="ALLOW" if ace_type == 0 else "DENY",
                mask=mask,
                inherited=bool(flags & 0x10),
            ))
        control = ctypes.c_ushort()
        revision = wintypes.DWORD()
        get_control = advapi32.GetSecurityDescriptorControl
        get_control.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_ushort), ctypes.POINTER(wintypes.DWORD),
        ]
        get_control.restype = wintypes.BOOL
        if not get_control(descriptor, ctypes.byref(control), ctypes.byref(revision)):
            raise _winerror("GetSecurityDescriptorControl")
        protected = bool(control.value & SE_DACL_PROTECTED)
        get_length = advapi32.GetSecurityDescriptorLength
        get_length.argtypes = [ctypes.c_void_p]
        get_length.restype = wintypes.DWORD
        descriptor_length = int(get_length(descriptor))
        if descriptor_length <= 0 or descriptor_length > 1024 * 1024:
            raise WindowsSecurityError("security descriptor length is invalid")
        digest = hashlib.sha256(ctypes.string_at(descriptor, descriptor_length)).hexdigest()
        return AclObservation(owner_sid, True, protected, tuple(aces), digest)
    finally:
        if descriptor.value:
            local_free = kernel32.LocalFree
            local_free.argtypes = [wintypes.HLOCAL]
            local_free.restype = wintypes.HLOCAL
            local_free(descriptor)


def _allowed_acl_masks(policy: AclPolicy) -> dict[str, int]:
    """Share the exact principal-specific ACL policy used by Writer root checks."""
    administrative_mask = policy.installer_write_mask & ~(GENERIC_ALL | GENERIC_WRITE)
    return {
        policy.system_sid: administrative_mask,
        policy.administrators_sid: administrative_mask,
        policy.installer_sid: policy.installer_write_mask,
        policy.writer_sid: READ_EXECUTE,
    }


def _validate_policy(policy: AclPolicy) -> None:
    """Validate every security-policy input before opening any Windows object."""
    sids = (
        policy.system_sid, policy.administrators_sid, policy.installer_sid,
        policy.writer_sid, *tuple(policy.allowed_owner_sids),
    )
    if not policy.allowed_owner_sids:
        raise WindowsSecurityError("ACL policy must specify at least one allowed owner SID")
    if any(not isinstance(sid, str) or not re.fullmatch(r"S-1-(?:[0-9]+-)*[0-9]+", sid) for sid in sids):
        raise WindowsSecurityError("ACL policy contains an invalid or missing SID")
    if len({policy.system_sid, policy.administrators_sid, policy.installer_sid, policy.writer_sid}) != 4:
        raise WindowsSecurityError("ACL policy principals must be distinct")
    masks = (
        policy.installer_write_mask, policy.writer_forbidden_mask,
        policy.untrusted_forbidden_mask,
    )
    if any(isinstance(mask, bool) or not isinstance(mask, int) or mask < 0 or mask > 0xFFFFFFFF for mask in masks):
        raise WindowsSecurityError("ACL policy access masks must be unsigned 32-bit integers")
    if not isinstance(policy.reject_deny_aces, bool):
        raise WindowsSecurityError("ACL deny policy flag must be boolean")


def verify_acl(observation: AclObservation, policy: AclPolicy) -> None:
    """Conservatively verify owner and every allow/deny ACE against explicit SIDs."""
    _validate_policy(policy)
    if observation.owner_sid not in policy.allowed_owner_sids:
        raise WindowsSecurityError("installation root owner SID is not allowlisted")
    if not observation.dacl_present:
        raise WindowsSecurityError("DACL is unavailable")
    if not observation.dacl_protected:
        raise WindowsSecurityError("DACL is not protected from inherited ACE drift")
    allowed = _allowed_acl_masks(policy)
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
            raise WindowsSecurityError(f"ACL principal {ace.sid} grants rights outside its allowlist")


def _assert_absolute_local_path(raw: str) -> Path:
    if not raw or "\x00" in raw or any(ord(ch) < 32 for ch in raw):
        raise WindowsSecurityError("install root path is invalid")
    if raw.startswith("\\\\") or raw.startswith("\\\\?\\") or raw.startswith("\\\\.\\"):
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
    return root


def _path_components(root: Path) -> tuple[str, tuple[str, ...]]:
    """Return a drive root and lexical child components without resolving links."""
    raw = os.fspath(root)
    match = re.fullmatch(r"([A-Za-z]:)[\\/]+(.*)", raw)
    if not match:
        raise WindowsSecurityError("only drive-rooted local paths are supported")
    drive, tail = match.groups()
    components = tuple(part for part in re.split(r"[\\/]+", tail) if part)
    if any(part in (".", "..") for part in components):
        raise WindowsSecurityError("dot path components are prohibited")
    if any(":" in part or part.endswith((".", " ")) for part in components):
        raise WindowsSecurityError("ambiguous Windows path component")
    return drive + "\\", components


def _nt_open_relative(parent_handle, component: str):
    """Open one child relative to an already-verified directory HANDLE.

    NtCreateFile uses ObjectAttributes.RootDirectory=parent_handle. The final
    object is opened with FILE_OPEN_REPARSE_POINT (without the incompatible
    FILE_DIRECTORY_FILE option), then its attributes are read from that same
    handle and it is accepted only if it is a non-reparse directory.
    """

    from ctypes import wintypes

    if parent_handle is None:
        # The initial drive root must also be opened by NtCreateFile so every
        # RootDirectory used below is a native file handle.
        if not component.startswith("\\??\\") or "\x00" in component:
            raise WindowsSecurityError("native root name must be a fully-qualified NT path")
    elif not component or component in (".", "..") or "\\" in component or "/" in component or ":" in component:
        raise WindowsSecurityError("relative child name is not a single safe component")

    class UNICODE_STRING(ctypes.Structure):
        _fields_ = [
            ("Length", wintypes.USHORT),
            ("MaximumLength", wintypes.USHORT),
            ("Buffer", wintypes.LPWSTR),
        ]

    class OBJECT_ATTRIBUTES(ctypes.Structure):
        _fields_ = [
            ("Length", wintypes.ULONG),
            ("RootDirectory", wintypes.HANDLE),
            ("ObjectName", ctypes.POINTER(UNICODE_STRING)),
            ("Attributes", wintypes.ULONG),
            ("SecurityDescriptor", wintypes.LPVOID),
            ("SecurityQualityOfService", wintypes.LPVOID),
        ]

    class IO_STATUS_BLOCK_UNION(ctypes.Union):
        _fields_ = [("Status", wintypes.LONG), ("Pointer", ctypes.c_void_p)]

    class IO_STATUS_BLOCK(ctypes.Structure):
        _fields_ = [("StatusOrPointer", IO_STATUS_BLOCK_UNION), ("Information", ctypes.c_size_t)]

    # ULONG_PTR-based ABI: the union and Information begin at pointer-sized
    # alignment, and the whole structure is two pointer-widths on Win32/Win64.
    expected_size = 2 * ctypes.sizeof(ctypes.c_void_p)
    if ctypes.sizeof(IO_STATUS_BLOCK) != expected_size:
        raise WindowsSecurityError("IO_STATUS_BLOCK ctypes layout is incompatible with the process ABI")
    if ctypes.sizeof(OBJECT_ATTRIBUTES) != (24 if ctypes.sizeof(ctypes.c_void_p) == 4 else 48):
        raise WindowsSecurityError("OBJECT_ATTRIBUTES ctypes layout is incompatible with the process ABI")

    ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
    nt_create_file = ntdll.NtCreateFile
    nt_create_file.argtypes = [
        ctypes.POINTER(wintypes.HANDLE), wintypes.DWORD,
        ctypes.POINTER(OBJECT_ATTRIBUTES), ctypes.POINTER(IO_STATUS_BLOCK),
        ctypes.c_void_p, wintypes.ULONG, wintypes.ULONG,
        wintypes.ULONG, wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG,
    ]
    nt_create_file.restype = wintypes.LONG

    name_buffer = ctypes.create_unicode_buffer(component)
    name = UNICODE_STRING()
    name.Length = len(component.encode("utf-16-le"))
    name.MaximumLength = name.Length + 2
    name.Buffer = ctypes.cast(name_buffer, wintypes.LPWSTR)
    attributes = OBJECT_ATTRIBUTES()
    attributes.Length = ctypes.sizeof(OBJECT_ATTRIBUTES)
    attributes.RootDirectory = parent_handle
    attributes.ObjectName = ctypes.pointer(name)
    attributes.Attributes = OBJ_CASE_INSENSITIVE
    iosb = IO_STATUS_BLOCK()
    child = wintypes.HANDLE()
    # Keep the native output fields available for exact failure diagnostics.
    status = int(nt_create_file(
        ctypes.byref(child),
        FILE_READ_ATTRIBUTES_NT | FILE_READ_CONTROL_NT | FILE_TRAVERSE_ACCESS | SYNCHRONIZE,
        ctypes.byref(attributes), ctypes.byref(iosb),
        None,
        FILE_SHARE_READ_NT | FILE_SHARE_WRITE_NT | FILE_SHARE_DELETE_NT,
        FILE_OPEN,
        FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT,
        0,
        None,
        0,
    ))
    # NT_SUCCESS(status) is true for all non-negative NTSTATUS values.
    if status < 0:
        io_status_value = int(iosb.StatusOrPointer.Status) & 0xFFFFFFFF
        information_value = int(iosb.Information)
        raise WindowsSecurityError(
            "NtCreateFile(relative child) failed: "
            f"NTSTATUS=0x{status & 0xFFFFFFFF:08x}, "
            f"IO_STATUS_BLOCK.Status=0x{io_status_value:08x}, "
            f"IO_STATUS_BLOCK.Information={information_value}, "
            f"OBJECT_ATTRIBUTES.Length={attributes.Length}, "
            f"OBJECT_ATTRIBUTES.RootDirectory={int(attributes.RootDirectory or 0)}, "
            f"OBJECT_ATTRIBUTES.Attributes=0x{attributes.Attributes:08x}, "
            f"UNICODE_STRING.Length={name.Length}, "
            f"UNICODE_STRING.MaximumLength={name.MaximumLength}, "
            f"DesiredAccess=0x{(FILE_READ_ATTRIBUTES_NT | FILE_READ_CONTROL_NT | FILE_TRAVERSE_ACCESS | SYNCHRONIZE):08x}, "
            f"ShareAccess=0x{(FILE_SHARE_READ_NT | FILE_SHARE_WRITE_NT | FILE_SHARE_DELETE_NT):08x}, "
            f"CreateDisposition=0x{FILE_OPEN:08x}, "
            f"CreateOptions=0x{(FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT):08x}"
        )
    if not child.value:
        raise WindowsSecurityError("NtCreateFile returned success without a child HANDLE")
    io_status = int(iosb.StatusOrPointer.Status)
    if io_status < 0:
        close_status = _nt_close_handle(ntdll, child)
        raise WindowsSecurityError(
            "NtCreateFile I/O status reported failure "
            f"0x{io_status & 0xFFFFFFFF:08x}; "
            f"NtClose status 0x{close_status & 0xFFFFFFFF:08x}"
        )
    # FILE_DIRECTORY_FILE is intentionally not combined with
    # FILE_OPEN_REPARSE_POINT: that pair is outside the documented compatible
    # CreateOptions list. Open the final object without following its reparse
    # point, then validate its attributes before accepting it as a directory.
    try:
        _kernel32_api = _kernel32()
        child_identity, child_attributes = _read_handle_identity(_kernel32_api, child)
        if child_attributes & REPARSE_ATTRIBUTE:
            raise WindowsSecurityError("relative child is a reparse point")
        if not child_attributes & DIRECTORY_ATTRIBUTE:
            raise WindowsSecurityError("relative child is not a directory")
    except Exception:
        close_status = _nt_close_handle(ntdll, child)
        if close_status < 0:
            raise WindowsSecurityError(
                "relative child validation failed and NtClose failed "
                f"with NTSTATUS 0x{close_status & 0xFFFFFFFF:08x}"
            )
        raise
    return ntdll, child


def _verify_open_directory_handle(handle, policy: AclPolicy, *, root: bool) -> tuple[FileIdentity, AclObservation]:
    kernel32 = _kernel32()
    identity, attributes = _read_handle_identity(kernel32, handle)
    if attributes & REPARSE_ATTRIBUTE:
        raise WindowsSecurityError("reparse point encountered in relative directory traversal")
    acl = _read_acl_from_handle(handle)
    if root:
        verify_acl(acl, policy)
    else:
        _verify_ancestor_acl(acl, policy)
    identity_after, attributes_after = _read_handle_identity(kernel32, handle)
    if attributes_after & REPARSE_ATTRIBUTE or not identity_matches(identity, identity_after):
        raise WindowsSecurityError("directory handle identity changed during ACL verification")
    return identity, acl


def _verify_ancestor_acl(observation: AclObservation, policy: AclPolicy) -> None:
    """Ancestors must satisfy the same restrictive principal allowlist."""
    if observation.owner_sid not in policy.allowed_owner_sids:
        raise WindowsSecurityError("ancestor directory owner SID is not allowlisted")
    if not observation.dacl_present or not observation.dacl_protected:
        raise WindowsSecurityError("ancestor directory DACL is absent or inheritable")
    allowed = _allowed_acl_masks(policy)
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
    """Verify ancestry by opening each child relative to its verified parent HANDLE.

    The root drive is the only absolute-path open. Every subsequent directory
    is opened with NtCreateFile and OBJECT_ATTRIBUTES.RootDirectory set to the
    prior open directory HANDLE. All handles remain open until the traversal
    and final evidence checks finish. There is intentionally no string-path
    fallback when native relative opening is unavailable.
    """
    _require_windows()
    raw = os.fspath(path)
    if not isinstance(raw, str):
        raise WindowsSecurityError("install root path must be text")
    root = _assert_absolute_local_path(raw)
    _validate_policy(policy)
    drive_root, components = _path_components(root)

    # NtCreateFile documents RootDirectory as a directory handle returned by
    # a preceding NtCreateFile call. Open the initial drive root natively too;
    # do not seed the chain with a CreateFileW handle.
    ntdll, root_handle = _nt_open_relative(None, "\\??\\" + drive_root)
    handles: list[tuple[object, object, str]] = [(ntdll, root_handle, "nt")]
    evidence: list[tuple[FileIdentity, AclObservation]] = []
    try:
        evidence.append(_verify_open_directory_handle(root_handle, policy, root=not components))
        parent_handle = root_handle
        for index, component in enumerate(components):
            ntdll, child_handle = _nt_open_relative(parent_handle, component)
            # NtCreateFile handles must be closed through ntdll.NtClose.
            # Retain parent handles until all descendants are verified,
            # preventing parent-handle lifetime races.
            handles.append((ntdll, child_handle, "nt"))
            identity, acl = _verify_open_directory_handle(
                child_handle, policy, root=(index == len(components) - 1),
            )
            evidence.append((identity, acl))
            parent_handle = child_handle

        # Recheck every open handle after the final child has been reached.
        kernel32 = _kernel32()
        for (_handle_api, opened, _kind), (expected_identity, _expected_acl) in zip(handles, evidence):
            identity_after, attributes_after = _read_handle_identity(kernel32, opened)
            if attributes_after & REPARSE_ATTRIBUTE or not identity_matches(expected_identity, identity_after):
                raise WindowsSecurityError("directory chain changed during final handle revalidation")

        root_identity, root_acl = evidence[-1]
        parent_ids = tuple(item[0] for item in reversed(evidence[:-1]))
        return VerifiedDirectory(
            canonical_path=os.path.abspath(raw),
            identity=root_identity,
            acl=root_acl,
            parent_identities=parent_ids,
        )
    finally:
        close_errors: list[str] = []
        for handle_api, opened, handle_kind in reversed(handles):
            try:
                close_status = _nt_close_handle(handle_api, opened)
                if close_status < 0:
                    raise WindowsSecurityError(
                        f"NtClose failed with NTSTATUS 0x{close_status & 0xFFFFFFFF:08x}"
                    )
            except Exception as exc:  # pragma: no cover - native cleanup failure
                close_errors.append(str(exc))
        if close_errors:
            raise WindowsSecurityError("failed to close one or more traversal handles") from RuntimeError("; ".join(close_errors))


def identity_matches(first: FileIdentity, second: FileIdentity) -> bool:
    return first.volume_serial == second.volume_serial and first.file_id == second.file_id
