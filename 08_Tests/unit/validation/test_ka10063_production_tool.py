from pathlib import Path


def _tool_source() -> str:
    root = Path(__file__).resolve().parents[3]
    path = root / "09_Validation" / "tools" / "capture_ka10063_production_readonly.py"
    return path.read_text(encoding="utf-8")


def test_ka10063_production_collector_uses_production_base_url() -> None:
    source = _tool_source()
    assert "base_url=PRODUCTION_BASE_URL" in source
    assert "base_url=MOCK_BASE_URL" not in source


def test_ka10063_production_tool_keeps_read_only_boundary() -> None:
    source = _tool_source()
    assert "--ack-read-only-production" in source
    assert "execution_enabled=False" in source
