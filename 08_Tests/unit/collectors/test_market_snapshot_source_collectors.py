import pytest

from ai_kiwoom_gateway.collectors.rest.ka20001 import build_ka20001_request
from ai_kiwoom_gateway.collectors.rest.ka10051 import build_ka10051_request
from ai_kiwoom_gateway.errors import ConfigError


def test_ka20001_market_mapping() -> None:
    kospi = build_ka20001_request(market="KOSPI", request_id="x")
    kosdaq = build_ka20001_request(market="KOSDAQ", request_id="x")
    assert kospi.body == {"mrkt_tp": "0", "inds_cd": "001"}
    assert kosdaq.body == {"mrkt_tp": "1", "inds_cd": "101"}
    assert kospi.market == "KOSPI"
    assert kosdaq.market == "KOSDAQ"


def test_ka10051_market_mapping() -> None:
    kospi = build_ka10051_request(
        market="KOSPI", basis="amount", stex_tp="1", request_id="x"
    )
    kosdaq = build_ka10051_request(
        market="KOSDAQ", basis="amount", stex_tp="1", request_id="x"
    )
    assert kospi.body == {
        "mrkt_tp": "0", "amt_qty_tp": "0", "stex_tp": "1"
    }
    assert kosdaq.body == {
        "mrkt_tp": "1", "amt_qty_tp": "0", "stex_tp": "1"
    }
    assert kospi.market == "KOSPI"
    assert kosdaq.market == "KOSDAQ"


def test_market_builders_reject_bad_inputs() -> None:
    with pytest.raises(ConfigError):
        build_ka20001_request(market="ALL")
    with pytest.raises(ConfigError):
        build_ka10051_request(market="KOSPI", basis="bad")
