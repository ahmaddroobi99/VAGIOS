# Batch aios-effects (aios/effects)

- Milestone: the AIOS program's EFFECTS workstream (`docs/aios/GENERAL_OS_DESIGN.md` §7): C1.1, C1.2, C1.3 and C1.5
  of `docs/gios/phase-c/C1_ACTION_REGISTRY.md`, then the catalog and `docs/ARCHITECTURE.md`. Base `0733483`. Ahmad,
  2026-11-17: "Just make it voice to action — effect model."
- Scope: `voice_os.authz` (new leaf: effect kinds, categories, reversibility, `CONTRACT_SCHEMA` 2, the owner table);
  `effects`, `category`, `rollback`, `reversible` on all 146 capabilities; `stores` became the `memory` effect; the
  audit record's contract keys and `step_tier`; the owner table read where the actor, the forms and the writer ask,
  failing closed; the gate's `contracts` check; `tests/test_c1_contracts.py`, `tests/test_c1_owners.py`,
  `tests/fixtures/direct-phrases.txt`; the catalog and ARCHITECTURE §11.
- Checklist:
  - C1.1 [x] `c1fc74e` (whole suite 2798 passed); C1.2 [x] `a8fb805` (2803); C1.3 [x] `7a667d1` (2818); C1.5 [x]
    `0874871`; catalog and ARCHITECTURE.md [x] `34a516c`; whole suite at the head [x] (test log);
  - gate per commit [x]; mutations [x] (each caught, the gate's check included);
  - independent review [ ]; Ahmad's word on the decisions marked "for Ahmad to confirm" [ ]; merge (needs Ahmad) [ ].
- Next: integration (declare the four contract fields on the new capabilities of NAV and CONSOLE; update the pinned
  tables the failing tests name), an independent review, Ahmad's word.
- Not started: C1.4 (argspec), skipped as instructed.
- Integration note: SAFETY's I-3 fix may raise tiers that `GOLDEN_TIERS` and `DECISIONS` pin (click close/quit/exit,
  Ctrl+Z), and its edits may move C0.x sites that `tests/test_c1_owners.py` `PATHS` places: update them in the same
  merge, as the reviewed changes they are. Conflicts expected in `ptt.py` (line 31, `_ask_confirm`), `runtime.py`
  (`_begin_step`, `_log`) and `scripts/test_report.py` line 24.
- Resources: no service started; every test run under the shared lock; whole suite about 370–390 s per run.
