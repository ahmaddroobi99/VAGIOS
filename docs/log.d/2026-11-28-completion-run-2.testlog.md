# Test log — completion-run-2 — 2026-11-28

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-28-completion-run-1.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/verify-abcbf30a/`, `.../completion-run/n28-1/` and `.../completion-run/n28-2/`
(local, ignored state). A focused run is `flock -w 3600 state/pytest.lock python -m pytest -q -p no:cacheprovider`
on the files named.

| When | Command | Result |
|---|---|---|
| 01:55–01:58 | the gate of the commit before this log, 3211106d: `scripts/gate.py --integrator --targeted --base d7031079 --message-file …/n28-1/msg.txt` | exit 0, no violation; one advisory: the base had no green whole-suite run (its run had the one error that commit fixes) (`n28-1/gate1.txt`) |
| 02:00 | `integrate.py authz/confirm-forgets` | merged as 12cb3a79; the conflict in `tests/test_c1_contracts.py` resolved by hand (both sides kept); every test file in one category, ruff and the catalogue check passed |
| 02:08–02:11 | focused run on 12cb3a79: the 18 runtime suites, `test_capability_coverage`, `test_c1_contracts`, `test_c0_ratchets`, `test_capability_contract`, `test_contextstore`, `test_consent_fixes`, `test_release_docs` | 661 passed, 3 warnings, 2846 subtests passed in 140.73 s, exit 0 (`n28-1/after-confirm-forgets.txt`) |
| 03:10 | `integrate.py fix/mic-lost` | merged as aba1f147, no conflict left for a person; the same checks passed |
| 03:16–03:18 | focused run on aba1f147: the runtime suites, `test_capability_coverage`, `test_c1_contracts`, `test_c0_ratchets`, `test_mic_lost`, `test_app_start`, `test_reliability`, `test_orb`, `test_first_run`, `test_cli_check`, `test_release_docs`, `test_m1` | 609 passed, 1 warning, 1924 subtests passed in 89.35 s, exit 0 (`n28-1/after-mic-lost.txt`) |
| 04:05 | `integrate.py docs/acceptance-procedures` | merged as 84e593a5; the same checks passed |
| 04:11 | focused run on 84e593a5: `test_acceptance_procedures`, `test_release_docs`, `test_traceability_refs`, `test_handsfree`, `test_first_run`, `test_bridge`, `test_mic_lost` | 119 passed, 1 warning, 242 subtests passed in 16.08 s, exit 0 (`n28-1/after-acceptance-procedures.txt`) |
| 04:42 | `integrate.py authz/untrusted-steps` | merged as abcbf30a; `src/voice_os/consent.py` merged by git with no conflict; the same checks passed |
| 04:42–05:04 | `verify_head.sh abcbf30a`: `scripts/gate.py --committed --base 19b68814` in a worktree at that commit, then `scripts/test_all.sh --ref abcbf30a --only ruff,mypy,catalog,suite,categories` on a clean export | PASS: gate exit 0; ruff, mypy (186 files) and the catalogue check passed; 3969 passed, 3 warnings, 10450 subtests passed in 1169.54 s; 0 failures, 0 errors, 0 skipped in the JUnit file |
| 04:47 | `integrate.py fix/phase9-security` | merged as 5a0bb876; the conflict in `tests/test_cli_check.py` resolved by hand (both sides kept); the same checks passed |
| 05:04–05:08 | focused run on 5a0bb876: the runtime suites, `test_capability_coverage`, `test_c1_contracts`, `test_c0_ratchets`, `test_cli_check`, `test_addon_store`, `test_agentpipes`, `test_effect_enforce`, `test_authgate`, `test_spend_cap`, `test_untrusted_steps`, `test_autopilot_private_text`, `test_consent_fixes`, `test_commands`, `test_injection`, `test_ws_recovery`, `test_release_docs`, `test_size_budget` | 893 passed, 3 warnings, 2656 subtests passed in 246.56 s, exit 0 (`n28-2/after-security-fixes.txt`) |

The whole suite has run on abcbf30a, which holds six of the seven batches merged this night. The seventh
(review-fixes-security, 5a0bb876) and this commit have the focused run above and the gate's targeted run; the next
whole-suite run is made on this commit's head and recorded in the next log. Not run at all: any live sitting. The
ten desktop workflows and the microphone sittings 6 to 12 are MANUAL-PENDING.
