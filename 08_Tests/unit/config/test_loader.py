from pathlib import Path

from ai_kiwoom_gateway.config.loader import load_gateway_config


def test_example_config_loads_from_repo_root() -> None:
    config = load_gateway_config(Path("03_Config/gateway_config.example.json"))
    assert config.mode == "READ_ONLY"
    assert config.environment == "MOCK"
    assert config.rest_base_url == "https://mockapi.kiwoom.com"
    assert config.execution.enabled is False
