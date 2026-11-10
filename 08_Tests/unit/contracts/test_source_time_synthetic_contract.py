"""Offline contract tests for source-time parsing and fail-closed freshness.

These tests define parser/gate behavior only. They do not certify any Kiwoom
endpoint's timestamp semantics or promote candidate fields to Source-Time.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest


MAX_AGE_SECONDS = 300


def parse_full_datetime(raw: Any) -> datetime | None:
    """Parse only an explicit YYYYMMDDHHmmss value; timezone is not inferred."""
    if not isinstance(raw, str) or len(raw) != 14 or not raw.isascii() or not raw.isdigit():
        return None
    try:
        # Naive on purpose: the official field semantics must supply timezone
        # before this value can become a normalized UTC Source-Time.
        return datetime.strptime(raw, "%Y%m%d%H%M%S")
    except ValueError:
        return None


def parse_explicit_offset_datetime(raw: Any) -> datetime | None:
    """Parse ISO-8601 only when an explicit UTC offset is present."""
    if not isinstance(raw, str) or not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def bind_time_only_to_request_date(
    raw_time: Any,
    request_date: Any,
    *,
    date_binding_verified: bool = False,
) -> datetime | None:
    """Synthetic oracle: bind only when an external contract proves the date relation.

    The returned value remains naive; this helper does not establish timezone
    or event semantics and therefore cannot pass the freshness gate by itself.
    """
    if not date_binding_verified:
        return None
    if (
        not isinstance(raw_time, str)
        or len(raw_time) != 6
        or not raw_time.isascii()
        or not raw_time.isdigit()
        or not isinstance(request_date, str)
        or len(request_date) != 8
        or not request_date.isascii()
        or not request_date.isdigit()
    ):
        return None
    try:
        date_value = datetime.strptime(request_date, "%Y%m%d").date()
        time_value = datetime.strptime(raw_time, "%H%M%S").time()
    except ValueError:
        return None
    return datetime.combine(date_value, time_value)


def check_request_date_consistency(request_date: Any, row_timestamp: Any) -> str:
    """Compare explicit dates without rewriting or repairing the row timestamp."""
    if (
        not isinstance(request_date, str)
        or len(request_date) != 8
        or not request_date.isascii()
        or not request_date.isdigit()
    ):
        return "INVALID"
    try:
        datetime.strptime(request_date, "%Y%m%d")
    except ValueError:
        return "INVALID"
    parsed_row = parse_full_datetime(row_timestamp)
    if parsed_row is None:
        return "INVALID"
    return "MATCH" if request_date == parsed_row.strftime("%Y%m%d") else "CONFLICT"


def classify_timestamp_semantics(
    semantic: Any = None,
    *,
    authoritative_evidence: bool = False,
) -> str:
    """Do not infer event/bar/aggregate semantics from a field name or shape."""
    allowed = {"TICK_EVENT", "BAR_MARKER", "AGGREGATE_OBSERVATION"}
    if not authoritative_evidence or semantic not in allowed:
        return "UNKNOWN"
    return semantic


def source_time_gate(
    source_time: datetime | None,
    *,
    now: datetime,
    max_age_seconds: int = MAX_AGE_SECONDS,
) -> str:
    """Return a fail-closed classification; never consult received_at."""
    if source_time is None:
        return "MISSING"
    if source_time.tzinfo is None or source_time.utcoffset() is None:
        return "INVALID"
    if now.tzinfo is None or now.utcoffset() is None:
        return "INVALID"
    age = (now.astimezone(timezone.utc) - source_time.astimezone(timezone.utc)).total_seconds()
    if age < 0:
        return "INVALID"
    if age > max_age_seconds:
        return "STALE"
    return "VERIFIED"


@pytest.mark.parametrize(
    "raw",
    [
        "20261110143000",
        "20240101000000",
        "20261231235959",
    ],
)
def test_full_datetime_shape_parses_without_claiming_timezone(raw: str) -> None:
    parsed = parse_full_datetime(raw)
    assert parsed is not None
    assert parsed.tzinfo is None
    assert parse_explicit_offset_datetime(raw) is None


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        " ",
        "2026111014300",
        "202611101430000",
        "20261110143A00",
        "2026-11-10T14:30:00",
        "２０２６１１１０１４３０００",
        20261110143000,
        [],
        {},
    ],
)
def test_missing_and_malformed_full_datetime_fail_closed(raw: Any) -> None:
    assert parse_full_datetime(raw) is None


@pytest.mark.parametrize(
    ("raw_time", "request_date", "expected"),
    [
        ("093000", "20261110", datetime(2026, 11, 10, 9, 30)),
        ("235959", "20261110", datetime(2026, 11, 10, 23, 59, 59)),
        ("000000", "20261110", datetime(2026, 11, 10, 0, 0, 0)),
        ("09:30:00", "20261110", None),
        ("12345", "20261110", None),
        ("1234567", "20261110", None),
        ("12A456", "20261110", None),
        ("093000", "20260230", None),
        ("093000", None, None),
        (None, "20261110", None),
    ],
)
def test_time_only_requires_verified_date_binding_and_strict_values(
    raw_time: Any, request_date: Any, expected: datetime | None
) -> None:
    assert bind_time_only_to_request_date(
        raw_time, request_date, date_binding_verified=False
    ) is None
    assert bind_time_only_to_request_date(
        raw_time, request_date, date_binding_verified=True
    ) == expected


def test_time_only_explicit_binding_remains_naive_and_fails_freshness_gate() -> None:
    bound = bind_time_only_to_request_date(
        "000005", "20261109", date_binding_verified=True
    )
    assert bound == datetime(2026, 11, 9, 0, 0, 5)
    now = datetime(2026, 11, 9, 0, 0, 6, tzinfo=timezone.utc)
    assert source_time_gate(bound, now=now) == "INVALID"


def test_time_only_cannot_be_bound_to_request_date_even_across_midnight() -> None:
    request_date = "20261109"
    row_time = "000005"
    assert bind_time_only_to_request_date(
        row_time, request_date, date_binding_verified=False
    ) is None


@pytest.mark.parametrize(
    "raw",
    [
        "2026-11-10T14:30:00",
        "2026-11-10 14:30:00",
        "2026-11-10T14:30:00+25:00",
        "not-a-time",
    ],
)
def test_timezone_ambiguous_or_invalid_iso_values_fail_closed(raw: str) -> None:
    assert parse_explicit_offset_datetime(raw) is None


def test_explicit_offset_normalizes_to_utc() -> None:
    assert parse_explicit_offset_datetime("2026-11-10T14:30:00+09:00") == datetime(
        2026, 11, 10, 5, 30, tzinfo=timezone.utc
    )
    assert parse_explicit_offset_datetime("2026-11-10T05:30:00Z") == datetime(
        2026, 11, 10, 5, 30, tzinfo=timezone.utc
    )


def test_future_source_time_is_invalid() -> None:
    now = datetime(2026, 11, 10, 5, 30, tzinfo=timezone.utc)
    future = now + timedelta(seconds=1)
    assert source_time_gate(future, now=now) == "INVALID"


def test_exact_300_seconds_is_accepted_and_older_is_stale() -> None:
    now = datetime(2026, 11, 10, 5, 30, tzinfo=timezone.utc)
    assert source_time_gate(now - timedelta(seconds=300), now=now) == "VERIFIED"
    assert source_time_gate(now - timedelta(seconds=301), now=now) == "STALE"


def test_timezone_equivalent_day_boundary_is_same_instant() -> None:
    utc_value = parse_explicit_offset_datetime("2026-11-09T15:00:00Z")
    kst_value = parse_explicit_offset_datetime("2026-11-10T00:00:00+09:00")
    assert utc_value == kst_value


def test_time_only_cannot_be_bound_to_request_date_even_across_midnight() -> None:
    request_date = "20261109"
    row_time = "000005"
    assert request_date + row_time == "20261109000005"
    assert bind_time_only_to_request_date(
        row_time, request_date, date_binding_verified=False
    ) is None
    # A date concatenation by the caller is not evidence of a provider binding.
    bound = bind_time_only_to_request_date(
        row_time, request_date, date_binding_verified=True
    )
    assert bound == datetime(2026, 11, 9, 0, 0, 5)
    assert bound.tzinfo is None


def test_request_date_mismatch_does_not_rewrite_full_row_timestamp() -> None:
    request_date = "20261110"
    row_timestamp = "20261109235959"
    parsed = parse_full_datetime(row_timestamp)
    assert parsed == datetime(2026, 11, 9, 23, 59, 59)
    # A mismatch is an explicit evidence conflict, not a normalization hint.
    assert request_date != row_timestamp[:8]


def test_naive_full_datetime_is_rejected_by_freshness_gate() -> None:
    parsed = parse_full_datetime("20261110143000")
    now = datetime(2026, 11, 10, 5, 30, tzinfo=timezone.utc)
    assert source_time_gate(parsed, now=now) == "INVALID"


def test_received_at_is_not_a_source_time_fallback() -> None:
    received_at = datetime(2026, 11, 10, 5, 30, tzinfo=timezone.utc)
    # Deliberately no source_time: a fresh receive timestamp cannot satisfy gate.
    assert source_time_gate(None, now=received_at) == "MISSING"


@pytest.mark.parametrize(
    "source_time",
    [
        datetime(2026, 11, 10, 5, 30),
        datetime(2026, 11, 10, 5, 30, tzinfo=timezone.utc),
    ],
)
def test_gate_requires_timezone_aware_now(source_time: datetime) -> None:
    assert source_time_gate(
        source_time,
        now=datetime(2026, 11, 10, 5, 30),
    ) == "INVALID"


@pytest.mark.parametrize("semantic", ["TICK_EVENT", "BAR_MARKER", "AGGREGATE_OBSERVATION"])
def test_semantic_classification_stays_unknown_without_authoritative_evidence(
    semantic: str,
) -> None:
    assert classify_timestamp_semantics(semantic) == "UNKNOWN"
    assert classify_timestamp_semantics(
        semantic, authoritative_evidence=False
    ) == "UNKNOWN"


@pytest.mark.parametrize("semantic", ["TICK_EVENT", "BAR_MARKER", "AGGREGATE_OBSERVATION"])
def test_semantic_label_is_returned_only_with_explicit_authoritative_evidence(
    semantic: str,
) -> None:
    assert classify_timestamp_semantics(
        semantic, authoritative_evidence=True
    ) == semantic


def test_unknown_or_unrecognized_semantics_fail_closed_even_with_evidence_flag() -> None:
    assert classify_timestamp_semantics("cntr_tm") == "UNKNOWN"
    assert classify_timestamp_semantics(
        "cntr_tm", authoritative_evidence=True
    ) == "UNKNOWN"
