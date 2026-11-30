#!/usr/bin/env python3
"""Bounded, read-only diagnostics for an existing Kiwoom Consumer/Adapter.

Default mode is offline/source-only. Live mode uses GET requests only and never
creates a ConsumerRuntime or Bridge, polls/replays events, or persists raw FIDs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MAX_EVENTS = 200
MAX_RESPONSE_BYTES = 2_000_000
TIMEOUT_SECONDS = 3.0
SYMBOLS = ("005930", "000660")
SOURCE_PATHS = (
    "04_Core/src/ai_kiwoom_gateway/consumer/openapi_stock_bridge.py",
    "04_Core/src/ai_kiwoom_gateway/consumer/runtime.py",
    "04_Core/src/ai_kiwoom_gateway/consumer/app.py",
    "04_Core/src/ai_kiwoom_gateway/normalizer/realtime_0b.py",
    "04_Core/src/ai_kiwoom_gateway/normalizer/realtime_0d.py",
    "04_Core/src/ai_kiwoom_gateway/quality/realtime_0b.py",
    "04_Core/src/ai_kiwoom_gateway/quality/realtime_0d.py",
    "04_Core/src/ai_kiwoom_gateway/quality/realtime_common.py",
    "09_Validation/tools/run_consumer_api.py",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def git_value(*args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), *args],
            capture_output=True, text=True, timeout=5, check=True,
        )
        return result.stdout.strip()
    except Exception:
        return None


def source_report() -> dict[str, Any]:
    paths: dict[str, Any] = {}
    for relative in SOURCE_PATHS:
        path = ROOT / relative
        if not path.is_file():
            paths[relative] = {"status": "MISSING"}
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        paths[relative] = {"status": "PRESENT", "sha256": digest}
    return {
        "head": git_value("rev-parse", "HEAD") or "UNAVAILABLE",
        "branch": git_value("branch", "--show-current") or "UNAVAILABLE",
        "worktree_dirty": bool(git_value("status", "--porcelain")),
        # These values describe only this checkout. They do not prove that
        # the running Consumer imports this revision or that it equals Main.
        "source_identity_scope": "CHECKED_OUT_SOURCE_ONLY",
        "main_comparison": "NOT_PERFORMED",
        "running_process_source_identity": "NOT_PROVEN",
        "files": paths,
    }


def parse_iso(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return None


def safe_json_get(url: str) -> tuple[dict[str, Any] | None, str]:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "gateway-readonly-diagnostic/1.0"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                return None, "RESPONSE_TOO_LARGE"
            parsed = json.loads(body.decode("utf-8"))
            if not isinstance(parsed, dict):
                return None, "INVALID_JSON_SHAPE"
            return parsed, "OK"
    except urllib.error.HTTPError as exc:
        return None, f"HTTP_{exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError):
        return None, "UNAVAILABLE"
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "INVALID_JSON"


def process_role_for_row(item: dict[str, Any]) -> str | None:
    """Classify only the expected executable/runner pair; ignore shell wrappers."""
    name = str(item.get("Name") or "").lower()
    line = str(item.get("CommandLine") or "").lower()
    if name in ("python.exe", "pythonw.exe") and "run_consumer_api.py" in line:
        return "CONSUMER"
    if name in (
        "ai.kiwoom.openapi.windowsadapter",
        "ai.kiwoom.openapi.windowsadapter.exe",
    ):
        return "ADAPTER"
    return None


def summarize_processes() -> dict[str, Any]:
    if os.name != "nt":
        return {"status": "UNAVAILABLE", "reason": "WINDOWS_ONLY"}
    try:
        import subprocess as sp
        command = (
            "Get-CimInstance Win32_Process | "
            "Where-Object { "
            "(($_.Name -in @('python.exe','pythonw.exe')) -and "
            "$_.CommandLine -like '*run_consumer_api.py*') -or "
            "($_.Name -like 'AI.Kiwoom.OpenApi.WindowsAdapter*') "
            "} | "
            "Select-Object Name,CommandLine | "
            "ConvertTo-Json -Depth 3 -Compress"
        )
        completed = sp.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, timeout=8, check=True,
        )
        data = json.loads(completed.stdout) if completed.stdout.strip() else []
        if isinstance(data, dict):
            data = [data]
        safe = []
        for item in data:
            role = process_role_for_row(item) if isinstance(item, dict) else None
            if role is None:
                continue
            # Never emit process IDs, executable paths, or command-line args.
            safe.append({
                "process_role": role,
                "runner_path_present": role == "CONSUMER",
                "adapter_process": role == "ADAPTER",
                "process_identity_redacted": True,
            })
        return {
            "status": "CONFIRMED" if safe else "NOT_FOUND",
            "processes": safe,
            "consumer_process_count": sum(x["process_role"] == "CONSUMER" for x in safe),
            "adapter_process_count": sum(x["process_role"] == "ADAPTER" for x in safe),
        }
    except Exception as exc:
        return {"status": "UNAVAILABLE", "reason": type(exc).__name__}

def import_project_functions() -> tuple[Any, Any, Any, Any]:
    core = ROOT / "04_Core" / "src"
    if str(core) not in sys.path:
        sys.path.insert(0, str(core))
    from ai_kiwoom_gateway.consumer.openapi_stock_bridge import normalize_stock_adapter_event
    from ai_kiwoom_gateway.normalizer.realtime_0b import normalize_0b_record
    from ai_kiwoom_gateway.normalizer.realtime_0d import normalize_0d_record
    from ai_kiwoom_gateway.quality.realtime_common import _VERIFICATION_CAP
    return normalize_stock_adapter_event, normalize_0b_record, normalize_0d_record, _VERIFICATION_CAP


def synthetic_event(event_type: str, symbol: str) -> dict[str, Any]:
    # The provider FID clock is Korean local time (UTC+09:00), matching
    # derive_source_time() and the timezone-aware ReceivedAt.
    now = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=9)))
    source_clock = now.strftime("%H%M%S")
    if event_type == "STOCK_TRADE_RAW":
        fields = {"20": source_clock, "10": "70000", "15": "10", "13": "1000"}
        real_type = "주식체결"
    else:
        fields = {"21": source_clock}
        for level in range(1, 11):
            fields[str(40 + level)] = str(70000 + level)
            fields[str(60 + level)] = "100"
            fields[str(50 + level)] = str(69999 - level)
            fields[str(70 + level)] = "120"
        real_type = "주식호가잔량"
    return {
        "EventType": event_type,
        "RealType": real_type,
        "Symbol": symbol,
        "AdapterSequence": 1,
        "ReceivedAt": now.isoformat(),
        "Fields": fields,
    }


def analyze_event(event: dict[str, Any], normalize: Any) -> dict[str, Any]:
    normalized = normalize(event, continuity_status="CONTIGUOUS")
    report = normalized.get("quality_report") or {}
    normalization = normalized.get("normalization") or {}
    payload = normalized.get("payload") or {}
    # Only emit FID identifiers and counts, never source FID values.
    levels = payload.get("levels") or []
    complete_levels = []
    for level in levels:
        if isinstance(level, dict):
            ask = level.get("ask")
            bid = level.get("bid")
            if (
                isinstance(ask, dict) and isinstance(bid, dict)
                and ask.get("price_krw") is not None
                and ask.get("quantity_share") is not None
                and bid.get("price_krw") is not None
                and bid.get("quantity_share") is not None
            ):
                complete_levels.append(level.get("level"))
    return {
        "event_type": normalized.get("event_type"),
        "symbol": normalized.get("symbol"),
        "source_time": normalized.get("source_time"),
        "received_at": normalized.get("received_at"),
        "normalization_status": normalization.get("status", "UNAVAILABLE"),
        "normalization_missing_fids": normalization.get("missing_fields", []),
        "normalization_invalid_fids": normalization.get("invalid_fields", []),
        "parsed_field_count": normalization.get("parsed_fields"),
        "complete_book_levels": complete_levels if normalized.get("event_type") == "ORDERBOOK_SNAPSHOT" else None,
        "quality": normalized.get("data_quality"),
        "gate_action": report.get("gate_action"),
        "quality_missing_fields": report.get("missing_fields", []),
        "quality_invalid_fields": report.get("invalid_fields", []),
        "anomalies": report.get("anomalies", []),
        "source_verification": report.get("source_verification"),
        "verification_cap": "PARTIAL" if report.get("source_verification") == "PENDING_DIRECT_RUNTIME" else None,
        "continuity_status": report.get("continuity_status"),
        "quality_latency_ms": report.get("delivery_latency_ms"),
        "source_to_receive_latency_is_diagnostic_only": True,
        "source_time_authoritative_provider_evidence": False,
        "raw_fid_values_emitted": False,
    }


def summarize_consumer_quality(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract the actual Consumer quality_state response shape without raw data."""
    allowed = (
        "event_type", "data_quality", "gate_action", "source_time",
        "received_at", "continuity_status", "store_sequence",
    )
    rows = payload.get("events")
    if not isinstance(rows, list):
        return {"status": "UNAVAILABLE", "reason": "QUALITY_EVENTS_NOT_FOUND", "events": []}
    events = [
        {key: row.get(key) for key in allowed if key in row}
        for row in rows[:4]
        if isinstance(row, dict)
    ]
    return {
        "asset": payload.get("asset") if payload.get("asset") == "stock" else None,
        "symbol": payload.get("symbol") if isinstance(payload.get("symbol"), str) else None,
        "events": events,
    }


def offline_check() -> dict[str, Any]:
    normalize, _, _, verification_cap = import_project_functions()
    results = []
    for symbol in SYMBOLS:
        for event_type in ("STOCK_TRADE_RAW", "STOCK_ORDERBOOK_RAW"):
            event = synthetic_event(event_type, symbol)
            results.append(analyze_event(event, normalize))
    quality_shape = summarize_consumer_quality({
        "asset": "stock",
        "symbol": "005930",
        "events": [{
            "event_type": "ORDERBOOK_SNAPSHOT",
            "data_quality": "PARTIAL",
            "gate_action": "DEGRADED",
            "source_time": "2026-11-25T16:00:00+09:00",
            "received_at": "2026-11-25T07:00:00Z",
            "continuity_status": "CONTIGUOUS",
            "store_sequence": 123,
            "raw_fid_values": {"21": "160000"},
        }],
    })
    quality_shape_pass = (
        quality_shape.get("asset") == "stock"
        and quality_shape.get("symbol") == "005930"
        and len(quality_shape.get("events", [])) == 1
        and "raw_fid_values" not in quality_shape["events"][0]
    )
    process_filter_pass = (
        process_role_for_row({"Name": "python.exe", "CommandLine": "python run_consumer_api.py"}) == "CONSUMER"
        and process_role_for_row({"Name": "AI.Kiwoom.OpenApi.WindowsAdapter.exe", "CommandLine": "adapter"}) == "ADAPTER"
        and process_role_for_row({"Name": "powershell.exe", "CommandLine": "Where-Object AI.Kiwoom.OpenApi.WindowsAdapter"}) is None
        and process_role_for_row({"Name": "python.exe", "CommandLine": "python unrelated.py"}) is None
    )
    return {
        "status": "PASS" if len(results) == 4 and all(r.get("normalization_status") == "OK" for r in results) and quality_shape_pass and process_filter_pass else "PARTIAL",
        "fixture_count": len(results),
        "quality_api_shape_check": "PASS" if quality_shape_pass else "FAIL",
        "process_filter_check": "PASS" if process_filter_pass else "FAIL",
        "quality_api_fixture_raw_fields_emitted": False,
        "results": results,
        "verification_policy_pending_cap": verification_cap.get("PENDING_DIRECT_RUNTIME"),
        "production_data_used": False,
    }


def live_check(adapter: str, consumer: str) -> dict[str, Any]:
    observed_at = utc_now()
    endpoints: dict[str, Any] = {}

    adapter_health, status = safe_json_get(adapter + "/health")
    endpoints["adapter_health"] = {
        "status": status,
        "payload": {
            key: adapter_health.get(key)
            for key in ("ok", "State", "state", "Connected", "connected", "ExecutionEnabled")
            if key in adapter_health
        } if adapter_health is not None else None,
    }
    adapter_status, status = safe_json_get(adapter + "/stocks/realtime/status")
    endpoints["adapter_stock_status"] = {
        "status": status,
        "payload": {
            key: adapter_status.get(key)
            for key in (
                "enabled", "registered", "set_real_reg_return_code", "symbols",
                "execution_enabled", "event_count", "latest_sequence",
                "dropped_through_sequence",
            )
            if key in adapter_status
        } if adapter_status is not None else None,
    }

    consumer_health, status = safe_json_get(consumer + "/health")
    endpoints["consumer_health"] = {
        "status": status,
        "payload": {
            key: consumer_health.get(key)
            for key in (
                "status", "api_version", "read_only", "execution_enabled",
                "raw_market_stream_exposed", "feature_usage_class",
            )
            if key in consumer_health
        } if consumer_health is not None else None,
    }
    quality: dict[str, Any] = {}
    for symbol in SYMBOLS:
        payload, status = safe_json_get(consumer + f"/v1/quality/stock/{symbol}")
        quality[symbol] = {
            "status": status,
            "payload": summarize_consumer_quality(payload) if payload is not None else None,
        }

    event_analysis: dict[str, Any] = {}
    if adapter_status is not None:
        # LocalStatusServer's /stocks/realtime/status contract exposes
        # latest_sequence. Do not infer the tip from alternate undocumented
        # response shapes.
        latest = adapter_status.get("latest_sequence")
        try:
            tip = int(latest)
        except (TypeError, ValueError):
            tip = None
        if tip is not None:
            start = max(0, tip - MAX_EVENTS)
            url = adapter + "/stocks/realtime/events?" + urllib.parse.urlencode({
                "after_sequence": start, "limit": MAX_EVENTS,
            })
            data, status = safe_json_get(url)
            event_analysis["bounded_event_window"] = {
                "status": status,
                "requested_after_sequence": start,
                "limit": MAX_EVENTS,
            }
            if data is not None:
                rows = data.get("events")
                if isinstance(rows, list):
                    normalize, _, _, _ = import_project_functions()
                    selected: dict[str, dict[str, Any]] = {}
                    counts = {"005930": {"0B": 0, "0D": 0}, "000660": {"0B": 0, "0D": 0}}
                    for row in rows[:MAX_EVENTS]:
                        if not isinstance(row, dict):
                            continue
                        symbol = str(row.get("Symbol", ""))
                        kind = str(row.get("EventType", ""))
                        endpoint = {"STOCK_TRADE_RAW": "0B", "STOCK_ORDERBOOK_RAW": "0D"}.get(kind)
                        if symbol not in counts or endpoint is None:
                            continue
                        counts[symbol][endpoint] += 1
                        previous = selected.get(symbol + endpoint)
                        try:
                            seq = int(row.get("AdapterSequence"))
                            previous_seq = int(previous.get("AdapterSequence")) if previous else -1
                        except (TypeError, ValueError):
                            continue
                        if seq > previous_seq:
                            selected[symbol + endpoint] = row
                    sample_reports = []
                    for key, row in selected.items():
                        try:
                            item = analyze_event(row, normalize)
                            received = parse_iso(row.get("ReceivedAt"))
                            source = parse_iso(item.get("source_time"))
                            item["adapter_sequence"] = row.get("AdapterSequence")
                            item["adapter_received_at"] = row.get("ReceivedAt")
                            item["source_to_receive_latency_ms"] = (
                                round((received - source).total_seconds() * 1000, 3)
                                if received and source else None
                            )
                            item["latency_note"] = (
                                "Adapter ReceivedAt minus normalized SourceTime; "
                                "interpret only when both timestamps share a valid session date"
                            )
                            sample_reports.append(item)
                        except Exception as exc:
                            sample_reports.append({"sample": key, "status": "FAILED", "reason": type(exc).__name__})
                    event_analysis["event_counts_by_symbol_and_type"] = counts
                    event_analysis["latest_sample_analysis"] = sample_reports
                    event_analysis["overflow_detected"] = data.get("overflow_detected")
                    event_analysis["adapter_oldest_sequence"] = data.get("oldest_sequence")
                    event_analysis["adapter_latest_sequence"] = data.get("latest_sequence")
                    event_analysis["raw_fid_values_emitted"] = False
            else:
                event_analysis["bounded_event_window"]["reason"] = status
        else:
            event_analysis["bounded_event_window"] = {"status": "UNAVAILABLE", "reason": "NO_SEQUENCE_TIP"}
    else:
        event_analysis["bounded_event_window"] = {"status": "UNAVAILABLE", "reason": "ADAPTER_STATUS_UNAVAILABLE"}

    return {
        "observed_at_utc": observed_at,
        "processes": summarize_processes(),
        "endpoints": endpoints,
        "consumer_quality": quality,
        "adapter_event_analysis": event_analysis,
        "bridge_internal_diagnostics": {
            "status": "UNAVAILABLE",
            "reason": "CURRENT_CONSUMER_GET_API_DOES_NOT_EXPOSE_RUNNING_STOCK_BRIDGE_DIAGNOSTICS",
            "fields": ["cursor", "ingested", "rejected", "errors", "malformed", "blocked_event", "blocked_sequence", "last_poll_at"],
        },
        "read_only_get_only": True,
        "production_payload_persisted": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-read-only", action="store_true", help="Enable bounded GET-only reads against existing localhost endpoints.")
    parser.add_argument("--adapter-url", default="http://127.0.0.1:18765")
    parser.add_argument("--consumer-url", default="http://127.0.0.1:18766")
    args = parser.parse_args()

    report: dict[str, Any] = {
        "schema": "gateway-bridge-diagnostic-0.1",
        "generated_at_utc": utc_now(),
        "repository_root": str(ROOT),
        "source": source_report(),
        "offline_synthetic_check": offline_check(),
    }
    if args.live_read_only:
        for value, name in ((args.adapter_url, "adapter"), (args.consumer_url, "consumer")):
            if not value.startswith("http://127.0.0.1:") and not value.startswith("http://localhost:"):
                parser.error(f"{name} URL must be localhost HTTP")
        report["live_read_only"] = live_check(args.adapter_url.rstrip("/"), args.consumer_url.rstrip("/"))
    else:
        report["live_read_only"] = {"status": "NOT_RUN", "reason": "EXPLICIT_FLAG_REQUIRED"}

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["offline_synthetic_check"]["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
) -and "
            "$_.CommandLine -match 'run_consumer_api\\.py') -or "
            "($_.Name -match '^AI\\.Kiwoom\\.OpenApi\\.WindowsAdapter(\\.exe)?

def import_project_functions() -> tuple[Any, Any, Any, Any]:
    core = ROOT / "04_Core" / "src"
    if str(core) not in sys.path:
        sys.path.insert(0, str(core))
    from ai_kiwoom_gateway.consumer.openapi_stock_bridge import normalize_stock_adapter_event
    from ai_kiwoom_gateway.normalizer.realtime_0b import normalize_0b_record
    from ai_kiwoom_gateway.normalizer.realtime_0d import normalize_0d_record
    from ai_kiwoom_gateway.quality.realtime_common import _VERIFICATION_CAP
    return normalize_stock_adapter_event, normalize_0b_record, normalize_0d_record, _VERIFICATION_CAP


def synthetic_event(event_type: str, symbol: str) -> dict[str, Any]:
    # The provider FID clock is Korean local time (UTC+09:00), matching
    # derive_source_time() and the timezone-aware ReceivedAt.
    now = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=9)))
    source_clock = now.strftime("%H%M%S")
    if event_type == "STOCK_TRADE_RAW":
        fields = {"20": source_clock, "10": "70000", "15": "10", "13": "1000"}
        real_type = "주식체결"
    else:
        fields = {"21": source_clock}
        for level in range(1, 11):
            fields[str(40 + level)] = str(70000 + level)
            fields[str(60 + level)] = "100"
            fields[str(50 + level)] = str(69999 - level)
            fields[str(70 + level)] = "120"
        real_type = "주식호가잔량"
    return {
        "EventType": event_type,
        "RealType": real_type,
        "Symbol": symbol,
        "AdapterSequence": 1,
        "ReceivedAt": now.isoformat(),
        "Fields": fields,
    }


def analyze_event(event: dict[str, Any], normalize: Any) -> dict[str, Any]:
    normalized = normalize(event, continuity_status="CONTIGUOUS")
    report = normalized.get("quality_report") or {}
    normalization = normalized.get("normalization") or {}
    payload = normalized.get("payload") or {}
    # Only emit FID identifiers and counts, never source FID values.
    levels = payload.get("levels") or []
    complete_levels = []
    for level in levels:
        if isinstance(level, dict):
            ask = level.get("ask")
            bid = level.get("bid")
            if (
                isinstance(ask, dict) and isinstance(bid, dict)
                and ask.get("price_krw") is not None
                and ask.get("quantity_share") is not None
                and bid.get("price_krw") is not None
                and bid.get("quantity_share") is not None
            ):
                complete_levels.append(level.get("level"))
    return {
        "event_type": normalized.get("event_type"),
        "symbol": normalized.get("symbol"),
        "source_time": normalized.get("source_time"),
        "received_at": normalized.get("received_at"),
        "normalization_status": normalization.get("status", "UNAVAILABLE"),
        "normalization_missing_fids": normalization.get("missing_fields", []),
        "normalization_invalid_fids": normalization.get("invalid_fields", []),
        "parsed_field_count": normalization.get("parsed_fields"),
        "complete_book_levels": complete_levels if normalized.get("event_type") == "ORDERBOOK_SNAPSHOT" else None,
        "quality": normalized.get("data_quality"),
        "gate_action": report.get("gate_action"),
        "quality_missing_fields": report.get("missing_fields", []),
        "quality_invalid_fields": report.get("invalid_fields", []),
        "anomalies": report.get("anomalies", []),
        "source_verification": report.get("source_verification"),
        "verification_cap": "PARTIAL" if report.get("source_verification") == "PENDING_DIRECT_RUNTIME" else None,
        "continuity_status": report.get("continuity_status"),
        "quality_latency_ms": report.get("delivery_latency_ms"),
        "source_to_receive_latency_is_diagnostic_only": True,
        "source_time_authoritative_provider_evidence": False,
        "raw_fid_values_emitted": False,
    }


def summarize_consumer_quality(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract the actual Consumer quality_state response shape without raw data."""
    allowed = (
        "event_type", "data_quality", "gate_action", "source_time",
        "received_at", "continuity_status", "store_sequence",
    )
    rows = payload.get("events")
    if not isinstance(rows, list):
        return {"status": "UNAVAILABLE", "reason": "QUALITY_EVENTS_NOT_FOUND", "events": []}
    events = [
        {key: row.get(key) for key in allowed if key in row}
        for row in rows[:4]
        if isinstance(row, dict)
    ]
    return {
        "asset": payload.get("asset") if payload.get("asset") == "stock" else None,
        "symbol": payload.get("symbol") if isinstance(payload.get("symbol"), str) else None,
        "events": events,
    }


def offline_check() -> dict[str, Any]:
    normalize, _, _, verification_cap = import_project_functions()
    results = []
    for symbol in SYMBOLS:
        for event_type in ("STOCK_TRADE_RAW", "STOCK_ORDERBOOK_RAW"):
            event = synthetic_event(event_type, symbol)
            results.append(analyze_event(event, normalize))
    quality_shape = summarize_consumer_quality({
        "asset": "stock",
        "symbol": "005930",
        "events": [{
            "event_type": "ORDERBOOK_SNAPSHOT",
            "data_quality": "PARTIAL",
            "gate_action": "DEGRADED",
            "source_time": "2026-11-25T16:00:00+09:00",
            "received_at": "2026-11-25T07:00:00Z",
            "continuity_status": "CONTIGUOUS",
            "store_sequence": 123,
            "raw_fid_values": {"21": "160000"},
        }],
    })
    quality_shape_pass = (
        quality_shape.get("asset") == "stock"
        and quality_shape.get("symbol") == "005930"
        and len(quality_shape.get("events", [])) == 1
        and "raw_fid_values" not in quality_shape["events"][0]
    )
    return {
        "status": "PASS" if len(results) == 4 and all(r.get("normalization_status") == "OK" for r in results) and quality_shape_pass else "PARTIAL",
        "fixture_count": len(results),
        "quality_api_shape_check": "PASS" if quality_shape_pass else "FAIL",
        "quality_api_fixture_raw_fields_emitted": False,
        "results": results,
        "verification_policy_pending_cap": verification_cap.get("PENDING_DIRECT_RUNTIME"),
        "production_data_used": False,
    }


def live_check(adapter: str, consumer: str) -> dict[str, Any]:
    observed_at = utc_now()
    endpoints: dict[str, Any] = {}

    adapter_health, status = safe_json_get(adapter + "/health")
    endpoints["adapter_health"] = {
        "status": status,
        "payload": {
            key: adapter_health.get(key)
            for key in ("ok", "State", "state", "Connected", "connected", "ExecutionEnabled")
            if key in adapter_health
        } if adapter_health is not None else None,
    }
    adapter_status, status = safe_json_get(adapter + "/stocks/realtime/status")
    endpoints["adapter_stock_status"] = {
        "status": status,
        "payload": {
            key: adapter_status.get(key)
            for key in (
                "enabled", "registered", "set_real_reg_return_code", "symbols",
                "execution_enabled", "event_count", "latest_sequence",
                "dropped_through_sequence",
            )
            if key in adapter_status
        } if adapter_status is not None else None,
    }

    consumer_health, status = safe_json_get(consumer + "/health")
    endpoints["consumer_health"] = {
        "status": status,
        "payload": {
            key: consumer_health.get(key)
            for key in (
                "status", "api_version", "read_only", "execution_enabled",
                "raw_market_stream_exposed", "feature_usage_class",
            )
            if key in consumer_health
        } if consumer_health is not None else None,
    }
    quality: dict[str, Any] = {}
    for symbol in SYMBOLS:
        payload, status = safe_json_get(consumer + f"/v1/quality/stock/{symbol}")
        quality[symbol] = {
            "status": status,
            "payload": summarize_consumer_quality(payload) if payload is not None else None,
        }

    event_analysis: dict[str, Any] = {}
    if adapter_status is not None:
        # LocalStatusServer's /stocks/realtime/status contract exposes
        # latest_sequence. Do not infer the tip from alternate undocumented
        # response shapes.
        latest = adapter_status.get("latest_sequence")
        try:
            tip = int(latest)
        except (TypeError, ValueError):
            tip = None
        if tip is not None:
            start = max(0, tip - MAX_EVENTS)
            url = adapter + "/stocks/realtime/events?" + urllib.parse.urlencode({
                "after_sequence": start, "limit": MAX_EVENTS,
            })
            data, status = safe_json_get(url)
            event_analysis["bounded_event_window"] = {
                "status": status,
                "requested_after_sequence": start,
                "limit": MAX_EVENTS,
            }
            if data is not None:
                rows = data.get("events")
                if isinstance(rows, list):
                    normalize, _, _, _ = import_project_functions()
                    selected: dict[str, dict[str, Any]] = {}
                    counts = {"005930": {"0B": 0, "0D": 0}, "000660": {"0B": 0, "0D": 0}}
                    for row in rows[:MAX_EVENTS]:
                        if not isinstance(row, dict):
                            continue
                        symbol = str(row.get("Symbol", ""))
                        kind = str(row.get("EventType", ""))
                        endpoint = {"STOCK_TRADE_RAW": "0B", "STOCK_ORDERBOOK_RAW": "0D"}.get(kind)
                        if symbol not in counts or endpoint is None:
                            continue
                        counts[symbol][endpoint] += 1
                        previous = selected.get(symbol + endpoint)
                        try:
                            seq = int(row.get("AdapterSequence"))
                            previous_seq = int(previous.get("AdapterSequence")) if previous else -1
                        except (TypeError, ValueError):
                            continue
                        if seq > previous_seq:
                            selected[symbol + endpoint] = row
                    sample_reports = []
                    for key, row in selected.items():
                        try:
                            item = analyze_event(row, normalize)
                            received = parse_iso(row.get("ReceivedAt"))
                            source = parse_iso(item.get("source_time"))
                            item["adapter_sequence"] = row.get("AdapterSequence")
                            item["adapter_received_at"] = row.get("ReceivedAt")
                            item["source_to_receive_latency_ms"] = (
                                round((received - source).total_seconds() * 1000, 3)
                                if received and source else None
                            )
                            item["latency_note"] = (
                                "Adapter ReceivedAt minus normalized SourceTime; "
                                "interpret only when both timestamps share a valid session date"
                            )
                            sample_reports.append(item)
                        except Exception as exc:
                            sample_reports.append({"sample": key, "status": "FAILED", "reason": type(exc).__name__})
                    event_analysis["event_counts_by_symbol_and_type"] = counts
                    event_analysis["latest_sample_analysis"] = sample_reports
                    event_analysis["overflow_detected"] = data.get("overflow_detected")
                    event_analysis["adapter_oldest_sequence"] = data.get("oldest_sequence")
                    event_analysis["adapter_latest_sequence"] = data.get("latest_sequence")
                    event_analysis["raw_fid_values_emitted"] = False
            else:
                event_analysis["bounded_event_window"]["reason"] = status
        else:
            event_analysis["bounded_event_window"] = {"status": "UNAVAILABLE", "reason": "NO_SEQUENCE_TIP"}
    else:
        event_analysis["bounded_event_window"] = {"status": "UNAVAILABLE", "reason": "ADAPTER_STATUS_UNAVAILABLE"}

    return {
        "observed_at_utc": observed_at,
        "processes": summarize_processes(),
        "endpoints": endpoints,
        "consumer_quality": quality,
        "adapter_event_analysis": event_analysis,
        "bridge_internal_diagnostics": {
            "status": "UNAVAILABLE",
            "reason": "CURRENT_CONSUMER_GET_API_DOES_NOT_EXPOSE_RUNNING_STOCK_BRIDGE_DIAGNOSTICS",
            "fields": ["cursor", "ingested", "rejected", "errors", "malformed", "blocked_event", "blocked_sequence", "last_poll_at"],
        },
        "read_only_get_only": True,
        "production_payload_persisted": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-read-only", action="store_true", help="Enable bounded GET-only reads against existing localhost endpoints.")
    parser.add_argument("--adapter-url", default="http://127.0.0.1:18765")
    parser.add_argument("--consumer-url", default="http://127.0.0.1:18766")
    args = parser.parse_args()

    report: dict[str, Any] = {
        "schema": "gateway-bridge-diagnostic-0.1",
        "generated_at_utc": utc_now(),
        "repository_root": str(ROOT),
        "source": source_report(),
        "offline_synthetic_check": offline_check(),
    }
    if args.live_read_only:
        for value, name in ((args.adapter_url, "adapter"), (args.consumer_url, "consumer")):
            if not value.startswith("http://127.0.0.1:") and not value.startswith("http://localhost:"):
                parser.error(f"{name} URL must be localhost HTTP")
        report["live_read_only"] = live_check(args.adapter_url.rstrip("/"), args.consumer_url.rstrip("/"))
    else:
        report["live_read_only"] = {"status": "NOT_RUN", "reason": "EXPLICIT_FLAG_REQUIRED"}

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["offline_synthetic_check"]["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
) "
            "} | "
            "Select-Object Name,CommandLine | "
            "ConvertTo-Json -Depth 3 -Compress"
        )
        completed = sp.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, timeout=8, check=True,
        )
        data = json.loads(completed.stdout) if completed.stdout.strip() else []
        if isinstance(data, dict):
            data = [data]
        safe = []
        for item in data:
            role = process_role_for_row(item) if isinstance(item, dict) else None
            if role is None:
                continue
            # Never emit process IDs, executable paths, or command-line args.
            safe.append({
                "process_role": role,
                "runner_path_present": role == "CONSUMER",
                "adapter_process": role == "ADAPTER",
                "process_identity_redacted": True,
            })
        return {
            "status": "CONFIRMED" if safe else "NOT_FOUND",
            "processes": safe,
            "consumer_process_count": sum(x["process_role"] == "CONSUMER" for x in safe),
            "adapter_process_count": sum(x["process_role"] == "ADAPTER" for x in safe),
        }
    except Exception as exc:
        return {"status": "UNAVAILABLE", "reason": type(exc).__name__}


def import_project_functions() -> tuple[Any, Any, Any, Any]:
    core = ROOT / "04_Core" / "src"
    if str(core) not in sys.path:
        sys.path.insert(0, str(core))
    from ai_kiwoom_gateway.consumer.openapi_stock_bridge import normalize_stock_adapter_event
    from ai_kiwoom_gateway.normalizer.realtime_0b import normalize_0b_record
    from ai_kiwoom_gateway.normalizer.realtime_0d import normalize_0d_record
    from ai_kiwoom_gateway.quality.realtime_common import _VERIFICATION_CAP
    return normalize_stock_adapter_event, normalize_0b_record, normalize_0d_record, _VERIFICATION_CAP


def synthetic_event(event_type: str, symbol: str) -> dict[str, Any]:
    # The provider FID clock is Korean local time (UTC+09:00), matching
    # derive_source_time() and the timezone-aware ReceivedAt.
    now = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=9)))
    source_clock = now.strftime("%H%M%S")
    if event_type == "STOCK_TRADE_RAW":
        fields = {"20": source_clock, "10": "70000", "15": "10", "13": "1000"}
        real_type = "주식체결"
    else:
        fields = {"21": source_clock}
        for level in range(1, 11):
            fields[str(40 + level)] = str(70000 + level)
            fields[str(60 + level)] = "100"
            fields[str(50 + level)] = str(69999 - level)
            fields[str(70 + level)] = "120"
        real_type = "주식호가잔량"
    return {
        "EventType": event_type,
        "RealType": real_type,
        "Symbol": symbol,
        "AdapterSequence": 1,
        "ReceivedAt": now.isoformat(),
        "Fields": fields,
    }


def analyze_event(event: dict[str, Any], normalize: Any) -> dict[str, Any]:
    normalized = normalize(event, continuity_status="CONTIGUOUS")
    report = normalized.get("quality_report") or {}
    normalization = normalized.get("normalization") or {}
    payload = normalized.get("payload") or {}
    # Only emit FID identifiers and counts, never source FID values.
    levels = payload.get("levels") or []
    complete_levels = []
    for level in levels:
        if isinstance(level, dict):
            ask = level.get("ask")
            bid = level.get("bid")
            if (
                isinstance(ask, dict) and isinstance(bid, dict)
                and ask.get("price_krw") is not None
                and ask.get("quantity_share") is not None
                and bid.get("price_krw") is not None
                and bid.get("quantity_share") is not None
            ):
                complete_levels.append(level.get("level"))
    return {
        "event_type": normalized.get("event_type"),
        "symbol": normalized.get("symbol"),
        "source_time": normalized.get("source_time"),
        "received_at": normalized.get("received_at"),
        "normalization_status": normalization.get("status", "UNAVAILABLE"),
        "normalization_missing_fids": normalization.get("missing_fields", []),
        "normalization_invalid_fids": normalization.get("invalid_fields", []),
        "parsed_field_count": normalization.get("parsed_fields"),
        "complete_book_levels": complete_levels if normalized.get("event_type") == "ORDERBOOK_SNAPSHOT" else None,
        "quality": normalized.get("data_quality"),
        "gate_action": report.get("gate_action"),
        "quality_missing_fields": report.get("missing_fields", []),
        "quality_invalid_fields": report.get("invalid_fields", []),
        "anomalies": report.get("anomalies", []),
        "source_verification": report.get("source_verification"),
        "verification_cap": "PARTIAL" if report.get("source_verification") == "PENDING_DIRECT_RUNTIME" else None,
        "continuity_status": report.get("continuity_status"),
        "quality_latency_ms": report.get("delivery_latency_ms"),
        "source_to_receive_latency_is_diagnostic_only": True,
        "source_time_authoritative_provider_evidence": False,
        "raw_fid_values_emitted": False,
    }


def summarize_consumer_quality(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract the actual Consumer quality_state response shape without raw data."""
    allowed = (
        "event_type", "data_quality", "gate_action", "source_time",
        "received_at", "continuity_status", "store_sequence",
    )
    rows = payload.get("events")
    if not isinstance(rows, list):
        return {"status": "UNAVAILABLE", "reason": "QUALITY_EVENTS_NOT_FOUND", "events": []}
    events = [
        {key: row.get(key) for key in allowed if key in row}
        for row in rows[:4]
        if isinstance(row, dict)
    ]
    return {
        "asset": payload.get("asset") if payload.get("asset") == "stock" else None,
        "symbol": payload.get("symbol") if isinstance(payload.get("symbol"), str) else None,
        "events": events,
    }


def offline_check() -> dict[str, Any]:
    normalize, _, _, verification_cap = import_project_functions()
    results = []
    for symbol in SYMBOLS:
        for event_type in ("STOCK_TRADE_RAW", "STOCK_ORDERBOOK_RAW"):
            event = synthetic_event(event_type, symbol)
            results.append(analyze_event(event, normalize))
    quality_shape = summarize_consumer_quality({
        "asset": "stock",
        "symbol": "005930",
        "events": [{
            "event_type": "ORDERBOOK_SNAPSHOT",
            "data_quality": "PARTIAL",
            "gate_action": "DEGRADED",
            "source_time": "2026-11-25T16:00:00+09:00",
            "received_at": "2026-11-25T07:00:00Z",
            "continuity_status": "CONTIGUOUS",
            "store_sequence": 123,
            "raw_fid_values": {"21": "160000"},
        }],
    })
    quality_shape_pass = (
        quality_shape.get("asset") == "stock"
        and quality_shape.get("symbol") == "005930"
        and len(quality_shape.get("events", [])) == 1
        and "raw_fid_values" not in quality_shape["events"][0]
    )
    return {
        "status": "PASS" if len(results) == 4 and all(r.get("normalization_status") == "OK" for r in results) and quality_shape_pass else "PARTIAL",
        "fixture_count": len(results),
        "quality_api_shape_check": "PASS" if quality_shape_pass else "FAIL",
        "quality_api_fixture_raw_fields_emitted": False,
        "results": results,
        "verification_policy_pending_cap": verification_cap.get("PENDING_DIRECT_RUNTIME"),
        "production_data_used": False,
    }


def live_check(adapter: str, consumer: str) -> dict[str, Any]:
    observed_at = utc_now()
    endpoints: dict[str, Any] = {}

    adapter_health, status = safe_json_get(adapter + "/health")
    endpoints["adapter_health"] = {
        "status": status,
        "payload": {
            key: adapter_health.get(key)
            for key in ("ok", "State", "state", "Connected", "connected", "ExecutionEnabled")
            if key in adapter_health
        } if adapter_health is not None else None,
    }
    adapter_status, status = safe_json_get(adapter + "/stocks/realtime/status")
    endpoints["adapter_stock_status"] = {
        "status": status,
        "payload": {
            key: adapter_status.get(key)
            for key in (
                "enabled", "registered", "set_real_reg_return_code", "symbols",
                "execution_enabled", "event_count", "latest_sequence",
                "dropped_through_sequence",
            )
            if key in adapter_status
        } if adapter_status is not None else None,
    }

    consumer_health, status = safe_json_get(consumer + "/health")
    endpoints["consumer_health"] = {
        "status": status,
        "payload": {
            key: consumer_health.get(key)
            for key in (
                "status", "api_version", "read_only", "execution_enabled",
                "raw_market_stream_exposed", "feature_usage_class",
            )
            if key in consumer_health
        } if consumer_health is not None else None,
    }
    quality: dict[str, Any] = {}
    for symbol in SYMBOLS:
        payload, status = safe_json_get(consumer + f"/v1/quality/stock/{symbol}")
        quality[symbol] = {
            "status": status,
            "payload": summarize_consumer_quality(payload) if payload is not None else None,
        }

    event_analysis: dict[str, Any] = {}
    if adapter_status is not None:
        # LocalStatusServer's /stocks/realtime/status contract exposes
        # latest_sequence. Do not infer the tip from alternate undocumented
        # response shapes.
        latest = adapter_status.get("latest_sequence")
        try:
            tip = int(latest)
        except (TypeError, ValueError):
            tip = None
        if tip is not None:
            start = max(0, tip - MAX_EVENTS)
            url = adapter + "/stocks/realtime/events?" + urllib.parse.urlencode({
                "after_sequence": start, "limit": MAX_EVENTS,
            })
            data, status = safe_json_get(url)
            event_analysis["bounded_event_window"] = {
                "status": status,
                "requested_after_sequence": start,
                "limit": MAX_EVENTS,
            }
            if data is not None:
                rows = data.get("events")
                if isinstance(rows, list):
                    normalize, _, _, _ = import_project_functions()
                    selected: dict[str, dict[str, Any]] = {}
                    counts = {"005930": {"0B": 0, "0D": 0}, "000660": {"0B": 0, "0D": 0}}
                    for row in rows[:MAX_EVENTS]:
                        if not isinstance(row, dict):
                            continue
                        symbol = str(row.get("Symbol", ""))
                        kind = str(row.get("EventType", ""))
                        endpoint = {"STOCK_TRADE_RAW": "0B", "STOCK_ORDERBOOK_RAW": "0D"}.get(kind)
                        if symbol not in counts or endpoint is None:
                            continue
                        counts[symbol][endpoint] += 1
                        previous = selected.get(symbol + endpoint)
                        try:
                            seq = int(row.get("AdapterSequence"))
                            previous_seq = int(previous.get("AdapterSequence")) if previous else -1
                        except (TypeError, ValueError):
                            continue
                        if seq > previous_seq:
                            selected[symbol + endpoint] = row
                    sample_reports = []
                    for key, row in selected.items():
                        try:
                            item = analyze_event(row, normalize)
                            received = parse_iso(row.get("ReceivedAt"))
                            source = parse_iso(item.get("source_time"))
                            item["adapter_sequence"] = row.get("AdapterSequence")
                            item["adapter_received_at"] = row.get("ReceivedAt")
                            item["source_to_receive_latency_ms"] = (
                                round((received - source).total_seconds() * 1000, 3)
                                if received and source else None
                            )
                            item["latency_note"] = (
                                "Adapter ReceivedAt minus normalized SourceTime; "
                                "interpret only when both timestamps share a valid session date"
                            )
                            sample_reports.append(item)
                        except Exception as exc:
                            sample_reports.append({"sample": key, "status": "FAILED", "reason": type(exc).__name__})
                    event_analysis["event_counts_by_symbol_and_type"] = counts
                    event_analysis["latest_sample_analysis"] = sample_reports
                    event_analysis["overflow_detected"] = data.get("overflow_detected")
                    event_analysis["adapter_oldest_sequence"] = data.get("oldest_sequence")
                    event_analysis["adapter_latest_sequence"] = data.get("latest_sequence")
                    event_analysis["raw_fid_values_emitted"] = False
            else:
                event_analysis["bounded_event_window"]["reason"] = status
        else:
            event_analysis["bounded_event_window"] = {"status": "UNAVAILABLE", "reason": "NO_SEQUENCE_TIP"}
    else:
        event_analysis["bounded_event_window"] = {"status": "UNAVAILABLE", "reason": "ADAPTER_STATUS_UNAVAILABLE"}

    return {
        "observed_at_utc": observed_at,
        "processes": summarize_processes(),
        "endpoints": endpoints,
        "consumer_quality": quality,
        "adapter_event_analysis": event_analysis,
        "bridge_internal_diagnostics": {
            "status": "UNAVAILABLE",
            "reason": "CURRENT_CONSUMER_GET_API_DOES_NOT_EXPOSE_RUNNING_STOCK_BRIDGE_DIAGNOSTICS",
            "fields": ["cursor", "ingested", "rejected", "errors", "malformed", "blocked_event", "blocked_sequence", "last_poll_at"],
        },
        "read_only_get_only": True,
        "production_payload_persisted": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-read-only", action="store_true", help="Enable bounded GET-only reads against existing localhost endpoints.")
    parser.add_argument("--adapter-url", default="http://127.0.0.1:18765")
    parser.add_argument("--consumer-url", default="http://127.0.0.1:18766")
    args = parser.parse_args()

    report: dict[str, Any] = {
        "schema": "gateway-bridge-diagnostic-0.1",
        "generated_at_utc": utc_now(),
        "repository_root": str(ROOT),
        "source": source_report(),
        "offline_synthetic_check": offline_check(),
    }
    if args.live_read_only:
        for value, name in ((args.adapter_url, "adapter"), (args.consumer_url, "consumer")):
            if not value.startswith("http://127.0.0.1:") and not value.startswith("http://localhost:"):
                parser.error(f"{name} URL must be localhost HTTP")
        report["live_read_only"] = live_check(args.adapter_url.rstrip("/"), args.consumer_url.rstrip("/"))
    else:
        report["live_read_only"] = {"status": "NOT_RUN", "reason": "EXPLICIT_FLAG_REQUIRED"}

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["offline_synthetic_check"]["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
