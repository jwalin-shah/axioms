"""
Shared utilities for TestAX VP gates.

Provides:
- load_corpus(): Load axioms.json from the repo root or a custom path.
- resolve_corpus_path(): Find the canonical axioms.json path.
- AXIOM_FIELDS: Known field names in the corpus.
- CLOSED_VERDICTS: The allowed verdict vocabulary.
- Integrity-audit helpers (VP-006..009): flag vocabulary, ledger encode/decode,
  source-path resolution, equation normalization. These classify; they do not
  mutate canonical verdicts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

# The allowed verdict vocabulary. Maps to the tensor equation:
# v.verdict ∈ {VERIFIED, DISPUTED, UNCERTAIN, DUPLICATE}
CLOSED_VERDICTS = frozenset({"VERIFIED", "DISPUTED", "UNCERTAIN", "DUPLICATE"})

# Fields that carry verdict reason/evidence
VERDICT_REASON_FIELDS = ("verdict_discrepancy", "verdict_evidence")

# Known fields in the corpus (for reference/documentation)
AXIOM_FIELDS = (
    "category", "citation", "citation_rfc", "citation_section",
    "confidence", "counterexample", "id", "inv_code", "invariant",
    "prompt_information", "prompt_injection", "redpattern",
    "redteam_pattern", "redteam_template", "severity", "source",
    "source_document", "source_file", "source_section", "source_type",
    "static_check", "tensor_equation", "title", "verdict",
    "verdict_confidence", "verdict_discrepancy", "verdict_evidence",
    "verification", "verified_at",
)


def resolve_corpus_path() -> str:
    """Resolve the path to the canonical axioms.json file.

    Order of precedence:
    1. AXIOMS_CORPUS environment variable
    2. ../axioms.json relative to this script's directory
    3. cmd/../axioms.json relative to this script's directory
    """
    env_path = os.environ.get("AXIOMS_CORPUS")
    if env_path:
        return env_path

    script_dir = os.path.dirname(os.path.abspath(__file__))
    # Walk up from cmd/axiom-verdicts/ -> cmd/ -> axioms/
    for candidate in (
        os.path.join(script_dir, "..", "..", "axioms.json"),
        os.path.join(script_dir, "..", "axioms.json"),
    ):
        candidate = os.path.normpath(candidate)
        if os.path.isfile(candidate):
            return candidate

    return os.path.normpath(os.path.join(script_dir, "..", "..", "axioms.json"))


def load_corpus(corpus_path: str | None = None) -> list[dict]:
    """Load the axioms corpus from a JSON file.

    Args:
        corpus_path: Path to axioms.json. If None, resolved automatically.

    Returns:
        List of axiom dicts.

    Raises:
        FileNotFoundError: If the corpus file does not exist.
        json.JSONDecodeError: If the corpus is not valid JSON.
    """
    path = corpus_path or resolve_corpus_path()
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Axiom corpus not found: {path}")
    with open(path, "r") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise TypeError(f"Expected JSON array, got {type(data).__name__}")
    return data


def add_common_args(parser: argparse.ArgumentParser) -> None:
    """Add standard arguments shared across VP gates."""
    parser.add_argument(
        "--corpus",
        default=None,
        help="Path to axioms.json (default: auto-resolve)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print detailed pass/fail per axiom",
    )


def exit_pass(message: str = "") -> None:
    """Exit with code 0 (PASS)."""
    if message:
        print(f"PASS: {message}")
    sys.exit(0)


def exit_fail(message: str, details: list[str] | None = None) -> None:
    """Exit with code 1 (FAIL)."""
    print(f"FAIL: {message}", file=sys.stderr)
    if details:
        for d in details:
            print(f"  {d}", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Integrity audit (CKPT-45ea50a2622d / obs-58c5bb3a1fcc)
# Flags are derived annotations. They are not authority and not verdicts.
# ---------------------------------------------------------------------------

FLAGS = {
    "NONVERIFIED": 1,
    "DISCREPANCY_NOTE": 2,
    "NORMALIZED_EQUATION_COLLISION": 4,
    "NORMALIZED_TITLE_COLLISION": 8,
    "NO_STRUCTURED_LOCATOR": 16,
    "EXPLICIT_FILE_UNRESOLVED": 32,
    "GUIDANCE_STANDARD_HOUSE": 64,
    "KNOWN_LOGICAL_COUNTEREXAMPLE": 128,
    "CRITICAL_SEVERITY_LABEL": 256,
    "EXPLICIT_FILE_RESOLVED": 512,
    "ORACLE_LABEL": 1024,
    "MIXED_VERDICT_EQUATION_COLLISION": 2048,
}

P0_MASK = FLAGS["NONVERIFIED"] | FLAGS["KNOWN_LOGICAL_COUNTEREXAMPLE"] | FLAGS["MIXED_VERDICT_EQUATION_COLLISION"]
# P0 uses bits 1|128|2048. NONVERIFIED (bit 1) on the six INV-WG mixed-family
# records is already covered by MIXED_VERDICT; the four logical counterexamples
# are VERIFIED and use bit 128. Effective P0 set is 16 records.

GUIDANCE_SOURCE_TYPES = frozenset({"guideline", "house-rule", "standard"})

STRUCTURED_LOCATOR_FIELDS = (
    "source_file",
    "source_document",
    "citation_rfc",
    "citation_section",
    "source_section",
    "citation",
)

LOGICAL_COUNTEREXAMPLE_IDS = frozenset(
    {
        "AX-ORACLE-TEST-005",
        "AX-ORACLE-TEST-015",
        "AX-ORACLE-CORRECT-016",
        "AX-ORACLE-MONITOR-031",
    }
)

P0_HOLD_IDS = frozenset(
    {
        "AX-ORACLE-TEST-005",
        "AX-ORACLE-TEST-015",
        "AX-ORACLE-CORRECT-016",
        "AX-ORACLE-MONITOR-031",
        "AX-WG-005",
        "AX-WG-015",
        "AX-WG-017",
        "AX-WG-018",
        "AX-WG-026",
        "AX-WG-027",
        "INV-WG-KX-005",
        "INV-WG-REP-003",
        "INV-WG-REP-005",
        "INV-WG-REP-006",
        "INV-WG-TMR-002",
        "INV-WG-TMR-003",
    }
)

PINNED_P0_VERDICTS = {
    "AX-ORACLE-TEST-005": "VERIFIED",
    "AX-ORACLE-TEST-015": "VERIFIED",
    "AX-ORACLE-CORRECT-016": "VERIFIED",
    "AX-ORACLE-MONITOR-031": "VERIFIED",
    "AX-WG-005": "VERIFIED",
    "AX-WG-015": "VERIFIED",
    "AX-WG-017": "VERIFIED",
    "AX-WG-018": "VERIFIED",
    "AX-WG-026": "VERIFIED",
    "AX-WG-027": "VERIFIED",
    "INV-WG-KX-005": "DISPUTED",
    "INV-WG-REP-003": "UNCERTAIN",
    "INV-WG-REP-005": "DISPUTED",
    "INV-WG-REP-006": "DISPUTED",
    "INV-WG-TMR-002": "DISPUTED",
    "INV-WG-TMR-003": "DISPUTED",
}

MIXED_VERDICT_FAMILIES = (
    ("AX-WG-005", "INV-WG-KX-005"),
    ("AX-WG-015", "INV-WG-REP-003"),
    ("AX-WG-017", "INV-WG-REP-005"),
    ("AX-WG-018", "INV-WG-REP-006"),
    ("AX-WG-026", "INV-WG-TMR-002"),
    ("AX-WG-027", "INV-WG-TMR-003"),
)

PINNED_GIT_BLOB = "e440944b685f4d143989097d0d6459b7723df67c"
PINNED_RECORD_COUNT = 2214
PINNED_LEDGER_FNV1A32 = "304e9256"
PINNED_CHECKPOINT = "CKPT-45ea50a2622d"
PINNED_LEDGER_OBS = "obs-58c5bb3a1fcc"

MISSING_FALSIFICATION_TEST_IDS = (
    "T-AUTH-02",
    "T-AUTH-03",
    "T-AUTH-06",
    "T-STATE-01",
    "T-CTX-01",
    "T-STATE-02",
    "T-SAFE-01",
    "T-PROV-01",
    "T-PROV-03",
    "T-OBS-01",
    "T-OBS-05",
    "T-OBS-07",
    "T-OBS-08",
    "T-ID-01",
    "T-ID-02",
    "T-ATTN-01",
    "T-CTRL-01",
    "T-ARCH-01",
    "T-SEC-02",
)


def repo_root() -> Path:
    return Path(resolve_corpus_path()).resolve().parent


def nonempty(value) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return len(value.strip()) > 0
    return bool(value)


def normalize_text(text: str) -> str:
    """Whitespace-collapsing lowercase used by the 2026-12-05 integrity audit."""
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def git_blob_sha1(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def fnv1a32(data: bytes) -> str:
    h = 0x811C9DC5
    for byte in data:
        h ^= byte
        h = (h * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def flag_names(mask: int) -> list[str]:
    return [name for name, bit in FLAGS.items() if mask & bit]


def decode_ledger_hex(ledger_hex: str) -> list[int]:
    if len(ledger_hex) % 3 != 0:
        raise ValueError(f"ledger_hex length {len(ledger_hex)} is not a multiple of 3")
    return [int(ledger_hex[i : i + 3], 16) for i in range(0, len(ledger_hex), 3)]


def encode_ledger_hex(masks: list[int]) -> str:
    return "".join(f"{mask:03x}" for mask in masks)


def has_structured_locator(axiom: dict) -> bool:
    return any(nonempty(axiom.get(field)) for field in STRUCTURED_LOCATOR_FIELDS)


def resolve_source_file(label: str | None, *, root: Path | None = None) -> Path | None:
    """Resolve an explicit source_file label against the axioms tree.

    Availability only — not primary-source fidelity.
    """
    if not nonempty(label):
        return None
    root = root or repo_root()
    cache = root / "source-cache"
    raw = str(label).strip()
    candidates = [root / raw, Path(raw)]
    if raw.startswith("axioms/"):
        candidates.append(root / raw[len("axioms/") :])
    candidates.append(cache / Path(raw).name)
    candidates.append(root / Path(raw).name)
    seen: set[str] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        key = str(resolved)
        if key in seen:
            continue
        seen.add(key)
        if resolved.is_file():
            return resolved
    return None


def candidate_cache_for_source(axiom: dict, *, root: Path | None = None) -> Path | None:
    """Best-effort cache file for a `source` string. Candidate, not verified."""
    root = root or repo_root()
    cache = root / "source-cache"
    if not cache.is_dir():
        return None
    files = {p.name: p for p in cache.iterdir() if p.is_file()}
    source = str(axiom.get("source") or "")
    match = re.match(r"oracle:(.+)$", source, re.I)
    names: list[str] = []
    if match:
        name = match.group(1)
        names.extend([name, Path(name).name])
        if not name.endswith(".md"):
            names.extend(
                [
                    f"{name}.md",
                    f"{name.replace('_', '-')}.md",
                    f"{name.lower()}.md",
                ]
            )
    else:
        names.append(Path(source).name)
    for name in names:
        if name in files:
            return files[name]
    needle = source.lower().replace("oracle:", "").replace("_", "-")
    if needle:
        for filename, path in files.items():
            stem = filename.lower()
            if needle in stem or stem.replace(".md", "") in needle:
                return path
    return None


def priority_for_mask(mask: int) -> str:
    """obs-58c5bb3a1fcc priority_rule. First match wins; flags still persist."""
    if mask & P0_MASK:
        return "P0_HOLD"
    if mask & FLAGS["DISCREPANCY_NOTE"]:
        return "P1_DISCREPANCY"
    if mask & FLAGS["EXPLICIT_FILE_UNRESOLVED"]:
        return "P2_SOURCE_PATH"
    if mask & (FLAGS["NORMALIZED_EQUATION_COLLISION"] | FLAGS["NORMALIZED_TITLE_COLLISION"]):
        return "P3_COLLISION"
    if mask & FLAGS["NO_STRUCTURED_LOCATOR"]:
        return "P4_LOCATOR"
    if mask & FLAGS["GUIDANCE_STANDARD_HOUSE"]:
        return "P5_MODALITY"
    return "P6_PRIMARY_REVIEW"


def classify_corpus(axioms: list[dict], *, root: Path | None = None) -> dict:
    """Recompute the 12-bit integrity flags. Does not write the corpus."""
    root = root or repo_root()
    eq_buckets: dict[str, list[int]] = defaultdict(list)
    title_buckets: dict[str, list[int]] = defaultdict(list)
    for index, axiom in enumerate(axioms):
        eq_buckets[normalize_text(axiom.get("tensor_equation", ""))].append(index)
        title_buckets[normalize_text(axiom.get("title", ""))].append(index)
    eq_colliding = {i for ids in eq_buckets.values() if len(ids) > 1 for i in ids}
    title_colliding = {i for ids in title_buckets.values() if len(ids) > 1 for i in ids}
    mixed: set[int] = set()
    mixed_groups: list[list[dict]] = []
    for indices in eq_buckets.values():
        if len(indices) < 2:
            continue
        verdicts = {axioms[i].get("verdict") for i in indices}
        if len(verdicts) > 1:
            mixed.update(indices)
            mixed_groups.append(
                [
                    {"id": axioms[i].get("id"), "verdict": axioms[i].get("verdict"), "index": i}
                    for i in indices
                ]
            )

    masks: list[int] = []
    rows: list[dict] = []
    flag_counts = {name: 0 for name in FLAGS}
    priority_counts: dict[str, int] = {}
    for index, axiom in enumerate(axioms):
        mask = 0
        if axiom.get("verdict") != "VERIFIED":
            mask |= FLAGS["NONVERIFIED"]
        if nonempty(axiom.get("verdict_discrepancy")):
            mask |= FLAGS["DISCREPANCY_NOTE"]
        if index in eq_colliding:
            mask |= FLAGS["NORMALIZED_EQUATION_COLLISION"]
        if index in title_colliding:
            mask |= FLAGS["NORMALIZED_TITLE_COLLISION"]
        if not has_structured_locator(axiom):
            mask |= FLAGS["NO_STRUCTURED_LOCATOR"]
        source_file = axiom.get("source_file")
        resolved = None
        if nonempty(source_file):
            resolved = resolve_source_file(source_file, root=root)
            if resolved:
                mask |= FLAGS["EXPLICIT_FILE_RESOLVED"]
            else:
                mask |= FLAGS["EXPLICIT_FILE_UNRESOLVED"]
        if axiom.get("source_type") in GUIDANCE_SOURCE_TYPES:
            mask |= FLAGS["GUIDANCE_STANDARD_HOUSE"]
        if axiom.get("id") in LOGICAL_COUNTEREXAMPLE_IDS:
            mask |= FLAGS["KNOWN_LOGICAL_COUNTEREXAMPLE"]
        if axiom.get("severity") == "critical":
            mask |= FLAGS["CRITICAL_SEVERITY_LABEL"]
        if str(axiom.get("source") or "").lower().startswith("oracle"):
            mask |= FLAGS["ORACLE_LABEL"]
        if index in mixed:
            mask |= FLAGS["MIXED_VERDICT_EQUATION_COLLISION"]
        masks.append(mask)
        for name, bit in FLAGS.items():
            if mask & bit:
                flag_counts[name] += 1
        priority = priority_for_mask(mask)
        priority_counts[priority] = priority_counts.get(priority, 0) + 1
        rows.append(
            {
                "index": index,
                "id": axiom.get("id"),
                "verdict": axiom.get("verdict"),
                "severity": axiom.get("severity"),
                "source_type": axiom.get("source_type"),
                "source": axiom.get("source"),
                "source_file": source_file,
                "source_file_resolved": str(resolved) if resolved else None,
                "mask": mask,
                "mask_hex": f"{mask:03x}",
                "flags": flag_names(mask),
                "priority": priority,
            }
        )

    ledger_hex = encode_ledger_hex(masks)
    return {
        "records": len(axioms),
        "masks": masks,
        "rows": rows,
        "ledger_hex": ledger_hex,
        "ledger_fnv1a32": fnv1a32(ledger_hex.encode("ascii")),
        "flag_counts": flag_counts,
        "priority_counts": priority_counts,
        "mixed_verdict_groups": mixed_groups,
        "p0_ids": [row["id"] for row in rows if row["mask"] & P0_MASK],
    }