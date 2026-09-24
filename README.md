# AI Kiwoom Gateway v0.1

Shared Kiwoom broker/data integration layer for:

- AI Market Master
- AI Trading Master

## Purpose

Isolate Kiwoom-specific collection, normalization, data-quality checks, storage and transport from both consumer engines.

```
Kiwoom REST ─┐
             ├─> Collector -> Normalizer -> Data Quality -> Versioned Data Contract
OpenAPI+  ───┘                                      |
                                                   +-> AI Market Master
                                                   +-> AI Trading Master
```

## Platform strategy

- Core contract / normalization / REST adapter: cross-platform.
- Kiwoom OpenAPI+ adapter: isolated Windows-only gateway.
- Windows dependency must not leak into Market Master or Trading Master.
- Raw high-frequency tick/order-book data stays local by default.
- GitHub stores code, schemas, field maps, tests, compact validation artifacts and sanitized journals only.

## v0.1 status

- Project architecture: INITIAL
- Data contract: INITIAL
- Field registry: INITIAL VERIFIED SUBSET
- REST adapter: NOT IMPLEMENTED
- OpenAPI+ production adapter: NOT IMPLEMENTED
- Data Quality Gate: SPEC ONLY
- Execution/order path: DISABLED / NOT AUTHORIZED
