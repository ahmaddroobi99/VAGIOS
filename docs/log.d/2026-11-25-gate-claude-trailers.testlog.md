# Test log — gate-claude-trailers — 2026-11-25

Branch `chore/gate-claude-trailers` from `integrate/finish-2026-11-22` = 9f53bcfe, worktree
`.claude/worktrees/gate-trailers`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root. Times
are MST. Raw outputs: `state/verification/mission-2026-11-25/gate-trailers/` (local, ignored state). Throwaway git
repositories in temporary folders only.

| When | Command | Result |
|---|---|---|
| 22:46 | `pytest -q -p no:cacheprovider tests/test_gate.py -k CommitMessageTests` (new tests, before the change) | FAIL as intended: 1 failed, 4 passed, 5 subtests passed in 6.33 s. The failure: `CommitMessageTests::test_a_commit_made_under_another_claude_model_passes_beside_an_older_one` (exit 1 on the Fable 5.2 commit). The two other new tests pass on the unchanged code: they pin what stays refused (`red.txt`) |
| 22:46 | the same command, after the change to `src/voice_os/devgate.py` | PASS: 5 passed, 5 subtests passed in 6.06 s (`green-commits.txt`) |
| 22:47–22:53 | `scripts/gate.py --targeted --base 9f53bcfe --message-file msg.txt` on the staged change, run with this branch's own gate (`gate1.txt`) | PASS, exit 0: mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs and targeted all PASS; one advisory (the base has no recorded whole-suite run). Committed as 918741f0 |
