# Windows Storage Host SCM ownership alternative v0.1

Status: Draft / code-level service lifecycle boundary only / not installed or wired

## Decision

Use a dedicated Windows own-process service as the Storage Host process. The
Windows Service Control Manager (SCM) starts and tracks that process. The
existing StorageIngestionHost and its Runtime, Writer, and Runner tasks run
inside the service process; the service must not launch a second Host child.
Gateway requests service start, stop, and status through SCM and never calls
CreateProcessW for Storage Host.

This removes the Gateway process from the Storage Host creation/supervision
chain. If Gateway exits while requesting service startup, the SCM-owned
service process is independently tracked. If the service exits, the Host is
in that same process; there is no detached Storage Host child to orphan.

## Lifecycle contract

- Construct the application only inside the service process, using the
  approved inert composition root.
- Report SERVICE_RUNNING only after StorageHostApplication.start() returns
  and its health snapshot says readiness=READY and healthy=true.
- Accept Stop and Shutdown controls only after readiness.
- On Stop/Shutdown, report SERVICE_STOP_PENDING, await the existing Host
  graceful stop, and report a clean SERVICE_STOPPED only after it returns.
- A startup/readiness/stop failure reports a nonzero service-specific exit
  code and a failed SCM result. This does not claim the Host reached CLOSED.
  Since the Host is in the service process, ending that process still leaves
  no detached Host child; data recovery remains a separate storage concern.
- Never report Running on partial readiness.
- The service process does not start, stop, log in to, or restart the shared
  Adapter or Consumer. It only uses the already-approved local Adapter client
  supplied by composition.
- The service must not launch a child process. If a future dependency requires
  a child, that child needs a separate, reviewed containment design.

## Safety boundary

This covers Gateway caller termination because Gateway is no longer the Host
process creator or supervisor. It does not claim protection against machine
failure, SCM failure, or forced termination of the service while its own
in-process Host is stopping. Those cases terminate the Host process itself;
they cannot leave a Storage Host child behind.

The current module storage_host_service.py supplies a fakeable lifecycle
runner and a native SCM dispatcher. It does not install, start, or stop a
service. The existing Storage Host PowerShell scripts remain fail-closed.

## Required before operational use

1. Wire the existing inert Ops composition into a factory that returns one
   StorageHostApplication; it must remain inert at construction and preserve
   the Runtime Store Factory capability boundary.
2. Recommended identity: `NT AUTHORITY\LOCAL SERVICE`, which is a predefined
   low-privilege local service account. The dedicated path
   `D:\chatgpr\GatewayStorage\AI-Kiwoom-Gateway\v0.1\raw_segments` is outside
   the repository checkout, has a protected ACL (CJE, Administrators, and
   SYSTEM: FullControl; LOCAL SERVICE: Modify), and passed an owner-run
   write/read/delete probe as LOCAL SERVICE on 2026-12-09. A direct ACL readback
   confirmed the grants and the directory had no reparse-point attribute.
   This proves file access for the probe only; the Windows service has not been
   installed or run, so service startup and lifecycle remain unverified. No
   operating-system account change was made.
3. Install the service through a separately reviewed operator/admin step.
   Service installation/start and any operating-system account changes remain
   separate operator/admin actions; they were not performed.
4. Integrate Start/Stop/Status scripts with SCM state and readiness. Keep the
   service disabled until the separate activation gate is approved.
5. Run native Windows service lifecycle checks on the exact candidate HEAD.

## Verification boundary

Unit tests use a fake Host application and validate readiness gating, graceful
stop ordering, and failure reporting. They do not start or install a Windows
service and do not establish production readiness. PR #248 remains Draft,
fail-closed, and unchanged.

