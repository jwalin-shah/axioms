# Design

> Produced / maintained via the `codebase-design` skill. Required by portfolio universal-pocock-policy (2026-07-30).  
> This is a **knowledge corpus**, not a service codebase. Module map describes corpus layers and tooling seams.

## Module map

| Module | Responsibility | May depend on |
|---|---|---|
| `axioms.json` | Canonical invariant catalog (~2200+ axioms) | source-cache |
| `source-cache/` | Original texts for re-extraction and verification | external sources |
| `guidance/` | Enforcement mechanisms for non-∀ rules | — |
| `books/` | Formal invariants from textbooks | source-cache |
| `batches/` | Extraction batch records | — |
| `runs/` | Verification run artifacts | axioms.json |
| `cmd/axiom-verdicts/` | Verdict tooling (small CLI) | axioms.json |
| `wayfinder/deps.json` | Consumer relationships (bridge, knowledge-engine) | — |

## Dependency rules

- Allowed directions: extraction → axioms.json; axioms.json → Neo4j (via knowledge-engine); audit → read bridge/orbit repos
- Forbidden: verify uncited axiom; extract from guidance as ∀ equation; treat LLM output as machine-fact evidence

## Interfaces / seams

- **Neo4j:** `neo4j://localhost:7687` — queried by Bridge (`bridge/knowledge/`) and audit (curl)
- **Bridge-orbit-audit:** launched from axioms; filters ~117 relevant axioms by category + concept search
- **Trust table:** source type determines verify rate (textbook-formal HIGH; house-rule NO TRUST)
- **PRINCIPLES.md / PLAN.md:** agent constitution and pipeline plan

## Test strategy

- Adversarial verification runs with recorded verdicts in `runs/`
- Pre-audit filter: category match + concept search + protocol-level exclusion
- Each promoted axiom needs TestAX* gate proving it holds for target code
- MANIFEST.md tracks extracted vs on-disk inventory

## Migration notes

- README cites 1223 axioms; CLAUDE.md cites 2231 — corpus grows via extraction batches; query live count via Neo4j
- Stale axiom counts in consumer AGENTS.md are fixed by audit workflow, not workarounds
- Never promote transcript text or agent output to policy without decision record + executable gate
