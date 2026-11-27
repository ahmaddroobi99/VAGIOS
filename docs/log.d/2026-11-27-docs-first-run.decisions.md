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
