#!/usr/bin/env python3
"""
TestAX_VP008: Explicit source_file resolution pin.

457 labels resolve into source-cache; 69 remain redis-invariants.json.
Fail if the unresolved set drifts. Does not invent missing files.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from testax_lib import (
    FLAGS,
    add_common_args,
    classify_corpus,
    exit_fail,
    exit_pass,
    load_corpus,
    resolve_corpus_path,
)


PINNED_UNRESOLVED_LABEL = "redis-invariants.json"
PINNED_UNRESOLVED_COUNT = 69
PINNED_RESOLVED_COUNT = 457
PINNED_NO_LOCATOR = 1230


def main() -> None:
    parser = argparse.ArgumentParser(description="VP-008: Source path and locator pins")
    add_common_args(parser)
    args = parser.parse_args()
    corpus_path = Path(args.corpus or resolve_corpus_path())
    axioms = load_corpus(str(corpus_path))
    classified = classify_corpus(axioms, root=corpus_path.parent)
    errors: list[str] = []

    unresolved = [
        row for row in classified["rows"] if row["mask"] & FLAGS["EXPLICIT_FILE_UNRESOLVED"]
    ]
    resolved_count = classified["flag_counts"]["EXPLICIT_FILE_RESOLVED"]
    labels = Counter(row["source_file"] for row in unresolved)
    if resolved_count != PINNED_RESOLVED_COUNT:
        errors.append(f"resolved {resolved_count} != pinned {PINNED_RESOLVED_COUNT}")
    if len(unresolved) != PINNED_UNRESOLVED_COUNT:
        errors.append(f"unresolved {len(unresolved)} != pinned {PINNED_UNRESOLVED_COUNT}")
    if set(labels) != {PINNED_UNRESOLVED_LABEL}:
        errors.append(f"unresolved labels {dict(labels)} != {{{PINNED_UNRESOLVED_LABEL}}}")
    no_locator = classified["flag_counts"]["NO_STRUCTURED_LOCATOR"]
    if no_locator != PINNED_NO_LOCATOR:
        errors.append(f"no_structured_locator {no_locator} != pinned {PINNED_NO_LOCATOR}")

    if args.verbose:
        print(f"  resolved={resolved_count} unresolved={len(unresolved)} labels={dict(labels)}")
    if errors:
        exit_fail("VP-008: source-path / locator pin drift", errors)
    exit_pass(
        f"VP-008: {resolved_count} source files resolved; "
        f"{PINNED_UNRESOLVED_COUNT} still {PINNED_UNRESOLVED_LABEL}; "
        f"{no_locator} missing structured locators"
    )


if __name__ == "__main__":
    main()
