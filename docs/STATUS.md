# Status

Updated: 2026-11-09 01:24 UTC (2026-11-08 Vancouver).
Current milestone: **M8.1, bound steps and safe stop — part 2 automated implementation verified; acceptance gate**.

## Resume here

- Worktree: `/home/ahmad/Desktop/OS/.claude/worktrees/p8-contract`, branch `feat/p8-contract`.
- Source commit: `679b436` (`feat(runtime): bind approvals to canonical action contracts`).
  Inherited digest fix: `ad661c1`; original main base: `4b3efc8`. Documentation follows in a separate commit.
- Main advanced to `b6d6c64` during this session and contains separate uncommitted observed-context edits,
  including overlapping contracts/registry/packs and state documents. Preserve those edits; this branch has
  not been merged or pushed. Do not overwrite main's STATUS with this worktree's record.
- Existing untracked `models` symlink is preserved and excluded from commits. Use the main checkout's single
  `.venv`; the worktree has none. No application/service was restarted.

## Verified implementation

- [x] Roadmap Task 2: one required-field Capability contract; callbacks preserved; private failed records
  sanitized; argument refusal details; archive/installer tier 3; actor-only steps refused in plans; catalog regenerated.
- [x] Roadmap Task 5: target-kind identity/revalidation, process lifetimes and exact app-process sets, Bridge tabs,
  repository/file identities, form content snapshot, editor workspace verification, profile ownership checks.
- [x] Approval covers the prepared ActionSpec and preview digest; actual bound specs persist before approval/run.
- [x] All six independent-review findings have regression coverage and are fixed in the final suite.
- [x] README run/configure/disable/uninstall guidance and acceptance checklist updated; diff reviewed.
- [ ] Live desktop, form, Firefox Bridge, microphone/Stop and coding-agent acceptance confirmed by Ahmad.
- [ ] Integration reconciled with main's concurrent work. M8.1 is not accepted; do not enter M8.2.

## Evidence and measurements

- Full run: **1840 passed, 5549 subtests, 0 failed/errors/skips**, 184.40 s; one existing PyGI warning.
- `python -m mypy --strict src`: clean, 118 source files. `python -m ruff check src tests scripts`: clean.
- Catalog check: current, 142 registry entries; contract tests include the separate install entry (143 total).
- Headless probe, 5 processes / 748 phrases: import 0.257 s; Actor setup 0.9 ms; planning median 307.6 µs,
  p95 443.5 µs, max 1472.8 µs; sampled RSS 39.4 MiB.
- Full-suite runner only: peak RSS 516760 KiB, CPU 24%, user/system 40.54/5.16 s, wall 186.43 s.
  Live application idle/peak RSS, CPU and spoken Stop latency: MANUAL-PENDING.
- Commands, intermediate failures and final outputs: `docs/TESTLOG.md`; review ledger: `PHASE8_M8_1_PROGRESS.md`.
  Raw logs: main `state/backups/program/p8-contract-resume/`, final `full-4.log` / `full-4.xml`.

## Gate / next step

Keep the branch available for review while main's overlapping work is reconciled, then complete the numbered
human checks in `docs/PHASE8_M8_1_ACCEPTANCE.md`. Await `approved` for the selected integration/live-test path.
After the owner closes the existing app, the proposed worktree launch command is:
`PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os` (from the worktree).

Limits retained: no installs/downloads, sudo, new services, live desktop/microphone driving, new external APIs,
or deletion of user content. Older stored specs require a fresh plan; history is retained. Without Bridge,
identical-title tab identity is unavailable. The separate Phase 7 form effect-verification issue remains open;
this slice binds observed form content, whose existing read limits still apply.
