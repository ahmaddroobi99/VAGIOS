# Batch aios-safety (branch `aios/safety`, base `0733483` = main `4cb28e9` + the program design)

Overnight program of 2026-11-17, SAFETY workstream (`docs/aios/GENERAL_OS_DESIGN.md` §1, §7): the four remaining
critical fixes of `docs/gios/phase-c/C1_ACTION_REGISTRY.md` §5.3 and §9, in Ahmad's order.

| Fix | Write-up | Failing tests first | Fix | State |
|---|---|---|---|---|
| I-4 (P0) propose_fix binds its project | `docs/gios/phase-c/I4_PROJECT_BINDING.md` | `tests/test_project_binding.py` (4 + 3) | done | fixed; live checks MANUAL-PENDING |
| I-5 (P0) task commands during dictation | `docs/gios/phase-c/I5_DICTATION_COMMANDS.md` | `tests/test_dictation_commands.py` (10 + 2) | done | fixed; live checks MANUAL-PENDING |
| I-9 (P0) planned steps through the runtime gate | `docs/gios/phase-c/I9_PLANNED_STEPS.md` | `tests/test_planned_steps.py` (3 + 1) | done | fixed; live checks MANUAL-PENDING |
| I-3 (P1) equivalent operations, equal tiers | `docs/gios/phase-c/I3_EQUIVALENT_TIERS.md` | `tests/test_equivalent_tiers.py` (7 + 4) | done | fixed; live checks MANUAL-PENDING |

Blockers: none. Not merged, not pushed: Ahmad's word. Live checks: MANUAL-PENDING per write-up.

Commits: I-4 `5da6e1c` (write-up, failing tests), `e38329f` (fix); I-5 `88010fc`, `8515d28`; I-9 `430c6fc`, `fd800f6`;
I-3 `259826e` and the fix commit after it. Whole suite after each fix: 2787, 2799, 2803, 2814 passed (7027 subtests),
about 370–384 s each under the shared lock. `ptt.py` 1,943 → 1,882 lines (budget lowered to match). Hands-free
nameless phrases: 406 of 759, unchanged. No resident-memory or latency measurement was taken (no runtime path ran).

Next: an independent review of the branch, then Ahmad's decisions (each write-up §6) and the live checks (§5). Left
for Ahmad, not changed: I-5's other command branches during Mousepad/page dictation (I5 §3), I-3's D4–D6 (the writer's
revision undo record, cancelling a schedule, "scratch that" without a read-back).
