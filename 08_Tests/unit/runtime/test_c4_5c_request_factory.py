from __future__ import annotations

import hashlib

import pytest

from ai_kiwoom_gateway.runtime.c4_5c_request_factory import (
    FixtureSequenceRequestFactory,
    RequestFactoryContractError,
    RequestFactoryIdentity,
    verify_manifest_bound_request_factory,
)


MANIFEST = "a" * 64


def _factory(fixtures=({"symbol": "005930"},)):
    fixtures = tuple(fixtures)
    digest = FixtureSequenceRequestFactory.digest_fixtures(fixtures)
    identity = RequestFactoryIdentity(
        factory_kind=FixtureSequenceRequestFactory.FACTORY_KIND,
        factory_version=FixtureSequenceRequestFactory.FACTORY_VERSION,
        fixture_id="fixture-set-0001",
        fixture_sha256=digest,
    )
    return FixtureSequenceRequestFactory(
        identity=identity,
        manifest_sha256=MANIFEST,
        fixtures=fixtures,
    )


def test_fixture_sequence_factory_has_manifest_bound_identity():
    factory = _factory()
    result = verify_manifest_bound_request_factory(
        factory,
        expected_manifest_sha256=MANIFEST,
        expected_identity=factory.identity,
    )
    assert result is factory
    assert result.max_requests == 1
    assert result._next_index == 0


def test_fixture_sequence_factory_is_bounded_and_does_not_cycle():
    factory = _factory(({"symbol": "005930"}, {"symbol": "000660"}))
    assert factory() == {"symbol": "005930"}
    assert factory() == {"symbol": "000660"}
    with pytest.raises(RequestFactoryContractError, match="REQUEST_FIXTURE_SEQUENCE_EXHAUSTED"):
        factory()


def test_verifier_rejects_arbitrary_lambda_without_invoking_it():
    invoked = False

    def arbitrary_factory():
        nonlocal invoked
        invoked = True
        return {"symbol": "005930"}

    identity = RequestFactoryIdentity(
        factory_kind=FixtureSequenceRequestFactory.FACTORY_KIND,
        factory_version=FixtureSequenceRequestFactory.FACTORY_VERSION,
        fixture_id="fixture-set-0001",
        fixture_sha256=hashlib.sha256(b"unused").hexdigest(),
    )
    with pytest.raises(RequestFactoryContractError, match="REQUEST_FACTORY_TYPE_UNSUPPORTED"):
        verify_manifest_bound_request_factory(
            arbitrary_factory,
            expected_manifest_sha256=MANIFEST,
            expected_identity=identity,
        )
    assert invoked is False


def test_verifier_rejects_manifest_or_identity_mismatch():
    factory = _factory()
    with pytest.raises(RequestFactoryContractError, match="REQUEST_FACTORY_MANIFEST_MISMATCH"):
        verify_manifest_bound_request_factory(
            factory,
            expected_manifest_sha256="b" * 64,
            expected_identity=factory.identity,
        )
    altered = RequestFactoryIdentity(
        factory_kind=factory.identity.factory_kind,
        factory_version=factory.identity.factory_version,
        fixture_id="other-fixture-set",
        fixture_sha256=factory.identity.fixture_sha256,
    )
    with pytest.raises(RequestFactoryContractError, match="REQUEST_FACTORY_IDENTITY_MISMATCH"):
        verify_manifest_bound_request_factory(
            factory,
            expected_manifest_sha256=MANIFEST,
            expected_identity=altered,
        )


def test_verifier_rejects_already_consumed_factory():
    factory = _factory()
    assert factory() == {"symbol": "005930"}
    with pytest.raises(RequestFactoryContractError, match="REQUEST_FACTORY_ALREADY_CONSUMED"):
        verify_manifest_bound_request_factory(
            factory,
            expected_manifest_sha256=MANIFEST,
            expected_identity=factory.identity,
        )


def test_factory_rejects_fixture_digest_mismatch_and_unbounded_input():
    fixtures = ({"symbol": "005930"},)
    identity = RequestFactoryIdentity(
        factory_kind=FixtureSequenceRequestFactory.FACTORY_KIND,
        factory_version=FixtureSequenceRequestFactory.FACTORY_VERSION,
        fixture_id="fixture-set-0001",
        fixture_sha256="c" * 64,
    )
    with pytest.raises(ValueError, match="fixture sequence digest mismatch"):
        FixtureSequenceRequestFactory(
            identity=identity,
            manifest_sha256=MANIFEST,
            fixtures=fixtures,
        )
    large = tuple({"n": index} for index in range(101))
    large_identity = RequestFactoryIdentity(
        factory_kind=FixtureSequenceRequestFactory.FACTORY_KIND,
        factory_version=FixtureSequenceRequestFactory.FACTORY_VERSION,
        fixture_id="fixture-set-large",
        fixture_sha256=FixtureSequenceRequestFactory.digest_fixtures(large),
    )
    with pytest.raises(ValueError, match="hard limit"):
        FixtureSequenceRequestFactory(
            identity=large_identity,
            manifest_sha256=MANIFEST,
            fixtures=large,
        )


def test_rest_collector_spec_rejects_lambda_when_manifest_proof_is_requested():
    from ai_kiwoom_gateway.runtime.synthetic_application import RestCollectorSpec

    collector = type("Collector", (), {"_collector_id": "rest-1", "collect": lambda self, request: None})()
    factory = _factory()
    with pytest.raises(RequestFactoryContractError, match="REQUEST_FACTORY_TYPE_UNSUPPORTED"):
        RestCollectorSpec(
            collector=collector,
            schedule_id="schedule-1",
            request_factory=lambda: {"symbol": "005930"},
            interval_sec=60.0,
            request_factory_identity=factory.identity,
            manifest_sha256=MANIFEST,
        )


def test_rest_schedule_carries_factory_identity_without_invoking_factory():
    from ai_kiwoom_gateway.scheduling.rest_scheduler import RestSchedule

    factory = _factory()
    called = False

    async def submit(_request):
        return None

    schedule = RestSchedule(
        schedule_id="schedule-1",
        collector_id="rest-1",
        submit=submit,
        request_factory=factory,
        interval_sec=60.0,
        request_factory_identity=factory.identity,
        manifest_sha256=MANIFEST,
    )
    assert schedule.request_factory is factory
    assert schedule.request_factory_identity == factory.identity
    assert schedule.manifest_sha256 == MANIFEST
    assert called is False


def test_rest_schedule_rejects_partial_identity_metadata():
    from ai_kiwoom_gateway.scheduling.rest_scheduler import RestSchedule

    async def submit(_request):
        return None

    with pytest.raises(ValueError, match="manifest_sha256 is required"):
        RestSchedule(
            schedule_id="schedule-1",
            collector_id="rest-1",
            submit=submit,
            request_factory=lambda: None,
            interval_sec=60.0,
            request_factory_identity=_factory().identity,
        )


def test_factory_returns_detached_fixture_values():
    factory = _factory()
    first = factory()
    first["symbol"] = "999999"
    assert factory.identity.fixture_sha256 == FixtureSequenceRequestFactory.digest_fixtures(
        ({"symbol": "005930"},)
    )
    with pytest.raises(RequestFactoryContractError, match="REQUEST_FIXTURE_SEQUENCE_EXHAUSTED"):
        factory()
