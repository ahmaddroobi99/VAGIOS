# Batch n-run-17 (fix/n-run-17)

- Milestone: W5-D clean shutdown follow-up, open finding N-run-17.
- Checklist:
  - [x] Stop kills every member of a tracked process group when the leader ends before a stubborn child.
  - [x] Quit kills every member of a tracked process group after the SIGTERM grace deadline.
  - [x] Scratch-project venv paths use the repository interpreter instead of a symlinked system Python.
  - [x] NumPy and Pillow are declared in the pinned dev dependency set.
- Changed files: `src/voice_os/cancel.py`, `src/voice_os/files.py`, `src/voice_os/commands.py`,
  `pyproject.toml`, `tests/test_quit_cleanly.py`.
- Verification:
  - Quit/cancellation suites: 36 passed, 24 subtests.
  - Fix/project suites: 31 passed, 9 subtests.
  - Pillow screen suite: 41 passed, 42 subtests.
  - Agent jobs suite: 70 passed, 692 subtests.
  - Agent jobs strict typing: clean.
  - Full suite: 4131 passed, 30 skipped, 10902 subtests.
  - Wall time: 25:23.49; peak RSS: 1556868 KiB; CPU: 53%.
- Blockers: none for the N-run-17 implementation.
- Live checks: none run; real desktop Quit/Stop helper cleanup remains MANUAL-PENDING.
- Next step: independent review and integration decision by the owner.
