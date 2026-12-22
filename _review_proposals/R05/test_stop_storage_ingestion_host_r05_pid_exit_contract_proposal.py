from __future__ import annotations

"""R05 pure-contract proposal.

Model assertions only. This file does not call PowerShell, SCM, process APIs,
host PID lookup, or any process control.
"""

from dataclasses import dataclass
import pytest


@dataclass(frozen=True)
class ProcessIdentity:
    pid: int
    creation_token: str


@dataclass(frozen=True)
class ServiceSnapshot:
    service_name: str
    state: str
    process_id: int


R05_EXPECTED = {
    "clean_exit": "PROCESS_EXIT_CONFIRMED",
    "no_initial_pid": "STOP_UNCONFIRMED",
    "handle_open_failed": "STOP_UNCONFIRMED",
    "handle_identity_mismatch": "STOP_UNCONFIRMED",
    "stop_request_failed": "STOP_UNCONFIRMED",
    "scm_wait_timeout": "STOP_UNCONFIRMED",
    "original_process_alive": "STOP_UNCONFIRMED",
    "final_query_failed": "STOP_UNCONFIRMED",
    "final_state_not_stopped": "STOP_UNCONFIRMED",
    "final_pid_nonzero": "STOP_UNCONFIRMED",
    "scm_process_contradiction": "STOP_UNCONFIRMED",
    "service_identity_changed": "STOP_UNCONFIRMED",
}


@pytest.mark.parametrize("case_id,expected", R05_EXPECTED.items())
def test_r05_model_contract_has_only_one_success_case(case_id: str, expected: str) -> None:
    assert expected == ("PROCESS_EXIT_CONFIRMED" if case_id == "clean_exit" else "STOP_UNCONFIRMED")
