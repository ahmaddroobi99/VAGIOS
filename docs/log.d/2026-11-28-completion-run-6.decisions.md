# Decisions — completion-run-6 — 2026-11-28

Branch `integrate/finish-2026-11-22`, the integrator's entries after the documents commit 9060e6b5. It continues
`2026-11-28-completion-run-5.decisions.md`.

## D39. Two more batches were reviewed and approved the same evening, and are merged

- What changed since D33 and D36: after the documents were in `main` (pull request 72, `main` = d84c8335) there
  were 95 minutes left, so one workflow of three agents was started for the two batches that were closest to
  done: an independent review of `fix/quit-cleanly`, and the rest of after-merge-pins' build followed by its
  review. Both reviews approved in their first round, 30 minutes later.
- `fix/quit-cleanly` (c3546d6a) is merged as 1f0a38a7. Its reviewer undid each fix in a clean copy and saw its
  test fail (9 of 9 mutations), and found no authorisation, privacy or fail-open hole. One conflict, the category
  lists of `scripts/test_report.py`, resolved as the union; `panel.py` and `__main__.py` merged with
  `feat/stop-anywhere` by git, and the suites of both batches pass together.
- `test/after-merge-pins` (866776ac) is merged as 868e4445: tests, test tooling, and one line of
  `taskexport.py` that withholds a step whose capability is no longer registered. Its reviewer's four mutations
  each made a new test fail.
- D33 said that no further batch could be merged and verified before the run's end. It was written at 19:09 with
  a review round taken as 35 to 45 minutes and two rounds as usual; these two reviews needed one round. The
  merge follows the same rule as every merge of the day: an approving independent review, then the whole suite
  on the merged head before anything goes into `main`.

## D40. The review's finding F1 does not hold the merge back

- F1 (medium, shown by a probe): at Quit only a helper's first process is waited for, so a child in its group that
  ignores the signal stays alive when the first process ends on the signal. The reviewer left it non-blocking:
  the case the requirement names is met and tested, nothing got worse, and Stop has the same limit before the
  batch. It added: "If the owner wants 'kill what is left' taken literally, treat F1 as blocking."
- Decision: merged, with F1 recorded as an open defect of medium severity (N-run-17 in the evidence folder;
  `docs/KNOWN_LIMITS.md` 2.5). The defect C2 is therefore partly closed, not closed. The batch removes the larger
  part of C2 and four other defects, and holding all of it back for an edge that exists either way would leave the
  running build worse. The fix the reviewer describes needs its own review round.
- Also recorded as open: F2 (the first audit record after a torn last line is lost; older than the batch), F3 (a
  helper started in the very moment of quitting; from reading the code, not shown), F4 (the wording of the
  window's refusal), and that `./voice-os stop` says "not running" while `./voice-os listen` runs.

## D41. The documents say what was merged after they were generated

- The specification and the release report describe 0f1412d3, the commit three readers checked. A second full
  check of the merged head may not fit before the run's end at 21:40, and a document must not say that
  quit-cleanly is unmerged when it is in the same commit. So both documents carry a dated note at their top that
  names the two merges, says that the tables below were not re-checked, and names the defects and rows the merges
  are meant to change. The README's paragraph on where the work stands says the same.
- The counts in the specification moved without a new check: rows whose defect now has its fix merged count as
  "in progress" instead of "blocked" (16 and 1, before 11 and 6), and the three open points of the new review are
  in the defect list (55 open, before 52). The 17 failing rows are the readers' verdicts at 0f1412d3, unchanged.
- The runbook for a missing recognizer quoted the window's old sentence; it now quotes the new one.
