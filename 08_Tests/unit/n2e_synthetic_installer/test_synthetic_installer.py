from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from synthetic_installer import (
    SyntheticInstallerError,
    create_synthetic_wheel,
    run_synthetic_demo,
    verify_pre_install,
)


class SyntheticInstallerTests(unittest.TestCase):
    def test_demo_stops_at_verified_pre_install(self):
        result = run_synthetic_demo()
        self.assertEqual(result.status, "VERIFIED_PRE_INSTALL")
        self.assertEqual(len(result.artifact_sha256), 64)
        self.assertEqual(len(result.evidence_sha256), 64)

    def test_unchanged_fixture_passes_exact_byte_hash_and_signature(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            artifact = Path(temp_dir) / "fixture.whl"
            create_synthetic_wheel(artifact)
            result = verify_pre_install(
                artifact, private_key=Ed25519PrivateKey.generate()
            )
            self.assertEqual(result.status, "VERIFIED_PRE_INSTALL")

    def test_missing_artifact_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaises(SyntheticInstallerError):
                verify_pre_install(
                    Path(temp_dir) / "missing.whl",
                    private_key=Ed25519PrivateKey.generate(),
                )

    def test_result_is_identified_as_pre_install_only(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            artifact = Path(temp_dir) / "fixture.whl"
            create_synthetic_wheel(artifact)
            result = verify_pre_install(
                artifact, private_key=Ed25519PrivateKey.generate()
            )
            self.assertEqual(result.status, "VERIFIED_PRE_INSTALL")
            self.assertTrue(result.verification_id)


if __name__ == "__main__":
    unittest.main()
