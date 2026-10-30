# Status

**Milestone:** AIOS brief (2026-10-30) adapted into Voice OS; first slice built.
**Branch:** feat/end-to-end-readiness, pushed to origin. `main` unchanged.
**Authorization:** You pasted the AIOS master prompt with "commit and push".
Package/model/API installs and enabling start at login remain your decision.

## Built

- Readiness: Draft mode, guarded revision, resume facts, recovery guards.
- Misheard follow-ups fixed; video, sound, page, YouTube-result and system
  controls (nine typed capabilities, MPRIS, wpctl, OCR checked by title).
- AIOS slice: "AIOS, open Firefox" end to end. The spoken name is accepted
  before any command; "stop AIOS" stops; "open firefox" starts Firefox when
  closed (30 s window wait).
- Start-up: first-run question, Settings switch, `./voice-os install|uninstall|
  autostart`, scripts/install.sh, uninstall.sh, diagnose.sh; one window at a
  time; error log without heard words when started without a terminal.
- `scripts/slice_demo.py` (each stage of one command), `scripts/voice_eval.py`.
- docs/AIOS-PLAN.md: environment report, mapping, choices, plan, questions.

## Evidence

- pytest: 220 passed, 59 subtests, 5.1 s; diff check clean.
- mypy --strict: new modules clean; whole src 213 errors in 24 files (38
  checked), unchanged baseline.
- Live: slice_demo "AIOS, open Firefox." heard in 176 ms, tier 1 allowed,
  "Firefox is open." in 297 ms, verified by the active window, focus returned.
- Voice evaluation (Piper Ryan + Amy, 3 renderings): commands 197/204, page
  193/204, searches 23/24, topics untouched 60/60, decode median 0.155 s.
  Same 60 clips: spelled name in grammar 58/60, without it 46/60.
- Real backends read only: memory, disk, volume 150%, nothing playing.
- Commits 64e3e13, 3f1a4e4, 235495e verified at 168, 172 and 208 tests.

## Not done / blockers

- MANUAL-PENDING: microphone runs; docs/MANUAL-ACCEPTANCE.md steps 1–20
  (Draft/revision, YouTube and media, volume, page keys, Firefox cold start,
  start at login after a real login, second launch).
- Brief items not built: minimize/maximize/close window, system-wide
  dictation, "read this page", GitHub result picking, model provider and
  planner, SQLite context with view/delete, tray. Order in docs/AIOS-PLAN.md.
- Weak phrases: single-word "pause"/"mute" with the Ryan voice; use
  "pause the video", "mute everything", "sound on".
- Ruff not installed; whole-source strict typing incomplete.
- `~/Desktop/aios` (other spec, phase 0) untouched; relationship undecided.

## Next gate

Answer the four questions in docs/AIOS-PLAN.md (installs, start at login,
dictation scope, ~/Desktop/aios). Run steps 18–20 with your microphone.
Proposed next build: dictation into the focused field of allowed apps.
