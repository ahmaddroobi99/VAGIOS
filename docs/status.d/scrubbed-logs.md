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

Review round 1 (reviews r1 correctness and security of 1e2e2c02; the coordinator's answer 1):

- [x] C1, C2, S2, C4, C3, S6 M11, S5 (E7): a log holds no secret, its header and paths are kept →
  tests/test_scrubbed_logs.py CommandLogTests (2 new), FixLoopLogTests, CliAnswerLogTests (2), TestRunLogTests (2 new),
  PruneFolderTests, ProviderKeyTests::test_csk_inside_a_word_is_not_a_cerebras_key; docs/KNOWN_LIMITS.md (S5)
- [x] S3, S6 M8 (E8): a tab's title said back by switch_tab is page text →
  tests/test_untrusted_steps.py TitleTests::test_a_tab_title_said_back_by_switch_tab_is_page_text,
  ::test_an_unknown_programs_window_title_in_the_open_windows_line_is_page_text;
  tests/test_consent_fixes.py::RevealsNothingTests (pin moved)
- [x] S4, S6 M10 (E9): an autopilot request is sent only on the route it was screened for →
  tests/test_untrusted_steps.py RouteBindingTests::
  test_a_cloud_that_comes_back_between_the_screening_and_the_send_gets_none_of_the_file_text,
  ::test_two_approves_bind_only_the_models_both_named
- [x] S1 (E11): E3's residuals named → docs/KNOWN_LIMITS.md 2.5, the result's findings
- [x] S7 (E10): the fix-the-tests question says the changes it makes can be undone →
  tests/test_autofix.py::QuestionTests::test_the_question_says_model_written_code_runs_unseen (pin moved)

Blockers: none. Every item of the section is done; next step: the coordinator's merge. Resource use: no new process, thread or file; tests only.

Review round 2 (re-check of 702523bc; the coordinator's answer 2):

- [x] R1 (E12): a log withholds a secret written after its name and a space; paths and test ids stay →
  tests/test_scrubbed_logs.py CommandLogTests::test_a_secret_written_after_its_name_and_a_space_is_not_written_to_the_log,
  ::test_the_paths_of_test_files_named_for_a_secret_word_stay_in_the_log
- [x] R2 (E13): the reply, the lines shown and the model's copy of a command's output withhold a value on the lines
  after its name (it reached a cloud model with cloud_command_output yes) → tests/test_scrubbed_logs.py
  ReplyNextLineTests (3 tests: the four shapes, the same through the actor to a cloud request, the ordinary-line pin)
- [x] R4: E9's local case pinned → tests/test_untrusted_steps.py RouteBindingTests::
  test_a_request_screened_for_this_computer_sends_no_file_text_when_a_cloud_comes_back
- [x] R5: the stale comment of commands.run_command corrected; E10 now stands before E11
- [ ] R3 (not blocking): an unclosed bracket after a secret's name in a test's output withholds every later log line;
  fails closed; deferred with its next step in the result's remaining
