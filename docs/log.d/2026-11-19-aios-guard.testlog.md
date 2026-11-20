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
