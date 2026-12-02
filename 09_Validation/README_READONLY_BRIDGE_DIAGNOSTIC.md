# Read-only Bridge Diagnostic

## Purpose
Inspect the existing Consumer/Adapter without starting, stopping, attaching to, replaying, or polling an existing Bridge. This utility does not expose private Bridge counters that the running Consumer API does not publish.

## Run from a separate worktree
Default execution is offline/source-only and runs synthetic 0B/0D fixtures:

\`\`\`powershell
python .\09_Validation\tools\diagnose_stock_bridge_readonly.py
\`\`\`

For bounded live observation, explicitly add \`-LiveReadOnly\`:

\`\`\`powershell
python .\09_Validation\tools\diagnose_stock_bridge_readonly.py --live-read-only
\`\`\`

The live mode:
- uses GET only against localhost Adapter/Consumer endpoints and requires a separate operator-approved observation window;
- makes a bounded sequence of one request per endpoint (no retry loop);
- reads at most 200 Adapter events;
- emits allow-listed health, stock status, quality fields, FID identifiers/counts and normalization metadata, never raw FID values;
- redacts process IDs, command lines and executable paths from the saved report;
- labels source-to-receive latency as a diagnostic estimate only, not authoritative Provider Source-Time or freshness acceptance;
- reports source hashes as checked-out-source identity only, not proof of the running process's imported source or equivalence to Main;
- does not write production payloads or access DB/SQLite/WAL/SHM;
- reports private Bridge counters as `UNAVAILABLE`;
- requires the Adapter `/stocks/realtime/status` response to contain `latest_sequence`; otherwise the event window is reported unavailable rather than inferred from another response shape.

## Safety
Never use this utility to create a second Bridge, call \`poll_once()\`, \`initialize_cursor()\`, \`run()\`, or replay events. Do not restart or terminate Gateway processes. Do not use credentials, REST/provider calls, TR requests, or orders. Keep source verification as \`PENDING_DIRECT_RUNTIME\`.

## Evidence limits
A sampled Adapter event normalized offline proves only that sampled event's structural/quality evaluation. It does not prove the running Consumer's private cursor, ingestion counters, blocked state, or uninterrupted delivery. Correlate only bounded samples with Consumer sequence/received_at observations and state all sampling limits.
