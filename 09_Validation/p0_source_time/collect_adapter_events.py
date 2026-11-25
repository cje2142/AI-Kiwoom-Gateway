#!/usr/bin/env python3
"""Read-only bounded collector for Adapter stock realtime GET events."""
from __future__ import annotations
import argparse, json, sys, time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

def get_json(url: str, timeout: float) -> dict[str, Any]:
    req = Request(url, headers={"Accept": "application/json"}, method="GET")
    with urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"GET returned HTTP {response.status}: {url}")
        value = json.loads(response.read().decode("utf-8"))
    if not isinstance(value, dict):
        raise RuntimeError("Expected a JSON object")
    return value

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()

def append_jsonl(path: Path, value: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")

def safe_event(event: dict[str, Any]) -> dict[str, Any]:
    fields = event.get("Fields")
    if not isinstance(fields, dict): fields = {}
    selected = {str(k): str(fields[k]) for k in ("20", "21") if k in fields}
    return {"AdapterSequence": event.get("AdapterSequence"), "Symbol": event.get("Symbol"),
            "EventType": event.get("EventType"), "RealType": event.get("RealType"),
            "ReceivedAt": event.get("ReceivedAt"), "Fields": selected,
            "SourceVerification": event.get("SourceVerification"),
            "ExecutionEnabled": event.get("ExecutionEnabled")}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:18765")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--duration-sec", type=int, default=300)
    parser.add_argument("--poll-sec", type=float, default=1.0)
    parser.add_argument("--page-size", type=int, default=500)
    parser.add_argument("--timeout-sec", type=float, default=5.0)
    parser.add_argument("--max-polls", type=int, default=0)
    args = parser.parse_args()
    if args.duration_sec < 1 or args.poll_sec < 0.2: parser.error("duration-sec >=1 and poll-sec >=0.2 required")
    if not 1 <= args.page_size <= 1000: parser.error("page-size must be 1..1000")
    base = args.base_url.rstrip("/")
    out = Path(args.out_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    events_file, polls_file = out / "events_source_time.jsonl", out / "poll_log.jsonl"
    summary_file = out / "collector_summary.json"
    initial = get_json(base + "/stocks/realtime/status", args.timeout_sec)
    cursor = int(initial.get("latest_sequence") or 0)
    start_cursor, started, deadline = cursor, utc_now(), time.monotonic() + args.duration_sec
    stats = {"started_at_utc": started, "base_url": base, "start_sequence_checkpoint": cursor,
             "initial_status": {k: initial.get(k) for k in ("registered","symbols","event_count","latest_sequence","dropped_through_sequence","execution_enabled")},
             "duration_sec": args.duration_sec, "poll_interval_sec": args.poll_sec, "page_size": args.page_size,
             "events_written": 0, "polls": 0, "gaps": 0, "overflow_polls": 0, "http_errors": 0,
             "incomplete": False}
    append_jsonl(polls_file, {"kind":"start_checkpoint","poll_time_utc":started,"after_sequence":cursor,"status":stats["initial_status"]})
    while time.monotonic() < deadline and (not args.max_polls or stats["polls"] < args.max_polls):
        poll_at, before, added, overflow, error = utc_now(), cursor, 0, False, None
        try:
            while True:
                query = urlencode({"after_sequence":cursor,"limit":args.page_size})
                page = get_json(base + "/stocks/realtime/events?" + query, args.timeout_sec)
                overflow = overflow or bool(page.get("overflow_detected"))
                batch = page.get("events") or []
                if not isinstance(batch, list): raise RuntimeError("events is not a list")
                if not batch: break
                advanced = False
                for item in batch:
                    if not isinstance(item, dict) or not isinstance(item.get("AdapterSequence"), int): continue
                    seq = item["AdapterSequence"]
                    if seq <= cursor: continue
                    if seq > cursor + 1:
                        gap = {"kind":"sequence_gap","poll_time_utc":poll_at,
                               "expected_sequence":cursor+1,"observed_sequence":seq,
                               "cursor_before_gap":cursor,"cursor_before_poll":before}
                        stats["gaps"] += 1
                        append_jsonl(polls_file, gap)
                        # Fail closed: do not silently bridge a missing sequence.
                        stats["incomplete"] = True
                    append_jsonl(events_file, safe_event(item))
                    cursor, added, advanced = seq, added + 1, True
                    stats["events_written"] += 1
                if not advanced or len(batch) < args.page_size: break
            if overflow:
                stats["overflow_polls"] += 1
                stats["incomplete"] = True
        except (URLError, TimeoutError, ValueError, RuntimeError, OSError) as exc:
            error = type(exc).__name__ + ": " + str(exc)
            stats["http_errors"] += 1
            stats["incomplete"] = True
        try:
            current = get_json(base + "/stocks/realtime/status", args.timeout_sec)
        except Exception as exc:
            current = None
            error = error or ("status: " + type(exc).__name__ + ": " + str(exc))
            stats["http_errors"] += 1
            stats["incomplete"] = True
        append_jsonl(polls_file, {"kind":"poll","poll_time_utc":poll_at,"after_sequence_before_poll":before,
            "last_sequence_after_poll":cursor,"returned_new_events":added,"overflow_detected":overflow,
            "status_latest_sequence":current.get("latest_sequence") if current else None,
            "status_dropped_through_sequence":current.get("dropped_through_sequence") if current else None,
            "error":error})
        stats["polls"] += 1
        if time.monotonic() < deadline: time.sleep(args.poll_sec)
    stats.update({"ended_at_utc":utc_now(),"end_sequence":cursor,
        "duration_observed_sec":round(args.duration_sec-max(0.0,deadline-time.monotonic()),3),
        "files":{"events":str(events_file),"poll_log":str(polls_file)}})
    summary_file.write_text(json.dumps(stats,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(stats,ensure_ascii=False,indent=2))
    print("Events:",events_file,"\nPoll log:",polls_file,"\nSummary:",summary_file)
    return 0 if stats["http_errors"] == 0 and not stats["incomplete"] else 2

if __name__ == "__main__":
    try: raise SystemExit(main())
    except KeyboardInterrupt:
        print("Interrupted; partial validation files retained.",file=sys.stderr)
        raise SystemExit(130)