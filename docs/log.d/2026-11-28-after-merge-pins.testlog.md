# Test log of batch after-merge-pins (W5-K), 2026-11-28

Raw outputs: state/verification/mission-2026-11-25/after-merge-pins/ (main checkout).

## N-security-1

- `flock -w 3600 state/pytest.lock .venv/bin/python -m pytest -q tests/test_after_merge_pins.py` at BASE 1f8a62e1,
  first draft: 6 subtests failed, all "clear this task context": nothing was remembered for the plan's task, so the
  step said "I remember nothing about this task" and asked nothing (a test set-up gap, not a defect) (`forget-run1.txt`).
- With the task in progress seeded: `1 passed, 36 subtests passed` (`forget-run2.txt`, `forget-run4.txt`). PASS.
- Mutation `forget_last` tier 2 -> 0 (src/voice_os/remember.py:702, reverted): `6 failed` (the "forget that"
  subtests), so the pin detects a forget that runs unasked (`forget-mutant-tier0.txt`).

## Settings lines

- Mutation (scratch script, `read_guard` -> "off" whenever `settings_problem` says a line is refused), run with
  `python -m unittest`-style loader under the lock: `FAILED (failures=60)` (`settings-mutant.txt`): the pin detects a
  cap line that lowers the guard.
- `flock -w 3600 state/pytest.lock .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_after_merge_pins.py`:
  `3 passed, 106 subtests passed` (`settings-run1.txt`). PASS.

## The integrator's two changes of the coverage ratchet

- Mutations (scratch script, the lists replaced in the imported module, `RatchetListTests` run with unittest under
  the lock; `ratchet-mutant.txt`): export_task_history added to NEVER_RUN -> FAILS; read_page added to UNSTABLE ->
  FAILS; a swap (open_file off, export_task_history on) -> FAILS; open_file taken off NEVER_RUN -> passes. PASS.
- `flock -w 3600 state/pytest.lock .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_after_merge_pins.py
  tests/test_capability_coverage.py`: `9 passed, 106 subtests passed` (`ratchet-run1.txt`). PASS.

## A4 rest (acceptance_auto)

- Tests first: `flock ... pytest -q -p no:cacheprovider tests/test_first_run.py -k AcceptanceAuto` at ffb9d560 + the
  new tests: `4 failed, 4 passed` (the three new tests and their subtests: no help-answer check, no `refused`, no
  `editor` parameter) (`a4-run1.txt`). FAIL
  as expected.
- With "evidence is not dry run" as the refusal rule: W3's real dry run with the editor was called refused
  ("Writing in Mousepad. (active mousepad)") (`a4-run2.txt`); the rule became the audit's classify.
- After the change: `flock ... pytest -q -p no:cacheprovider tests/test_first_run.py`: `16 passed, 11 subtests
  passed` (`a4-run3.txt`). PASS.
- MANUAL-PENDING: none (the script itself loads the speech model and both voices; it was not run here, by the
  memory rule; its tests stand the model in).

## R1 of task-history (taskexport)

- Test first: `flock ... pytest -q -p no:cacheprovider tests/test_task_history.py -k SpecLess`: `1 failed, 1 passed`,
  the goal and words "show me the python files in zebraquartz" exported with `withheld: false` (`r1-run1.txt`). FAIL
  as expected.
- After the change: `flock ... pytest -q -p no:cacheprovider tests/test_task_history.py`: `12 passed` (`r1-run2.txt`).
  PASS.
