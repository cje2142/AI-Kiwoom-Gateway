from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOOLS_DIR = ROOT / "09_Validation" / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import run_consumer_api as runner  # noqa: E402


def test_openapi_bridges_remain_enabled_by_default(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["run_consumer_api.py"])
    args = runner.parse_args()
    assert args.disable_openapi_bridges is False


def test_api_only_flag_is_explicit_opt_in(monkeypatch) -> None:
    monkeypatch.setattr(
        sys, "argv", ["run_consumer_api.py", "--disable-openapi-bridges"]
    )
    args = runner.parse_args()
    assert args.disable_openapi_bridges is True


def test_api_only_mode_does_not_schedule_adapter_bridge_tasks(monkeypatch) -> None:
    captured = {}
    monkeypatch.setattr(
        sys, "argv", ["run_consumer_api.py", "--disable-openapi-bridges"]
    )
    monkeypatch.setattr(
        runner.uvicorn,
        "run",
        lambda app, **kwargs: captured.update(app=app, kwargs=kwargs),
    )

    assert runner.main() == 0
    app = captured["app"]
    assert app.state.openapi_bridges_enabled is False
    route_paths = {getattr(route, "path", None) for route in app.routes}
    assert "/health" in route_paths
    assert "/v1/capabilities" in route_paths
    assert "/v1/diagnostics/market-ingest" in route_paths
    assert "/v1/markets/{market}/snapshot" in route_paths

    created_tasks = []
    monkeypatch.setattr(
        runner.asyncio, "create_task", lambda coroutine: created_tasks.append(coroutine)
    )
    asyncio.run(app.router.on_startup[0]())
    assert created_tasks == []

    asyncio.run(app.router.on_shutdown[0]())
