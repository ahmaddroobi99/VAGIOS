# Program: Phases 8 to 12 (autonomous, by Ahmad's instruction of 2026-11-08)

Ahmad, 2026-11-08 ~14:10 MST: "finish the interfaces from phase 8 to phase 12 without keep asking me things", after
"go" on Phase 8 milestone 1. This file drives that work and is the resume point after any interruption (usage limits
cut sessions often): each slice's status is updated here when it lands in `main`.

## How every slice is done (definition of done)

1. A worktree `.claude/worktrees/<slice>` on branch `feat/<slice>` from current `main`.
2. Interfaces first, as real working code (AGENTS.md §4: no stubs, no empty modules; a `Protocol` only when two
   implementations exist): typed dataclasses and functions used by at least one end-to-end path in the same slice.
3. Test-first: each behaviour has a test that fails before the change (checked against an export of `main`) and passes
   after; observable behaviour (what is said, done, written, clicked), not return values only.
4. `mypy --strict src`, `ruff check src tests scripts`, the slice's tests and the full suite pass (full suite under the
   shared lock `state/pytest.lock`, one at a time).
5. An independent reviewer approves (fail-before / pass-after, minimal, no weakened tests, AGENTS.md respected).
6. Merged into `main` through a pull request; local `main` pulled; Voice OS restarted (SIGTERM, start, verify the pid,
   the window and the log); this file, `docs/STATUS.md`, `docs/DECISIONS.md` and `docs/TESTLOG.md` updated.

## Hard limits (unchanged by the instruction; listed for Ahmad at the end instead of asked)

No package installs or model downloads; no `sudo`; no new background service, autostart entry, cron job or systemd
unit; no live desktop or microphone driving; no paid or new external API calls; no deleting user files, branches or
worktrees; no force-push. A slice that would need one of these builds everything else and records the rest as
pending for Ahmad.

## Order and slices

Phase 8 follows `docs/PHASE8_ROADMAP.md` (milestones M8.1 to M8.5, dependency order in its section 3). Phases 9 to 12
follow `docs/AIOS_FUTURE_ROADMAP.md` and Ahmad's phase table (9 multimodal perception, 10 coding-agent orchestration,
11 long-horizon tasks, 12 proactive assistant), each as thin vertical slices.

| Slice | Phase | Interfaces and working path | Status |
|---|---|---|---|
| p7-closure | 7 | Wave 2 (REQ-P7-001..005) and the three remaining reviewed fixes; Phase 8 docs | integrated 87cc695 (1611 passed); merged by the PR that carries this line |
| p8-bound-steps | 8 (M8.1) | `ActionSpec` (capability, validated arguments, target identity, permission class, idempotent, verify method, timeout) carried by plan steps and run without re-parsing; capability contract (explicit `idempotent`, registry check); target identity in the approval digest; child cancel tokens and launched-app ownership; fault harness for tests | merged: part 1 in PR #20, part 2 (capability contract, target binding) in PR #23 |
| p8-observed | 8 (M8.2) | `ContextSnapshot` (application, window identity, focused element, browser tab and URL, selected text, project, task, timestamp, source) with freshness checked before tier ≥ 2 steps; step outputs persisted as checkpoints; plan validation (dependencies, permissions, verification declared) | reviewed and approved (2026-11-11); in PR #24 (integrate/overnight) |
| p8-supervision | 8 (M8.3) | voice supervision: show the whole plan, pause / resume this task, retry the failed step (only after checking it did not happen), explain why it failed, what is done and what is left; bounded recovery by failure class (browser not running, page failed, network) | reviewed and approved after one rework (2026-11-11); in the follow-up PR (integrate/overnight-2); mid-step listening needs a live microphone session |
| p8-project-memory | 8 (M8.4) | memory keyed by project; correction ("no, the folder is …", "that is wrong"); provenance and age in recall | merged in PR #23 (Codex's work ported as feat/p8-context-memory, approved after three rounds) |
| p8-benchmark | 8 (M8.5) | at least 20 simulated end-to-end workflows with pass/fail, latency and unsafe-action counters; a certification report | reviewed and approved (2026-11-11); in the follow-up PR (integrate/overnight-2): 36 simulated workflows, 0 unsafe (docs/reports/PHASE8_BENCHMARK.md); live run pending |
| p9-perception | 9 | `UIElement` fusing accessibility, Bridge and OCR (role, name, box, source, confidence, time); element localization by label across sources; visual action verification (before/after region signatures) | partial: fusion, localization and whole-window before/after signatures merged (PR below; full suite at f639074: 1656 passed). Region signatures were not built (a 20x10 change in a 1920x1080 window is below the 32x32 thumbnail: tests/test_visualcheck.py ResolutionTests), and the fused elements feed only "what can i click" and "where is"; `run_click` still matches by its own lookup. Since sec-s2-perception-verification (2026-11-11) every click path (click, click number, click here, menu keys) uses the shared verdict, and Stop reaches the screen reads |
| p10-agent-pipelines | 10 | coding-agent pipelines: one job's answer handed to the next as quoted data ("ask codex to … then ask claude code to review it"), a board of jobs, comparison, one approval bound to the whole pipeline; read-only jobs only | merged (PR below) |
| p11-long-horizon | 11 | long tasks with a time and step budget, data checkpoints after each verified step, progress reports, resume after a restart without repeating verified steps | reviewed and approved after rework (2026-11-11); in PR #24 (integrate/overnight) |
| p12-proactive | 12 | in-app schedules and event triggers created by voice ("every weekday at 9 …", "in 20 minutes …", "when my download finishes …"), stored privately, listed and cancelled by voice, run only while Voice OS runs, never approving anything by themselves (tier ≥ 2 asks at fire time), missed runs reported, not replayed | merged (PR below) |

Live acceptance of everything above (real Firefox with the Bridge, the microphone, real coding-agent runs) stays
Ahmad's: `docs/PHASE7_MICROPHONE_ACCEPTANCE.md` and the user tests each phase adds.
