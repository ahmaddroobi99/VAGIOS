# Test log — completion-run-5 — 2026-11-28

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-28-completion-run-4.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Times are MST. Raw outputs
under `state/verification/mission-2026-11-25/` (local, ignored state): `verify-0f1412d3/`,
`certification/0f1412d3-final/`, `gates/install-clean/0f1412d3.txt`, `gates-final/`, `demo-2026-11-28/`,
`completion-run/n28-4/` and `n28-5/`.

| When | Command | Result |
|---|---|---|
| 19:09–19:10 | the gate of the commit before this log, 0f1412d3: `scripts/gate.py --integrator --targeted --base 4602c5d4 --message-file …/n28-4/msg.txt` | exit 0, no violation, one advisory (the base had no whole-suite run of its own) |
| 19:10–19:29 | `verify_head.sh 0f1412d3` (the committed-range gate, then lint, types, the catalogue check and the whole suite on a clean export) | PASS: gate exit 0; ruff, mypy (187 files), catalogue passed; 4131 passed, 3 warnings, 10799 subtests passed in 1056.55 s; 0 failures, 0 errors, 0 skipped |
| 19:29–19:30 | `install_clean.sh 0f1412d3`: README's install steps in a clean checkout with a throwaway home | the launcher without `.venv` exit 1; with the `.venv` and before `pip install`, `./voice-os check` exit 1; `pip install -r requirements.txt` exit 0; `./voice-os check` exit 0. Voice OS was not started there. Nothing was written outside the scratch folder |
| 19:30–19:38 | `scripts/test_all.sh --ref 0f1412d3 --only env,health,e2e,benchmark,phrases,voice_auto,voice_eval,soak,perf,instance` (simulated: fakes, synthetic speech, dry runs) | env, health, e2e (21 passed), benchmark (36 of 36 workflows, 0 unsafe actions), phrases (23 of 23), voice_auto, voice_eval (scores only), soak (3 minutes, 198 rounds), perf: PASS; instance: PASS (the running window, 107 MiB, 0 error lines since its start) |
| 19:30–19:36 | three read-only readers checked every claimed closure at 0f1412d3 (security 36 defects, reliability 24, install 24); they ran nothing | results in `gates-final/closure/`: 32 defects closed, 52 open or partly open; the readers agree with the integrator's claims except A3 (open, not partly) and one document item (partly, not closed) |
| 19:30–19:31 | on the owner's word: `git push origin integrate/finish-2026-11-22`; pull request 71 into `main`, merged with a merge commit | `main` = eb96b54b, the same content as 0f1412d3 |
| 19:39 | in the main checkout: `git pull --ff-only origin main`; `./voice-os check`; SIGTERM to the running Voice OS; `./voice-os` started | check exit 0; "Voice OS stopped: signal SIGTERM" and "Voice OS started" in `state/logs/panel.log` in the same second; the start log names the effect guard's mode |
| 19:39–19:40 | typed phrases through `./voice-os run` on the real desktop, build eb96b54b (not a microphone test): what time is it; what changed in voice os; check the git status; what branch is voice os on; open firefox | each reply was right (the time; the clean state of the named project, answered on this computer with no question for a cloud model; "Firefox is open."), each with its audit record (`demo-2026-11-28/live-typed-eb96b54b.txt`) |
| 19:40 | `./voice-os stop` in a terminal, with nothing running | "Stopped.", exit 0 in 0.67 s; the window logged "stop requested; nothing was running"; no request or answer file left. A Stop of running work was not tried |
| 19:42 | `spec.py 0f1412d3` (reads the files above, runs nothing) | release status BLOCKED; of 118 requirement rows: 30 verified, 71 implemented, 11 in progress, 6 blocked |

Not run for this commit before it was made: the whole suite (it is run on this commit next; its result is in the
pull request that carries this commit). Not run at all: any guided microphone item, dictation, a save with a
spoken approve, and a Stop of a running task. The ten desktop workflows by voice, the microphone sittings 6 to 12
and the live checks HW-4.11 to HW-4.13 are MANUAL-PENDING.
