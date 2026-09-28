from datetime import datetime, timezone
import json

from ai_kiwoom_gateway.normalizer.ka20001 import normalize_ka20001_capture
from ai_kiwoom_gateway.normalizer.ka10051 import normalize_ka10051_capture


def _record(endpoint, context, payload):
    return {
        "capture_id": "cap",
        "collector_id": "c",
        "collector_sequence": 1,
        "store_sequence": 10,
        "request_id": "r",
        "source_endpoint": endpoint,
        "request_context_json": json.dumps(context),
        "payload_raw": json.dumps(payload, ensure_ascii=False).encode(),
        "received_at": "2026-09-24T07:00:00+00:00",
    }


def test_ka20001_index_and_breadth() -> None:
    payload = {
        "cur_prc":"+7080.92","pred_pre":"+63.01","flu_rt":"+0.90",
        "trde_qty":"236996","trde_prica":"22622749",
        "trde_frmatn_stk_num":"912","upl":"0","rising":"311",
        "stdns":"55","fall":"548","lst":"0","return_code":0,
    }
    c = normalize_ka20001_capture(_record(
        "ka20001", {"mrkt_tp":"0","inds_cd":"001"}, payload
    ), normalized_at=datetime(2026,9,24,tzinfo=timezone.utc))[0]
    assert c["event_type"] == "MARKET_INDEX_BREADTH"
    assert c["payload"]["index"]["value"] == "7080.92"
    assert c["payload"]["breadth"]["advancers"] == 311
    assert c["payload"]["breadth"]["decliners"] == 548
    assert c["normalizer_version"] == "ka20001-0.2.1"
    assert c["payload"]["price_sign_semantics"] == "VERIFIED_DIRECTION_PREFIX"


def test_ka10051_aggregate_and_sector_rows() -> None:
    base = {
        "cur_prc":"+708092","pre_smbol":"2","pred_pre":"+6301",
        "flu_rt":"90","trde_qty":"100","sc_netprps":"+1",
        "insrnc_netprps":"+2","invtrt_netprps":"+3","bank_netprps":"+4",
        "jnsinkm_netprps":"+5","endw_netprps":"+6","etc_corp_netprps":"+7",
        "ind_netprps":"-8","frgnr_netprps":"-9",
        "native_trmt_frgnr_netprps":"0","natn_netprps":"0",
        "samo_fund_netprps":"+10","orgn_netprps":"+11",
    }
    rows = [
        dict(base, inds_cd="001", inds_nm="종합(KOSPI)"),
        dict(base, inds_cd="002", inds_nm="대형주"),
    ]
    out = normalize_ka10051_capture(_record(
        "ka10051", {"mrkt_tp":"0","amt_qty_tp":"0","stex_tp":"1"},
        {"inds_netprps":rows,"return_code":0},
    ))
    assert out[0]["event_type"] == "MARKET_INVESTOR_FLOW"
    assert out[1]["event_type"] == "SECTOR_INVESTOR_FLOW"
    assert out[0]["payload"]["flow"]["foreign"] == -900_000_000
    assert out[0]["payload"]["flow"]["institution"] == 1_100_000_000
    assert out[0]["payload"]["unit"] == "KRW"


def test_ka20001_negative_direction_prefix_becomes_absolute_index() -> None:
    payload = {
        "cur_prc":"-6914.34","pred_pre":"-166.58","flu_rt":"-2.35",
        "trde_qty":"100","trde_prica":"200",
        "trde_frmatn_stk_num":"912","upl":"1","rising":"580",
        "stdns":"52","fall":"280","lst":"0","return_code":0,
    }
    c = normalize_ka20001_capture(_record(
        "ka20001", {"mrkt_tp":"0","inds_cd":"001"}, payload
    ))[0]
    assert c["payload"]["index"]["value"] == "6914.34"
    assert c["payload"]["index"]["change"] == "-166.58"
    assert c["payload"]["price_sign_semantics"] == "VERIFIED_DIRECTION_PREFIX"
