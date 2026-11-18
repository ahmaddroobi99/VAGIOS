# Test log: overnight SAFETY workstream (branch aios/safety, 2026-11-17)

All pytest runs under `flock -w 1800 /home/ahmad/Desktop/OS/state/pytest.lock` with
`/home/ahmad/Desktop/OS/.venv/bin/python -m pytest -q -p no:cacheprovider`, from the worktree
`.claude/worktrees/aios-safety` (base `0733483`, whose `src/` is `main`'s `4cb28e9`). `scripts/gate.py` takes the lock
itself. Every model, desktop, window and browser in these tests is a fake; the projects are scratch folders.

## 2026-11-17 — I-4, before the fix (no production code changed)

- `pytest tests/test_project_binding.py --runxfail` (the marked tests as ordinary ones): 4 failed, 3 passed in 3.74 s.
  Each failure is a `Gap` showing the send, for example "said 'Proposed change to 2 files: calc/ops.py: 1 line added,
  1 removed; …'; the model got 1 request(s): 'Failing tests: tests/test_calc.py::test_add, …'" (notes in view); "asked
  'Say approve to send project files to OpenRouter deepseek/deepseek-v4.1-flash, a cloud model, to propose a fix for
  the failing tests, across the files they point to.' for notes; then approve sends calc's files"; and, after a notes
  run replaced the calc run between the question and "approve", "the model got 1 request(s): 'Failing tests:
  tests/test_plan.py::test_steps. …'". The gap reproduced (expected FAIL before the fix).

## 2026-11-17 — I-4, the fix

- `pytest tests/test_project_binding.py tests/test_fixes.py tests/test_autofix.py tests/test_cloud_route.py
  tests/test_patch_safety.py tests/test_task_approvals.py`: 100 passed, 27 subtests passed in 14.07 s. PASS.
- Mutations of the fix, each run on `tests/test_project_binding.py` and reverted: (M1) the binder's check removed:
  1 failed (the cloud-route test: asked before refusing); (M2) the handler's check removed and the run's project used
  again: 2 failed (the handler test, and the run replaced after the question). Both caught. PASS.
- Whole suite, `pytest tests/` (fix applied, before the I-5 files existed): 2787 passed, 1 warning, 7027 subtests
  passed in 384.32 s. PASS.
- Live checks of the write-up §5: MANUAL-PENDING (need Ahmad).
