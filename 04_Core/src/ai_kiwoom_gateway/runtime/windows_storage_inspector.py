"""Read-only Windows filesystem inspector for Storage preflight."""
from __future__ import annotations
import ctypes
import os
from ctypes import wintypes

_DIRECTORY = 0x10
_REPARSE_POINT = 0x400
_INVALID = 0xFFFFFFFF

class WindowsStoragePathInspector:
    """Read metadata only; never opens file contents or SQLite."""
    def __init__(self) -> None:
        if os.name != "nt":
            raise OSError("WindowsStoragePathInspector requires Windows")
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.GetFileAttributesW.argtypes = [wintypes.LPCWSTR]
        self._kernel32.GetFileAttributesW.restype = wintypes.DWORD
        self._kernel32.GetVolumePathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
        self._kernel32.GetVolumePathNameW.restype = wintypes.BOOL
        self._kernel32.GetVolumeNameForVolumeMountPointW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
        self._kernel32.GetVolumeNameForVolumeMountPointW.restype = wintypes.BOOL

    def _attributes(self, path: str) -> int | None:
        value = self._kernel32.GetFileAttributesW(path)
        if value == _INVALID:
            code = ctypes.get_last_error()
            if code in (2, 3):
                return None
            raise ctypes.WinError(code)
        return int(value)

    def exists(self, path: str) -> bool:
        return self._attributes(path) is not None

    def is_directory(self, path: str) -> bool:
        value = self._attributes(path)
        return value is not None and bool(value & _DIRECTORY)

    def is_reparse_point(self, path: str) -> bool:
        value = self._attributes(path)
        return value is not None and bool(value & _REPARSE_POINT)

    def volume_identity(self, path: str) -> str:
        mount = ctypes.create_unicode_buffer(32768)
        if not self._kernel32.GetVolumePathNameW(path, mount, len(mount)):
            raise ctypes.WinError(ctypes.get_last_error())
        volume = ctypes.create_unicode_buffer(32768)
        if not self._kernel32.GetVolumeNameForVolumeMountPointW(mount.value, volume, len(volume)):
            raise ctypes.WinError(ctypes.get_last_error())
        return volume.value.rstrip("\\").casefold()

def create_windows_inspector() -> WindowsStoragePathInspector:
    """Create the concrete inspector; fail immediately outside Windows."""
    return WindowsStoragePathInspector()
