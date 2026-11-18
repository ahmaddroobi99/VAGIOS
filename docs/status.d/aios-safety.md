# Batch aios-safety (branch `aios/safety`, base `0733483` = main `4cb28e9` + the program design)

Overnight program of 2026-11-17, SAFETY workstream (`docs/aios/GENERAL_OS_DESIGN.md` §1, §7): the four remaining
critical fixes of `docs/gios/phase-c/C1_ACTION_REGISTRY.md` §5.3 and §9, in Ahmad's order.

| Fix | Write-up | Failing tests first | Fix | State |
|---|---|---|---|---|
| I-4 (P0) propose_fix binds its project | `docs/gios/phase-c/I4_PROJECT_BINDING.md` | `tests/test_project_binding.py` (4 + 3) | done | fixed; live checks MANUAL-PENDING |
| I-5 (P0) task commands during dictation | `docs/gios/phase-c/I5_DICTATION_COMMANDS.md` | `tests/test_dictation_commands.py` (10 + 2) | done | fixed; live checks MANUAL-PENDING |
| I-9 (P0) planned steps through the runtime gate | `docs/gios/phase-c/I9_PLANNED_STEPS.md` | `tests/test_planned_steps.py` (3 + 1) | done | fixed; live checks MANUAL-PENDING |
| I-3 (P1) equivalent operations, equal tiers | `docs/gios/phase-c/I3_EQUIVALENT_TIERS.md` | `tests/test_equivalent_tiers.py` (7 + 4) | in progress | in progress |

Blockers: none. Not merged, not pushed: Ahmad's word. Live checks: MANUAL-PENDING per write-up.
