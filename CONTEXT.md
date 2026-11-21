# Domain context

> Produced / maintained via the `domain-modeling` skill. Required by portfolio universal-pocock-policy (2026-07-30).

## Purpose

Axioms is the **source of truth for engineering invariants** — a knowledge corpus, not an application codebase. It extracts and maintains universal engineering rules from production systems (TCP, PostgreSQL, Redis, Linux, TLS), formal textbooks (CLRS, TAPL, PFPL), and standards. Bridge and Orbit consume it for context assembly and pre-spawn verification audits.

## Ubiquitous language

| Term | Meaning |
|---|---|
| Axiom | ∀-style invariant with id, equation, domain, category, verdict |
| Verdict | VERIFIED, UNCERTAIN, or DISPUTED — trust signal for use |
| Source type | Trust level (textbook-formal, oracle-extract, standard, house-rule, etc.) |
| Source cache | Original text an axiom was extracted from; required for verification |
| Guidance | Non-∀-provable rules with enforcement mechanisms (linters, schemas) |
| TestAX gate | Executable proof that an axiom holds for specific code |

## Entities

| Entity | Invariants | Owner |
|---|---|---|
| axioms.json | Corpus array; indexed to Neo4j by knowledge-engine | axioms repo |
| source-cache/ | Cached RFCs, textbooks, kernel docs | axioms repo |
| guidance/ | Vacuous axioms with enforcement paths | axioms repo |
| runs/ | Verdict files from verification runs | axioms repo |
| PRINCIPLES.md | Pattern matching table, Three Questions, gate rules | axioms repo |

## Boundaries

- **In scope:** axiom corpus, source caching, verdict updates, audit workflow launch, Neo4j feed
- **Out of scope:** Bridge/Orbit implementation changes (audit reads but does not modify); source extraction for new texts without cache
- **Upstream dependencies:** cached source texts, adversarial verification runs
- **Downstream consumers:** knowledge-engine (cocoindex), bridge/knowledge/, bridge-orbit-audit workflow

## Events / lifecycle

1. **Extract:** literature → invariants → axioms.json
2. **Verify:** adversarial runs assign verdicts; uncited axioms blocked (P0)
3. **Index:** knowledge-engine cocoindex pipelines project axioms to Neo4j
4. **Audit:** bridge-orbit-audit scouts corpus, audits bridge/orbit, adversarially verifies findings

## Open questions

- Continuous re-verification when source corpus or consumer code changes
- house-rule and research-primary axioms require explicit review before promotion
