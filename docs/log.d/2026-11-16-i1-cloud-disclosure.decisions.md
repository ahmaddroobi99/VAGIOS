# Decisions: Phase C, I-1 cloud disclosure (branch fix/i1-cloud-disclosure, 2026-11-16)

Per-batch entry file (instead of editing docs/DECISIONS.md). Before the fix: a write-up and failing tests only.

## 2026-11-16 — I-1 written down before its code, with failing tests

- **Ahmad's word (2026-11-16):** "Ask every time": "Name the cloud provider and disclose what data will be
  transmitted". Before sending user text, selected content, page summaries or other sensitive material to a cloud
  model, five things: identify the provider; describe the data; ask; bind the approval to the operation and payload
  scope; refuse when absent or denied. No standing consent, no new policy engine. Wake-word and approval words change
  only as the fix itself requires.
- **Before production code** he asked for current and proposed behaviour, affected paths, authorization boundaries,
  disclosure risks, regression tests and compatibility effects: `docs/gios/phase-c/I1_CLOUD_DISCLOSURE.md` §1–§7.
- **Proposed (for his approval, D1):** the six capabilities join the mechanism the seven routed capabilities already
  use (`registry.ROUTED`, 2026-11-11). Alternatives considered:
  - a separate consent check inside each handler: a second asking path outside `policy.gate`, which RFC-01 counts
    against;
  - a tier from the switches alone: wrong when no cloud model is ready, and it names no provider (the reason the
    routed seven bind the route, DECISIONS 2026-11-11);
  - a standing switch: refused by Ahmad.
- **Found while writing it** (each in §5 of the write-up, for the fix's PR):
  - `registry.validate` calls a pack's `valid` before it sets the bound route aside;
  - `summarize_it` already has a binder;
  - `open_best` picks through `run_choose`;
  - a schedule refusal says "its files";
  - today's reply "the list itself did not leave this computer" is silent about the words, which did leave.
- **Tests:** `tests/test_cloud_disclosure.py` (safety category). The 13 tests that show the gap are strict expected
  failures counted only on an assertion (`pytest.mark.xfail(strict=True, raises=AssertionError)`), so the suite stays
  green, a broken fixture still fails, and the fix must remove each marker. This is the suite's first expected-failure
  marker; it was chosen over committing red tests, which would break every gate run until the fix. The hands-free test
  asserts only that nothing leaves before an approve, so it holds under any answer to D3.
- **Base:** `f9d8455`, PR #59's head, because #59 is held at its pre-merge check (decisions entry of batch
  c1-action-registry, 2026-11-16) and this write-up builds on its design. The branch adds files and one category name
  only, so it merges onto `main` after #59 whichever way #59 is taken.
- **Not done:** no production code; no PR opened (one opens after #59 merges, so its diff is this batch alone); no live
  check. I-4, I-5, I-9, I-3 and C1.1 not started.
