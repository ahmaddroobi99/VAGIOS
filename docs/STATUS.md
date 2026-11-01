# Status

**2026-11-01 autonomy slice (branch `claude/ecstatic-euler-f36h9e`, PR #4, headless only):**
autopilot loop (`autopilot <goal>`, 30 steps, tier ≥2 pauses for approve), free cloud models with
your keys (`llm.py`), allowlisted developer commands (`commands.py`), YouTube picks 1–10, page
report (`read/save the report`), pointer glide and paced typing. MANUAL-PENDING: docs/AUTONOMY.md.

**Current gate:** human voice acceptance (Phase 4.5); MIC-01–05 confirmed,
MIC-06–12 pending. No milestone accepted without Ahmad. M6 not started.
**Branch:** `main` = `origin/main` at 7ba427d (pushed 2026-10-31 23:02 at
Ahmad's request): the autonomous branch fast-forwarded, Codex's
fix/approved-patch-safety recorded (content already in 87d66c1), Dependabot
PRs #2 (setuptools 84.1.0) and #3 (pytest 9.0.3) merged. Every branch, local
and remote, is contained in main.
**Running app:** none. The 10:02 app (PID 70040) stopped at 14:35 (“window
closed”); after the 19:21 reboot the login start (PID 3104) ran the branch's
code and stopped at 19:24 (“window closed”). Next start runs main.

## Built in source

- Hands-free commands, MIC-01–12 guide, deterministic controls and Stop.
- Window control, accessible/OCR clicks, menu priority, stale-target refusal,
  consequential-label approval checks, copy/paste and outcome status lamps.
- Validated model plans, orchestrator (every step checked before the first
  runs; real tiers stored), persistent task history/resume/cancel.
- One approval broker: tier words, single-use grants bound to the exact
  action, expiry, Stop drops all (steps, forms, revisions, plan questions).
- Adaptive local model choice by installed models and free memory; release
  when memory runs low; `model status`.
- Code changes: single-file propose/show/apply/undo; multi-file fixes for
  failing tests (edit blocks, all-or-none apply and undo, history ledger).
- Keyboard menus by voice (per-program Alt table, no Enter, modifiers
  released on Stop). Accessible control listing: “what can I click”.
- Optional Firefox page bridge (loopback, paired, read-only add-on): written
  and tested on fakes; add-on not installed.
- "fix the failing tests": one approve opens a task-scoped lease (tier 2
  run/apply/undo, one project, ≤ 7 uses, 10 min, Stop ends it); works as the
  last step of a sentence. "propose tests for …" creates new test files
  after approve. Open a file at a line; explain this file; why the tests
  failed; what changed (read-only git); summarize this page; questions
  answered in words; time/date, timers and reminders (memory only); home
  folders, file manager, task manager; "what did i download", "where is
  the file …" then "open that folder" (read-only, bounded, names spoken
  not logged).

## Latest verification (2026-10-31 22:48, HEAD 2d6da26)

- pytest **604 passed / 169 subtests**, 1 existing GLib warning, 57.9 s.
- Strict mypy: **no issues, 70 files**. Ruff (correctness set): clean.
- New features are tested on fakes, stand-in models and disposable
  projects with real pytest and git runs; none was used live or with a
  real model (none fits in memory).
- Soak (`scripts/soak.py 20`, 19:29–19:49, before the evening features):
  1,374 rounds, 0 problems, exit 0; RSS 94,144 KiB at warm-up and 94,596
  KiB just before a one-step drop to 65,288 KiB at round 1355 (pages swapped
  out, not freed): +452 KiB over ≈ 1,340 rounds. Threads 1, fds 4–5, child
  processes 0 at every sample; stored tasks and approval history capped at 200.
- Synthetic voice eval: commands 117/120, page 118/120 (afternoon); the
  evening phrases 14/14 commands, 13/14 page; file phrases 12/12, 12/12.

## Human acceptance

- Ahmad confirmed MIC-01–05 in chat (records in state/acceptance/).
- MIC-06–12 and acceptance steps 21–40 remain open.
- Live checks prepared, not run (they take focus): keyboard menus in
  Mousepad/Firefox/VS Code; bridge after the add-on decision. Procedures in
  docs/NEXT_DEVELOPMENT_STEPS.md.

## Machine and remaining limits

- 19:28: 1,982 MiB free; qwen3:4b needs 3,613 MiB, so no local model can
  answer now; qwen3:0.6b (configured) not installed. No Claude key. All
  model-backed features (plans, rewrites, code changes, fixes) are proven
  only with a stand-in model.
- Approved project: voice-os only; ClassroomOS still needs explicit approval.
- Patch replacement cannot exclude every concurrent external writer.
- X11 only; downloads stage and bridge-for-forms not started.
- No installs, downloads, new services, settings or approved-root changes
  beyond Ruff in `.venv` (autonomous mission).

## Next gate (Ahmad)

1. MIC-06–12: `.venv/bin/python scripts/acceptance_guide.py MIC-06 MIC-07
   MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`.
2. Model: free ≈ 3.6 GB, install a smaller model, or add a Claude key.
3. Delete merged branches if wanted; Firefox add-on decision; ClassroomOS approval.
