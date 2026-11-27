# Decisions — completion-run — 2026-11-27

Branch `integrate/finish-2026-11-22`, the integrator's own entries.

## D1. R8: the changelog's "Upgrading" section says what the log files really do

- Decision: the last paragraph of "Upgrading" in `CHANGELOG.md` is now a list of the five files. It says that
  `state/approvals.jsonl` is moved to `state/approvals.old.jsonl` once it is larger than 256,000 bytes, that
  `state/effect_guard.jsonl` is new and written only while the guard observes or enforces, and that
  `state/form-drafts.jsonl` also holds one "submit" line per press of a submit button.
- Reason: finding R8 of the architecture-reliability review of 2026-11-25. The section said the approvals file was
  "only appended to", which stopped being true when the file got a size limit, and it did not name the two newer
  records. The batch that fixed the other findings (review-fixes-reliability) could not edit the file: it was not
  at its base.
- Checked against the merged code at 66cb05fa: `approvals.TRAIL_LIMIT = 256_000` and the move to `.old.jsonl`
  (`approvals.py`), `approvals.GuardFile` and `authgate.OBSERVED = "effect_guard.jsonl"`, `authgate.require`
  returning before any record when the mode is off, and `forms._keep_submit`.
- Alternatives: leave it for the release documents (they describe the candidate, but the changelog is the file an
  upgrader reads first).

## D2. The five notes of the review of review-fixes-reliability do not block its merge

- Decision: merged as reviewed. What happens to each note:
  - F1 (low: in `devtools.untested_files`, Stop is looked at only inside the file loop, so a walk through folders
    with no files does not look at it) and the deferred item "`patches._risks` passes `ctx.cancel` to
    `untested_files`": one later batch (W4-B dev-workflows owns `patches.py` and `devtools.py`'s callers).
  - F2 (low: wrong times in two rows of that batch's test log): the rows stay as written (the log is append-only);
    the outputs and commits they name are right, and this entry records that the times are not.
  - F3 (low, not confirmed live), F4 (info: three mutations no test catches, each guarding something another check
    already covers), F5 (info: a test fixture whose name says more than it builds): recorded for the same later
    batch; none changes what the person meets.
- Reason: the reviewer's verdict was "approve with nits", every item of the batch met its requirement on the real
  paths, and 13 of 17 mutations were caught.
- Evidence: `state/verification/mission-2026-11-25/review-fixes-reliability/review-r1-full.json`.
