# Test log: scrubbed-logs (W5-I, branch fix/scrubbed-logs, base 5a0bb876)

Raw outputs: state/verification/mission-2026-11-25/scrubbed-logs/ (main checkout).

## S5 (E1): a step that reads project files asks first

- Red, at base code with the new tests: `flock ... pytest -q tests/test_untrusted_steps.py -k FileReplyTests` →
  2 failed, 2 passed (s5-red.txt): `test_with_cloud_files_yes_a_read_document_step_asks_before_its_text_goes` and
  `test_a_rejected_read_document_step_sends_nothing` ran the step unasked ("Done, 1 steps. plans.txt ... basilux
  crocint junipox ..."). The two that pin today's safe behaviour (cloud_files no; local route) passed. FAIL as
  expected.
- Focused, with the change: `flock ... pytest -q tests/test_untrusted_steps.py tests/test_autopilot_private_text.py
  tests/test_autopilot_private_text_sweep.py tests/test_consent_fixes.py tests/test_autonomy.py tests/test_ws_recovery.py
  tests/test_injection.py tests/test_recheck3_consent_findings.py tests/test_recheck2_consent_findings.py
  tests/test_recheck_consent_findings.py tests/test_review_consent_findings.py tests/test_e2e_scenarios.py
  tests/test_taskplan.py tests/test_orchestrator.py tests/test_secret_withholding.py` → 1 failed, 288 passed, 775
  subtests passed (s5-focused.txt). The failure is the pin E1 moves
  (`SentWhenAllowedTests.test_project_files_are_sent_and_declared_when_cloud_files_is_on`: the step now asks first);
  the pin was moved as E1 says. PASS after the move: see the gate below.
- Gate: `scripts/gate.py --targeted --base 5a0bb876 --message-file msg-s5.txt` → exit 0, every check PASS (targeted
  included), one advisory (the base has no recorded whole-suite run) (gate1.txt). PASS.

## R5 and R6 (E2): the destination approve binds the cloud models it named

- Red, at the base code with the new tests: `flock ... pytest -q tests/test_untrusted_steps.py -k RouteBindingTests`
  → 2 failed (r5-red2.txt): asked again: "'changed since I asked' not found in 'Done, 1 steps. ...'" (the approve ran
  the step at once with Alpha back); after the approve: file text reached alpha.invalid, which the question had not
  named. FAIL as expected. (r5-red.txt is the first draft of the second test, whose pause ended too late to show it.)
- R6's test `test_with_route_lines_for_check_and_plan_the_question_names_both_and_only_they_get_the_text` passes at
  the base (r5-red.txt, 1 passed): it is the re-checker's RouteOrders case, which fails under the mutations D10
  (`routes[0]`) and D10b (`routes[-1]`) (untrusted-steps/review-r3-recheck/mutations-probe.log). It pins R1 against
  them; the two older route-line tests did not.
- Focused, with the change: `flock ... pytest -q tests/test_untrusted_steps.py tests/test_autopilot_private_text.py
  tests/test_autopilot_private_text_sweep.py tests/test_consent_fixes.py tests/test_autonomy.py tests/test_ws_recovery.py
  tests/test_injection.py tests/test_recheck3_consent_findings.py tests/test_recheck2_consent_findings.py
  tests/test_recheck_consent_findings.py tests/test_review_consent_findings.py tests/test_e2e_scenarios.py
  tests/test_cloud_route.py tests/test_routes.py tests/test_cloud_consent.py tests/test_secret_withholding.py
  tests/test_size_budget.py` → 1 failed, 307 passed, 822 subtests passed (r5-focused.txt). The failure was the new
  test's own last assertion, which wanted the file text at both clouds after the second approve; Alpha answers
  first, so Beta is never asked. The assertion now says what the binding promises: Alpha got it, and nothing went
  beyond the two named. PASS after that correction: see the gate below.
- Gate: `scripts/gate.py --targeted --base 5a0bb876 --message-file msg-r5.txt` → exit 0, every check PASS (targeted
  included, with the corrected assertion), one advisory (the base has no recorded whole-suite run) (gate2.txt). PASS.
