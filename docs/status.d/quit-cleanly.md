# Batch quit-cleanly (fix/quit-cleanly)

- Milestone: W5-D of the 2026-11-25 completion run (plan/WAVES.md), from `integrate/finish-2026-11-22` 1f8a62e1.
  Not pushed, not merged.
- Checklist (requirement or finding -> test):
  - [x] C2 (panel/C reliability lens: a helper that ignores SIGTERM outlives Quit) ->
    `tests/test_quit_cleanly.py::ClosingTests` (three tests)
  - [x] D2 rest (the window blames the model when vosk is not installed) ->
    `tests/test_quit_cleanly.py::RecognizerTests` (four tests)
  - [x] D1 rest (the window's first-run question writes entries that cannot start) ->
    `tests/test_quit_cleanly.py::FirstRunEntryTests` (two tests)
  - [x] FC-1 (a refused start is seen nowhere after a start from the menu) ->
    `tests/test_quit_cleanly.py::RefusalTests` (three tests)
  - [x] C5 (`./voice-os listen` takes no single-instance lock) ->
    `tests/test_quit_cleanly.py::ListenTests` (three tests)
  - [x] C6 (the audit log is read whole at every start) ->
    `tests/test_audit_log.py::LastLineTests` (four tests)
  - [x] C1 of W5-A's review (the launcher's dated line has no `T`) ->
    `tests/test_first_run.py::LauncherTests::test_a_menu_start_without_the_venv_leaves_a_line_in_the_panel_log`
- Live checks: none run here; see the testlog for MANUAL-PENDING steps.
- Resources: no new process or thread; Quit now waits at most `cancel.QUIT_BOUND` (0.6 s) on the GTK thread.
