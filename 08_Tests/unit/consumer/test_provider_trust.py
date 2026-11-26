from __future__ import annotations

import argparse
import hashlib
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.capture.manifest_signing import Ed25519ManifestSigner
from ai_kiwoom_gateway.capture.provider_trust import (
    ApprovedProviderDistribution,
    ApprovedSignerKey,
    ProviderTrustError,
    PROVIDER_CHALLENGE,
    load_trusted_manifest_signer,
    verify_provider_distribution,
    verify_signer_challenge,
)


class _Distribution:
    def __init__(
        self,
        root: Path,
        module_bytes: bytes,
        *,
        name="trusted-signer-provider",
        version="1.2.3",
        module_name="trusted_signer",
    ):
        self.metadata = {"Name": name}
        self.version = version
        self.entry_points = [
            SimpleNamespace(
                group="ai_kiwoom_gateway.writer_manifest_signer_provider",
                name="signer",
                value=f"{module_name}:factory",
            )
        ]
        self.files = [Path(module_name.replace(".", "/")) / "__init__.py"]
        self._root = root
        self._path = root / f"{name}-{version}.dist-info"
        self._path.mkdir()
        target = root / module_name.replace(".", "/")
        target.mkdir(parents=True)
        (target / "__init__.py").write_bytes(module_bytes)

    def locate_file(self, file):
        return self._root / file


def _digest(module_bytes: bytes) -> str:
    digest = hashlib.sha256()
    digest.update(b"trusted_signer/__init__.py\0")
    digest.update(module_bytes)
    digest.update(b"\0")
    return digest.hexdigest()


def _key_record(key_id: str, private_key: Ed25519PrivateKey) -> ApprovedSignerKey:
    public_bytes = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return ApprovedSignerKey(
        key_id=key_id,
        public_key_bytes=public_bytes,
        public_key_sha256=hashlib.sha256(public_bytes).hexdigest(),
    )


def test_provider_distribution_accepts_exact_allow_list(tmp_path):
    module_bytes = b"approved provider implementation"
    dist = _Distribution(tmp_path, module_bytes)
    policy = ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", _digest(module_bytes))
    assert verify_provider_distribution(policy, distribution=dist) is dist


@pytest.mark.parametrize(
    "name,version,digest",
    [
        ("other-provider", "1.2.3", _digest(b"approved provider implementation")),
        ("trusted-signer-provider", "9.0.0", _digest(b"approved provider implementation")),
        ("trusted-signer-provider", "1.2.3", "0" * 64),
    ],
)
def test_provider_distribution_rejects_unapproved_release(tmp_path, name, version, digest):
    module_bytes = b"approved provider implementation"
    dist = _Distribution(tmp_path, module_bytes)
    policy = ApprovedProviderDistribution(name, version, digest)
    with pytest.raises(ProviderTrustError):
        verify_provider_distribution(policy, distribution=dist)


def test_provider_distribution_rejects_duplicate_entry_points(tmp_path):
    module_bytes = b"approved provider implementation"
    dist = _Distribution(tmp_path, module_bytes)
    dist.entry_points.append(dist.entry_points[0])
    policy = ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", _digest(module_bytes))
    with pytest.raises(ProviderTrustError, match="exactly one"):
        verify_provider_distribution(policy, distribution=dist)


def test_public_key_record_checks_sha256_fingerprint():
    private_key = Ed25519PrivateKey.generate()
    record = _key_record("synthetic-01", private_key)
    assert record.key_id == "synthetic-01"
    with pytest.raises(ValueError, match="fingerprint"):
        ApprovedSignerKey(record.key_id, record.public_key_bytes, "0" * 64)


def test_challenge_accepts_expected_ed25519_key():
    private_key = Ed25519PrivateKey.generate()
    record = _key_record("synthetic-01", private_key)
    signer = Ed25519ManifestSigner(record.key_id, private_key)
    verify_signer_challenge(signer, approved_keys={record.key_id: record})
    assert PROVIDER_CHALLENGE.startswith(b"AI-KIWOOM-GATEWAY:")


def test_challenge_rejects_wrong_key_with_valid_64_byte_signature():
    expected = Ed25519PrivateKey.generate()
    wrong = Ed25519PrivateKey.generate()
    record = _key_record("synthetic-01", expected)
    signer = Ed25519ManifestSigner(record.key_id, wrong)
    assert len(signer.sign(PROVIDER_CHALLENGE)) == 64
    with pytest.raises(ProviderTrustError, match="does not match"):
        verify_signer_challenge(signer, approved_keys={record.key_id: record})


def test_challenge_rejects_unpinned_key_id():
    signer = Ed25519ManifestSigner("unknown", Ed25519PrivateKey.generate())
    with pytest.raises(ProviderTrustError, match="not independently pinned"):
        verify_signer_challenge(signer, approved_keys={})


def test_writer_cli_missing_trust_policy_fails_before_run(monkeypatch):
    root = Path(__file__).resolve().parents[3]
    cli_path = root / "09_Validation" / "tools" / "capture_market_snapshot_production_readonly.py"
    spec = importlib.util.spec_from_file_location("n2e_writer_trust_cli", cli_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    args = argparse.Namespace(
        ack_read_only_production=True,
        writer_code_identity="synthetic-build-identity",
        signer_trusted_public_key=[],
        secret_provider=None,
    )
    monkeypatch.setattr(module, "parse_args", lambda: args)
    monkeypatch.setattr(module, "_load_approved_provider_policy", lambda: ApprovedProviderDistribution("p", "1", "a" * 64))
    monkeypatch.setattr(module, "asyncio", SimpleNamespace(run=lambda *_a, **_kw: pytest.fail("Writer run called")))
    with pytest.raises(SystemExit):
        module.main()


def test_load_trusted_signer_checks_provider_owner_and_challenge(monkeypatch):
    private_key = Ed25519PrivateKey.generate()
    record = _key_record("synthetic-01", private_key)
    signer = Ed25519ManifestSigner(record.key_id, private_key)
    provider = SimpleNamespace(get_manifest_signer=lambda: signer)
    fake_dist = SimpleNamespace(
        metadata={"Name": "trusted-signer-provider"},
        version="1.2.3",
        entry_points=[],
    )
    owner = SimpleNamespace(
        metadata={"Name": "trusted-signer-provider"},
        version="1.2.3",
        entry_points=[
            SimpleNamespace(
                group="ai_kiwoom_gateway.writer_manifest_signer_provider",
                name="signer",
                value="trusted_signer:factory",
            )
        ],
    )
    entry = SimpleNamespace(name="signer", value="trusted_signer:factory", dist=owner)
    import ai_kiwoom_gateway.capture.provider_trust as trust
    monkeypatch.setattr(trust, "verify_provider_distribution", lambda _policy: fake_dist)
    monkeypatch.setattr(trust.metadata, "entry_points", lambda **_kwargs: [entry])
    monkeypatch.setattr(entry, "load", lambda: lambda: provider)
    monkeypatch.setattr(trust, "resolve_manifest_signer", lambda _provider: signer)
    policy = ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", "a" * 64)
    assert load_trusted_manifest_signer(
        approved_provider=policy, approved_keys={record.key_id: record}
    ) is signer


def test_entry_point_owner_is_rejected_before_load(monkeypatch):
    """An unapproved Entry Point must be rejected without importing its code."""
    import ai_kiwoom_gateway.capture.provider_trust as trust

    loaded = []
    wrong_owner = SimpleNamespace(
        metadata={"Name": "untrusted-provider"},
        version="9.9.9",
        entry_points=[
            SimpleNamespace(
                group=trust.MANIFEST_SIGNER_PROVIDER_ENTRY_POINT,
                name="signer",
                value="untrusted_signer:factory",
            )
        ],
    )
    entry = SimpleNamespace(
        name="signer",
        value="untrusted_signer:factory",
        dist=wrong_owner,
        load=lambda: loaded.append("loaded"),
    )
    monkeypatch.setattr(trust.metadata, "entry_points", lambda **_kwargs: [entry])
    monkeypatch.setattr(
        trust,
        "verify_provider_distribution",
        lambda _policy: SimpleNamespace(
            metadata={"Name": "trusted-signer-provider"},
            version="1.2.3",
            entry_points=[],
        ),
    )

    policy = ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", "a" * 64)
    with pytest.raises(ProviderTrustError, match="not owned"):
        trust.load_trusted_manifest_signer(
            approved_provider=policy,
            approved_keys={"synthetic": object()},
        )
    assert loaded == []


def test_entry_point_inventory_change_is_rejected_before_load(monkeypatch):
    """The resolved owning distribution must expose the exact discovered entry point."""
    import ai_kiwoom_gateway.capture.provider_trust as trust

    loaded = []
    owner = SimpleNamespace(
        metadata={"Name": "trusted-signer-provider"},
        version="1.2.3",
        entry_points=[],
    )
    entry = SimpleNamespace(
        name="signer",
        value="trusted_signer:factory",
        dist=owner,
        load=lambda: loaded.append("loaded"),
    )
    monkeypatch.setattr(trust.metadata, "entry_points", lambda **_kwargs: [entry])
    monkeypatch.setattr(
        trust,
        "verify_provider_distribution",
        lambda _policy: SimpleNamespace(
            metadata={"Name": "trusted-signer-provider"},
            version="1.2.3",
            entry_points=[],
        ),
    )

    policy = ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", "a" * 64)
    with pytest.raises(ProviderTrustError, match="metadata changed"):
        trust.load_trusted_manifest_signer(
            approved_provider=policy,
            approved_keys={"synthetic": object()},
        )
    assert loaded == []


def test_provider_challenge_failure_occurs_after_preflight(monkeypatch):
    """After preflight the approved factory may run, but bad keys still fail closed."""
    import ai_kiwoom_gateway.capture.provider_trust as trust

    loaded = []
    expected = Ed25519PrivateKey.generate()
    wrong = Ed25519PrivateKey.generate()
    record = _key_record("synthetic-01", expected)
    signer = Ed25519ManifestSigner(record.key_id, wrong)
    provider = SimpleNamespace(get_manifest_signer=lambda: signer)
    owner = SimpleNamespace(
        metadata={"Name": "trusted-signer-provider"},
        version="1.2.3",
        entry_points=[
            SimpleNamespace(
                group=trust.MANIFEST_SIGNER_PROVIDER_ENTRY_POINT,
                name="signer",
                value="trusted_signer:factory",
            )
        ],
    )
    entry = SimpleNamespace(
        name="signer",
        value="trusted_signer:factory",
        dist=owner,
        load=lambda: (loaded.append("loaded") or (lambda: provider)),
    )
    monkeypatch.setattr(
        trust.metadata,
        "entry_points",
        lambda **_kwargs: [entry],
    )
    monkeypatch.setattr(
        trust,
        "verify_provider_distribution",
        lambda _policy: SimpleNamespace(
            metadata={"Name": "trusted-signer-provider"},
            version="1.2.3",
            entry_points=owner.entry_points,
        ),
    )
    monkeypatch.setattr(trust, "resolve_manifest_signer", lambda _provider: signer)
    policy = ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", "a" * 64)
    with pytest.raises(ProviderTrustError, match="does not match"):
        trust.load_trusted_manifest_signer(
            approved_provider=policy,
            approved_keys={record.key_id: record},
        )
    assert loaded == ["loaded"]




@pytest.mark.parametrize("failure", ["provider-approval", "challenge"])


def test_provider_or_challenge_failure_blocks_run_and_side_effects(monkeypatch, failure):
    module = _load_writer_cli_for_test(f"n2e_cli_gate_{failure}")
    expected_key = Ed25519PrivateKey.generate()
    wrong_key = Ed25519PrivateKey.generate()
    record = _key_record("synthetic-01", expected_key)
    signer = Ed25519ManifestSigner(record.key_id, wrong_key)
    policy = ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", "a" * 64)
    args = argparse.Namespace(
        ack_read_only_production=True,
        writer_code_identity="synthetic-build-identity",
        signer_trusted_public_key=[],
        secret_provider=None,
    )
    monkeypatch.setattr(module, "parse_args", lambda: args)
    side_effects = []

    def forbidden(label):
        def fail(*_args, **_kwargs):
            side_effects.append(label)
            raise AssertionError(f"{label} side effect must not be reached")
        return fail

    monkeypatch.setattr(module, "asyncio", SimpleNamespace(run=forbidden("asyncio.run")))
    monkeypatch.setattr(module, "create_secret_provider", forbidden("credentials"))
    monkeypatch.setattr(module, "HttpxRestTransport", forbidden("HTTP transport"))
    monkeypatch.setattr(module.SQLiteStore, "open", forbidden("SQLite creation"))

    if failure == "provider-approval":
        def reject_provider(**_kwargs):
            raise ProviderTrustError("Provider approval failed")
    else:
        def reject_provider(**kwargs):
            verify_signer_challenge(signer, approved_keys=kwargs["approved_keys"])

    monkeypatch.setattr(module, "load_trusted_manifest_signer", reject_provider)
    with pytest.raises(SystemExit, match="Writer signer trust validation failed"):
        module.main(
            approved_provider_distribution=policy,
            approved_signer_keys={record.key_id: record},
        )
    assert side_effects == []


def test_cli_rejects_public_key_fingerprint_mismatch(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[3]
    cli_path = root / "09_Validation" / "tools" / "capture_market_snapshot_production_readonly.py"
    spec = importlib.util.spec_from_file_location("n2e_cli_fingerprint_mismatch", cli_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    private_key = Ed25519PrivateKey.generate()
    record = _key_record("synthetic-01", private_key)
    public_path = tmp_path / "writer.pub"
    public_path.write_bytes(record.public_key_bytes)
    with pytest.raises(ValueError, match="fingerprint"):
        module._load_approved_signer_keys([f"{record.key_id}={'0' * 64}={public_path}"])


def test_cli_accepts_separately_supplied_public_key_fingerprint(tmp_path):
    root = Path(__file__).resolve().parents[3]
    cli_path = root / "09_Validation" / "tools" / "capture_market_snapshot_production_readonly.py"
    spec = importlib.util.spec_from_file_location("n2e_cli_fingerprint_valid", cli_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    private_key = Ed25519PrivateKey.generate()
    record = _key_record("synthetic-01", private_key)
    public_path = tmp_path / "writer.pub"
    public_path.write_bytes(record.public_key_bytes)
    loaded = module._load_approved_signer_keys(
        [f"{record.key_id}={record.public_key_sha256}={public_path}"]
    )
    assert loaded[record.key_id] == record
    assert loaded[record.key_id].public_key_sha256 == record.public_key_sha256


@pytest.mark.parametrize("fingerprint", ["A" * 64, "g" * 64, "a" * 63])
def test_cli_rejects_malformed_approved_fingerprint(tmp_path, fingerprint):
    module = _load_writer_cli_for_test("n2e_cli_bad_fingerprint")
    public_path = tmp_path / "writer.pub"
    public_path.write_bytes(_key_record("synthetic-01", Ed25519PrivateKey.generate()).public_key_bytes)
    with pytest.raises(SystemExit, match="64 lowercase hexadecimal"):
        module._load_approved_signer_keys(
            [f"synthetic-01={fingerprint}={public_path}"]
        )


def test_cli_rejects_duplicate_public_key_id(tmp_path):
    module = _load_writer_cli_for_test("n2e_cli_duplicate_key_id")
    record = _key_record("synthetic-01", Ed25519PrivateKey.generate())
    public_path = tmp_path / "writer.pub"
    public_path.write_bytes(record.public_key_bytes)
    specification = f"{record.key_id}={record.public_key_sha256}={public_path}"
    with pytest.raises(SystemExit, match="unique Key IDs"):
        module._load_approved_signer_keys([specification, specification])


def test_cli_rejects_public_key_with_non_raw_length(tmp_path):
    module = _load_writer_cli_for_test("n2e_cli_bad_key_length")
    public_path = tmp_path / "writer.pub"
    public_path.write_bytes(b"x" * 31)
    with pytest.raises(SystemExit, match="exactly 32 raw bytes"):
        module._load_approved_signer_keys(
            [f"synthetic-01={'a' * 64}={public_path}"]
        )


def test_cli_rejects_legacy_key_id_path_specification():
    module = _load_writer_cli_for_test("n2e_cli_legacy_key_spec")
    with pytest.raises(SystemExit, match="KEY_ID=SHA256=PATH"):
        module._load_approved_signer_keys(["synthetic-01=writer.pub"])


@pytest.mark.parametrize("failure", ["provider-approval", "challenge"])
def test_provider_or_challenge_failure_blocks_run_and_side_effects(monkeypatch, failure):
    module = _load_writer_cli_for_test(f"n2e_cli_gate_{failure}")
    expected_key = Ed25519PrivateKey.generate()
    wrong_key = Ed25519PrivateKey.generate()
    record = _key_record("synthetic-01", expected_key)
    signer = Ed25519ManifestSigner(record.key_id, wrong_key)
    policy = ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", "a" * 64)
    args = argparse.Namespace(
        ack_read_only_production=True,
        writer_code_identity="synthetic-build-identity",
        signer_trusted_public_key=[],
        secret_provider=None,
    )
    monkeypatch.setattr(module, "parse_args", lambda: args)
    side_effects = []

    def forbidden(label):
        def fail(*_args, **_kwargs):
            side_effects.append(label)
            raise AssertionError(f"{label} side effect must not be reached")
        return fail

    monkeypatch.setattr(module, "asyncio", SimpleNamespace(run=forbidden("asyncio.run")))
    monkeypatch.setattr(module, "create_secret_provider", forbidden("credentials"))
    monkeypatch.setattr(module, "HttpxRestTransport", forbidden("HTTP transport"))
    monkeypatch.setattr(module.SQLiteStore, "open", forbidden("SQLite creation"))

    if failure == "provider-approval":
        def reject_provider(**_kwargs):
            raise ProviderTrustError("Provider approval failed")
    else:
        def reject_provider(**kwargs):
            verify_signer_challenge(signer, approved_keys=kwargs["approved_keys"])

    monkeypatch.setattr(module, "load_trusted_manifest_signer", reject_provider)
    with pytest.raises(SystemExit, match="Writer signer trust validation failed"):
        module.main(
            approved_provider_distribution=policy,
            approved_signer_keys={record.key_id: record},
        )
    assert side_effects == []

def test_installed_digest_uses_discovered_entry_point_target(tmp_path):
    import ai_kiwoom_gateway.capture.provider_trust as trust

    module_bytes = b"approved provider implementation"
    dist = _Distribution(tmp_path, module_bytes)
    entry = dist.entry_points[0]
    (tmp_path / "attacker_payload").mkdir()
    (tmp_path / "attacker_payload" / "__init__.py").write_bytes(b"attacker code")
    policy = ApprovedProviderDistribution(
        "trusted-signer-provider", "1.2.3", _digest(module_bytes)
    )

    assert trust.installed_provider_module_sha256(dist, entry_point=entry) == _digest(module_bytes)

    mismatched = SimpleNamespace(
        group=trust.MANIFEST_SIGNER_PROVIDER_ENTRY_POINT,
        name="signer",
        value="attacker_payload:factory",
    )
    with pytest.raises(ProviderTrustError, match="not approved"):
        trust.verify_provider_distribution(
            policy, distribution=dist, entry_point=mismatched
        )



def test_preflight_hashes_the_global_entry_point_target_before_load(monkeypatch, tmp_path):
    import ai_kiwoom_gateway.capture.provider_trust as trust

    root = tmp_path / "provider"
    root.mkdir()
    dist = _Distribution(
        root,
        b"approved package bytes",
        module_name="unapproved_payload",
    )
    owner = dist
    discovered = SimpleNamespace(
        group=trust.MANIFEST_SIGNER_PROVIDER_ENTRY_POINT,
        name="signer",
        value="unapproved_payload:factory",
        dist=owner,
        load=lambda: pytest.fail("entry point must not load before target check"),
    )
    monkeypatch.setattr(trust.metadata, "entry_points", lambda **_kwargs: [discovered])
    monkeypatch.setattr(trust.metadata, "distribution", lambda _name: dist)
    policy = ApprovedProviderDistribution(
        "trusted-signer-provider",
        "1.2.3",
        _digest(b"approved package bytes"),
    )
    with pytest.raises(ProviderTrustError, match="not approved"):
        trust.load_trusted_manifest_signer(
            approved_provider=policy,
            approved_keys={"synthetic": object()},
        )


def test_owner_and_resolved_distribution_with_same_name_version_but_different_path_fail(
    monkeypatch, tmp_path
):
    import ai_kiwoom_gateway.capture.provider_trust as trust

    first_root = tmp_path / "first"
    second_root = tmp_path / "second"
    first_root.mkdir()
    second_root.mkdir()
    owner = _Distribution(first_root, b"approved package bytes")
    shadow = _Distribution(second_root, b"approved package bytes")
    discovered = owner.entry_points[0]
    discovered.dist = owner
    monkeypatch.setattr(trust.metadata, "entry_points", lambda **_kwargs: [discovered])
    monkeypatch.setattr(trust.metadata, "distribution", lambda _name: shadow)

    policy = ApprovedProviderDistribution(
        "trusted-signer-provider",
        "1.2.3",
        _digest(b"approved package bytes"),
    )
    with pytest.raises(ProviderTrustError, match="resolved approved installation"):
        trust.load_trusted_manifest_signer(
            approved_provider=policy,
            approved_keys={"synthetic": object()},
        )


def test_duplicate_same_name_version_installation_is_rejected(monkeypatch, tmp_path):
    import ai_kiwoom_gateway.capture.provider_trust as trust

    first_root = tmp_path / "first"
    second_root = tmp_path / "second"
    first_root.mkdir()
    second_root.mkdir()
    first = _Distribution(first_root, b"approved provider implementation")
    second = _Distribution(second_root, b"shadowed provider implementation")
    entry = first.entry_points[0]
    entry.dist = first
    monkeypatch.setattr(
        trust.metadata,
        "entry_points",
        lambda **_kwargs: [entry],
    )
    monkeypatch.setattr(
        trust.metadata,
        "distribution",
        lambda _name: second,
    )
    policy = ApprovedProviderDistribution(
        "trusted-signer-provider",
        "1.2.3",
        _digest(b"approved provider implementation"),
    )

    with pytest.raises(ProviderTrustError, match="resolved approved installation"):
        trust.load_trusted_manifest_signer(
            approved_provider=policy,
            approved_keys={"unused": object()},
        )


def test_discovered_entry_point_target_is_digest_checked_before_load(monkeypatch, tmp_path):
    import ai_kiwoom_gateway.capture.provider_trust as trust

    root = tmp_path / "provider"
    root.mkdir()
    dist = _Distribution(root, b"approved provider implementation")
    approved_entry = dist.entry_points[0]
    discovered = SimpleNamespace(
        group=trust.MANIFEST_SIGNER_PROVIDER_ENTRY_POINT,
        name="signer",
        value="different_module:factory",
        dist=dist,
        load=lambda: pytest.fail("unapproved Entry Point must not be loaded"),
    )
    # The owning distribution's entry-point inventory says a different target.
    # Even when its distribution name/version match, this must fail pre-load.
    monkeypatch.setattr(
        trust.metadata,
        "entry_points",
        lambda **_kwargs: [discovered],
    )
    monkeypatch.setattr(
        trust.metadata,
        "distribution",
        lambda _name: dist,
    )
    policy = ApprovedProviderDistribution(
        "trusted-signer-provider",
        "1.2.3",
        _digest(b"approved provider implementation"),
    )

    with pytest.raises(ProviderTrustError, match="not approved|metadata changed"):
        trust.load_trusted_manifest_signer(
            approved_provider=policy,
            approved_keys={"unused": object()},
        )


def test_missing_distribution_installation_location_fails_closed():
    import ai_kiwoom_gateway.capture.provider_trust as trust

    dist = SimpleNamespace(metadata={"Name": "trusted-signer-provider"}, version="1.2.3")
    with pytest.raises(ProviderTrustError, match="installation identity"):
        trust._distribution_identity(dist)

