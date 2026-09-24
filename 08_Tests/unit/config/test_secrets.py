import pytest

from ai_kiwoom_gateway.config.secrets import EnvironmentSecretProvider
from ai_kiwoom_gateway.errors import ConfigError


def test_environment_secret_provider_reads_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KIWOOM_APP_KEY", "key-value")
    monkeypatch.setenv("KIWOOM_APP_SECRET", "secret-value")
    provider = EnvironmentSecretProvider()
    assert provider.get_app_key() == "key-value"
    assert provider.get_app_secret() == "secret-value"


def test_environment_secret_provider_rejects_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("KIWOOM_APP_KEY", raising=False)
    provider = EnvironmentSecretProvider()
    with pytest.raises(ConfigError):
        provider.get_app_key()
