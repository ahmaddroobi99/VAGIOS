# Decisions of batch quit-cleanly (W5-D), 2026-11-28

## D1. Quit ends the signalled helpers itself, within 0.6 s (C2)

- Decision: `cancel._signal` records each helper it sends SIGTERM (with the time) until its SIGKILL timer runs.
  The window's closing path (`panel.Panel._on_destroy`, reached by Quit, SIGTERM, SIGHUP and SIGINT) calls the new
  `cancel.end_signalled()` after it cancelled the tokens and the coding-agent jobs: it waits for each recorded
  helper until its own grace time (`GRACE_SECONDS`, 0.3 s after its SIGTERM) is over, sends SIGKILL to the group
  of each one still running (through the existing `cancel._kill`, so the same rule holds: only while the leader
  was never waited for) and waits up to `GRACE_SECONDS` more for those. Bound: `cancel.QUIT_BOUND` = 0.6 s,
  however many helpers there are; a helper that ended on SIGTERM, and a quit with nothing running, cost no wait.
- Alternatives: make the timer non-daemon (the interpreter would join it at exit, but nothing bounds or proves
  the order with the GTK main loop, and an `os._exit` elsewhere would skip it); kill every group at once with
  SIGKILL on Quit (no chance for a helper to end cleanly, unlike Stop).
- Reason: the reliability lens (panel/C finding C2) showed the SIGKILL timer is a daemon that dies with the
  process, so a helper that traps SIGTERM was left running with no parent.
- Effect guard: the SIGKILL goes through `cancel._kill`, already an `authgate.INTERNAL` entry; no new entry, no
  new caller of a pinned one. The INTERNAL reason of `_kill` says "from its timer"; it is now also from Quit
  (authgate.py is not this batch's file: a finding for the integrator).
- Evidence: `tests/test_quit_cleanly.py::ClosingTests` fail at BASE, pass here (testlog).
