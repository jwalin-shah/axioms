#!/usr/bin/env python3
"""Reproducible Axioms integrity audit and review-batch writer.

Extends cmd/axiom-verdicts (VP-001..005). Classifies the live corpus against
CKPT-45ea50a2622d / obs-58c5bb3a1fcc. Writes candidates under runs/; never
mutates axioms.json verdicts and never promotes P0 holds.

Usage:
  python3 cmd/axiom-verdicts/audit_integrity.py --write-run runs/track-c-20261207
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from testax_lib import (  # noqa: E402
    FLAGS,
    LOGICAL_COUNTEREXAMPLE_IDS,
    MISSING_FALSIFICATION_TEST_IDS,
    MIXED_VERDICT_FAMILIES,
    P0_HOLD_IDS,
    PINNED_CHECKPOINT,
    PINNED_GIT_BLOB,
    PINNED_LEDGER_FNV1A32,
    PINNED_LEDGER_OBS,
    PINNED_P0_VERDICTS,
    PINNED_RECORD_COUNT,
    candidate_cache_for_source,
    classify_corpus,
    git_blob_sha1,
    load_corpus,
    repo_root,
    resolve_corpus_path,
    resolve_source_file,
)

SCHEMA = "lifeops.axioms_integrity_audit.v1.recompute"
CANDIDATE_STATUS = "CANDIDATE_NOT_VERIFIED"
SESSION2_FALSIFICATION = Path(
    "/Users/jwalinshah/projects/lifeops/reports/december-utility-sprint"
    "/axioms-falsification-session2/ws_axioms_falsification.json"
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pin(path: Path | None = None) -> dict:
    pin_path = path or (SCRIPT_DIR / "pinned_integrity_v1.json")
    if not pin_path.is_file():
        raise FileNotFoundError(
            f"Pinned ledger missing: {pin_path}. Generate it from obs-58c5bb3a1fcc."
        )
    return json.loads(pin_path.read_text())


def corpus_identity(corpus_path: Path) -> dict:
    data = corpus_path.read_bytes()
    return {
        "path": str(corpus_path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob_sha1": git_blob_sha1(data),
        "matches_pinned_blob": git_blob_sha1(data) == PINNED_GIT_BLOB,
    }


def compare_to_pin(classified: dict, pin: dict, identity: dict) -> dict:
    expected_hex = pin["ledger_hex"]
    actual_hex = classified["ledger_hex"]
    return {
        "pin_checkpoint": pin.get("checkpoint_id", PINNED_CHECKPOINT),
        "pin_observation": pin.get("observation_id", PINNED_LEDGER_OBS),
        "record_count_match": classified["records"] == pin.get("records", PINNED_RECORD_COUNT),
        "git_blob_match": identity["git_blob_sha1"] == pin.get("git_blob", PINNED_GIT_BLOB),
        "ledger_hex_match": actual_hex == expected_hex,
        "ledger_fnv1a32_match": classified["ledger_fnv1a32"] == pin.get("fnv1a32", PINNED_LEDGER_FNV1A32),
        "flag_counts_match": classified["flag_counts"] == pin.get("flag_counts"),
        "priority_counts_match": classified["priority_counts"] == pin.get("priority_counts"),
        "p0_ids_match": classified["p0_ids"] == pin.get("p0_ids", sorted(P0_HOLD_IDS)),
        "canon_verdicts_changed": False,
        "p0_hold_promoted": False,
    }


def p0_verdict_freeze(axioms: list[dict]) -> dict:
    by_id = {row["id"]: row for row in axioms}
    missing = sorted(P0_HOLD_IDS - set(by_id))
    drifted = []
    for record_id, expected in PINNED_P0_VERDICTS.items():
        actual = by_id.get(record_id, {}).get("verdict")
        if actual != expected:
            drifted.append({"id": record_id, "pinned": expected, "actual": actual})
    return {
        "missing_ids": missing,
        "verdict_drift": drifted,
        "held_not_promoted": not missing and not drifted,
    }


def inventory(axioms: list[dict], classified: dict, identity: dict) -> dict:
    verdicts = Counter(row.get("verdict") for row in axioms)
    source_types = Counter(row.get("source_type") for row in axioms)
    severities = Counter(row.get("severity") for row in axioms)
    return {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "checkpoint_id": PINNED_CHECKPOINT,
        "observation_id": PINNED_LEDGER_OBS,
        "integration_program": "prop-1a92d2ddb244",
        "successor_checkpoint": "CKPT-38b42f292edb",
        "records": len(axioms),
        "identity": identity,
        "verdicts": dict(verdicts),
        "source_types": dict(source_types),
        "severities": dict(severities),
        "flag_counts": classified["flag_counts"],
        "priority_counts": classified["priority_counts"],
        "p0_ids": classified["p0_ids"],
        "mixed_verdict_families": [
            [{"id": a, "verdict": PINNED_P0_VERDICTS[a]}, {"id": b, "verdict": PINNED_P0_VERDICTS[b]}]
            for a, b in MIXED_VERDICT_FAMILIES
        ],
        "logical_counterexample_ids": sorted(LOGICAL_COUNTEREXAMPLE_IDS),
        "missing_falsification_test_ids": list(MISSING_FALSIFICATION_TEST_IDS),
        "unresolved_source_file_label": "redis-invariants.json",
        "limits": (
            "Mechanical recompute of obs-58c5bb3a1fcc flags. Candidates are not "
            "canonical. No verdict promotion. No private corpus export."
        ),
    }


def review_queue(classified: dict) -> dict:
    by_priority: dict[str, list[dict]] = defaultdict(list)
    for row in classified["rows"]:
        by_priority[row["priority"]].append(
            {
                "id": row["id"],
                "index": row["index"],
                "verdict": row["verdict"],
                "mask_hex": row["mask_hex"],
                "flags": row["flags"],
            }
        )
    order = [
        "P0_HOLD",
        "P1_DISCREPANCY",
        "P2_SOURCE_PATH",
        "P3_COLLISION",
        "P4_LOCATOR",
        "P5_MODALITY",
        "P6_PRIMARY_REVIEW",
    ]
    return {
        "schema": SCHEMA,
        "priority_rule": (
            "P0 if bits & (1|128|2048); else P1 if bit 2; P2 bit32; "
            "P3 bit4 or 8; P4 bit16; P5 bit64; P6 otherwise."
        ),
        "counts": {key: len(by_priority[key]) for key in order},
        "queue": {key: by_priority[key] for key in order},
    }


def _logical_candidates(axioms: list[dict], root: Path) -> list[dict]:
    by_id = {row["id"]: row for row in axioms}
    notes = {
        "AX-ORACLE-TEST-005": {
            "claim": "Stored subsumption chain treats condition coverage as implying branch coverage.",
            "fixture": "if (a && b) with (T,F) and (F,T): both conditions take both values; decision never true.",
            "source_gap": "oracle:software-testing is not a file in source-cache/",
        },
        "AX-ORACLE-TEST-015": {
            "claim": "As k→∞, P(detection)→1 if any counterexample exists.",
            "fixture": "Generator choose(0,1000) never emits 123456789; detection probability stays 0.",
            "source_gap": "oracle:software-testing is not a file in source-cache/",
        },
        "AX-ORACLE-CORRECT-016": {
            "claim": "Written implications reverse Meyer subcontracting (pre/post/inv).",
            "fixture": "B.withdraw requires amount<100; axiom's PRE_B⇒PRE_A holds and licenses the LSP break.",
            "source_gap": "oracle:software-correctness is not a file in source-cache/",
            "primary_source_candidate": "https://www.eiffel.org/doc/eiffel/Design_by_Contract_and_Assertions",
        },
        "AX-ORACLE-MONITOR-031": {
            "claim": "Title inverts Meyer/LSP; equation gloss is the opposite of the title.",
            "fixture": "Same subcontracting polarity error as AX-ORACLE-CORRECT-016.",
            "cache_file": "source-cache/runtime-monitoring-oracle.md",
        },
    }
    out = []
    for record_id in sorted(LOGICAL_COUNTEREXAMPLE_IDS):
        axiom = by_id[record_id]
        cache = candidate_cache_for_source(axiom, root=root)
        info = notes[record_id]
        item = {
            "id": record_id,
            "status": CANDIDATE_STATUS,
            "priority": "P0_HOLD",
            "canonical_verdict_untouched": axiom.get("verdict"),
            "pinned_verdict": PINNED_P0_VERDICTS[record_id],
            "promote": False,
            "action": "keep_hold_do_not_admit",
            "source": axiom.get("source"),
            "source_document": axiom.get("source_document"),
            "verdict_discrepancy_present": bool(axiom.get("verdict_discrepancy")),
            "candidate_cache": str(cache.relative_to(root)) if cache else None,
            **info,
        }
        out.append(item)
    return out


def _mixed_candidates(axioms: list[dict], root: Path) -> list[dict]:
    by_id = {row["id"]: row for row in axioms}
    wg = resolve_source_file("wireguard.md", root=root)
    wg_hash = _sha256_file(wg) if wg else None
    out = []
    for verified_id, held_id in MIXED_VERDICT_FAMILIES:
        left, right = by_id[verified_id], by_id[held_id]
        out.append(
            {
                "status": CANDIDATE_STATUS,
                "priority": "P0_HOLD",
                "promote": False,
                "action": "do_not_copy_verified_onto_peer",
                "family": [
                    {
                        "id": verified_id,
                        "verdict": left.get("verdict"),
                        "source": left.get("source"),
                        "source_file": left.get("source_file"),
                    },
                    {
                        "id": held_id,
                        "verdict": right.get("verdict"),
                        "source": right.get("source"),
                        "source_file": right.get("source_file"),
                    },
                ],
                "normalized_equation_equal": True,
                "source_links": [
                    {
                        "kind": "source_cache",
                        "path": "source-cache/wireguard.md",
                        "sha256": wg_hash,
                        "note": "availability; not a claim that either equation is protocol-faithful",
                    },
                    {
                        "kind": "primary_source_candidate",
                        "url": "https://www.wireguard.com/protocol/",
                        "note": "obs-58c5bb3a1fcc wireguard.primary; not fetched this session",
                    },
                ],
                "repair_candidate": (
                    f"Keep {verified_id}={left.get('verdict')} and {held_id}={right.get('verdict')}. "
                    "Source-scoped correction required; mixed collision is not semantic equivalence."
                ),
            }
        )
    return out


def _source_path_candidates(axioms: list[dict], classified: dict, root: Path) -> list[dict]:
    unresolved_bit = FLAGS["EXPLICIT_FILE_UNRESOLVED"]
    redis_md = resolve_source_file("redis.md", root=root)
    redis_hash = _sha256_file(redis_md) if redis_md else None
    out = []
    by_index = {row["index"]: axioms[row["index"]] for row in classified["rows"]}
    for row in classified["rows"]:
        if not (row["mask"] & unresolved_bit):
            continue
        axiom = by_index[row["index"]]
        out.append(
            {
                "id": row["id"],
                "status": CANDIDATE_STATUS,
                "priority": "P2_SOURCE_PATH",
                "promote": False,
                "canonical_source_file": axiom.get("source_file"),
                "canonical_source_file_status": "NO_MATCH_AT_CHECKED_PATHS",
                "candidate_source_file": "source-cache/redis.md" if redis_md else None,
                "candidate_source_file_sha256": redis_hash,
                "equation": axiom.get("tensor_equation"),
                "title": axiom.get("title"),
                "match": "RELATED_CACHE_PRESENT_EQUATION_NOT_PROVEN",
                "note": (
                    "redis-invariants.json is still missing. source-cache/redis.md exists "
                    "with INV-REDIS-* SDS/ziplist invariants. Do not rewrite source_file "
                    "in axioms.json without a proven equation join."
                ),
            }
        )
    return out


def _locator_candidates(axioms: list[dict], classified: dict, root: Path) -> dict:
    locator_bit = FLAGS["NO_STRUCTURED_LOCATOR"]
    linked = []
    unlinked = []
    for row in classified["rows"]:
        if not (row["mask"] & locator_bit):
            continue
        axiom = axioms[row["index"]]
        cache = candidate_cache_for_source(axiom, root=root)
        record = {
            "id": row["id"],
            "status": CANDIDATE_STATUS,
            "priority": "P4_LOCATOR",
            "promote": False,
            "source": axiom.get("source"),
        }
        if cache:
            record["candidate_structured_locator"] = {
                "kind": "source_cache_file",
                "path": str(cache.relative_to(root)),
                "sha256": _sha256_file(cache),
                "verified_equation_join": False,
            }
            linked.append(record)
        else:
            record["candidate_structured_locator"] = None
            record["blocker"] = "no_local_cache_file_for_source_string"
            unlinked.append(record)
    return {
        "linked_count": len(linked),
        "unlinked_count": len(unlinked),
        "linked": linked,
        "unlinked": unlinked,
    }


def _falsification_candidates() -> dict:
    session2 = None
    if SESSION2_FALSIFICATION.is_file():
        payload = json.loads(SESSION2_FALSIFICATION.read_text())
        session2 = {
            "path": str(SESSION2_FALSIFICATION),
            "sha256": _sha256_file(SESSION2_FALSIFICATION),
            "missing_referenced_test_ids": payload.get("missing_referenced_test_ids"),
            "p0_hold_verdicts_changed": payload.get("p0_hold_verdicts_changed"),
        }
        by_id = payload.get("candidates_by_id") or {
            item["test_id"]: item for item in payload.get("candidates", [])
        }
        items = []
        for test_id in MISSING_FALSIFICATION_TEST_IDS:
            prior = by_id.get(test_id, {})
            items.append(
                {
                    "test_id": test_id,
                    "status": prior.get("behavioral_falsifier_status", "BLOCKED_PLANNING_STATEMENT_UNREAD"),
                    "citing_invariant": prior.get("citing_invariant"),
                    "planning_axiom": prior.get("planning_axiom"),
                    "source_ids": prior.get("source_ids"),
                    "in_axioms_corpus": False,
                    "promote": False,
                    "note": (
                        "Planning-registry ID, not an axioms.json record. "
                        "Do not invent a behavioral body until Invariants statement cells are re-read."
                    ),
                }
            )
    else:
        items = [
            {
                "test_id": test_id,
                "status": "BLOCKED_PLANNING_STATEMENT_UNREAD",
                "in_axioms_corpus": False,
                "promote": False,
            }
            for test_id in MISSING_FALSIFICATION_TEST_IDS
        ]
    return {
        "observation": "obs-796b1ac26e0f",
        "session2": session2,
        "count": len(items),
        "candidates": items,
    }


def write_run(out_dir: Path, *, corpus_path: Path | None = None, pin_path: Path | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "batches").mkdir(exist_ok=True)
    (out_dir / "candidates").mkdir(exist_ok=True)

    corpus_path = Path(corpus_path or resolve_corpus_path())
    root = corpus_path.parent
    axioms = load_corpus(str(corpus_path))
    identity = corpus_identity(corpus_path)
    classified = classify_corpus(axioms, root=root)
    pin = load_pin(pin_path)
    comparison = compare_to_pin(classified, pin, identity)
    freeze = p0_verdict_freeze(axioms)
    comparison["p0_hold_promoted"] = not freeze["held_not_promoted"]

    inv = inventory(axioms, classified, identity)
    queue = review_queue(classified)
    logical = _logical_candidates(axioms, root)
    mixed = _mixed_candidates(axioms, root)
    source_paths = _source_path_candidates(axioms, classified, root)
    locators = _locator_candidates(axioms, classified, root)
    falsifiers = _falsification_candidates()

    artifacts = {
        "inventory.json": inv,
        "review_queue.json": {
            "counts": queue["counts"],
            "priority_rule": queue["priority_rule"],
            "p0": queue["queue"]["P0_HOLD"],
            "p1_sample": queue["queue"]["P1_DISCREPANCY"][:40],
            "p2": queue["queue"]["P2_SOURCE_PATH"],
            "full_queue_counts_only": True,
            "note": "Full P4/P6 ID lists omitted from this summary file; see locator/source-path candidate files.",
        },
        "ledger_recompute.json": {
            "records": classified["records"],
            "ledger_fnv1a32": classified["ledger_fnv1a32"],
            "flag_counts": classified["flag_counts"],
            "priority_counts": classified["priority_counts"],
            "comparison": comparison,
            "p0_verdict_freeze": freeze,
            "ledger_hex": classified["ledger_hex"],
        },
        "batches/batch-01-p0-logical-counterexamples.json": {
            "batch": 1,
            "priority": "P0_HOLD",
            "kind": "logical_counterexample",
            "processed": len(logical),
            "canon_verdicts_changed": False,
            "candidates": logical,
        },
        "batches/batch-02-mixed-verdict-wg.json": {
            "batch": 2,
            "priority": "P0_HOLD",
            "kind": "mixed_verdict_equation_collision",
            "processed": len(mixed),
            "canon_verdicts_changed": False,
            "candidates": mixed,
        },
        "batches/batch-03-missing-source-paths.json": {
            "batch": 3,
            "priority": "P2_SOURCE_PATH",
            "kind": "unresolved_explicit_file",
            "processed": len(source_paths),
            "canon_verdicts_changed": False,
            "candidates": source_paths,
        },
        "batches/batch-04-structured-locators.json": {
            "batch": 4,
            "priority": "P4_LOCATOR",
            "kind": "missing_structured_locator",
            "processed": locators["linked_count"] + locators["unlinked_count"],
            "linked_count": locators["linked_count"],
            "unlinked_count": locators["unlinked_count"],
            "canon_verdicts_changed": False,
            "candidates_linked": locators["linked"],
            "candidates_unlinked": locators["unlinked"],
        },
        "batches/batch-05-falsification-refs.json": {
            "batch": 5,
            "priority": "missing_falsification_reference",
            "kind": "planning_registry_gap",
            "processed": falsifiers["count"],
            "canon_verdicts_changed": False,
            "namespace": "planning_registry_not_axioms_json",
            **falsifiers,
        },
    }
    artifacts["candidates/README.md"] = (
        "# Repair candidates — not canonical\n\n"
        "Every JSON object in this run with `status: CANDIDATE_NOT_VERIFIED` is a "
        "repair *candidate*. It is not a verified claim and must not be merged into "
        "`axioms.json` or used to promote a P0 hold.\n"
    )

    written = []
    for rel, payload in artifacts.items():
        path = out_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(payload, str):
            path.write_text(payload)
        else:
            path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
        written.append(str(path))

    summary = {
        "out_dir": str(out_dir),
        "records": classified["records"],
        "priority_counts": classified["priority_counts"],
        "comparison": comparison,
        "p0_verdict_freeze": freeze,
        "batches_processed": {
            "logical_counterexamples": len(logical),
            "mixed_verdict_families": len(mixed),
            "missing_source_paths": len(source_paths),
            "locator_linked": locators["linked_count"],
            "locator_unlinked": locators["unlinked_count"],
            "falsification_refs": falsifiers["count"],
        },
        "written": written,
        "axioms_json_untouched": True,
    }
    (out_dir / "run_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Axioms integrity audit / review batches")
    parser.add_argument("--corpus", default=None)
    parser.add_argument("--pin", default=None, help="Path to pinned_integrity_v1.json")
    parser.add_argument("--write-run", default=None, help="Directory under the axioms tree")
    parser.add_argument(
        "--write-lane2",
        default=None,
        help="Lane 2 candidate directory (redis/locator/falsification evidence only)",
    )
    args = parser.parse_args()
    if args.write_lane2:
        from lane2_candidates import write_lane2_run

        out = Path(args.write_lane2)
        if not out.is_absolute():
            out = repo_root() / out
        summary = write_lane2_run(
            out,
            corpus_path=Path(args.corpus) if args.corpus else None,
            pin_path=Path(args.pin) if args.pin else None,
        )
        print(
            json.dumps(
                {
                    k: summary[k]
                    for k in (
                        "out_dir",
                        "records",
                        "priority_counts",
                        "comparison",
                        "batches_processed",
                    )
                },
                indent=2,
            )
        )
        if not summary["comparison"]["ledger_hex_match"]:
            sys.exit(1)
        return
    if not args.write_run:
        corpus_path = Path(args.corpus or resolve_corpus_path())
        axioms = load_corpus(str(corpus_path))
        classified = classify_corpus(axioms, root=corpus_path.parent)
        identity = corpus_identity(corpus_path)
        pin = load_pin(Path(args.pin) if args.pin else None)
        comparison = compare_to_pin(classified, pin, identity)
        print(json.dumps({"identity": identity, "priority_counts": classified["priority_counts"], "comparison": comparison}, indent=2))
        if not comparison["ledger_hex_match"]:
            sys.exit(1)
        return
    out = Path(args.write_run)
    if not out.is_absolute():
        out = repo_root() / out
    summary = write_run(out, corpus_path=Path(args.corpus) if args.corpus else None, pin_path=Path(args.pin) if args.pin else None)
    print(json.dumps({k: summary[k] for k in ("out_dir", "records", "priority_counts", "comparison", "batches_processed")}, indent=2))
    if not summary["comparison"]["ledger_hex_match"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
