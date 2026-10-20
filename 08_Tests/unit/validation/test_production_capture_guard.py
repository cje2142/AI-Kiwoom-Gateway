from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest

from production_capture_guard import (
    BudgetedRestTransport,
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


class _FakeTransport:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[str] = []
        self.fail = fail

    async def request(self, request):
        self.calls.append(request.request_id)
        if self.fail:
            raise RuntimeError("offline fake transport failure")
        return request

    async def aclose(self) -> None:
        return None


def test_budgeted_transport_blocks_over_budget_before_delegate_call() -> None:
    budget = TotalRequestBudget(max_requests=1)
    delegate = _FakeTransport()
    transport = BudgetedRestTransport(delegate, budget)
    request = SimpleNamespace(request_id="oauth-token", method="POST")

    asyncio.run(transport.request(request))
    with pytest.raises(RequestBudgetExceeded):
        asyncio.run(transport.request(SimpleNamespace(request_id="market-data-1", method="GET")))

    assert delegate.calls == ["oauth-token"]
    assert budget.attempts == 1


def test_budgeted_transport_counts_failed_delegate_attempt() -> None:
    budget = TotalRequestBudget(max_requests=1)
    delegate = _FakeTransport(fail=True)
    transport = BudgetedRestTransport(delegate, budget)

    with pytest.raises(RuntimeError, match="offline fake"):
        asyncio.run(transport.request(SimpleNamespace(request_id="oauth-token", method="POST")))

    assert delegate.calls == ["oauth-token"]
    assert budget.attempts == 1



def test_http_status_parser_and_gate_values() -> None:
    from capture_market_snapshot_production_readonly import (
        _http_status_from_transport_status,
    )

    assert _http_status_from_transport_status("HTTP_200") == 200
    assert _http_status_from_transport_status("HTTP_500") == 500
    assert _http_status_from_transport_status("HTTP_099") is None
    assert _http_status_from_transport_status("HTTP_bad") is None
    assert _http_status_from_transport_status(None) is None


def test_output_preflight_rejects_db_outside_capture_directory(tmp_path) -> None:
    from capture_market_snapshot_production_readonly import _prepare_output_paths

    cwd = tmp_path / "repo"
    cwd.mkdir()
    run_dir = cwd / "runtime_data" / "validation" / "run"
    with pytest.raises(SystemExit, match="database path must remain"):
        _prepare_output_paths(
            cwd=cwd,
            run_dir=run_dir,
            db_path=cwd / "outside.sqlite3",
            manifest_path=run_dir / "manifest.json",
            guard_path=cwd / "guards" / "fresh.consumed",
        )


def test_output_preflight_creates_parents_but_not_guard_or_output_dir(tmp_path) -> None:
    from capture_market_snapshot_production_readonly import _prepare_output_paths

    cwd = tmp_path / "repo"
    cwd.mkdir()
    run_dir = cwd / "runtime_data" / "validation" / "run"
    _prepare_output_paths(
        cwd=cwd,
        run_dir=run_dir,
        db_path=run_dir / "raw.sqlite3",
        manifest_path=run_dir / "manifest.json",
        guard_path=cwd / "guards" / "fresh.consumed",
    )
    assert (cwd / "runtime_data" / "validation").is_dir()
    assert (cwd / "guards").is_dir()
    assert not run_dir.exists()
    assert not (cwd / "guards" / "fresh.consumed").exists()


def test_failure_manifest_is_sanitized_and_never_overwrites(tmp_path) -> None:
    from capture_market_snapshot_production_readonly import _write_failure_manifest

    path = tmp_path / "manifest.json"
    _write_failure_manifest(
        path,
        run_id="offline-run",
        db_path=tmp_path / "raw.sqlite3",
        max_requests=7,
        attempts=2,
        phase="collect",
        error_type="TransportUnavailable",
        capture_count=1,
    )
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["status"] == "MARKET_SNAPSHOT_PRODUCTION_CAPTURE_FAILED"
    assert payload["request_budget"]["transport_attempts"] == 2
    assert payload["raw_payloads_included"] is False
    assert "secret" not in path.read_text(encoding="utf-8").lower()
    before = path.read_bytes()
    _write_failure_manifest(
        path,
        run_id="another-run",
        db_path=tmp_path / "raw.sqlite3",
        max_requests=7,
        attempts=3,
        phase="collect",
        error_type="RuntimeError",
        capture_count=2,
    )
    assert path.read_bytes() == before


def test_output_preflight_rejects_guard_inside_capture_directory(tmp_path) -> None:
    from capture_market_snapshot_production_readonly import _prepare_output_paths

    cwd = tmp_path / "repo"
    cwd.mkdir()
    run_dir = cwd / "runtime_data" / "validation" / "run"
    with pytest.raises(SystemExit, match="guard path must be outside"):
        _prepare_output_paths(
            cwd=cwd,
            run_dir=run_dir,
            db_path=run_dir / "raw.sqlite3",
            manifest_path=run_dir / "manifest.json",
            guard_path=run_dir,
        )



def test_output_preflight_rejects_symlinked_run_directory(tmp_path) -> None:
    from production_capture_guard import OneUseGuardError
    from capture_market_snapshot_production_readonly import _prepare_output_paths

    cwd = tmp_path / "repo"
    cwd.mkdir()
    target = tmp_path / "outside"
    target.mkdir()
    run_parent = cwd / "runtime_data" / "validation"
    run_parent.mkdir(parents=True)
    run_dir = run_parent / "run"
    try:
        run_dir.symlink_to(target, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlink is unavailable in this Windows environment")

    with pytest.raises(SystemExit, match="capture output path already exists"):
        _prepare_output_paths(
            cwd=cwd,
            run_dir=run_dir,
            db_path=run_dir / "raw.sqlite3",
            manifest_path=run_dir / "manifest.json",
            guard_path=cwd / "guards" / "fresh.consumed",
        )


def test_failure_manifest_json_is_newline_terminated(tmp_path) -> None:
    from capture_market_snapshot_production_readonly import _write_failure_manifest

    path = tmp_path / "manifest.json"
    _write_failure_manifest(
        path,
        run_id="newline-run",
        db_path=tmp_path / "raw.sqlite3",
        max_requests=7,
        attempts=1,
        phase="auth_setup",
        error_type="AuthError",
        capture_count=0,
    )
    raw = path.read_bytes()
    assert raw.endswith(bytes([10]))
    json.loads(raw.decode("utf-8"))
