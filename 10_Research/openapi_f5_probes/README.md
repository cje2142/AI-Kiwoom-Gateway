# OpenAPI+ F5 Probe Archive — RESEARCH ONLY

Status: ARCHIVED / NOT COMPILED / NOT PART OF v0.1 ADAPTER CLI

These files preserve the temporary read-only F5 historical/rollover diagnostics performed
on 2026-10-01. They were removed from the production Windows adapter after the investigation
was complete.

Findings retained:
- current live contract history can be queried,
- expired contract A0169000 returned zero rows after expiry,
- current-contract historical rows must not be treated as a rolled historical near-month series.

The production source boundary remains Kiwoom REST + Kiwoom OpenAPI+ through the frozen
Gateway contract. These probe sources are not compiled and must not alter adapter behavior.
Reuse requires an explicit research task and compatibility review.
