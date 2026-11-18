# Test log: AIOS program, CONSOLE (branch aios/console, 2026-11-17)

Per-batch entry file. Worktree `.claude/worktrees/aios-console`, base `0733483`; Python from
`/home/ahmad/Desktop/OS/.venv`. Every pytest run below under
`flock -w 1800 /home/ahmad/Desktop/OS/state/pytest.lock`, except inside `scripts/gate.py`, which takes the lock itself.

## 2026-11-17 — the console (`voice_os.console`)

- `scripts/gate.py` before any change: every check passed (base advisory only). PASS.
- `mypy --strict src/voice_os/console` (10 files): no issues; `ruff check src/voice_os/console`: all passed. PASS.
  (This first mypy run was started without the lock by mistake; every later one ran inside the gate.)
- Backend smoke run on a **copy** of the live state (`state/audit.jsonl`, `tasks.sqlite3`, `logs/panel.log`,
  `memory.log`, `model-usage.jsonl` copied read-only into the session scratchpad, mode 600): 366 records, 318 ran, 259
  verified (81%), statuses succeeded 259 / blocked 46 / failed 54 / waiting 6 / unknown 1, tiers 61/292/12/1, 31
  private records; the NUL-filled line 250 of the audit log dropped; 1 task; 1081 memory samples; 200 model calls;
  catalogue 146 capabilities from 20 packs and the core. Process max RSS 40 MiB. PASS.
- `voice-os console --no-open --state <copy>` run by hand (`PYTHONPATH=src`), then probed with curl: `/` 200; CSS 200
  with the CSP, nosniff, `X-Frame-Options: DENY`, no-referrer, no-store headers; `/api/health` without token 401, with
  it 200; Host `evil.example:<port>` 403; POST and OPTIONS 405; `/static/../server.py` and `/static/%2e%2e/server.py`
  404; a foreign Origin 403; `/api/apps` lists studio and theater unavailable (ModuleNotFoundError: they are other
  branches); `/api/live/stream` sent `event: hello` with the cursors; `/api/dashboard` 27 kB in 0.025 s;
  `/api/capabilities` 42 kB. Stopped with SIGTERM: "The console stopped.", no process left. PASS.
- Visual check: the pages rendered by Playwright's `chrome-headless-shell` (already in `~/.cache/ms-playwright`, a
  throwaway `--user-data-dir` in the scratchpad; not Ahmad's Firefox or Chrome) against that server, at 1360 px and
  400 px wide: Live (cards grouped per request, an approval asked then granted shown as two steps, a private record
  "private · lengths only", runtime log lines in their own box, a goal holding `<img src=x onerror=alert(1)>` shown as
  text), Dashboard (tiles, steps per day and per hour, outcomes bar, tiers, top capabilities, failures, approvals,
  effects, tasks, memory line with gaps left open, model calls), Capabilities, Apps. Looked at; layout fixed where
  it was off (runtime-log time wrapping, empty per-hour chart, a stretched card, a line drawn across a sampling gap).
  The demo records for this were appended to the copy only. PASS (visual, by me; Ahmad's own look is MANUAL-PENDING).
- `node scripts/validate_palette.js "#3987e5,#d95926" --mode dark` (dataviz skill): all checks pass. PASS.
- `pytest tests/test_console_server.py tests/test_console_live.py tests/test_console_dashboard.py
  tests/test_console_apps.py tests/test_console_cli.py`: **92 passed** in 10.21 s. PASS.
- `scripts/gate.py --targeted` (tests importing a changed module: the five console files and the tests that import
  `voice_os.__main__` or `scripts/test_report.py`): every check passed, targeted PASS (base advisory only). PASS.

## MANUAL-PENDING (Ahmad)

1. `./voice-os console` in a terminal: the browser opens on the Live page; the top bar says Live (green dot).
2. Say "open Firefox" (or `./voice-os run --dry-run "open mousepad"`): a new card appears at the top within a second,
   with the words, the capability, its tier, the outcome and the evidence.
3. Press Pause, run another command: the page says "1 new steps while paused · Resume"; Resume shows it.
4. Dashboard: the numbers match what you expect from your week; Capabilities: the table reads well.
5. Ctrl+C in the terminal: "The console stopped."; the page's top bar turns to Connecting / Offline.
