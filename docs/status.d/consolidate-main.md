# Consolidate main — 20 November 2026

Integrator branch: `integrate/consolidate-main`; initial remote main `4336587c`.
Scope: the user's requested PR/branch consolidation, current-state rerun, development table and overnight handoff.
The outstanding human acceptance gate remains open; this batch does not accept a new milestone.

- [x] Preserve the five original system-design documentation files with hashes.
- [x] Review 13 initially outstanding PR tips and distinguish unique changes from later replacements.
- [x] Apply committed guard Step 0 and e2e changes; preserve active work in other worktrees.
- [x] Resolve the step-token overlap without losing main's timing tolerance or guard GC protection.
- [x] Reproduce memory durability, acronym filename and question-proof defects; write focused fixes.
- [x] Recover the research-restart and timeout scenarios from the older orchestration PR.
- [x] Draft `TABLE.md` and `CLAUDE_OVERNIGHT.md`.
- [x] Complete focused verification, full suite (3568 passed, 0 failed) and pre-commit gate (PASS); align the two
  e2e pins with step 0's N-5.
- [x] Commit, push and verify all initial PR tips are in main; reconcile remote updates (Ahmad: push to main).
  Main is `11dd422c`, a fast-forward; #33–#42, #66 and #68 show merged, #69 stays open for A8.
- [x] Synchronize the root checkout, restart Voice OS on it (Ahmad's word) and rerun current-source startup and
  deterministic preview.

Evidence: `docs/log.d/2026-11-20-consolidate-main.testlog.md`, `2026-11-20-consolidate-main-sync.testlog.md`
(push, sync and restart) and local ignored
`state/verification/consolidate-main/` in the root checkout. Test runs use the shared pytest lock;
other sessions' runs are not interrupted. Measured: whole suite wall 14:36, peak RSS 1.32 GiB; targeted gate wall 9:46, peak RSS 1.22 GiB (Pylance held
3.4 GiB during the runs, so memory was tight).
Voice, speaker, browser, desktop effects and Stop latency remain MANUAL-PENDING.
