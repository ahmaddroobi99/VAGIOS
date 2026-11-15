# Batch readonly-strict (branch feat/readonly-strict, from main 95c0a43)

- **Scope:** Ahmad's rule of 2026-11-14: read-only mode makes no persistent change to protected state; a dry run makes
  no external state change. Audit sinks (state/audit.jsonl, state/approvals.jsonl) excepted, by name
  (`policy.AUDIT_SINKS`).
- **Done:** the inventory and the decisions are in docs/log.d/2026-11-14-readonly-strict.decisions.md. Session-only
  stores: tasks, context memory, autopilot plan file, schedule file, agent jobs board; no telemetry, command logs,
  spoken settings, memory log or session file in restricted modes. Tests: tests/test_readonly_strict.py (safety).
- **Commits:** failing tests (expectedFailure), then the fix with the markers removed; the review follow-ups the
  same way (failing tests, then the fix).
- **Open, for Ahmad:** process-start and Settings-click writes (lifecycle lock and autostart, bridge token, Firefox
  debug logs, window Settings clicks) are unchanged; see the decisions entry.
- **Next:** review and merge (Ahmad's word).
- **Resources:** no new process or service; nothing measured (no runtime change in ordinary mode).
