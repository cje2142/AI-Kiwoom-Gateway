# AI-Kiwoom-Gateway — Port 18765 PID 4 Diagnostic (2026-10-14)

## Operator-provided result
A read-only PowerShell query for TCP LISTEN on port 18765 returned:
- Owning PID: 4
- CIM `Win32_Process` `ExecutablePath`: blank
- CIM `Win32_Process` `CommandLine`: blank
- SHA-256: skipped because no executable path was available.

## Interpretation
PID 4 is commonly the Windows System process. The provided output does not identify the executable responsible for the Adapter HTTP responses and does not prove whether a user-mode Adapter process is behind an HTTP.sys listener or port proxy. Runtime executable identity remains unverified.

## Safety
Do not stop PID 4, terminate any process, delete/rebind the port, restart the Adapter/Consumer, or inspect files outside `D:\\chatgpr\\AI-Kiwoom-Gateway`. Continue only with read-only diagnostics. Keep `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.

## Next diagnostic
Read-only inspect HTTP.sys URL reservations and TCP port-proxy configuration for port 18765, then inspect the authorized project's existing startup scripts only if needed. Do not change URLACL, portproxy, firewall, services, or live runtime configuration.
