# RFC decisions needed (for Ahmad)

All open questions of RFC-01, RFC-02 and RFC-03 in one place, with the RFC's recommendation and what has changed since
they were written. Nothing here is decided; each line waits for Ahmad's word. This PR (#46) stays unmerged until then.

## Changed since the RFCs were written

- **F1 (PR #49, 2026-11-13)** implements RFC-01 BC-1 and BC-2 in a smaller form: `policy.ACTOR_QUESTIONS` classes each
  actor question, and read-only and dry-run mode refuse those whose approve acts by itself. RFC-01 Q3 is therefore a
  question of ratifying the behaviour, not of adding it. If RFC-01 is approved, `OWNER_TIERS` and `ACTOR_QUESTIONS`
  should become one table (the Phase C gap analysis recommends one table, not two).
- **F1** also adds `Capability.stores` (a tier-0 capability that changes what Voice OS keeps is blocked in read-only
  mode). RFC-01's `EffectKind` should take it over rather than add a second flag.
- PR #45 (Phase B) is merged into `main` (`d8569b4`); this PR now targets `main`.

## RFC-01 Unified Authorization Gateway

| # | Question | RFC recommendation |
|---|---|---|
| Q1 | May `authgate.py` import `approvals`, `paths` and the leaf `authz`, or must the boundary be a strict leaf? | The split as written |
| Q2 | `voice-os listen`: give its Runtime the gateway and trail, or refuse tier ≥ 1 there? | The gateway |
| Q3 | Approve BC-1/BC-2 (read-only / dry-run for actor questions)? | Yes; now implemented by F1 (#49), ratify |
| Q4 | Effect guard scope (BC-6): keys/pointer/type first, or all at once? | Keys/pointer/type first |
| Q5 | A spoken revocation phrase now, or only Stop and reject? | None now |
| Q6 | Record blocked/previewed decisions in `approvals.jsonl` (BC-4)? | Yes |

## RFC-02 Trusted and Untrusted Data Types

| # | Question | RFC recommendation |
|---|---|---|
| Q1 | Allow pinned leaf → leaf imports (also RFC-03 Q1), or merge the secret shapes into `untrusted.py`? | Allow, pinned |
| Q2 | Approve BC-1/BC-2 (prompt bytes change), measured by `plan_eval` before and after? | Yes, gated on the comparison |
| Q3 | Should a plan built from untrusted text lose `autonomy auto` for tier-1 steps? | Not now; record `derived_from` first |
| Q4 | Persist provenance in memory rows (context.sqlite3 schema 3)? | Later, only if Q3 needs it |
| Q5 | Scrub local-model prompts (BC-4)? | Yes |

## RFC-03 Typed and Versioned Configuration

| # | Question | RFC recommendation |
|---|---|---|
| Q1 | Leaf → leaf imports (`parameters` → `secretshape`) | Same answer as RFC-02 Q1 |
| Q2 | Approve BC-2 (private value on a bad consent value)? | Yes |
| Q3 | Change any of the three `True` cloud-consent defaults to `False`? | Decide separately |
| Q4 | The first real version-2 change (brings the migration runner)? | RFC-01 Q5's `deny` line if wanted, else none |
| Q5 | Approve BC-3 (symlink and owner checks on the key file)? | Yes |
| Q6 | Where config copy-asides go | `state/backups/config/` |

## Suggested order of answering

1. RFC-01 Q3 (already built in #49) and RFC-02 Q1 / RFC-03 Q1 (one answer covers both).
2. RFC-01 Q1, Q4, Q6: they decide the first Phase C increments (central policy, C2).
3. RFC-03 Q2, Q5, Q6: small, independent.
4. RFC-01 Q2, Q5; RFC-02 Q2–Q5; RFC-03 Q3, Q4: later, with measurements.
