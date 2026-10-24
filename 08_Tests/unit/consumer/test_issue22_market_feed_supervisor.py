from __future__ import annotations

from dataclasses import replace

import pytest

from ai_kiwoom_gateway.consumer import market_feed_supervisor as supervisor_module
from ai_kiwoom_gateway.consumer.market_feed_state import (
    DEFAULT_MARKET_REQUEST_LIMIT,
)
from ai_kiwoom_gateway.consumer.market_feed_supervisor import (
    ENDPOINTS,
    MARKETS,
    MARKET_DATA_CADENCE_SECONDS,
    MAX_CONSECUTIVE_INCOMPLETE_PASSES,
    MAX_FRESHNESS_AGE_SECONDS,
    MAX_PASSES_PER_RUN,
    MAX_RUN_DURATION_SECONDS,
    PLANNED_MARKET_REQUEST_ATTEMPTS,
    REQUESTS_PER_PASS,
    CycleOutcome,
    ProductionGateEvidence,
    RunProgress,
    build_synthetic_run_plan,
    must_stop_for_deadline,
    production_gate_blockers,
    record_cycle_outcome,
)


def test_synthetic_plan_has_six_passes_and_no_seventh_at_the_deadline() -> None:
    start = 1_800_000_000.0
    plan = build_synthetic_run_plan(start)

    assert plan.started_at_epoch == start
    assert plan.deadline_epoch == start + 3600
    assert [item.ordinal for item in plan.passes] == [0, 1, 2, 3, 4, 5]
    assert [item.offset_seconds for item in plan.passes] == [
        0, 600, 1200, 1800, 2400, 3000
    ]
    assert all(item.offset_seconds < MAX_RUN_DURATION_SECONDS for item in plan.passes)
    assert plan.planned_market_request_attempts == 36
    assert plan.planned_market_request_attempts == DEFAULT_MARKET_REQUEST_LIMIT
    assert PLANNED_MARKET_REQUEST_ATTEMPTS == DEFAULT_MARKET_REQUEST_LIMIT
    assert MARKET_DATA_CADENCE_SECONDS == 600
    assert MAX_FRESHNESS_AGE_SECONDS == 300


def test_each_synthetic_pass_has_exact_six_allowed_market_endpoint_pairs() -> None:
    plan = build_synthetic_run_plan(1000.0)
    expected = [
        (market, endpoint)
        for market in MARKETS
        for endpoint in ENDPOINTS
    ]
    for planned_pass in plan.passes:
        assert [(item.market, item.endpoint) for item in planned_pass.requests] == expected
        assert len(planned_pass.requests) == REQUESTS_PER_PASS == 6


@pytest.mark.parametrize("bad_start", [True, -1, float("nan"), float("inf"), "1000", None])
def test_synthetic_plan_rejects_invalid_start_epoch(bad_start) -> None:
    with pytest.raises(ValueError, match="started_at_epoch"):
        build_synthetic_run_plan(bad_start)


@pytest.mark.parametrize(
    ("elapsed", "expected_stop"),
    [(0, False), (3599, False), (3600, True), (3601, True), (-1, True)],
)
def test_deadline_guard_stops_at_sixty_minutes_and_on_backward_clock(
    elapsed: int, expected_stop: bool
) -> None:
    start = 10_000.0
    assert must_stop_for_deadline(start, start + elapsed) is expected_stop


@pytest.mark.parametrize("bad_now", [True, -1, float("nan"), float("inf"), None])
def test_deadline_guard_rejects_invalid_clock_value(bad_now) -> None:
    with pytest.raises(ValueError, match="now_epoch"):
        must_stop_for_deadline(1000.0, bad_now)


def test_production_gate_is_blocked_by_default_and_returns_stable_reason_codes() -> None:
    blockers = production_gate_blockers(ProductionGateEvidence())
    assert blockers == (
        "OAUTH_BUDGET_UNSET",
        "OAUTH_BUDGET_NOT_APPROVED",
        "OFFICIAL_MARKET_CALENDAR_UNVERIFIED",
        "OPERATING_WINDOW_NOT_APPROVED",
        "MONITORING_OWNER_UNCONFIRMED",
        "PRODUCER_SCHEDULER_NOT_VALIDATED",
        "HISTORICAL_REJECTION_REVIEW_INCOMPLETE",
        "STALE_WINDOW_BEHAVIOR_UNACCEPTED",
        "CADENCE_EXCEEDS_FRESHNESS_LIMIT",
        "CADENCE_FRESHNESS_POLICY_UNRESOLVED",
        "SYNTHETIC_ACCEPTANCE_NOT_CONFIRMED",
        "PRODUCTION_REQUEST_NOT_AUTHORIZED",
        "LIVE_MAINTENANCE_NOT_AUTHORIZED",
    )


@pytest.mark.parametrize("bad_budget", [0, -1, True, 1.5])
def test_production_gate_rejects_invalid_oauth_budget_even_when_other_evidence_is_true(
    bad_budget,
) -> None:
    full = ProductionGateEvidence(
        oauth_budget_approved=True,
        oauth_max_attempts_per_run=10,
        official_market_calendar_verified=True,
        operating_window_approved=True,
        monitoring_owner_confirmed=True,
        durable_writer_scheduler_validated=True,
        historical_rejection_review_complete=True,
        stale_window_behavior_accepted=True,
        cadence_freshness_policy_resolved=True,
        synthetic_acceptance_passed=True,
        production_request_authorized=True,
        live_maintenance_authorized=True,
    )
    blockers = production_gate_blockers(
        replace(full, oauth_max_attempts_per_run=bad_budget)
    )
    assert "OAUTH_BUDGET_INVALID" in blockers
    assert "OAUTH_BUDGET_UNSET" not in blockers


def test_production_gate_still_requires_explicit_oauth_approval_for_positive_budget() -> None:
    evidence = ProductionGateEvidence(oauth_max_attempts_per_run=10)
    blockers = production_gate_blockers(evidence)
    assert "OAUTH_BUDGET_NOT_APPROVED" in blockers
    assert "OAUTH_BUDGET_INVALID" not in blockers


def test_production_gate_reports_no_blockers_only_when_all_evidence_fields_are_explicit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Test the no-blocker case only under a numerically compatible policy.
    monkeypatch.setattr(
        supervisor_module,
        "MARKET_DATA_CADENCE_SECONDS",
        supervisor_module.MAX_FRESHNESS_AGE_SECONDS,
    )
    complete_evidence = ProductionGateEvidence(
        oauth_budget_approved=True,
        oauth_max_attempts_per_run=10,
        official_market_calendar_verified=True,
        operating_window_approved=True,
        monitoring_owner_confirmed=True,
        durable_writer_scheduler_validated=True,
        historical_rejection_review_complete=True,
        stale_window_behavior_accepted=True,
        cadence_freshness_policy_resolved=True,
        synthetic_acceptance_passed=True,
        production_request_authorized=True,
        live_maintenance_authorized=True,
    )
    # This is a pure checklist calculation only; it never starts a feed.
    assert production_gate_blockers(complete_evidence) == ()


def test_complete_passes_stop_at_six_and_never_schedule_a_seventh() -> None:
    progress = RunProgress()
    for _ in range(MAX_PASSES_PER_RUN):
        progress = record_cycle_outcome(progress, CycleOutcome.COMPLETE)
    assert progress.completed_passes == 6
    assert progress.consecutive_incomplete_passes == 0
    assert progress.stopped is True
    assert progress.stop_reason == "MAX_PASSES_REACHED"
    assert MAX_PASSES_PER_RUN == 6
    assert MAX_CONSECUTIVE_INCOMPLETE_PASSES == 2


def test_one_incomplete_pass_does_not_stop_but_a_complete_pass_resets_the_streak() -> None:
    progress = record_cycle_outcome(RunProgress(), CycleOutcome.INCOMPLETE)
    assert progress.completed_passes == 1
    assert progress.consecutive_incomplete_passes == 1
    assert progress.stopped is False

    progress = record_cycle_outcome(progress, CycleOutcome.COMPLETE)
    assert progress.completed_passes == 2
    assert progress.consecutive_incomplete_passes == 0
    assert progress.stopped is False


def test_two_consecutive_incomplete_passes_stop_the_run() -> None:
    progress = record_cycle_outcome(RunProgress(), CycleOutcome.INCOMPLETE)
    progress = record_cycle_outcome(progress, CycleOutcome.INCOMPLETE)
    assert progress.completed_passes == 2
    assert progress.consecutive_incomplete_passes == 2
    assert progress.stopped is True
    assert progress.stop_reason == "TWO_CONSECUTIVE_INCOMPLETE_PASSES"


@pytest.mark.parametrize(
    ("outcome", "reason"),
    [
        (CycleOutcome.HTTP_429, "HTTP_429_STOP"),
        (CycleOutcome.AUTHENTICATION_FAILURE, "AUTHENTICATION_FAILURE_STOP"),
        (CycleOutcome.STORAGE_LOCK_FAILURE, "STORAGE_LOCK_FAILURE_STOP"),
        (CycleOutcome.LEDGER_UNAVAILABLE, "REQUEST_LEDGER_UNAVAILABLE_STOP"),
        (CycleOutcome.CANCELLED, "CANCELLED_STOP"),
        (CycleOutcome.DEADLINE_REACHED, "RUN_DEADLINE_STOP"),
    ],
)
def test_fatal_conditions_stop_immediately_without_retry_or_next_pass(
    outcome: CycleOutcome, reason: str
) -> None:
    progress = RunProgress(completed_passes=1, consecutive_incomplete_passes=0)
    stopped = record_cycle_outcome(progress, outcome)
    assert stopped.stopped is True
    assert stopped.stop_reason == reason
    assert stopped.completed_passes == progress.completed_passes


def test_stopped_run_progress_is_terminal_and_does_not_advance() -> None:
    stopped = RunProgress(
        completed_passes=2,
        consecutive_incomplete_passes=2,
        stopped=True,
        stop_reason="TWO_CONSECUTIVE_INCOMPLETE_PASSES",
    )
    assert record_cycle_outcome(stopped, CycleOutcome.COMPLETE) == stopped


_BOOLEAN_EVIDENCE_CASES = [
    ("oauth_budget_approved", "OAUTH_BUDGET_APPROVAL_EVIDENCE_INVALID", "OAUTH_BUDGET_NOT_APPROVED"),
    ("official_market_calendar_verified", "OFFICIAL_MARKET_CALENDAR_EVIDENCE_INVALID", "OFFICIAL_MARKET_CALENDAR_UNVERIFIED"),
    ("operating_window_approved", "OPERATING_WINDOW_EVIDENCE_INVALID", "OPERATING_WINDOW_NOT_APPROVED"),
    ("monitoring_owner_confirmed", "MONITORING_OWNER_EVIDENCE_INVALID", "MONITORING_OWNER_UNCONFIRMED"),
    ("durable_writer_scheduler_validated", "PRODUCER_SCHEDULER_EVIDENCE_INVALID", "PRODUCER_SCHEDULER_NOT_VALIDATED"),
    ("historical_rejection_review_complete", "HISTORICAL_REJECTION_REVIEW_EVIDENCE_INVALID", "HISTORICAL_REJECTION_REVIEW_INCOMPLETE"),
    ("stale_window_behavior_accepted", "STALE_WINDOW_BEHAVIOR_EVIDENCE_INVALID", "STALE_WINDOW_BEHAVIOR_UNACCEPTED"),
    ("cadence_freshness_policy_resolved", "CADENCE_FRESHNESS_POLICY_EVIDENCE_INVALID", "CADENCE_FRESHNESS_POLICY_UNRESOLVED"),
    ("synthetic_acceptance_passed", "SYNTHETIC_ACCEPTANCE_EVIDENCE_INVALID", "SYNTHETIC_ACCEPTANCE_NOT_CONFIRMED"),
    ("production_request_authorized", "PRODUCTION_REQUEST_AUTHORIZATION_INVALID", "PRODUCTION_REQUEST_NOT_AUTHORIZED"),
    ("live_maintenance_authorized", "LIVE_MAINTENANCE_AUTHORIZATION_INVALID", "LIVE_MAINTENANCE_NOT_AUTHORIZED"),
]


def _complete_production_evidence() -> ProductionGateEvidence:
    return ProductionGateEvidence(
        oauth_budget_approved=True,
        oauth_max_attempts_per_run=10,
        official_market_calendar_verified=True,
        operating_window_approved=True,
        monitoring_owner_confirmed=True,
        durable_writer_scheduler_validated=True,
        historical_rejection_review_complete=True,
        stale_window_behavior_accepted=True,
        cadence_freshness_policy_resolved=True,
        synthetic_acceptance_passed=True,
        production_request_authorized=True,
        live_maintenance_authorized=True,
    )


@pytest.mark.parametrize(
    ("field_name", "invalid_code", "required_code"),
    _BOOLEAN_EVIDENCE_CASES,
)
@pytest.mark.parametrize("invalid_value", [None, "false", 1])
def test_production_gate_fails_closed_on_non_boolean_evidence(
    field_name: str,
    invalid_code: str,
    required_code: str,
    invalid_value,
) -> None:
    malformed = replace(
        _complete_production_evidence(),
        **{field_name: invalid_value},
    )
    blockers = production_gate_blockers(malformed)
    assert invalid_code in blockers
    # Invalid truthy values must not satisfy the actual requirement.
    assert required_code in blockers


@pytest.mark.parametrize("invalid_evidence", [None, object(), "not evidence"])
def test_production_gate_fails_closed_for_invalid_evidence_object(
    invalid_evidence,
) -> None:
    assert production_gate_blockers(invalid_evidence) == (
        "PRODUCTION_GATE_EVIDENCE_INVALID",
    )



@pytest.mark.parametrize(
    ("resolved", "expects_blocker"),
    [(False, True), (True, False)],
)
def test_production_gate_requires_explicit_cadence_freshness_resolution(
    resolved: bool,
    expects_blocker: bool,
) -> None:
    assert MARKET_DATA_CADENCE_SECONDS > MAX_FRESHNESS_AGE_SECONDS
    evidence = replace(
        _complete_production_evidence(),
        cadence_freshness_policy_resolved=resolved,
    )
    blockers = production_gate_blockers(evidence)
    assert ("CADENCE_FRESHNESS_POLICY_UNRESOLVED" in blockers) is expects_blocker 


@pytest.mark.parametrize(
    ("cadence_seconds", "resolved_flag", "expects_hard_block"),
    [
        (600, False, True),
        (600, True, True),
        (300, True, False),
    ],
)
def test_numeric_cadence_freshness_guard_cannot_be_overridden_by_checklist_flag(
    monkeypatch: pytest.MonkeyPatch,
    cadence_seconds: int,
    resolved_flag: bool,
    expects_hard_block: bool,
) -> None:
    monkeypatch.setattr(
        supervisor_module,
        "MARKET_DATA_CADENCE_SECONDS",
        cadence_seconds,
    )
    evidence = replace(
        _complete_production_evidence(),
        cadence_freshness_policy_resolved=resolved_flag,
    )
    blockers = production_gate_blockers(evidence)
    assert ("CADENCE_EXCEEDS_FRESHNESS_LIMIT" in blockers) is expects_hard_block
    if cadence_seconds > MAX_FRESHNESS_AGE_SECONDS and not resolved_flag:
        assert "CADENCE_FRESHNESS_POLICY_UNRESOLVED" in blockers
    if cadence_seconds > MAX_FRESHNESS_AGE_SECONDS and resolved_flag:
        assert "CADENCE_FRESHNESS_POLICY_UNRESOLVED" not in blockers
