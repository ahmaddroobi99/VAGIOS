# Test log — aios-guard (GATE-3), A8's section, moved here on 2026-11-21

Commit `52c6ef8` (A8) appended this section to `docs/log.d/2026-11-19-aios-guard.testlog.md`, an entry file already on
`main`; it stands here unchanged (the GATE-3 review of 2026-11-21, finding 1 and condition 1), and that file is back to
its text on main. Its runs were made with `--base 3651fb2`; `gate3/` is
`state/backups/program/aios-2026-11-18-phase3/gate3/`.

## Step 1: A8, the guard at every primitive in observe mode; step 2: the measurement

| When | Command | Result |
|---|---|---|
| A8, the static and pin suites | `pytest tests/test_effect_guard.py tests/test_authgate.py tests/test_consent_fixes.py tests/test_c1_owners.py tests/test_c0_ratchets.py tests/test_helper_tracking.py` | PASS, 219 passed, 667 subtests (`gate3/a8-first.txt`) |
| A8, measurement 1: the whole suite in observe mode under both recorders | `VOICE_OS_GUARD_RECORD=gate3/measure-1.json /usr/bin/time -v flock … pytest -q -p no:cacheprovider` | 1 failed, 3543 passed, 9776 subtests, 820.8 s; peak RSS 1,525,288 KiB. The failure: the console package's isolation pin (decisions entry 12, fixed). Guarded calls: 1252 granted, 523 no grant, 5 not live, 2 of a kind not granted. Production paths without a live grant: the pipeline's later steps (`agentpipes.Pipelines._run` -> `agentjobs.Board.start`, 11), its own job ended after a failed save (`Board.cancel` under a grant without signal, 1), a Stop that came during a send (`llm.CloudModel._ask_model`, not live, 1); every other one is a test calling a capability, a part or a primitive directly. The audit hook: no process, signal, file write or network effect outside a primitive or an internal entry other than Voice OS's own state, reads (git, version probes) and loopback to servers the tests start themselves (`gate3/measure-1-summary.txt`) |
