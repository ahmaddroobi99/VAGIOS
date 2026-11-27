# Batch docs-first-run (docs/first-run)

- Milestone: W5-E of the 2026-11-25 completion run (panel findings D4, D5, D6, D7 of lens D and A2 of lens A), from
  `integrate/finish-2026-11-22` at 820742e3. Documents only: no file under `src/` changes. Not pushed, not merged.
- D4 (medium) done: README "Run" → "From a clean checkout to a running Layla" (nine ordered steps, each naming the
  file it runs), pointer in USER_GUIDE "1. Start"; README's `check` exit-code and session-type sentences corrected.
  Checked by `tests/test_release_docs.py` and `tests/test_traceability_refs.py` (testlog). Never tried on a clean
  machine: MANUAL-PENDING.
- D5 (medium) done: USER_GUIDE "Status" names version 1.0.0 and the base, keeps no counts and points at TESTLOG,
  log.d, the hardware checklist and KNOWN_LIMITS; "Layla" describes the code, not a 2026-11-10 morning; two stale
  sentences of section 1 corrected. Same two test files (testlog).
- D6 (low) done: Quit Layla, Start Layla when I log in, Open this window when Layla starts, Hands-free: listen for
  commands and the menu entry Layla, as panel.py and lifecycle.entry_text name them, in README, USER_GUIDE and the
  bridge runbook. Pin moved: `tests/test_release_docs.py::ReadmeTests::test_run_configure_disable_and_uninstall_are_there`.
- D7 (low) done: README's engineering checks, test rerun, test_all.sh and gate.py are marked developer-only; pytest,
  mypy and ruff are named as pyproject's `dev` extra with their pins and an install line that needs Ahmad's word.
- A2 (high, documentation half) done: KNOWN_LIMITS section 1 names a terminal in a folder, copying a file and
  renaming one file to a spoken name as missing at 820742e3; section 2.7 names the directive's developer examples that
  do not run as worded, with the words that do. No capability added (W5-H). Same two test files (testlog).
- C1: `docs/runbooks/no-microphone.md` is W5-B's file and is not edited here.
- Resources: none (documents only).
- Next: none in W5-E; the integrator merges.
