# Test log — ws-defects — 2026-11-22

Branch `fix/ws-defects` from `test/ws-gap-coverage` 31dceef0, worktree `.claude/worktrees/ws-fix`. Python:
/home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root (pyproject's `pythonpath = src`, so the worktree's
own `src/` is imported). Every pytest ran under `flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock` (the gate
takes the lock itself). Times are MST. Raw outputs: `state/verification/finish-2026-11-21/ws-fix/runs/` (local,
ignored state). Every test runs on stand-ins and temporary folders; nothing here is a live microphone, speaker,
browser, provider or desktop result.

| When | Command | Result |
|---|---|---|
| 10:15 | Unfixed tree (31dceef0 plus the new tests only): `pytest -q -p no:cacheprovider tests/test_ws_models.py tests/test_ws_recovery.py::TaskTimeLimitTests tests/test_ws_studio.py tests/test_ws_persistence.py::SecureDeleteTests` (`runs/01-unfixed-new-tests.txt`) | FAIL as intended: 34 failed (subtests counted), 11 passed, 13 subtests passed. D1: AttributeError (`'list'`, `'NoneType'`, `'int'`, `'str'` object has no attribute `get`), KeyError 0, TypeError (`'int'` not subscriptable), ValueError (`int('many')`) out of `CloudModel._ask_model` and `LocalModel.ask`; a local `null` reply gave an empty answer with no problem. O-7: "I could not reach Groq. Check the network." for a body that is not JSON. D2: "I stopped before step 2: ... I did not run: open the terminal." D3: `KeyError: 'simulated'`. O-4: `PRAGMA secure_delete` 0 on the store's connection and "kalman" still in the file after forget. The tests that were there passed |
| 10:17 | D1 and O-7 fixed (before it, the local test's last check, a local reply's token counts that are words, was replaced by checks of three more bodies: local counts are left as they are, decisions D1): `pytest -q -p no:cacheprovider tests/test_ws_models.py tests/test_assistant.py tests/test_autonomy.py tests/test_cloud_disclosure.py tests/test_routes.py tests/test_deepseek_routes.py` (`runs/02-d1-focused.txt`) | PASS: 162 passed, 228 subtests passed, 21.43 s |
