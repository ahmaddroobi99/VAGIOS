# Batch aios-console (aios/console)

- Milestone: the AIOS program of 2026-11-17 (`docs/aios/GENERAL_OS_DESIGN.md` §3), workstream CONSOLE: the local,
  read-only dashboard and real-time voice → action → effect log, and the interface STUDIO and THEATER plug into.
- Scope: `src/voice_os/console/` (sources, follow, live, dashboard, catalog, apps, security, server, cli, embed,
  pack, static/); `voice-os console [--port N] [--no-open] [--state DIR]` (5 lines in `__main__.py`); the pack
  capability `open_console` (last of `packs.MODULES`); six test files and `tests/console_helpers.py`; their categories
  in `scripts/test_report.py`; pins: the capability count 147, one C0.x audit-file entry; README section;
  `docs/CAPABILITIES.md` regenerated.
- Checklist:
  - server (127.0.0.1, token, Host and Origin checks, GET only, CSP, safe static, SSE) [x];
  - Live page (traces, filters, pause, runtime log, reconnect from cursors) [x]; Dashboard [x]; Capabilities [x];
    Apps list [x];
  - apps interface (`APPS`, fake modules tested) [x]; CLI [x];
  - tests: 97 console tests; whole suite 2877 passed, 0 failed (`8035015` + the pack); gates [x];
  - "open the console" by voice (stretch) [x] (effects `{spawn}` for EFFECTS to declare);
  - Ahmad's look at the pages and a live command (MANUAL-PENDING) [ ].
- Resource use: the console process at about 40 MiB max RSS on a copy of the live state; `/api/dashboard` answers in
  about 25 ms on 366 records.
- Next: integration after STUDIO and THEATER (their `web` modules then load; nothing to change here). Expected
  conflicts, all mechanical: `packs.MODULES`, the categories line, the capability count, `docs/CAPABILITIES.md`,
  `__main__.py`'s subcommands, `AUDIT_FILE_NAMED`. EFFECTS declares `open_console`'s effects at integration.
