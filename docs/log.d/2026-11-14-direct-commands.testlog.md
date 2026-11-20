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

## 2026-11-14/15 — "safe direct" after the review (`3ce660d`, on main `c9aed30`)

- Measured with `handsfree.direct` (not a test): `scripts/voice_eval.py`'s 36 must-not-act sentences: 0 act without
  the name; the review's 21 risky everyday sentences: 0; 18 wanted commands: 15 (the 3 needing the name are an
  own-word search, a click and a sentence of two commands). Of 759 fixed phrases, 449 act without the name.
- The fourteen files that touch the gate, window, orb, Layla, speech, approvals and the C0.x ratchets: **416 passed,
  922 subtests passed** in 28.56 s. PASS.
- Whole suite at `3ce660d`: **2740 passed, 0 failed**, 6971 subtests passed in 388.06 s (main's 2,737 plus 3 tests;
  the rule's own test holds 30 cases as subtests). `ruff`, `mypy --strict src` clean; `scripts/gate.py --committed`
  OK (1 advisory). The run left 0 entries in its `TMPDIR`. PASS. Output: `state/backups/program/phase-c/
  fullrun-3ce660d.txt`, `verify-direct-commands-r2.txt`.

## 2026-11-15 — after review round 2 (`4ecb825`, on main `c9aed30`)

- `handsfree.direct` over the 759 fixed phrases: 415 act without the name (was 449: 18 with a tier bound at run time,
  3 recipes and 13 data changes now need it). Spot checks: "explain the architecture", "open it", "play the first
  video", "find a dark theme", "forget that", "close this tab", "copy that", "summarize it", "discard the change" need
  the name; "zoom in", "press escape", "open firefox", "scroll down", "pause the video" act.
- Fifteen targeted files (the fourteen before plus `test_dictation`): **463 passed, 943 subtests passed** in 36.83 s.
  PASS.
- Whole suite at `4ecb825`: **2740 passed, 0 failed**, 6992 subtests passed in 389.23 s; `ruff`, `mypy --strict src`
  clean; `scripts/gate.py --committed` OK (1 advisory); 0 entries left in the `TMPDIR`. PASS. Output:
  `state/backups/program/phase-c/fullrun-4ecb825.txt`, `verify-direct-commands-r3.txt`.

## 2026-11-15 — after review round 3

- Nineteen targeted files (the fifteen before plus `test_form_fill_target`, `test_form_submit`, `test_form_target`,
  `test_codehelp`): **566 passed, 961 subtests passed** in 41.94 s, including the two new tests for S-a and S-b. PASS.
- Whole suite at `b10ad61`: **2742 passed, 0 failed**, 7000 subtests passed in 378.71 s; `ruff`, `mypy --strict src`
  clean; `scripts/gate.py --committed` OK (1 advisory); 0 entries left in the `TMPDIR`. PASS. Output:
  `state/backups/program/phase-c/fullrun-b10ad61.txt`, `verify-direct-commands-r4.txt`.

## 2026-11-15 — after review round 4 (`20b25b1`)

- `tests/test_handsfree.py tests/test_layla.py tests/test_voice_conditions.py tests/test_dictation.py`: **151 passed,
  199 subtests passed** in 16.61 s, with the new test that "that's all" still ends the conversation while something
  waits. PASS.
- Whole suite at `20b25b1`: **2743 passed, 0 failed**, 7000 subtests passed in 381.32 s; `ruff`, `mypy --strict src`
  clean; `scripts/gate.py --committed` OK (1 advisory); 0 entries left in the `TMPDIR`. PASS. Output:
  `state/backups/program/phase-c/fullrun-20b25b1.txt`, `verify-direct-commands-r5.txt`.
