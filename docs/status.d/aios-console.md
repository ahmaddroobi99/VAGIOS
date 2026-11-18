# Batch aios-console (aios/console)

- Milestone: the AIOS program of 2026-11-17 (`docs/aios/GENERAL_OS_DESIGN.md` §3), workstream CONSOLE: the local,
  read-only dashboard and real-time voice → action → effect log, and the interface STUDIO and THEATER plug into.
- Scope: `src/voice_os/console/` (sources, follow, live, dashboard, catalog, apps, security, server, cli, static/);
  `voice-os console [--port N] [--no-open] [--state DIR]` (5 lines in `__main__.py`); five test files and
  `tests/console_helpers.py`; their categories in `scripts/test_report.py`.
- Checklist:
  - server (127.0.0.1, token, Host and Origin checks, GET only, CSP, safe static, SSE) [x];
  - Live page (traces, filters, pause, runtime log, reconnect from cursors) [x]; Dashboard [x]; Capabilities [x];
    Apps list [x];
  - apps interface (`APPS`, fake modules tested) [x]; CLI [x];
  - tests: 92 passed; gate `--targeted` [x];
  - "open the console" by voice (stretch) [ ];
  - Ahmad's look at the pages and a live command (MANUAL-PENDING) [ ].
- Resource use: the console process at about 40 MiB max RSS on a copy of the live state; `/api/dashboard` answers in
  about 25 ms on 366 records.
- Next: integration after STUDIO and THEATER (their `web` modules then load; nothing to change here).
