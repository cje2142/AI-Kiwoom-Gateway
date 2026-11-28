# N2-E synthetic Installer tests

These tests use a temporary synthetic wheel-shaped ZIP, exact-byte SHA-256,
in-memory Ed25519 signing/verification, and the fail-closed pre-install stop
boundary. They do not install packages or load Providers.

Run from the repository root:

    py -3.12 -m unittest discover -s 08_Tests/unit/n2e_synthetic_installer -v

The test runner imports cryptography, an existing declared project dependency.
It does not install or update dependencies.
