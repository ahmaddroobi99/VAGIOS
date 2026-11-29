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
