# ADR-0003: A modular monolith in `src/voice_os/`; no §8 folder moves

- **Status:** Accepted (Ahmad, 2026-11-11, decision 3)
- **Context:** The directive proposes 18 top-level boundaries (`docs-GIOS/1.md` §8) and also says "do not move working
  code unnecessarily; favour incremental extraction and compatibility adapters; start with a modular monolith".
  Phase A showed that mapping today's modules onto those boundaries gives 29 mutually dependent boundary pairs and one
  62-module strongly connected component at run time (DEPENDENCY_GRAPH §2, §4); re-measured on `5f3afbf`, the
  component is unchanged (TARGET_ARCHITECTURE §0).

## Decision

All code stays in the flat package `src/voice_os/`. The §8 names are a vocabulary for classifying modules
(`docs/gios/phase-a/tools/planes.tsv`), not directories. New architecture enters as new flat modules (leaves, ADR-0005);
existing modules adopt them in place. A sub-package may be proposed only for a group of modules that has no import
back-edge out of the group, measured with `docs/gios/phase-a/tools/import_graph.py`, and only with Ahmad's approval.

## Consequences

- No import path of an existing module changes; packs, tests, `scripts/` and the CLI are untouched.
- The import graph tool is the gate for any future package: zero back-edges, measured, not argued.
- The new module is named `lifecycle_states.py` because `lifecycle.py` already exists (single instance, autostart,
  settings; `lifecycle.py:130-149`) and means process lifecycle.

## Alternatives considered

- *Move modules into §8 folders now with re-export shims:* rejected; renames the tangle, doubles import paths, and
  touches files owned by other work.
- *Split into services:* rejected; no measured requirement (directive §8 "only when measurable requirements justify").
