from __future__ import annotations

from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app


def test_app_starts_without_consumer_trust_but_reports_unavailable_and_disables_ingest():
    app = create_app()
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["consumer_trust_status"] == "UNAVAILABLE"
    assert health.json()["consumer_trust_required"] is True

    diagnostics = client.get("/v1/diagnostics/market-ingest")
    assert diagnostics.status_code == 200
    assert diagnostics.json()["status"] == "DISABLED"
    assert diagnostics.json()["reason"] == "consumer_trust_unavailable"


def test_app_rejects_wrong_trust_context_type():
    try:
        create_app(trust_context=object())
    except TypeError as exc:
        assert "ConsumerTrustContext" in str(exc)
    else:
        raise AssertionError("invalid trust context unexpectedly accepted")
