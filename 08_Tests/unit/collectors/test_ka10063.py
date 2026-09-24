import pytest

from ai_kiwoom_gateway.collectors.rest.ka10063 import (
    build_ka10063_request,
)
from ai_kiwoom_gateway.errors import ConfigError


def test_ka10063_request_mapping() -> None:
    request = build_ka10063_request(
        mrkt_tp="000",
        invsr="6",
        stex_tp="1",
        frgn_all="0",
        smtm_netprps_tp="0",
        request_id="r",
    )

    assert request.body == {
        "mrkt_tp": "000",
        "amt_qty_tp": "1",
        "invsr": "6",
        "frgn_all": "0",
        "smtm_netprps_tp": "0",
        "stex_tp": "1",
    }


def test_ka10063_rejects_unknown_investor() -> None:
    with pytest.raises(ConfigError):
        build_ka10063_request(
            mrkt_tp="000",
            invsr="9",
        )
