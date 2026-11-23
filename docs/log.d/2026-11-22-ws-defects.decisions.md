# Decisions — ws-defects — 2026-11-22

Branch `fix/ws-defects` from `test/ws-gap-coverage` 31dceef0 (which is `main` 19b68814 plus the WS gap tests), worktree
`.claude/worktrees/ws-fix`. Brief: fix the product defects the WS gap tests found (docs/verification/2026-11-21/
WS_GAP_MAP.md, Defects D1-D3, and observations O-7 and O-4), test first, one commit per defect (D1 with O-7).

## D1. A reply that is not a chat-completion object is an answer that could not be read (WS07-D1, O-7)

- **Decision:** `llm.CloudModel._ask_model` reads the body inside the request's `try` and parses it after it
  (`_json_object`): a body that is not UTF-8 JSON, or JSON that is not an object (a list, null, a number), is
  `Answer(problem="<provider> sent an answer I could not read.")` with `sent` True, HTTP code 0, and "unreadable" in
  the usage log. Inside an object, `choices` that are not a list, a first choice or `message` that is not an object,
  and `usage` that is not an object are taken as absent, so such a body is "<provider> returned no answer." as `{}`
  and `{"choices": "none"}` already were; a token count that is not a whole number counts 0 (`_count`). The
  prompt-only path (`_ask_prompt`, Developers Digest), which `_ask_model` hands the request to, had the same two
  faults and is read the same way.
- **Fall through and consent:** code 0 is what a timeout returns, so `CloudModel.ask` asks none of the provider's own
  fallback models and `ModelChain.ask` moves to its next member, once: no new path. `ModelChain`, `consent.Gated`
  and `bound_model` are unchanged, so the providers asked are the ones the person's consent already covered, and
  Stop is checked before each as before (`budget.check()` is untouched).
- **`sent`:** True for an unreadable body (the request left and the provider answered). Before, a body that was not
  JSON reached the network branch and `may_have_left(JSONDecodeError)`, which is True too: the consent record does
  not change; only the words do (O-7).
- **Words (O-7):** "<provider> sent an answer I could not read." beside the existing "<provider> returned no
  answer." and "<provider> did not answer in time.". No test pinned the old words for this case (`grep -rn "could
  not reach" tests/`: none), so no test was changed for them. The usage log's problem word for it is "unreadable"
  (only `llm.py` usage lines show it, as "failed (unreadable)"; no test pins "unreachable").
- **Local model:** `assistant.LocalModel.ask` read `reply.get("message")` the same way; it is reachable, because
  `models.http_fetch` returns whatever JSON the server on this computer answers. A reply that is not an object is
  "The local model sent an answer I could not read." (sent True, no metrics of the reply); a `message` that is not
  an object is "The local model returned no answer.". The test found one more fault there: a `null` reply was taken
  for "no exception" (`reply is None`) and came back as an empty answer with no problem, which `ModelChain.ask`
  takes as answered; the branch now tests the problem, not the reply. A local reply's token counts that are not
  numbers (`int(...)` in `LocalModel.ask` and `models.ModelManager.record`) and `/api/tags` answered with something
  that is not an object (`models.ModelManager.installed`) still raise: left as they are (the server is on this
  computer only; a change to voice_os.models is outside this fix), listed in the status file's findings.
- **Alternatives:** catch AttributeError around the parse (would hide other faults and still say nothing true);
  treat a malformed body like 503 so the provider's own fallback models are asked (more requests than a timeout
  makes, and a change to which models are asked).

## D2. The time-limit reply says the steps done and every step not run (WS05-D2)

- **Decision:** the `MAX_SECONDS` branch of `Orchestrator._run` returns, as the long-task budget branch just above it
  does, the steps done first and then every step from the one it stopped before: `" ".join([*done, "I stopped before
  step N: the task ran longer than 5 minutes. I did not run: <steps[N-1:]>."])`. The branch's own sentence is kept
  word for word (the budget path's "of <total>" and "because" are not taken over: no change beyond the fix).
- **A test changed:** `TaskTimeLimitTests.test_a_task_past_its_time_limit_runs_no_further_step_by_itself` pinned the
  reply's start (`startswith("I stopped before step 2: ...")`); the step done is now said before that sentence, so the
  line asserts the sentence with `assertIn`, and the new test
  (`test_the_time_limit_reply_names_every_step_it_did_not_run_and_the_steps_done`) pins the whole reply exactly:
  step 1's own reply, the sentence, and both steps not run. Nothing else in the old test changed.
- **Alternatives:** say the step done after the stop sentence (keeps the old start, but in the other order from the
  budget path, which the brief asked to be consistent with).
