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
