# Batch i1-cloud-disclosure (fix/i1-cloud-disclosure)

- Milestone: Phase C safety fixes before C1.1 (C1 design §9, Q6), the first of five: I-1, words and page text sent to
  cloud models with no question (Ahmad's directive of 2026-11-16: "Ask every time", no standing consent).
- Scope so far: the write-up (`docs/gios/phase-c/I1_CLOUD_DISCLOSURE.md`) and the failing regression tests
  (`tests/test_cloud_disclosure.py`). No production code changes: the batch stops at the implementation approval gate.
- Base: `f9d8455`, the head of PR #59. That PR is not merged: the pre-merge check held it (batch c1-action-registry).
  This branch adds files only, so it merges onto `main` after #59 in either of the ways offered for it.
- Checklist: write-up [x]; failing tests [x] (16 strict expected failures, 3 that pin what must not change); suites
  around the six capabilities [x]; whole suite [x] (`090ec5c`: 2747 passed, 0 failed, 16 xfailed; the commit after
  it changes documents only); independent review [x] (request changes; every finding corrected); re-check of the
  corrections [x] (all resolved; one wrong quotation and five wording notes, fixed in the documents-only commit, not
  re-checked again); Ahmad's implementation approval (D1–D8) [ ]; the fix [ ]; live checks (MANUAL-PENDING, need
  Ahmad) [ ].
- Next: Ahmad's answers to D1–D8 (write-up §9). Not started: I-4, I-5, I-9, I-3, C1.1.
