"""Windows target-context observation for the N2-E Writer pre-load gate.

This module reports host facts only. It does NOT create an installation ID,
deployment/environment identity, Trust Root pin, ACL proof, or trusted
install-root identity. Those values must come from an independently approved
deployment bootstrap and stronger Windows security controls.
"""
from __future__ import annotations

import hashlib
import os
import platform
import sys
import sysconfig
from dataclasses import dataclass
from pathlib import Path


class WindowsTargetContextError(RuntimeError):
    """The Windows target context cannot be measured safely."""


@dataclass(frozen=True, slots=True)
class ObservedWindowsTarget:
    """Observed runtime and filesystem facts; not an authenticated trust pin."""

    expected_target: dict[str, str]
    expected_inventory_target: dict[str, str]
    install_root_observation: str


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise WindowsTargetContextError(f"Windows target field is unavailable: {field}")
    if any(ord(ch) < 32 for ch in value):
        raise WindowsTargetContextError(f"Windows target field is malformed: {field}")
    return value


def observe_windows_target(install_root: str | os.PathLike[str]) -> ObservedWindowsTarget:
    """Observe Python/OS and install-root facts without inventing trust identity.

    The returned install_root_observation is a diagnostic digest over the
    canonical path and os.stat identity tuple. It is explicitly NOT an
    install_root_id and must never be accepted as a production trust pin.
    A future Windows handle/volume-file-ID and ACL verifier must replace this
    observation before production use.
    """
    if sys.platform != "win32":
        raise WindowsTargetContextError("Receipt v2 Writer host observation requires Windows")

    try:
        implementation = _text(platform.python_implementation(), "python_implementation")
        version = _text(platform.python_version(), "python_version")
        abi_value = sysconfig.get_config_var("SOABI")
        if not isinstance(abi_value, str) or not abi_value.strip():
            # Some Windows CPython builds expose the ABI through the
            # interpreter cache tag but leave SOABI unset.
            abi_value = getattr(sys.implementation, "cache_tag", None)
        abi = _text(abi_value, "abi")
        platform_tag = _text(sysconfig.get_platform(), "platform")
        win_version = sys.getwindowsversion()
        os_build = _text(str(win_version.build), "os_build")

        root = Path(install_root)
        if not root.is_absolute():
            raise WindowsTargetContextError("install root must be an absolute path")
        if not root.exists() or not root.is_dir():
            raise WindowsTargetContextError("install root must exist as a directory")
        if root.is_symlink():
            raise WindowsTargetContextError("install root cannot be a symbolic link")
        resolved = root.resolve(strict=True)
        before = resolved.stat()
        if not resolved.is_dir():
            raise WindowsTargetContextError("install root is not a directory")
        after = resolved.stat()
        identity_before = (before.st_dev, before.st_ino, before.st_mode, before.st_mtime_ns)
        identity_after = (after.st_dev, after.st_ino, after.st_mode, after.st_mtime_ns)
        if identity_before != identity_after:
            raise WindowsTargetContextError("install root changed during observation")
        # Diagnostic-only; filesystem-specific st_dev/st_ino are not the
        # Windows volume serial + 128-bit file ID required by production policy.
        diagnostic = hashlib.sha256(
            ("\\0".join((str(resolved).casefold(), *(str(x) for x in identity_after)))).encode("utf-8")
        ).hexdigest()
    except WindowsTargetContextError:
        raise
    except Exception as exc:
        raise WindowsTargetContextError("Windows target context observation failed closed") from exc

    expected_target = {
        "python_implementation": implementation,
        "python_version": version,
        "abi": abi,
        "platform": platform_tag,
    }
    expected_inventory_target = {
        **expected_target,
        "os_build": os_build,
        "filesystem_identity": "UNPROVEN",
    }
    return ObservedWindowsTarget(
        expected_target=expected_target,
        expected_inventory_target=expected_inventory_target,
        install_root_observation=diagnostic,
    )


def require_authenticated_install_root_id(value: object) -> str:
    """Accept only externally authenticated deployment-supplied root identity."""
    result = _text(value, "install_root_id")
    if result == "UNPROVEN":
        raise WindowsTargetContextError("install_root_id must be independently authenticated")
    return result
