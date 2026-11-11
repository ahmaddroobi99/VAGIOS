# Test log: GIOS Phase C unit 2, lifecycle enforcement (branch feat/lifecycle-enforce, 2026-11-11)

Per-batch entry file (instead of appending to docs/TESTLOG.md). Every run from the worktree root with
`/home/ahmad/Desktop/OS/.venv/bin/python`; pytest and mypy under `flock /home/ahmad/Desktop/OS/state/pytest.lock`.
Trees anchored to git commit times (`git log --format=%cI`, UTC-7). `scripts/gate.py` does not exist on this base
(`6c1265a`), so it was not run. Nothing live was run; Voice OS was not started or signalled. Outputs kept in
`state/backups/program/s2-2026-11-11/`.

| Tree (git) | Command | Result | Verdict |
|---|---|---|---|
| `6c1265a` + scratch plugin (scratchpad `measure_plugin.py`, not committed) | pytest over 30 modules (the 28 of EXECUTION_STATE_MACHINE §4 + test_private_state + test_lifecycle_states minus ConformanceTests), recording every TaskStore write from any caller | 651 passed, 440 subtests; refused moves from `src/`: **0**; resume edges from `src/` outside `go_on`: 0; `create` over an existing id: 0; refused moves from **test fixtures**: 16 (created → running/failed/completed/awaiting_approval, completed → interrupted, verified → pending, completed → running in the retry-cap test) | PASS (measurement) |
| `4d26cdc` tests, `6c1265a` src (implementation stashed) | `pytest -q -p no:cacheprovider tests/test_taskstore_transitions.py tests/test_supervise.py tests/test_longtask.py tests/test_orchestrator.py tests/test_task_approvals.py tests/test_lifecycle_states.py` | collection error: `ImportError: cannot import name 'Refusal' from 'voice_os.taskstore'` (`lifecycle-enforce.fail-before.txt`) | FAIL (expected, test-first) |
| same | same without the new file | 2 failed, 127 passed: the retry-cap test (`TaskStore` has no `resuming`) and ConformanceTests (which now includes it); every fixture edit passes on the old code (`lifecycle-enforce.fail-before-existing.txt`) | FAIL (expected) |
| `9f857b2` | same six files | 156 passed, 202 subtests passed in 30.43s | PASS |
| `9f857b2` | the 30 modules + test_taskstore_transitions, test_recall, test_audit_log, ConformanceTests included | 688 passed, 607 subtests passed in 96.57s | PASS |
| `4625998` (test added after the implementation, not test-first) | `pytest -q -p no:cacheprovider tests/test_taskstore_transitions.py` | 28 passed, 160 subtests passed | PASS |
| `4625998` + scratch `mutate_plugin.py` | the same file with (a) `_check` always allowing, (b) the resume rule removed, (c) `_transaction` without BEGIN IMMEDIATE/lock | (a) 99 failed, (b) 9 failed, (c) 5 failed | PASS (the tests detect each removal) |
| `95127f0` | `mypy --strict src` | Success: no issues found in 125 source files | PASS |
| `95127f0` | `ruff check src tests scripts` | All checks passed! | PASS |
| `95127f0` | `scripts/capability_catalog.py --check` | docs/CAPABILITIES.md is up to date (exit 0) | PASS |
| `95127f0` | `wc -l src/voice_os/ptt.py src/voice_os/autopilot.py`; `git diff 6c1265a --stat` on them | 1945, 1092; no diff | PASS |
| `95127f0` | **full suite**: `pytest -q -p no:cacheprovider --junitxml=…/junit-lifecycle-enforce.xml` (15:50:25–15:56:05) | **2559 passed, 1 warning (PyGIDeprecationWarning), 6714 subtests passed in 308.24s**; `fullrun-lifecycle-enforce.txt` | PASS |
| same | `scripts/test_report.py …/junit-lifecycle-enforce.xml` | 123 files in categories; unit 636, integration 304, speech 241, browser 298, memory 113, safety 730, agents 237; 0 failed, 0 errors; `categories-lifecycle-enforce.txt` | PASS |

Not run: live checks (MANUAL-PENDING as before; no reply text changed). The scratch plugins are in the session
scratchpad only.

## Review round 1 should-fixes (lifecycle-enforce.review.json)

| Tree (git) | Command | Result | Verdict |
|---|---|---|---|
| `a2243ca` (new test, before the fix) | `pytest -q -p no:cacheprovider tests/test_taskstore_transitions.py` | 6 failed subtests (`test_a_settled_task_keeps_its_number_of_steps`: completed/failed/cancelled × more/fewer, "TransitionRefused not raised"), 30 passed; `lifecycle-enforce.round2-before.txt` | FAIL (expected, test-first) |
| `f68ee71` | same | 30 passed, 166 subtests passed | PASS |
| `afe3502` (tests of existing behaviour; no code change, so they passed when written) | `pytest -q -p no:cacheprovider tests/test_task_approvals.py` | 32 passed, 11 subtests passed | PASS |
| `0582fc4` + scratch `refusal_plugin.py` (wraps `TaskStore._refuse`) | the 30 modules + test_taskstore_transitions, test_recall, test_audit_log, ConformanceTests included | 695 passed, 613 subtests; refusals only from test_taskstore_transitions' deliberate cases (114 NOT_ALLOWED, 10 NOT_A_RESUME, 6 STEPS_CHANGED, 2 UNKNOWN, 1 STORED) and the two round-id tests (3 STORED each wherever test_task_approvals runs: itself, test_action_specs, the conformance run); none from `src/` behaviour in any other test | PASS |
| `31add2d` | `mypy --strict src`; `ruff check src tests scripts`; `scripts/capability_catalog.py --check`; `wc -l ptt.py autopilot.py` | no issues in 125 files; all checks passed; up to date (exit 0); 1945 / 1092 | PASS |
| `31add2d` | **full suite** `pytest -q -p no:cacheprovider --junitxml=…/junit-lifecycle-enforce-2.xml` (16:13:58–16:19:07) | **2565 passed, 1 warning (PyGIDeprecationWarning), 6720 subtests passed in 306.60s**; `fullrun-lifecycle-enforce-2.txt` | PASS |
| same | `scripts/test_report.py …/junit-lifecycle-enforce-2.xml` | 123 files, 2565 passed, 0 failed, 0 errors; `categories-lifecycle-enforce-2.txt` | PASS |
