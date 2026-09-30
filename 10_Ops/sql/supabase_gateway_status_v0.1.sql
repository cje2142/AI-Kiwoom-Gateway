-- Supabase Gateway Status v0.1
-- REVIEWED SQL ONLY. DO NOT AUTO-EXECUTE.

create table if not exists public.gateway_status (
    status_key text primary key,
    schema_version text not null,
    generated_at_utc timestamptz not null,
    received_at_utc timestamptz not null default now(),
    overall text not null,
    reason_codes jsonb not null default '[]'::jsonb,
    payload_sha256 text not null,
    payload_bytes integer not null check (payload_bytes >= 0 and payload_bytes <= 32768),
    payload jsonb not null,
    expires_at_utc timestamptz not null,
    constraint gateway_status_primary_only check (status_key = 'primary')
);

alter table public.gateway_status enable row level security;

revoke all on table public.gateway_status from anon;
revoke insert, update, delete on table public.gateway_status from authenticated;
grant select on table public.gateway_status to authenticated;

create policy "authenticated_read_primary_gateway_status"
on public.gateway_status
for select
to authenticated
using (status_key = 'primary');

-- No INSERT/UPDATE/DELETE policy is intentionally created for anon/authenticated.
-- Backend publisher access must use a backend-only secret credential.
-- No RPC/control function is created by this migration.
