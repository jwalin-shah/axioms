# TestAX Gate Infrastructure — cmd/axiom-verdicts/

## Purpose

This directory contains the TestAX gate infrastructure for the axioms corpus.
These gates verify the integrity of the corpus and serve as templates for
codebase-level verification of individual axioms.

## Architecture

The gates are Python scripts because the axioms corpus is a Python/JSON knowledge
base. Each gate is independently runnable and fails closed (exit non-zero on
failure).

### Directory Layout

```
cmd/axiom-verdicts/
  __init__.py           # Package marker
  testax_lib.py         # Shared utilities (corpus loading, verdict helpers)
  testax_vp001.py       # VP-001: Every verdict names an axiom that exists
  testax_vp002.py       # VP-002: Every verdict is from a closed vocabulary
  testax_vp003.py       # VP-003: A dispute must have a stated reason
  testax_vp004.py       # VP-004: Coverage check — fail closed
  testax_vp005.py       # VP-005: Idempotent merge
  testax_vp006.py       # VP-006: Pinned integrity ledger readback
  testax_vp007.py       # VP-007: Mixed-verdict equation collision freeze
  testax_vp008.py       # VP-008: Source-path and locator pins
  testax_vp009.py       # VP-009: P0 hold freeze
  audit_integrity.py    # Classifier + review-batch writer (does not mutate axioms.json)
  lane2_candidates.py   # Lane 2 redis/locator/falsification evidence (no canon writes)
  pinned_integrity_v1.json
  testax_template.py    # Template for new TestAX gates
  run_all.sh            # Unified runner
  README.md             # This file
```

## Running Gates

```bash
# Run a single gate
python3 cmd/axiom-verdicts/testax_vp001.py

# Run all gates
bash cmd/axiom-verdicts/run_all.sh

# Run against a specific corpus file
python3 cmd/axiom-verdicts/testax_vp001.py --corpus /path/to/axioms.json
```

## Gate Convention

| Property | Value |
|---|---|
| Exit code 0 | PASS — invariant holds |
| Exit code non-zero | FAIL — invariant violated, details on stderr |
| Argument `--corpus` | Override path to axioms.json (default: `axioms.json` in repo root) |
| Argument `--verbose` | Print detailed pass/fail per axiom |

## VP Gates Summary

| Gate | Invariant | What It Checks |
|---|---|---|
| VP-001 | ∀v ∈ V: v.id ∈ ids(A) | Every axiom has a unique, non-empty ID |
| VP-002 | ∀v ∈ V: v.verdict ∈ {VERIFIED, DISPUTED, UNCERTAIN, DUPLICATE} | Closed vocabulary |
| VP-003 | ∀v ∈ V: v.verdict = DISPUTED → v.discrepancy ≠ "" | Dispute has a stated reason |
| VP-004 | coverage(A) ≥ 1.0 | Fail closed when verification is incomplete |
| VP-005 | merge(merge(A, V), V) = merge(A, V) | Idempotent merge |
| VP-006 | ledger(A) = ledger(obs-58c5bb3a1fcc) | Recompute 12-bit flags; match pinned hex/FNV/blob |
| VP-007 | mixed-verdict families = 6 WG pairs | Do not copy VERIFIED onto DISPUTED/UNCERTAIN peers |
| VP-008 | unresolved source_file = redis-invariants.json×69 | Source-path + structured-locator pins |
| VP-009 | P0 holds keep pinned verdicts | No silent promotion of the 16-record hold list |

Integrity batches (candidates only, not canon):

```bash
python3 cmd/axiom-verdicts/audit_integrity.py --write-run runs/track-c-20261207
python3 cmd/axiom-verdicts/audit_integrity.py --write-lane2 runs/track-c-lane2-20261207
cd cmd/axiom-verdicts && python3 -m unittest -q test_integrity_audit.py
```

Lane 2 continues Track C without mutating `axioms.json`: redis source-path evidence
(including an out-of-tree orbit file join), locator cache links as evidence-only,
and documentation of the 19 blocked planning falsification IDs.

## TestAX Template

See `testax_template.py` for the skeleton used to create L3 (executable) gates
that prove an axiom holds for a specific codebase.

## Verification Levels

- **L1 (Mechanical)**: Regex scan for extraction damage — `axioms/scan-damage.py`
- **L2 (Source)**: Adversarial agent compares equation to source text
- **L3 (Executable)**: A TestAX gate that PASSES on correct code and FAILS on
  deliberately broken code. This is the only level that proves anything.