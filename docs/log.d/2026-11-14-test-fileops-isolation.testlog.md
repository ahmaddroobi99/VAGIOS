# Test log: the remember tests keep their file journal to themselves (branch fix/test-fileops-isolation, 2026-11-14)

All runs under `flock /home/ahmad/Desktop/OS/state/pytest.lock` (except the per-test scan noted below) with `/home/ahmad/Desktop/OS/.venv/bin/python -m pytest
-q -p no:cacheprovider`, `TMPDIR` on the `/tmp` tmpfs outside the repository, deleted after.

## 2026-11-14 — before and after the fix (on `d57e031`)

- From a worktree with no `state/fileops`: `tests/test_remember.py` alone **38 passed, 19 subtests**, and left 3 files
  in `state/fileops` (FAIL of the isolation it should have). Each of its tests run alone (`-k`, outside the lock, in
  this worktree's own state folder): only `test_a_folder_correction_while_an_approval_waits_cannot_change_what_the_
  approved_step_acts_on` created them.
- `8251576` (the new test): `tests/test_remember.py` **1 failed, 38 passed**: `IsolationTests` with
  `AssertionError: …/fileops-iso/state/fileops != …/tmp…/state/fileops`. FAIL, as intended.
- `f7237b6` (the fix): `tests/test_remember.py tests/test_fileops.py` **99 passed, 45 subtests**; `state/fileops`
  held 0 files after. PASS.
- Whole suite at `f7237b6`: **2716 passed, 0 failed**, 6853 subtests passed in 364.75 s (2,715 plus 1);
  `state/fileops` absent before the run and absent after it. `ruff`, `mypy --strict src` clean; `scripts/gate.py
  --committed` OK (1 advisory). PASS. Output: `state/backups/program/phase-c/fullrun-f7237b6.txt`, `verify-f7237b6.txt`.

## 2026-11-14 19:45–19:56 MST — on main `70c5423` (`675346b`)

- Whole suite at `675346b` (`f7237b6`'s change merged with main `70c5423`): **2733 passed, 0 failed**, 6941 subtests
  passed in 380.24 s (2,732 plus 1); `state/fileops` absent before the run and absent after it. `ruff`, `mypy --strict
  src` clean; `scripts/gate.py --committed` OK (1 advisory). PASS. Output: `state/backups/program/phase-c/
  fullrun-675346b.txt`, `verify-56-57.txt`.
