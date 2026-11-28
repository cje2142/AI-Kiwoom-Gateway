# N2-E Windows-local synthetic Installer prototype

Status: TEST-ONLY PROTOTYPE — NOT AN INSTALLER FOR REAL DEPLOYMENTS.

This prototype exercises only a synthetic pre-install evidence boundary on a
developer-controlled Windows workstation, using a temporary wheel-shaped ZIP
fixture and an ephemeral in-memory Ed25519 test key.

It creates the fixture, hashes its exact bytes, signs and verifies a canonical
evidence payload, re-hashes the staged file immediately before stopping at
VERIFIED_PRE_INSTALL.

It does not run pip, install a package, load a Provider Entry Point, call a
factory, access a package index/network, read credentials or key stores, persist
private keys, issue production Receipts, connect to a receipt store, or touch
Gateway/Consumer processes, operational databases, WAL/SHM, or runtime_data.

The fixture metadata and source label are synthetic. They are not production
policy or deployment choices.

Run from the repository root in PowerShell:

    py -3.12 10_Ops/n2e_synthetic_installer/synthetic_installer.py
    py -3.12 -m unittest discover -s 08_Tests/unit/n2e_synthetic_installer -v

The CLI uses the standard library plus the already-declared cryptography
dependency; it does not install or update any dependency. A pass proves only
this synthetic pre-install check. It is not proof of release provenance,
actual installation, production key custody, immutable receipt publication,
or operational acceptance.
