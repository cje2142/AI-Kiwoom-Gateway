# N2-E-5 — Writer–Consumer canonical DB path contract

Date: 2026-11-11 (KST)
Status: CONTRACT DEFINED — IMPLEMENTATION / TEST NOT YET PROVEN

## Purpose

Define one deterministic, repository-relative path contract for the existing REST Raw Writer and the existing read-only Consumer poller. This document does not enable Market Capture and does not authorize DB access, creation, capture, REST requests, or service startup.

## Canonical path

The only approved relative path for this integration is:

`runtime_data/market_capture/market_raw.sqlite3`

Both sides must resolve this exact relative path against the same repository root.

## Required behavior

1. Ops config remains fail-closed by default:
   - `consumer.market_capture.enabled=false`
   - `database_relative_path=""`
   - `max_age_sec=null`
   - `start_after_sequence=null`
   - `poll_sec=1.0`
2. When a separately authorized Writer invocation is eventually performed, it must receive an explicit `--db` value equal to the canonical relative path. It must not rely on the timestamped default path.
3. Writer path resolution must be explicit and repository-root anchored; current-working-directory dependence is not acceptable.
4. Consumer continues to receive the configured relative path, resolve it from the same repository root, and pass the resolved path to `--market-capture-db`.
5. Both path resolvers must normalize separators and produce the same canonical full path for the same repository root. The comparison must be lexical/static and must not open, create, stat, or otherwise access the database target.
6. Any missing, rooted, empty, traversal, or non-canonical path must fail closed. No fallback to a generated per-run DB is permitted for this integration.
7. This contract does not alter the independent bounded Production validation workflow; that workflow's explicit production acknowledgement and write behavior remain separate and must not be used for offline path validation.

## Offline acceptance criteria (no DB / no runtime)

- A focused test supplies a synthetic repository root and the approved relative path to both path-resolution functions.
- The test asserts byte-for-byte equality of the resulting normalized full paths.
- The test asserts the Writer's integration argument is explicit and does not fall back to its timestamped default.
- The test asserts Ops defaults remain disabled and blank.
- The test rejects rooted paths, parent traversal, empty paths, and paths outside the repository root.
- The test must not call `Path.is_file()`, `exists()`, `stat()`, SQLite APIs, network APIs, or process APIs.
- Tests run only in SafeOffline mode on an isolated non-main branch; preserve all existing local work and untracked evidence.

## Current evidence and limitation

The current Main REST capture script accepts independent `--db` and defaults to a timestamped `runtime_data/validation/market_snapshot_production_<timestamp>/raw.sqlite3` path. The Consumer launcher resolves `consumer.market_capture.database_relative_path` from repository root and passes the resolved path to `--market-capture-db`. No shared path-binding mechanism is currently proven.

Therefore this contract definition completes N2-E-5's design output only. It does not prove implementation parity or physical Writer–Consumer identity. N2-E remains BLOCKED until the implementation and offline acceptance test pass, followed by separately authorized operational evidence if that is ever permitted.

## Safety boundary

No DB is to be opened, created, inspected, migrated, or written as part of this contract or its offline tests. Do not start Adapter/Consumer, request login, invoke REST/OAuth/capture, access local ports, use GitHub Actions, edit Main, or merge PRs.
