from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "observe_openapi_continuity.ps1"


def _read() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def test_observer_requires_ready_production_connected_baseline() -> None:
    source = _read()
    assert '[string]$initialStatus.overall -eq "READY"' in source
    assert '[bool]$initialStatus.adapter.connected' in source
    assert '[string]$initialStatus.adapter.server_type -eq "PRODUCTION"' in source
    assert '$initialStatus.safety.execution_enabled -eq $false' in source
    assert '$initialStatus.safety.orders_authorized -eq $false' in source


def test_observer_is_observation_only() -> None:
    source = _read()
    assert "automatic_recovery_used = $false" in source
    assert "network_manipulation_performed = $false" in source
    assert "execution_used = $false" in source
    assert 'throw "OpenAPI continuity observer requires automatic recovery disabled"' in source


def test_observer_requires_disconnect_then_reconnect_for_pass() -> None:
    source = _read()
    assert "CONNECTED_TO_DISCONNECTED" in source
    assert "DISCONNECTED_TO_CONNECTED" in source
    assert '$disconnectObserved -and $reconnectObserved' in source
    assert '"DISCONNECT_RECONNECT_OBSERVED"' in source


def test_observer_rejects_local_component_failure_contamination() -> None:
    source = _read()
    assert "$processFailureObserved" in source
    assert "$endpointFailureObserved" in source
    assert '"LOCAL_COMPONENT_FAILURE_CONTAMINATED_OBSERVATION"' in source


def test_no_disconnect_is_not_a_false_pass() -> None:
    source = _read()
    assert '"NO_DISCONNECT_EVENT_OBSERVED"' in source
    assert 'if ($verdict -eq "PASS") { exit 0 }' in source
    assert "exit 1" in source
