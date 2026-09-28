from ai_kiwoom_gateway.quality.ka90005 import evaluate_ka90005_candidate


def _candidate(*, residual: int = 0) -> dict:
    sell = 100
    buy = 80
    net = buy - sell + residual
    return {
        "candidate_id": "candidate-1",
        "source": "KIWOOM",
        "source_channel": "KIWOOM_REST",
        "source_endpoint": "ka90005",
        "transport": "REST",
        "event_type": "PROGRAM_FLOW",
        "asset_class": "KOREAN_MARKET",
        "market": "KOSPI",
        "received_at": "2026-09-24T06:17:19+00:00",
        "lineage": {"capture_id": "capture-1"},
        "normalization": {"status": "OK"},
        "payload": {
            "arbitrage": {
                "sell_amount": sell,
                "buy_amount": buy,
                "net_buy_amount": net,
                "sell_quantity": 10,
                "buy_quantity": 8,
                "net_buy_quantity": -2,
            },
            "non_arbitrage": {
                "sell_amount": 200,
                "buy_amount": 150,
                "net_buy_amount": -50,
                "sell_quantity": 20,
                "buy_quantity": 15,
                "net_buy_quantity": -5,
            },
            "total": {
                "sell_amount": 300,
                "buy_amount": 230,
                "net_buy_amount": -70,
            },
            "native_unit_semantics": {
                "amount_scale": "VERIFIED_MILLION_KRW_TO_KRW_X1000000",
                "quantity_scale": "VERIFIED_1000_SHARE_TO_SHARE_X1000",
                "kospi200_scale": "VERIFIED_DIVIDE_100_INDEX_POINT",
            },
        },
    }


def test_pending_direct_runtime_is_partial_degraded() -> None:
    result = evaluate_ka90005_candidate(
        _candidate(),
        source_verification="PENDING_DIRECT_RUNTIME",
        replay_demo_mode=True,
    )
    assert result.data_quality == "PARTIAL"
    assert result.quality_report["gate_action"] == "DEGRADED"
    assert result.quality_report["age_basis"] == "UNKNOWN"
    assert len(result.quality_report["unverified_fields"]) == 0


def test_residual_is_warning_not_invalid() -> None:
    result = evaluate_ka90005_candidate(
        _candidate(residual=1),
        source_verification="PENDING_DIRECT_RUNTIME",
        replay_demo_mode=True,
    )
    assert result.data_quality == "PARTIAL"
    assert result.quality_report["anomalies"][0]["severity"] == "WARNING"
    assert result.quality_report["anomalies"][0]["code"] == "SOURCE_NET_RECONCILIATION_RESIDUAL"


def test_direct_runtime_without_freshness_evidence_stays_partial() -> None:
    result = evaluate_ka90005_candidate(
        _candidate(),
        source_verification="DIRECT_RUNTIME",
        replay_demo_mode=False,
        runtime_freshness_verified=False,
    )
    assert result.data_quality == "PARTIAL"
    assert result.quality_report["gate_action"] == "DEGRADED"
    assert result.quality_report["field_quality"]["runtime_freshness"] == "UNVERIFIED"


def test_direct_runtime_is_verified_only_with_production_freshness_evidence() -> None:
    result = evaluate_ka90005_candidate(
        _candidate(),
        source_verification="DIRECT_RUNTIME",
        replay_demo_mode=False,
        runtime_freshness_verified=True,
    )
    assert result.data_quality == "VERIFIED"
    assert result.quality_report["gate_action"] == "ACCEPT"
    assert result.quality_report["age_basis"] == "SEPARATE_PRODUCTION_SERIES_AUDIT"
    assert result.quality_report["field_quality"]["runtime_freshness"] == "OK"


def test_invalid_normalization_blocks() -> None:
    candidate = _candidate()
    candidate["normalization"]["status"] = "INVALID"
    result = evaluate_ka90005_candidate(
        candidate,
        source_verification="PENDING_DIRECT_RUNTIME",
        replay_demo_mode=True,
    )
    assert result.data_quality == "INVALID"
    assert result.quality_report["gate_action"] == "BLOCK"
