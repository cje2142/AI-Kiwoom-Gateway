# TLS Relay Pre-Activation Contract v0.1

Date: 2026-09-30
Status: PROVIDER-NEUTRAL / PRE-ACTIVATION ONLY / NETWORK DISABLED

## Purpose

Define the conditions a real relay provider must satisfy before any account, endpoint, credential or network path may be activated.

## Provider requirements

A candidate provider must have identifiable ownership/operator, documented hosting region or data-residency behavior, HTTPS/TLS support with normal hostname and certificate validation, revocable independent authentication, bounded retention controls, and operational terms suitable for low-volume monitoring metadata.

Unknown ownership, unclear data residency, wildcard endpoint dependence, plaintext transport, anonymous access or broker-credential reuse are disqualifying.

## Endpoint rules

The future publisher may use only an exact approved HTTPS hostname. Wildcards and redirects are prohibited. Endpoint ownership and intended region must be reviewed before enablement.

## Authentication rules

Relay authentication must be independent from Kiwoom credentials. Credential reference and secret material remain unset in this stage. A future credential must support revocation and rotation without changing broker login material.

## Payload and retention

Only the existing remote-safe snapshot is eligible. Raw market payloads, account data, PIDs, paths, machine identity, order/execution/control interfaces remain forbidden.

Preferred relay semantics are latest-state only. If tiny history is required, it must be explicitly bounded by count and TTL. Long-term market-data storage is outside scope.

## Runtime limits

The future publisher requires explicit ceilings for payload bytes, publish frequency, timeout, retry count, retry backoff, queue depth and relay TTL. Exhausting the remote-delivery budget must drop/skip remote delivery rather than affect local Gateway collection.

## Mobile authorization

The mobile client is read-only. It may view sanitized monitoring status only. It may not start/stop/restart processes, log in to OpenAPI, alter config/retention, enable recovery, authorize execution or submit orders.

## Audit

Audit output is limited to time, policy verdict, payload byte count, SHA256 and result/reason code. Payload bodies and credentials are prohibited in audit logs.

## Operations and cost

Provider review must record pricing model, expected low-volume monthly cost, free-tier or minimum-charge constraints, operational dependencies and provider-specific maintenance burden. A cost ceiling must be approved before activation.

## Revocation and rollback

Before real networking, the project must have an operator-visible kill switch, credential revoke/rotate procedure, endpoint disable procedure and rollback path returning the system to `transport=NONE` with Gateway operation unaffected.

## Current state

Provider not selected. Endpoint unset. Credential unset. Network egress OFF. Transport OFF. This contract authorizes design comparison only.
