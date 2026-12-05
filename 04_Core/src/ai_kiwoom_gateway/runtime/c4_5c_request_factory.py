"""Manifest-bound, bounded REST request factories for C4-5C-1.

This module defines inert request-factory contracts only. It performs no
filesystem, network, credential, or lifecycle operations.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from threading import Lock
from typing import Any, Protocol, runtime_checkable


class RequestFactoryContractError(ValueError):
    """A request factory is not an approved bounded fixture implementation."""


@dataclass(frozen=True)
class RequestFactoryIdentity:
    factory_kind: str
    factory_version: str
    fixture_id: str
    fixture_sha256: str

    def __post_init__(self) -> None:
        for value in (
            self.factory_kind,
            self.factory_version,
            self.fixture_id,
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("request factory identity fields must be non-empty")
        if (
            len(self.fixture_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in self.fixture_sha256)
        ):
            raise ValueError("fixture_sha256 must be lowercase SHA-256 hex")


@runtime_checkable
class ManifestBoundRequestFactory(Protocol):
    """Structural contract for a deterministic, bounded test request factory."""

    @property
    def identity(self) -> RequestFactoryIdentity: ...

    @property
    def manifest_sha256(self) -> str: ...

    @property
    def max_requests(self) -> int: ...

    def __call__(self) -> Any: ...


@dataclass(frozen=True)
class FixtureSequenceRequestFactory:
    """Return a finite sequence of prebuilt immutable request fixtures.

    This factory returns supplied values by index and never builds requests,
    consults ambient state, or accesses IO. Exhaustion raises rather than
    cycling or generating additional values.
    """

    identity: RequestFactoryIdentity
    manifest_sha256: str
    fixtures: tuple[Any, ...]
    _fixtures_canonical_json: bytes = b""
    _cursor: int = 0

    FACTORY_KIND = "C4_5C_FIXTURE_SEQUENCE"
    FACTORY_VERSION = "1"

    def __post_init__(self) -> None:
        if self.identity.factory_kind != self.FACTORY_KIND:
            raise ValueError("request factory kind is not allowlisted")
        if self.identity.factory_version != self.FACTORY_VERSION:
            raise ValueError("request factory version is not allowlisted")
        if (
            len(self.manifest_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in self.manifest_sha256)
        ):
            raise ValueError("manifest_sha256 must be lowercase SHA-256 hex")
        if not self.fixtures:
            raise ValueError("fixture sequence must not be empty")
        if len(self.fixtures) > 100:
            raise ValueError("fixture sequence exceeds hard limit")
        canonical = self.canonical_fixtures_json(self.fixtures)
        actual_digest = hashlib.sha256(canonical).hexdigest()
        if actual_digest != self.identity.fixture_sha256:
            raise ValueError("fixture sequence digest mismatch")
        object.__setattr__(self, "_fixtures_canonical_json", canonical)
        object.__setattr__(self, "fixtures", tuple(json.loads(canonical.decode("utf-8"))))
        if self._cursor != 0:
            raise ValueError("fixture sequence cursor must start at zero")
        object.__setattr__(self, "_cursor_lock", Lock())

    @staticmethod
    def canonical_fixtures_json(fixtures: tuple[Any, ...]) -> bytes:
        try:
            return json.dumps(
                fixtures,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("request fixtures must be canonical JSON values") from exc

    @staticmethod
    def digest_fixtures(fixtures: tuple[Any, ...]) -> str:
        return hashlib.sha256(
            FixtureSequenceRequestFactory.canonical_fixtures_json(fixtures)
        ).hexdigest()

    @property
    def max_requests(self) -> int:
        return len(self.fixtures)

    @property
    def cursor(self) -> int:
        return self._cursor

    def __call__(self) -> Any:
        with self._cursor_lock:
            index = self._cursor
            if index >= len(self.fixtures):
                raise RequestFactoryContractError("REQUEST_FIXTURE_SEQUENCE_EXHAUSTED")
            object.__setattr__(self, "_cursor", index + 1)
            # Return a detached value so callers cannot mutate the canonical
            # fixture retained by this factory after it has been verified.
            canonical_items = json.loads(self._fixtures_canonical_json.decode("utf-8"))
            return canonical_items[index]


def verify_manifest_bound_request_factory(
    factory: Any,
    *,
    expected_manifest_sha256: str,
    expected_identity: RequestFactoryIdentity,
) -> FixtureSequenceRequestFactory:
    """Inspect, but never call, the sole supported factory implementation."""
    if type(factory) is not FixtureSequenceRequestFactory:
        raise RequestFactoryContractError("REQUEST_FACTORY_TYPE_UNSUPPORTED")
    if factory.identity != expected_identity:
        raise RequestFactoryContractError("REQUEST_FACTORY_IDENTITY_MISMATCH")
    if factory.manifest_sha256 != expected_manifest_sha256:
        raise RequestFactoryContractError("REQUEST_FACTORY_MANIFEST_MISMATCH")
    if factory.max_requests != len(factory.fixtures):
        raise RequestFactoryContractError("REQUEST_FACTORY_BOUND_MISMATCH")
    if factory.cursor != 0:
        raise RequestFactoryContractError("REQUEST_FACTORY_ALREADY_CONSUMED")
    if hashlib.sha256(factory._fixtures_canonical_json).hexdigest() != expected_identity.fixture_sha256:
        raise RequestFactoryContractError("REQUEST_FACTORY_FIXTURE_DIGEST_MISMATCH")
    return factory
