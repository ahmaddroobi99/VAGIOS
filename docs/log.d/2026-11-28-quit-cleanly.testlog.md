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

## D2 rest: the window names the missing recognizer

- Before the change (at e19395e5 with the new tests): `pytest -q tests/test_quit_cleanly.py -k Recognizer` -> 2
  failed, 2 passed (FAIL, as expected): the window still says "The speech model did not load." on an ImportError of
  vosk, and the runbook index has no row for the window's sentence (`d2-red.txt`).
- With the change: `pytest -q tests/test_quit_cleanly.py tests/test_release_docs.py` -> 24 passed, 63 subtests
  passed (PASS, `d2-green.txt`).
- MANUAL-PENDING (needs the desktop and a venv without vosk, Ahmad's word to change the venv): 1. in a copy of the
  venv, `pip uninstall vosk`; 2. start Voice OS from that venv; 3. the window says "The speech recognizer (vosk) is
  not installed. Run ./voice-os check."; 4. hold Talk: Layla says "The speech recognizer is not installed. Run voice
  OS check."
