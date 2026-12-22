from __future__ import annotations

"""R04 behavior proposal. Not an executable behavioral test suite yet.

Before execution, add a pinned candidate script fixture and a child PowerShell
harness with every host-facing command shadowed. No native SCM cmdlet may run.
"""

from dataclasses import dataclass
import pytest


@dataclass(frozen=True)
class StopBehaviorCase:
    case_id: str
    input_kind: str
    expected_stop_calls: int


R04_CASES = (
    StopBehaviorCase("R04-B01-wrong-account", "wrong-account", 0),
    StopBehaviorCase("R04-B02-missing-activation-file-switch", "missing-switch", 0),
    StopBehaviorCase("R04-B03-bad-sha-switch", "bad-sha", 0),
    StopBehaviorCase("R04-B04-duplicate-activation-switches", "duplicate-switches", 0),
    StopBehaviorCase("R04-B05-malformed-order-or-quoting", "malformed-argv", 0),
    StopBehaviorCase("R04-B06-wrong-entrypoint-token", "wrong-entrypoint", 0),
    StopBehaviorCase("R04-B07-missing-activation-file", "missing-file", 0),
    StopBehaviorCase("R04-B08-reparse-activation-file", "reparse", 0),
    StopBehaviorCase("R04-B09-activation-hash-mismatch", "hash-mismatch", 0),
    StopBehaviorCase("R04-B10-valid-pinned-stop", "valid", 1),
    StopBehaviorCase("R04-B11-already-stopped", "already-stopped", 0),
)


@pytest.mark.parametrize("case", R04_CASES, ids=lambda case: case.case_id)
def test_r04_behavior_matrix_declares_expected_stop_calls(case: StopBehaviorCase) -> None:
    assert case.expected_stop_calls in (0, 1)
    if case.input_kind != "valid":
        assert case.expected_stop_calls == 0
