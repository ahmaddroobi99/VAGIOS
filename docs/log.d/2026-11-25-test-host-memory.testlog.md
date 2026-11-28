# Test log — test-host-memory — 2026-11-25

Branch `fix/test-host-memory` from `integrate/finish-2026-11-22` = 9984cfe6, worktree
`.claude/worktrees/m-test-host-memory`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root,
every run under `flock /home/ahmad/Desktop/OS/state/pytest.lock`. Times are MST. Raw outputs and the stand-in plugin:
`state/verification/mission-2026-11-25/test-host-memory/` (local, ignored state). `-p lowhost` is a plugin kept there,
not in the repository: from the start of the run it makes the real `/proc` read as 1.5 GiB available of 7.3 GiB with
20 % of the swap free (the state in which the gate failed on 2026-11-23); other folders are read as they are.

| When | Command | Result |
|---|---|---|
| 23:16 | `pytest -q -p no:cacheprovider tests/test_host_isolation.py` (new tests, before the fixture; this host had 72 % of its swap free) | FAIL as intended: 1 failed, 3 passed, 2 subtests passed. The failure: `HostMemoryTests::test_the_real_proc_reads_as_a_roomy_machine_whatever_the_host_has` (`7267972 == 7267972`: the host's own total was read) (`red-new-tests.txt`) |
| 23:16–23:18 | `pytest -q -p no:cacheprovider -p lowhost tests/test_host_isolation.py tests/test_m3.py tests/test_ws_persistence.py tests/test_ws_recovery.py tests/test_memwatch.py` (before the fixture, on the stand-in for a low-swap host) | FAIL as on 2026-11-23: 28 failed, 53 passed, 21 subtests passed in 87.38 s: test_m3 (GateTests, SiteTests, SiteFollowTests, SiteChromeTests, MailAndNotesTests, MisheardFollowTests), test_ws_persistence (ForgetTests, DamagedStoreTests), test_ws_recovery (CrashPointTests) and two of the new tests (`red-lowhost.txt`) |
| 23:19 | `pytest -q -p no:cacheprovider tests/test_host_isolation.py` (after the fixture) | PASS: 4 passed, 2 subtests passed (`green-new-tests.txt`) |
| 23:19 | the stand-in run again, with `tests/test_session_temp.py` added (it runs a copy of conftest.py) | PASS: 77 passed, 30 subtests passed in 5.18 s; `tests/test_memwatch.py` unchanged and passing (`green-lowhost.txt`) |
