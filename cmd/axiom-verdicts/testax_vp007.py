#!/usr/bin/env python3
"""
TestAX_VP007: Mixed-verdict equation collisions stay the six WireGuard families.

A normalized-equation collision with disagreeing verdicts is a hold, not a
merge. Fail if the family set drifts or if a VERIFIED verdict is copied onto
the DISPUTED/UNCERTAIN peer.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from testax_lib import (
    MIXED_VERDICT_FAMILIES,
    PINNED_P0_VERDICTS,
    add_common_args,
    classify_corpus,
    exit_fail,
    exit_pass,
    load_corpus,
    resolve_corpus_path,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="VP-007: Mixed-verdict equation collisions")
    add_common_args(parser)
    args = parser.parse_args()
    corpus_path = Path(args.corpus or resolve_corpus_path())
    axioms = load_corpus(str(corpus_path))
    classified = classify_corpus(axioms, root=corpus_path.parent)
    by_id = {row["id"]: row for row in axioms}
    errors: list[str] = []

    observed = []
    for group in classified["mixed_verdict_groups"]:
        ids = tuple(item["id"] for item in group)
        observed.append(ids)
        verdicts = {item["verdict"] for item in group}
        if len(verdicts) < 2:
            errors.append(f"group {ids} no longer mixed")

    expected = set(MIXED_VERDICT_FAMILIES)
    # groups are unordered pairs
    observed_pairs = {tuple(sorted(ids)) for ids in observed}
    expected_pairs = {tuple(sorted(pair)) for pair in expected}
    extra = observed_pairs - expected_pairs
    missing = expected_pairs - observed_pairs
    if extra:
        errors.append(f"new mixed-verdict families: {sorted(extra)}")
    if missing:
        errors.append(f"missing mixed-verdict families: {sorted(missing)}")

    for verified_id, held_id in MIXED_VERDICT_FAMILIES:
        for record_id in (verified_id, held_id):
            actual = by_id.get(record_id, {}).get("verdict")
            pinned = PINNED_P0_VERDICTS[record_id]
            if actual != pinned:
                errors.append(f"{record_id} verdict {actual!r} != pinned {pinned!r} (no silent promotion)")

    if args.verbose:
        print(f"  mixed groups={len(observed)}")
    if errors:
        exit_fail(f"VP-007: {len(errors)} mixed-verdict freeze violation(s)", errors)
    exit_pass("VP-007: six WireGuard mixed-verdict families unchanged; no promotion")


if __name__ == "__main__":
    main()
