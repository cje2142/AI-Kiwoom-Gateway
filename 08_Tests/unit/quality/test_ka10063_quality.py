from ai_kiwoom_gateway.quality.ka10063 import evaluate_ka10063_candidate


def _candidate(*, price_sign: str = "PENDING_DIRECT_RUNTIME") -> dict:
    return {
        "candidate_id": "candidate-10063",
        "source": "KIWOOM",
        "source_channel": "KIWOOM_REST",
        "source_endpoint": "ka10063",
        "transport": "REST",
        "event_type": "STOCK_INVESTOR_FLOW",
        "asset_class": "KOREAN_EQUITY",
        "symbol": "005930",
        "market": "KOSPI",
        "source_time": None,
        "source_time_quality": "MISSING",
        "received_at": "2026-09-24T07:00:00+00:00",
        "lineage": {"capture_id": "capture-10063"},
        "normalization": {"status": "OK"},
        "payload": {
            "participant": {
                "source_code": "6",
                "canonical_type": "FOREIGN",
            },
            "quote": {
                "price_sign_semantics": price_sign,
            },
            "flow": {
                "net_buy_quantity": 100,
            },
        },
    }


def test_pending_runtime_is_partial_degraded() -> None:
    result = evaluate_ka10063_candidate(
        _candidate(),
        source_verification="PENDING_DIRECT_RUNTIME",
    )
    assert result.data_quality == "PARTIAL"
    assert result.quality_report["gate_action"] == "DEGRADED"
    assert result.quality_report["age_basis"] == "RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP"
    assert result.quality_report["unverified_fields"] == [
        "payload.quote.price_sign_semantics"
    ]


def test_direct_runtime_stays_partial_while_price_sign_unverified() -> None:
    result = evaluate_ka10063_candidate(
        _candidate(),
        source_verification="DIRECT_RUNTIME",
    )
    assert result.data_quality == "PARTIAL"
    assert result.quality_report["gate_action"] == "DEGRADED"


def test_direct_runtime_can_verify_after_price_sign_semantics_verified() -> None:
    result = evaluate_ka10063_candidate(
        _candidate(price_sign="VERIFIED_DIRECTION_PREFIX"),
        source_verification="DIRECT_RUNTIME",
    )
    assert result.data_quality == "VERIFIED"
    assert result.quality_report["gate_action"] == "ACCEPT"


def test_invalid_normalization_blocks() -> None:
    candidate = _candidate()
    candidate["normalization"]["status"] = "INVALID"
    result = evaluate_ka10063_candidate(candidate)
    assert result.data_quality == "INVALID"
    assert result.quality_report["gate_action"] == "BLOCK"
