# Test log — completion-run-4 — 2026-11-28

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-28-completion-run-3.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Times are MST. Raw outputs
under `state/verification/mission-2026-11-25/completion-run/n28-3/` and `n28-4/` (local, ignored state).

| When | Command | Result |
|---|---|---|
| 18:32–18:49 | the gate of the commit before this log, 17be62bd: `scripts/gate.py --integrator --targeted --base 8432b5ec --message-file …/n28-3/msg.txt` (most of the time it waited for the test lock) | exit 0, no violation, one advisory (the base had no green whole-suite run: its one failure is what the commit corrects) |
| 18:49 | `integrate.py fix/scrubbed-logs` | merged as 62458e77, no conflict left for a person |
| 18:50–18:54 | focused run on 62458e77, 20 test files: `test_scrubbed_logs`, `test_untrusted_steps`, `test_autofix`, `test_autonomy`, `test_autopilot_private_text`, `test_consent_fixes`, the ratchets (`test_capability_coverage`, `test_c1_contracts`, `test_c0_ratchets`), `test_release_docs`, `test_honest_outcomes`, `test_asked_skills`, `test_homefiles`, `test_dev_answers`, `test_devtools`, `test_commands`, `test_task_history`, `test_contracts`, `test_authgate`, `test_effect_enforce` | 569 passed, 3 warnings, 2481 subtests passed in 138.89 s, exit 0 |
| 18:55 | `integrate.py feat/stop-anywhere` | merged as 4602c5d4 (the category lists' conflict resolved as the union) |
| 18:55–19:09 | focused run on 4602c5d4 with the integrator's document changes in the tree, 19 test files: `test_stop_anywhere`, `test_agentjobs`, `test_orb`, `test_panel`, `test_handsfree`, `test_mic_lost`, `test_cli_check`, `test_scrubbed_logs`, `test_untrusted_steps`, the ratchets, `test_release_docs`, `test_honest_outcomes`, `test_asked_skills`, `test_homefiles`, `test_acceptance_procedures`, `test_first_run`, `test_task_history` and those of the list that exist (it waited 13 minutes for the test lock) | 446 passed, 1 warning, 2604 subtests passed in 88.90 s, exit 0 |

Not run for this commit before it was made: the whole suite (it is run on this commit next and recorded in the
next log). Not run at all: any guided microphone item, and the live checks HW-4.11 to HW-4.13 of stop-anywhere.
The ten desktop workflows by voice and the microphone sittings 6 to 12 are MANUAL-PENDING.
