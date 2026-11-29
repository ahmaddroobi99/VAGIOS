# Test log — completion-run-7 — 2026-11-28

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-28-completion-run-6.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Times are MST. Raw outputs
under `state/verification/mission-2026-11-25/` (local, ignored state): `verify-c10aa255/`,
`certification/c10aa255-final/`, `gates/install-clean/c10aa255.txt`, `gates-final/`, `demo-2026-11-28/`,
`completion-run/n28-6/` and `n28-7/`.

| When | Command | Result |
|---|---|---|
| 20:20 | the gate of the commit before this log, c10aa255: `scripts/gate.py --integrator --targeted --base 868e4445 --message-file …/n28-6/msg.txt` | exit 0, no violation, one advisory (the base had no whole-suite run of its own) |
| 20:21–20:44 | `verify_head.sh c10aa255` (the committed-range gate, then lint, types, the catalogue check and the whole suite on a clean export) | PASS: gate exit 0; ruff, mypy (187 files), catalogue passed; 4159 passed, 3 warnings, 10919 subtests passed in 1282.36 s; 0 failures, 0 errors, 0 skipped |
| 20:23–20:27 | three read-only readers checked the claimed closures at c10aa255 (in full where the two merges touch; carried over from the check at 0f1412d3 elsewhere, each entry marked); they ran nothing | results in `gates-final/closure/`: 39 defects closed, 48 open or partly open |
| 20:44 | on the owner's word: `git push origin integrate/finish-2026-11-22`; pull request 73 into `main`, merged with a merge commit | `main` = 2b38cbe8, the same content as c10aa255 |
| 20:45 | in the main checkout: `git pull --ff-only origin main`; `./voice-os check`; SIGTERM to the running Voice OS; `./voice-os` started | check exit 0; "Voice OS stopped: signal SIGTERM" at 20:45:03 and "Voice OS started" at 20:45:05 in `state/logs/panel.log` |
| 20:45 | typed on the real desktop, build 2b38cbe8 (not a microphone test): `./voice-os run` with what time is it; what changed in voice os; open firefox; then `./voice-os stop`; then `./voice-os listen` beside the running window | the three replies were right; stop said "Stopped." (nothing was running); the second listen was refused with "Voice OS is already running. Quit it first, then run ./voice-os listen again.", exit 1 (`demo-2026-11-28/live-typed-2b38cbe8.txt`) |
| 20:46 | `install_clean.sh c10aa255`: README's install steps in a clean checkout with a throwaway home | before `pip install`, `./voice-os check` exit 1; `pip install -r requirements.txt` exit 0; `./voice-os check` exit 0. Voice OS was not started there |
| 20:46–20:51 | `scripts/test_all.sh --ref c10aa255 --only env,health,e2e,benchmark,phrases,voice_auto,soak,perf,instance` (simulated: fakes, synthetic speech, dry runs) | env, health, e2e (21 passed), benchmark (36 of 36 workflows, 0 unsafe actions), phrases (23 of 23), voice_auto (with the stricter script of after-merge-pins), soak (3 minutes, 158 rounds), perf: PASS; instance: PASS (the running window, 0 error lines since its start). `voice_eval` was not repeated on this commit (decisions D43) |
| 20:51 | `spec.py c10aa255` (reads the files above, runs nothing) | release status BLOCKED; of 118 requirement rows: 31 verified, 73 implemented, 13 in progress, 1 blocked; 14 rows fail |

Not run for this commit before it was made: the whole suite (it is run on this commit next; its result is in the
pull request that carries this commit). Not run at all: any guided microphone item, dictation, a save with a
spoken approve, a Stop of a running task, Quit with a running helper. The ten desktop workflows by voice, the
microphone sittings 6 to 12 and the live checks HW-4.11 to HW-4.13 are MANUAL-PENDING.
