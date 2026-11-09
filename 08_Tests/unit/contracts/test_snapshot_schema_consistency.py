import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.events.finalizer import finalize_candidate
from ai_kiwoom_gateway.normalizer.ka20001 import normalize_ka20001_capture
from ai_kiwoom_gateway.quality.ka90005 import evaluate_ka90005_candidate
from ai_kiwoom_gateway.quality.market_rest import evaluate_ka20001_candidate
from ai_kiwoom_gateway.quality.realtime_0b import evaluate_0b_candidate


ROOT = Path(__file__).resolve().parents[3]
SCHEMAS = ROOT / "02_Schemas"


def _load(name):
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))


def _matches_type(value, kind):
    if kind == "null":
        return value is None
    if kind == "object":
        return isinstance(value, dict)
    if kind == "array":
        return isinstance(value, list)
    if kind == "string":
        return isinstance(value, str)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "boolean":
        return isinstance(value, bool)
    raise AssertionError(f"unsupported schema type: {kind}")


def _validate(value, schema, path="$"):
    if "$ref" in schema:
        schema = _load(Path(schema["$ref"]).name)

    if "const" in schema:
        assert value == schema["const"], f"{path}: const mismatch"
    if "enum" in schema:
        assert value in schema["enum"], f"{path}: enum mismatch {value!r}"

    kind = schema.get("type")
    if kind is not None:
        kinds = kind if isinstance(kind, list) else [kind]
        assert any(_matches_type(value, item) for item in kinds), (
            f"{path}: type mismatch {type(value).__name__}, expected {kinds}"
        )

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema:
            assert value >= schema["minimum"], f"{path}: below minimum"

    if isinstance(value, str) and "minLength" in schema:
        assert len(value) >= schema["minLength"], f"{path}: string too short"

    if isinstance(value, dict):
        required = schema.get("required", [])
        missing = [key for key in required if key not in value]
        assert not missing, f"{path}: missing required keys {missing}"

        props = schema.get("properties", {})
        additional = schema.get("additionalProperties")
        extra = sorted(set(value) - set(props))
        if additional is False:
            assert not extra, f"{path}: unexpected keys {extra}"
        elif isinstance(additional, dict):
            for key in extra:
                _validate(value[key], additional, f"{path}.{key}")

        for key, child in value.items():
            if key in props:
                _validate(child, props[key], f"{path}.{key}")

    if isinstance(value, list) and "items" in schema:
        for idx, child in enumerate(value):
            _validate(child, schema["items"], f"{path}[{idx}]")


def _event(event_type, symbol, market, received_at, payload, seq):
    return {
        "event_type": event_type,
        "symbol": symbol,
        "market": market,
        "source_time": received_at,
        "received_at": received_at,
        "data_quality": "VERIFIED",
        "quality_report": {
            "gate_action": "ACCEPT",
            "continuity_status": (
                "CONTIGUOUS"
                if event_type in {
                    "TRADE_PRINT",
                    "ORDERBOOK_SNAPSHOT",
                    "FUTURES_TRADE_PRINT",
                    "FUTURES_ORDERBOOK_SNAPSHOT",
                }
                else "NOT_APPLICABLE"
            ),
        },
        "lineage": {"store_sequence": seq},
        "payload": payload,
    }
def _stock_events():
    trade = _event(
        "TRADE_PRINT",
        "005930",
        "KRX",
        "2026-09-28T15:00:01+09:00",
        {
            "trade": {
                "current_price_native_signed_krw": "+70000",
                "change_pct": "1.25",
                "signed_trade_quantity_share": 10,
            },
            "market": {
                "cumulative_volume_share": 1000,
                "cumulative_turnover_krw": 70_000_000,
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        1,
    )
    book = _event(
        "ORDERBOOK_SNAPSHOT",
        "005930",
        "KRX",
        "2026-09-28T15:00:02+09:00",
        {
            "levels": [{
                "level": 1,
                "ask": {
                    "price_native_signed_krw": "+70100",
                    "quantity_share": 10,
                },
                "bid": {
                    "price_native_signed_krw": "-69900",
                    "quantity_share": 30,
                },
            }],
            "summary": {
                "best_ask_native_signed_krw": "+70100",
                "best_bid_native_signed_krw": "-69900",
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        2,
    )
    return trade, book


def _futures_events():
    trade = _event(
        "FUTURES_TRADE_PRINT",
        "A016C000",
        "KRX",
        "2026-09-28T15:00:03+09:00",
        {
            "trade": {
                "current_price_native_signed": "+1100.0",
                "signed_trade_quantity_contract": 2,
            },
            "market": {
                "cumulative_volume_contract": 100,
                "cumulative_turnover_native": "1000",
            },
            "position": {
                "open_interest_contract": 500,
                "open_interest_previous_day_change_contract": 5,
            },
            "basis": {
                "kospi200_native": "1099.5",
                "market_basis_native": "0.5",
                "theoretical_basis_native": "0.4",
                "theoretical_price_native": "1099.6",
                "divergence_native": "0.1",
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        3,
    )
    book = _event(
        "FUTURES_ORDERBOOK_SNAPSHOT",
        "A016C000",
        "KRX",
        "2026-09-28T15:00:04+09:00",
        {
            "levels": [{
                "level": 1,
                "ask": {
                    "price_native_signed": "+1100.5",
                    "quantity_contract": 10,
                },
                "bid": {
                    "price_native_signed": "-1099.5",
                    "quantity_contract": 30,
                },
            }],
            "summary": {
                "best_ask_native_signed": "+1100.5",
                "best_bid_native_signed": "-1099.5",
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        4,
    )
    return trade, book
def _market_events():
    program = _event(
        "PROGRAM_FLOW",
        None,
        "KOSPI",
        "2026-09-28T15:00:05+09:00",
        {
            "arbitrage": {"net_buy_amount": -1_000_000_000},
            "non_arbitrage": {"net_buy_amount": 2_000_000_000},
            "total": {"net_buy_amount": 1_000_000_000},
            "context": {
                "kospi200_index_point": "1100.2",
                "basis": "-0.3",
            },
        },
        5,
    )
    index = _event(
        "MARKET_INDEX_BREADTH",
        None,
        "KOSPI",
        "2026-09-28T15:00:06+09:00",
        {
            "index": {
                "name": "KOSPI",
                "value": "6900.0",
                "change": "-180.0",
                "change_pct": "-2.54",
                "volume_native": 100,
                "turnover_native": 200,
            },
            "breadth": {
                "advancers": 600,
                "decliners": 250,
                "unchanged": 60,
                "upper_limit": 1,
                "lower_limit": 0,
                "formed_stocks": 910,
            },
        },
        6,
    )
    investor = _event(
        "MARKET_INVESTOR_FLOW",
        None,
        "KOSPI",
        "2026-09-28T15:00:07+09:00",
        {
            "flow": {
                "foreign": -100,
                "institution": 200,
                "individual": -100,
            },
            "unit": "KRW",
        },
        7,
    )
    return program, index, investor


def _sector_events():
    index = _event(
        "SECTOR_INDEX",
        "013",
        "KOSPI",
        "2026-09-28T15:00:08+09:00",
        {
            "scope": {
                "sector_code": "013",
                "is_market_aggregate": False,
            },
            "index": {
                "name": "013",
                "value": "112000",
                "change": "-5000",
                "change_pct": "-4.40",
                "volume_native": 10,
                "turnover_native": 20,
            },
            "breadth": {
                "advancers": 40,
                "decliners": 38,
                "unchanged": 2,
                "upper_limit": 0,
                "lower_limit": 0,
                "formed_stocks": 80,
            },
        },
        8,
    )
    flow = _event(
        "SECTOR_INVESTOR_FLOW",
        "013",
        "KOSPI",
        "2026-09-28T15:00:09+09:00",
        {
            "scope": {
                "sector_code": "013",
                "sector_name": "전기/전자",
                "is_market_aggregate": False,
            },
            "flow": {
                "foreign": -300,
                "institution": -100,
                "individual": 400,
            },
            "unit": "KRW",
        },
        9,
    )
    return index, flow
def _market_snapshot_test_clock() -> datetime:
    return datetime.fromisoformat("2026-09-28T15:00:10+09:00")


def test_snapshot_and_bundle_schemas_match_runtime_outputs() -> None:
    runtime = ConsumerRuntime(clock=_market_snapshot_test_clock)

    for event in _stock_events():
        assert asyncio.run(runtime.ingest_event(event)) is True
    for event in _futures_events():
        assert asyncio.run(runtime.ingest_event(event)) is True
    for event in _market_events():
        assert asyncio.run(runtime.ingest_event(event)) is True
    for event in _sector_events():
        assert asyncio.run(runtime.ingest_event(event)) is True

    snapshots = [
        ("stock_snapshot_v0.1.json", runtime.stock_snapshot("005930")),
        ("futures_context_v0.1.json", runtime.futures_context("A016C000")),
        ("market_snapshot_v0.1.json", runtime.market_snapshot("KOSPI")),
        ("sector_snapshot_v0.1.json", runtime.sector_snapshot("KOSPI", "013")),
    ]
    for schema_name, value in snapshots:
        assert value is not None
        _validate(value, _load(schema_name), schema_name)

    bundles = [
        runtime.bundle(asset="stock", symbol="005930"),
        runtime.bundle(asset="futures", symbol="A016C000"),
        runtime.bundle(asset="market", symbol="KOSPI"),
        runtime.bundle(asset="sector", symbol="KOSPI-013"),
    ]
    bundle_schema = _load("consumer_bundle_v0.1.json")
    for value in bundles:
        assert value is not None
        _validate(value, bundle_schema, "consumer_bundle_v0.1.json")


def test_all_freeze_target_schema_files_parse_as_json() -> None:
    for name in (
        "common_event_envelope_v0.1.json",
        "normalized_candidate_v0.1.json",
        "quality_report_v0.1.json",
        "stock_snapshot_v0.1.json",
        "futures_context_v0.1.json",
        "market_snapshot_v0.1.json",
        "sector_snapshot_v0.1.json",
        "consumer_bundle_v0.1.json",
    ):
        parsed = _load(name)
        assert parsed["$schema"] == "https://json-schema.org/draft/2020-12/schema"



def _ka20001_record():
    return {
        "capture_id": "cap-market",
        "collector_id": "collector",
        "collector_sequence": 1,
        "store_sequence": 10,
        "request_id": "req",
        "source_endpoint": "ka20001",
        "request_context_json": json.dumps({
            "mrkt_tp": "0",
            "inds_cd": "001",
        }),
        "payload_raw": json.dumps({
            "cur_prc": "-6914.34",
            "pred_pre": "-166.58",
            "flu_rt": "-2.35",
            "trde_qty": "100",
            "trde_prica": "200",
            "trde_frmatn_stk_num": "912",
            "upl": "1",
            "rising": "580",
            "stdns": "52",
            "fall": "280",
            "lst": "0",
            "return_code": 0,
        }).encode(),
        "received_at": "2026-09-28T06:30:00+00:00",
    }


def _realtime_quality_candidate():
    return {
        "candidate_id": "realtime-candidate",
        "source": "KIWOOM",
        "source_channel": "KIWOOM_REST",
        "source_endpoint": "0B",
        "transport": "WEBSOCKET",
        "event_type": "TRADE_PRINT",
        "asset_class": "KOREAN_EQUITY",
        "symbol": "005930",
        "market": "KRX",
        "source_time": "2026-09-28T15:30:00+09:00",
        "source_time_quality": "DERIVED_DATE",
        "received_at": "2026-09-28T15:30:00.125+09:00",
        "lineage": {"capture_id": "cap"},
        "normalization": {"status": "OK"},
        "payload": {"price_sign_semantics": "VERIFIED_DIRECTION_PREFIX"},
    }


def _program_quality_candidate():
    return {
        "candidate_id": "program-candidate",
        "source": "KIWOOM",
        "source_channel": "KIWOOM_REST",
        "source_endpoint": "ka90005",
        "transport": "REST",
        "event_type": "PROGRAM_FLOW",
        "asset_class": "KOREAN_MARKET",
        "symbol": None,
        "market": "KOSPI",
        "source_time": "2026-09-28T15:30:00+09:00",
        "source_time_quality": "EXACT",
        "received_at": "2026-09-28T15:30:00.100+09:00",
        "lineage": {"capture_id": "program-cap"},
        "normalization": {"status": "OK"},
        "payload": {
            "native_unit_semantics": {
                "amount_scale": "VERIFIED",
                "quantity_scale": "VERIFIED",
                "kospi200_scale": "VERIFIED",
            },
            "arbitrage": {},
            "non_arbitrage": {},
            "total": {},
        },
    }


def test_normalized_candidate_quality_and_final_event_contracts_match_runtime() -> None:
    candidate = normalize_ka20001_capture(
        _ka20001_record(),
        normalized_at=datetime(2026, 9, 28, tzinfo=timezone.utc),
    )[0]
    _validate(
        candidate,
        _load("normalized_candidate_v0.1.json"),
        "normalized_candidate_v0.1.json",
    )

    quality = evaluate_ka20001_candidate(
        candidate,
        source_verification="DIRECT_RUNTIME",
    )
    _validate(
        quality.quality_report,
        _load("quality_report_v0.1.json"),
        "quality_report_v0.1.json",
    )

    final_event = finalize_candidate(candidate, quality, sequence=1)
    _validate(
        final_event,
        _load("common_event_envelope_v0.1.json"),
        "common_event_envelope_v0.1.json",
    )


def test_quality_report_schema_covers_all_current_age_basis_modes() -> None:
    schema = _load("quality_report_v0.1.json")

    realtime = evaluate_0b_candidate(
        _realtime_quality_candidate(),
        source_verification="DIRECT_RUNTIME",
        continuity_status="CONTIGUOUS",
    )
    assert realtime.quality_report["age_basis"] == "SOURCE_TIME_VS_RECEIVED_AT"
    _validate(realtime.quality_report, schema, "realtime_quality")

    program = _program_quality_candidate()
    linked = evaluate_ka90005_candidate(
        program,
        source_verification="DIRECT_RUNTIME",
        runtime_freshness_verified=True,
    )
    assert linked.quality_report["age_basis"] == "SEPARATE_PRODUCTION_SERIES_AUDIT"
    _validate(linked.quality_report, schema, "ka90005_linked_quality")

    external = evaluate_ka90005_candidate(
        program,
        source_verification="DIRECT_RUNTIME",
        runtime_freshness_verified=False,
    )
    assert external.quality_report["age_basis"] == "EXTERNAL_EVIDENCE_REQUIRED"
    _validate(external.quality_report, schema, "ka90005_external_quality")

    demo = evaluate_ka90005_candidate(
        program,
        replay_demo_mode=True,
    )
    assert demo.quality_report["age_basis"] == "UNKNOWN"
    _validate(demo.quality_report, schema, "ka90005_demo_quality")
