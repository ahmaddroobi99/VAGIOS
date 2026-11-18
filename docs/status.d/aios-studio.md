# Batch aios-studio (aios/studio)

- Milestone: STUDIO workstream of the 2026-11-17 program (docs/aios/GENERAL_OS_DESIGN.md §4): Ahmad's "import a
  project and the system gives me its system design, arrow or sequence diagrams, and its version control".
- Scope: `src/voice_os/studio/` (16 modules, static page), `voice-os studio` in `__main__.py` (9 lines),
  tests/test_studio.py, test_studio_history.py, test_studio_web.py (+ tests/studio_fixtures.py), their categories in
  scripts/test_report.py.
- Checklist: analysis [x]; history from git without a checkout [x]; Sugiyama SVG + sequence SVG + Mermaid [x]; store,
  index, diff [x]; console app routes + page [x]; CLI + HTML report [x]; tests [x]; gate [x] (exit 0 before 6d4d367);
  sample of this repository (history 8) in state/backups/program/aios-2026-11-17/studio-sample/ [x];
  voice pack "show the design of …" [ ] (not done, D8); the page in a real browser inside the console:
  MANUAL-PENDING (needs CONSOLE merged and a person to look).
- Commits: 6d4d367 feat(studio), db7f617 docs(studio), then the report fix and these records.
- Measured on this repository (4cb28e9, 301 modules, 177k lines): one version 2.9 s wall (scan + parse + snapshot),
  8 versions 6.4–6.5 s wall, 60 MB peak RSS; snapshots 0.8 KB–801 KB each, report 186 KB; an SVG 7–17 ms.
- Next: integration after CONSOLE (the console serves STATIC and ROUTES) and THEATER (reads the store layout).
