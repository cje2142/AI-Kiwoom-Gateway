# API Field Registry Policy v0.1

## Principle: validation first

The registry is not a list of signals that are automatically used by AI Market Master or AI Trading Master.

It is a source/field catalog used to answer:

1. Is the data actually exposed by the current Kiwoom interface?
2. Is the field definition, sign, unit and timestamp semantics verified?
3. Is the feed fresh and operationally reliable?
4. Does the derived feature add incremental return or stability after costs?
5. Is the information redundant with existing features?

Only after those checks may a field/feature be promoted to CORE.

## Usage classes

- UNASSESSED: source verified, economic/trading usefulness not yet validated
- CORE: prospectively validated and approved for official engine use
- CONTEXT: useful for interpretation/risk context but not a direct scoring input
- RESEARCH: under feature/alpha validation
- HOLD: source or semantics not sufficiently verified
- REJECT: tested and excluded for the current model/version

## Promotion path

```
Source verification
-> Data Quality validation
-> Feature definition
-> Standalone signal test
-> Incremental-value test
-> Regime/stability test
-> Cost/latency test
-> Prospective validation
-> CORE / CONTEXT / RESEARCH / REJECT
```

## Mandatory metadata

Each production field must ultimately record:

- source_channel
- api_or_tr / real_type
- native field or FID
- normalized field
- asset class
- unit
- sign convention
- sampling/event semantics
- source timestamp semantics
- missing rule
- stale threshold/rule
- verification status
- usage class
- consumer candidates
- notes / known limitations

Unknown native mappings must remain explicit and may not be guessed.

## Anti-overfitting rule

A field is not promoted because it looks useful or because an in-sample backtest is profitable.

Promotion requires evidence of incremental value relative to the current baseline and must include drawdown/stability metrics.

## Redundancy rule

Highly related inputs such as execution strength, signed volume and trade imbalance must be tested for overlap before simultaneous weighting.

## Missing participant identity

Aggregate futures microstructure must never be relabeled as foreign/institution futures flow.

If participant identity is not exposed by a verified source, the field remains MISSING/HOLD and any proxy is stored under a separate feature name.
