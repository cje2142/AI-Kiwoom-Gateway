# Features

Versioned feature definitions and calculations.

Current implementation:

- `microstructure-0.1.0`
- usage class: RESEARCH
- trade imbalance since continuity reset
- level-1 sequential OFI
- top-book imbalance
- microprice
- sequential open-interest delta
- descriptive price/OI position-flow state

No feature is CORE until validation promotes it.

Rules:

- never compute sequential features across RESET_REQUIRED/GAP_DETECTED
- never infer participant identity from microstructure
- price-dependent features require verified price-sign semantics
- no market/trading signals are produced here
