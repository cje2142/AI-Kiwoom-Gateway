# Kiwoom Adapter Realtime Diagnostics Checkpoint

Date: 2026-10-10
Project: AI-Kiwoom-Gateway
Status: ISOLATED_BUILD_PASS / LIVE_DIAGNOSTICS_NOT_DEPLOYED

## Safety and operational state

- Live Adapter PID: 15692
- Live Adapter was not restarted during isolated build verification.
- Live process creation time remained unchanged during verification.
- execution_enabled=false; order execution remains unauthorized.
- Bind must remain localhost-only.
- Do not replace the live executable or restart the Adapter without explicit operator approval.
- Gateway lifecycle ownership remains AI-Kiwoom-Gateway.

## Diagnostic source changes

- AdapterStatus.cs: SetRealRegReturnCode and raw callback diagnostic fields.
- AdapterStateStore.cs: records raw realtime callback count, timestamp, type, and key.
- OpenApiHostForm.cs: stores SetRealReg return code and records raw callback before extraction.
- AdapterSelfTest.cs: diagnostic state, serialization, and sequence assertions.

Diagnostic fields:
- SetRealRegReturnCode
- RawRealtimeCallbackCount
- LastRawRealtimeAt
- LastRawRealtimeType
- LastRawRealtimeKey

## Isolated build verification

- Build method: copied Adapter source tree to a temporary directory, excluding bin and obj, then built the copied project.
- Result: success; 0 warnings; 0 errors.
- Self-test: OPENAPI_ADAPTER_SELF_TEST_PASS; exit code 0.
- All five diagnostic field names were found in the staged DLL.
- Staged DLL SHA-256:
  4B4C3DE063A14258E85A769A4C05CD142F1595427D3C4734A47E69163430CC27
- Staged EXE SHA-256:
  1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A

## Known limitations / next steps

- Isolated build and self-test passed, but the new build has not been deployed to the live Adapter.
- The live /status endpoint previously showed Connected=true and RealtimeRegistered=true, while LastRealtimeAt was null and AdapterSequence was 0.
- Consumer health previously reported READY_NO_DATA.
- Actual live raw realtime callback receipt is not yet verified.
- SetRealReg return code is recorded as a raw value; success semantics have not been independently confirmed.
- Before deployment, review the exact source diff and prepare an operator-approved maintenance plan.
- Preserve unrelated changes in 10_Ops/scripts/start_gateway.ps1 and preserve all existing untracked files.
- Never enable order execution as part of this diagnostic work.
