# Batch aios-theater (`aios/theater`, base 0733483)

- Milestone: the 2026-11-17 AIOS program, THEATER workstream (docs/aios/GENERAL_OS_DESIGN.md §5): `voice_os.theater`,
  about an hour of a developer agent at a fictional company's desk from a Studio design version, kept as a memory.
- Scope: `src/voice_os/theater/` (design, source, lifecycle, company, story, screen, scenes, episode, store, export,
  web, cli, static/index.html, player.js, theater.css); `voice-os theater` (5 lines in `__main__.py`);
  tests/test_theater_{lifecycle,episode,store,cli}.py, tests/theater_fixture.py, tests/fixtures/theater/os-fixture/;
  the four test files in the `unit` category of scripts/test_report.py.
- Checklist:
  - lifecycle projection (20 quarters × 3 tracks, least squares on ln size, labelled a projection) [x]
  - fictional company, office, roster (coding, general, six staff agents), invented names [x]
  - `aios.episode/1` generator: ~3,600 s, deterministic, ten scene kinds per persona, captions [x]
  - memories store (list, load, delete, ids checked, own files only) [x]
  - console app (`NAME`, `TITLE`, `STATIC`, `ROUTES`: memories, episode, generate, lifecycle, projects) [x]
  - CLI and the self-contained HTML export (episode embedded, escaped) [x]
  - the player (room, movie OS, controls, gallery, lifecycle strip) [x]; checked in headless Chrome frames, not by a
    person: watching it at 1× for the hour is MANUAL-PENDING (Ahmad)
  - 35 theater tests PASS; targeted gate exit 0 twice; commits `ec050e3` (feature), `73a38e8` (filler fix), records
    in the commit after them; whole suite not run here (lock queue): the integrator's run
  - run on STUDIO's real snapshots (studio-sample, os-a68e8a, 8 versions) [x]; demo exports in
    state/backups/program/aios-2026-11-17/theater-sample/
- Blockers: none. Integration notes: CONSOLE must list `voice_os.theater.web` in `APPS`; STUDIO's "Watch this
  version" can open `/apps/theater/?project=<slug>&version=<commit>[&persona=&seed=]`.
- Next: integration on `feat/aios-general-os` (Ahmad's word for anything beyond the branch); Ahmad watches one episode
  at 1× and one at 60× in the console and says what to change.
- Resource use (measured): generation 0.42–0.45 s wall and ~49 MiB peak RSS per episode on STUDIO's snapshots
  (`/usr/bin/time`); 620–870 events per episode; memory file ~160–330 KiB; export 330–370 KiB.
