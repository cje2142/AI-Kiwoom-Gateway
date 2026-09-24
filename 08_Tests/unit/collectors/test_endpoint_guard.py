import pytest

from ai_kiwoom_gateway.collectors.rest.endpoint_registry import (
    get_endpoint,
    require_endpoint_allowed,
)
from ai_kiwoom_gateway.errors import EndpointNotAllowedError


def test_known_endpoint_is_registered_but_pending_direct_spec() -> None:
    spec = get_endpoint("ka90005")
    assert spec.read_only is True
    assert spec.enabled is False
    assert spec.http_path is None
    assert spec.verification == "PENDING_DIRECT_SPEC"


def test_unknown_endpoint_is_denied() -> None:
    with pytest.raises(EndpointNotAllowedError):
        get_endpoint("order-api")


def test_pending_endpoint_cannot_be_called() -> None:
    with pytest.raises(EndpointNotAllowedError):
        require_endpoint_allowed("ka10063", execution_enabled=False)


def test_execution_enabled_runtime_is_denied() -> None:
    with pytest.raises(EndpointNotAllowedError):
        require_endpoint_allowed("ka90005", execution_enabled=True)
