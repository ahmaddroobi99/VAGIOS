# Autonomous 20-hour mission: how to resume

Read this after any interruption (usage limit, context loss, a killed process, a restart). It is updated with
`docs/AUTONOMOUS_20H_PROGRESS.md`. Do not assume a job listed here is still running: check it.

## State at the last update (2026-11-08 17:05 MST)

1. **Last completed task:** P7-01, the Phase 7 acceptance documents (`9d27efa` on `docs/p7-acceptance`, not yet in a
   pull request).
2. **Current tasks:** SEC-01 (re-verification of the 45 findings), SEC-02 (consequential-action sweep and review of
   merged slices, with the performance baseline and `docs/NEXT_DEVELOPMENT_BASELINE.md`), SEC-05 (form submit),
   P8-01 (M8.1 part 2).
3. **Last verified commit:** `main` = `origin/main` = `4b3efc8`; full suite 1741 passed, 0 failed on its tree.
4. **Uncommitted changes:** `docs/next-cycle` holds this file, the plan and the progress log (committed at each
   update); the agents' worktrees `feat/p8-contract` and `fix/p7-form-submit` change as they work. Old worktrees with
   uncommitted work from 2026-11-03 are snapshotted in `refs/checkpoints/2026-11-08T1646/*`.
5. **Active worktrees:** `.claude/worktrees/p8-contract`, `p7-form-submit`, `p7-docs`, `next-cycle`; the rest are
   historical and kept.
6. **Test status:** green at `4b3efc8`; slices run targeted tests under the lock.
7. **Unresolved failures:** none known in the suite. Open: the 45 findings (being re-verified) and whatever SEC-02
   confirms.
8. **Next authorized action:** land P8-01 and SEC-05 after review, then the S0/S1 fix batches.

## Safe resume procedure

1. `cd /home/ahmad/Desktop/OS && git fetch -q origin && git status --short && git log -5 --oneline && git worktree list`.
2. Check Voice OS: `pgrep -af '^/home/ahmad/Desktop/OS/.venv/bin/python -m voice_os'` (one process, started from the
   main checkout). Do not signal it except in the restart procedure below.
3. Check each running slice: `git -C .claude/worktrees/<slice> log --oneline main..HEAD` and `git -C ... status`;
   commit an agent's cut-off work as a `wip(...)` commit on its own branch, never into `main`.
4. Read the workflow journals: `/home/ahmad/.claude/projects/-home-ahmad-Desktop-OS/<session>/subagents/workflows/<run>/journal.jsonl`
   (one `result` line per finished agent). Durable records: `state/backups/2026-11-06-phase7/reverify/` (SEC-01),
   `state/backups/program/security/` (SEC-02), `state/backups/program/<slice>.md`.
5. A workflow cut off by a usage limit is resumed with the same script and `resumeFromRunId` (finished agents replay
   from cache). Never work around a usage limit or an authentication prompt.
6. Integration in this mission is local: a reviewed slice is merged with `--no-ff` into `integrate/aios-20h`
   (worktree `.claude/worktrees/integrate-20h`), then the full suite under `flock state/pytest.lock`, `mypy --strict
   src` and `ruff check src tests scripts` run there. Merging into `main` and pushing are Ahmad's in this mission (the
   permission system refused the merge of pull request 21 at 17:12; it is not retried). Pull request 21 is open.
7. Restart Voice OS only after a merge that changes `src/`: note the pid, `kill -TERM <pid>` (the clean stop; the log
   says "stopped: signal SIGTERM"), wait for it to exit, then start it from the main checkout as before:
   `cd /home/ahmad && setsid -f /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os` (cwd `/home/ahmad`, `DISPLAY=:0`;
   a start from a terminal inherits that terminal's AppArmor label, so media checks may want one restart from the menu
   by Ahmad). Check the new pid, the window and `state/panel.log` for tracebacks. Recovery if the new build does not
   start: `git worktree add /home/ahmad/Desktop/OS/.claude/worktrees/rollback <previous main>` and start that build with
   `PYTHONPATH=<that worktree>/src setsid -f /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os` (its state is then the
   worktree's own), and report it; `main` itself is never reset without Ahmad.
8. Update `docs/AUTONOMOUS_20H_PROGRESS.md` and this file, then continue with the plan's order of work.
