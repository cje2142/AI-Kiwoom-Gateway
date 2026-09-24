import pytest

from ai_kiwoom_gateway.collectors.realtime.packets import (
    build_reg_packet,
    build_remove_packet,
)


def test_reg_packet_matches_official_shape() -> None:
    assert build_reg_packet(["005930"], ["0B", "0D"]) == {
        "trnm": "REG",
        "grp_no": "1",
        "refresh": "1",
        "data": [{"item": ["005930"], "type": ["0B", "0D"]}],
    }


def test_remove_packet_matches_official_shape() -> None:
    assert build_remove_packet(["005930"], ["0B"]) == {
        "trnm": "REMOVE",
        "grp_no": "1",
        "data": [{"item": ["005930"], "type": ["0B"]}],
    }


@pytest.mark.parametrize("bad_type", ["0A", "ZZ", ""])
def test_rejects_unapproved_realtime_type(bad_type: str) -> None:
    with pytest.raises(ValueError):
        build_reg_packet(["005930"], [bad_type])
