# Test log of batch after-merge-pins (W5-K), 2026-11-28

Raw outputs: state/verification/mission-2026-11-25/after-merge-pins/ (main checkout).

## N-security-1

- `flock -w 3600 state/pytest.lock .venv/bin/python -m pytest -q tests/test_after_merge_pins.py` at BASE 1f8a62e1,
  first draft: 6 subtests failed, all "clear this task context": nothing was remembered for the plan's task, so the
  step said "I remember nothing about this task" and asked nothing (a test set-up gap, not a defect) (`forget-run1.txt`).
- With the task in progress seeded: `1 passed, 36 subtests passed` (`forget-run2.txt`, `forget-run4.txt`). PASS.
- Mutation `forget_last` tier 2 -> 0 (src/voice_os/remember.py:702, reverted): `6 failed` (the "forget that"
  subtests), so the pin detects a forget that runs unasked (`forget-mutant-tier0.txt`).
