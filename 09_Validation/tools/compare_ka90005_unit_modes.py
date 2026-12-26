"""Compare ka90005 amount-mode and quantity-mode Gateway captures."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any


def _load(db_path: str, capture_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    conn = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT * FROM raw_capture WHERE capture_id = ?",
            (capture_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise SystemExit(f"capture not found: {capture_id}")
    context = json.loads(row["request_context_json"])
    payload = json.loads(bytes(row["payload_raw"]).decode("utf-8"))
    return context, payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--amount-db", required=True)
    parser.add_argument("--amount-capture-id", required=True)
    parser.add_argument("--quantity-db", required=True)
    parser.add_argument("--quantity-capture-id", required=True)
    args = parser.parse_args()

    amount_ctx, amount_payload = _load(args.amount_db, args.amount_capture_id)
    qty_ctx, qty_payload = _load(args.quantity_db, args.quantity_capture_id)

    if amount_ctx.get("amt_qty_tp") != "1":
        raise SystemExit("amount capture must use amt_qty_tp=1")
    if qty_ctx.get("amt_qty_tp") != "2":
        raise SystemExit("quantity capture must use amt_qty_tp=2")

    amount_rows = amount_payload.get("prm_trde_trnsn", [])
    qty_rows = qty_payload.get("prm_trde_trnsn", [])

    by_time_amount = {
        row.get("cntr_tm"): row
        for row in amount_rows
        if isinstance(row, dict) and row.get("cntr_tm")
    }
    by_time_qty = {
        row.get("cntr_tm"): row
        for row in qty_rows
        if isinstance(row, dict) and row.get("cntr_tm")
    }
    common_times = sorted(set(by_time_amount) & set(by_time_qty))

    sample_fields = [
        "dfrt_trde_sel",
        "dfrt_trde_buy",
        "dfrt_trde_netprps",
        "ndiffpro_trde_sel",
        "ndiffpro_trde_buy",
        "ndiffpro_trde_netprps",
        "dfrt_trde_sell_qty",
        "dfrt_trde_buy_qty",
        "dfrt_trde_netprps_qty",
        "ndiffpro_trde_sell_qty",
        "ndiffpro_trde_buy_qty",
        "ndiffpro_trde_netprps_qty",
        "all_sel",
        "all_buy",
        "all_netprps",
        "kospi200",
        "basis",
    ]

    equality_counts = {field: 0 for field in sample_fields}
    compared_counts = {field: 0 for field in sample_fields}
    for tm in common_times:
        a = by_time_amount[tm]
        q = by_time_qty[tm]
        for field in sample_fields:
            if field in a and field in q:
                compared_counts[field] += 1
                if a[field] == q[field]:
                    equality_counts[field] += 1

    summary = {
        "status": "UNIT_RUNTIME_CROSSCHECK_COMPLETE",
        "network_used": False,
        "execution_used": False,
        "official_selector_contract": {
            "amt_qty_tp_1": "amount_million_KRW",
            "amt_qty_tp_2": "quantity_thousand_shares",
        },
        "amount_capture": {
            "capture_id": args.amount_capture_id,
            "row_count": len(amount_rows),
        },
        "quantity_capture": {
            "capture_id": args.quantity_capture_id,
            "row_count": len(qty_rows),
        },
        "common_time_count": len(common_times),
        "field_equal_counts": {
            field: {
                "equal": equality_counts[field],
                "compared": compared_counts[field],
            }
            for field in sample_fields
        },
        "interpretation": (
            "This tool does not convert units. It only compares provider runtime "
            "behavior between the two official selector modes."
        ),
        "kospi200_scale": "STILL_REQUIRES_INDEPENDENT_DIRECT_VERIFICATION",
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
