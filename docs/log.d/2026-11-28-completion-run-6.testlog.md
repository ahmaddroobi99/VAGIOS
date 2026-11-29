# Test log — completion-run-6 — 2026-11-28

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-28-completion-run-5.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Times are MST. Raw outputs
under `state/verification/mission-2026-11-25/` (local, ignored state): `verify-9060e6b5/`, `completion-run/n28-5/`
and `n28-6/`.

| When | Command | Result |
|---|---|---|
| 19:43–19:44 | the gate of the commit before this log, 9060e6b5: `scripts/gate.py --integrator --targeted --base 0f1412d3 --message-file …/n28-5/msg.txt` | first run exit 1: the microphone rule refused one line of the new specification that named the steps 6 to 12 beside a pass word; the sentence was rewritten; second run exit 0, one advisory |
| 19:44–20:03 | `verify_head.sh 9060e6b5` (the committed-range gate, then lint, types, the catalogue check and the whole suite on a clean export) | PASS: gate exit 0; ruff, mypy (187 files), catalogue passed; 4131 passed, 3 warnings, 10799 subtests passed in 1066.96 s; 0 failures, 0 errors, 0 skipped |
| 20:03–20:04 | on the owner's word: `git push origin integrate/finish-2026-11-22`; pull request 72 into `main`, merged with a merge commit; `git pull --ff-only` in the main checkout | `main` = d84c8335, the same content as 9060e6b5; documents only, so the running Voice OS was not restarted |
| 20:17 | `integrate.py fix/quit-cleanly`; `integrate.py test/after-merge-pins` | merged as 1f0a38a7 and 868e4445 (in each, the category lists' conflict resolved as the union) |
| 20:18–20:19 | focused run on 868e4445, 26 test files: `test_quit_cleanly`, `test_audit_log`, `test_first_run`, `test_voice_os`, `test_cancel_safety`, `test_effect_guard`, `test_stop_anywhere`, `test_panel`, `test_agentjobs`, `test_orb`, `test_handsfree`, `test_mic_lost`, `test_cli_check`, `test_after_merge_pins`, `test_task_history`, the ratchets (`test_capability_coverage`, `test_c1_contracts`, `test_c0_ratchets`), `test_release_docs`, `test_honest_outcomes`, `test_scrubbed_logs`, `test_acceptance_procedures`, `test_confirm_forgets`, `test_autopilot`, `test_autonomy` and those of the list that exist | 530 passed, 1 warning, 2853 subtests passed in 81.15 s, exit 0 |

Not run for this commit before it was made: the whole suite (it is run on this commit next; its result is in the
pull request that carries this commit and in the next log). Not run at all: any guided microphone item, and the
live checks of the merged batches (Quit with a running helper, a second `listen`, a refused start from the menu).
They are MANUAL-PENDING, with the microphone sittings 6 to 12 and HW-4.11 to HW-4.13.
