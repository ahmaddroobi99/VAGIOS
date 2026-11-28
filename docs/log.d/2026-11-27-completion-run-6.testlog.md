# Test log — completion-run-6 — 2026-11-27

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-27-completion-run-5.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/verify-4c8b5aa6/`, `.../certification/4c8b5aa6-final/`, `.../gates/` and
`.../completion-run/cert6/` (local, ignored state).

| When | Command | Result |
|---|---|---|
| 19:12–19:29 | `verify_head.sh 4c8b5aa6`: `scripts/gate.py --committed --base 19b68814` in a worktree at that commit, then `scripts/test_all.sh --ref 4c8b5aa6 --only ruff,mypy,catalog,suite,categories` on a clean export | PASS: gate exit 0; ruff, mypy (185 files) and the catalogue check passed; 3857 passed, 3 warnings, 10276 subtests passed in 948.18 s; 0 failures, 0 errors, 0 skipped in the JUnit totals (`verify-4c8b5aa6/`) |
| 19:29–19:37 | `scripts/test_all.sh --ref 4c8b5aa6 --only env,health,e2e,benchmark,phrases,voice_auto,voice_eval,soak,perf,instance` (simulated or read-only: fakes, synthetic speech, dry runs; nothing on the desktop) | env, health, e2e (21 passed), benchmark (36 of 36 workflows, 0 unsafe actions), phrases (23 of 23), soak (3 minutes, no problem) and perf: PASS. voice_auto and voice_eval ran and printed their scores; their scripts end with exit 0 whatever the scores are, so the runner's PASS for them is not a check. instance: WARN, no Voice OS was running (`certification/4c8b5aa6-final/`) |
| 22:13–22:28 | five read-only audits of the directive's requirements against the code of 4c8b5aa6; no command of the repository was run | 118 rows; every test they cite is in the recorded run above as passed (`gates/<slice>/result.json`) |
| 22:35–22:44 | three read-only fact checks of the documents generated from those rows | 46 findings: 15 wrong, 3 unsupported, 16 misleading, 3 missing, 9 minor; all corrected (`gates/factcheck-<lens>/result.json`) |
| 22:54–23:00 | a fourth read-only check of the corrected documents | 43 of the 46 resolved, 3 only partly, 7 slips in the corrections; corrected, and not checked again (`gates/factcheck-recheck/result.json`) |
| 23:03 | `scripts/gate.py --integrator --targeted --base 4c8b5aa6 --message-file …/completion-run/cert6/msg.txt` | exit 0, no violation: mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs and targeted. One advisory: the gate finds no whole-suite run of the base in its collected log (the run is the first row of this table) (`completion-run/cert6/gate.txt`) |

Not run for this commit: the whole suite (the commit adds documents only, and the directive's section 14 rules out a
new test run after the deadline). Not run at all: any live sitting. The ten desktop workflows and the microphone
sittings 6 to 12 are MANUAL-PENDING. A clean-checkout `pip install -r requirements.txt` was not run: a package download
waits for Ahmad's "approved".
