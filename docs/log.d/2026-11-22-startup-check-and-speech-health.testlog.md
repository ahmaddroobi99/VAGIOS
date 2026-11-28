# Test log — startup-check-and-speech-health — 2026-11-22/23

Branch `feat/startup-check-and-speech-health` from `integrate/finish-2026-11-22` 250b2449, worktree
`.claude/worktrees/req-startup-check-and-speech-health`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the
worktree root (pyproject's `pythonpath = src`). Every pytest and mypy ran under
`flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock` (the gate takes the lock itself). Times are MST. Raw outputs:
`state/verification/finish-2026-11-21/req-startup-check-and-speech-health/runs/` (local, ignored state). Every test
runs on fakes and temporary folders: no program is started, no device opened, no sound played.

## 2026-11-22 (first agent, stopped by a usage limit before it committed)

| When | Command | Result |
|---|---|---|
| 10:33 | `pytest -q tests/test_cli_check.py tests/test_host_tier.py` in the batch worktree, before `sysinfo.py` had the host readers (`runs/red1.txt`) | FAIL as intended: 2 collection errors, `ImportError: cannot import name 'inspect_host'` / `'Host' from 'voice_os.sysinfo'` |
| 10:34 | `pytest -q tests/test_speech_health.py tests/test_app_start.py`, before the speech and apps change (`runs/red2.txt`) | FAIL as intended: 14 failed, 3 passed (`speak()` returned None; "That did not finish." where "Firefox could not be started." was wanted). T14.1's microphone test passed: already met in code |
| 10:43 | `pytest -q` the four new files with the change (`runs/green1.txt`) | FAIL: 2 failed, 28 passed, both in the test's own rig, not the product: the hands-free line was not faked (the test now fakes `lifecycle.hands_free_wanted`), and the "command model" case expected the path of the wrong temporary folder (it now formats the path of the rig's own folder) |
| 10:56 | same (`runs/green2.txt`) | PASS: 29 passed, 20 subtests |

## 2026-11-23 (continuation)

The first agent's red runs were in the batch worktree itself. The before-evidence was recorded again as the brief
asks, without `git stash`: a detached worktree at the base (`git worktree add --detach
.claude/worktrees/req-startup-check-before 250b2449`, left in place) with only the four new test files copied in.

| When | Command | Result |
|---|---|---|
| 02:13-02:18 | In the before worktree: `pytest -q -p no:cacheprovider tests/test_cli_check.py tests/test_host_tier.py tests/test_speech_health.py tests/test_app_start.py` (`runs/before-250b2449.txt`) | FAIL as intended, exit 2: collection stopped at `ImportError: cannot import name 'inspect_host'` (test_cli_check) and `'Host'` (test_host_tier) from the base's `voice_os.sysinfo` |
| 02:14 | Read-only host inspection on this laptop, from the worktree root: `PYTHONPATH=src python -c '... host_lines(inspect_host()) ... desktop_session_line(os.environ) ... playback_devices()'` under `/usr/bin/time` (AT-0001.01, .06) | PASS: "CPU: Intel(R) Core(TM) i3-N305", "RAM: 6.9 GiB", "GPU: Intel Corporation Alder Lake-N [UHD Graphics] (integrated)", "Discrete GPU: none", "Tier: C (no discrete GPU with at least 8 GB of VRAM)", "Desktop session: X11", five ALSA playback devices from `aplay -l` (no pactl here); elapsed 0.60 s, max RSS 41 MB. `lscpu` says i3-N305, `free -h` 6.9Gi total, `lspci` only the Intel UHD Graphics; `models/` unchanged (two Vosk models) |
| 02:33 | In the before worktree: `pytest -q -p no:cacheprovider tests/test_speech_health.py tests/test_app_start.py` (`runs/before2-250b2449.txt`) | FAIL as intended, exit 1: 13 failed, 4 passed. All six `SpeakTests` fail (`speak()` returns None, nothing logged); `test_a_missing_firefox_binary_is_said_and_raises_nothing_else` fails ('That did not finish.' != 'Firefox could not be started.'). `test_no_microphone_is_said_and_nothing_starts` (T14.1) and `test_a_firefox_that_starts_but_shows_no_window_did_not_open` pass at the base: already met, tests added |
| 02:18-02:33 | `ruff check` the five touched src files, the four new tests and `scripts/test_report.py`; then in the batch worktree `pytest -q -p no:cacheprovider tests/test_cli_check.py tests/test_host_tier.py tests/test_speech_health.py tests/test_app_start.py tests/test_layla.py tests/test_voice_os.py tests/test_m1.py tests/test_handsfree.py tests/test_cli_flags.py tests/test_memwatch.py` (`runs/green3.txt`; the lock was free at 02:33) | PASS: ruff "All checks passed!"; pytest exit 0, 151 passed, 180 subtests passed, 1 warning (`PyGIDeprecationWarning` from the system's `gi`) |
| 02:33-03:05 | `scripts/gate.py --targeted --message-file msg1.txt` with the index staged for the first commit and the rest of the change still in the working tree (`runs/gate1.txt`) | FAIL, 1 violation: `secrets`, `tests/test_cli_check.py:38` held a key-shaped literal (the invented sentinel). mypy, ruff, catalog, contracts, categories, logs and targeted PASS; 34 advisories (the gate's base is 19b6881, the merge-base with origin/main, so other batches' log and status files read as this branch's). The sentinel is now built at run time (`"sk-" + "..."`, as `tests/test_audit_log.py` builds its token). The gate had also judged the working tree, not the index: the second commit's files were then set aside (copies with sha256 sums in the notes folder's `pending/`) so the next gate judges exactly the first commit |
| 03:08-04:11 | `scripts/gate.py --targeted --message-file commit1.msg` with the working tree equal to the first commit's index (`runs/gate2.txt`) | FAIL, 1 violation: `targeted` (2835 tests, the base being 19b6881): 17 failed, 2818 passed, 8569 subtests, in 863 s, all in `tests/test_m3.py` (SiteTests, SiteFollowTests, SiteChromeTests, MailAndNotesTests, MisheardFollowTests) and `tests/test_ws_persistence.py::ForgetTests::test_forgotten_task_history_is_gone_from_the_raw_file`, files this change does not touch or reach. mypy, ruff, catalog, contracts, categories, secrets, commits, logs PASS |
| 04:13 | `pytest -q -p no:cacheprovider tests/test_m3.py tests/test_ws_persistence.py`, alone, in the batch worktree (first commit's state) and in the before worktree at 250b2449 (`runs/alone-m3-ws.txt`) | PASS both: 53 passed, 20 subtests each. The 17 failures come from the order or load of the 2835-test run, not from this change; they are recorded here and left to the integrator |
| 04:14 | The set-aside files restored from `pending/` (5 of 5 sums match) and the whole change staged as one commit; the coordinator then named the gate's base: `--base 250b2449`, this branch's fork point, so the targeted run is the tests that reach this change rather than every integration merge since 19b6881 | see the next row |
