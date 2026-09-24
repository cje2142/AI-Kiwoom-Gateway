import pytest

from ai_kiwoom_gateway.runtime.shadow_client import (
    ShadowSubscription,
    build_bundle_ws_url,
)


def test_shadow_bundle_url_is_localhost_only() -> None:
    sub=ShadowSubscription("market","KOSPI")
    assert build_bundle_ws_url(
        "ws://127.0.0.1:18766",sub
    )=="ws://127.0.0.1:18766/v1/ws/bundle/market/KOSPI"
    with pytest.raises(ValueError):
        build_bundle_ws_url("wss://example.com",sub)


def test_shadow_subscription_rejects_bad_asset() -> None:
    with pytest.raises(ValueError):
        ShadowSubscription("orders","005930")
