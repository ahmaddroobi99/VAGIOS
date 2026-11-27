# Test log — bridge-challenge — 2026-11-26

Branch `feat/bridge-challenge` from `integrate/finish-2026-11-22` 6a0f4532, worktree
`.claude/worktrees/m-bridge-challenge`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root;
node 22 for the add-on's JavaScript. Every pytest ran under `flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock`
(the gate takes the lock itself). Times are MST. Raw outputs: `state/verification/mission-2026-11-25/bridge-challenge/`
(local, ignored state). Servers listen on 127.0.0.1 with port 0 only; the add-on runs under node with a stand-in
`browser`; nothing here is the owner's Firefox (that is HW-1.1a, MANUAL-PENDING).

| When | Command | Result |
|---|---|---|
| 19:2x (11-26) | Unchanged code (a `git archive` copy of 6a0f4532 in the scratchpad) with the new tests only: `pytest -q -p no:cacheprovider tests/test_bridge.py::ChallengeTests tests/test_addon_js.py::ChallengeTests` (`red.txt`) | FAIL as intended: 43 failed (subtests counted), 4 passed, 5 subtests passed in 8.57 s. The server answers 403 to the challenge (no route; the token check comes first), `bridge.proof` does not exist, and the add-on polls with the token before any question. The four that pass pin what stays: the old add-on is still served, the manifest's permissions, and two of the "nothing is logged" checks |
| 19:2x (11-26) | The change: `pytest -q -p no:cacheprovider tests/test_bridge.py tests/test_addon_js.py tests/test_bridge_protocol.py` (`green1.txt`) | PASS: 76 passed, 74 subtests passed in 31.29 s |
| 19:4x (11-26) | `scripts/gate.py --targeted --base 6a0f4532 --message-file msg-challenge.txt` (`gate1.txt`) | PASS, exit 0: mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs, targeted all PASS; one advisory (the base has no recorded whole-suite run). Committed as 5fc8b9b5 |
| 20:0x (11-26) | S11, new test before the change: `pytest -q -p no:cacheprovider tests/test_bridge.py::ConnectionCapTests` (`red-s11.txt`) | FAIL as intended: 1 failed in 5.86 s, `TimeoutError: timed out` on the 33rd connection's `recv` (it was given a thread and held open, not closed) |
| 20:1x (11-26) | S11 changed: `pytest -q -p no:cacheprovider tests/test_bridge.py tests/test_bridge_protocol.py tests/test_addon_js.py` (`green-s11.txt`) | PASS: 77 passed, 74 subtests passed in 29.21 s |
| 20:2x (11-26) | `scripts/gate.py --targeted --base 6a0f4532 --message-file msg-s11.txt` (`gate2.txt`) | PASS, exit 0: every check PASS, targeted PASS; one advisory (the base has no recorded whole-suite run). Committed as 1cbd8cbf |
| 20:4x (11-26) | Audit (D6), tests only, on 1cbd8cbf: `pytest -q -p no:cacheprovider tests/test_bridge.py tests/test_addon_js.py tests/test_bridge_protocol.py` (`audit1.txt`) | PASS: 83 passed, 85 subtests passed in 33.22 s. The six new tests (`PairingAuditTests` ×4, `TargetTests` ×2) pin properties that already held: they passed when first run, so no code changed |
| 20:5x (11-26) | `scripts/gate.py --targeted --base 6a0f4532 --message-file msg-audit.txt` (`gate3.txt`) | PASS, exit 0: every check PASS, targeted PASS; one advisory (as before). Committed as ac1be889 |
| 21:0x (11-26) | SPEC-8.6, new tests before the change: `pytest -q -p no:cacheprovider tests/test_addon_js.py::FieldFactsTests tests/test_bridge_protocol.py::FieldFactsTests` (`red-86.txt`) | FAIL as intended: 10 failed (subtests counted), 2 passed in 0.65 s: no `limit` or `focused` in the add-on's report, `Element` has no `limit`, and wrong kinds were not refused. The two that pass pin what stays out (no limit from a bad `maxlength`, a button or an editable div) |
| 21:1x (11-26) | The change: `pytest -q -p no:cacheprovider tests/test_bridge.py tests/test_addon_js.py tests/test_bridge_protocol.py tests/test_pagedraft.py` (`green-86.txt`) | PASS: 93 passed, 93 subtests passed in 32.12 s |
