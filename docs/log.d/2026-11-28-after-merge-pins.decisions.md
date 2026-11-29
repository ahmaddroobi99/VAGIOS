# Decisions of batch after-merge-pins (W5-K), 2026-11-28

## D1. N-security-1 is met at BASE by W2-A and W5-S together; it is pinned, not changed

- Decision: no product change. `tests/test_after_merge_pins.py::ForgetTests` drives the autopilot on its real path
  (Actor.accept, autopilot, orchestrator, runtime, gateway; tests.test_autopilot_private_text.Rig with the stand-in
  local model) with a model-written step of each of "forget that", "that is wrong", "clear this task context",
  "forget this project", "forget the context" and "discard the change", in the first plan, in a decision and in a
  replan, after "read this page" and without it. Each one must leave a question waiting ("say approve"), an audit row
  `(2, "pending")` for its capability, the remembered page and the proposed change untouched, and after "reject"
  nothing forgotten and no question left.
- Why it holds: the six capabilities are tier 2 since W2-A (I-8), so the orchestrator's round stops at
  awaiting_approval for them whoever wrote the step; W5-S's must_ask covers tier 0-1 steps after untrusted text only.
- Evidence that the pin can fail: with `forget_last` put back to tier 0 (a mutation, reverted at once), the six
  "forget that" subtests fail (notes folder `forget-mutant-tier0.txt`).
- Test-side choices: "clear this task context" needs something remembered by the task in progress, so the test's
  memory reports one fixed task as in progress (`ContextStore.task_source`); the other five keep the real one. The
  replan path fails `cat missing-file.txt` in the temporary project, as tests/test_autopilot_private_text.py's own
  replan test does (a real `cat` in a temporary folder; Firefox and every other spawn fail the test).
- Alternatives: a unit test of stepcheck.check_step (would not show what the person meets); a probe per path in its
  own test method (36 methods for one property).

## D2. Settings lines: met at BASE (W2-0a and W2-F read one file); pinned, not changed

- Decision: no product change. `voice_os.report.read_guard` reads only effect_guard lines, so a spend_cap line it
  refuses (which reads the whole file CLOSED) leaves a valid guard line's value; a refused effect_guard line reads
  "off" and reads the file CLOSED, so a valid cap is never the only thing between the person and a spend (no cloud
  model is listed under CLOSED, `voice_os.llm.listed`).
- Pin: `tests/test_after_merge_pins.py::SettingsTests` (two tests): 3 valid guard spellings x 10 refused cap lines x
  both orders (60 subtests: guard value, `authgate.limit`'s result, CLOSED, the line named), and 5 refused guard lines
  x both orders beside a valid cap (10 subtests: CLOSED, a capped cloud model not listed, the line named, guard "off").
  Cases include cap lines that carry the words "effect_guard off" and guard lines that carry "spend_cap".
- Evidence that the pin can fail: with `read_guard` reading "off" whenever any line is refused (the behaviour before
  SEC-3), the first test fails all 60 subtests (`settings-mutant.txt`).
- Not in scope, noted: two effect_guard lines are read last-wins, so a refused guard line after a valid one reads
  "off" (SEC-3's own design, pinned in tests/test_effect_guard.py; the line is named by `settings_problem`).
- Alternatives: extending tests/test_spend_cap.py or tests/test_effect_guard.py (not this batch's files).


## D3. The integrator's two changes of the coverage ratchet, reviewed; the lists are held to "only shrink"

- 35652896 (`UNSTABLE` in tests/test_capability_coverage.py; conftest judges `RAN - UNSTABLE`): the six names are all
  on `NEVER_RUN` (pinned there by `UNSTABLE - NEVER_RUN == []`), so none of them is counted as having a test, and
  leaving them out of `RAN` can only hide a "take it off NEVER_RUN" message, never a lost test. The gateway sentinel's
  grant check (`Sentinel.wrap`) is untouched: a run of one of the six in a runtime suite without a grant for it still
  fails the test. Neither lets a capability lose its test unnoticed nor run without a grant.
- 3211106d (`test_task_history` in `T6_SUITES`, D20 of 2026-11-28-completion-run-1): the suite drives
  `export_task_history` through the actor and the gateway (no direct `.run(` or `granted(` in the file), so counting
  it as run is earned; adding a suite adds the sentinel's grant check to it and takes nothing away. The ratchet is
  judged only when every T6 suite ran whole in one process: true for `scripts/test_all.sh` full mode; in `--quick`
  mode it was never judged (test_m2, test_controls, test_autonomy, test_autofix are outside the quick categories
  already), so the new suite changes nothing there.
- Hole found (older than both changes): `NEVER_RUN` ("may only shrink") and `UNSTABLE` ("may only shrink too") were
  held to it by nobody. A capability whose test was lost, or a new capability with none (the export_task_history case
  of D20, done the other way), could be added to `NEVER_RUN` and the ratchet would pass.
- Decision: `tests/test_after_merge_pins.py::RatchetListTests` holds both lists to their names at this batch's BASE
  (116 and 6): taking a name off passes, adding one fails with "may only shrink". It also pins `test_task_history` in
  `T6_SUITES`, read with `ast` (importing tests/conftest.py again would add its audit hook twice). The two files are
  not edited (the section's rule).
- For the integrator: when a later batch legitimately takes names off `NEVER_RUN`, nothing here needs to change; when
  a capability is added with no test, the answer is a test in a T6 suite, not a name on the list.
- Deferred (the run's budget): finding why the six run only when the whole suite runs (an earlier test file leaves
  state in the process).
- Alternatives: a count only (a swap of one name for another would pass); a check in tests/test_capability_coverage.py
  itself (not this batch's file).

## D4. A4 rest (C2 of the review of W5-A first-run): the acceptance script's plan check can fail W1 and W3

- Decision: in `scripts/acceptance_auto.py` (test tooling) `plan_problems` also says (a) a workflow whose steps
  include `help` and whose dry run did not answer with the help answer itself (`said` must be a non-empty start of
  `voice_os.sites.help_speech()`; the dry run keeps 300 characters), and (b) each step the dry run refused: a record
  whose evidence is not a preview ("dry run", or voice_os.writing's "dry-run") and that `voice_os.contracts.classify`
  does not judge succeeded. `dry_run` returns the refused steps as `refused`.
- The fake desktop now holds a Mousepad window under the Voice OS window (`dry_run(editor=True)`, the default): W3's
  dry run said "The editor is not in focus." because the fake had nothing to write in, and only passed because the
  check looked at the logged capability. With the editor the step is "Writing in Mousepad." (`active mousepad`,
  verified: turning the writing mode on is not an effect; what would be typed stays a preview).
- Why the audit's classify and not "evidence is not dry run": start_writing's own dry run is a mode switched on and
  is recorded as succeeded with the evidence "active mousepad"; the blunter rule called it refused (`a4-run2.txt`).
- Tests: `tests/test_first_run.py::AcceptanceAutoTests::test_the_first_workflow_needs_the_help_answer_itself`,
  `::test_a_refused_step_fails_the_script`, `::test_the_real_dry_run_names_a_refused_step` (the real actor, no
  editor on the fake desktop); `_right` now gives the help answer for W1 and `refused: []`. The real-dry-run test
  (`test_the_expected_capabilities_are_what_the_real_dry_run_plans`) now also holds W1's answer and W3's refusal.
- Host note: voice_os.writing checks the fake window's process (the fake's pid 4242) by reading /proc/4242/cmdline
  (read only), as every Mousepad test with tests/test_dictation.py's Desk does.
- Alternatives: recording a refusal without failing (the review's optional wording; the section asks for a problem);
  matching W1's answer by a literal sentence (W5-L true-words changes help_speech's wording).

## D5. R1 of the task-history re-check: a step whose capability is no longer registered is withheld in the export

- Old behaviour: `voice_os.taskexport._private` looked the stored spec's capability up in `ctx.capabilities`; a name
  the table no longer holds (renamed or removed by an upgrade) gave None and read "not private", so the step's words
  and its task's goal were written to the file verbatim (review r2 probe: `old_private_reader_gone`).
- New behaviour: a name the table does not hold is private (`found is None or found.private`), as a step with no
  stored spec already was: its words are "", its task's goal is "" and the task is marked `withheld`; the capability's
  name is still written. Nothing the person is asked changes; the export holds less for such a task.
- Why: fail closed, the rule the module's docstring states for an unknown capability. The audit log keeps such a
  task's goal anyway (the review's note), so the harm was low.
- Test: `tests/test_task_history.py::SpecLessRowTests::test_a_step_whose_capability_is_no_longer_registered_has_its_words_withheld`.
- Alternatives: `capability not in table` in `history` beside `spec is None` (the same decision in a second place);
  dropping the step from the file (the history would lose a step).
- Its own commit, revertable alone.
