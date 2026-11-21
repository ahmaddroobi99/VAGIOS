# GIOS RFCs

Three design documents for Voice OS (Layla), written for Ahmad's approval of 2026-11-11 to design them. **Design
only: implementation is not approved.** No `src/` or `tests/` file changes with these documents. Branch
`docs/gios-rfcs` (worktree `.claude/worktrees/gios-rfcs`), based on `docs/gios-phase-b` at `6c1265a` (PR #45);
merged into `main` as PR #46 on 2026-11-14 (answers confirmed so far: `DECISIONS_NEEDED.md`). Every claim about the
code cites `file:line` at `6c1265a`. Written by Claude Code.

| RFC | Turns this ADR into a design | In one line | Status |
|---|---|---|---|
| [RFC-01](RFC-01-unified-authorization-gateway.md) | ADR-0006 (Proposed) | every privileged action passes `Gateway.authorise` and runs only while holding the `Grant` it returned; deny by default; AST ratchets and an effect guard prove no path skips it | Draft — design approved, implementation not approved |
| [RFC-02](RFC-02-trusted-untrusted-data-types.md) | ADR-0007 (Proposed) | external text is `Untrusted` with provenance; a model reads it only as `QuotedData` under one quoting rule; it acts only through the existing validators, now returning `Validated[T]`; only `Spoken` carries authority | Draft — design approved, implementation not approved |
| [RFC-03](RFC-03-typed-versioned-configuration.md) | ADR-0008 (Proposed) | a schema-version-1 reader that returns exactly today's values from today's files and reports what it ignores; versions that only add; reversible migrations written only on command; keys as an unprintable `Secret`, never in `config/` | Draft — design approved, implementation not approved |

Every open question of the three, with its recommendation and what changed since: [DECISIONS_NEEDED.md](DECISIONS_NEEDED.md).

ADR statuses are unchanged (still Proposed); each of ADR-0006, 0007, 0008 gains only a "See" line.

## What every RFC keeps

Tiers from `registry.tier_for` only; "approve" / "approve step" for tier 2, "approve submit" for tier 3, nothing for
tier 4; 15 s and 30 s expiries; the lease bounds; hands-free naming for tier 3; today's spoken lines; today's
`config/` files byte for byte; the budgets `ptt.py` ≤ 1,945 and `autopilot.py` ≤ 1,092 (ADR-0002); one flat package
(ADR-0003); new contracts in leaves (ADR-0005); persisted formats only by migration (ADR-0009). Anything that would
change what Ahmad hears, sees or stores is listed as a behaviour change in the RFC's §9 and needs his approval.

## How they fit together

```mermaid
flowchart LR
    S["secretshape (leaf)<br/>RFC-02 U0 = RFC-03 C0"] --> U["untrusted (leaf)<br/>RFC-02"]
    S --> P["parameters (leaf)<br/>RFC-03"]
    K["keystore (leaf)<br/>RFC-03"]
    Z["authz (leaf)<br/>RFC-01"] --> G["authgate<br/>RFC-01"]
    U -->|"Spoken: the approval phrase"| G
    P -.->|"later: narrowing-only deny list (RFC-01 Q5, RFC-03 Q4)"| G
```

Suggested order (MIGRATION_STRATEGY §4 puts parameters at 3, authorise at 5, QuotedData at 6): `secretshape` first
(both RFC-02 and RFC-03 need it); then RFC-03 C1–C4 and RFC-01 A1–A3 can proceed in parallel (no shared files except
`ptt.py`, where both are net-negative); RFC-02 U1 onwards after `secretshape`; RFC-02 U8 (`Spoken`) after RFC-01 A2.

## Findings made while writing (by reading the code; none was run)

| # | Finding | RFC |
|---|---|---|
| F1 | "Forget my task history" asks a tier-3 question and deletes stored tasks with no read-only check (`ptt.py:1243-1249`) | RFC-01 E4, BC-1 |
| F2 | The prototype listen path's `Runtime` has a private broker with no trail (`engine.py:184-190`, `222`) | RFC-01 E6, BC-5 |
| F3 | `autopilot._data` neutralises only the exact spelling `</data>` (`autopilot.py:166`) | RFC-02 E2 |
| F4 | Page text, files and drafts go into `<page_text>`, `<file>`, `<draft>` blocks with no neutralisation (`codehelp.py:259`, `340`, `rewrite.py:94`, `assistant.py:287-292`, `testgen.py:89`); "describe my screen" puts OCR text in no block (`awareness.py:145-147`) | RFC-02 E3–E6 |
| F5 | The autopilot's observation merges titles, memory, command output and OCR into one block, losing provenance (`ptt.py:988-1008`, `autopilot.py:176`) | RFC-02 E9 |
| F6 | A present but misspelt consent value falls back to the default, and three consent defaults are `True` (`report.py:52-58`, `81-83`) | RFC-03 §1.2, BC-2 |
| F7 | The key file check follows symlinks and does not check the owner (`assistant.py:66-82`) | RFC-03 §1.3, BC-3 |

## Open questions for Ahmad, all RFCs

| # | Question | Recommendation |
|---|---|---|
| RFC-01 Q1 | May the boundary `authgate` import `approvals`, `paths` and the leaf `authz` (contract in a leaf, boundary not)? | yes |
| RFC-01 Q2 | Listen path: gateway + trail, or refuse tier ≥ 1 there? | gateway |
| RFC-01 Q3 | Read-only / dry-run apply to the actor's own questions (BC-1, BC-2)? | yes |
| RFC-01 Q4 | Effect guard enforcement: keys/pointer/typing first? | yes, first |
| RFC-01 Q5 | A spoken revocation phrase now? | no; Stop and reject suffice |
| RFC-01 Q6 | Record blocked / previewed decisions in `approvals.jsonl` (BC-4)? | yes |
| RFC-02 Q1 = RFC-03 Q1 | Allow leaf → leaf imports (a pinned set), amending how ADR-0005 is applied? | yes, pinned |
| RFC-02 Q2 | Accept prompt-byte changes (BC-1, BC-2) with a `plan_eval` comparison before and after? | yes |
| RFC-02 Q3 | Taint-aware autonomy (ask before tier-1 steps of a plan that read untrusted text)? | not now; measure with `derived_from` first |
| RFC-02 Q4 | Persist provenance in memory rows (context store schema 3)? | later, only if Q3 needs it |
| RFC-02 Q5 | Scrub local-model prompts too (BC-4)? | yes |
| RFC-03 Q2 | A misspelt consent value means "private", not the default (BC-2)? | yes |
| RFC-03 Q3 | Change any of the three `True` consent defaults? | decide separately |
| RFC-03 Q4 | The first real schema-version-2 change (which brings the migration runner)? | the deny list, if RFC-01 wants persistent revocation |
| RFC-03 Q5 | Symlink and owner checks on the key file (BC-3)? | yes |
| RFC-03 Q6 | Copy-asides of `config/` files in `state/backups/config/`? | yes |
