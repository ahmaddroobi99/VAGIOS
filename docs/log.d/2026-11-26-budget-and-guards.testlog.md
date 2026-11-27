# Test log — budget-and-guards — 2026-11-26

Branch `feat/budget-and-test-guards` from `integrate/finish-2026-11-22` = 1dccb53b, worktree
`.claude/worktrees/m-budget-and-guards`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root,
every run under `flock /home/ahmad/Desktop/OS/state/pytest.lock`. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/budget-and-guards/` (local, ignored state).

| When | Command | Result |
|---|---|---|
| 08:09 | `pytest -q -p no:cacheprovider tests/test_routes.py` (R2's cloud tests, before the fix in llm.py) | FAIL as intended: 13 failed, 12 passed; IncompleteRead, BadStatusLine and LineTooLong raised out of `ModelChain.ask` (`r2-red.txt`) |
| 08:14 | `pytest -q -p no:cacheprovider tests/test_routes.py tests/test_ws_models.py ...` (after the llm.py fix, before the ws-models grant) | 106 passed, 18 failed: every failure is the base's own `tests/test_ws_models.py::UnreadableAnswerSentTests` (no grant; also red in the whole-suite run of 1dccb53b) (`r2-green.txt`) |
| 17:24 | `scripts/gate.py --targeted --base 1dccb53b --message-file msg-a-ws-models.txt` (the ws-models grant alone) | PASS: exit 0, every check PASS, one advisory (the base has no recorded green whole-suite run) (`gate1.txt`); committed as 7bfd6481 |
| 17:36 | `pytest -q -p no:cacheprovider "tests/test_routes.py::CutAnswerTests"` (the local model's test, before the assistant.py clause) | FAIL as intended: 2 failed (subtests "a bad status line", "a body cut short": `http.client.IncompleteRead` / `BadStatusLine` raised out of `LocalModel.ask`), 3 passed, 12 subtests passed (`r2-red-local.txt`) |
| 17:37 | `pytest -q -p no:cacheprovider tests/test_routes.py tests/test_ws_models.py tests/test_assistant.py tests/test_models.py` (after the assistant.py clause, the chain-level catch dropped) | PASS: 53 passed, 67 subtests passed in 9.63 s (`r2-green3.txt`) |
| 17:58 | `pytest -q -p no:cacheprovider tests/test_suite_guards.py` (the network guard's tests, before the guard) | FAIL as intended: 3 failed, 1 error; in the inner run the probe's own backstop hook caught the connect to 192.0.2.1, the datagram and the lookup of a .invalid name ("the guard let this through"), so nothing left this computer (`net-red.txt`) |
| 18:06 | `pytest -q -p no:cacheprovider tests/test_suite_guards.py tests/test_session_temp.py tests/test_host_isolation.py tests/test_benchmark.py tests/test_e2e_scenarios.py tests/test_bridge.py tests/test_routes.py` (after the guard) | 1 failed, 74 passed, 174 subtests passed: the guard refused the three and failed each probe test, but the test read the inner run's short summary cut to 80 columns, without its messages (`net-green.txt`) |
| 18:12 | `pytest -q -p no:cacheprovider tests/test_suite_guards.py tests/test_session_temp.py` (the inner run with COLUMNS=1000) | PASS: 9 passed, 36 subtests passed (`net-green2.txt`) |
| 18:31 | `scripts/gate.py --targeted --base 1dccb53b --message-file msg-c-network.txt` (the network guard) | PASS: exit 0; the targeted pytest ran the 41 test files that import a changed module, every one under the new network guard, none refused; advisories only (the base is not certified; the records are named for the batch as the brief names it) (`gate3.txt`); committed as e9f26972 |
| 18:41 | `pytest -q -p no:cacheprovider tests/test_suite_guards.py` (the state guard's tests, before the guard) | FAIL as intended: 2 failed, 4 passed, 1 error (no `WATCH_ENV`, `state_changes` or `_state_is_left_alone` in conftest.py) (`state-red.txt`) |
| 18:46 | `pytest -q -p no:cacheprovider tests/test_suite_guards.py tests/test_session_temp.py tests/test_host_isolation.py tests/test_e2e_scenarios.py` (after the guard) | PASS: 37 passed, 93 subtests passed in 6.56 s (`state-green.txt`) |
