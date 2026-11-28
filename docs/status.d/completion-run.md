# Batch completion-run (the integrator's own work on integrate/finish-2026-11-22)

- Milestone: the completion run that began 2026-11-25 (Ahmad's brief "complete Voice OS end to end"). This file
  holds what the integrator did on the integration branch itself: the merges of reviewed batches, and the small
  edits a batch handed over because the file was not at its base.
- Merged, each after an independent review with no blocking finding:
  - [x] `fix/integration-green` (08e6ddf9) as 520d5234 on 2026-11-26. Whole suite of 520d5234: 3782 passed, 0 failed.
  - [x] `fix/phase9-reliability` (be944535, batch review-fixes-reliability) as 66cb05fa on 2026-11-27. Review:
    approved with five low or info notes (F1 to F5 of its review), none blocking. They are listed in this batch's
    decisions file with what happens to each.
  - [x] `feat/bridge-challenge` (3e04996b, batch bridge-challenge) as b1741c3b on 2026-11-27. Two independent
    reviews (security and correctness): approved, with low and info notes only (decisions D3).
  - [x] `feat/budget-and-test-guards` (88107254, batch budget-and-guards) as 080bf045 on 2026-11-27. Review (full
    lens): approved with three low notes (decisions D5 of `2026-11-27-completion-run-3`).
  - [x] `docs/first-run` (b655ebb2, batch docs-first-run) as e153b9ea on 2026-11-27. Review (full lens): approved,
    five low wording notes (decisions D11 of `2026-11-27-completion-run-5`).
- Handed over by batches and done here:
  - [x] R8 of the architecture-reliability review (from review-fixes-reliability, whose base had no
    `CHANGELOG.md`): the "Upgrading" section no longer says `state/approvals.jsonl` is only appended to. It names
    the 256,000-byte limit and the one old copy, the new `state/effect_guard.jsonl`, and the submit lines of
    `state/form-drafts.jsonl`.
  - [x] From bridge-challenge (whose base had no such page): `docs/runbooks/bridge-not-paired.md` has the four
    sentences the add-on's options page shows since add-on 0.3.0, with what each means and what to do;
    `docs/SYSTEM_DESIGN_CURRENT.md` names add-on 0.3.0 and the challenge request.
  - [x] From budget-and-guards: `docs/AUTONOMY.md` describes the `spend_cap` setting (what is counted, what the
    person hears, what is not capped).
- The first whole-suite run with budget-and-guards merged (688296d0) had one failure and one error, both from
  that batch's new test helpers meeting the whole suite, neither a product defect: fixed here (decisions D7 and D8
  of `2026-11-27-completion-run-4`). The phrases step of `scripts/test_all.sh` no longer depends on which window
  is in front (D9).
- Independent verification of 820742e3 by three reviewers (the voice-to-action path, reliability, the person's path
  from install to stop) on 2026-11-27: no release-blocking defect, 21 findings, five of them high. Three fix
  batches are being built (first-run, mic-lost, docs-first-run); the rest is planned and listed in the decisions.
- **The candidate is not release-ready: its certification is FAIL** (`docs/VOICE_OS_RELEASE_CERTIFICATION.md`, tested
  commit 4c8b5aa6). The panel's security reviewer found two release-blocking defects, each reproduced by a second
  reviewer: text Voice OS reads can steer the autopilot into commands and searches nobody asked for, and a project
  file's text can reach a cloud model against `cloud_files no`. The fix batch untrusted-steps is started and not
  merged. The automated runs of 4c8b5aa6 that can fail all pass (3857 tests, 0 failed).
- After the run's deadline (20:17 MST on 2026-11-27) Ahmad pasted a directive for a certification with gates. Its
  section 14 allows only an inspection of the existing evidence then, so nothing was tested again and nothing was
  fixed. Five independent readers checked 118 requirement rows against the code of 4c8b5aa6, and four more checked
  the documents written from their rows. Result, in `docs/`: `VOICE_OS_RELEASE_CERTIFICATION.md` (seven gates: six
  fail, live desktop acceptance is pending), `VOICE_OS_ACCEPTANCE_MATRIX.md`, `VOICE_OS_KNOWN_LIMITATIONS.md` (72
  defects, 68 open; 23 of them fail a requirement row), `VOICE_OS_INSTALLATION.md`, `VOICE_OS_USER_GUIDE.md` and
  `VOICE_OS_V1_RELEASE_NOTES.md`. Decisions D13 to D17 of `2026-11-27-completion-run-6`.
- The agents were stopped at 17:00 on 2026-11-27. Built on branches and not merged: review-fixes-security,
  first-run, mic-lost, confirm-forgets, task-history, untrusted-steps. Postponed: stop-anywhere, private-fields.
  Deferred: heard-right. `VOICE_OS_CONTINUATION_REPORT.md` has the state of each and the next steps.
- Not done yet: the other batches of this run are still being built or reviewed (their own status files say where
  each is). Nothing is merged into `main` and nothing is pushed: both need Ahmad's word.
- MANUAL-PENDING: none of the integrator's own. Each merged batch lists its own in its test log.
