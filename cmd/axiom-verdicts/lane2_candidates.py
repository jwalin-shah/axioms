#!/usr/bin/env python3
"""Lane 2 candidate processor — owner-operated, no canonical writes.

Continues Track C (runs/track-c-20261207) for three remaining batches:
  1. missing redis source-path candidates
  2. locator candidates that are evidence-only
  3. blocked falsification-ID documentation

Never mutates axioms.json. Never promotes P0 holds. Orbit/redis.md joins
are availability/equation-string evidence, not primary-source fidelity.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from audit_integrity import (
    CANDIDATE_STATUS,
    SESSION2_FALSIFICATION,
    _sha256_file,
    compare_to_pin,
    corpus_identity,
    inventory,
    load_pin,
    p0_verdict_freeze,
)
from testax_lib import (
    FLAGS,
    MISSING_FALSIFICATION_TEST_IDS,
    PINNED_GIT_BLOB,
    PINNED_RECORD_COUNT,
    candidate_cache_for_source,
    classify_corpus,
    load_corpus,
    resolve_corpus_path,
    resolve_source_file,
)

LANE2_SCHEMA = "lifeops.axioms_integrity_audit.v1.lane2"
TRACK_C_PREDECESSOR = "runs/track-c-20261207"
ORBIT_REDIS_CANDIDATE = Path("/Users/jwalinshah/projects/orbit/redis-invariants.json")
AXIOMS_TREE_REDIS_LABEL = "redis-invariants.json"

REDIS_MD_INV_RE = re.compile(
    r"^### (INV-REDIS-\d+): ([^\n]+)\n\*\*Core Invariant:\*\*\n```\n(.*?)\n```",
    re.M | re.S,
)
TITLE_CODE_RE = re.compile(r"^([A-Z]+-\d+)")
TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*|[0-9]+")
TOKEN_STOP = frozenset({"the", "and", "for", "from", "with", "that", "this", "are", "not"})

REDIS_FAMILY_TO_INV = {
    "SDS": ("INV-REDIS-001", "INV-REDIS-005"),
    "ZIPL": ("INV-REDIS-006", "INV-REDIS-008"),
    "SKIP": ("INV-REDIS-009", "INV-REDIS-011"),
    "DICT": ("INV-REDIS-012", "INV-REDIS-014"),
    "INTSET": ("INV-REDIS-015", "INV-REDIS-016"),
    "RDB": ("INV-REDIS-017", "INV-REDIS-018"),
    "AOF": ("INV-REDIS-019", "INV-REDIS-020"),
    "REPL": ("INV-REDIS-021", "INV-REDIS-022"),
    "EVICT": ("INV-REDIS-023", "INV-REDIS-024"),
    "TX": ("INV-REDIS-025", "INV-REDIS-026"),
}

CHECKED_REDIS_PATHS = (
    "redis-invariants.json",
    "source-cache/redis-invariants.json",
    "axioms/redis-invariants.json",
)


def _tokens(text: str) -> set[str]:
    return {
        tok.lower()
        for tok in TOKEN_RE.findall(text or "")
        if tok.lower() not in TOKEN_STOP and len(tok) > 1
    }


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def parse_redis_md(path: Path) -> list[dict]:
    text = path.read_text()
    out = []
    for match in REDIS_MD_INV_RE.finditer(text):
        out.append(
            {
                "id": match.group(1),
                "title": match.group(2).strip(),
                "equation": match.group(3).strip(),
            }
        )
    return out


def parse_orbit_redis(path: Path) -> dict:
    """Parse the out-of-tree orbit file. Not RFC JSON (raw newlines in strings)."""
    raw = path.read_bytes()
    payload = json.loads(raw.decode("utf-8"), strict=False)
    rows: list[dict] = []

    def walk(node, trail: list[str]) -> None:
        if isinstance(node, dict):
            if "id" in node and "equation" in node:
                rows.append(
                    {
                        "id": node["id"],
                        "equation": node["equation"],
                        "path": "/".join(trail),
                        "tier": node.get("tier"),
                    }
                )
                return
            for key, value in node.items():
                walk(value, trail + [key])
        elif isinstance(node, list):
            for item in node:
                walk(item, trail)

    walk(payload.get("invariants", {}), [])
    by_id = {row["id"]: row for row in rows}
    return {
        "path": str(path),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "parse": "json.loads(strict=False)",
        "parse_note": "File contains raw newlines inside JSON strings; RFC JSON parse fails.",
        "generated": (payload.get("meta") or {}).get("generated"),
        "invariant_count": len(rows),
        "ids": [row["id"] for row in rows],
        "by_id": by_id,
        "admitted_to_axioms_tree": False,
    }


def title_code(title: str | None) -> str | None:
    match = TITLE_CODE_RE.match((title or "").strip())
    return match.group(1) if match else None


def axioms_tree_redis_status(root: Path) -> dict:
    checked = []
    found = []
    for rel in CHECKED_REDIS_PATHS:
        path = root / rel
        exists = path.is_file()
        checked.append({"path": str(path), "exists": exists})
        if exists:
            found.append(str(path))
    resolved = resolve_source_file(AXIOMS_TREE_REDIS_LABEL, root=root)
    return {
        "label": AXIOMS_TREE_REDIS_LABEL,
        "resolved_in_axioms_tree": str(resolved) if resolved else None,
        "checked_paths": checked,
        "found": found,
        "status": "NO_MATCH_AT_CHECKED_PATHS" if not resolved else "RESOLVED",
    }


def redis_source_path_batch(axioms: list[dict], classified: dict, root: Path) -> dict:
    unresolved_bit = FLAGS["EXPLICIT_FILE_UNRESOLVED"]
    tree_status = axioms_tree_redis_status(root)
    redis_md = resolve_source_file("redis.md", root=root)
    redis_md_hash = _sha256_file(redis_md) if redis_md else None
    md_invariants = parse_redis_md(redis_md) if redis_md else []
    md_by_id = {item["id"]: item for item in md_invariants}
    md_tokens = {
        item["id"]: _tokens(item["equation"] + " " + item["title"]) for item in md_invariants
    }

    orbit = None
    if ORBIT_REDIS_CANDIDATE.is_file():
        orbit = parse_orbit_redis(ORBIT_REDIS_CANDIDATE)

    candidates = []
    exact = 0
    missing_code = 0
    equation_diff = 0
    for row in classified["rows"]:
        if not (row["mask"] & unresolved_bit):
            continue
        axiom = axioms[row["index"]]
        code = title_code(axiom.get("title"))
        equation = axiom.get("tensor_equation") or ""
        family = (code.split("-")[0] if code else None)

        orbit_join = None
        if orbit and code:
            src = orbit["by_id"].get(code)
            if src is None:
                missing_code += 1
                orbit_join = {
                    "code": code,
                    "equation_exact": False,
                    "status": "CODE_ABSENT_FROM_ORBIT_FILE",
                }
            elif src["equation"] == equation:
                exact += 1
                orbit_join = {
                    "code": code,
                    "path_in_file": src["path"],
                    "tier": src.get("tier"),
                    "equation_exact": True,
                    "status": "OUT_OF_TREE_CODE_AND_EQUATION_EXACT",
                }
            else:
                equation_diff += 1
                orbit_join = {
                    "code": code,
                    "path_in_file": src["path"],
                    "equation_exact": False,
                    "status": "CODE_MATCH_EQUATION_DIFFERS",
                }
        elif orbit:
            missing_code += 1
            orbit_join = {"code": code, "equation_exact": False, "status": "TITLE_CODE_UNPARSED"}

        related = None
        if md_invariants and family in REDIS_FAMILY_TO_INV:
            lo, hi = REDIS_FAMILY_TO_INV[family]
            pool = [item for item in md_invariants if lo <= item["id"] <= hi]
            ax_tokens = _tokens(equation)
            scored = []
            for item in pool:
                inter = ax_tokens & md_tokens[item["id"]]
                scored.append(
                    (
                        _jaccard(ax_tokens, md_tokens[item["id"]]),
                        len(inter),
                        item["id"],
                    )
                )
            scored.sort(reverse=True)
            best_j, best_n, best_id = scored[0]
            related = {
                "path": "source-cache/redis.md",
                "sha256": redis_md_hash,
                "family": family,
                "best_inv": best_id,
                "best_inv_title": md_by_id[best_id]["title"],
                "token_jaccard": round(best_j, 4),
                "token_intersection": best_n,
                "overlap_class": (
                    "LEXICAL_OVERLAP_UNPROVEN"
                    if best_j >= 0.25 or best_n >= 6
                    else "FAMILY_RELATED_LOW_OVERLAP"
                ),
                "verified_equation_join": False,
                "note": (
                    "source-cache/redis.md is a 30-invariant compression (INV-REDIS-001..030), "
                    "not a 1:1 stand-in for redis-invariants.json codes."
                ),
            }

        candidates.append(
            {
                "id": row["id"],
                "status": CANDIDATE_STATUS,
                "priority": "P2_SOURCE_PATH",
                "promote": False,
                "canonical_source_file": axiom.get("source_file"),
                "canonical_source_file_status": tree_status["status"],
                "title": axiom.get("title"),
                "title_code": code,
                "equation": equation,
                "orbit_candidate": orbit_join,
                "related_cache": related,
                "rewrite_source_file": False,
                "verified_primary_source_join": False,
                "note": (
                    "Out-of-tree orbit file may supply an exact code+equation string match. "
                    "Do not rewrite source_file in axioms.json. File is outside the axioms "
                    "tree, is not RFC JSON, and is not a proven join to Redis C sources."
                ),
            }
        )

    orbit_summary = None
    if orbit:
        ax_codes = {item["title_code"] for item in candidates if item.get("title_code")}
        orbit_codes = set(orbit["ids"])
        orbit_summary = {
            "path": orbit["path"],
            "sha256": orbit["sha256"],
            "bytes": orbit["bytes"],
            "parse": orbit["parse"],
            "parse_note": orbit["parse_note"],
            "generated": orbit["generated"],
            "invariant_count": orbit["invariant_count"],
            "admitted_to_axioms_tree": False,
            "exact_code_and_equation": exact,
            "code_match_equation_differs": equation_diff,
            "title_code_missing": missing_code,
            "orbit_codes_not_in_axioms_batch": sorted(orbit_codes - ax_codes),
            "axioms_codes_not_in_orbit": sorted(ax_codes - orbit_codes),
        }

    return {
        "batch": 6,
        "predecessor": f"{TRACK_C_PREDECESSOR}/batches/batch-03-missing-source-paths.json",
        "priority": "P2_SOURCE_PATH",
        "kind": "unresolved_explicit_file_evidence",
        "processed": len(candidates),
        "canon_verdicts_changed": False,
        "axioms_tree_source_file": tree_status,
        "orbit": orbit_summary,
        "related_cache_inv_count": len(md_invariants),
        "promote": False,
        "candidates": candidates,
    }


def locator_family(record_id: str, source: str) -> str:
    src = source or ""
    if record_id.startswith("AX-CLRS") or "CLRS" in src or "Adelson-Velsky" in src:
        return "CLRS_OR_AVL"
    if record_id.startswith("AX-TAOCP") or "TAOCP" in src:
        return "TAOCP"
    if record_id.startswith("AX-OKASAKI") or "Okasaki" in src:
        return "OKASAKI"
    if record_id.startswith("AX-SEDGEWICK") or "Sedgewick" in src or src.startswith("Pugh,"):
        return "SEDGEWICK_OR_PUGH"
    if src.startswith("doc:"):
        return "HOUSE_DOC"
    if src.startswith("primary:"):
        return "PRIMARY_LABEL"
    return "OTHER"


def locator_evidence_batch(axioms: list[dict], classified: dict, root: Path) -> dict:
    locator_bit = FLAGS["NO_STRUCTURED_LOCATOR"]
    linked_by_cache: dict[str, dict] = {}
    unlinked: list[dict] = []
    linked_count = 0
    for row in classified["rows"]:
        if not (row["mask"] & locator_bit):
            continue
        axiom = axioms[row["index"]]
        source = axiom.get("source") or ""
        cache = candidate_cache_for_source(axiom, root=root)
        if cache:
            rel = str(cache.relative_to(root))
            bucket = linked_by_cache.setdefault(
                rel,
                {
                    "path": rel,
                    "sha256": _sha256_file(cache),
                    "count": 0,
                    "evidence_only": True,
                    "verified_equation_join": False,
                    "kind": "source_cache_file_availability",
                },
            )
            bucket["count"] += 1
            linked_count += 1
        else:
            item = {
                "id": row["id"],
                "status": CANDIDATE_STATUS,
                "priority": "P4_LOCATOR",
                "promote": False,
                "source": source,
                "family": locator_family(row["id"], source),
                "candidate_structured_locator": None,
                "blocker": "no_local_cache_file_for_source_string",
                "evidence_only": True,
                "verified_equation_join": False,
            }
            if row["id"] == "AX-SYS-085":
                net = root / "source-cache" / "networking-research-oracle.md"
                item["filename_overlap"] = {
                    "path": "source-cache/networking-research-oracle.md" if net.is_file() else None,
                    "sha256": _sha256_file(net) if net.is_file() else None,
                    "source_string": source,
                    "record_title": axiom.get("title"),
                    "oracle_topic": "TCP/Jacobson/Clark/RFC 1122",
                    "join": "FILENAME_SUBSTRING_ONLY_CONTENT_DOES_NOT_MATCH",
                    "note": (
                        "Track C matcher did not link this source. A similarly named cache "
                        "file exists but covers TCP congestion, not RFC 2308 DNS NODATA. "
                        "Keep unlinked. Do not treat filename overlap as a locator."
                    ),
                }
            unlinked.append(item)

    families = Counter(item["family"] for item in unlinked)
    by_cache = sorted(linked_by_cache.values(), key=lambda item: (-item["count"], item["path"]))
    return {
        "batch": 7,
        "predecessor": f"{TRACK_C_PREDECESSOR}/batches/batch-04-structured-locators.json",
        "priority": "P4_LOCATOR",
        "kind": "missing_structured_locator_evidence_only",
        "processed": linked_count + len(unlinked),
        "linked_count": linked_count,
        "unlinked_count": len(unlinked),
        "canon_verdicts_changed": False,
        "evidence_only": True,
        "verified_equation_join": False,
        "promote": False,
        "note": (
            "Linked locators are cache-file availability. They are not equation joins "
            "and must not be written into axioms.json as structured locators."
        ),
        "linked_by_cache": by_cache,
        "unlinked_families": dict(families),
        "candidates_unlinked": unlinked,
    }


def falsification_docs_batch(axioms: list[dict]) -> dict:
    corpus_ids = {row.get("id") for row in axioms}
    session2 = None
    by_id: dict = {}
    if SESSION2_FALSIFICATION.is_file():
        payload = json.loads(SESSION2_FALSIFICATION.read_text())
        session2 = {
            "path": str(SESSION2_FALSIFICATION),
            "sha256": _sha256_file(SESSION2_FALSIFICATION),
            "observation": payload.get("observation"),
            "sheet_readback_prior_session": payload.get("sheet_readback_this_session"),
            "missing_referenced_test_ids": payload.get("missing_referenced_test_ids"),
            "reconciliation": payload.get("reconciliation"),
            "p0_hold_verdicts_changed": payload.get("p0_hold_verdicts_changed"),
            "qualification": payload.get("qualification"),
        }
        by_id = payload.get("candidates_by_id") or {
            item["test_id"]: item for item in payload.get("candidates", [])
        }

    items = []
    for test_id in MISSING_FALSIFICATION_TEST_IDS:
        prior = by_id.get(test_id, {})
        in_corpus = test_id in corpus_ids
        items.append(
            {
                "test_id": test_id,
                "status": prior.get(
                    "behavioral_falsifier_status", "BLOCKED_PLANNING_STATEMENT_UNREAD"
                ),
                "citing_invariant": prior.get("citing_invariant"),
                "planning_axiom": prior.get("planning_axiom"),
                "planning_status": prior.get("planning_status"),
                "source_ids": prior.get("source_ids"),
                "forward_gap": prior.get("forward_gap"),
                "reverse_gap": prior.get("reverse_gap"),
                "reverse_catalog_ids": prior.get("reverse_catalog_ids"),
                "not_equivalent_to_runtime": prior.get("not_equivalent_to_runtime"),
                "blocked_because": prior.get("blocked_because")
                or (
                    "Planning-registry ID, not an axioms.json record. "
                    "Do not invent a behavioral body until Invariants statement cells are re-read."
                ),
                "in_axioms_corpus": in_corpus,
                "namespace": "planning_registry_not_axioms_json",
                "promote": False,
                "invent_behavioral_body": False,
                "sheet_statement_reread_this_lane": False,
            }
        )

    present = [item["test_id"] for item in items if item["in_axioms_corpus"]]
    return {
        "batch": 8,
        "predecessor": f"{TRACK_C_PREDECESSOR}/batches/batch-05-falsification-refs.json",
        "priority": "missing_falsification_reference",
        "kind": "blocked_planning_falsification_ids",
        "processed": len(items),
        "canon_verdicts_changed": False,
        "observation": "obs-796b1ac26e0f",
        "session2": session2,
        "sheet_reread_this_lane": False,
        "sheet_reread_result": "not_attempted_still_blocked",
        "ids_present_in_axioms_json": present,
        "all_absent_from_axioms_json": present == [],
        "promote": False,
        "note": (
            "These 19 IDs are planning-registry citations, not corpus records. "
            "Lane 2 documents the block; it does not invent Falsification_Tests bodies."
        ),
        "candidates": items,
    }


def write_lane2_run(
    out_dir: Path, *, corpus_path: Path | None = None, pin_path: Path | None = None
) -> dict:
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
    inv["schema"] = LANE2_SCHEMA
    inv["lane"] = "track-c-lane2"
    inv["predecessor"] = TRACK_C_PREDECESSOR

    redis_batch = redis_source_path_batch(axioms, classified, root)
    locator_batch = locator_evidence_batch(axioms, classified, root)
    falsify_batch = falsification_docs_batch(axioms)

    artifacts = {
        "inventory.json": inv,
        "ledger_recompute.json": {
            "schema": LANE2_SCHEMA,
            "records": classified["records"],
            "ledger_fnv1a32": classified["ledger_fnv1a32"],
            "flag_counts": classified["flag_counts"],
            "priority_counts": classified["priority_counts"],
            "comparison": comparison,
            "p0_verdict_freeze": freeze,
            "ledger_hex": classified["ledger_hex"],
        },
        "batches/batch-06-redis-source-path-evidence.json": redis_batch,
        "batches/batch-07-locator-evidence-only.json": locator_batch,
        "batches/batch-08-blocked-falsification-ids.json": falsify_batch,
        "candidates/README.md": (
            "# Lane 2 repair candidates — not canonical\n\n"
            "Every JSON object in this run with `status: CANDIDATE_NOT_VERIFIED` is a "
            "repair *candidate*. Exact string matches against "
            "`/Users/jwalinshah/projects/orbit/redis-invariants.json` are mechanical "
            "evidence only. They must not be merged into `axioms.json`, used to rewrite "
            "`source_file`, or used to promote a P0 hold.\n\n"
            "Linked locators are cache-file availability (`evidence_only: true`, "
            "`verified_equation_join: false`).\n\n"
            "The 19 `T-*` IDs remain `BLOCKED_PLANNING_STATEMENT_UNREAD`.\n"
        ),
    }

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
        "schema": LANE2_SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "out_dir": str(out_dir),
        "predecessor": TRACK_C_PREDECESSOR,
        "records": classified["records"],
        "pinned_records": PINNED_RECORD_COUNT,
        "pinned_git_blob": PINNED_GIT_BLOB,
        "identity": identity,
        "priority_counts": classified["priority_counts"],
        "comparison": comparison,
        "p0_verdict_freeze": freeze,
        "batches_processed": {
            "redis_source_paths": redis_batch["processed"],
            "redis_orbit_exact": (redis_batch.get("orbit") or {}).get("exact_code_and_equation"),
            "locator_linked_evidence_only": locator_batch["linked_count"],
            "locator_unlinked": locator_batch["unlinked_count"],
            "falsification_blocked": falsify_batch["processed"],
            "falsification_absent_from_corpus": falsify_batch["all_absent_from_axioms_json"],
        },
        "written": written,
        "axioms_json_untouched": True,
        "canon_verdicts_changed": False,
    }
    summary_path = out_dir / "run_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    summary["written"] = written + [str(summary_path)]
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    return summary
