# release-defects (branch fix/release-defects, base 4fa4874b)

Milestone: the first usable release (2026-12-19): the defects that keep requirement rows failing in
docs/VOICE_OS_SYSTEM_SPECIFICATION.md section 3. Decisions: docs/log.d/2026-12-19-release-defects.decisions.md; test
runs: docs/log.d/2026-12-19-release-defects.testlog.md.

Checklist (defect → test):

- [x] N-run-14 (rows X03, B4): a secret's name joined to another word by `_`, `.`, `-` or camel case, or with a short
  ending, withholds its line in the command and test-run logs (D1) →
  tests/test_scrubbed_logs.py::CommandLogTests::test_a_secret_name_joined_to_another_word_withholds_its_value_in_the_log,
  ::test_a_secret_word_inside_a_longer_word_a_file_name_or_a_test_id_stays_in_the_log,
  ::TestRunLogTests::test_a_joined_secret_name_a_test_prints_is_not_written_to_the_test_run_log
- [x] N-run-15 (rows X03, B4): a bracket that never closes withholds only the lines indented under its name, in the log,
  the reply and the model's copy; a FAILED or traceback line keeps its path (D2, D3) →
  tests/test_scrubbed_logs.py::UnclosedBracketTests (5 tests), ::FixLoopPathTests (2 tests)
- [ ] D2 and D3 (rows I04, I11, GB4): `voice-os check`
- [ ] N-run-3 and the B1 residual (rows S06, X05, X06): a window title is not the person's words
- [ ] A3 and N-tasks-2 (rows S13, S14, R12, V01): unconfirmed key presses and self-reported steps
- [ ] C2 residual (rows L01, L11, GF4): a helper tracked after end_signalled
- [ ] N-run-16, N-run-18 (if time remains)

Blockers: none so far. Live checks: none run (no desktop, microphone or browser actions in this batch).

Next step: D2 and D3.
