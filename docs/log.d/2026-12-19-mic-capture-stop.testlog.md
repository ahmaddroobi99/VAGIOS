# Test log: mic-capture-stop (2026-12-19)

Commands and real output summaries, on branch `fix/mic-capture-stop`, base `5e807d6` (`all-in-one`).

- `./voice-os run "hands free on"` → exit 0; `state/settings.json` became `"hands_free": true`; `./voice-os check`
  printed `Hands-free listening: on (simple commands need no name; others start with “Layla”)`.
- `./voice-os quit` then restart → `Voice OS has quit.`; new PID 34842 alive after 21 s; panel log
  `2026-12-19T12:08:56 Voice OS started, pid 34842`.
- `./voice-os run "what time is it"` → exit 0, `It is 12:09 PM.` (typed command path).
- Ahmad spoke "what time is it" and "Layla, what can I say" → **no response**. Not a pass.
- `printf '\n' | ./voice-os hear` → exit 1: `Command '['arecord', '-D', 'plughw:0,7', ...]' timed out after 1.5 seconds`.
- `pgrep -af arecord` → six stale capture children (37258, 37440, 37558, 38408, 38495, 38504).
- With the stale children killed, `timeout -k 1 3 arecord -D <device> -f S16_LE -r 16000 -c 1 -t raw -q -d 1`
  for `plughw:0,6`, `plughw:0,7`, `plughw:0,0` and `default`: each exit 0, 32000 bytes.
- Regression test: `.venv/bin/python -m pytest tests/test_listening_pins.py::CaptureStopTests -q` → exit 0,
  `1 passed in 1.35s`.
- First gate attempt failed: `tests/test_app_start.py::SpawnTests::test_no_microphone_is_said_and_nothing_starts`
  with `AttributeError: 'Silent' object has no attribute 'terminate'`; fixed by not touching the stop methods until
  `poll()` says the child is alive.
- Final gate: `.venv/bin/python scripts/gate.py --base 5e807d6 --targeted` → exit 0; mypy, ruff, catalog, contracts,
  size, append_only, categories, secrets, commits, mic, revert, logs and targeted all PASS; 1 advisory (base has no
  recorded green whole-suite run).

Status: code fix PASS; spoken wake-word path **MANUAL-PENDING** — Ahmad must repeat the two spoken phrases with the
restarted app.
