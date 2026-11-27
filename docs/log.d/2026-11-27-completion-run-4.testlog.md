# Test log — completion-run-4 — 2026-11-27

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-27-completion-run-3.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree
root, under `flock /home/ahmad/Desktop/OS/state/pytest.lock`. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/completion-run/`, `.../verify-<sha>/` and `.../certification/` (local,
ignored state).

| When | Command | Result |
|---|---|---|
| 11:35 | `scripts/gate.py --integrator --targeted --base 080bf045 --message-file …/completion-run/msg-w2f.txt` (the settings-document commit 688296d0) | PASS: exit 0, one advisory (`completion-run/gate-w2f.txt`) |
| 11:35–12:01 | `verify_head.sh 688296d0`: gate --committed, then the whole suite on a clean export | FAIL: gate exit 0; ruff, mypy (185 files) and the catalogue check passed; suite: 1 failed, 3855 passed, 3 warnings, 1 error, 10273 subtests passed in 949.75 s. Failed: `tests/test_suite_guards.py::NetworkGuardTests::test_a_non_loopback_connect_fails_the_test` (the probe's "AF_UNIX path too long", D7). Error at the end of `tests/test_ws_voice.py` (the session's last check): the capability ratchet, six names (D8). This was the first whole-suite run under the two guards and the ratchet. (`verify-688296d0/`) |
| 12:14–12:22 | `idle_cert.sh`: `scripts/test_all.sh --ref 688296d0 --only benchmark,phrases,voice_auto,voice_eval,soak,perf,instance` (all simulated: fakes, synthetic speech, dry runs) | benchmark PASS (36 workflows, 36 passed, unsafe actions 0, false successes 0, network attempts 0); phrases FAIL (22 of 23: "start dictation" answered "The editor is not in focus.", D9); voice_auto PASS (heard, scored: W1 2/2, W2 2/2, W4 1/2, W5 1/2, dictation 11/12); voice_eval PASS (commands 244/252, page 245/252, searches 11/12, sentences 2/2, topics 20/20); soak PASS (3 minutes, 210 rounds, memory growth after warm-up 2196 KiB, peak 112412 KiB); perf PASS (import 0.743 s, actor 1.4 ms, plan median 269 µs, 47.1 MiB); instance WARN (Voice OS is not running) (`certification/688296d0-idle/`) |
| 15:22 | `pytest … tests/test_suite_guards.py tests/test_capability_coverage.py` and the seventeen runtime suites, with TMPDIR set to the long path of the failed run, the six names taken off NEVER_RUN (the first attempt) | 441 passed, 1 error: the probe passes under the long path (D7 holds); the ratchet says "no test of the runtime's suites runs these capabilities on a fake any more" for the same six (D8: the first attempt was wrong) |
| 15:24 | the seventeen runtime suites alone with `VOICE_OS_CAPABILITY_RECORD` set (default temp folder) | 431 passed; 45 capabilities recorded, none of the six (`completion-run/record-default-tmp.txt`) |
| 15:26 | `pytest -q -p no:cacheprovider tests/test_suite_guards.py tests/test_capability_coverage.py tests/test_session_temp.py` and the seventeen runtime suites, after D7 and D8 | PASS: 447 passed, 1 warning, 489 subtests passed in 66.46 s (`completion-run/green2-tests.txt`) |
| 15:27 | `scripts/test_all.sh --in-place --only phrases` (after D9) | PASS: 23 of 23 phrases answered as expected (`completion-run/phrases-check/`) |

The whole suite of the head after this commit is run next (`verify_head.sh`); its row goes into the next entry
file.

MANUAL-PENDING: none of the integrator's own.
