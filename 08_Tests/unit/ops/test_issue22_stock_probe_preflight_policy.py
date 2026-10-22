"""Offline-only contract tests for Issue #22 stock opt-in guard design.

These tests validate a pure policy function; they must never call Kiwoom,
inspect or control live PIDs, open sockets, or touch runtime state.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class ProbePreflight:
    execution_enabled: bool
    orders_authorized: bool
    checkpoint_state: Literal["CLEAR", "ACTIVE", "UNKNOWN"]
    adapter_identity: Literal["VERIFIED", "UNKNOWN", "MISMATCH"]
    consumer_health: Literal["READY", "NOT_READY", "UNKNOWN"]
    downstream_checkpoints_verified: bool
    futures_realtime_registered: bool
    stock_status_available: bool
    stock_enabled: bool
    stock_registered: bool
    stock_symbols: tuple[str, ...]
    symbol: str
    endpoint: str
    duration_sec: int
    reconnect_attempts: int
    operator_approved_lifecycle: bool


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def evaluate_probe_preflight(state: ProbePreflight) -> Decision:
    """Fail closed on every unknown or unsafe prerequisite."""
    if state.execution_enabled or state.orders_authorized:
        return Decision(False, "SAFETY_INVARIANT_VIOLATION")
    if state.checkpoint_state != "CLEAR":
        return Decision(False, "PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN")
    if state.adapter_identity != "VERIFIED":
        return Decision(False, "ADAPTER_IDENTITY_UNVERIFIED")
    if state.consumer_health != "READY":
        return Decision(False, "CONSUMER_NOT_READY_OR_UNKNOWN")
    if not state.downstream_checkpoints_verified:
        return Decision(False, "DOWNSTREAM_CHECKPOINTS_UNVERIFIED")
    if not state.futures_realtime_registered:
        return Decision(False, "FUTURES_BASE_NOT_READY")
    if not state.stock_status_available:
        return Decision(False, "STOCK_STATUS_UNAVAILABLE")
    if not state.stock_enabled or not state.stock_registered:
        return Decision(False, "STOCK_SUBSCRIPTION_MISSING")
    if state.stock_symbols != ("005930",):
        return Decision(False, "STOCK_SYMBOL_SET_NOT_EXACTLY_005930")
    if state.symbol != "005930":
        return Decision(False, "SYMBOL_NOT_APPROVED")
    if state.endpoint != "0D":
        return Decision(False, "ENDPOINT_NOT_APPROVED")
    if not 1 <= state.duration_sec <= 60:
        return Decision(False, "DURATION_OUT_OF_BOUNDS")
    if state.reconnect_attempts != 0:
        return Decision(False, "RECONNECT_RETRIES_FORBIDDEN")
    if not state.operator_approved_lifecycle:
        return Decision(False, "LIFECYCLE_APPROVAL_REQUIRED")
    return Decision(True, "PREFLIGHT_POLICY_PASS")


def valid_state(**overrides) -> ProbePreflight:
    values = dict(
        execution_enabled=False,
        orders_authorized=False,
        checkpoint_state="CLEAR",
        adapter_identity="VERIFIED",
        consumer_health="READY",
        downstream_checkpoints_verified=True,
        futures_realtime_registered=True,
        stock_status_available=True,
        stock_enabled=True,
        stock_registered=True,
        stock_symbols=("005930",),
        symbol="005930",
        endpoint="0D",
        duration_sec=60,
        reconnect_attempts=0,
        operator_approved_lifecycle=True,
    )
    values.update(overrides)
    return ProbePreflight(**values)


def test_policy_allows_only_complete_exact_bounded_preflight():
    decision = evaluate_probe_preflight(valid_state())
    assert decision == Decision(True, "PREFLIGHT_POLICY_PASS")


def test_futures_registration_does_not_substitute_for_stock_registration():
    decision = evaluate_probe_preflight(
        valid_state(futures_realtime_registered=True, stock_registered=False, stock_enabled=False)
    )
    assert decision == Decision(False, "STOCK_SUBSCRIPTION_MISSING")


def test_missing_stock_status_fails_closed():
    assert evaluate_probe_preflight(valid_state(stock_status_available=False)).allowed is False


def test_only_exact_samsung_symbol_is_accepted():
    for symbol in ("000660", "00593", "005930;000660", ""):
        assert evaluate_probe_preflight(valid_state(symbol=symbol)).reason == "SYMBOL_NOT_APPROVED"


def test_registered_symbol_set_must_be_exactly_samsung():
    for symbols in ((), ("000660",), ("005930", "000660")):
        assert evaluate_probe_preflight(valid_state(stock_symbols=symbols)).reason == "STOCK_SYMBOL_SET_NOT_EXACTLY_005930"


def test_only_orderbook_endpoint_0d_is_accepted():
    assert evaluate_probe_preflight(valid_state(endpoint="0B")).reason == "ENDPOINT_NOT_APPROVED"
    assert evaluate_probe_preflight(valid_state(endpoint="")).reason == "ENDPOINT_NOT_APPROVED"


def test_probe_duration_must_include_cleanup_within_1_to_60_seconds():
    for seconds in (0, -1, 61, 1800):
        assert evaluate_probe_preflight(valid_state(duration_sec=seconds)).reason == "DURATION_OUT_OF_BOUNDS"


def test_reconnect_retries_are_forbidden():
    assert evaluate_probe_preflight(valid_state(reconnect_attempts=1)).reason == "RECONNECT_RETRIES_FORBIDDEN"


def test_active_or_unknown_protected_checkpoint_blocks():
    for checkpoint in ("ACTIVE", "UNKNOWN"):
        assert evaluate_probe_preflight(valid_state(checkpoint_state=checkpoint)).reason == "PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN"


def test_unverified_process_identity_blocks():
    for identity in ("UNKNOWN", "MISMATCH"):
        assert evaluate_probe_preflight(valid_state(adapter_identity=identity)).reason == "ADAPTER_IDENTITY_UNVERIFIED"


def test_missing_downstream_checkpoint_proof_blocks():
    assert evaluate_probe_preflight(valid_state(downstream_checkpoints_verified=False)).reason == "DOWNSTREAM_CHECKPOINTS_UNVERIFIED"


def test_unknown_or_unready_consumer_blocks():
    for health in ("UNKNOWN", "NOT_READY"):
        assert evaluate_probe_preflight(valid_state(consumer_health=health)).reason == "CONSUMER_NOT_READY_OR_UNKNOWN"


def test_execution_or_orders_enabled_blocks():
    assert evaluate_probe_preflight(valid_state(execution_enabled=True)).reason == "SAFETY_INVARIANT_VIOLATION"
    assert evaluate_probe_preflight(valid_state(orders_authorized=True)).reason == "SAFETY_INVARIANT_VIOLATION"


def test_missing_lifecycle_approval_blocks():
    assert evaluate_probe_preflight(valid_state(operator_approved_lifecycle=False)).reason == "LIFECYCLE_APPROVAL_REQUIRED"
