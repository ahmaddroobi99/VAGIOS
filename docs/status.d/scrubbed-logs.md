# scrubbed-logs (W5-I, branch fix/scrubbed-logs, base 5a0bb876)

Milestone: the completion run of 2026-11-25 (release candidate), wave 5, batch I. Decisions:
docs/log.d/2026-11-28-scrubbed-logs.decisions.md; test runs: docs/log.d/2026-11-28-scrubbed-logs.testlog.md.

Checklist (requirement or finding → test):

- [x] S5 (review r1 of W5-S): an autopilot step that reads project files asks before their text goes to a cloud model
  (E1) → tests/test_untrusted_steps.py::FileReplyTests (4 tests)
- [x] R5 and R6 (review r3 of W5-S): the destination approve binds the cloud models it named (E2) →
  tests/test_untrusted_steps.py::RouteBindingTests (2 tests), ::ProjectFileOutputTests::
  test_with_route_lines_for_check_and_plan_the_question_names_both_and_only_they_get_the_text
- [x] S3 (review r1 of W5-S): a page's title is page text for the step check (E3) →
  tests/test_untrusted_steps.py::TitleTests (3 tests)
- [x] B4 (panel B): command and test-run logs written through the scrubber, and pruned (E4) →
  tests/test_scrubbed_logs.py::CommandLogTests (4 tests), ::TestRunLogTests (2 tests)
- [x] B5 (panel B): every configured provider's key shape is scrubbed (E5) →
  tests/test_scrubbed_logs.py::ProviderKeyTests (2 tests)
- [x] B6 (panel B): the fix-the-tests question says model-written code runs unseen (E6) →
  tests/test_autofix.py::QuestionTests (2 tests)

Blockers: none. Every item of the section is done; next step: the coordinator's merge. Resource use: no new process, thread or file; tests only.
