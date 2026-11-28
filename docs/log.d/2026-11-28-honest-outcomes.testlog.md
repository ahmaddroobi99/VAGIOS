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

## N-tasks-1 (decision H4a)

- Before the change: `pytest -q tests/test_honest_outcomes.py` → 3 failed, 8 passed (`n1-fail.txt`): the
  may-have-acted evidence classified FAILED; the Stop row had no step (`('', '')`); the task said "Stopped after 1
  of 3 steps.". FAIL, as expected.
- After, first run: `pytest -q tests/test_honest_outcomes.py tests/test_browse.py tests/test_orchestrator.py
  tests/test_supervise.py tests/test_fileops.py tests/test_e2e_scenarios.py tests/test_contracts.py tests/test_m1.py
  tests/test_m2.py tests/test_c1_contracts.py tests/test_step_tokens.py tests/test_console_live.py
  tests/test_console_dashboard.py tests/test_effect_events.py tests/test_effect_guard.py
  tests/test_single_schedule_cancel.py tests/test_actor_gateway.py` → 1 failed, 377 passed (`n1-focused.txt`): the
  moved pin `tests/test_browse.py::StepTests::test_stop_during_a_step_ends_the_run` (its Stop comes after step 2's
  click). Pin moved as decision H4a says.
- After the pin moved and a race-at-the-end test was added: `pytest -q tests/test_honest_outcomes.py
  tests/test_browse.py` → 38 passed, 15 subtests passed (`n1-focused2.txt`). PASS.

## The owner's list of false successes (decision H5)

- `pytest -q` on the ten tests H5 names in `test_save_check`, `test_task_history`, `test_bridge_results`,
  `test_app_start`, `test_projectreport`, `test_send_verification`, `test_cross_safety`,
  `test_single_schedule_cancel`, with `tests/test_honest_outcomes.py` → 21 passed, 17 subtests passed
  (`h5-named.txt`); the two click tests in `test_keyactions` and `test_hints` → 2 passed (`h5-named2.txt`). PASS:
  every case of the list is pinned on this branch; no new test was needed.

## Round 1, C1: an unconfirmed check after the time limit (decision H6)

- Before the fix (the code of `e552a412` with the new tests, an export): `pytest -q tests/test_honest_outcomes.py
  -k TimeLimitTests` → 19 failed, 5 passed (`c1-fail.txt`): 17 subtests (every unconfirmed evidence with
  "; finished after its time limit" read FAILED), the runtime-path probe (FAILED) and the orchestrator probe (the
  tier 0 step run twice). FAIL, as expected.
- After: `pytest -q tests/test_honest_outcomes.py tests/test_contracts.py tests/test_step_tokens.py
  tests/test_supervise.py tests/test_orchestrator.py tests/test_c1_contracts.py tests/test_console_live.py
  tests/test_lifecycle_states.py tests/test_audit_log.py` → 172 passed, 1362 subtests passed (`c1-focused.txt`).
  PASS.
