import json
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.normalizer.ka10063 import (
    NormalizationError,
    normalize_ka10063_capture,
)


def _record(row: dict, *, investor: str = "6") -> dict:
    payload = {
        "opmr_invsr_trde": [row],
        "return_code": 0,
        "return_msg": "정상",
    }
    return {
        "capture_id": "capture-10063",
        "collector_id": "collector-10063",
        "collector_sequence": 7,
        "store_sequence": 77,
        "source_endpoint": "ka10063",
        "request_id": "request-10063",
        "received_at": "2026-09-24T07:00:00+00:00",
        "request_context_json": json.dumps(
            {
                "mrkt_tp": "001",
                "amt_qty_tp": "1",
                "invsr": investor,
                "frgn_all": "0",
                "smtm_netprps_tp": "0",
                "stex_tp": "1",
            }
        ),
        "payload_raw": json.dumps(payload).encode(),
    }


def _row() -> dict:
    return {
        "stk_cd": "005930",
        "stk_nm": "삼성전자",
        "cur_prc": "+64000",
        "pre_sig": "2",
        "pred_pre": "+500",
        "flu_rt": "+0.79",
        "acc_trde_qty": "1234567",
        "netprps_amt": "+120",
        "prev_netprps_amt": "+100",
        "buy_amt": "500",
        "netprps_amt_irds": "+20",
        "buy_amt_irds": "+30",
        "sell_amt": "380",
        "sell_amt_irds": "+10",
        "netprps_qty": "+1083000",
        "prev_pot_netprps_qty": "+1083000",
        "netprps_irds": "0",
        "buy_qty": "+1113000",
        "buy_qty_irds": "0",
        "sell_qty": "--30000",
        "sell_qty_irds": "0",
    }


def test_normalizes_spec_verified_units_and_participant_context() -> None:
    fixed = datetime(2026, 9, 24, 7, 1, tzinfo=timezone.utc)
    candidate = normalize_ka10063_capture(
        _record(_row()),
        normalized_at=fixed,
    )[0]

    assert candidate["event_type"] == "STOCK_INVESTOR_FLOW"
    assert candidate["symbol"] == "005930"
    assert candidate["market"] == "KOSPI"
    assert candidate["source_time"] is None
    assert candidate["source_time_quality"] == "MISSING"
    assert candidate["payload"]["participant"] == {
        "source_code": "6",
        "canonical_type": "FOREIGN",
    }
    assert candidate["payload"]["flow"]["net_buy_amount"] == 120_000_000
    assert candidate["payload"]["flow"]["sell_quantity"] == -30_000
    assert candidate["payload"]["quote"]["current_price_native_signed_krw"] == 64_000
    assert candidate["payload"]["quote"]["current_price_krw"] == 64_000
    assert candidate["payload"]["quote"]["price_sign_semantics"] == "VERIFIED_DIRECTIONAL_PREFIX_ABSOLUTE_PRICE_20260928"


def test_canonical_price_uses_verified_directional_prefix_semantics() -> None:
    row = _row()
    row["cur_prc"] = "-64000"
    row["pre_sig"] = "5"
    row["pred_pre"] = "-500"
    row["flu_rt"] = "-0.78"
    candidate = normalize_ka10063_capture(_record(row))[0]

    assert candidate["payload"]["quote"]["current_price_native_signed_krw"] == -64_000
    assert candidate["payload"]["quote"]["current_price_krw"] == 64_000
    assert (
        "cur_prc:production_runtime_20260928_direction_prefix_to_absolute_price"
        in candidate["normalization"]["transformations"]
    )


def test_preserves_missing_optional_amount_family_as_null() -> None:
    row = _row()
    for field in (
        "netprps_amt",
        "prev_netprps_amt",
        "buy_amt",
        "netprps_amt_irds",
        "buy_amt_irds",
        "sell_amt",
        "sell_amt_irds",
    ):
        row.pop(field)

    candidate = normalize_ka10063_capture(_record(row))[0]
    assert candidate["payload"]["flow"]["net_buy_amount"] is None
    assert candidate["payload"]["flow"]["buy_amount"] is None
    assert candidate["payload"]["native_unit_semantics"]["amount_scale"] == "NOT_PRESENT_IN_SOURCE_ROW"


def test_accepts_production_validated_double_sign_amount_field() -> None:
    row = _row()
    row["sell_amt"] = "--380"
    candidate = normalize_ka10063_capture(_record(row))[0]

    assert candidate["payload"]["flow"]["sell_amount"] == -380_000_000
    assert (
        "sell_amt:production_runtime_20260928_double_minus_to_negative"
        in candidate["normalization"]["transformations"]
    )


def test_accepts_production_validated_double_sign_net_change() -> None:
    row = _row()
    row["netprps_irds"] = "--10"
    candidate = normalize_ka10063_capture(_record(row))[0]

    assert candidate["payload"]["flow"]["net_buy_quantity_change"] == -10


def test_rejects_unvalidated_double_sign_field() -> None:
    row = _row()
    row["buy_qty"] = "--1113000"
    with pytest.raises(NormalizationError, match="unvalidated double-sign"):
        normalize_ka10063_capture(_record(row))


def test_participant_identity_comes_from_request_context() -> None:
    candidate = normalize_ka10063_capture(_record(_row(), investor="7"))[0]
    assert candidate["payload"]["participant"]["canonical_type"] == "INSTITUTION_TOTAL"


def test_candidate_id_is_deterministic() -> None:
    fixed = datetime(2026, 9, 24, 7, 1, tzinfo=timezone.utc)
    first = normalize_ka10063_capture(_record(_row()), normalized_at=fixed)[0]
    second = normalize_ka10063_capture(_record(_row()), normalized_at=fixed)[0]
    assert first["candidate_id"] == second["candidate_id"]
    assert first["payload"] == second["payload"]
