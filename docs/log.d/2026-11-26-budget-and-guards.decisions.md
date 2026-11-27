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

## D3. No test reaches the network (next-steps C-6; detailed-b NFR-012, guard part)

- Decision: `tests/conftest.py` adds an audit hook (PEP 578, `sys.addaudithook`) in `pytest_configure`, before any test
  module is imported. While the run lasts it refuses, before anything leaves, `socket.connect`, `socket.sendto` and
  `socket.sendmsg` to an address that is not this computer (loopback, the unspecified address, `localhost` and this
  computer's own name; a Unix socket is always allowed; any other family, such as netlink, is refused) and every name
  lookup (`getaddrinfo`, `gethostbyname`, `gethostbyaddr`) of a name that is not this computer's. The refusal is the
  error an offline machine gives (`ENETUNREACH`, `EAI_NONAME`), and the test it happened in fails at its teardown
  whatever the code under test did with the error (`_no_network`); what is refused after the last test fails the
  session (`_network_guard`).
- Alternatives: wrapping `socket.socket.connect` as `tests/benchmark_suite.py` Network does (the requirement row's
  proposal): it misses `sendto`, `connect_ex` and name lookups, and code that holds the original method; the audit
  hook sees every one of them in C. A plugin outside conftest.py: the guard must hold in every run, the gate's and
  the integrator's alike.
- Not seen: what a process a test starts does (its own interpreter has no hook); the e2e sandbox and the benchmark keep
  their own guards. An audit hook cannot be removed, so the guard does nothing unless `on` (a copy of conftest.py that
  `tests/test_session_temp.py` configures turns its own off in `pytest_unconfigure`).
- Proof: `tests/test_suite_guards.py::NetworkGuardTests` runs an inner pytest over a copy of conftest.py (as
  `tests/test_session_temp.py` does) whose probe holds its own backstop hook, so nothing leaves this computer even
  where the guard is missing (the red run shows the backstop catching all three). No test of this branch's targeted
  run reached the network; the whole suite with the guard is the integrator's run.

## D4. No test module changes the repository's state/ (p7-p8 NFR-006.2)

- Decision: an autouse module fixture in `tests/conftest.py` lists `voice_os.paths.STATE` (as the session starts) with
  each entry's size and modification time, before and after each test module, and fails the module that left a
  difference: an entry that came, went, or changed size or time. `state/pytest.lock`, which every pytest run on this
  machine is started under, is left out (and the folder's own time with it when only the lock file came or went).
  `VOICE_OS_TEST_STATE_GUARD` names another folder, for the guard's own inner run only.
- Alternatives: an audit hook on writes (as the e2e sandbox does): it would also see a write that put a file back as
  it was, but it costs a check on every `open` of the run and misses another process's writes, which the listing sees;
  per test instead of per module (the requirement row asks for a module guard; a listing per test costs more and a
  worktree's state/ is usually absent, so the listing is cheap at any scope).
- Limits: the listing cannot tell a test's change from another process's: Voice OS running from the same tree changes
  it too, so the suite runs from a worktree or a clean export (`scripts/test_all.sh` exports one with its own empty
  state/). A change that keeps the size and the time to the nanosecond is not seen.

## D5. A per-day spend cap per provider (detailed-b LLM-004, NFR-012 cap part; aios-spec AIOS-G3)

Written before the code (the project's rule of 2026-11-16): the cap changes which model answers and adds a sentence
the person hears.

- Old behaviour: config/agent.txt has no spend setting. Every provider with a key is asked in the chain's order
  whatever it cost today; the usage log (state/logs/model-usage.jsonl) records each request's reported cost
  (`cost_usd`) or credits (Developers Digest), and "model status" says today's total, but nothing ever acts on it.
- New behaviour: a line `spend_cap <provider> <amount>` (dollars of the provider's own reported cost; credits for
  the credit-priced provider, devdigest) caps that provider for the day. No line, no cap: every reply is what it is
  today. The cap is checked in `CloudModel.ready()`, so every reader of "who answers now" (`label`, `cloud`,
  `status`, `route_label`, the consent question) names the model that will really be asked: once the day's spend in
  the usage log (this provider's lines of today, including the turned-over older file) has reached the amount, the
  provider is not ready and the chain asks the next one, as for a provider out of credit. That moment writes one
  usage-log line per provider per day (`"problem": "spend cap"`, cost 0, not counted as a request) and keeps one
  sentence, "<provider> reached today's spend cap of <amount>, so the next model answers until tomorrow.", which
  `llm.cap_notices` hands over once ("" after); a restart on the same day finds the line and says nothing again. The
  next day (a new date) the provider is asked again. "model status" says the cap is reached, and so does the chain's
  problem when no model answers. `ready()` is called several times a turn: the log is read once, then only the bytes
  added since (`llm.DaySpend`).
- What the cap does not do: it is checked before a request, so one request may go past it (the cost is known only
  from the reply); free tiers report cost 0, so a cap above 0 never stops them; `spend_cap <provider> 0` means the
  provider is not asked at all. With telemetry off (`restricted.quiet`, `usage` is None) there is no log to read: no
  cap and no notice. A line that is not exactly `spend_cap <provider> <non-negative finite number>`, with a provider
  of voice_os.llm.PROVIDERS, makes the file read CLOSED and `settings_problem` names it (fail closed: a cap the person
  wrote and that cannot be read must not let spending run unbounded; with the file CLOSED no cloud model is asked). A
  mistyped provider is refused, not dropped, since it would leave the provider meant without its cap. `spend_cap` is
  one of `report.KNOWN_SETTINGS` and the strict reader (`_unreadable`) refuses a bad cap line, as every unreadable
  line; `_read` keeps the caps apart from the other settings (one per provider, a later line for the same provider
  replaces an earlier one). `report._spend_cap` imports `llm.PROVIDERS` inside the function, because `voice_os.llm`
  imports `voice_os.report` at module level. No amount is set in config/agent.txt (the amounts are Ahmad's); only
  its comment lines document the setting.
- What a cap counts: the cost the provider reports in its reply (`cost_usd`; OpenRouter reports one, the free tiers
  report none, logged as 0.0), so a provider that reports no cost never reaches a cap above 0. Developers Digest
  reports credits, not dollars (`creditsSpent`, `balance`): its cap counts credits (`spend_cap devdigest 20`).
- Outside the section's files: `tests/test_consent_fixes.py`, one assertion only (its pin of `KNOWN_SETTINGS` minus
  the sharing settings gains `"spend_cap"`), by the coordinator's written yes of 2026-11-26 19:20
  (`state/verification/mission-2026-11-25/budget-and-guards/coordinator-answer-4.md`); the other half of that test
  (the other spellings read the same) is pinned in `tests/test_spend_cap.py`. `docs/AUTONOMY.md`, which describes
  the settings of config/agent.txt, is not in the section's files: the sentence for `spend_cap` is left to the
  integrator.
- Alternatives: a cap per OpenRouter account rather than per provider name (openrouter, openrouter-free and
  openrouter-pro share one key): the requirement says per provider, and the usage log keeps the provider name; a
  monthly cap (the requirement row asks per day); the notice as an `Answer.notice` field (every caller of `ask`
  would have to honour it; the coordinator's answer 3); reading the whole log on every `ready()` (too slow, several
  calls a turn).
- Regression tests: `tests/test_spend_cap.py::CapTests::test_a_reached_cap_is_said_once_and_the_chain_moves_on`,
  `::test_no_cap_line_changes_nothing`, and the other tests of that file (settings, credits, telemetry off, status,
  the chain's problem, the next day, a restart, reading only what is new).
- Authority: the section W2-F of the run's plan; the coordinator's answer 3
  (`state/verification/mission-2026-11-25/budget-and-guards/coordinator-answer-3.md`) for how "say so once" reaches
  the person (the spoken part is D6, a commit of its own).

## D6. The actor says a reached spend cap once (the spoken part of D5)

Written before the code (the project's rule of 2026-11-16): a sentence the person hears.

- Old behaviour (after D5 alone): a provider that reached its cap is skipped and "model status" says so, but nothing
  is said unless the person asks; the sentence `llm.cap_notices` holds is never spoken.
- New behaviour: `ptt.Actor.accept()` takes the pending cap sentences of its agent model (`llm.cap_notices` over
  `runtime.agent_model`: its members and its routes) into the notice it already says once before a reply
  (`self.notice`, until now the state files set aside at start). The reply of the turn in which the cap was found
  reached starts with "<provider> reached today's spend cap of <amount>, so the next model answers until
  tomorrow."; the next reply does not. `accept()` reads no file for this: it only takes a string the chain already
  holds. With no `spend_cap` line, or with telemetry off (`restricted.quiet`), there is nothing to take and every
  reply is what it was.
- `src/voice_os/ptt.py` is outside the section's files: the coordinator's written yes of 2026-11-26 19:07
  (`state/verification/mission-2026-11-25/budget-and-guards/coordinator-answer-3.md`) allows only `Actor.accept()`
  (the lines from `if self.notice:`) and the import it needs, line-neutral (ptt.py's budget is 1822 lines,
  `tests/test_size_budget.py`). Done as: `llm` added to the existing `from voice_os import consent, fuzzy, questions`
  line (no import cycle: `voice_os.autopilot`, imported by ptt.py at module level, already imports `voice_os.llm` at
  module level, so ptt.py's lazy `from voice_os.llm import for_purpose` inside `_write_here` was never needed against a
  cycle), and the two lines `if self.notice:` / `notice, self.notice = self.notice, ""` replaced by two lines that
  join the start-up notice and the cap sentences and clear the first.
- Alternatives: an `Answer.notice` field (refused by the coordinator: every caller of `ask` would have to honour it);
  the runtime saying it (runtime.py is not ours).
- Regression tests: `tests/test_spend_cap.py::SpokenTests::test_an_actor_says_the_cap_at_the_start_of_one_reply_and_not_the_next`,
  `::test_an_actor_with_telemetry_off_has_no_cap_to_say`; `tests/test_size_budget.py` and `tests/test_consent_fixes.py`
  run by hand before the commit (the gate's targeted run does not pick tests that read source as text).

## D7. Which registered capabilities no test runs on a fake: a ratchet (detailed-b NFR-006)

- Finding: every capability states its whole contract (tests/test_capability_contract.py), and the gateway sentinel
  wraps every capability's run in the runtime's suites (RFC-01 T6), but it counted calls, not names: nothing said
  which registered capabilities no test runs.
- Decision: the sentinel records the name of each capability whose run it saw called (`Sentinel.names`, gathered over
  the session in `tests/gateway_sentinel.py` `RAN`). `tests/test_capability_coverage.py` holds `NEVER_RUN`, the
  registered capabilities (`voice_os.registry.CAPABILITIES`, the packs' included) that the T6 suites do not run
  today. At the end of a run that went through every T6 suite whole (no `-k`, `-m`, `--deselect`, test id or
  `--maxfail`), `tests/conftest.py` judges the record (`coverage_problems`): a registered capability neither run nor
  on the list fails the run (it lost its test), and so does one on the list that ran (take it off: the list only
  shrinks); a name on the list that is no longer registered fails `test_every_name_on_the_list_is_a_registered_capability`.
  A run of only some files (the gate's targeted run) judges nothing: the whole-suite run is the first to judge, as for
  the two guards (D3, D4).
- How the list was built: the 17 T6 suites run once with `VOICE_OS_CAPABILITY_RECORD=<file>`, which writes the
  record instead of judging; `NEVER_RUN` = registered − recorded (the test log, NFR-006 rows).
- Alternatives: counting every test module, not only the T6 suites (the requirement row asks for the sentinel's
  record; wrapping every capability in every module costs a scan of all objects per module); a text search of the
  tests for each name (a name in a test is not a run); a separate list file (not in the section's files).
- Limits: "run on a fake" means its `run` was called inside a T6 suite, under the suites' fakes; a capability run only
  by other test files (a handler called directly) is on the list. A T6 test skipped on another machine could make
  the judgement differ there; none of the 17 suites skips on this one (the record run).

## D8. LLM-001 (`route_by cost|latency|fixed`, the stretch item) is deferred, not built here

- Decision: no `route_by` setting and no code for it on this branch; `report.KNOWN_SETTINGS` and its pin stay as D5
  left them (`spend_cap` only). The coordinator's answer of 2026-11-26 20:41
  (`state/verification/mission-2026-11-25/budget-and-guards/coordinator-answer-5.md`).
- Reasons: (1) it decides which company is asked first, and one rule over every route would undo choices made on
  purpose in config/agent.txt (the `change` route asks openrouter-pro first because a code change is worth the
  slower, dearer model; no other route asks it), so the rule must be chosen per route, a design of its own; (2) it
  changes the order the consent question names (`route_label`, `routed`, `ROUTE_CHANGED`), code reviewed with the
  security lens, which this batch is not; (3) nobody would meet it yet (the default, `fixed`, is today's order); (4)
  the batch's two suite guards are wanted on the integration branch now.
- Next: a batch of its own (W4-H `route-by` in the run's plan). Starting point: the usage log's medians per provider
  read like the cap (`llm.DaySpend`: once a day, then only what was added), the local model last, a provider with no
  log line of today after those with one. The limit stays said as it is (docs/KNOWN_LIMITS.md, LLM-001: routes are
  set by hand).

## D9. The spend-cap test reads today's count on its fake day (found by the gate of 2026-11-27)

- Finding: `tests/test_spend_cap.py::CapTests::test_status_and_the_chain_s_problem_say_it` asserted
  "Today: 1 cloud request," through `ModelChain.status()`. That line comes from `usage_summary(self.usage_path)`,
  which counts the machine's date (code at the base), while the test writes its usage lines on the fake day
  2026-11-26. It passed on 2026-11-26 and failed on 2026-11-27 (`gate8.txt`): a test that depended on the wall
  clock, not a product defect (in use, the cap's clock and the summary's clock are the same date).
- Decision: the assertion reads `usage_summary(log, day=DAY)`, the fake day's count, and still checks the property
  it guards: the cap's day mark is not counted as a request. The status assertions of the same test (the cap is
  named in "model status" and in the chain's problem) do not read the date and stay as they were.
- Alternatives: make `ModelChain.status()` count usage on its first cloud member's `today` clock (a product change to
  base code for a test's sake, rejected); write the lines on the real date (a run across midnight could still fail,
  rejected).
