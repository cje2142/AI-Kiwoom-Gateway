# Ops Retention Approval + Validation Archive Policy — READY

Date: 2026-09-30
Status: POLICY READY / APPLY OFF / ARCHIVE INVENTORY ONLY

## Added

- 01_Docs/RETENTION_ARCHIVE_POLICY_v0.1.md
- 10_Ops/config/retention_archive_policy_v0.1.json
- 10_Ops/scripts/inventory_validation_evidence.ps1
- 08_Tests/unit/ops/test_retention_archive_policy.py

## Current policy

Retention:

- 7 days
- Production Apply=false
- explicit operator approval required before enable
- Gateway STOPPED required
- dry-run review required
- security audit PASS required
- validation targets must remain zero
- unknown-root targets must remain zero

Validation Evidence:

- automatic deletion prohibited
- archive mode INVENTORY_ONLY
- archive transport not configured
- archive destination not configured
- source delete-after-archive=false
- SHA256 manifest required for any future archive
- source preserved until destination verification

## Runtime validation

The inventory tool is non-destructive.

It reads runtime_data/validation and computes:

- relative paths
- sizes
- last-write timestamps
- SHA256 checksums

Observed authoritative inventory:

- file_count: 35
- total_bytes: 3,148,976
- checksum_algorithm: SHA256
- automatic_deletion_allowed=false
- archive_transport_configured=false
- archive_destination_configured=false
- source_delete_after_archive=false
- production_data_modified=false

Optional manifest output was successfully written under gitignored runtime_data/ops/archive_inventory.

A Windows PowerShell compatibility defect in Path.GetRelativePath was discovered during runtime validation and replaced with a fail-closed root-relative path calculation. Runtime inventory and persisted manifest then both returned exit 0.

## Regression

Focused retention/archive tests: 12 PASS

Full Gateway regression: 268 PASS

Known warning: one Starlette/httpx deprecation warning

git diff check: PASS

## Decision

This step closes the retention approval-policy gap without enabling deletion.

A real archive destination remains a separate future decision.
