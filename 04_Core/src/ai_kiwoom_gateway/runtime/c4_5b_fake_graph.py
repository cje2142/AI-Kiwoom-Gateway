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
from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import FakeTokenIssuer, FakeTokenProvider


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
    if type(value) is not FakeTokenProvider:
        raise FakeGraphError(f"{role}_OPAQUE_OR_UNVERIFIABLE")
    if getattr(value, "__c4_5b_fake_token_provider__", False) is not True:
        raise FakeGraphError(f"{role}_FAKE_MARKER_MISSING")
    if not callable(value):
        raise FakeGraphError(f"{role}_NOT_CALLABLE")
    return "FakeTokenProvider"


def _verify_rest_dependencies(collectors: tuple[Any, ...]) -> bool:
    """Prove only primitive REST dependencies; never invokes them."""
    for collector in collectors:
        if not isinstance(collector, BaseRestCollector):
            raise FakeGraphError("REST_COLLECTOR_TYPE_UNSUPPORTED")
        transport = getattr(collector, "_transport", None)
        if type(transport) is not FakeRestTransport:
            if isinstance(transport, HttpxRestTransport) or transport is not None:
                raise FakeGraphError("REST_TRANSPORT_NOT_FAKE")
            raise FakeGraphError("REST_TRANSPORT_MISSING")
        token_manager = getattr(collector, "_token_manager", None)
        if type(token_manager) is not TokenManager:
            raise FakeGraphError("REST_TOKEN_MANAGER_NOT_SUPPORTED")
        issuer = getattr(token_manager, "_issuer", None)
        if isinstance(issuer, KiwoomTokenIssuer):
            raise FakeGraphError("LIVE_TOKEN_ISSUER_FORBIDDEN")
        if type(issuer) is not FakeTokenIssuer:
            raise FakeGraphError("REST_TOKEN_ISSUER_NOT_FAKE")
        secrets_provider = getattr(issuer, "_secrets", None)
        if secrets_provider is not None:
            raise FakeGraphError("SECRET_PROVIDER_FORBIDDEN")
        if isinstance(secrets_provider, (EnvironmentSecretProvider, WindowsCredentialManagerSecretProvider)):
            raise FakeGraphError("SECRET_PROVIDER_FORBIDDEN")
        if type(getattr(issuer, "_transport", None)) is not FakeRestTransport:
            raise FakeGraphError("ISSUER_TRANSPORT_NOT_FAKE")
        from ai_kiwoom_gateway.collectors.rest.base import _default_resolver
        if getattr(collector, "_endpoint_resolver", None) is not _default_resolver:
            raise FakeGraphError("REST_ENDPOINT_RESOLVER_NOT_ALLOWLISTED")
        if getattr(collector, "_execution_enabled", True) is not False:
            raise FakeGraphError("REST_EXECUTION_FLAG_NOT_FALSE")
    return True


def verify_fake_dependency_graph(
    composition: ApplicationComposition,
) -> FakeGraphEvidence:
    if not isinstance(composition, ApplicationComposition):
        raise FakeGraphError("COMPOSITION_TYPE_UNSUPPORTED")

    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionRuntime
    from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageIngestionHost
    if type(composition.runtime) is not StorageIngestionRuntime:
        raise FakeGraphError("RUNTIME_TYPE_UNSUPPORTED")
    if type(composition.host) is not StorageIngestionHost:
        raise FakeGraphError("HOST_TYPE_UNSUPPORTED")

    runtime = composition.runtime
    host = composition.host
    runtime_rest = tuple(runtime._components.rest_collectors)
    runtime_realtime = tuple(runtime._components.realtime_collectors)
    exposed_rest = tuple(composition.rest_collectors)
    exposed_realtime = tuple(getattr(runner, "_collector", None) for runner in composition.realtime_runners)
    if tuple(map(id, runtime_rest)) != tuple(map(id, exposed_rest)):
        raise FakeGraphError("RUNTIME_REST_GRAPH_MISMATCH")
    if tuple(map(id, runtime_realtime)) != tuple(map(id, exposed_realtime)):
        raise FakeGraphError("RUNTIME_REALTIME_GRAPH_MISMATCH")
    host_rest = tuple(host._rest_collectors.values())
    if {id(item) for item in host_rest} != {id(item) for item in exposed_rest}:
        raise FakeGraphError("HOST_REST_GRAPH_MISMATCH")
    runner_bindings = tuple(host._runners)
    if len(runner_bindings) != len(composition.realtime_runners):
        raise FakeGraphError("HOST_RUNNER_BINDING_COUNT_MISMATCH")
    binding_names = tuple(binding.name for binding in runner_bindings)
    if len(binding_names) != len(set(binding_names)):
        raise FakeGraphError("HOST_RUNNER_BINDING_NAME_DUPLICATE")
    exposed_runners = tuple(composition.realtime_runners)
    for index, (binding, runner) in enumerate(zip(runner_bindings, exposed_runners)):
        if type(binding.runner) is not RealtimeSubscriptionRunner:
            raise FakeGraphError("HOST_RUNNER_REFERENCE_TYPE_UNSUPPORTED")
        if binding.runner is not runner:
            raise FakeGraphError("HOST_RUNNER_REFERENCE_IDENTITY_MISMATCH")
        if binding.run is None or not callable(binding.run):
            raise FakeGraphError("HOST_RUNNER_RUN_CALLBACK_MISSING")
        close_callback = binding.close
        runner_close = runner.close
        if (
            getattr(close_callback, "__self__", None) is not runner
            or getattr(close_callback, "__func__", None)
            is not getattr(runner_close, "__func__", None)
        ):
            raise FakeGraphError("HOST_RUNNER_CLOSE_CALLBACK_IDENTITY_MISMATCH")
        if runner in exposed_runners[:index]:
            raise FakeGraphError("DEPENDENCY_INSTANCE_REUSED")

    nodes: list[tuple[str, str]] = []
    rest_count = realtime_count = issuer_count = 0
    seen: set[int] = set()
    if composition.rest_scheduler is not None:
        # RestSchedule accepts arbitrary request_factory callables and the
        # current scheduler invokes them itself. Until a manifest-bound
        # test-only request factory contract exists, this graph is unprovable.
        raise FakeGraphError("REST_SCHEDULER_REQUEST_FACTORY_UNVERIFIABLE")

    # The graph-level result must apply every primitive REST safety gate too;
    # testing this helper alone is not sufficient to prove the composed graph.
    _verify_rest_dependencies(tuple(composition.rest_collectors))

    for index, collector in enumerate(composition.rest_collectors):
        transport = collector._transport
        token_manager = collector._token_manager
        issuer = token_manager._issuer
        issuer_transport = issuer._transport
        nodes.extend((
            (f"rest[{index}].collector", type(collector).__qualname__),
            (f"rest[{index}].transport", type(transport).__qualname__),
            (f"rest[{index}].token_manager", type(token_manager).__qualname__),
            (f"rest[{index}].issuer", type(issuer).__qualname__),
            (f"rest[{index}].issuer_transport", type(issuer_transport).__qualname__),
            (f"rest[{index}].endpoint_resolver", "allowlisted-default"),
        ))
        seen.update((id(collector), id(transport), id(token_manager), id(issuer), id(issuer_transport)))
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
        if getattr(collector, "_execution_enabled", True) is not False:
            raise FakeGraphError("REALTIME_EXECUTION_FLAG_NOT_FALSE")
        from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import get_realtime_endpoint
        if getattr(collector, "_endpoint_resolver", None) is not get_realtime_endpoint:
            raise FakeGraphError("REALTIME_ENDPOINT_RESOLVER_NOT_ALLOWLISTED")
        if not callable(getattr(collector, "_storage_submitter", None)):
            raise FakeGraphError("REALTIME_STORAGE_SUBMITTER_MISSING")
        provider_type = _verify_fake_token_provider(token_provider, "REALTIME_TOKEN_PROVIDER")
        nodes.extend((
            (f"realtime[{index}].runner", type(runner).__qualname__),
            (f"realtime[{index}].transport", type(transport).__qualname__),
            (f"realtime[{index}].collector", type(collector).__qualname__),
            (f"realtime[{index}].token_provider", provider_type),
            (f"realtime[{index}].endpoint_resolver", "allowlisted-default"),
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
