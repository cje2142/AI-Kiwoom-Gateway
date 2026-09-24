import pytest

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


MODULE_PATH = (
    Path(__file__).parents[3]
    / "09_Validation"
    / "tools"
    / "run_ka90005_production_series.py"
)
SPEC = spec_from_file_location("run_ka90005_production_series", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_accepts_default_style_plan() -> None:
    MODULE.validate_plan(6, 10.0)


@pytest.mark.parametrize("count", [0, 1, 21, 100])
def test_rejects_out_of_bounds_count(count: int) -> None:
    with pytest.raises(ValueError, match="count must be between"):
        MODULE.validate_plan(count, 10.0)


@pytest.mark.parametrize("interval_sec", [0, 1, 4.9, 301])
def test_rejects_out_of_bounds_interval(interval_sec: float) -> None:
    with pytest.raises(ValueError, match="interval-sec must be between"):
        MODULE.validate_plan(6, interval_sec)
