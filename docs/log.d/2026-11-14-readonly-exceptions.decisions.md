# Decisions: read-only exceptions named (branch docs/readonly-exceptions, 2026-11-14)

Per-batch entry file (instead of editing docs/DECISIONS.md). Ahmad's answer of 2026-11-14 to the open item D-4 of the
C0 baseline ("Allow, as named exceptions": document them next to the audit sinks as allowed; no code change).

## 2026-11-14 — The writes of restricted sessions outside voice commands are allowed by name

- **The writes** (from the inventory of #50, `docs/log.d/2026-11-14-readonly-strict.decisions.md`, checked again in
  the code): the single-instance lock at window start (`lifecycle.py`, `fcntl.flock` and the pid written); autostart
  and launcher entries and `save_settings` from the window's Settings switch clicks; the bridge pairing token at
  window start when the bridge is on (`bridge.py`, `state/browser-bridge.token`); Firefox's debug logs
  (`extension.py`: `state/debug/firefox.log`, `install.log`).
- **Decision (Ahmad):** allowed in every mode as named exceptions, because they keep the app working or are the
  person's own choice in the window, not a voice operation. No behaviour changes.
- **Where:** `src/voice_os/policy.py`, a comment next to `AUDIT_SINKS` and the module docstring (comment and
  docstring only: the module's AST is identical to main's apart from the docstring, checked with `ast.dump`), and a
  bullet in `docs/ARCHITECTURE.md` §10 that also describes, for the first time there, what #50 made session-only in
  restricted modes and the audit sinks. The C0 baseline (a record at `d57e031`) keeps D-4 as it was then; this entry
  records how it was settled.
- **Alternatives:** a tuple constant in `policy.py` (code that nothing reads, against "no code change"); blocking the
  writes (Ahmad chose not to).

## 2026-11-14 — Review (independent): request changes, taken; two more writes allowed by Ahmad

- **Found by the review:** the window's error log `state/logs/panel.log` (`panel.py` `quiet_output` at window start
  when not started from a terminal, plus start and stop lines) and `state/show-details.request` (a second launch
  asking the first window to come forward) are written in restricted sessions too, and were not on the list. Asked,
  Ahmad chose (2026-11-14): **allow both by name**. Added to the comment and to `ARCHITECTURE.md`.
- **Corrected:** Firefox's debug logs are written only by `ExtensionInstaller`, which only the tier-3 add-on install
  (`installcap`, and the prototype engine, with `DryInstaller` in a dry run) uses, so read-only (block) and dry run
  (preview) never reach them; the text now says so. The autostart and launcher entries come from the first-run
  question's answer or the Settings switch "Start Layla when I log in", and settings are also saved by the Talk
  button, not only by Settings switches. The docstring's
  session-only list now names the agent jobs board, as `ARCHITECTURE.md` does.
- **Re-check (independent):** the first follow-up named the installer's module path in the comment, which
  `tests/test_m3.py`'s isolation test forbids in `policy.py`'s source (1 failed); the comment now names "the add-on
  installer" instead, and the autostart wording includes the Settings switch.
