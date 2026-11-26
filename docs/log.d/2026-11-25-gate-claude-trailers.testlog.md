# Test log — gate-claude-trailers — 2026-11-25

Branch `chore/gate-claude-trailers` from `integrate/finish-2026-11-22` = 9f53bcfe, worktree
`.claude/worktrees/gate-trailers`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree root. Times
are MST. Raw outputs: `state/verification/mission-2026-11-25/gate-trailers/` (local, ignored state). Throwaway git
repositories in temporary folders only.

| When | Command | Result |
|---|---|---|
| 23:0x | `pytest -q -p no:cacheprovider tests/test_gate.py -k CommitMessageTests` (new tests, before the change) | FAIL as intended: 1 failed, 4 passed, 5 subtests passed in 6.33 s. The failure: `CommitMessageTests::test_a_commit_made_under_another_claude_model_passes_beside_an_older_one` (exit 1 on the Fable 5.2 commit). The two other new tests pass on the unchanged code: they pin what stays refused (`red.txt`) |
| 23:0x | the same command, after the change to `src/voice_os/devgate.py` | PASS: 5 passed, 5 subtests passed in 6.06 s (`green-commits.txt`) |
