# Gateway ka90005 Demo Raw Capture Procedure v0.1

Status: READY FOR LOCAL EXECUTION  
Date: 2026-09-24

## Purpose

Capture one ka90005 response through the actual AI-Kiwoom-Gateway path:

```text
APP_KEY_MOCK / APP_SECRET_MOCK
-> KiwoomTokenIssuer
-> TokenManager
-> HttpxRestTransport
-> BaseRestCollector
-> RawCaptureBuilder
-> StorageWriter
-> SQLite raw_capture
-> read-back validation
```

The default endpoint registry remains disabled. The validation tool provides a local resolver that permits only:

```text
environment = Kiwoom demo
endpoint = ka90005
execution = false
verification = SPEC_VERIFIED
path = /api/dostk/mrkcond
```

No order capability is exposed.

## Required environment

The tool intentionally reuses the same mock credential names already used by kiwoomcli:

```text
APP_KEY_MOCK
APP_SECRET_MOCK
```

Do not commit or paste their values.

## Run

From repository root:

```powershell
$env:PYTHONPATH="$PWD\04_Core\src"
python .\09_Validation\tools\capture_ka90005_demo.py --date 20260924 --market KOSPI --exchange KRX --basis amount --interval minute
```

If dependencies are not installed:

```powershell
python -m pip install -e .
```

Then run the command again.

## Success output

The script prints only a sanitized summary containing:

- PERSISTED status
- capture_id
- store_sequence
- SQLite path
- payload SHA-256
- payload byte size
- response root
- row count
- provider return code/message
- observed double-sign field names

It never prints access token, APP KEY, or APP SECRET.

## Promotion rule

A successful run is necessary but not sufficient for DIRECT_RUNTIME.

After the output is reviewed:

1. inspect the stored Raw payload
2. verify request context
3. verify hash/read-back
4. replay the same Raw
5. confirm deterministic candidate/quality output

Only then consider ka90005 DIRECT_RUNTIME promotion.
