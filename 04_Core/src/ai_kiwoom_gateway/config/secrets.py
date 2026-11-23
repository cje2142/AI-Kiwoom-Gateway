"""Secret-provider contracts and environment implementation."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol

from ai_kiwoom_gateway.errors import ConfigError


class SecretProvider(Protocol):
    def get_app_key(self) -> str: ...
    def get_app_secret(self) -> str: ...


@dataclass(frozen=True)
class EnvironmentSecretProvider:
    app_key_env: str = "KIWOOM_APP_KEY"
    app_secret_env: str = "KIWOOM_APP_SECRET"

    def _read(self, name: str) -> str:
        value = os.getenv(name, "").strip()
        if not value:
            raise ConfigError(f"required secret environment variable is missing: {name}")
        return value

    def get_app_key(self) -> str:
        return self._read(self.app_key_env)

    def get_app_secret(self) -> str:
        return self._read(self.app_secret_env)



def _decode_generic_credential_blob(blob: bytes) -> str:
    """Decode the application's UTF-8 Generic Credential blob contract."""
    if not blob:
        raise ConfigError("Windows Generic Credential is empty")
    try:
        value = blob.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise ConfigError(
            "Windows Generic Credential has an invalid UTF-8 encoding"
        ) from exc
    if not value:
        raise ConfigError("Windows Generic Credential is empty")
    return value


def _read_windows_generic_credential(target: str) -> str:
    """Read one named current-user Windows Generic Credential."""
    if os.name != "nt":
        raise ConfigError(
            "Windows Credential Manager is available only on Windows"
        )

    import ctypes
    from ctypes import wintypes

    class _CredentialW(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD),
            ("Type", wintypes.DWORD),
            ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR),
            ("LastWritten", wintypes.FILETIME),
            ("CredentialBlobSize", wintypes.DWORD),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
            ("Persist", wintypes.DWORD),
            ("AttributeCount", wintypes.DWORD),
            ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR),
            ("UserName", wintypes.LPWSTR),
        ]

    advapi32 = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
    cred_read = advapi32.CredReadW
    cred_read.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(ctypes.POINTER(_CredentialW)),
    ]
    cred_read.restype = wintypes.BOOL
    cred_free = advapi32.CredFree
    cred_free.argtypes = [ctypes.c_void_p]
    cred_free.restype = None

    credential = ctypes.POINTER(_CredentialW)()
    # CRED_TYPE_GENERIC = 1; flags = 0; current logon session.
    if not cred_read(target, 1, 0, ctypes.byref(credential)):
        error_code = ctypes.get_last_error()
        raise ConfigError(
            "Windows Generic Credential could not be read for "
            f"target {target!r} (Windows error {error_code})"
        )
    if not credential:
        raise ConfigError(
            "Windows Credential Manager returned an empty result"
        )

    try:
        size = int(credential.contents.CredentialBlobSize)
        blob = credential.contents.CredentialBlob
        if size <= 0 or not blob:
            raise ConfigError(
                f"Windows Generic Credential is empty for target {target!r}"
            )
        # Generic Credential blobs are application-defined bytes.
        # This project's existing entries use UTF-8, not UTF-16LE.
        if size > 5 * 512:
            raise ConfigError(
                f"Windows Generic Credential exceeds supported blob size "
                f"for target {target!r}"
            )
        raw = ctypes.string_at(blob, size)
        return _decode_generic_credential_blob(raw)
    finally:
        cred_free(ctypes.cast(credential, ctypes.c_void_p))


@dataclass(frozen=True)
class WindowsCredentialManagerSecretProvider:
    """Read only the two configured current-user Generic Credentials.

    No environment fallback is performed.
    """

    app_key_target: str = "AI-Kiwoom-Gateway/KIWOOM_APP_KEY"
    app_secret_target: str = "AI-Kiwoom-Gateway/KIWOOM_APP_SECRET"

    def _read(self, target: str) -> str:
        return _read_windows_generic_credential(target)

    def get_app_key(self) -> str:
        return self._read(self.app_key_target)

    def get_app_secret(self) -> str:
        return self._read(self.app_secret_target)
