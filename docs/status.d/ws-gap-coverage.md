# Batch ws-gap-coverage (test/ws-gap-coverage)

- Milestone: Ahmad's Master Engineering Directive (2026-11-21), Testing Agent: the reliability scenarios of WS03-WS09
  mapped to tests, and the missing tests written. Tests only: no file under `src/` changed. Started 2026-11-21,
  finished 2026-11-22 (cut by a reboot and a network outage; decisions D6).
- Scope: `tests/test_ws_{recovery,models,files,persistence,voice,browser,studio}.py` (new), their categories in
  `scripts/test_report.py`, `docs/verification/2026-11-21/WS_GAP_MAP.md`, these entries.
- Commits (one area each, each behind the gate): 9da5959c recovery (WS05), e49cc35d models (WS07), fdf788f0 files
  (WS08), 4de8694b persistence (WS06), 64bbe0a0 voice (WS03), ddbd7c8e browser (WS04), 8b087c54 studio (WS09); then
  the map and these entries.
- Checklist: the map, one row per scenario (57), every cited test checked to exist (143 of 143) [x]; the new tests,
  one commit per area, each behind the gate [x]; all seven files run together once (35 passed, 32 subtests) [x]; the
  three defects found (D1-D3) recorded, not fixed here [x]; microphone, speaker, real browser and desktop checks
  (MANUAL-PENDING) [ ].
- Map counts: 57 scenarios: 25 COVERED before this branch, 28 NEW (closed by this branch's tests), 4 PARTIAL, 0 GAP;
  3 of them with a DEFECT.
- Findings for the owners: D1 (P2, a JSON answer that is not an object ends the spoken question with an exception and
  skips the fallback), D2 (P3, the time-limit reply drops the step it stopped before), D3 (P3, theater episodes are not
  labelled simulated): to be fixed on `fix/ws-defects`, test first; the probe still fails as intended at 8b087c54.
  Observations O-1 to O-8 in the map; O-6 is F1 (fixed on `chore/finish-2026-11-21`, da844438; read, not run here).
- Resource use: the seven WS files together run in 4.74 s wall (4.18 s in pytest), 2.85 s user and 0.31 s system
  CPU, 82,856 kB max RSS (`/usr/bin/time -v`, testlog).
- Blockers: none. Not pushed, not merged.
- Next: `fix/ws-defects` (another agent) on top of this branch; the coordinator merges both.
