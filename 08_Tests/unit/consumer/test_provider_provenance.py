from __future__ import annotations

from dataclasses import asdict
from types import SimpleNamespace

import pytest

from ai_kiwoom_gateway.capture.provider_provenance import (
    ProviderArtifactAttestation,
    ProviderArtifactPolicy,
    ProviderProvenanceError,
    verify_provider_entry_point_provenance,
)


POLICY = ProviderArtifactPolicy(
    distribution_name="approved-writer-signer",
    distribution_version="1.4.2",
    entry_point_group="ai_kiwoom_gateway.writer_manifest_signer_provider",
    entry_point_name="approved",
    entry_point_value="approved_signer:create_provider",
)

ATTESTATION = ProviderArtifactAttestation(
    distribution_name="approved_writer_signer",
    distribution_version="1.4.2",
    entry_point_group=POLICY.entry_point_group,
    entry_point_name="approved",
    entry_point_value="approved_signer:create_provider",
    artifact_sha256="a" * 64,
    source_id="approved-release-channel",
    installation_id="synthetic-installation",
    policy_revision=3,
)


class _Verifier:
    def __init__(self, result=True):
        self.result = result
        self.calls = 0

    def verify(self, attestation, policy):
        self.calls += 1
        return self.result


class _Distribution:
    metadata = {"Name": "Approved.Writer.Signer"}
    version = "1.4.2"


def _entry_point(**overrides):
    values = {
        "group": POLICY.entry_point_group,
        "name": POLICY.entry_point_name,
        "value": POLICY.entry_point_value,
        "dist": _Distribution(),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_provider_provenance_accepts_exact_metadata_and_authenticated_attestation():
    verifier = _Verifier()
    verify_provider_entry_point_provenance(
        _entry_point(),
        policy=POLICY,
        attestation=ATTESTATION,
        verifier=verifier,
    )
    assert verifier.calls == 1


@pytest.mark.parametrize(
    "overrides",
    [
        {"group": "unapproved.group"},
        {"name": "unapproved"},
        {"value": "unapproved:factory"},
        {"dist": SimpleNamespace(metadata={"Name": "unapproved"}, version="1.4.2")},
        {"dist": SimpleNamespace(metadata={"Name": "approved-writer-signer"}, version="9.9")},
        {"dist": None},
    ],
)
def test_provider_provenance_rejects_entry_point_or_distribution_mismatch(overrides):
    verifier = _Verifier()
    with pytest.raises(ProviderProvenanceError):
        verify_provider_entry_point_provenance(
            _entry_point(**overrides),
            policy=POLICY,
            attestation=ATTESTATION,
            verifier=verifier,
        )
    assert verifier.calls == 0


def test_provider_provenance_rejects_unauthenticated_attestation():
    verifier = _Verifier(False)
    with pytest.raises(ProviderProvenanceError, match="not authenticated"):
        verify_provider_entry_point_provenance(
            _entry_point(),
            policy=POLICY,
            attestation=ATTESTATION,
            verifier=verifier,
        )
    assert verifier.calls == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"artifact_sha256": "not-a-digest"},
        {"artifact_sha256": "A" * 64},
        {"source_id": ""},
        {"installation_id": ""},
        {"policy_revision": 0},
        {"policy_revision": True},
        {"distribution_version": "9.9"},
        {"entry_point_value": "other:factory"},
    ],
)
def test_provider_provenance_rejects_malformed_or_mismatched_attestation(changes):
    attestation = ProviderArtifactAttestation(**{**asdict(ATTESTATION), **changes})
    verifier = _Verifier()
    with pytest.raises(ProviderProvenanceError):
        verify_provider_entry_point_provenance(
            _entry_point(),
            policy=POLICY,
            attestation=attestation,
            verifier=verifier,
        )
    assert verifier.calls == 0


def test_provider_provenance_fails_closed_when_verifier_raises():
    class BrokenVerifier:
        def verify(self, *_args):
            raise OSError("synthetic verifier failure")

    with pytest.raises(ProviderProvenanceError, match="verification failed"):
        verify_provider_entry_point_provenance(
            _entry_point(),
            policy=POLICY,
            attestation=ATTESTATION,
            verifier=BrokenVerifier(),
        )



def test_loader_requires_policy_attestation_and_verifier_before_discovery(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    monkeypatch.setattr(
        signing,
        "entry_points",
        lambda **_kwargs: pytest.fail("Entry Points must not be enumerated without deployment provenance"),
    )
    with pytest.raises(signing.ManifestSignerProviderError, match="policy, attestation, and verifier"):
        signing.load_manifest_signer_provider()


def test_loader_authenticates_before_entry_point_load(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = _Distribution()
        load_calls = 0

        def load(self):
            self.load_calls += 1
            return lambda: SimpleNamespace(get_manifest_signer=lambda: object())

    entry_point = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [entry_point])
    verifier = _Verifier(False)
    with pytest.raises(signing.ManifestSignerProviderError, match="provenance was rejected"):
        signing.load_manifest_signer_provider(
            policy=POLICY,
            attestation=ATTESTATION,
            verifier=verifier,
        )
    assert verifier.calls == 1
    assert entry_point.load_calls == 0


def test_loader_loads_factory_only_after_provenance_success(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    provider = SimpleNamespace(get_manifest_signer=lambda: object())

    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = _Distribution()
        load_calls = 0

        def load(self):
            self.load_calls += 1
            return lambda: provider

    entry_point = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [entry_point])
    verifier = _Verifier(True)
    result = signing.load_manifest_signer_provider(
        policy=POLICY,
        attestation=ATTESTATION,
        verifier=verifier,
    )
    assert result is provider
    assert verifier.calls == 1
    assert entry_point.load_calls == 1


def test_loader_rejects_installed_distribution_mismatch_before_load(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = SimpleNamespace(metadata={"Name": "unapproved-provider"}, version="1.4.2")
        load_calls = 0

        def load(self):
            self.load_calls += 1
            return lambda: SimpleNamespace(get_manifest_signer=lambda: object())

    entry_point = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [entry_point])
    verifier = _Verifier()
    with pytest.raises(signing.ManifestSignerProviderError, match="provenance was rejected"):
        signing.load_manifest_signer_provider(
            policy=POLICY,
            attestation=ATTESTATION,
            verifier=verifier,
        )
    assert verifier.calls == 0
    assert entry_point.load_calls == 0


def test_loader_rejects_multiple_entry_points_without_loading(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = _Distribution()
        load_calls = 0

        def load(self):
            self.load_calls += 1
            return lambda: SimpleNamespace(get_manifest_signer=lambda: object())

    first = FakeEntryPoint()
    second = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [first, second])
    with pytest.raises(signing.ManifestSignerProviderError, match="exactly one"):
        signing.load_manifest_signer_provider(
            policy=POLICY,
            attestation=ATTESTATION,
            verifier=_Verifier(),
        )
    assert first.load_calls == 0
    assert second.load_calls == 0
