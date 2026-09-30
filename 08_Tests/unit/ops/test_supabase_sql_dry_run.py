from __future__ import annotations
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
SQL=ROOT/"10_Ops"/"sql"/"supabase_gateway_status_v0.1.sql"
SCRIPT=ROOT/"10_Ops"/"scripts"/"validate_supabase_sql_dry_run.ps1"
CHECKLIST=ROOT/"01_Docs"/"SUPABASE_ACTIVATION_CHECKLIST_v0.1.md"
def _sql(): return SQL.read_text(encoding="utf-8-sig").lower()
def test_schema_is_single_primary_latest_state_row() -> None:
 s=_sql(); assert "create table if not exists public.gateway_status" in s; assert "status_key text primary key" in s; assert "status_key = 'primary'" in s; assert "payload_bytes <= 32768" in s; assert "expires_at_utc" in s
def test_rls_is_select_only_for_authenticated_mobile() -> None:
 s=_sql(); assert "enable row level security" in s; assert "revoke all on table public.gateway_status from anon" in s; assert "revoke insert, update, delete on table public.gateway_status from authenticated" in s; assert "grant select on table public.gateway_status to authenticated" in s; assert "for select" in s; assert "for insert" not in s; assert "for update" not in s; assert "for delete" not in s
def test_sql_creates_no_rpc_or_control_function() -> None:
 s=_sql(); assert "create function" not in s; assert "create or replace function" not in s; assert "rpc" in s
def test_dry_run_validator_never_executes_database() -> None:
 s=SCRIPT.read_text(encoding="utf-8-sig").replace(" ","").lower(); assert "sql_executed=$false" in s; assert "database_changed=$false" in s; assert "network_attempted=$false" in s; assert "credential_loaded=$false" in s
 for token in ("psql","invoke-webrequest","invoke-restmethod","supabase.com"): assert token not in s
def test_activation_checklist_has_abort_and_rollback_gates() -> None:
 d=CHECKLIST.read_text(encoding="utf-8-sig"); assert "Abort conditions" in d; assert "transport=NONE" in d; assert "synthetic sanitized payload" in d; assert "mobile cannot INSERT, UPDATE or DELETE" in d
