#!/usr/bin/env python3
"""Unittests for the integrity-audit extension of cmd/axiom-verdicts.

Does not mutate axioms.json. Does not promote P0 holds.
"""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

from audit_integrity import compare_to_pin, corpus_identity, load_pin, p0_verdict_freeze
from lane2_candidates import (
    ORBIT_REDIS_CANDIDATE,
    falsification_docs_batch,
    locator_evidence_batch,
    redis_source_path_batch,
)
from testax_lib import (
    FLAGS,
    MISSING_FALSIFICATION_TEST_IDS,
    P0_HOLD_IDS,
    PINNED_GIT_BLOB,
    PINNED_LEDGER_FNV1A32,
    PINNED_RECORD_COUNT,
    classify_corpus,
    fnv1a32,
    load_corpus,
    resolve_corpus_path,
)


class IntegrityAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.corpus_path = Path(resolve_corpus_path())
        cls.axioms = load_corpus(str(cls.corpus_path))
        cls.classified = classify_corpus(cls.axioms, root=cls.corpus_path.parent)
        cls.pin = load_pin()
        cls.before = hashlib.sha256(cls.corpus_path.read_bytes()).hexdigest()

    def test_record_count_and_blob_pin(self) -> None:
        identity = corpus_identity(self.corpus_path)
        self.assertEqual(len(self.axioms), PINNED_RECORD_COUNT)
        self.assertEqual(identity["git_blob_sha1"], PINNED_GIT_BLOB)

    def test_ledger_matches_obs_pin(self) -> None:
        self.assertEqual(self.classified["ledger_hex"], self.pin["ledger_hex"])
        self.assertEqual(self.classified["ledger_fnv1a32"], PINNED_LEDGER_FNV1A32)
        self.assertEqual(fnv1a32(self.pin["ledger_hex"].encode("ascii")), PINNED_LEDGER_FNV1A32)
        comparison = compare_to_pin(self.classified, self.pin, corpus_identity(self.corpus_path))
        self.assertTrue(comparison["ledger_hex_match"])
        self.assertTrue(comparison["git_blob_match"])

    def test_p0_set_and_freeze(self) -> None:
        self.assertEqual(set(self.classified["p0_ids"]), set(P0_HOLD_IDS))
        freeze = p0_verdict_freeze(self.axioms)
        self.assertEqual(freeze["missing_ids"], [])
        self.assertEqual(freeze["verdict_drift"], [])
        self.assertTrue(freeze["held_not_promoted"])

    def test_flag_counts_match_pin(self) -> None:
        self.assertEqual(self.classified["flag_counts"]["KNOWN_LOGICAL_COUNTEREXAMPLE"], 4)
        self.assertEqual(self.classified["flag_counts"]["MIXED_VERDICT_EQUATION_COLLISION"], 12)
        self.assertEqual(self.classified["flag_counts"]["EXPLICIT_FILE_UNRESOLVED"], 69)
        self.assertEqual(self.classified["flag_counts"], self.pin["flag_counts"])

    def test_unresolved_label_is_redis_invariants(self) -> None:
        labels = {
            row["source_file"]
            for row in self.classified["rows"]
            if row["mask"] & FLAGS["EXPLICIT_FILE_UNRESOLVED"]
        }
        self.assertEqual(labels, {"redis-invariants.json"})

    def test_corpus_not_rewritten(self) -> None:
        after = hashlib.sha256(self.corpus_path.read_bytes()).hexdigest()
        self.assertEqual(self.before, after)

    def test_lane2_redis_orbit_exact_joins_are_not_admitted(self) -> None:
        batch = redis_source_path_batch(self.axioms, self.classified, self.corpus_path.parent)
        self.assertEqual(batch["processed"], 69)
        self.assertFalse(batch["canon_verdicts_changed"])
        self.assertEqual(batch["axioms_tree_source_file"]["status"], "NO_MATCH_AT_CHECKED_PATHS")
        self.assertIsNone(batch["axioms_tree_source_file"]["resolved_in_axioms_tree"])
        if ORBIT_REDIS_CANDIDATE.is_file():
            orbit = batch["orbit"]
            self.assertEqual(orbit["exact_code_and_equation"], 69)
            self.assertEqual(orbit["code_match_equation_differs"], 0)
            self.assertEqual(orbit["title_code_missing"], 0)
            self.assertEqual(orbit["axioms_codes_not_in_orbit"], [])
            self.assertFalse(orbit["admitted_to_axioms_tree"])
            self.assertTrue(all(not item["promote"] for item in batch["candidates"]))
            self.assertTrue(all(item["orbit_candidate"]["equation_exact"] for item in batch["candidates"]))
            self.assertTrue(all(item["rewrite_source_file"] is False for item in batch["candidates"]))
            self.assertTrue(all(item["verified_primary_source_join"] is False for item in batch["candidates"]))
        after = hashlib.sha256(self.corpus_path.read_bytes()).hexdigest()
        self.assertEqual(self.before, after)

    def test_lane2_locators_are_evidence_only(self) -> None:
        batch = locator_evidence_batch(self.axioms, self.classified, self.corpus_path.parent)
        self.assertEqual(batch["linked_count"], 1178)
        self.assertEqual(batch["unlinked_count"], 52)
        self.assertTrue(batch["evidence_only"])
        self.assertFalse(batch["verified_equation_join"])
        self.assertFalse(batch["canon_verdicts_changed"])
        self.assertTrue(all(item["verified_equation_join"] is False for item in batch["linked_by_cache"]))
        self.assertTrue(all(item["evidence_only"] for item in batch["linked_by_cache"]))
        families = batch["unlinked_families"]
        self.assertEqual(sum(families.values()), 52)
        sys085 = next(item for item in batch["candidates_unlinked"] if item["id"] == "AX-SYS-085")
        self.assertEqual(sys085["family"], "PRIMARY_LABEL")
        self.assertEqual(
            sys085["filename_overlap"]["join"],
            "FILENAME_SUBSTRING_ONLY_CONTENT_DOES_NOT_MATCH",
        )
        after = hashlib.sha256(self.corpus_path.read_bytes()).hexdigest()
        self.assertEqual(self.before, after)

    def test_lane2_falsification_ids_stay_blocked_and_absent(self) -> None:
        batch = falsification_docs_batch(self.axioms)
        self.assertEqual(batch["processed"], 19)
        self.assertEqual(len(MISSING_FALSIFICATION_TEST_IDS), 19)
        self.assertTrue(batch["all_absent_from_axioms_json"])
        self.assertEqual(batch["ids_present_in_axioms_json"], [])
        self.assertFalse(batch["sheet_reread_this_lane"])
        self.assertFalse(batch["canon_verdicts_changed"])
        for item in batch["candidates"]:
            self.assertEqual(item["status"], "BLOCKED_PLANNING_STATEMENT_UNREAD")
            self.assertFalse(item["in_axioms_corpus"])
            self.assertFalse(item["promote"])
            self.assertFalse(item["invent_behavioral_body"])
            self.assertFalse(item["sheet_statement_reread_this_lane"])
        after = hashlib.sha256(self.corpus_path.read_bytes()).hexdigest()
        self.assertEqual(self.before, after)


if __name__ == "__main__":
    unittest.main()
