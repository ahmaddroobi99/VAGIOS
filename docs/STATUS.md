# Status

**Updated:** 2026-11-06 22:05 MST. **Phase 7** (Ahmad's briefs 2026-11-04 and 2026-11-06: Firefox Bridge, browser
verification, persistent context, safe file operations, microphone acceptance, cross-application goals, terminal
agents) is in progress on `feat/phase7-bridge-memory` (worktree `.claude/worktrees/phase7`, from main e8fc9a3).
Phase 6 is merged into local `main` (e8fc9a3), **not pushed**.

## Resume here

- Brief of 2026-11-06: local development and local commits on Phase 7 branches are authorized. **Not** authorized
  without Ahmad's explicit word: merging into `main`, pushing, deleting worktrees or user files, installs.
- Checkpoints: `refs/checkpoints/phase7-wip-2026-11-06`, `refs/checkpoints/main-docs-2026-11-04`,
  `state/backups/2026-11-06-phase7/` (also the code inventory `inventory.md` and the agents' reports `*-report.md`).
- Done on this branch (git log c4290f4..HEAD): state files repaired; Bridge results finished + tested; Bridge
  protocol v2 (tab facts, PDF via tab list, page text, observable fallback); `pageverify` multi-signal judgement;
  20-trial benchmark (`tests/test_browser_trials.py`, `scripts/browser_trials.py`); microphone procedures
  (`docs/PHASE7_MICROPHONE_ACCEPTANCE.md`); `scripts/perf_probe.py`; papers recipe + retry wait; "find the search
  box", "select the X tab", "read this article".
- In progress on separate branches (agents; merge into this branch after review, never into main):
  `feat/p7-memory` (worktree p7-memory: persistent context), `feat/p7-files` (p7-files: safe file operations),
  `feat/p7-agents` (p7-agents: Claude Code / Codex read-only jobs).
- Still to do: merge those three; preview + approval before writing a summary file; full validation; docs
  (`docs/PHASE7_FINAL_REPORT.md`, DECISIONS, TESTLOG).

## Ahmad's decisions waiting

1. Push `main` to GitHub? (Phase 6 merged locally only)
2. `cloud_choice_text yes`? Better picks; folder and option names would go to the cloud model.
3. Pair the Firefox Bridge add-on (`./voice-os bridge on`, `./voice-os bridge pair`, load the add-on 0.2.0)? Needed
   for live Bridge trials (`scripts/browser_trials.py --live --yes-drive-my-desktop`).
4. Five test files from Test F in ~/Documents (`robotics-notes*.txt`): keep or delete. Phase 7 never touches them.
5. Merge Phase 7 into `main` when it is complete (not before).

## MANUAL-PENDING (Ahmad)

- `docs/PHASE7_MICROPHONE_ACCEPTANCE.md`: MIC-06–12, Test I (Phase 6 goals by voice), P7-1–4 (after pairing).
- Phase 6 "install it"; "send it" to a terminal agent.

## Running app

Voice OS runs from main (`.venv/bin/python -m voice_os`, pid 3218 at 21:06); code work happens only in worktrees.

## Older open items (unchanged)

- earlyoom avoid list (SECURITY_REVIEW §4); merged branches and worktrees to delete (docs/SYSTEM_DESIGN_HANDOFF.md
  §11 H1, needs Ahmad's word); `feat/copilot-handoff-completion` left for review.
