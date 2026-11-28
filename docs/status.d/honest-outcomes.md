# Status — honest-outcomes (W5-C)

Branch `fix/honest-outcomes` from `1f8a62e1` (the integration branch after W2-0a). Section "W5-C honest-outcomes" of
`state/verification/mission-2026-11-25/plan/WAVES.md`. Decisions: `docs/log.d/2026-11-28-honest-outcomes.decisions.md`.

| Item | Requirement | Test | State |
|---|---|---|---|
| A5 | outcome verification: a step that may have acted after its time limit is UNKNOWN | `tests/test_honest_outcomes.py::TimeLimitTests` (7 tests) | done; round 1 C1 fixed: decision H6 |
| A3 | keys whose effect is not seen are delivered, not proved | none committed (tried: `a3-tried.patch` in the notes); the reply pinned by `tests/test_keyactions.py::KeyRunTests::test_keys_go_to_the_window_in_use_after_it_is_in_front` | deferred: decision H2b; exact record H8 and KNOWN_LIMITS 2.5 |
| N-tasks-2 | a self-reported result is not logged "proved" | `::SelfReportedTests` (3 tests) | done: decision H3a |
| N-tasks-1 | a Stop during a step names it and says it may have acted | `::StopTests` (6 tests) | done: decisions H4a, H7 (round 1 C2: the approved-step path; C3: the began boundary; a single command says it too) |
| false successes (DIRECTIVE_11 §6) | each case of the owner's list has a test | named in decision H5 | already met (A3 stays open) |

Next step: none in this batch; A3 needs a batch that owns contracts.Outcome's readers (decision H2b). Resource use: unit tests only, no measurement needed.

Round 1 of the review (`review-r1-full.json`): C1 fixed (H6), C2 fixed (H7), C3 tested (H7), C4 listed (H8), C5 fixed (H7).
