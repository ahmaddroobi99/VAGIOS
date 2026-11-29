# Test log — completion-run-3 — 2026-11-28

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-28-completion-run-2.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Times are MST. Raw outputs
under `state/verification/mission-2026-11-25/` (local, ignored state): `verify-1f8a62e1/`, `verify-8432b5ec/`,
`certification/1f8a62e1-night/`, `gates/install-clean/`, `demo-2026-11-28/`, `stability-2026-11-28/`,
`completion-run/n28-2/` and `n28-3/`.

| When | Command | Result |
|---|---|---|
| 05:10–05:16 | the gate of the commit before this log, 1f8a62e1: `scripts/gate.py --integrator --targeted --base 5a0bb876 --message-file …/n28-2/msg.txt` | exit 0, no violation, one advisory (the base had no whole-suite run of its own) |
| 05:17–05:45 | `verify_head.sh 1f8a62e1` (the committed-range gate, then lint, types, the catalogue check and the whole suite on a clean export) | PASS: gate exit 0; ruff, mypy (186 files), catalogue passed; 4001 passed, 3 warnings, 10540 subtests passed in 1176.05 s; 0 failures, 0 errors, 0 skipped |
| 05:45–05:46 | `install_clean.sh 1f8a62e1`: README's install steps in a clean checkout with a throwaway home | the launcher without `.venv` exit 1; with the `.venv` and before `pip install`, `./voice-os check` exit 1 with "Speech recognizer (vosk): MISSING"; `pip install -r requirements.txt` exit 0; `./voice-os check` exit 0; `install`, `install --autostart`, `uninstall` exit 0. Voice OS was not started. Nothing was written outside the scratch folder |
| 05:46–06:02 | `scripts/test_all.sh --ref 1f8a62e1 --only env,health,e2e,benchmark,phrases,voice_auto,voice_eval,soak,perf,instance` (simulated: fakes, synthetic speech, dry runs) | env, health, e2e (21 passed), benchmark (36 of 36 workflows, 0 unsafe actions), phrases (23 of 23), voice_auto, voice_eval (scores only), soak (3 minutes), perf: PASS; instance: WARN (not running) |
| 08:44–08:47 | on the owner's word: `git push origin integrate/finish-2026-11-22`; pull request 70 into `main`, merged; `git pull --ff-only` in the main checkout; `./voice-os check`; `./voice-os` started | `main` = 699b943f, tree identical to 1f8a62e1; check exit 0; Voice OS running |
| 10:01–10:08 | typed phrases through `./voice-os run` on the real desktop (not a microphone test): open Firefox; search the ros docs for launch files; open vs code; open voice os in vs code; open terminal; what changed in the project; make a file in Documents; open my documents folder; what time is it; stop | each did what it says, checked on the screen, on disk and in the audit log (`demo-2026-11-28/live-typed.txt`). Not done: dictation, save with an approve, Stop of a running task. Found: naming the project in the phrase led to a cloud question (fixed by asked-skills) |
| 10:20–12:20 | `stability_live.sh 120` on the running window (build 699b943f): `/proc` samples every 30 s, one typed "what time is it" every five minutes | 119.9 minutes, the same process; 24 of 24 commands correct, median 5.47 s; CPU 2.0 % of one core on average (0.4 % idle in push-to-talk, 3.9 % with hands-free listening on); memory 31 to 141 MiB (`stability-2026-11-28/REPORT.md`) |
| 16:34 | `integrate.py fix/honest-outcomes` | merged as c581487b, no conflict left for a person |
| 16:35–16:36 | focused run on c581487b: the runtime suites, `test_capability_coverage`, `test_c1_contracts`, `test_c0_ratchets`, `test_honest_outcomes`, `test_contracts`, `test_keyactions`, `test_authgate`, `test_release_docs`, `test_effect_enforce` | 772 passed, 1 warning, 2868 subtests passed in 97.63 s, exit 0 |
| 17:38 | `integrate.py feat/asked-skills` | merged as 8432b5ec (the category lists' conflict resolved as the union) |
| 17:40–17:42 | focused run on 8432b5ec: the runtime suites, the ratchets, `test_capability_contract`, `test_asked_skills`, `test_honest_outcomes`, `test_release_docs`, `test_dev_answers`, `test_acceptance_procedures` | 598 passed, 1 warning, 2656 subtests passed in 77.29 s, exit 0 |
| 17:42–18:24 | `verify_head.sh 8432b5ec` | gate exit 0; ruff, mypy (187 files), catalogue passed; suite FAILED: 1 failed, 4048 passed, 3 warnings, 10720 subtests passed in 1022.38 s. The failure is `tests/test_homefiles.py::ActorTests::test_newest_downloads_are_spoken_and_the_log_keeps_no_names` (decisions D29) |
| 18:36 | with the test's file name changed: `flock … pytest -q -p no:cacheprovider tests/test_homefiles.py` | 15 passed, 6 subtests passed in 0.36 s |

Not run for this commit before it was made: the whole suite (it is run on this commit next and recorded in the
next log). Not run at all: any guided microphone item. The ten desktop workflows by voice and the microphone
sittings 6 to 12 are MANUAL-PENDING.
