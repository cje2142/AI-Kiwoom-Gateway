import json
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.normalizer.ka90005 import (
    NormalizationError,
    normalize_ka90005_capture,
)


def _record(row: dict) -> dict:
    payload = {
        "prm_trde_trnsn": [row],
        "return_code": 0,
        "return_msg": "정상",
    }
    return {
        "capture_id": "capture-1",
        "collector_id": "collector-1",
        "collector_sequence": 1,
        "store_sequence": 1,
        "source_endpoint": "ka90005",
        "request_id": "request-1",
        "received_at": "2026-09-24T06:17:19+00:00",
        "request_context_json": json.dumps(
            {
                "date": "20260924",
                "amt_qty_tp": "1",
                "mrkt_tp": "P00101",
                "min_tic_tp": "1",
                "stex_tp": "1",
            }
        ),
        "payload_raw": json.dumps(payload).encode(),
    }


def _row() -> dict:
    return {
        "cntr_tm": "200500",
        "dfrt_trde_sel": "399596",
        "dfrt_trde_buy": "479642",
        "dfrt_trde_netprps": "+80046",
        "ndiffpro_trde_sel": "6988962",
        "ndiffpro_trde_buy": "6235489",
        "ndiffpro_trde_netprps": "--753473",
        "dfrt_trde_sell_qty": "2016",
        "dfrt_trde_buy_qty": "2472",
        "dfrt_trde_netprps_qty": "+456",
        "ndiffpro_trde_sell_qty": "71488",
        "ndiffpro_trde_buy_qty": "57417",
        "ndiffpro_trde_netprps_qty": "--14071",
        "all_sel": "7388558",
        "all_buy": "6715131",
        "all_netprps": "--673427",
        "kospi200": "+112612",
        "basis": "1.63",
    }


def test_normalizes_validated_double_sign_fields_only() -> None:
    fixed_time = datetime(2026, 9, 24, 7, 0, tzinfo=timezone.utc)
    candidates = normalize_ka90005_capture(
        _record(_row()),
        normalized_at=fixed_time,
    )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate["event_type"] == "PROGRAM_FLOW"
    assert candidate["market"] == "KOSPI"
    assert candidate["source_time"] is None
    assert candidate["source_time_quality"] == "MISSING"
    assert candidate["payload"]["non_arbitrage"]["net_buy_amount"] == -753473000000
    assert candidate["payload"]["non_arbitrage"]["net_buy_quantity"] == -14071000
    assert candidate["payload"]["total"]["net_buy_amount"] == -673427000000
    assert candidate["payload"]["context"]["kospi200_native"] == 112612
    assert candidate["payload"]["context"]["kospi200_index_point"] == "1126.12"
    assert candidate["payload"]["context"]["basis"] == "1.63"
    assert len(candidate["normalization"]["transformations"]) == 3
    assert candidate["payload"]["native_unit_semantics"]["amount_scale"] == "VERIFIED_MILLION_KRW_TO_KRW_X1000000"
    assert candidate["payload"]["native_unit_semantics"]["quantity_scale"] == "VERIFIED_1000_SHARE_TO_SHARE_X1000"
    assert candidate["payload"]["native_unit_semantics"]["canonical_units"]["money"] == "KRW"
    assert candidate["payload"]["native_unit_semantics"]["canonical_units"]["quantity"] == "SHARE"
    assert candidate["payload"]["native_unit_semantics"]["kospi200_scale"] == "VERIFIED_DIVIDE_100_INDEX_POINT"


def test_request_date_is_not_bound_to_cntr_tm_for_source_time() -> None:
    record = _record(_row())
    context = json.loads(record["request_context_json"])
    context["date"] = "20261022"
    record["request_context_json"] = json.dumps(context)

    candidate = normalize_ka90005_capture(record)[0]

    assert candidate["source_time"] is None
    assert candidate["source_time_quality"] == "MISSING"
    assert candidate["normalization"]["status"] == "OK"


def test_preopen_empty_basis_is_preserved_as_missing_not_synthesized() -> None:
    row = _row()
    row["cntr_tm"] = "085900"
    row["kospi200"] = "0"
    row["basis"] = ""

    candidate = normalize_ka90005_capture(_record(row))[0]

    assert candidate["normalizer_version"] == "ka90005-0.2.3"
    assert candidate["payload"]["context"]["basis"] is None
    assert candidate["payload"]["context"]["kospi200_index_point"] == "0.00"
    assert candidate["normalization"]["status"] == "OK"
    assert candidate["normalization"]["missing_fields"] == ["basis"]
    assert candidate["payload"]["native_unit_semantics"]["basis_scale"] == "AS_REPORTED_DECIMAL_OPTIONAL_PREOPEN"


def test_does_not_recompute_provider_net_field_from_buy_sell() -> None:
    row = _row()
    row["ndiffpro_trde_sel"] = "6986025"
    row["ndiffpro_trde_buy"] = "6234531"
    row["ndiffpro_trde_netprps"] = "--751493"

    candidate = normalize_ka90005_capture(_record(row))[0]
    assert candidate["payload"]["non_arbitrage"]["net_buy_amount"] == -751493000000
    assert candidate["payload"]["source_consistency"]["provider_net_fields_are_not_recomputed"] is True


def test_normalizes_production_validated_arbitrage_double_sign_fields() -> None:
    row = _row()
    row["dfrt_trde_netprps"] = "--80046"
    row["dfrt_trde_netprps_qty"] = "--456"

    candidate = normalize_ka90005_capture(_record(row))[0]
    assert candidate["payload"]["arbitrage"]["net_buy_amount"] == -80_046_000_000
    assert candidate["payload"]["arbitrage"]["net_buy_quantity"] == -456_000
    transformations = candidate["normalization"]["transformations"]
    assert "dfrt_trde_netprps:validated_double_minus_to_negative" in transformations
    assert "dfrt_trde_netprps_qty:validated_double_minus_to_negative" in transformations


def test_rejects_unvalidated_double_sign_field() -> None:
    row = _row()
    row["dfrt_trde_sel"] = "--399596"

    with pytest.raises(NormalizationError, match="unvalidated double-sign"):
        normalize_ka90005_capture(_record(row))


def test_candidate_id_is_deterministic() -> None:
    fixed_time = datetime(2026, 9, 24, 7, 0, tzinfo=timezone.utc)
    first = normalize_ka90005_capture(
        _record(_row()),
        normalized_at=fixed_time,
    )[0]
    second = normalize_ka90005_capture(
        _record(_row()),
        normalized_at=fixed_time,
    )[0]

    assert first["candidate_id"] == second["candidate_id"]
    assert first["payload"] == second["payload"]
