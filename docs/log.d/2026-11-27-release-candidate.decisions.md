# Decisions — release-candidate — 2026-11-27

Branch `docs/release-candidate` from `integrate/finish-2026-11-22` = `520d5234`. The seven release documents of
`docs/release/`, written by three writers in turn (parts A, B and C) from 2026-11-26 08:02 MST to 2026-11-27.
Notes: `state/verification/mission-2026-11-25/release-docs/` (main checkout).

## D1. All seven documents describe `520d5234`, although the integration branch moved on

- Decision: every document describes `520d5234` (the integration head when part A wrote, with its green whole-suite
  run `verify-520d5234/`). What was merged after it (W2-0b at `66cb05fa`, W2-C at `b1741c3b`, W2-F at `080bf045`, and
  the integrator's commits up to `35652896`) is listed under "Not in this candidate yet", never mixed into the
  figures.
- Reason: a document's figures must come from one commit's evidence. `688296d0` failed its run (1 failed, 1 error)
  and `35652896` had no result when part C started (it passed at 15:45, 3857 passed, after both of part C's documents
  were written; they now say so); `820742e3` is green but the later merges are not in it. The batches still in
  progress will move the head again.
- Alternatives: move all seven to `820742e3` (part A's two would be redone and still be overtaken the same day);
  describe the moving head (figures without one run behind them).
- Evidence: `release-docs/checkpoints.md`; `verify-<sha8>/progress.log` of each head.

## D2. The closure matrix is generated, not written by hand

- Decision: `REQUIREMENTS_CLOSURE_MATRIX.md` is the output of `release-docs/closure_matrix.py` (inputs `plan/rows.json`,
  `plan/WAVES.md`, `release-docs/closure_overrides.json`, the worktree); a refresh edits the overrides and runs it.
- Reason: 775 rows; a hand-made table would not survive the next merge. The script refuses a cited test or commit
  that does not exist.
- Evidence: `release-docs/gen-A2.txt` (`"rows": 918, "in_scope": 775, ... "problems": 0`).

## D3. Findings of the panel on `820742e3` are reported for `520d5234` only where the files are the same

- Decision: `FINAL_PROJECT_REPORT.md` lists the panel's high findings (C1/A1, A2, D1, D2) as unresolved in the
  candidate, because the source files they name are unchanged between `520d5234` and `820742e3`
  (`git diff --stat 520d5234 820742e3`; `listen.py` changed only in `capture_devices`).
- Reason: the panel read a later commit; a finding transfers only when the code it read is the candidate's code.
- Alternatives: leave them out as "found on another commit" (hides known high findings from the owner).

## D4. The release checklist adds no new live procedure

- Decision: `RELEASE_CHECKLIST.md` §3 points each live test at an existing check (HW-x.y, the RC1 checklist's 6.1 and
  6.2), with its expected result from that check's pass line. The one test with no check id (the speakers) is named
  as such. Where no procedure exists (Stop-to-last-effect timing, a real reboot), the page says so instead of
  inventing one.
- Reason: the checks were written against the code and phrases; a new procedure written today would be untested.
- Evidence: `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`, `docs/aios/FINAL_ACCEPTANCE_MATRIX.md` "What the results decide".

## D5. Rollback and backups for this candidate

- Decision: the merge is proposed with `--no-ff`, so one `git revert -m 1` undoes it (`docs/aios/RC1_ROLLBACK.md`
  §2); the state backup goes to `~/voice-os-backup`, not `/tmp` as the RC1 checklist had it, because test 9 restarts
  and `/tmp` is cleared at boot.
- Evidence: `main` 19b68814 is an ancestor of `520d5234` (`git merge-base --is-ancestor`), so a plain merge would be a
  fast-forward with no merge commit to revert; no `SCHEMA` or `FORMAT` constant changed between the two
  (`git diff 19b68814 520d5234` of `taskstore`, `contextstore`, `contracts`, `autopilot`, `schedules`).

## D6. The batch records live with the last writer

- Decision: part C writes this file, its test log and `docs/status.d/release-candidate.md` for all three parts.
- Reason: the brief gives the records to the last writer; one batch, one set of entries.
