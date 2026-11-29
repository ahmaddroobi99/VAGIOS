# Decisions of batch quit-cleanly (W5-D), 2026-11-28

## D1. Quit ends the signalled helpers itself, within 0.6 s (C2)

- Decision: `cancel._signal` records each helper it sends SIGTERM (with the time) until its SIGKILL timer runs.
  The window's closing path (`panel.Panel._on_destroy`, reached by Quit, SIGTERM, SIGHUP and SIGINT) calls the new
  `cancel.end_signalled()` after it cancelled the tokens and the coding-agent jobs: it waits for each recorded
  helper until its own grace time (`GRACE_SECONDS`, 0.3 s after its SIGTERM) is over, sends SIGKILL to the group
  of each one still running (through the existing `cancel._kill`, so the same rule holds: only while the leader
  was never waited for) and waits up to `GRACE_SECONDS` more for those. Bound: `cancel.QUIT_BOUND` = 0.6 s,
  however many helpers there are; a helper that ended on SIGTERM, and a quit with nothing running, cost no wait.
- Alternatives: make the timer non-daemon (the interpreter would join it at exit, but nothing bounds or proves
  the order with the GTK main loop, and an `os._exit` elsewhere would skip it); kill every group at once with
  SIGKILL on Quit (no chance for a helper to end cleanly, unlike Stop).
- Reason: the reliability lens (panel/C finding C2) showed the SIGKILL timer is a daemon that dies with the
  process, so a helper that traps SIGTERM was left running with no parent.
- Effect guard: the SIGKILL goes through `cancel._kill`, already an `authgate.INTERNAL` entry; no new entry, no
  new caller of a pinned one. The INTERNAL reason of `_kill` says "from its timer"; it is now also from Quit
  (authgate.py is not this batch's file: a finding for the integrator).
- Evidence: `tests/test_quit_cleanly.py::ClosingTests` fail at BASE, pass here (testlog).

## D2. The window names the missing recognizer, not the model (D2 rest, handed over by W5-A)

- Old: when `vosk` cannot be imported, `Panel._load_model` showed and push-to-talk said "The speech model did not
  load." although the model folders are in place.
- New: on an `ImportError` whose module is `vosk` (only), the window shows "The speech recognizer (vosk) is not
  installed. Run ./voice-os check. The microphone is off." and push-to-talk says (and then shows) "The speech
  recognizer is not installed. Run voice OS check." Every other failure keeps "The speech model did not load."
- Spoken form: "vosk" is not a word of the small speech model (checked with `vosk_model_find_word` on
  `models/vosk-model-small-en-us-0.15`) and "./voice-os" is no word at all, so the spoken sentence leaves them out
  and says "voice OS check"; every one of its words is in the model
  (`RecognizerTests::test_every_spoken_word_is_in_the_small_speech_model`).
- Alternatives: a new exception class in `stt.py` (not this batch's file); matching the message text (fragile).
- Runbook index: `docs/runbooks/README.md` lists the window's sentence beside `speech-recognizer-missing.md`. That
  page itself (line 14) still says the window shows "The speech model did not load." and is not this batch's file:
  a finding for the integrator (one sentence to change).
- Evidence: `tests/test_quit_cleanly.py::RecognizerTests` (2 fail at the C2 commit, all pass here).

## D3. The window's first-run question writes no entry that cannot start (D1 rest, W5-A's reviewer)

- Old: "Start Layla at login?" answered yes (`Panel._answer_autostart`) wrote the login and the menu entry, and
  the start-at-login switch (`Panel._toggle_autostart`, turned on) wrote the login entry, without the check
  `./voice-os install` and `autostart on` make since W5-A, for example from a worktree with no `.venv`.
- New: both first ask `Panel._cannot_start()`: when `ROOT/.venv/bin/python` is not an executable file, nothing is
  written and the window shows the two lines `./voice-os install` prints, joined ("Missing <ROOT>/.venv. Create it
  with: … Nothing was added to the menu or to start at login. Run this again after that."); the switch then shows
  what is on disk (off). Turning the switch off, and answering no, are unchanged.
- The switch is beside the question (the same lines of `panel.py`) and has the same defect, so it gets the same
  check; the reviewer named the question only.
- The sentence lives in `__main__._lifecycle` and `NOT_INSTALLED` (not this batch's functions) and now also in
  `panel.py`: `FirstRunEntryTests::test_no_entry_is_written_when_the_tree_has_no_venv` compares the window's line
  with what `_lifecycle("install", …)` prints for the same tree, so they cannot drift. A shared home in
  `lifecycle.py` would remove the copy (not this batch's file: a finding). Importing `voice_os.__main__` from the
  window was rejected: when run as `python -m voice_os` that module is `__main__`, so the import loads a second copy.
- Evidence: `tests/test_quit_cleanly.py::FirstRunEntryTests` (testlog).

## D4. A refused start leaves a dated line in the window's log (FC-1)

- Old: `run_panel`'s three refusals ("The status window needs a graphical session.", "The status window needs GTK
  3, which did not load: …", "Voice OS is already running.") were printed to stderr before `quiet_output` sends it
  to `state/logs/panel.log`; started from the menu or at login (no terminal) they went nowhere.
- New: each refusal is still printed to stderr, and when stdout is no terminal (the condition `quiet_output` is
  opened on) it is also appended to `state/logs/panel.log` as one start/stop line in `_life`'s form:
  `<YYYY-MM-DDTHH:MM:SS> Voice OS did not start: <sentence>`, the file made 0600 in a private folder as
  `quiet_output` makes it. A start from a terminal, and a normal start, are unchanged.
- Alternatives: call `quiet_output` before the checks (a refused second start would rotate the log the running
  Voice OS writes, and would drop the terminal's stdout); a separate log file (one more place to look). The
  launcher `voice-os` already does the same for a missing `.venv` (only without a terminal).
- Evidence: `tests/test_quit_cleanly.py::RefusalTests` (testlog). `docs/VOICE_OS_KNOWN_LIMITATIONS.md` FC-1 still
  says "Fix: none started"; it is not this batch's file (a finding for the integrator).

## D5. `./voice-os listen` refuses while Voice OS runs, and the window refuses while listen runs (C5)

This adds a refusal the person meets, so it is written here before the code (the rule of 2026-11-16) and kept in a
commit of its own.

- Old: `./voice-os listen` (`__main__._listen`) took no lock and ran beside the window: two recorders on one
  microphone, two actors on one desktop, both writing `state/effects.jsonl` and `state/approvals.jsonl`. Started
  while listen ran, the window started too.
- New: `_listen` takes the window's own lock (`lifecycle.SingleInstance(STATE / "panel.lock")`) before it loads the
  model. When the lock is held it prints one sentence to stderr, "Voice OS is already running. Quit it first, then
  run ./voice-os listen again.", starts nothing and exits 1. It releases the lock when listening ends (the system
  frees it too if the process dies). The window started while listen runs meets its existing refusal ("Voice OS is
  already running.", exit 0, and since FC-1 a line in `state/logs/panel.log`); nothing new on that side. Nothing
  changes when only one of them runs.
- Alternatives: a separate `listen.lock` both take (two files for one rule, and an old window would not know it);
  ask the running window to show itself, as a second window start does (listen is a terminal tool: the terminal is
  where its answer belongs).
- Regression tests: `tests/test_quit_cleanly.py::ListenTests::test_listen_refuses_while_the_window_runs`,
  `::test_the_window_refuses_while_listen_runs`, `::test_listen_frees_the_lock_when_it_ends`.
- Existing test moved: `tests/test_voice_os.py::EngineTests::test_listen_mode_keeps_read_only` runs `main(["--read-only",
  "listen"])`; listen now takes `state/panel.lock`, which made the test write the tree's `state/` (the suite's
  NFR-006.2 guard failed the module). The test now points `voice_os.paths.STATE` at a temporary folder; what it
  pins (the flag reaches the engine) is unchanged.

## D6. A new audit log keeps its last whole record, read from the end in bounded pieces (C6)

- Old: `AuditLog._load_last` read the whole of `state/audit.jsonl` (it grows for the life of the install) at every
  start to keep one record. A last line that was only half written (a crash, a full disk) kept nothing ("There is
  no log."), and one cut inside a UTF-8 character raised `UnicodeDecodeError` out of `AuditLog(...)` (not an
  `OSError`, so not caught).
- New: it reads from the end in pieces of 64 KiB, at most 1 MiB in all, and keeps the newest line that is a whole
  JSON object; a torn or undecodable line is passed over for the one before it. A record longer than one piece is
  joined across pieces; a log with no whole record in its last 1 MiB keeps none (as an empty log does). What is
  kept, `count` and what is written are otherwise unchanged; the file is never written by the load.
- Alternatives: `collections.deque(file, maxlen=1)` (still reads the whole file); `mmap` and `rfind` (a whole-file
  mapping on a machine with little memory, and the same torn-line handling still needed); a fixed tail of N bytes
  without joining (a long record, a file read with evidence, would be lost).
- Evidence: `tests/test_audit_log.py::LastLineTests` (four tests; testlog).

## D7. The launcher's dated line uses the window's time form (C1 of W5-A's review)

- Old: `voice-os` (the shell script, line 11) wrote its "Missing .venv" line to `state/logs/panel.log` with
  `date '+%Y-%m-%d %H:%M:%S'`; the window writes `%Y-%m-%dT%H:%M:%S`, and the console's `panel_line`
  (`console/live.py` `_PANEL_TIME`) reads a time only from that form, so the dashboard showed the launcher's line
  with no time.
- New: the launcher writes `%Y-%m-%dT%H:%M:%S` (local time, as the window). Nothing else changes.
- Alternatives: widen `_PANEL_TIME` to accept a space (not this batch's file, and two forms in one log stay).
- Pin moved: `tests/test_first_run.py::LauncherTests::test_a_menu_start_without_the_venv_leaves_a_line_in_the_panel_log`
  expects the `T` form and that `panel_line` reads the line's time (the reviewer's probe
  `first-run/review-r1-full/test_zz_probe_full_firstrun.py::LauncherLineTests`).
