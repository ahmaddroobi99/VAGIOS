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
