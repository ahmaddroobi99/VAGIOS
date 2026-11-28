# Test log of batch quit-cleanly (W5-D), 2026-11-28

Raw outputs are in `state/verification/mission-2026-11-25/quit-cleanly/` of the main checkout.

## C2: Quit ends the helpers it signalled

- At BASE 1f8a62e1 (a `git archive` snapshot of BASE with only the new test file added):
  `pytest -q tests/test_quit_cleanly.py` -> 3 failed (FAIL, as expected): the helper that ignores SIGTERM is still
  running when `_on_destroy` returns (`AssertionError: True is not false`); `cancel.QUIT_BOUND` and
  `cancel.end_signalled` do not exist (`c2-red.txt`).
- With the change: `pytest -q tests/test_quit_cleanly.py tests/test_cancel_safety.py tests/test_effect_guard.py
  tests/test_helper_tracking.py` -> 48 passed, 117 subtests passed; `pytest -q tests/test_agentjobs.py
  tests/test_schedules.py -k quit` -> 3 passed (PASS, `c2-green.txt`).
- MANUAL-PENDING (needs the desktop): 1. start Voice OS with `./voice-os`; 2. say or type a command that runs a
  long allowlisted command (for example the tests of an approved project); 3. press Quit in the window while it
  runs; 4. `pgrep -af pytest` (or the command's name) prints nothing within a second.
