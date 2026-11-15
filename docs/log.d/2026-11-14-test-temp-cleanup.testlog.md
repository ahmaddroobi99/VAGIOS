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

## 2026-11-14 — after the review changes (`f0bcf9a` tests, `3d51984` fix, `28beb4a` docs)

- `f0bcf9a` (stronger tests, conftest unchanged): `tests/test_session_temp.py` **2 failed, 3 passed**:
  `test_a_run_folder_that_is_a_symlink_is_left_alone` (`AssertionError: 448 != 493`: the link's target was chmodded
  from 0o755 to 0o700) and `test_a_run_folder_that_could_not_be_removed_is_said` (nothing said). FAIL, as intended;
  the stronger test 2 and the restore test passed on the unchanged conftest.
- `3d51984`: `tests/test_session_temp.py tests/test_patch_safety.py tests/test_fileops.py`: **79 passed, 26 subtests
  passed** in 1.76 s; `TMPDIR` empty after. PASS. On this machine `os.chmod(folder, 0o700, follow_symlinks=False)`
  changes a real folder and raises `NotImplementedError` ("follow_symlinks unavailable on this platform") for a link,
  whose target stays as it was (checked in the scratchpad).
- Whole suite at `28beb4a`: **2720 passed, 0 failed**, 6853 subtests passed in 374.80 s (2,715 plus the 5 tests of
  `tests/test_session_temp.py`). The `TMPDIR` held one file of the caller's before the run and only that file after
  it; no "tests/conftest.py:" line was printed. `ruff`, `mypy --strict src` clean; `scripts/gate.py --committed` OK
  (1 advisory). PASS. Output: `state/backups/program/phase-c/fullrun-28beb4a.txt`, `verify-28beb4a.txt`.
