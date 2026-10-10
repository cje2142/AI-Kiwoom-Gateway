# 2026-10-10 Adapter Diagnostics Deployment Checkpoint

## Deployment status
- Diagnostics DLL deployed to the live Adapter directory.
- Gateway `/status` exposes the new diagnostic fields.
- Live Adapter state: READY
- Connected: true
- ExecutionEnabled: false
- BindHost: 127.0.0.1
- Port: 18765
- FrontFutureCode: A016C000
- FrontFutureName: F 202612
- SetRealRegReturnCode: 0
- RawRealtimeCallbackCount: 0
- LastRawRealtimeAt: null
- LastRealtimeAt: null
- AdapterSequence: 0
- Consumer health: READY_NO_DATA

## DLL hashes
- Previous DLL SHA-256:
  3628A0A88002E63ED73200DBAFB0030E65B4F21B87AA0A7F41CA106D36153DC4
- Deployed diagnostics DLL SHA-256:
  4B4C3DE063A14258E85A769A4C05CD142F1595427D3C4734A47E69163430CC27

## Backup
- Backup directory:
  D:\chatgpr\_backups\KiwoomAdapter_20261010_132444
- Original DLL backup hash was verified before deployment.
- Original EXE and pre-deployment status were backed up.

## Interpretation and limitations
- SetRealRegReturnCode is recorded as a raw return value; its official meaning has not been independently verified here.
- RealtimeRegistered does not prove that a raw realtime callback was received.
- No raw callback or parsed realtime event has been observed yet.
- Consumer remains READY_NO_DATA.
- The current observation was made on Saturday; repeat callback validation during the next active futures trading session before concluding that registration is broken.

## Safety
- execution_enabled remains false.
- orders_authorized remains false.
- Adapter is bound to localhost only.
- Do not enable order execution as part of diagnostics.

## Next steps
1. During the next active futures trading session, verify that RawRealtimeCallbackCount increases.
2. If the counter remains zero, investigate subscription parameters, FIDs, and the OCX realtime callback path.
3. If raw callbacks arrive but LastRealtimeAt remains null, investigate FuturesRealtimeExtractor and real-type/FID mapping.
4. Recheck Consumer health and record results.

## Gateway disconnect and login recovery test
- Test date: 2026-10-10
- Existing Adapter was stopped intentionally for the recovery test.
- The startup batch invoked the existing Gateway startup script.
- Kiwoom OpenAPI+ login window appeared; user completed login.
- Post-login Gateway state: READY
- Connected: true
- ExecutionEnabled: false
- RealtimeRegistered: true
- SetRealRegReturnCode: 0
- RawRealtimeCallbackCount: 0
- LastRealtimeAt: null
- Consumer health: READY_NO_DATA

## Recovery test conclusion
- Gateway disconnect and login recovery path: PASS
- Duplicate Adapter prevention: exercised by the batch logic in the connected case.
- Realtime data delivery: NOT VERIFIED
- Order execution: remains disabled
