# Test log: one temp folder per pytest run (branch fix/test-temp-cleanup, 2026-11-14)

All runs under `flock /home/ahmad/Desktop/OS/state/pytest.lock` with `/home/ahmad/Desktop/OS/.venv/bin/python -m pytest
-q -p no:cacheprovider`, with `TMPDIR` set to a fresh folder on the `/tmp` tmpfs outside the repository, listed after
the run and then deleted.

## 2026-11-14 — before the fix (commit `e056460`, the tests alone, on `95c0a43`)

- `tests/test_session_temp.py`: **2 failed**: `test_this_run_makes_its_temp_folders_in_its_own_run_folder`
  (`AssertionError: False is not true : <TMPDIR>`: the temp folder is the caller's, not a run folder) and
  `test_a_run_removes_what_its_tests_left_and_follows_no_symlink_out` (`FileNotFoundError: … tests/conftest.py`).
  FAIL, as intended.
- For comparison, whole runs without the fix left 2,859 entries (`95c0a43` plus #51) and 2,920 (`e77cf2f`, `0554a16`,
  `d57e031`) in their `TMPDIR`.

## 2026-11-14 — after the fix (`871feda` on `95c0a43`, then rebased on `d57e031` as `e721348`)

- `tests/test_session_temp.py tests/test_patch_safety.py tests/test_agentpipes.py`: **46 passed, 17 subtests passed**
  in 18.28 s; the `TMPDIR` held **0** entries after the run. PASS.
- `ruff check src tests scripts`: All checks passed. `mypy --strict src`: no issues found in 130 source files.
  `scripts/gate.py --committed` at `103cba5`: OK (1 advisory: base `d57e031` not yet certified). PASS.
- Whole suite at `103cba5` (on `d57e031`): **2717 passed, 0 failed**, 6853 subtests passed in 389.57 s (2,715 as on
  main plus the 2 new tests); the `TMPDIR` held **0** entries after the run. PASS. Output:
  `state/backups/program/phase-c/fullrun-103cba5.txt`, `verify-103cba5.txt` (main checkout, not tracked).
