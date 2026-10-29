# AIOS requirements — draft

Source: `AIOS — Voice-First AI Operating Layer Build Specification.md` (this repository, untracked copy from 2026-10-29). Same bytes as `docs/SPEC.md` in the private `aios` repo.

Status: **draft**. Phase 0 only. Not reviewed, not frozen, not a change to the spec.

These files follow the spec's requirements playbook (section R-1 to R-5). One capability per file. Ahmad accepts, changes, or cuts them before the next phase is drafted. They do not start spec phase 1, and they do not start Voice OS M7.

## Phase 0 — Setup and release engineering

| ID | File | Title | Priority |
| --- | --- | --- | --- |
| CAP-0001 | `P00-setup/CAP-0001-host-tier.md` | Detect the host and choose a tier | must |
| CAP-0002 | `P00-setup/CAP-0002-owner-decisions.md` | Record the owner's answers | must |
| CAP-0003 | `P00-setup/CAP-0003-repository.md` | Keep a releasable repository | must |
| CAP-0004 | `P00-setup/CAP-0004-model-runtime.md` | Run the local planner after approval | must |
| CAP-0005 | `P00-setup/CAP-0005-phase-gate.md` | Close the phase only with evidence | must |

30 requirements: 26 must, 4 should. One innovation card, on the tier rule.

## Review checklist

For each capability: one behaviour per requirement, a number or an observable result, a way to test it, and no tool name inside the requirement sentence. Safety is covered. A performance target is present on the user-facing capabilities. Each item traces to Section 2, Section 5, Section 13, Section 13a, or the Phase 0 row in Section 14.

## Not in this draft

Phases 1–15 are not drafted. Phases 16–25 stay deferred. Sprints A–C stay out. The product code stays in `/home/ahmad/Desktop/aios` on `phase/00-setup`. That phase is still open: Ollama is not installed, swap is still about 3.7 GiB of zram, and `v0.1.0` is not published.
