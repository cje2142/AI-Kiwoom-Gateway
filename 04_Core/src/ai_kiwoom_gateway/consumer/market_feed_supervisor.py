"""Pure, fail-closed policy model for Issue #22 bounded feed runs.

This module intentionally contains no scheduler, provider client, token handling,
database access, service control, or background task. It plans a synthetic run
and models terminal stop policy only. Production readiness is a checklist result,
never an instruction to start a Production feed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import Enum

from ai_kiwoom_gateway.consumer.market_feed_state import (
    DEFAULT_MARKET_REQUEST_LIMIT,
)

MARKET_DATA_CADENCE_SECONDS = 600
MAX_RUN_DURATION_SECONDS = 3600
MAX_PASSES_PER_RUN = 6
MAX_FRESHNESS_AGE_SECONDS = 300
MAX_CONSECUTIVE_INCOMPLETE_PASSES = 2

MARKETS = ("KOSPI", "KOSDAQ")
ENDPOINTS = ("ka90005", "ka20001", "ka10051")
REQUESTS_PER_PASS = len(MARKETS) * len(ENDPOINTS)
PLANNED_MARKET_REQUEST_ATTEMPTS = MAX_PASSES_PER_RUN * REQUESTS_PER_PASS

if PLANNED_MARKET_REQUEST_ATTEMPTS != DEFAULT_MARKET_REQUEST_LIMIT:
    raise RuntimeError(
        "bounded-run plan does not match durable market request budget"
    )


class CycleOutcome(str, Enum):
    COMPLETE = "COMPLETE"
    INCOMPLETE = "INCOMPLETE"
    HTTP_429 = "HTTP_429"
    AUTHENTICATION_FAILURE = "AUTHENTICATION_FAILURE"
    STORAGE_LOCK_FAILURE = "STORAGE_LOCK_FAILURE"
    LEDGER_UNAVAILABLE = "LEDGER_UNAVAILABLE"
    CANCELLED = "CANCELLED"
    DEADLINE_REACHED = "DEADLINE_REACHED"


_FATAL_STOP_REASONS = {
    CycleOutcome.HTTP_429: "HTTP_429_STOP",
    CycleOutcome.AUTHENTICATION_FAILURE: "AUTHENTICATION_FAILURE_STOP",
    CycleOutcome.STORAGE_LOCK_FAILURE: "STORAGE_LOCK_FAILURE_STOP",
    CycleOutcome.LEDGER_UNAVAILABLE: "REQUEST_LEDGER_UNAVAILABLE_STOP",
    CycleOutcome.CANCELLED: "CANCELLED_STOP",
    CycleOutcome.DEADLINE_REACHED: "RUN_DEADLINE_STOP",
}


@dataclass(frozen=True, slots=True)
class MarketRequestTarget:
    market: str
    endpoint: str


@dataclass(frozen=True, slots=True)
class PlannedPass:
    ordinal: int
    offset_seconds: int
    requests: tuple[MarketRequestTarget, ...]


@dataclass(frozen=True, slots=True)
class SyntheticRunPlan:
    started_at_epoch: float
    deadline_epoch: float
    passes: tuple[PlannedPass, ...]

    @property
    def planned_market_request_attempts(self) -> int:
        return sum(len(item.requests) for item in self.passes)


def _valid_epoch(value: float, *, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative epoch")
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be a finite non-negative epoch")
    return result


def build_synthetic_run_plan(started_at_epoch: float) -> SyntheticRunPlan:
    """Return six fixed synthetic pass slots; this function performs no I/O."""
    start = _valid_epoch(started_at_epoch, name="started_at_epoch")
    requests = tuple(
        MarketRequestTarget(market=market, endpoint=endpoint)
        for market in MARKETS
        for endpoint in ENDPOINTS
    )
    passes = tuple(
        PlannedPass(
            ordinal=ordinal,
            offset_seconds=ordinal * MARKET_DATA_CADENCE_SECONDS,
            requests=requests,
        )
        for ordinal in range(MAX_PASSES_PER_RUN)
    )
    plan = SyntheticRunPlan(
        started_at_epoch=start,
        deadline_epoch=start + MAX_RUN_DURATION_SECONDS,
        passes=passes,
    )
    if plan.planned_market_request_attempts > DEFAULT_MARKET_REQUEST_LIMIT:
        raise RuntimeError("synthetic plan exceeds the durable market request budget")
    return plan


def must_stop_for_deadline(started_at_epoch: float, now_epoch: float) -> bool:
    """Fail closed at 60 minutes or if the system clock moves backwards."""
    start = _valid_epoch(started_at_epoch, name="started_at_epoch")
    now = _valid_epoch(now_epoch, name="now_epoch")
    if now < start:
        return True
    return now - start >= MAX_RUN_DURATION_SECONDS


@dataclass(frozen=True, slots=True)
class RunProgress:
    completed_passes: int = 0
    consecutive_incomplete_passes: int = 0
    stopped: bool = False
    stop_reason: str | None = None


def record_cycle_outcome(
    progress: RunProgress,
    outcome: CycleOutcome,
) -> RunProgress:
    """Pure state transition; never retries or launches another cycle."""
    if not isinstance(outcome, CycleOutcome):
        raise ValueError("outcome must be a CycleOutcome")
    if progress.stopped:
        return progress

    fatal_reason = _FATAL_STOP_REASONS.get(outcome)
    if fatal_reason is not None:
        return replace(progress, stopped=True, stop_reason=fatal_reason)

    if progress.completed_passes < 0 or progress.completed_passes >= MAX_PASSES_PER_RUN:
        return replace(
            progress,
            stopped=True,
            stop_reason="MAX_PASSES_REACHED",
        )

    completed = progress.completed_passes + 1
    if outcome is CycleOutcome.COMPLETE:
        incomplete_streak = 0
    elif outcome is CycleOutcome.INCOMPLETE:
        incomplete_streak = progress.consecutive_incomplete_passes + 1
    else:
        raise ValueError(f"unsupported cycle outcome: {outcome}")

    if incomplete_streak >= MAX_CONSECUTIVE_INCOMPLETE_PASSES:
        return RunProgress(
            completed_passes=completed,
            consecutive_incomplete_passes=incomplete_streak,
            stopped=True,
            stop_reason="TWO_CONSECUTIVE_INCOMPLETE_PASSES",
        )
    if completed >= MAX_PASSES_PER_RUN:
        return RunProgress(
            completed_passes=completed,
            consecutive_incomplete_passes=incomplete_streak,
            stopped=True,
            stop_reason="MAX_PASSES_REACHED",
        )
    return RunProgress(
        completed_passes=completed,
        consecutive_incomplete_passes=incomplete_streak,
        stopped=False,
        stop_reason=None,
    )


@dataclass(frozen=True, slots=True)
class ProductionGateEvidence:
    """Evidence checklist only. True fields do not enable or start anything."""

    oauth_budget_approved: bool = False
    oauth_max_attempts_per_run: int | None = None
    official_market_calendar_verified: bool = False
    operating_window_approved: bool = False
    monitoring_owner_confirmed: bool = False
    durable_writer_scheduler_validated: bool = False
    historical_rejection_review_complete: bool = False
    stale_window_behavior_accepted: bool = False
    cadence_freshness_policy_resolved: bool = False
    synthetic_acceptance_passed: bool = False
    production_request_authorized: bool = False
    live_maintenance_authorized: bool = False


def production_gate_blockers(
    evidence: ProductionGateEvidence,
) -> tuple[str, ...]:
    """Return stable blocking codes; malformed evidence always fails closed.

    This is a pure checklist calculation: it does not grant permission or
    perform I/O. Boolean approval fields require actual bool values, not
    truthy substitutes such as 1 or the string "false".
    """
    if not isinstance(evidence, ProductionGateEvidence):
        return ("PRODUCTION_GATE_EVIDENCE_INVALID",)

    blockers: list[str] = []
    budget = evidence.oauth_max_attempts_per_run
    if budget is None:
        blockers.append("OAUTH_BUDGET_UNSET")
    elif isinstance(budget, bool) or not isinstance(budget, int) or budget <= 0:
        blockers.append("OAUTH_BUDGET_INVALID")

    if type(evidence.oauth_budget_approved) is not bool:
        blockers.append("OAUTH_BUDGET_APPROVAL_EVIDENCE_INVALID")
    if evidence.oauth_budget_approved is not True:
        blockers.append("OAUTH_BUDGET_NOT_APPROVED")

    if type(evidence.official_market_calendar_verified) is not bool:
        blockers.append("OFFICIAL_MARKET_CALENDAR_EVIDENCE_INVALID")
    if evidence.official_market_calendar_verified is not True:
        blockers.append("OFFICIAL_MARKET_CALENDAR_UNVERIFIED")

    if type(evidence.operating_window_approved) is not bool:
        blockers.append("OPERATING_WINDOW_EVIDENCE_INVALID")
    if evidence.operating_window_approved is not True:
        blockers.append("OPERATING_WINDOW_NOT_APPROVED")

    if type(evidence.monitoring_owner_confirmed) is not bool:
        blockers.append("MONITORING_OWNER_EVIDENCE_INVALID")
    if evidence.monitoring_owner_confirmed is not True:
        blockers.append("MONITORING_OWNER_UNCONFIRMED")

    if type(evidence.durable_writer_scheduler_validated) is not bool:
        blockers.append("PRODUCER_SCHEDULER_EVIDENCE_INVALID")
    if evidence.durable_writer_scheduler_validated is not True:
        blockers.append("PRODUCER_SCHEDULER_NOT_VALIDATED")

    if type(evidence.historical_rejection_review_complete) is not bool:
        blockers.append("HISTORICAL_REJECTION_REVIEW_EVIDENCE_INVALID")
    if evidence.historical_rejection_review_complete is not True:
        blockers.append("HISTORICAL_REJECTION_REVIEW_INCOMPLETE")

    if type(evidence.stale_window_behavior_accepted) is not bool:
        blockers.append("STALE_WINDOW_BEHAVIOR_EVIDENCE_INVALID")
    if evidence.stale_window_behavior_accepted is not True:
        blockers.append("STALE_WINDOW_BEHAVIOR_UNACCEPTED")

    if type(evidence.cadence_freshness_policy_resolved) is not bool:
        blockers.append("CADENCE_FRESHNESS_POLICY_EVIDENCE_INVALID")
    if MARKET_DATA_CADENCE_SECONDS > MAX_FRESHNESS_AGE_SECONDS:
        # A checkbox cannot override the numeric incompatibility itself.
        blockers.append("CADENCE_EXCEEDS_FRESHNESS_LIMIT")
        if evidence.cadence_freshness_policy_resolved is not True:
            blockers.append("CADENCE_FRESHNESS_POLICY_UNRESOLVED")

    if type(evidence.synthetic_acceptance_passed) is not bool:
        blockers.append("SYNTHETIC_ACCEPTANCE_EVIDENCE_INVALID")
    if evidence.synthetic_acceptance_passed is not True:
        blockers.append("SYNTHETIC_ACCEPTANCE_NOT_CONFIRMED")

    if type(evidence.production_request_authorized) is not bool:
        blockers.append("PRODUCTION_REQUEST_AUTHORIZATION_INVALID")
    if evidence.production_request_authorized is not True:
        blockers.append("PRODUCTION_REQUEST_NOT_AUTHORIZED")

    if type(evidence.live_maintenance_authorized) is not bool:
        blockers.append("LIVE_MAINTENANCE_AUTHORIZATION_INVALID")
    if evidence.live_maintenance_authorized is not True:
        blockers.append("LIVE_MAINTENANCE_NOT_AUTHORIZED")

    return tuple(blockers)
