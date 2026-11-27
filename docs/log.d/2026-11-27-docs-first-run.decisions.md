# Decisions, batch docs-first-run (2026-11-27)

## D4 — one ordered first-run procedure in README "Run"

- Decision: a new subsection `### From a clean checkout to a running Layla` inside README `## Run`, between
  "Supported desktop" and "Start", with nine numbered steps: system packages, the `.venv`, the speech models, the
  optional parts, `./voice-os check`, `./voice-os install`, the first start, the first spoken command, quitting.
  USER_GUIDE "1. Start" points at it in one paragraph.
- Each step was checked against the code at 820742e3: the venv command is the one `voice-os` (the launcher script)
  prints; model folders and `conf` from `src/voice_os/paths.py` and `__main__._check`; never downloading from
  `stt.ensure_model`; menu entry name "Layla" and paths from `lifecycle.entry_text`, `launcher_path`,
  `autostart_path`, `set_launcher`; listening on from `lifecycle.hands_free_wanted`; the display and single-instance
  messages from `panel.run_panel`; the first-run question from `panel.py` and `lifecycle.should_ask_autostart`; Ctrl+C
  from `panel.py`'s GLib SIGINT handler; Piper paths from `speech.py`. The package list is the Prerequisites list plus
  `python3-venv`, each `install ok installed` on this laptop (`dpkg-query -W`, 2026-11-27).
- Alternatives: a separate INSTALL.md (rejected: the batch owns README and USER_GUIDE, and the tests read README
  "Run"); a script that installs (rejected: AGENTS.md section 3, and documents only).
- Also corrected in README "Run": `check` now prints a `Desktop session:` warning line (the old sentence said "At
  250b2449, check does not read the session type"), and `check` exits 1 also when the host tier is none.
- Not verified: the procedure on a clean machine (MANUAL-PENDING); the Vosk download address (unchanged, in the
  runbook, marked there as not checked).

## D5 — USER_GUIDE "Status" and "Layla" describe the base, history points at the logs

- Decision: "Status" now names version 1.0.0 and the code it was checked against (`integrate/finish-2026-11-22` at
  820742e3), keeps no test counts (README's rule, pinned by `ReadmeTests`), and points at TESTLOG, `docs/log.d/`, the
  hardware checklist and KNOWN_LIMITS. The 2026-11-02 branch, its counts, its 7 failures and the pending live build of
  663e4fa are removed; the old live-results table becomes one "History" line pointing at TESTLOG and STATUS (MIC-01 to
  MIC-05 confirmed 2026-10-31: TESTLOG lines 792-794; typed live tests: TESTLOG "2026-11-01 14:58").
- "Layla": the heading loses "branch feat/layla"; the "one sentence for the morning", which quoted a settings file read
  on 2026-11-10, becomes what the code does (`lifecycle.hands_free_wanted`: a missing `hands_free` is on); the "Pending
  gate" about entries named Voice OS becomes how to rename them (`./voice-os install`, which rewrites only entries
  carrying Voice OS's mark: `lifecycle.write_entry`, `is_ours`; nothing rewrites them at start: the only callers of
  `set_launcher`/`set_autostart` are the CLI and the panel's buttons).
- Also: section 1's "new at 663e4fa" line and "Supported desktop"'s "does not yet read the session type" (false at
  the base: `_check` prints `sysinfo.desktop_session_line`) are corrected.
- Every row of HARDWARE_ACCEPTANCE_CHECKLIST.md is "pending (not run)" at the base (38 of 38, grep), so the guide says so.
- Left as is (finding, not this item): sections 5 and 8 say their tiers come from the read-only planning probe "on
  663e4fa". That is a true statement of where the evidence came from; re-probing every phrase at the base is a larger
  job than D5 (next step: run the planning probe at the base and update the two sentences).
