# Batch aios-effects (aios/effects)

- Milestone: the AIOS program's EFFECTS workstream (`docs/aios/GENERAL_OS_DESIGN.md` §7): C1.1, C1.2, C1.3 and C1.5
  of `docs/gios/phase-c/C1_ACTION_REGISTRY.md`, then the catalog and `docs/ARCHITECTURE.md`. Base `0733483`. Ahmad,
  2026-11-17: "Just make it voice to action — effect model."
- Scope: `voice_os.authz` (new leaf: effect kinds, categories, reversibility, `CONTRACT_SCHEMA` 2, the owner table);
  `effects`, `category`, `rollback`, `reversible` on all 146 capabilities; `stores` became the `memory` effect; the
  audit record's contract keys and `step_tier`; the owner table read where the actor, the forms and the writer ask,
  failing closed; the gate's `contracts` check; `tests/test_c1_contracts.py`, `tests/test_c1_owners.py`,
  `tests/fixtures/direct-phrases.txt`.
- Checklist:
  - C1.1 [x] (`c1fc74e`, whole suite 2798 passed); C1.2 [x] (`a8fb805`, 2803 passed); C1.3 [ ] (in progress);
    C1.5 [ ]; catalog and ARCHITECTURE.md [ ];
  - gate per commit [x so far];
  - independent review [ ]; Ahmad's word on the decisions marked "for Ahmad to confirm" [ ]; merge (needs Ahmad) [ ].
- Next: C1.3's gate and commit, then C1.5.
- Not started: C1.4 (argspec), skipped unless everything else is done and green.
- Integration note: SAFETY's I-3 fix may raise tiers that `GOLDEN_TIERS` and `DECISIONS` pin (click close/quit/exit,
  Ctrl+Z): update those rows in the same merge, as the reviewed change they are.
