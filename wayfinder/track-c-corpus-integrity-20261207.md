# Track C — Axioms corpus integrity (2026-12-07)

## Destination

Reproduce CKPT-45ea50a2622d against the live corpus, keep P0 holds unpromoted, and emit source-linked repair *candidates* with validators.

## Findings

- Live `axioms.json` blob `e440944b685f4d143989097d0d6459b7723df67c` matches the 2026-12-05 pin (2214 records).
- 12-bit ledger recomputes with FNV-1a `304e9256`.
- Review queue: P0=16, P1=220, P2=69, P3=274, P4=1069, P5=7, P6=559.

## Decisions

- Extend `cmd/axiom-verdicts` (VP-006..009) rather than a new registry.
- Candidates live under `runs/track-c-20261207/`; never merged into `axioms.json` by this track.

## Not yet specified

- Owner admission of locator/source_file candidate overlays.
- Re-read of planning-sheet falsifier statements.

## Out of scope

LifeOps control plane, standing mandate, deploy, spend, verdict promotion.
