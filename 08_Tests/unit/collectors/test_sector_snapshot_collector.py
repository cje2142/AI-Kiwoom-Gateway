import pytest

from ai_kiwoom_gateway.collectors.rest.ka20001 import build_ka20001_request
from ai_kiwoom_gateway.errors import ConfigError


def test_ka20001_sector_request_mapping() -> None:
    request = build_ka20001_request(
        market="KOSPI",
        sector_code="013",
        request_id="sector",
    )
    assert request.body == {"mrkt_tp":"0","inds_cd":"013"}
    assert request.symbol == "013"


def test_ka20001_sector_code_validation() -> None:
    with pytest.raises(ConfigError):
        build_ka20001_request(market="KOSPI", sector_code="13")
