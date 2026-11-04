from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
TOOLS = REPO_ROOT / "09_Validation" / "tools"
sys.path.insert(0, str(TOOLS))

import verify_issue22_bwu18_evidence as verifier


def _payload(endpoint: str, market: str) -> dict:
    if endpoint == "ka90005":
        row = {
            "cntr_tm": "100000",
            "dfrt_trde_sel": "10",
            "dfrt_trde_buy": "20",
            "dfrt_trde_netprps": "10",
            "ndiffpro_trde_sel": "30",
            "ndiffpro_trde_buy": "25",
            "ndiffpro_trde_netprps": "-5",
            "dfrt_trde_sell_qty": "1",
            "dfrt_trde_buy_qty": "2",
            "dfrt_trde_netprps_qty": "1",
            "ndiffpro_trde_sell_qty": "3",
            "ndiffpro_trde_buy_qty": "2",
            "ndiffpro_trde_netprps_qty": "-1",
            "all_sel": "40",
            "all_buy": "45",
            "all_netprps": "5",
            "kospi200": "112612",
            "basis": "1.25",
        }
        return {"return_code": 0, "return_msg": "OK", "prm_trde_trnsn": [row]}

    if endpoint == "ka20001":
        return {
            "return_code": 0,
            "cur_prc": "+7080.92",
            "pred_pre_sig": "2",
            "pred_pre": "+63.01",
            "flu_rt": "+0.90",
            "trde_qty": "100",
            "trde_prica": "200",
            "trde_frmatn_stk_num": "912",
            "upl": "0",
            "rising": "311",
            "stdns": "55",
            "fall": "548",
            "lst": "0",
        }

    base = {
        "cur_prc": "+708092",
        "pre_smbol": "2",
        "pred_pre": "+6301",
        "flu_rt": "90",
        "trde_qty": "100",
        "sc_netprps": "+1",
        "insrnc_netprps": "+2",
        "invtrt_netprps": "+3",
        "bank_netprps": "+4",
        "jnsinkm_netprps": "+5",
        "endw_netprps": "+6",
        "etc_corp_netprps": "+7",
        "ind_netprps": "-8",
        "frgnr_netprps": "-9",
        "native_trmt_frgnr_netprps": "0",
        "natn_netprps": "0",
        "samo_fund_netprps": "+10",
        "orgn_netprps": "+11",
    }
    code = "001" if market == "KOSPI" else "101"
    return {
        "return_code": 0,
        "inds_netprps": [dict(base, inds_cd=code, inds_nm=f"종합({market})")],
    }


def _context(endpoint: str, market: str, capture_date: str = "20261102") -> dict:
    if endpoint == "ka90005":
        return {
            "date": capture_date,
            "amt_qty_tp": "1",
            "mrkt_tp": "P00101" if market == "KOSPI" else "P10102",
            "min_tic_tp": "1",
            "stex_tp": "1",
        }
    if endpoint == "ka20001":
        return {
            "mrkt_tp": "0" if market == "KOSPI" else "1",
            "inds_cd": "001" if market == "KOSPI" else "101",
        }
    return {
        "amt_qty_tp": "0",
        "mrkt_tp": "0" if market == "KOSPI" else "1",
        "stex_tp": "1",
    }


def _build_run(root: Path, profile: str = "legacy") -> tuple[Path, Path, list[dict]]:
    root.mkdir()
    is_nov4 = profile == "20261104"
    capture_date = "20261104" if is_nov4 else "20261102"
    capture_start = "2026-11-04T10:15:19+09:00" if is_nov4 else "2026-11-02T10:01:52+09:00"
    received_prefix = "2026-11-04T10:15" if is_nov4 else "2026-11-02T10:01"
    received_base_second = 20 if is_nov4 else 52
    window_start = "2026-11-04T10:15:00+09:00" if is_nov4 else "2026-11-02T10:00:00+09:00"
    window_end = "2026-11-04T10:25:00+09:00" if is_nov4 else "2026-11-02T10:10:00+09:00"
    approval_id = "issue22-comment-6619865816" if is_nov4 else "issue22-comment-6566023059"
    captures = []
    raw_rows = []
    seq = 0
    for market in ("KOSPI", "KOSDAQ"):
        for endpoint in ("ka90005", "ka20001", "ka10051"):
            seq += 1
            capture_id = f"capture-{seq}"
            payload = _payload(endpoint, market)
            raw_payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            digest = hashlib.sha256(raw_payload).hexdigest()
            context = _context(endpoint, market, capture_date)
            summary = {"return_code": 0}
            if endpoint in {"ka90005", "ka10051"}:
                summary["row_count"] = len(
                    payload.get("prm_trde_trnsn", payload.get("inds_netprps", []))
                )
            captures.append({
                "market": market,
                "endpoint": endpoint,
                "status": "PERSISTED",
                "capture_id": capture_id,
                "store_sequence": seq,
                "payload_sha256": digest,
                "payload_size_bytes": len(raw_payload),
                "request_context": context,
                "summary": summary,
            })
            raw_rows.append((
                capture_id, seq, "fresh-session", "collector", seq,
                "KIWOOM", "KIWOOM_REST", endpoint, "REST",
                "RAW_REST_RESPONSE", "KOREAN_MARKET", None,
                None, None, "MISSING",
                f"{received_prefix}:{received_base_second + seq:02d}+09:00",
                f"{received_prefix}:{received_base_second + seq + 1:02d}+09:00",
                json.dumps(context), "UTF8_TEXT", raw_payload, digest,
                len(raw_payload), "HTTP_200",
                json.dumps({"http_status": 200, "body_present": True}),
            ))

    manifest = {
        "status": "MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS",
        "environment": "PRODUCTION",
        "read_only": True,
        "execution_enabled": False,
        "session_id": "fresh-session",
        "db_path": str(root / "raw.sqlite3"),
        "capture_date_kst": capture_date,
        "captures": captures,
        "direct_runtime_auto_promotion": False,
    }
    (root / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
    )

    db = sqlite3.connect(root / "raw.sqlite3")
    db.execute("""
        CREATE TABLE raw_capture (
            capture_id TEXT, store_sequence INTEGER, session_id TEXT,
            collector_id TEXT, collector_sequence INTEGER, source TEXT,
            source_channel TEXT, source_endpoint TEXT, transport TEXT,
            capture_type TEXT, asset_class TEXT, market TEXT,
            source_time_raw TEXT, source_time TEXT, source_time_quality TEXT,
            received_at TEXT, capture_completed_at TEXT, request_context_json TEXT,
            payload_encoding TEXT, payload_raw BLOB, payload_sha256 TEXT,
            payload_size_bytes INTEGER, transport_status TEXT, validation_json TEXT
        )
    """)
    db.executemany(
        "INSERT INTO raw_capture VALUES (" + ",".join("?" for _ in raw_rows[0]) + ")",
        raw_rows,
    )
    db.commit()
    db.close()

    approval = {
        "approval_id": approval_id,
        "harness_head": verifier.EXPECTED_HARNESS_HEAD,
        "base_head": verifier.EXPECTED_BASE_HEAD,
        "capture_branch": "tooling/issue22-bwu17-window-0930-1100-20261102",
        "approved_window_start": window_start,
        "approved_window_end": window_end,
        "capture_started_at": capture_start,
        "capture_date_kst": capture_date if is_nov4 else capture_date,
        "expected_run_root": str(root.resolve()),
        "approved_markets": ["KOSPI", "KOSDAQ"],
        "approved_endpoints": ["ka90005", "ka20001", "ka10051"],
        "read_only": True,
        "execution_enabled": False,
    }
    approval_path = root / "bwu18-approval-record.json"
    approval_path.write_text(json.dumps(approval, ensure_ascii=False), encoding="utf-8")
    return root, approval_path, captures


def test_valid_run_is_limited_pass_and_preserves_missing_source_contract(tmp_path: Path) -> None:
    root, approval, _ = _build_run(tmp_path / "run")
    before = hashlib.sha256((root / "raw.sqlite3").read_bytes()).hexdigest()

    report = verifier.verify_run(
        root,
        approval_path=approval,
        observed_at=datetime.fromisoformat("2026-11-02T10:02:00+09:00"),
    )

    after = hashlib.sha256((root / "raw.sqlite3").read_bytes()).hexdigest()
    assert report["classification"] == "BWU18_EVIDENCE_AUDIT_PASS_LIMITED"
    assert report["manifest_gate"] == "PASS"
    assert report["cursor_lineage_gate"] == "PASS"
    assert report["ka90005_source_time_gate"] == "PASS"
    assert report["ka20001_source_time_gate"] == "UNVERIFIED"
    assert report["ka10051_source_time_gate"] == "UNVERIFIED"
    assert report["all_markets_fresh_input_gate"] == "NOT_PROVEN"
    assert report["policy"]["received_at_substitution"] is False
    assert report["input_hashes"]["database_unchanged"] is True
    assert before == after
    assert report["raw_layer_source_time_missing_count"] == 6



def test_20261104_approved_run_profile_is_accepted_without_relaxing_source_time_gates(tmp_path: Path) -> None:
    root, approval, _ = _build_run(tmp_path / "run", profile="20261104")
    before = hashlib.sha256((root / "raw.sqlite3").read_bytes()).hexdigest()

    report = verifier.verify_run(
        root,
        approval_path=approval,
        observed_at=datetime.fromisoformat("2026-11-04T10:15:27+09:00"),
    )

    after = hashlib.sha256((root / "raw.sqlite3").read_bytes()).hexdigest()
    assert report["run_identity"]["capture_date_kst"] == "20261104"
    assert report["manifest_gate"] == "PASS"
    assert report["cursor_lineage_gate"] == "PASS"
    assert report["ka90005_source_time_gate"] == "FAIL"
    assert report["ka20001_source_time_gate"] == "UNVERIFIED"
    assert report["ka10051_source_time_gate"] == "UNVERIFIED"
    assert report["all_markets_fresh_input_gate"] == "NOT_PROVEN"
    assert report["input_hashes"]["database_unchanged"] is True
    assert before == after

def test_ka90005_over_300_seconds_fails_only_its_freshness_gate(tmp_path: Path) -> None:
    root, approval, _ = _build_run(tmp_path / "run")
    report = verifier.verify_run(
        root,
        approval_path=approval,
        observed_at=datetime.fromisoformat("2026-11-02T10:05:01+09:00"),
    )
    assert report["ka90005_source_time_gate"] == "FAIL"
    assert report["all_markets_fresh_input_gate"] == "NOT_PROVEN"


def test_boolean_manifest_return_code_is_rejected(tmp_path: Path) -> None:
    root, approval, _ = _build_run(tmp_path / "run")
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["captures"][0]["summary"]["return_code"] = True
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(verifier.VerificationError, match="RETURN_CODE_NOT_NUMERIC_ZERO"):
        verifier.verify_run(
            root, approval_path=approval,
            observed_at=datetime.fromisoformat("2026-11-02T10:02:00+09:00"),
        )


def test_payload_hash_mismatch_is_rejected(tmp_path: Path) -> None:
    root, approval, _ = _build_run(tmp_path / "run")
    db = sqlite3.connect(root / "raw.sqlite3")
    db.execute("UPDATE raw_capture SET payload_sha256 = '0' WHERE capture_id = 'capture-1'")
    db.commit()
    db.close()

    with pytest.raises(verifier.VerificationError, match="PAYLOAD_SHA256_MISMATCH"):
        verifier.verify_run(
            root, approval_path=approval,
            observed_at=datetime.fromisoformat("2026-11-02T10:02:00+09:00"),
        )


def test_naive_observed_timestamp_is_rejected(tmp_path: Path) -> None:
    root, approval, _ = _build_run(tmp_path / "run")
    with pytest.raises(verifier.VerificationError, match="TIMEZONE_OFFSET"):
        verifier.verify_run(
            root, approval_path=approval,
            observed_at=datetime.fromisoformat("2026-11-02T10:02:00"),
        )
