# Test log — aios-guard (GATE-3: RFC-01 A8 and A9), 2026-11-19

Branch `feat/aios-guard` from `7bf83ef`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, `PYTHONPATH=src:.`, `HOME`
a scratch folder. Every pytest and mypy run outside the gate under `flock -w 1800 /home/ahmad/Desktop/OS/state/pytest.lock`;
`scripts/gate.py --targeted --base 3651fb2` takes the lock itself. Durable outputs:
`state/backups/program/aios-2026-11-18-phase3/gate3/`.

## Step 0: GATE-2's residuals

| When | Command | Result |
|---|---|---|
| N4-1, N4-2, at `7bf83ef` (before the fix) | `pytest tests/test_undo_cancel_gateway.py -k PasteAttempt` | FAIL as meant: 7 failed (the desktop test's five cases: no `Desktop.paste`; N4-1: the earlier revision's original was lost; N4-2: the undo said BC-9 and spent its derivation) (`gate3/step0-n4-before*.txt`) |
| N4-1, N4-2, after the fix | `pytest tests/test_undo_cancel_gateway.py tests/test_revision.py tests/test_readiness.py tests/test_typing_gateway.py tests/test_m4.py tests/test_dictation.py` | first FAIL: 3 (the test helper left its fake paste in place after its block, and an older test's `_deliver` fake took two arguments; both test-side, fixed), then `tests/test_undo_cancel_gateway.py`: PASS, 32 passed, 19 subtests |
| N4-1, N4-2: the gate | `scripts/gate.py --targeted --base 3651fb2` (twice) | FAIL both: every check PASS but targeted, 1 failed, 3125 passed, 9148 subtests: `test_step_tokens.py::LateCompletionTests::test_the_refusal_to_start_it_again_expires` (decisions entry 2) (`gate3/gate-n4.txt`, `gate-n4-2.txt`) |
| after the reboot of 2026-11-20 (nothing taken as tested) | `pytest tests/test_undo_cancel_gateway.py tests/test_revision.py tests/test_readiness.py tests/test_typing_gateway.py tests/test_m4.py tests/test_dictation.py tests/test_c1_owners.py tests/test_step_tokens.py` | PASS, 193 passed, 207 subtests (`gate3/step0-n4-after.txt`) |
| N4-1, N4-2: the gate, after the timing test's fix (entry 2) | `scripts/gate.py --targeted --base 3651fb2` | PASS: all 14 checks, exit 0 (`gate3/gate-n4-3.txt`); committed `2c26f74` |
| the merge of `867f7ca` (GATE-2's certification, docs only) | `scripts/gate.py --committed --base 3651fb2` | PASS: 13 checks, exit 0 (`gate3/gate-merge-867f7ca.txt`); committed `52d50d2` |
| R4-1, N-5, entry 85's proofs, before the change (the new tests on `52d50d2`'s code) | `pytest tests/test_consent_fixes.py tests/test_actor_gateway.py -k "Delegation or ask_pin or QuestionProof or AskAnswer"` in an export | FAIL as meant: 27 failed (the six newly named delegation shapes, the excused pair, ask-pin mutants I-N, every proof case) (`gate3/step0-commit2-before.txt`) |
| the same, after | `pytest tests/test_consent_fixes.py tests/test_actor_gateway.py tests/test_autopilot_private_text.py tests/test_autopilot_private_text_sweep.py tests/test_effect_events.py tests/test_approvals.py tests/test_autofix.py tests/test_longtask.py` | first FAIL: 42, then 16 (the new proof function shadowed by a local of `questions.answer`; two pin false positives, `('http', 'www.')` and the console's `opener`; the proof tests' task moves; three older tests pinning the bare `completed` this change removes, updated to what is proved), then `tests/test_actor_gateway.py` PASS, 26 passed, 43 subtests |
| R4-1, N-5, proofs: the gate | `scripts/gate.py --targeted --base 3651fb2` | PASS: all 14 checks, exit 0 (`gate3/gate-c2.txt`); committed `17812ed` |
| entry 85's tracking items, before the change (the new tests on `17812ed`'s code) | `pytest tests/test_helper_tracking.py` in an export | FAIL as meant: 4 failed (the step's run untracked, the clipboard's read untracked and not refused after Stop, Stop's key release refused by a cancelled token, one typing helper past the ceiling), 1 passed (the clipboard put back after Stop: true before, kept) (`gate3/step0-commit3-before.txt`) |
| the same, after | `pytest tests/test_helper_tracking.py tests/test_typing_gateway.py tests/test_readiness.py tests/test_step_tokens.py tests/test_m2.py tests/test_cancel_safety.py tests/test_undo_cancel_gateway.py tests/test_revision.py tests/test_dictation.py tests/test_m3.py tests/test_procctl.py tests/test_voice_os.py` | first 1 failed, 306 passed (the test's fake Popen was not a Popen, so the token's own isinstance check failed: test-side), then `tests/test_helper_tracking.py` PASS, 5 passed (`gate3/step0-commit3-after.txt`) |
| entry 85's tracking items: the gate | `scripts/gate.py --targeted --base 3651fb2` | PASS: all 14 checks, exit 0 (`gate3/gate-c3.txt`) |
| after the reboot of 2026-11-20 18:25 (the staged tree unchanged; nothing taken as tested) | the same twelve files as above | PASS, 307 passed, 134 subtests (`gate3/step0-commit3-after-reboot.txt`) |

## Step 1: A8, the guard at every primitive in observe mode; step 2: the measurement

| When | Command | Result |
|---|---|---|
| A8, the static and pin suites | `pytest tests/test_effect_guard.py tests/test_authgate.py tests/test_consent_fixes.py tests/test_c1_owners.py tests/test_c0_ratchets.py tests/test_helper_tracking.py` | PASS, 219 passed, 667 subtests (`gate3/a8-first.txt`) |
| A8, measurement 1: the whole suite in observe mode under both recorders | `VOICE_OS_GUARD_RECORD=gate3/measure-1.json /usr/bin/time -v flock … pytest -q -p no:cacheprovider` | 1 failed, 3543 passed, 9776 subtests, 820.8 s; peak RSS 1,525,288 KiB. The failure: the console package's isolation pin (decisions entry 12, fixed). Guarded calls: 1252 granted, 523 no grant, 5 not live, 2 of a kind not granted. Production paths without a live grant: the pipeline's later steps (`agentpipes.Pipelines._run` -> `agentjobs.Board.start`, 11), its own job ended after a failed save (`Board.cancel` under a grant without signal, 1), a Stop that came during a send (`llm.CloudModel._ask_model`, not live, 1); every other one is a test calling a capability, a part or a primitive directly. The audit hook: no process, signal, file write or network effect outside a primitive or an internal entry other than Voice OS's own state, reads (git, version probes) and loopback to servers the tests start themselves (`gate3/measure-1-summary.txt`) |
