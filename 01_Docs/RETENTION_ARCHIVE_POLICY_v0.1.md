# Retention Apply + Validation Archive Policy v0.1

Date: 2026-09-30
Status: POLICY READY / PRODUCTION APPLY OFF / ARCHIVE INVENTORY ONLY

## Purpose

Separate two different lifecycle concerns:

1. short-lived runtime cleanup
2. long-lived validation evidence preservation

These must never share the same automatic deletion rule.

## Runtime retention

Seven-day cleanup scope remains allowlist-based:

- runtime_data/raw
- runtime_data/ops
- runtime_data/shadow_*

Protected from the seven-day rule:

- runtime_data/validation
- runtime_data/ops/pids
- runtime_data/ops/state
- unknown future top-level roots

Production retention Apply remains disabled by default.## Retention Apply approval gate

Before Production Apply can ever be enabled, all of the following are required:

1. explicit operator approval
2. Gateway overall=STOPPED
3. current dry-run reviewed
4. security audit PASS
5. validation target count=0
6. unknown-root target count=0
7. eligible candidate count known before deletion
8. removed count must exactly match approved eligible count

Fail closed if any condition is not met.

Enabling Apply must be a separate explicit configuration change.
This policy does not enable it.

## Validation evidence lifecycle

runtime_data/validation contains Production evidence used for DIRECT_RUNTIME
promotion, replay and audit.

Policy:

- automatic deletion: prohibited
- archive mode: INVENTORY_ONLY
- archive transport: not configured
- archive destination: not configured
- source deletion after archive: prohibitedA future archive operation must require:

- explicit operator approval
- SHA256 manifest
- destination verification
- source preservation until verification completes
- independent security review for any transport

Archive success must never be inferred from file copy initiation alone.

## Inventory

Use:

10_Ops/scripts/inventory_validation_evidence.ps1

The inventory records:

- relative path
- size
- last-write UTC
- SHA256

It does not:

- move files
- delete files
- compress files
- upload files
- configure a destination
- configure a transport

Optional manifests are written only under gitignored runtime_data/ops/archive_inventory.

## Current decision

Keep Production Apply OFF.

Keep Validation Evidence in place.

Use inventory/checksum manifests to establish an archival baseline before any
future destination is selected.
