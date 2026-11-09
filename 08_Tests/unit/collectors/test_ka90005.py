import pytest

from ai_kiwoom_gateway.collectors.rest.ka90005 import (
    build_ka90005_request,
)
from ai_kiwoom_gateway.errors import ConfigError


def test_ka90005_request_mapping() -> None:
    request = build_ka90005_request(
        date="20260924",
        market="KOSPI",
        stex_tp="1",
        request_id="r",
    )

    assert request.body == {
        "date": "20260924",
        "amt_qty_tp": "1",
        "mrkt_tp": "P00101",
        "min_tic_tp": "1",
        "stex_tp": "1",
    }
    assert request.request_context == request.body
    assert request.market == "KOSPI"


def test_ka90005_nxt_market_mapping() -> None:
    request = build_ka90005_request(
        date="20260924",
        market="KOSDAQ",
        stex_tp="2",
        request_id="r",
    )

    assert request.body["mrkt_tp"] == "P101_NX02"
    assert request.market == "KOSDAQ"


def test_ka90005_rejects_bad_date() -> None:
    with pytest.raises(ConfigError):
        build_ka90005_request(
            date="2026-09-24",
            market="KOSPI",
        )
