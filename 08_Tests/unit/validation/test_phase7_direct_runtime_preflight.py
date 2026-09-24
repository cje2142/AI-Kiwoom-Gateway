import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[3]
    path = root / "09_Validation" / "tools" / "phase7_direct_runtime_preflight.py"
    spec = importlib.util.spec_from_file_location("phase7_preflight", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_credential_presence_never_returns_secret_values() -> None:
    module = _load_module()
    result = module.credential_presence({
        "KIWOOM_APP_KEY": "KEY_SHOULD_NOT_APPEAR",
        "KIWOOM_APP_SECRET": "SECRET_SHOULD_NOT_APPEAR",
    })
    encoded = json.dumps(result)
    assert result == {
        "KIWOOM_APP_KEY_present": True,
        "KIWOOM_APP_SECRET_present": True,
    }
    assert "KEY_SHOULD_NOT_APPEAR" not in encoded
    assert "SECRET_SHOULD_NOT_APPEAR" not in encoded


def test_krx_clock_window_is_only_a_clock_gate() -> None:
    module = _load_module()
    in_session = datetime(2026, 9, 24, 0, 30, tzinfo=timezone.utc)
    after_session = datetime(2026, 9, 24, 7, 0, tzinfo=timezone.utc)
    assert module.krx_clock_window(in_session)["clock_window_eligible"] is True
    assert module.krx_clock_window(after_session)["clock_window_eligible"] is False


def test_build_preflight_preserves_no_execution_boundary(monkeypatch) -> None:
    module = _load_module()
    monkeypatch.setenv("KIWOOM_APP_KEY", "test-key")
    monkeypatch.setenv("KIWOOM_APP_SECRET", "test-secret")
    monkeypatch.setattr(module, "_git_clean", lambda: (True, "CLEAN"))
    monkeypatch.setattr(module, "_openapi_self_test", lambda run_test: {
        "exe_present": True,
        "self_test": "PASS",
        "execution_disabled_confirmed": True,
        "localhost_only_confirmed": True,
    })
    monkeypatch.setattr(module, "krx_clock_window", lambda now=None: {
        "clock_window_eligible": True,
        "seoul_time": "2026-09-24T09:30:00+09:00",
        "note": "test",
    })
    result = module.build_preflight()
    assert result["structural_ready"] is True
    assert result["runtime_ready"] is True
    assert result["safety"]["read_only"] is True
    assert result["safety"]["execution_enabled"] is False
    assert result["safety"]["production_request_performed"] is False
    encoded = json.dumps(result)
    assert "test-key" not in encoded
    assert "test-secret" not in encoded
