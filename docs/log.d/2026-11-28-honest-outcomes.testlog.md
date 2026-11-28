# Test log — honest-outcomes — 2026-11-28

Branch `fix/honest-outcomes` from `1f8a62e1`. Raw outputs are in
`state/verification/mission-2026-11-25/honest-outcomes/` of the main checkout. Every pytest run held
`state/pytest.lock`.

## A5 (decision H1)

- Before the change: `pytest -q tests/test_honest_outcomes.py` → 5 failed, 2 passed (`a5-fail.txt`): the three
  late or after-limit evidence strings classify FAILED; the runtime step whose notes write came after its limit
  reads FAILED; the orchestrator tried the timed-out step again and went on (`ran` was `['open git hub', 'open git
  hub', 'open its read me', 'open its read me']`). FAIL, as expected.
- After: `pytest -q tests/test_honest_outcomes.py tests/test_contracts.py tests/test_step_tokens.py
  tests/test_orchestrator.py tests/test_supervise.py tests/test_console_dashboard.py tests/test_console_live.py` →
  115 passed, 42 subtests passed (`a5-focused.txt`). PASS.

## A3 (decisions H2a, H2b): deferred, nothing committed

- The tried change's focused tests passed (`a3-focused2.txt`: 107 passed), but the gate's targeted run failed
  (`gate3.txt`): `tests/test_choose.py::ThemeGoalTests::test_a_theme_goal_runs_as_a_plan_and_waits_for_approve_before_the_theme_changes`
  and `::AllThemesTests::test_a_refused_approval_changes_nothing_and_ends_the_plan` stop after the Ctrl+K Ctrl+T
  step. FAIL; the change was withdrawn (`a3-tried.patch` in the notes), decision H2b.

## N-tasks-2 (decision H3a)

- Before the change: `pytest -q tests/test_honest_outcomes.py` → 2 failed, 5 passed (`n2-fail.txt`): the
  self-reported ok was logged `proved`; `authz.VERIFICATION` had no `reported`. FAIL, as expected.
- After: `pytest -q tests/test_honest_outcomes.py tests/test_effect_events.py tests/test_effect_enforce.py
  tests/test_effect_guard.py tests/test_c1_contracts.py tests/test_actor_gateway.py tests/test_console_server.py
  tests/test_studio.py tests/test_console_live.py tests/test_e2e_scenarios.py tests/test_single_schedule_cancel.py
  tests/test_step_tokens.py tests/test_c0_ratchets.py tests/test_authgate.py tests/test_m1.py tests/test_m2.py
  tests/test_contracts.py tests/test_orchestrator.py` → 471 passed, 1794 subtests passed (`n2-focused3.txt`). PASS.
