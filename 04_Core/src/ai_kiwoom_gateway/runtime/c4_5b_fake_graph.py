"""Fail-closed inspection of a composed C4-5B Fake-only dependency graph.

Inspection only: constructors, callbacks, token providers, transports and
lifecycle methods are never invoked here.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
from ai_kiwoom_gateway.auth.models import AccessToken
from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.config.secrets import (
    EnvironmentSecretProvider, WindowsCredentialManagerSecretProvider,
)
from ai_kiwoom_gateway.runtime.synthetic_application import ApplicationComposition
from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport


class FakeGraphError(ValueError):
    """A dependency cannot be proven synthetic-only."""


@dataclass(frozen=True)
class FakeGraphEvidence:
    graph_sha256: str
    nodes: tuple[tuple[str, str], ...]
    fake_rest_count: int
    fake_realtime_count: int
    fake_issuer_count: int
    verified: bool = True


def _verify_fake_token_provider(value: Any, role: str) -> str:
    if type(value).__name__ != "FakeTokenProvider":
        raise FakeGraphError(f"{role}_OPAQUE_OR_UNVERIFIABLE")
    if not callable(value):
        raise FakeGraphError(f"{role}_NOT_CALLABLE")
    owner = getattr(value, "__self__", None)
    if owner is not None:
        raise FakeGraphError(f"{role}_BOUND_METHOD_FORBIDDEN")
    code = getattr(value, "__code__", None)
    if code is None or getattr(value, "__closure__", None):
        raise FakeGraphError(f"{role}_OPAQUE_OR_UNVERIFIABLE")
    globals_map = getattr(value, "__globals__", {})
    for name in code.co_names:
        referenced = globals_map.get(name)
        if referenced is not None and name.lower() in {
            "environ", "getenv", "requests", "httpx", "urlopen",
            "socket", "subprocess", "credential", "token_manager",
        }:
            raise FakeGraphError(f"{role}_LIVE_REFERENCE_FORBIDDEN")
    return "FakeTokenProvider"


def verify_fake_dependency_graph(
    composition: ApplicationComposition,
) -> FakeGraphEvidence:
    if not isinstance(composition, ApplicationComposition):
        raise FakeGraphError("COMPOSITION_TYPE_UNSUPPORTED")

    nodes: list[tuple[str, str]] = []
    rest_count = realtime_count = issuer_count = 0
    seen: set[int] = set()

    for index, collector in enumerate(composition.rest_collectors):
        if not isinstance(collector, BaseRestCollector):
            raise FakeGraphError("REST_COLLECTOR_TYPE_UNSUPPORTED")
        if id(collector) in seen:
            raise FakeGraphError("DEPENDENCY_INSTANCE_REUSED")
        seen.add(id(collector))
        transport = getattr(collector, "_transport", None)
        token_manager = getattr(collector, "_token_manager", None)
        if type(transport) is not FakeRestTransport:
            if isinstance(transport, HttpxRestTransport) or transport is not None:
                raise FakeGraphError("REST_TRANSPORT_NOT_FAKE")
            raise FakeGraphError("REST_TRANSPORT_MISSING")
        if type(token_manager) is not TokenManager:
            raise FakeGraphError("REST_TOKEN_MANAGER_NOT_SUPPORTED")
        issuer = getattr(token_manager, "_issuer", None)
        if issuer is None or type(issuer).__name__ != "FakeTokenIssuer":
            if isinstance(issuer, KiwoomTokenIssuer):
                raise FakeGraphError("LIVE_TOKEN_ISSUER_FORBIDDEN")
            raise FakeGraphError("REST_TOKEN_ISSUER_NOT_FAKE")
        secrets = getattr(issuer, "_secrets", None)
        if isinstance(secrets, (EnvironmentSecretProvider, WindowsCredentialManagerSecretProvider)):
            raise FakeGraphError("SECRET_PROVIDER_FORBIDDEN")
        issuer_transport = getattr(issuer, "_transport", None)
        if type(issuer_transport) is not FakeRestTransport:
            raise FakeGraphError("ISSUER_TRANSPORT_NOT_FAKE")
        nodes.extend((
            (f"rest[{index}].collector", type(collector).__qualname__),
            (f"rest[{index}].transport", type(transport).__qualname__),
            (f"rest[{index}].token_manager", type(token_manager).__qualname__),
            (f"rest[{index}].issuer", type(issuer).__qualname__),
            (f"rest[{index}].issuer_transport", type(issuer_transport).__qualname__),
        ))
        seen.update((id(transport), id(token_manager), id(issuer), id(issuer_transport)))
        rest_count += 1
        issuer_count += 1

    for index, runner in enumerate(composition.realtime_runners):
        if type(runner) is not RealtimeSubscriptionRunner:
            raise FakeGraphError("REALTIME_RUNNER_TYPE_UNSUPPORTED")
        if id(runner) in seen:
            raise FakeGraphError("DEPENDENCY_INSTANCE_REUSED")
        seen.add(id(runner))
        transport = getattr(runner, "_transport", None)
        collector = getattr(runner, "_collector", None)
        token_provider = getattr(runner, "_token_provider", None)
        if type(transport) is not FakeRealtimeTransport:
            raise FakeGraphError("REALTIME_TRANSPORT_NOT_FAKE")
        if type(collector) is not BaseRealtimeCollector:
            raise FakeGraphError("REALTIME_COLLECTOR_NOT_SUPPORTED")
        if id(collector) in seen:
            raise FakeGraphError("DEPENDENCY_INSTANCE_REUSED")
        seen.add(id(collector))
        provider_type = _verify_fake_token_provider(token_provider, "REALTIME_TOKEN_PROVIDER")
        nodes.extend((
            (f"realtime[{index}].runner", type(runner).__qualname__),
            (f"realtime[{index}].transport", type(transport).__qualname__),
            (f"realtime[{index}].collector", type(collector).__qualname__),
            (f"realtime[{index}].token_provider", provider_type),
        ))
        seen.update((id(transport), id(token_provider)))
        realtime_count += 1

    encoded = json.dumps(nodes, sort_keys=True, separators=(",", ":")).encode()
    return FakeGraphEvidence(
        graph_sha256=hashlib.sha256(encoded).hexdigest(),
        nodes=tuple(nodes),
        fake_rest_count=rest_count,
        fake_realtime_count=realtime_count,
        fake_issuer_count=issuer_count,
    )
