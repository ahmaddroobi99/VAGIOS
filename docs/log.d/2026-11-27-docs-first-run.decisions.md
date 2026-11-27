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

## D6 — controls named as the screen shows them

- Decision: the documents use the labels in `src/voice_os/panel.py` and the menu name in `lifecycle.entry_text`
  (`Name=Layla`): Settings → **Quit Layla**, **Start Layla when I log in**, **Open this window when Layla starts**,
  **Hands-free: listen for commands**, the first-run question "Start Layla when you log in?" with **Yes** / **Not
  now**, and the applications-menu entry **Layla**. Changed in README (Start, Configure), USER_GUIDE (section 1, two
  troubleshooting entries) and `docs/runbooks/bridge-not-paired.md` (wording only). The program and the command keep
  the name Voice OS, so "Quit Voice OS (Settings → Quit Layla)" in the runbook keeps the verb phrase.
- Test pin moved (allowed by the batch: it names the corrected sentence): `tests/test_release_docs.py::ReadmeTests::
  test_run_configure_disable_and_uninstall_are_there` asked README for "Quit Voice OS", a label the screen no longer
  shows; it now asks for "Quit Layla", and checks that the three Settings labels are `label="…"` in panel.py and named
  in README "Configure, disable, update, and uninstall", and that README no longer says "Quit Voice OS". Red before the
  documents changed (4 failed), green after.
- Alternative: leave the test alone and only edit the text (rejected: the old pin would have kept "Quit Voice OS" in
  the README forever).

## D7 — the engineering checks are developer-only, and say what installs their tools

- Decision: README "Configure, disable, update, and uninstall" marks the engineering checks, the test rerun in
  "Update", `scripts/test_all.sh` and `scripts/gate.py` as developer-only, and says that pytest, mypy and ruff are the
  `dev` extra of `pyproject.toml` (pytest==9.0.3, mypy==1.19.1, ruff==0.16.10), which `requirements.txt` (the
  documented install) does not hold, with the pinned `pip install` line marked as needing Ahmad's word.
- Evidence: `pyproject.toml` `[project.optional-dependencies] dev`; `requirements.txt` holds only vosk and anthropic;
  `pip list` in the main checkout's `.venv` shows exactly those three versions; `voice_os.devgate` runs mypy and ruff
  (CHECKS), `scripts/test_all.sh` runs ruff and mypy steps.
- Alternatives: add the three to `requirements.txt` (rejected: documents only, and running Voice OS does not need
  them); `pip install -e '.[dev]'` (rejected: it would also build the package with the pinned setuptools, a further
  download, and was not tried).

## A2 (documentation half) — KNOWN_LIMITS names the directive's everyday requests that have no capability

- Decision: `docs/KNOWN_LIMITS.md` section 1 ("Missing") gains a paragraph and three rows for the requests of
  DIRECTIVE_4 Phase 5 that no capability does at 820742e3: a terminal in a chosen folder, copying a file, renaming one
  file to a spoken name (with the note that moving is likewise only a set of files into a folder "called …" or the
  newest download). Section 2.7 ("Developer answers") gains the directive's developer examples that do not run as
  worded, each with the documented words that do. The pinned header (first 12 lines, base 250b2449) is not touched;
  the new rows name their own base, 820742e3.
- Evidence (code at 820742e3): `docs/CAPABILITIES.md` has no copy or terminal-in-folder row (only `copy_selection`,
  clipboard; `open_console` is the read-only web console); `registry.py` `run_launch` answers "I cannot open that."
  when `resolve_app` finds no app; `apps.py` APPS["terminal"] launches `xfce4-terminal` with no working folder and
  `_default_spawn` passes no `cwd` (production `build_actor` passes `spawn=None`); `commands.py` RULES has no `cp`
  or `mv`; `fileops.py` `_RENAME` and `_MOVE` take only a set of files ("these … consistently", "into a folder
  called …"); `ptt.py` `Actor` sends only "I did not catch that." to `_model_plan`; `browse.py` `run_open_repository`
  answers "Search GitHub first." without a GitHub page. Spoken results: review panel lens A dry runs through
  `__main__.answer_phrase(dry_run=True)` on a fake desktop at 820742e3 (`panel/A/dry_phrases.log`,
  `dry_phrases2.log` in the mission notes; not in the repository). Not repeated here (documents only).
- Alternatives: add the grammar aliases or a terminal-in-folder capability (rejected: WAVES W5-E says no capability
  is added in this batch; that is W5-H); list them in a new section (rejected: section 1 is where missing things are,
  and the phrasing gaps belong with the other developer answers of 2.7).
- Not done: "Recover supported prior file versions" (same Phase 5 list) is not in A2 and was not checked here.
