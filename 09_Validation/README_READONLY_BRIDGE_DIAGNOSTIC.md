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
- uses GET only against localhost Adapter/Consumer endpoints;
- makes no more than one request per endpoint (no retry loop);
- reads at most 200 Adapter events;
- emits FID names/counts and normalization/quality metadata, never raw FID values;
- does not write production payloads or access DB/SQLite/WAL/SHM;
- reports private Bridge counters as \`UNAVAILABLE\`.

## Safety
Never use this utility to create a second Bridge, call \`poll_once()\`, \`initialize_cursor()\`, \`run()\`, or replay events. Do not restart or terminate Gateway processes. Do not use credentials, REST/provider calls, TR requests, or orders. Keep source verification as \`PENDING_DIRECT_RUNTIME\`.

## Evidence limits
A sampled Adapter event normalized offline proves only that sampled event's structural/quality evaluation. It does not prove the running Consumer's private cursor, ingestion counters, blocked state, or uninterrupted delivery. Correlate only bounded samples with Consumer sequence/received_at observations and state all sampling limits.
