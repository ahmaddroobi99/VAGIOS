# Test log: hands-free commands need no name (branch feat/direct-commands, 2026-11-14)

All runs under `flock /home/ahmad/Desktop/OS/state/pytest.lock` with `/home/ahmad/Desktop/OS/.venv/bin/python -m pytest
-q -p no:cacheprovider`, `TMPDIR` a fresh folder on the `/tmp` tmpfs outside the repository, deleted after.

## 2026-11-14 — before the change (`893663f`, the new test only, on `d57e031`)

- `tests/test_handsfree.py`: **10 failed, 32 passed, 61 subtests passed**: the new
  `GateTests.test_a_command_needs_no_name_and_talk_still_is_ignored` failed for each of its 9 commands said without the
  name (`open firefox`, `scroll down`, `open firefox and go to git hub`, the autopilot goal, `open reddit`, `go to
  amazon`, `search for robotics`, `hands free off`, `click send`: ignored), and passed for its 7 non-commands. FAIL, as
  intended.

## 2026-11-14 — after the change (`2be85c8`, then `e2080fc` with main `c9aed30`)

- The thirteen test files that touch the gate, the window, the orb, Layla and speech (`test_handsfree`, `test_layla`,
  `test_orb`, `test_voice_regression`, `test_webplace`, `test_cloud_route`, `test_voice_conditions`, `test_readiness`,
  `test_approvals`, `test_controls`, `test_hints`, `test_schedules`, `test_task_approvals`): **397 passed, 820 subtests
  passed** in 24.55 s. PASS. On the way, eight assertions that pinned the old rule or words failed and were changed to
  the new ones (listed in the decisions entry); no tier-3, paused or sentence assertion changed.
- Whole suite at `e2080fc`: **2738 passed, 0 failed**, 6957 subtests passed in 409.73 s (main's 2,737 plus the new
  test; its 16 cases are subtests). `ruff`, `mypy --strict src` clean; `scripts/gate.py --committed` OK (1 advisory).
  The run left 0 entries in its `TMPDIR` (#52). PASS. Output: `state/backups/program/phase-c/fullrun-e2080fc.txt`,
  `verify-direct-commands.txt`.
- Not run: anything live. Saying commands to the real microphone without the name is MANUAL-PENDING (Ahmad).
