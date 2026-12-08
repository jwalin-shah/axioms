#!/usr/bin/env python3
"""
TestAX_VP009: P0 hold freeze.

The 16 P0 IDs from obs-58c5bb3a1fcc must remain present with their pinned
verdicts. This gate fails if a hold disappears or is silently promoted.
It never writes axioms.json.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_integrity import p0_verdict_freeze
from testax_lib import (
    LOGICAL_COUNTEREXAMPLE_IDS,
    P0_HOLD_IDS,
    add_common_args,
    classify_corpus,
    exit_fail,
    exit_pass,
    load_corpus,
    resolve_corpus_path,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="VP-009: P0 hold freeze")
    add_common_args(parser)
    args = parser.parse_args()
    corpus_path = Path(args.corpus or resolve_corpus_path())
    axioms = load_corpus(str(corpus_path))
    classified = classify_corpus(axioms, root=corpus_path.parent)
    freeze = p0_verdict_freeze(axioms)
    errors: list[str] = []
    if freeze["missing_ids"]:
        errors.append(f"missing P0 ids: {freeze['missing_ids']}")
    if freeze["verdict_drift"]:
        errors.append(f"verdict drift: {freeze['verdict_drift']}")
    observed = set(classified["p0_ids"])
    if observed != set(P0_HOLD_IDS):
        errors.append(f"P0 set drift extra={sorted(observed-P0_HOLD_IDS)} missing={sorted(P0_HOLD_IDS-observed)}")
    logical_flagged = {
        row["id"] for row in classified["rows"] if "KNOWN_LOGICAL_COUNTEREXAMPLE" in row["flags"]
    }
    if logical_flagged != set(LOGICAL_COUNTEREXAMPLE_IDS):
        errors.append(f"logical counterexample set drift: {sorted(logical_flagged)}")
    if args.verbose:
        print(f"  p0={sorted(observed)}")
        print(f"  freeze={freeze}")
    if errors:
        exit_fail("VP-009: P0 hold freeze violated", errors)
    exit_pass(
        f"VP-009: {len(P0_HOLD_IDS)} P0 holds present with pinned verdicts; "
        "none promoted"
    )


if __name__ == "__main__":
    main()
