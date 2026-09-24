"""Verify a stored ka90005 Raw capture without any network access."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.replay.raw_integrity import verify_raw_payload


DOUBLE_SIGN_FIELDS = (
    "ndiffpro_trde_netprps",
    "ndiffpro_trde_netprps_qty",
    "all_netprps",
)

SENSITIVE_KEY_FRAGMENTS = (
    "authorization",
    "token",
    "secret",
    "appkey",
    "app_key",
    "password",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify one stored ka90005 demo Raw capture offline."
    )
    parser.add_argument("--db", required=True, help="SQLite capture DB path")
    parser.add_argument(
        "--capture-id",
        default=None,
        help="Optional capture UUID. Defaults to latest ka90005 capture.",
    )
    return parser.parse_args()


def _open_row(
    db_path: Path,
    capture_id: str | None,
) -> sqlite3.Row:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        if capture_id:
            row = conn.execute(
                "SELECT * FROM raw_capture WHERE capture_id = ?",
                (capture_id,),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT *
                FROM raw_capture
                WHERE source_endpoint = 'ka90005'
                ORDER BY store_sequence DESC
                LIMIT 1
                """
            ).fetchone()
        if row is None:
            raise RuntimeError("matching ka90005 raw capture not found")
        return row
    finally:
        conn.close()


def _parse_net_for_validation(value: Any) -> int:
    text = str(value).strip().replace(",", "")
    if text.startswith("--") and text[2:].isdigit():
        return -int(text[2:])
    if text.startswith("+") and text[1:].isdigit():
        return int(text[1:])
    if text.startswith("-") and text[1:].isdigit():
        return -int(text[1:])
    if text.isdigit():
        return int(text)
    raise ValueError(f"unsupported validation numeric form: {value!r}")


def _parse_unsigned(value: Any) -> int:
    text = str(value).strip().replace(",", "")
    if not text.isdigit():
        raise ValueError(f"expected unsigned integer: {value!r}")
    return int(text)


def _analyze_net_arithmetic(
    rows: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[str]]:
    amount_definitions = (
        (
            "dfrt_trde_netprps",
            "dfrt_trde_buy",
            "dfrt_trde_sel",
        ),
        (
            "ndiffpro_trde_netprps",
            "ndiffpro_trde_buy",
            "ndiffpro_trde_sel",
        ),
        (
            "all_netprps",
            "all_buy",
            "all_sel",
        ),
    )
    quantity_definitions = (
        (
            "dfrt_trde_netprps_qty",
            "dfrt_trde_buy_qty",
            "dfrt_trde_sell_qty",
        ),
        (
            "ndiffpro_trde_netprps_qty",
            "ndiffpro_trde_buy_qty",
            "ndiffpro_trde_sell_qty",
        ),
    )

    observed: set[str] = set()
    amount_checks = 0
    amount_exact = 0
    amount_residuals: dict[int, int] = {}
    amount_mismatch_examples: list[dict[str, Any]] = []
    quantity_checks = 0

    for row_index, row in enumerate(rows):
        for net_key, buy_key, sell_key in amount_definitions:
            if net_key not in row or buy_key not in row or sell_key not in row:
                raise ValueError(
                    f"row {row_index} missing arithmetic field for {net_key}"
                )
            raw_net = str(row[net_key]).strip()
            if raw_net.startswith("--"):
                observed.add(net_key)

            actual = _parse_net_for_validation(raw_net)
            expected = _parse_unsigned(row[buy_key]) - _parse_unsigned(row[sell_key])
            residual = actual - expected
            amount_checks += 1
            amount_residuals[residual] = amount_residuals.get(residual, 0) + 1
            if residual == 0:
                amount_exact += 1
            elif len(amount_mismatch_examples) < 12:
                amount_mismatch_examples.append(
                    {
                        "row_index": row_index,
                        "field": net_key,
                        "raw": raw_net,
                        "parsed": actual,
                        "buy_minus_sell": expected,
                        "residual": residual,
                    }
                )

        for net_key, buy_key, sell_key in quantity_definitions:
            if net_key not in row or buy_key not in row or sell_key not in row:
                raise ValueError(
                    f"row {row_index} missing arithmetic field for {net_key}"
                )
            raw_net = str(row[net_key]).strip()
            if raw_net.startswith("--"):
                observed.add(net_key)

            actual = _parse_net_for_validation(raw_net)
            expected = _parse_unsigned(row[buy_key]) - _parse_unsigned(row[sell_key])
            quantity_checks += 1
            if actual != expected:
                raise ValueError(
                    f"row {row_index} {net_key} quantity arithmetic mismatch: "
                    f"raw={raw_net} parsed={actual} expected={expected}"
                )

    nonzero_amount_residuals = {
        str(key): value
        for key, value in sorted(amount_residuals.items())
        if key != 0
    }
    max_abs_amount_residual = max(
        (abs(key) for key in amount_residuals),
        default=0,
    )

    diagnostics = {
        "quantity_checks": quantity_checks,
        "quantity_status": "EXACT_PASS",
        "amount_checks": amount_checks,
        "amount_exact_count": amount_exact,
        "amount_mismatch_count": amount_checks - amount_exact,
        "amount_max_abs_residual": max_abs_amount_residual,
        "amount_nonzero_residual_histogram": nonzero_amount_residuals,
        "amount_mismatch_examples": amount_mismatch_examples,
        "amount_status": (
            "EXACT_PASS"
            if amount_exact == amount_checks
            else "SOURCE_RESIDUAL_OBSERVED_REVIEW_REQUIRED"
        ),
        "amount_policy": (
            "Raw values preserved; no tolerance, correction, or recomputation applied."
        ),
    }
    return diagnostics, sorted(observed)

def _verify_request_context(raw_json: str | None) -> dict[str, Any]:
    if not raw_json:
        raise ValueError("request_context_json is missing")
    payload = json.loads(raw_json)
    if not isinstance(payload, dict):
        raise ValueError("request_context_json must be an object")

    lowered_keys = [str(key).lower() for key in payload.keys()]
    leaked = [
        key
        for key in lowered_keys
        if any(fragment in key for fragment in SENSITIVE_KEY_FRAGMENTS)
    ]
    if leaked:
        raise ValueError(f"sensitive request context key detected: {leaked}")
    return payload


def main() -> int:
    args = parse_args()
    db_path = Path(args.db)
    if not db_path.is_file():
        raise SystemExit(f"DB not found: {db_path}")

    row = _open_row(db_path, args.capture_id)
    if row["source_endpoint"] != "ka90005":
        raise SystemExit("selected capture is not ka90005")

    result = verify_raw_payload(
        payload_raw=bytes(row["payload_raw"]),
        expected_sha256=str(row["payload_sha256"]),
        expected_size_bytes=int(row["payload_size_bytes"]),
    )

    payload = dict(result.parsed_payload)
    rows = payload.get("prm_trde_trnsn")
    if not isinstance(rows, list) or not all(isinstance(item, dict) for item in rows):
        raise SystemExit("prm_trde_trnsn is missing or invalid")
    if payload.get("return_code") != 0:
        raise SystemExit(
            f"provider return_code is not zero: {payload.get('return_code')!r}"
        )

    request_context = _verify_request_context(row["request_context_json"])
    arithmetic_diagnostics, observed = _analyze_net_arithmetic(rows)

    expected_observed = sorted(DOUBLE_SIGN_FIELDS)
    if observed != expected_observed:
        raise SystemExit(
            "double-sign field set differs from the validated sample: "
            f"observed={observed} expected={expected_observed}"
        )

    summary = {
        "status": "RAW_REPLAY_PASS",
        "network_used": False,
        "execution_used": False,
        "capture_id": row["capture_id"],
        "store_sequence": row["store_sequence"],
        "source_endpoint": row["source_endpoint"],
        "payload_sha256": result.payload_sha256,
        "payload_size_bytes": result.payload_size_bytes,
        "semantic_sha256": result.semantic_sha256,
        "row_count": len(rows),
        "return_code": payload.get("return_code"),
        "request_context": request_context,
        "double_sign_fields": observed,
        "net_arithmetic": arithmetic_diagnostics,
        "normalizer_replay": "NOT_YET_IMPLEMENTED",
        "data_quality_replay": "NOT_YET_IMPLEMENTED",
        "direct_runtime": "NOT_YET_PROMOTED",
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
