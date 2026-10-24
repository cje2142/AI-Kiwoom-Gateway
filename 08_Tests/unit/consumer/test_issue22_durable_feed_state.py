from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from ai_kiwoom_gateway.consumer.market_feed_state import (
    CursorCheckpointError,
    DuplicateMarketRequestAttempt,
    MarketFeedStateError,
    MarketFeedStateStore,
    MarketRequestBudgetExceeded,
    ProducerLeaseConflict,
)


def _state(tmp_path: Path) -> MarketFeedStateStore:
    return MarketFeedStateStore(tmp_path / "market-feed-control.sqlite3")


def _reserve(
    state: MarketFeedStateStore,
    index: int,
    *,
    at_epoch: float = 1000.0,
    limit: int = 36,
    owner_id: str = "producer-a",
) -> int:
    return state.reserve_market_request_attempt(
        attempt_id=f"attempt-{index}",
        owner_id=owner_id,
        market="KOSPI" if index % 2 == 0 else "KOSDAQ",
        endpoint=("ka90005", "ka20001", "ka10051")[index % 3],
        at_epoch=at_epoch,
        max_attempts=limit,
    )


def test_request_budget_counts_failed_or_unfinished_attempt_reservations_and_survives_reopen(tmp_path) -> None:
    state = _state(tmp_path)
    state.acquire_producer_lease(owner_id="producer-a", at_epoch=1000.0, lease_seconds=3600.0)
    for index in range(36):
        assert _reserve(state, index) == index + 1

    # A new Python object represents a process restart. The ledger is not reset.
    restarted = MarketFeedStateStore(state.database_path)
    assert restarted.request_attempts_in_window(at_epoch=1000.0) == 36
    with pytest.raises(MarketRequestBudgetExceeded):
        _reserve(restarted, 36)

    # The exact rolling-window boundary frees the old attempts. The prior
    # producer lease has expired, so a new owner explicitly acquires it.
    restarted.acquire_producer_lease(
        owner_id="producer-b", at_epoch=4600.0, lease_seconds=3600.0
    )
    assert _reserve(
        restarted, 37, at_epoch=4600.0, owner_id="producer-b"
    ) == 1


def test_attempt_ids_are_unique_and_only_approved_readonly_scope_is_accepted(tmp_path) -> None:
    state = _state(tmp_path)
    state.acquire_producer_lease(owner_id="producer-a", at_epoch=1000.0, lease_seconds=3600.0)
    _reserve(state, 1)
    with pytest.raises(DuplicateMarketRequestAttempt):
        _reserve(state, 1)
    with pytest.raises(ValueError, match="approved read-only scope"):
        state.reserve_market_request_attempt(
            attempt_id="account-endpoint-attempt",
            owner_id="producer-a",
            market="KOSPI",
            endpoint="account_balance",
            at_epoch=1000.0,
        )


def test_concurrent_request_reservations_do_not_exceed_atomic_budget(tmp_path) -> None:
    state = _state(tmp_path)
    state.acquire_producer_lease(
        owner_id="concurrent-producer", at_epoch=2000.0, lease_seconds=3600.0
    )

    def attempt(index: int) -> str:
        try:
            state.reserve_market_request_attempt(
                attempt_id=f"concurrent-{index}",
                owner_id="concurrent-producer",
                market="KOSPI" if index % 2 == 0 else "KOSDAQ",
                endpoint=("ka90005", "ka20001", "ka10051")[index % 3],
                at_epoch=2000.0,
                max_attempts=12,
            )
            return "reserved"
        except MarketRequestBudgetExceeded:
            return "blocked"

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(attempt, range(24)))

    assert results.count("reserved") == 12
    assert results.count("blocked") == 12
    assert MarketFeedStateStore(state.database_path).request_attempts_in_window(
        at_epoch=2000.0
    ) == 12


def test_producer_lease_prevents_overlap_and_allows_expired_lease_recovery(tmp_path) -> None:
    state = _state(tmp_path)
    assert state.acquire_producer_lease(owner_id="producer-a", at_epoch=100.0, lease_seconds=30.0) == 130.0

    with pytest.raises(ProducerLeaseConflict):
        state.acquire_producer_lease(owner_id="producer-b", at_epoch=110.0, lease_seconds=30.0)

    assert state.acquire_producer_lease(owner_id="producer-b", at_epoch=131.0, lease_seconds=30.0) == 161.0
    with pytest.raises(ProducerLeaseConflict):
        state.heartbeat_producer_lease(owner_id="producer-a", at_epoch=132.0, lease_seconds=30.0)
    assert state.release_producer_lease(owner_id="producer-b") is True
    assert state.release_producer_lease(owner_id="producer-b") is False


def test_cursor_checkpoint_survives_reopen_and_never_moves_backwards(tmp_path) -> None:
    state = _state(tmp_path)
    assert state.load_or_initialize_cursor(
        consumer_id="consumer-a",
        source_id="source-hash-a",
        start_after_sequence=0,
        at_epoch=100.0,
    ) == 0
    assert state.advance_cursor(
        consumer_id="consumer-a",
        source_id="source-hash-a",
        store_sequence=17,
        at_epoch=101.0,
    ) == 17

    restarted = MarketFeedStateStore(state.database_path)
    assert restarted.load_or_initialize_cursor(
        consumer_id="consumer-a",
        source_id="source-hash-a",
        start_after_sequence=0,
        at_epoch=102.0,
    ) == 17
    with pytest.raises(CursorCheckpointError, match="cannot move backwards"):
        restarted.advance_cursor(
            consumer_id="consumer-a",
            source_id="source-hash-a",
            store_sequence=16,
            at_epoch=103.0,
        )
    with pytest.raises(CursorCheckpointError, match="different source"):
        restarted.get_cursor(consumer_id="consumer-a", source_id="source-hash-b")


def test_existing_incompatible_state_database_is_refused_without_mutation(tmp_path) -> None:
    database = tmp_path / "incompatible.sqlite3"
    connection = sqlite3.connect(database)
    try:
        connection.execute("CREATE TABLE unrelated (value TEXT)")
        connection.execute("INSERT INTO unrelated VALUES ('preserve-me')")
        connection.commit()
    finally:
        connection.close()
    before = database.read_bytes()

    with pytest.raises(MarketFeedStateError, match="schema is incomplete"):
        MarketFeedStateStore(database)

    assert database.read_bytes() == before


def test_missing_state_database_fails_closed_instead_of_reinitializing(tmp_path) -> None:
    state = _state(tmp_path)
    database = state.database_path
    database.unlink()

    with pytest.raises(FileNotFoundError, match="state database is missing"):
        state.request_attempts_in_window(at_epoch=1000.0)
    assert not database.exists()



def test_request_reservation_requires_a_current_producer_lease(tmp_path) -> None:
    state = _state(tmp_path)
    with pytest.raises(ProducerLeaseConflict, match="requires the current producer lease"):
        state.reserve_market_request_attempt(
            attempt_id="without-lease",
            owner_id="unclaimed-producer",
            market="KOSPI",
            endpoint="ka90005",
            at_epoch=1000.0,
        )
    assert state.request_attempts_in_window(at_epoch=1000.0) == 0
