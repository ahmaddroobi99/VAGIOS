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

## D1 rest: the first-run question writes no entry that cannot start

- Before the change (at a93e5029 with the new tests): `pytest -q tests/test_quit_cleanly.py -k FirstRun` -> the
  question wrote `['autostart True', 'launcher True']` and the switch `['autostart True']` for a tree with no
  `.venv` (FAIL, as expected, `d1-red.txt`).
- With the change: `pytest -q tests/test_quit_cleanly.py tests/test_first_run.py` -> 22 passed, 13 subtests passed
  (PASS, `d1-green.txt`).
- MANUAL-PENDING (needs the desktop): 1. from a worktree with no `.venv`, start the window the worktree way
  (`PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os`) with `asked_autostart` unset in a copy of
  the settings; 2. answer yes to "Start Layla at login?"; 3. the window shows "Missing …/.venv. …"; 4.
  `ls ~/.config/autostart ~/.local/share/applications | grep -i voice` shows no new entry.

## FC-1: a refused start is written where a person finds it

- Before the change (at 765a116a with the new tests): `pytest -q tests/test_quit_cleanly.py -k Refusal` -> 3 sub
  failures, one per refusal: panel.log is empty (FAIL, as expected, `fc1-red.txt`); the terminal and normal-start
  tests pass.
- With the change: `pytest -q tests/test_quit_cleanly.py tests/test_first_run.py tests/test_effect_guard.py` -> 51
  passed, 116 subtests passed (PASS, `fc1-green.txt`).
- MANUAL-PENDING (needs the desktop): 1. with Voice OS running, start it again from the applications menu; 2.
  `tail -2 state/logs/panel.log` shows `… Voice OS did not start: Voice OS is already running. …`.

## C5: `./voice-os listen` and the window refuse each other

- Before the change (at 7b096dc9 with the new tests): `pytest -q tests/test_quit_cleanly.py -k Listen` -> 2 failed,
  1 passed: listen started beside a held lock, and the window started while listen ran (FAIL, as expected,
  `c5-red.txt`); the lock-freed test passes.
- With the change: `pytest -q tests/test_quit_cleanly.py tests/test_app_start.py tests/test_cli_check.py` -> 31
  passed, 15 subtests passed (PASS, `c5-green.txt`).
- MANUAL-PENDING (needs the desktop and the microphone): 1. with the window running, run `./voice-os listen` in a
  terminal; 2. it prints "Voice OS is already running. Quit it first, then run ./voice-os listen again." and
  `echo $?` shows 1; 3. quit the window, run `./voice-os listen`, and while it listens start Voice OS from the
  menu; 4. no second window appears and `tail -1 state/logs/panel.log` ends with "Voice OS did not start: Voice OS
  is already running.".
- Gate (first try, `gate6.txt`): targeted pytest 2324 passed, 1 error: the NFR-006.2 guard of `tests/conftest.py`
  failed `tests/test_voice_os.py` because `test_listen_mode_keeps_read_only` now created the tree's
  `state/panel.lock` (`gate6-voice-file.txt`). That test now uses a temporary state folder (decisions D5).
- After that: `pytest -q tests/test_voice_os.py tests/test_quit_cleanly.py` -> 41 passed, 7 subtests passed, the
  tree's `state/` unchanged (PASS, `c5-green2.txt`).

## C6: the audit log's last record without reading the whole log

- Before the change (at 9e6e50da with the new tests): `pytest -q tests/test_audit_log.py` -> 4 failed, 8 passed:
  a 9.8 MB log was read whole (9780082 bytes, bound 1200000); each torn tail kept nothing; a tail cut inside a UTF-8
  character raised `UnicodeDecodeError` out of `AuditLog(...)` (FAIL, as expected, `c6-red.txt`).
- With the change: `pytest -q tests/test_audit_log.py tests/test_cli_flags.py tests/test_m2.py
  tests/test_lifecycle_states.py tests/test_size_budget.py` -> 62 passed, 38 subtests passed; ruff clean (PASS,
  `c6-green.txt`).

## C1 of W5-A's review: the launcher's dated line

- Before the change (at c0786343 with the moved pin): `pytest -q tests/test_first_run.py -k Launcher` -> 1 failed,
  3 passed: the line began `2026-11-28 18:49:15 Missing …` (FAIL, as expected, `c1-red.txt`).
- With the change: `pytest -q tests/test_first_run.py tests/test_quit_cleanly.py` -> 28 passed, 16 subtests passed
  (PASS, `c1-green.txt`).
- MANUAL-PENDING (needs the desktop): 1. in a copy of the tree with no `.venv`, start Voice OS from the applications
  menu; 2. `tail -1 state/logs/panel.log` begins `YYYY-MM-DDTHH:MM:SS Missing …`; 3. the console's log view shows
  that line with its time.
