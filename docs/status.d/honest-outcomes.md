# Status — honest-outcomes (W5-C)

Branch `fix/honest-outcomes` from `1f8a62e1` (the integration branch after W2-0a). Section "W5-C honest-outcomes" of
`state/verification/mission-2026-11-25/plan/WAVES.md`. Decisions: `docs/log.d/2026-11-28-honest-outcomes.decisions.md`.

| Item | Requirement | Test | State |
|---|---|---|---|
| A5 | outcome verification: a step that may have acted after its time limit is UNKNOWN | `tests/test_honest_outcomes.py::TimeLimitTests` (4 tests) | done |
| A3 | keys whose effect is not seen are delivered, not proved | `::KeyPressTests::test_keys_with_no_visible_effect_are_delivered_not_proved` | open |
| N-tasks-2 | a self-reported result is not logged "proved" | `::SelfReportedTests::test_a_self_reported_result_is_not_logged_as_proved` | open |
| N-tasks-1 | a Stop during a step names it and says it may have acted | `::StopTests::test_a_stop_during_a_step_names_the_step_and_says_it_may_have_acted` | open |

Next step: A3 (see the decisions file, H2). Resource use: unit tests only, no measurement needed.
