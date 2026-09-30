# Supabase Relay Schema & Access Policy v0.1

Date: 2026-09-30
Status: PRE-PROVISION DESIGN / NO PROJECT CREATED

## Scope

Define the exact database, access and operating contract before a Supabase project is created.

## Region and project

Preferred region: Seoul / `ap-northeast-2`.
Project creation remains unauthorized in this stage.

## Data model

Use one table: `gateway_status`.

Preferred semantics: exactly one logical latest-state row with primary key `status_key='primary'`.

Required columns:

- `status_key` text primary key
- `schema_version` text
- `generated_at_utc` timestamptz
- `received_at_utc` timestamptz default now()
- `overall` text
- `reason_codes` jsonb
- `payload_sha256` text
- `payload_bytes` integer
- `payload` jsonb
- `expires_at_utc` timestamptz

The `payload` document must already satisfy the local remote-safe contract. Supabase is not allowed to sanitize broker-native data.

## Publisher contract

The local Gateway publisher is the only writer. It uses a backend-only Supabase secret key stored outside source control in local secret/environment storage.

Publisher operation is UPSERT of only `status_key='primary'`. No append-only market history, RPC, remote command table or execution table is permitted.

## Mobile contract

Mobile uses a publishable key plus Supabase Auth user session. RLS must be enabled.

Authenticated mobile users receive SELECT only. INSERT, UPDATE, DELETE and RPC/control paths are denied. Anonymous access is denied.

## RLS target policy

- enable RLS on `gateway_status`
- grant SELECT only to `authenticated`
- policy permits SELECT only for `status_key='primary'`
- no write policy for `anon` or `authenticated`
- backend secret key is never embedded in mobile/web clients

## Cadence and size

Initial design limits before activation:

- publish interval: 60 seconds
- maximum payload: 32 KiB
- publisher timeout: 3 seconds
- retry count: 2
- bounded queue depth: 1 latest item
- stale freshness limit: 300 seconds
- relay row TTL: 10 minutes

Remote delivery failure drops the remote update after the bounded retry budget and never blocks Gateway collection.

## History and TTL

v0.1 stores latest state only. No history table is authorized. `expires_at_utc` marks the status stale after 10 minutes; the mobile client must show expired status as unavailable/stale rather than trustworthy current state.

## Secret handling

Publisher secret key reference remains outside Git and outside runtime status payloads. Mobile uses only the publishable key. Broker APP KEY/SECRET, certificates, account identifiers and tokens are never reused.

## Operating mode decision

Free mode is acceptable only if the operator accepts automatic-pause risk. Paid mode is required when continuous availability is required. Artificial keepalive traffic solely to avoid provider pause is not part of the design.

## Activation boundary

No project, database table, Auth user, RLS policy, URL, key or outbound connection may be created until explicit operator approval of the activation gate.
