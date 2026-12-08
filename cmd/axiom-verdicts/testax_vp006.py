#!/usr/bin/env python3
"""
TestAX_VP006: Pinned integrity ledger readback.

The 2026-12-05 12-bit ledger (obs-58c5bb3a1fcc / CKPT-45ea50a2622d) must
recompute byte-for-byte from the live corpus. Fail closed on blob, count,
hex, or FNV drift. Does not change verdicts.
"""
from __future__ import annotations

import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_integrity import classify_corpus, compare_to_pin, corpus_identity, load_pin
from testax_lib import add_common_args, exit_fail, exit_pass, load_corpus, resolve_corpus_path
import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="VP-006: Pinned integrity ledger readback")
    add_common_args(parser)
    args = parser.parse_args()
    corpus_path = Path(args.corpus or resolve_corpus_path())
    axioms = load_corpus(str(corpus_path))
    classified = classify_corpus(axioms, root=corpus_path.parent)
    identity = corpus_identity(corpus_path)
    pin = load_pin()
    comparison = compare_to_pin(classified, pin, identity)
    errors = [name for name, ok in comparison.items() if name.endswith("_match") and not ok]
    if args.verbose:
        print(f"  blob={identity['git_blob_sha1']} fnv={classified['ledger_fnv1a32']}")
        print(f"  comparison={comparison}")
    if errors:
        exit_fail(
            f"VP-006: integrity ledger drift on {errors}",
            [f"{k}={comparison[k]}" for k in comparison],
        )
    exit_pass(
        f"VP-006: ledger readback matches {pin.get('checkpoint_id')} "
        f"({classified['records']} records, fnv={classified['ledger_fnv1a32']})"
    )


if __name__ == "__main__":
    main()
