# Decisions — budget-and-guards — 2026-11-26

Branch `feat/budget-and-test-guards` from `integrate/finish-2026-11-22` = 1dccb53b. Section "W2-F budget-and-guards"
of the completion run's plan (`state/verification/mission-2026-11-25/plan/WAVES.md`).

## D1. A reply that is cut short is a model that could not be reached (review finding R2)

- Finding: `http.client.HTTPException` (IncompleteRead from `read()` when the connection closes before the body
  ends; BadStatusLine and LineTooLong from the opener, which urllib does not wrap) is no `OSError`, so it left
  `CloudModel._ask_model` and `_ask_prompt`, and `assistant.LocalModel.ask` (over `models.http_fetch`), uncaught,
  went through `ModelChain.ask`, and the spoken question ended in an exception: no answer, no next provider, no line
  in the usage log or the local model's metrics.
- Decision: each member contains it where it already contains `OSError` and `ValueError`. A cloud provider: the usage
  log says "unreachable", the problem is "I could not reach <provider>. Check the network.", `sent` is true
  (`may_have_left`: only a refused connection or a name that did not resolve proves a request never left). The local
  model: "The local model server stopped answering.", `sent` true, the metrics line written, as its neighbour
  `OSError` is. `ModelChain.ask` then moves on to the next member as for any other problem.
- `src/voice_os/assistant.py` is outside this section's file list: the coordinator's written yes of 2026-11-26 17:04
  (`state/verification/mission-2026-11-25/budget-and-guards/coordinator-answer-2.md`) allows exactly `import
  http.client` and the exception added to that one clause of `LocalModel.ask`.
- Alternatives: a catch in `ModelChain.ask` for any member that does not contain it (the first draft of this batch;
  dropped: with every member containing it the catch is dead code, it would have added a spoken sentence of its own,
  and a bare `LocalModel` asked outside a chain, `llm.files_model` with `cloud_files no`, would still have raised);
  catching `Exception` (it would hide a defect of ours as a network problem, and `Cancelled`, which Stop raises
  through the chain, must keep passing).
- What the person meets: after a connection lost in the middle of an answer, the next model's answer where there was
  none; with no model left, the sentence about the network or the local server where there was an error.
- Evidence: the test log, rows for R2.

## D2. One test outside the batch's files gets a grant (the integrator's fix, by the coordinator's written yes)

- What: `tests/test_ws_models.py::UnreadableAnswerSentTests::test_an_unreadable_answer_is_a_problem_and_was_sent` is
  decorated `@with_grant("cloud_send")` (two lines: the import and the decorator). Nothing it asserts changes.
- Why here: the test asks a `CloudModel` with no grant, and the effect guard, which enforces in the test session,
  refuses that request. It failed in the whole-suite run of the base 1dccb53b (18 subtests; the test and the guard
  came from two batches that met on the integration branch). `scripts/gate.py --targeted` runs that file for every
  change to `voice_os.llm`, so no commit of this batch could pass the gate without it.
- Authority: the coordinator's written answer of 2026-11-26 08:13
  (`state/verification/mission-2026-11-25/budget-and-guards/coordinator-answer-1.md`): the same two lines go onto the
  integration branch, so the two merge cleanly. It is a commit of its own and no part of this batch's items.
