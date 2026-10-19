from __future__ import annotations

from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    MarketCaptureIngestionError,
    normalize_market_capture,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _record(endpoint: str, market: str = "KOSPI") -> dict:
    base = {
        "capture_id": f"capture-{endpoint}-{market}",
        "collector_id": "synthetic-test",
        "collector_sequence": 1,
        "store_sequence": 10,
        "request_id": "request-1",
        "received_at": "2026-10-19T10:00:00+09:00",
        "request_context_json": {},
        "payload_raw": {},
        "source_endpoint": endpoint,
    }
    if endpoint == "ka90005":
        base["request_context_json"] = {
            "date": "20261019",
            "mrkt_tp": "P00101" if market == "KOSPI" else "P10102",
            "amt_qty_tp": "1",
            "stex_tp": "1",
        }
        base["payload_raw"] = {
            "return_code": 0,
            "prm_trde_trnsn": [{
                "cntr_tm": "100000",
                "dfrt_trde_sel": "1",
                "dfrt_trde_buy": "2",
                "dfrt_trde_netprps": "1",
                "ndiffpro_trde_sel": "1",
                "ndiffpro_trde_buy": "2",
                "ndiffpro_trde_netprps": "1",
                "dfrt_trde_sell_qty": "1",
                "dfrt_trde_buy_qty": "2",
                "dfrt_trde_netprps_qty": "1",
                "ndiffpro_trde_sell_qty": "1",
                "ndiffpro_trde_buy_qty": "2",
                "ndiffpro_trde_netprps_qty": "1",
                "all_sel": "2",
                "all_buy": "4",
                "all_netprps": "2",
                "kospi200": "112612",
                "basis": "0.15",
            }],
        }
    elif endpoint == "ka20001":
        base["request_context_json"] = {
            "mrkt_tp": "0" if market == "KOSPI" else "1",
            "inds_cd": "001" if market == "KOSPI" else "101",
        }
        base["payload_raw"] = {
            "return_code": 0,
            "cur_prc": "1126.12",
            "pred_pre": "1.23",
            "flu_rt": "0.11",
            "trde_qty": "100",
            "trde_prica": "200",
            "trde_frmatn_stk_num": "1000",
            "upl": "1",
            "rising": "400",
            "stdns": "50",
            "fall": "500",
            "lst": "0",
        }
    elif endpoint == "ka10051":
        base["request_context_json"] = {
            "mrkt_tp": "0" if market == "KOSPI" else "1",
            "amt_qty_tp": "0",
        }
        code = "001" if market == "KOSPI" else "101"
        base["payload_raw"] = {
            "return_code": 0,
            "inds_netprps": [{
                "inds_cd": code,
                "inds_nm": market,
                "frgnr_netprps": "1",
                "orgn_netprps": "2",
                "ind_netprps": "-3",
                "sc_netprps": "0",
                "insrnc_netprps": "0",
                "invtrt_netprps": "0",
                "bank_netprps": "0",
                "endw_netprps": "0",
                "samo_fund_netprps": "0",
                "etc_corp_netprps": "0",
                "natn_netprps": "0",
            }],
        }
    return base


@pytest.mark.parametrize("market", ["KOSPI", "KOSDAQ"])
@pytest.mark.parametrize(
    ("endpoint", "expected_type"),
    [
        ("ka90005", "PROGRAM_FLOW"),
        ("ka20001", "MARKET_INDEX_BREADTH"),
        ("ka10051", "MARKET_INVESTOR_FLOW"),
    ],
)
def test_capture_to_market_event_mapping(endpoint, expected_type, market) -> None:
    events = normalize_market_capture(
        _record(endpoint, market),
        normalized_at=datetime(2026, 10, 19, 1, 0, tzinfo=timezone.utc),
    )
    assert len(events) == 1
    assert events[0]["event_type"] == expected_type
    assert events[0]["market"] == market
    assert events[0]["quality_report"]["gate_action"] != "BLOCK"
    assert events[0]["lineage"]["capture_id"] == f"capture-{endpoint}-{market}"


@pytest.mark.parametrize("endpoint", ["ka20001", "ka10051"])
def test_capture_preserves_missing_source_time(endpoint) -> None:
    event = normalize_market_capture(_record(endpoint))[0]
    assert event["source_time"] is None
    assert event["source_time_quality"] == "MISSING"
    assert event["quality_report"]["age_basis"] == "RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP"
    assert event["quality_report"]["source_verification"] == "SPEC_VERIFIED"
    assert event["data_quality"] == "PARTIAL"


def test_unknown_endpoint_is_rejected() -> None:
    with pytest.raises(MarketCaptureIngestionError, match="unsupported"):
        normalize_market_capture(_record("order-api"))


def test_missing_capture_lineage_is_rejected() -> None:
    record = _record("ka20001")
    del record["capture_id"]
    with pytest.raises(MarketCaptureIngestionError, match="lineage"):
        normalize_market_capture(record)


def test_naive_received_at_is_rejected() -> None:
    record = _record("ka20001")
    record["received_at"] = "2026-10-19T10:00:00"
    with pytest.raises(MarketCaptureIngestionError, match="timezone-aware"):
        normalize_market_capture(record)


def test_provider_error_is_rejected() -> None:
    record = _record("ka20001")
    record["payload_raw"]["return_code"] = 123
    with pytest.raises(MarketCaptureIngestionError, match="normalization failed"):
        normalize_market_capture(record)


@pytest.mark.asyncio
async def test_ingestor_fails_closed_without_freshness_gate() -> None:
    runtime = ConsumerRuntime()
    bridge = MarketCaptureConsumerIngestor(runtime)
    with pytest.raises(MarketCaptureIngestionError, match="freshness gate"):
        await bridge.ingest_capture(_record("ka20001", "KOSPI"))
    assert runtime.market_snapshot("KOSPI") is None


@pytest.mark.asyncio
async def test_ingestor_rejects_capture_when_freshness_gate_fails() -> None:
    runtime = ConsumerRuntime()
    bridge = MarketCaptureConsumerIngestor(
        runtime,
        freshness_gate=lambda record, events: False,
    )
    with pytest.raises(MarketCaptureIngestionError, match="freshness gate rejected"):
        await bridge.ingest_capture(_record("ka20001", "KOSPI"))
    assert runtime.market_snapshot("KOSPI") is None


@pytest.mark.asyncio
async def test_ingestor_builds_partial_snapshot_only_after_freshness_gate() -> None:
    runtime = ConsumerRuntime()
    bridge = MarketCaptureConsumerIngestor(
        runtime,
        freshness_gate=lambda record, events: True,
    )
    assert await bridge.ingest_capture(_record("ka20001", "KOSPI")) == 1
    snapshot = runtime.market_snapshot("KOSPI")
    assert snapshot is not None
    assert snapshot["data_quality"]["market_snapshot_completeness"] == "PARTIAL"
    bundle = runtime.bundle(asset="market", symbol="KOSPI")
    assert bundle is not None
    assert bundle["constraints"]["read_only"] is True
    assert bundle["constraints"]["execution_enabled"] is False
    assert bundle["readiness"]["state"] in {"DEGRADED", "HOLD"}
    assert bridge.diagnostics()["production_requests_enabled"] is False


def test_ingestor_has_no_production_request_capability() -> None:
    diag = MarketCaptureConsumerIngestor(ConsumerRuntime()).diagnostics()
    assert diag["production_requests_enabled"] is False
    assert diag["read_only"] is True
    assert diag["execution_enabled"] is False
