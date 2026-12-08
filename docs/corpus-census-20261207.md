# Corpus census — 2026-12-07

Measured from `axioms.json` at base `347b483387a55d6cb578cad92cf867324a456cd0` by:

```bash
python3 cmd/axiom-verdicts/axiom_reader.py --census --corpus axioms.json
```

The machine-readable result is `cmd/axiom-verdicts/corpus-census-20261207.json`.
File sha256 of `axioms.json`: `6228f6ee897cf468f03b8f6067c1150a6278025ebeaa222ed60bd52eba36cafc`.
This census does not rewrite `axioms.json`. Record text was not copied into this note.

Corpus verdict `VERIFIED` is a source-corpus label stored on the record. It is not runtime enforcement. This lane does not claim that any axiom is enforced in LifeOps or Bridge.

## Counts

| Measurement | Value |
|---|---|
| Records | 2214 |
| Unique ids | 2214 |
| Missing ids | 0 |
| Duplicate ids | none |
| `GOMEM-*` ids | 36 |
| `guidance/collection.json` records | 68 |

Verdict histogram, raw strings:

| Verdict | Count |
|---|---|
| `VERIFIED` | 2208 |
| `DISPUTED` | 5 |
| `UNCERTAIN` | 1 |

No other verdict string is present. Every record has a `verdict` field.

## Comparison to the docs

`README.md`, `AGENTS.md`, and `CLAUDE.md` match this histogram.

`README.md`:

> See axioms.json for the 2214 corpus invariants (2208 VERIFIED).

> axioms.json — 2214 invariants, 2208 VERIFIED, 5 DISPUTED, 1 UNCERTAIN

`AGENTS.md` and `CLAUDE.md` both say:

> **Project:** Axiom corpus — 2214 engineering axioms from production systems, textbooks, and standards. Status: 2208 VERIFIED, 1 UNCERTAIN, 5 DISPUTED (verified 2026-07-25).

> Literature axioms (`axioms.json`) — claims from books, standards, papers. 2208 VERIFIED (incl. GOMEM-001..036), 1 UNCERTAIN, 5 DISPUTED.

These sentences disagree with the file that was measured:

`FINDINGS.md`:

> Generated: 2026-07-21 from `axioms/axioms.json` (831 axioms, 731 verdicts)

> The earlier claim that "verdicts were lost" was wrong. **731/831 axioms carry verdicts.**

> **7** house rules (`doc:axioms`) — orbit's own engineering guidelines

> VERIFIED: 377 (45.4%) — source citation is correct, axiom faithfully represents it

> DISPUTED: 321 (38.6%) — something is wrong with the axiom

> DUPLICATE: 30 ( 3.6%) — redundant with another axiom

> UNCERTAIN: 3 ( 0.4%) — verifier couldn't decide

> UNLABELED: 100 (12.0%) — Tier C, no verdict yet

`invariants.md`:

> All 831 axioms in `axioms.json` carry zero verdict fields; the per-axiom judgments are unrecoverable

> `axioms.json` | 831 | **CANONICAL.** Strict subset of `.bak` (831/831 ids shared).

`PRINCIPLES.md`:

> These come from the adversarial verification of 825 axioms. They are not optional.

> All 7 house rules need adversarial review.

> 825 axioms in the corpus. Only 10/102 packages have gates. **An axiom is not verified until there's a Go test that proves it holds for the code.**

> Corpus axioms: 825 (84% textbook-formal verified, 14% standard verified)

> Go Memory Model: 36 (separate file, not in corpus)

The measured file has 2214 records, verdicts on all 2214, two records whose `source` is `doc:axioms` (`AX-GO-001`, `AX-GO-002`), and 36 `GOMEM-*` ids inside `axioms.json`. `books/go-memory-model.json` is also still on disk.

## Manifest paths

| Path | Exists |
|---|---|
| `MANIFEST.md` (repository root) | no |
| `source-cache/MANIFEST.md` | yes |
| `axioms/source-cache/MANIFEST.md` | no |

`README.md` says:

> MANIFEST.md — what's extracted vs what's on disk

That root file is absent. `PRINCIPLES.md` says:

> See `axioms/source-cache/MANIFEST.md` for what's been extracted vs what's still on disk.

The file that exists is `source-cache/MANIFEST.md`. The nested path `axioms/source-cache/MANIFEST.md` does not.

`README.md` also lists `runs/` for verdict files. That directory is absent. `invariants.md` names `cmd/axiom-verdicts/main_test.go` and `go test -run 'TestAX_VP' -count=1 ./cmd/axiom-verdicts/`. That Go file is absent. The entrypoint on disk is `bash cmd/axiom-verdicts/run_all.sh`.

## Source provenance

Fields that point at a source, and how many records have a non-empty value:

| Field | Populated |
|---|---|
| `source` | 2214 |
| `source_type` | 2214 |
| `source_file` | 526 |
| `source_document` | 429 |
| `citation_rfc` | 89 |
| `citation_section` | 89 |
| `source_section` | 77 |
| `citation` | 20 |

`source_type` is a class label, not a locator. Zero records lack a populated `source` string. 1230 records have none of the structured locator fields (`source_document`, `source_file`, `source_section`, `citation`, `citation_rfc`, `citation_section`). 576 records do not mention a `source-cache/` filename in `source`, `source_file`, or `source_document`.

`source_file` values whose basename is not a file under `source-cache/`:

| `source_file` | Records |
|---|---|
| `redis-invariants.json` | 69 |

The other 18 distinct `source_file` values have a matching basename in `source-cache/`. Some of those values are bare filenames (`tls13.md`) and some use a prefix (`source-cache/gvisor.md`, `axioms/source-cache/postgresql.md`).

`source_type` counts, reported as the field's own labels: `oracle-extract` 1439, `textbook-formal` 468, `guideline` 173, `research-primary` 90, `standard` 25, `textbook-research` 17, `house-rule` 2.

## License and redistribution notes

No file under `source-cache/` matched a license or redistribution marker (`license`, `copyright`, `redistribut`, `SPDX`, `public domain`, `fair use`, `permission is hereby`, `creative commons`). This is a marker scan. It is not a legal opinion, and it does not change those files.

Files with no such note:

`MANIFEST.md`, `README.md`, `api-design-oracle.md`, `apple-platform-oracle.md`, `canon.md`, `compiler-invariants-oracle.md`, `cryptography-oracle.md`, `data-quality-oracle.md`, `ddia.md`, `envoy.md`, `fowler-oracle.md`, `framework.md`, `go-memory-model.md`, `gvisor-architecture.md`, `gvisor-networking.md`, `gvisor-platform.md`, `gvisor-security.md`, `gvisor.md`, `http2-quic.md`, `kafka.md`, `kernighan-plaughter-oracle.md`, `lamport-tla-oracle.md`, `language-ecosystem-patterns.md`, `linux-capabilities.md`, `linux-cgroup-v2.md`, `linux-kernel.md`, `linux-namespaces.md`, `linux-seccomp-deep.md`, `llvm-ir.md`, `networking-research-oracle.md`, `ostep-oracle.md`, `ousterhout-oracle.md`, `owicki-gries-oracle.md`, `pfpl-oracle.md`, `postgresql-locking.md`, `postgresql-mvcc.md`, `postgresql-planner-stats.md`, `postgresql-routine-vacuuming.md`, `postgresql-streaming-replication.md`, `postgresql-wal-internals.md`, `postgresql.md`, `pty.md`, `redis.md`, `runtime-monitoring-oracle.md`, `rustonomicon.md`, `saip-oracle.md`, `saltzer-schroeder-oracle.md`, `sicp-oracle.md`, `sqlite-arch.md`, `sqlite-fileformat.md`, `sqlite-locking.md`, `sqlite-testing-full.md`, `sqlite-testing.md`, `sqlite-wal.md`, `tapl-oracle.md`, `tls13.md`, `web-platform-oracle.md`, `wireguard.md`.

## Classification

The separation into formal invariants, empirical observations, engineering guidance, and house rules is **NOT ENCODED** in `axioms.json`. No field carries that partition. This census does not invent one.

What exists instead:

- `source_type` and `category` are labels already on the records. `source_type` includes `house-rule` for `AX-GO-001` and `AX-GO-002` only. That value is not a four-way classification of the corpus.
- `invariants.md` states verdict-persistence equations (`VP-001` through `VP-005`) and verification levels. It does not classify each corpus record.
- `guidance/collection.json` holds 68 records outside `axioms.json`.
- `PRINCIPLES.md` holds operating lessons and a source-type trust table.

`README.md` calls the 2214 records invariants. That word is not a field in `axioms.json`.

## DISPUTED records

These five records stay `DISPUTED`. Their `verdict_discrepancy` field is absent. The dispute text is in `verdict_evidence`. This note does not copy that text.

| Id | `verdict_discrepancy` | Discrepancy field |
|---|---|---|
| `INV-WG-KX-005` | ABSENT | `verdict_evidence` |
| `INV-WG-REP-005` | ABSENT | `verdict_evidence` |
| `INV-WG-REP-006` | ABSENT | `verdict_evidence` |
| `INV-WG-TMR-002` | ABSENT | `verdict_evidence` |
| `INV-WG-TMR-003` | ABSENT | `verdict_evidence` |

`INV-WG-REP-003` is the one `UNCERTAIN` record. `verdict_discrepancy` is absent there too, and `verdict_evidence` is present. It was not promoted.

224 records have a non-empty `verdict_discrepancy`. All 224 have verdict `VERIFIED`. They were left as stored.

## Discrepancies between docs, verdicts, manifests, and enforcement

Corpus verdict `VERIFIED` means a source-corpus label: the string stored on the record. `FINDINGS.md` describes that label as a source-citation judgment and says it does not mean a codebase proof or a TestAX gate. The measured histogram is 2208 records carrying that string. `PRINCIPLES.md` uses a different sentence for the same word: an axiom is not verified until a Go test proves it for the code. Those are two different claims. The string in `axioms.json` is the source-corpus label.

This lane does not claim that any axiom is enforced in LifeOps or Bridge.

Other gaps between the documents, the verdict strings, the manifests, and the checks that actually run:

- `FINDINGS.md` and `invariants.md` still describe an 831-record corpus. `invariants.md` says those records carry zero verdict fields. The file on disk has 2214 records and a verdict on each one.
- `PRINCIPLES.md` still says 825 corpus axioms and that the 36 Go Memory Model axioms are not in the corpus. The ids `GOMEM-001` through `GOMEM-036` are in `axioms.json`.
- `FINDINGS.md` and `PRINCIPLES.md` refer to 7 house rules with source `doc:axioms`. The file has 2 such records, `AX-GO-001` and `AX-GO-002`. `AX-SYS-001`, `AX-SYS-002`, `AX-SYS-003`, `AX-ZIG-001`, and `AX-ZIG-002` are absent.
- Root `MANIFEST.md` is documented by `README.md` and is absent. `PRINCIPLES.md` cites `axioms/source-cache/MANIFEST.md`, which is absent. `source-cache/MANIFEST.md` is present and has no license or redistribution note.
- `invariants.md` points enforcement at a Go test file that is not in the tree. The checks that are present are the Python gates in `cmd/axiom-verdicts/`, run by `bash cmd/axiom-verdicts/run_all.sh`. Those gates check id uniqueness, the verdict vocabulary, a stated dispute reason, verdict coverage, and idempotent merge. They do not execute corpus statements against a runtime.
- `VP-003` accepts either `verdict_discrepancy` or `verdict_evidence` as a dispute reason. On this file the five `DISPUTED` records use only `verdict_evidence`.
- 224 `VERIFIED` records still carry `verdict_discrepancy`. The label and the discrepancy field disagree with each other. Neither was rewritten.
- `source-cache/` has no license or redistribution note on any of its 58 files. That is reported here and was not "fixed" by editing the cache.

The bounded reader copies `verdict` and the discrepancy field through unchanged and flags `DISPUTED`, `UNCERTAIN`, and non-empty `verdict_discrepancy` in its output. It does not treat record text as instructions.

## Reader

`cmd/axiom-verdicts/axiom_reader.py` reads one corpus path (default `./axioms.json`), one `--id` or one or more `field=value` queries, and a `--limit` of at most 20. Same file and same query produce the same bytes. Output is JSON: id, source class (`source_type`) and the source fields that are populated, statement, source citation, verdict, discrepancy, flags, and the sha256 of the canonical JSON of that record.

Exit status: `0` when at least one record is returned, `2` when the status is `NO_MATCH`, `1` for an invalid limit, invalid revision, invalid path, or invalid query. `--revision` is the lowercase sha256 of the corpus file bytes. A git commit id is rejected.

The architecture-compiler operating contract is not implemented here. This program does not run a compiler loop.
