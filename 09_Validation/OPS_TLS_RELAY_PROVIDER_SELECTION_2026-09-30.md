# Ops TLS Relay Provider Selection — 2026-09-30

Status: DESIGN CANDIDATE VALIDATED / PROVIDER NOT ACTIVATED / PASS

Preferred design candidate:

- provider: Supabase
- region: Seoul / `ap-northeast-2`
- intended data model: one latest-state monitoring row
- mobile access: authenticated read-only + RLS SELECT only
- publisher access: backend-only secret credential, independent from broker credentials

Fallback candidates retained:

- Cloudflare Workers + KV
- Firebase Realtime Database (Singapore)

Selection basis from current public provider documentation:

- Supabase supports an exact Seoul AWS region and integrates Auth with Row Level Security.
- Supabase publishable keys are intended for public/mobile clients; secret keys are backend-only and bypass RLS, so they must remain local to the publisher backend.
- Supabase Free projects may pause after low activity; activation requires a paid non-pausing plan or explicit operator acceptance of pause risk.
- Cloudflare Workers KV has a free tier but its default storage model is globally distributed and free writes are capped at 1,000/day.
- Firebase Realtime Database offers no-cost storage/download quotas but its documented Asia location is Singapore.

Validation evidence:

- `validate_tls_relay_provider_selection.ps1` -> PASS
- targeted tests -> 5 PASS
- full `08_Tests` regression -> 329 PASS
- previous baseline -> 324 PASS
- provider project created -> false
- endpoint configured -> false
- credential configured -> false
- network attempted -> false
- payload transmitted -> false

Conclusion: Supabase Seoul is selected only as the preferred design candidate. Provider project creation remains behind a separate explicit operator approval and activation gate.
