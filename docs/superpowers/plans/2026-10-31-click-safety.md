# Phase 5 click safety implementation plan

> For agentic workers: execute inline with `superpowers:executing-plans`;
> the existing Claude session reviews the patch through docs/COLLABORATION.md.

**Goal:** Stop a click when its target changes and honor cancellation while
checking the click's outcome.

**Architecture:** Keep the existing OCR matcher, policy tiers and runtime.
Capture target title/geometry before OCR, recheck focus, title, visibility and
geometry before pointing/clicking; require a selected popup to remain present.
Check the existing cancel token around every verification observation/wait.
Unreadable observations cannot constitute proof of success.

**Tech stack:** Existing Python 3.14, dataclasses, pytest/unittest, no new packages.

**Spec:** docs/SPEC.md §§5, 6, 14 and R12; Phase 5 of
docs/architecture/development-roadmap.md. Current user request authorizes work
on next steps with the existing Claude session. The new engineering brief's
DESK-04/05 explicitly requests target checks and cancellation.

## Constraints and approaches

- Work in `state/worktrees/codex-click-safety`, reuse the repository's venv.
- Codex edits the isolated candidate only. Initial scope: clicks.py and
  test_clicks.py; combined review also requires a11y.py and its frame-scope tests.
- Preserve menus, risky-label approvals, ordinals, and no-repeat behavior.
- Use current guards and token rather than adding a world model/approval store;
  those are later phases. Accessibility changes are limited to target safety.
- Fakes only: no live windows, microphone, settings, installs or services.
- Integration waits for Claude acknowledgment and checks for overlapping edits.

## Review focus

- Page title changes under the same window id: no click.
- Window resize, hidden window or dismissed menu: no stale coordinates used.
- Focus moves or cancellation arrives during OCR/thumbnail: no click.
- Cancellation after click: no success claim or later task step.
- Missing observation data: UNKNOWN rather than a claimed successful click.

## Task 1 — Guard targets and honor Stop

Files: src/voice_os/clicks.py; tests/test_clicks.py.

- [x] Run existing click tests as the baseline.
- [x] Add failing fake-desktop cases for title change during OCR and pointer
  movement, geometry change, hidden/disappeared popup, and read failures.
- [x] Add failing cancellation cases immediately after click, during the wait,
  and during the verification snapshot; assert no next command executes.
- [x] Run these regressions and record the failures before implementing.
- [x] Add bounded target checks and cancellation checks using existing APIs.
- [x] Run targeted tests and the full suite in the isolated worktree.
- [x] Run strict mypy, compare against the 95-error baseline, check whitespace.
- [x] Record evidence, commit only owned files, publish review handoff to Claude.
- [x] Integrate after ownership/review acknowledgment; run combined suite.

## Progress

Ruling: use the existing requirements and the user's explicit execution request;
no new product behavior or design choice needs a separate approval.
Ruling: human microphone acceptance remains open; no milestone advanced.

Ruling: Claude independently committed accessibility controls in e373c30 before
acknowledging the handoff. The candidate merges that commit in isolation and
adds focused review regressions: unique accessible frame, no unrelated popup
controls, popup priority, stable accessible identity, cancellation on recheck.
Full candidate evidence: 418 tests / 104 subtests, mypy84; shared integration
still waits for coordination. No planning/orchestration code included.

Final candidate: 422 tests / 107 subtests; independent review ready. Existing-Claude acknowledgment and shared integration remain pending.

Integration checkpoint 2026-10-31 09:58 PDT: Claude acknowledged, reviewed and integrated
the four files in a3be1a5. Codex confirmed exact identity against 05161a7 and
verified shared HEAD fa2b781: 450 tests / 113 subtests, mypy84. Implementation
and automated integration steps complete; live microphone/desktop acceptance
remains pending. No next milestone started.
