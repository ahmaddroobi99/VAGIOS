# Batch integration-green (fix/integration-green)

- Milestone: the completion run of 2026-11-25/26. Base `integrate/finish-2026-11-22` = 1dccb53b. Tests and documents
  only: no product code changes.
- What: the first whole-suite run of the integration head (1dccb53b, 2026-11-26 08:09 MST) had two failing tests
  (19 failures with subtests), both from batches that were each green alone and met for the first time on the
  integration branch:
  - [x] `tests/test_ws_models.py::UnreadableAnswerSentTests::test_an_unreadable_answer_is_a_problem_and_was_sent`
    asked a `CloudModel` with no grant; the effect guard, enforced in the test session since GATE-3 A9, refused the
    send. The test now holds a `cloud_send` grant (`tests/grants.py::with_grant`), like every test that drives an
    effect primitive directly.
  - [x] `tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook` counted six failures in
    `_check` where the runbooks covered five: the sixth is "no host tier" (`host.tier is None`, added with the host
    lines of `voice-os check`). It has its page, `docs/runbooks/host-not-read.md`, the index lists it, and the test
    pins six with the page's words.
- Not done here: nothing else was failing. The page's "Confirm" step is MANUAL-PENDING (not run by breaking `/proc`).
- Next: merged into the integration branch by the coordinator; the whole suite runs there again.
