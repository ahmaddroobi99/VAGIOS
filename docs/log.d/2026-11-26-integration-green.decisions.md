# Decisions — integration-green — 2026-11-26

Branch `fix/integration-green` from `integrate/finish-2026-11-22` = 1dccb53b.

## D1. The unreadable-answer test holds a grant; the guard is not relaxed

- Decision: `tests/test_ws_models.py::UnreadableAnswerSentTests::test_an_unreadable_answer_is_a_problem_and_was_sent`
  runs under `tests/grants.py::with_grant("cloud_send")`.
- Reason: the test builds a `CloudModel` and calls `ask` itself, outside the runtime. Since GATE-3 A9 the effect guard
  is enforced in the test session, so `llm.CloudModel._ask_model` refuses a send with no live grant, which is the
  product's intended behaviour. The test came from another batch (3f43cd26) written before the two met.
- Alternatives: exempt the test or the primitive from the guard (weakens the guard for one test); drive the test
  through a whole scenario (it pins `CloudModel.ask`'s own answer, which a scenario does not show).
- The same two lines are approved for any batch of this run whose base has the failure and whose gate selects the
  file (W2-F, W2-A): identical lines merge cleanly.
- Evidence: `state/verification/mission-2026-11-25/verify-1dccb53b/test-all/suite.log` (18 subtest failures, all
  `Unauthorised: llm.CloudModel._ask_model: cloud_send without a live grant`); this batch's test log.

## D2. The sixth failure of `voice-os check` gets a runbook; the ratchet moves from five to six

- Decision: a new page `docs/runbooks/host-not-read.md` for `Tier: none (the CPU model could not be read)` and
  `Tier: none (the memory total could not be read)`; `docs/runbooks/README.md` lists it and says four pages make
  `check` exit 1; `tests/test_release_docs.py` pins six failure branches, asserts the sixth is `host.tier is None`,
  and holds the page's words in `OTHER_FAILURES` with `src/voice_os/sysinfo.py`, where the words are written
  (`_check` prints them through `sysinfo.host_lines`, so they are not in `_check`'s own source).
- Reason: the ratchet did what it was written for: `_check` gained a failure (the host tier, a4fb403b) with no page.
  The fix is the page, not a lower count.
- Alternatives: make "no host tier" a warning instead of a failure (a behaviour change of a reviewed batch, and
  aios-spec CAP-0001 asks for exactly one tier); raise the count without a page (defeats the ratchet).
- Evidence: this batch's test log.
