# P0 Source-Time A+B Collector

## Purpose
Read-only collection of raw stock realtime events from the already-running local Adapter. It retains only FID 20/21 plus event identity and `ReceivedAt` for offline analysis.

## Safety boundary
- GET only: `/stocks/realtime/status` and `/stocks/realtime/events`.
- No Gateway start/stop/restart, config edits, Consumer control, TR, REST/OAuth/provider call, credential access, order, production write, or operational database access.
- Output directory must be outside Gateway operational/runtime paths.
- Starts at the current `latest_sequence`; it does not backfill history already dropped from the 4096-event ring buffer.
- Overflow, sequence gaps, and HTTP errors are logged. An interval containing any of these is not complete evidence.

## PowerShell usage
```powershell
$Repo = 'D:\chatgpr\AI-Kiwoom-Gateway'
$Out = 'D:\chatgpr\P0-Source-Time-Validation\20261125-session-01'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
py -3.12 "$Repo\09_Validation\p0_source_time\collect_adapter_events.py" `
  --base-url "http://127.0.0.1:18765" `
  --out-dir $Out `
  --duration-sec 300 `
  --poll-sec 1 `
  --page-size 500
```

Run only while the Adapter is already running and stock realtime registration is already active. The collector does not start or register anything.

## Outputs
- `events_source_time.jsonl`: bounded event fields, FID 20/21 only.
- `poll_log.jsonl`: polling checkpoints, gaps, overflow state and HTTP errors.
- `collector_summary.json`: run counters and sequence boundaries.

## Interpretation
- Current Adapter source records `ReceivedAt` after FID extraction.
- FID 20/21 are HHMMSS second-resolution values; they do not independently carry a date.
- Compare FID value to the Seoul-local second of `ReceivedAt`. Do not claim millisecond Provider latency from a second-resolution FID.
- Sequence continuity indicates continuity of the Adapter event sequence observed by the collector; it does not prove no upstream Provider/network loss.
- `VERIFIED_DIRECT_FID_REGISTRY` is a static FID registry label, not runtime Source-Time proof.
- Do not change `PENDING_DIRECT_RUNTIME`, quality rules, normalization rules, or execution policy based on this collector.

## Validation
Compile-check before the first collection. Begin with a short 30–60 second test and inspect its poll log. Only then run a longer session.