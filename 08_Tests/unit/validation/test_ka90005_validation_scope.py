from dataclasses import replace

import pytest

from ai_kiwoom_gateway.collectors.rest.models import EndpointSpec
from ai_kiwoom_gateway.errors import EndpointNotAllowedError


def _resolver_factory(spec: EndpointSpec):
    def resolver(source_endpoint: str, execution_enabled: bool) -> EndpointSpec:
        if execution_enabled:
            raise EndpointNotAllowedError("execution must remain disabled")
        if source_endpoint != "ka90005":
            raise EndpointNotAllowedError("only ka90005 is permitted")
        if spec.verification != "SPEC_VERIFIED":
            raise EndpointNotAllowedError("spec must be verified")
        return replace(spec, enabled=True)
    return resolver


def test_validation_override_keeps_scope_to_ka90005() -> None:
    spec = EndpointSpec(
        source_endpoint="ka90005",
        api_id="ka90005",
        http_path="/api/dostk/mrkcond",
        http_method="POST",
        enabled=False,
        read_only=True,
        verification="SPEC_VERIFIED",
        request_context_allowlist=("date",),
        asset_class="KOREAN_MARKET",
        market=None,
    )
    resolver = _resolver_factory(spec)

    enabled = resolver("ka90005", False)
    assert enabled.enabled is True
    assert enabled.source_endpoint == "ka90005"

    with pytest.raises(EndpointNotAllowedError):
        resolver("ka10063", False)

    with pytest.raises(EndpointNotAllowedError):
        resolver("ka90005", True)
