from __future__ import annotations

import json

import pytest

from production_capture_guard import (
    OneUseGuardError,
    RequestBudgetExceeded,
    TotalRequestBudget,
    consume_one_use_guard,
)


def test_budget_counts_authentication_and_data_requests_together() -> None:
    budget = TotalRequestBudget(max_requests=6)
    budget.before_request("oauth-token")
    for number in range(1, 6):
        budget.before_request(f"market-data-{number}")
    assert budget.attempts == 6
    with pytest.raises(RequestBudgetExceeded):
        budget.before_request("market-data-6")
    assert budget.attempts == 6


def test_budget_charges_before_io_so_failed_attempts_count() -> None:
    budget = TotalRequestBudget(max_requests=1)
    budget.before_request("oauth-token-attempt")
    with pytest.raises(RequestBudgetExceeded):
        budget.before_request("market-data-1")
    assert budget.attempts == 1


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "6"])
def test_budget_rejects_invalid_maximum(value) -> None:
    with pytest.raises(ValueError):
        TotalRequestBudget(value)


def test_one_use_guard_is_created_with_non_secret_metadata(tmp_path) -> None:
    path = tmp_path / "fresh.consumed"
    result = consume_one_use_guard(path, run_id="offline-test-run", max_requests=6)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert result == saved
    assert saved == {
        "schema_version": 1,
        "run_id": "offline-test-run",
        "max_total_http_requests": 6,
        "state": "CONSUMED",
    }
    assert "token" not in path.read_text(encoding="utf-8").lower()
    assert "secret" not in path.read_text(encoding="utf-8").lower()


def test_one_use_guard_rejects_reuse_without_overwriting(tmp_path) -> None:
    path = tmp_path / "already.consumed"
    path.write_text('{"state":"PREEXISTING"}\n', encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(OneUseGuardError, match="already exists"):
        consume_one_use_guard(path, run_id="second-run", max_requests=6)
    assert path.read_bytes() == before


def test_guard_rejects_invalid_inputs_before_creating_file(tmp_path) -> None:
    path = tmp_path / "bad.consumed"
    with pytest.raises(OneUseGuardError):
        consume_one_use_guard(path, run_id="", max_requests=6)
    with pytest.raises(OneUseGuardError):
        consume_one_use_guard(path, run_id="test", max_requests=0)
    assert not path.exists()
