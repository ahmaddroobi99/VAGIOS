# I-1: words and page text sent to cloud models with no question

Status: implemented (§11), after Ahmad approved D1–D8 as recommended, D3 included (2026-11-16). §1–§10 are the
write-up as approved, before the fix; §11 says what was built and what differs. Finding I-1 of
`docs/gios/phase-c/C1_ACTION_REGISTRY.md` §5.3; priority P0. Ahmad's requirement: "Require authorization before
transmitting user or page content", decided as "Ask every time": "Name the cloud provider and disclose what data
will be transmitted", with no standing consent. Line numbers in §1–§10 are those of `f9d8455`, whose `src/` is
`main`'s (`8fbc3bb`).

## 1. Current behaviour

Six registered capabilities send the person's words or a page's text to the first ready model of a model route, at
tier 0 or 1, so `policy.gate` lets them run with no question (`policy.py:71-82`):

| Capability | Tier | Route asked | What the request holds |
|---|---:|---|---|
| `choose_option` | 0 | `plan` (`choose.py:372-382`) | the person's words (`options.py:565`), or for "choose for me" the likes remembered from earlier, read when it runs (`choose.py:414-415`); the numbered option list too (`options.py:556`) when `_shares_options` allows it (`choose.py:385-393`); for VS Code's color theme picker that list is every installed theme (`options.py:274-284`) |
| `open_best` | 1 | `plan` (picks with `run_choose`, `choose.py:456`, then opens) | as `choose_option` |
| `find_folder` | 0 | `plan` (`folderpick.py:168-178`) | the words; only with `cloud_choice_text`, the folder list too: up to 400 folders (`folderpick.py:41`), each with where it is and the first words of what it holds (`folderpick.py:138-143`, `options.py:96-107`) |
| `open_folder_for` | 1 | `plan` (the same `_pick`, then opens) | as `find_folder` |
| `summarize_page` | 0 | `summary` (`codehelp.py:218-224`) | "Page title: …" and up to 6,000 characters of the page's text, lines shaped like keys withheld (`codehelp.py:259-260`) |
| `summarize_it` | 0 | `summary` (`remember.py:555-558` runs `run_summarize_page`) | as `summarize_page`, for the page opened last while it is in front |

- **Where it goes.** The handler asks `agent_model` (the window's chain, `panel.py:341-342`), else `local_model`.
  - The shipped `config/agent.txt` routes `plan` to OpenRouter, Groq, Gemini, Developers Digest and `openrouter-free`
    (line 23), and `summary` to OpenRouter, Groq, Gemini and `openrouter-free` (line 25).
  - `openrouter-free` asks two named free models, then the `openrouter/free` router (`config/cloud-models.txt:20`).
  - Each route ends with the local model (`llm.default_chain`).
  - The first ready provider gets the request; a failing one falls through to the next.
- **What the switches decide.**
  - `cloud_page_text` (shipped `yes`, `config/agent.txt:29`) lets page text and search results go.
  - `cloud_choice_text` (default `no`, `report.py:56`) lets other option lists and the folder list go.
  - With `cloud_page_text no` and a cloud model first on the summary route, a summary sends nothing and asks no
    model at all: it says the key sentences, or that sending is off. On a local-first route the local model
    summarizes.
  - **The person's words go whatever the switches say.** Nothing in these six asks.
- **Modes.** In read-only mode the four tier-0 capabilities run and send (`gate` blocks only tier above 0); the two
  tier-1 ones are blocked. A dry run sends nothing (every step is previewed).
- **Hands-free.** Of 759 fixed command phrases, 415 act without her name (`handsfree.direct`, probe in the test
  log). Nine of them reach the four choice capabilities:
  - "which one is about robots", "open the one about robots" and "play the one about robots" send "robots", and the
    visible search results while `cloud_page_text` is on;
  - "choose for me", "pick the best one for me" and "which one should i choose" send the remembered likes, and the
    results while `cloud_page_text` is on, or nothing if no likes are remembered;
  - "where do i keep my notes", "which folder has my projects" and "open the folder for my projects" send those words.

  Said by anyone, a video included, they act. The summaries need the name (`_CHANGES_DATA`, `handsfree.py:94-95`).
  Hands-free is off on this machine (`state/settings.json`).
- **What the person hears.** No provider is named.
  - When the pick came from words a cloud model gave, the reply says "I matched your words; the list itself did not
    leave this computer." (`choose.py:443`) or "… the folder names did not leave this computer." (`folderpick.py:186`).
    Both are true of the list but silent about the words, which did leave (test output, §6).
  - `codehelp.py:11-13` still says "nothing leaves the computer".

Contrast: the seven routed capabilities (`registry.py:1121-1150`):
- bind the route before the tier is computed;
- become tier 2 on a cloud route, with a question naming the providers (`controls.py:1043-1051`, `1235-1247`);
- compute the route again before the run, and send nothing if it changed (`llm.py:775`, `856-871`);
- ask only the models named.

Evidence, read only at `f9d8455`:
- the probe of `handsfree.direct` over `parse.command_phrases()` (this batch's test log);
- the 16 tests of §6, each run with `--runxfail` and failing on today's code with the request it sent. The page summary
  test, for instance: "no question first; said 'Install notes. It explains how to install the program.'; the cloud
  model got 1 request(s): 'Page title: Install notes\n<page_text>\nInstallation\n…'".

## 2. Proposed behaviour

The six join the mechanism the routed seven already use. There is no new policy engine and no new kind of question:
it is the runtime's tier-2 question, and `policy.gate` is unchanged. Ahmad's five requirements map to it as follows.

1. **Identify the provider.**
   - Before the tier is computed, a binder writes the bound argument `route`: every concrete cloud model the run may
     ask, in order (`llm.route_label`).
   - The route is computed in code from the model the handler asks (`agent_model`, else `local_model`) and its purpose
     (`plan` or `summary`), never from a model. For summaries the binder also reads `cloud_page_text`.
   - The routed seven's binder reads `local_model` only (`registry.py:1137-1138`), so the six need their own.
   - Models that let the service pick (the `openrouter/free` router, Developers Digest's default) are never asked for
     this text (`llm.ROUTER_MODELS`).
   - The question names the makers and services (`controls.route_phrase`); "show the plan" and the audit record hold
     the full list.
2. **Describe the data.**
   - The question says what is sent (sentences below). The plan text adds the detail: for a summary, "the page's title
     and up to 6,000 characters of its text; lines that look like keys or passwords are left out".
   - For "choose for me", the binder puts the remembered likes into the step before the question, so the question
     says them and the approval covers them. With nothing remembered it says "Tell me what you like, …" as today.
3. **Ask for explicit approval.** On a cloud route the step is tier 2 (`registry.route_tier`), so the gate asks "Say
   approve to …" and nothing is sent before "approve", spoken or pressed in the window.
4. **Bind the approval to the operation and its data.** The approval covers:
   - the step's capability and arguments (`approvals.digest`, as for every step);
   - the bound route. It is computed again before the run; a different list sends nothing ("The cloud models changed
     since I asked, so I sent nothing. Say it again.", existing), and only the named models are asked;
   - the kinds of data named in the question, in a second bound argument. The run sends no other kind: a list that a
     switch turned on after the question would let go stays here;
   - where the data comes from:
     - the two summaries bind their tab (window id, class, title and process, plus the Bridge add-on's tab and
       address when it reports them, `targets.py:53-102`): a changed page sends nothing ("The tab in the window titled
       … changed since you asked, so I did nothing.", existing);
     - the two choice steps bind the window in use, without the tab or address;
     - the two folder steps take the tier-2 snapshot of the desktop (`runtime.py:608`), so a different window in use
       sends nothing ("What I saw is out of date; say it again.", existing).

   One approval covers one run of the step. Its requests go only to the named models: a failing one falls through to
   the next named one, and an answer that was only reasoning is asked again of the same model. Each new "summarize
   this page" asks again. No lease covers these: the fix job's lease lists run, apply and undo only. There is no
   standing consent.
5. **Refuse when authorization is absent or denied.**
   - Reject, a timeout, a newer command in its place and Stop all send nothing.
   - Read-only mode refuses before anything is asked or sent (D4).
   - A dry run sends nothing; its preview now says what would go where.
   - A run without a bound route sends nothing to a cloud model, as if no cloud model were set up (D5). That covers a
     direct handler call, or `open_best`'s inner pick if the binding were not passed on. It comes after today's switch
     check, so with `cloud_page_text no` a cloud-first summary route still asks no model.

**Unchanged.**
- On a local route (the first ready model of the route runs here) nothing is asked, as today.
- The switches keep their meaning, which is what may go at all; they no longer authorize by themselves.
- With `cloud_page_text no` and a cloud-first summary route, summaries say the key sentences, or why not, and ask no
  model, exactly as today;
  `tests/test_routes.py:143-155` and the guard test of §6 pin it.
- The replies "the list itself did not leave this computer" and "the folder names did not leave this computer" stay.
  After the fix the words leave only after a question that said so.

**Proposed sentences** (D2):
- `<models>` is `controls.route_phrase`, for example "DeepSeek, then OpenAI models through OpenRouter, cloud models
  each named in the plan".
- `<words>` is the person's words as the goal line shows them, or the remembered likes for "choose for me".

| Capability | Question |
|---|---|
| `summarize_page` | Say approve to send this page's title and text to `<models>`, to summarize the page in front. |
| `summarize_it` | Say approve to send that page's title and text to `<models>`, to summarize the page I opened last. |
| `choose_option`, search results with `cloud_page_text` | Say approve to send your words and the search results on the screen to `<models>`, to pick the option that fits: `<words>`. |
| `choose_option`, another list with `cloud_choice_text` | … your words and the options in that list (for the color theme picker: every installed theme) … |
| `choose_option`, words only | Say approve to send your words to `<models>`, to pick the option that fits: `<words>`. |
| `open_best` | as `choose_option`, ending "to open the one that fits: `<words>`." |
| `find_folder` | Say approve to send your words to `<models>`, to find the folder for `<words>`. With `cloud_choice_text`: "your words and your folder list: each folder's name, where it is and what it holds". |
| `open_folder_for` | as `find_folder`, ending "to open the folder for `<words>`." |

No other approval sentence changes, and no wake-word rule changes (D3 is the consequence of an existing rule).

## 3. Affected command paths

- **Phrases.**
  - `choose_option`: "choose for me", "pick the best one for me", "which one should i choose", "which one is about …"
    (`choose.py:200-236`). Also "i like …", "i prefer …" and "i want the one that …" while a list is in front:
    `choose.liked` (`choose.py:176-198`), which the actor turns into the runtime command "prefer …"
    (`ptt.py:715-719`).
  - `open_best`: "open the one about …", "play the one about …".
  - `find_folder`: "which folder has …", "where do i keep …"; `open_folder_for`: "open the folder for …"
    (`folderpick.py:84-95`).
  - `summarize_page`: "summarize this page", "summarize the page", "give me a summary of this page", "what is this page
    about" (`controls.py:418-419`); `summarize_it`: "summarize it".
- **Other ways in**, each gated at the step by the same runtime:
  - a model's plan (`planning.build_plan`: each line planned again);
  - autopilot steps (`stepcheck.check_step` plans each at the tier of its words, `stepcheck.py:80`; the runtime asks at
    the step);
  - multi-step tasks and schedules (`Runtime.spec_for`, which binds the route ahead only for names in `ROUTED`,
    `runtime.py:281-287`).
- **Send sites.** `options.choose` (called only at `choose.py:435` and `folderpick.py:178`) and `codehelp.py:260`
  (reached only by the two summary handlers). The review classified every model request in `src/`: no other tier-0
  or tier-1 registered capability sends words or page or screen text unasked.
- **Not I-1:**
  - the routed seven, `explain_with_claude` and the rewrite already ask; coding-agent sends need "approve submit";
  - the free question answer, compose, write-into-a-field, the model plan and autopilot planning are I-2 (§5, R1).

## 4. Authorisation boundaries

| Situation | Today | After the fix |
|---|---|---|
| Ordinary mode, cloud route | runs at tier 0 or 1, sends, no question | asks (tier 2); sends after approve, to the named models only, only the named data |
| Ordinary mode, local route | runs, the local model reads it | unchanged |
| Read-only mode, cloud route | the four tier-0 ones send | refused before anything is asked or sent (D4) |
| Dry run | nothing runs | nothing runs; the preview names what and where |
| Summary while another app is in use, cloud route | brings Firefox's page forward and sends it | refused: "Use the Firefox window you mean, then say that again. I did nothing." (`targets.py:85-86`); on a local route unchanged |
| Hands-free, no name | 9 phrases send | the 9 need her name (D3); with it, the question as above |
| Hands-free, answer | — | "approve" answers a waiting tier-2 question without her name (`handsfree.py:321-326`), as for every tier-2 question |
| Autopilot, model plan | the step runs at tier 0 or 1 | the step asks when it runs; the task waits for that approve and goes on after it (`orchestrator.py:159-165`, `393-419`) |
| Schedule | fires at tier 0 or 1 | its preview says it will ask, and each fire asks, once `spec_for` binds the six (§8) |

- **Who decides.** `policy.gate`, from the tier the registry computes. The tier rises only from the bound route,
  which the binder always overwrites, so a step that names its own route (a model's plan) cannot lower it.
- **Where the send happens.** Inside the handler, after the gate. Until RFC-01's effect guard exists (unit A8), the
  handler's own check and the tests are what keep a send within the bound route and data.
- **Owner and trail.** The question is the runtime's (owner `runtime`); asking writes "requested" to the approvals
  trail (`approvals.py:126`), and the step's audit record carries tier 2 and the bound route.

## 5. Cloud disclosure risks

**Today (P0).** In ordinary mode, and in read-only mode for the four tier-0 capabilities, these go with no question
and no provider named, to the first ready cloud provider (OpenRouter on the shipped config):
- the person's words, or the likes remembered from earlier;
- the visible search results;
- a page's title, with up to 6,000 characters of its text.

In hands-free mode nine nameless phrases can trigger it.

**After the fix, still open:**
- **R1, I-2's paths.** These send words or page-derived text with no question:
  - the free question answer (`ptt.py:1052-1069`), compose (`ptt.py:941`), write-into-a-field (`ptt.py:914`), and
    the model plan;
  - autopilot planning, in two ways:
    - Its first plan request carries an observation (`ptt.py:989-1008`, `planner_notes`): window titles and notes,
      and, with `cloud_page_text` on, the last page summary and the search result titles.
    - Its replan, outcome-check and decide requests (`autopilot.py:813`, `851`, `889`) carry that observation again
      ("Now on the screen", `autopilot.py:815`, `852`, `891`), and `_progress`, which holds
      "What Voice OS said so far": the last four replies (`autopilot.py:196-199`), whatever the switches say. Those
      replies can hold a page summary, the key sentences said when `cloud_page_text` is off (the page's own words),
      a choice reply naming a search result, and folder names with where they are. The review confirmed with a
      scratch test that a cloud "check" stand-in received a page's key sentences while `cloud_page_text` was off.
    - So after the fix, a summary sent with approval still goes on, unasked, to the plan and check routes, which
      include `openrouter-free`.

  Ahmad's wording "user text … page summaries" touches these. I-2 fixes them after the five (D6).
- **R2.** OpenRouter may forward a model id to another company's host; the question names makers and services, not
  hosts (DECISIONS 2026-11-11, round-3 notes; open).
- **R3.** In hands-free mode an "approve" without the name answers a waiting tier-2 question (the existing rule for
  every tier-2 question).
- **R4.** The approval binds the kinds of data and the page, not the exact text. A page that changes its text without
  changing its title or address is sent as read when the step runs. Binding a digest of the text would mean reading
  the page, and scrolling it, before asking; that is not proposed.
- **R5.** Once sent, the provider's terms and retention apply (I-7's concern).

**Risks in the fix itself** (each gets a test in its PR):
- **Bound arguments must be set aside before any argument check.**
  - `registry.validate` calls a pack's `valid` with every argument and returns there (`registry.py:169-170`), so the
    route set-aside at 197-199 is never reached for the four packs or `summarize_it`.
  - On the control path only `route` is set aside, and `_control_arguments_ok` ends with `return not arguments`
    (`registry.py:306`).
  - A probe gave the six the proposed bound arguments in memory:
    - the four packs refuse a bound route ("invalid argument values: route, want"), and so does `summarize_it`
      ("invalid argument values: route");
    - `summarize_page`, which has no `valid`, accepts the route but refuses a second bound argument ("bad argument").

    Today all six refuse a route as "unexpected argument route", having no bound arguments (test log).
- **The binder reads the handler's model and switch**, not `local_model`: on `cloud_files no` that is the local model
  alone, and it ignores `cloud_page_text` (`registry.py:1137-1138`).
- **The summary handler keeps today's switch check first** (`codehelp.py:222-224`). `llm.routed` with a local route
  asks the local model (`llm.py:866-867`), which today's `cloud_page_text no` never does
  (`tests/test_routes.py:143-155`, `tests/test_autonomy.py:766-778`).
- **`spec_for` must bind the six**: it binds ahead only for names in `ROUTED` (`runtime.py:281`). Otherwise schedules
  and multi-step tasks keep tier 0 in their stored spec and are refused at every fire on a cloud route
  (`runtime.py:573-580`).
- **`summarize_it` already has a binder**, its page check (`remember.py:533`). The combined binder must write the
  route before the page check returns, because `spec_for` ignores the text a binder returns (`runtime.py:285`).
- **"choose for me" plans with `want` "-"** (`choose.py:208-209`; goal "Pick the option that fits what you like.",
  `choose.py:1136-1138`). The binder must resolve the remembered likes before asking (§2.2).
- **`open_best` picks through `run_choose`** (`choose.py:456`) and must pass the binding on. Otherwise failing closed
  makes it pick with the local model only.
- **The C0.x ratchet counts a capability with a computed tier as acting** (`tests/test_c0_ratchets.py:450-453`). With
  `tier_of`, `choose_option`, `find_folder`, `summarize_page` and `summarize_it` join "act without an effect check",
  and `test_capabilities_that_act_without_an_effect_check_are_only_the_known_ones` (line 597) fails until its pin
  rises by four. That is a C0.x count rising (D7).
- **Autopilot plans these at the tier of their words**, and `autopilot._repeats` (`autopilot.py:870-876`) judges
  repeats by that tier. So a research plan keeps summarizing each opened result and asks before each send; this must
  be pinned.
- **A schedule recorded before the fix** fires on a cloud route at tier 2 and is refused with "Where it would send
  its files changed since you scheduled it …" (`runtime.py:573-580`). "its files" is the wrong noun for these six
  (D2).
- **`ptt.py` (1,943 lines, its budget) and `autopilot.py` (1,092) are not touched.**

## 6. Regression tests

`tests/test_cloud_disclosure.py`, added to the safety category of `scripts/test_report.py`. Every model is a fake.

**How the 16 marked tests work.**
- They are strict expected failures: `pytest.mark.xfail(strict=True, raises=Gap)`.
- `Gap` is the test classes' own `failureException`, so only a failed check of the test itself is the expected
  failure.
- A bare `assert` inside Voice OS, a broken fixture or any other error fails the run, and so does a marked test that
  passes (strict). A scratch test confirmed all four cases; it is in this batch's test log.
- A failed check inside a `setUp` would also count as the expected failure; no class in this file has a `setUp` with
  checks.
- The fix removes the markers.

**Reading the results.**
- `scripts/test_report.py` counts expected failures as skips, so until the fix the safety row shows 16 skips.
- Run with plain unittest, the file ignores the markers.
- The other 3 tests pin what must not change, and pass today.

| Test | Shows | Today (`--runxfail`) |
|---|---|---|
| summary asks first, naming the provider and "title and text"; approve sends once, tier 2 | requirements 1–3 | the summary is said at once; the cloud model got the page |
| a rejected summary sends nothing | 5 | the page went before the reject |
| read-only mode sends no page text | 5 | the page went |
| providers changed after the question get nothing | 4 | no question; the page went |
| a page changed after the question is not sent (the new page has words of its own; the refusal is heard) | 4 | no question; the page went |
| a summary run without a bound route sends nothing | 5 (fail closed) | the page went |
| local route: summarized at once, the cloud gets nothing (unmarked) | unchanged | passes |
| `cloud_page_text` off: the existing sentence; neither a real `CloudModel` nor the local model behind it is asked (unmarked) | unchanged | passes |
| "summarize it" asks first, naming the provider and "title and text" | 1–3 | the page opened last went |
| choosing among search results asks first, naming the provider, the words and the results | 1–3 | picked at once; the words and the four titles went |
| the words alone are asked about too | 2, 3 | picked at once; the words went, and the reply said the list did not leave |
| only the data the question named is sent (a switch turned on before the answer adds nothing) | 4 | no question; the words went |
| "choose for me" names the remembered words before it sends them | 2 (the binding after approve is the fix's own test) | the remembered words and the four titles went |
| "open the one about" asks first; after approve it sends once and opens (the inner pick carries the binding) | 3, 5 | opened at once |
| hands-free words without the name send nothing | wake word | admitted; the words and the titles went |
| a local model chooses at once (unmarked) | unchanged | passes |
| "which folder has" asks first, naming the provider and the words | 1–3 | picked at once; the words went |
| "open the folder for" asks before it sends or opens | 3 | opened at once |
| read-only mode sends no words | 5 | the words went |

The hands-free test holds under any answer to D3: it asserts only that nothing leaves before an approve.

**Existing tests the fix changes** (found by search and by the review's simulation; the fix's whole-suite run gives
the final list):
- `tests/test_folderpick.py`, `test_a_cloud_model_gets_your_words_and_never_the_folder_names`;
- `tests/test_choose.py`, `test_a_cloud_model_gets_only_the_words_unless_choice_text_is_on` and
  `test_result_titles_are_page_text_and_follow_cloud_page_text`: each expects a pick at once from a cloud model and
  gains the question and an approve;
- `tests/test_c0_ratchets.py`, `test_capabilities_that_act_without_an_effect_check_are_only_the_known_ones`: four
  more names (D7).

The fix's PR also pins:
- the exact sentences (D2);
- the 9 phrases' status (D3);
- the plan text;
- a schedule's preview and fire;
- an autopilot research plan that asks before each summary.

## 7. Expected compatibility effects

1. **One more exchange per use.** On a cloud route each of the six asks before it sends, every time.
2. **Research goals ask before each page summary is sent.** The plan waits at each. The autopilot's plan preview
   does not announce those waits: its "Steps … wait for approve" and each step's approval come from the tier of the
   words (`stepcheck.py:80`; `taskplan.py:113-116`, `146-148`).
3. **Hands-free.** The 9 nameless phrases need her name, and the direct phrases go from 415 to 406 (D3; the review's
   simulation found the same). The grammar, the planner and the golden phrases (`tests/fixtures/parse-golden.json`)
   are unchanged.
4. **Read-only mode.** On a cloud route, the six are refused before anything is sent (D4); on a local route,
   unchanged.
5. **Summaries need the Firefox window in use.** At tier 2 the tab is bound, so a summary asked while another app is
   in use is refused ("Use the Firefox window you mean, then say that again. I did nothing."). Today it summarizes
   Firefox's page anyway.
6. **The folder steps go stale.** If the window in use changes before "approve", they say "What I saw is out of date;
   say it again."
7. **One question covers two actions.** For `open_best` and `open_folder_for` it covers the send and the open (tier
   2 covers their tier 1).
8. **Models that pick for themselves drop out.** Developers Digest's default model and the `openrouter/free` router
   are no longer asked for these six. If only they are ready, the route is local: the local model, or with none the
   key sentences or word match.
9. **Schedules.** A schedule of these commands says it will ask, and each fire asks. One made before the fix is
   refused at its next fire on a cloud route and must be made again.
10. **Changed wording.** "What did you do" speaks the audit goal (`recall.py:70-75`), which becomes the send
    sentence. A dry run's preview says "I would send … to …".
11. **The audit and the trail.** The audit record of these steps gains the bound route and the kinds of data sent;
    the approvals trail gains one "requested" event per question.
12. **Unchanged:** a local route, the switches' meaning, and every other capability's sentences.

## 8. What the fix would change

**Files** (an outline for approval; each claim is tested in the fix's PR):
- `registry.py`:
  - the six get their own binder, reading the handler's model and switch and resolving "choose for me"'s likes;
  - they get `route_tier` and the bound arguments `route` and the data kinds;
  - `validate` sets every bound argument aside before a pack's `valid` and on the control path.
- `runtime.py`:
  - `spec_for` binds the six ahead, as it does `ROUTED`;
  - the schedule refusal's noun, if D2 approves it.
- `choose.py`, `folderpick.py`, `codehelp.py`, `remember.py`:
  - ask through `llm.routed` after today's switch checks; with no bound route, no cloud;
  - send only the bound kinds;
  - `open_best` passes its binding on;
  - `summarize_it`'s binder writes the route first;
  - the `codehelp` docstring corrected.
- `controls.py`: the goal line says what is sent for the six. `task.py`: the plan text says it too.
- `tests/test_c0_ratchets.py`: the four names, as D7 decides.

**Not touched:** `ptt.py`, `autopilot.py`, `handsfree.py`, `policy.py`, `approvals.py`, other capabilities' sentences
and the wake-word rules.

**Order in the PR:**
1. The markers come off one test at a time, each with the code that makes it pass.
2. Then the whole suite, ruff, `mypy --strict` and the gate.
3. Then an independent review, and Ahmad's word before merge.

## 9. Decisions for Ahmad at the implementation gate

- **D1, the approach** (§2, §8):
  - (a) approve: the six join the routed mechanism, tier 2 on a cloud route, one question per send (recommended);
  - (b) changes first.
- **D2, the words** (§2 table):
  - (a) approve the sentences, and the schedule refusal saying "what it would send" instead of "its files" for these
    six (recommended);
  - (b) other wording.
- **D3, hands-free.** The existing safe-direct rule (`handsfree.py:88-91`, `173`) says a command whose tier is bound
  at run time needs her name, so binding the route makes the 9 phrases need it. Options:
  - (a) accept that, as the routed seven do today; no change to `handsfree.py` (recommended);
  - (b) keep them nameless and let them ask. That is a rule change in `handsfree.py`. A nameless "approve" already
    answers tier 2 (`handsfree.py:321-326`), so a video could both start and approve a cloud send;
  - (c) nameless only on a local route. `direct` would read the live route where today it reads the words alone, and
    its cache (`handsfree.py:137`) would go.
- **D4, read-only mode on a cloud route:**
  - (a) refuse before anything is sent, as the routed seven do today (recommended);
  - (b) run without a cloud model (key sentences, word match) and say so.
- **D5, failing closed without a bound route:**
  - (a) for the six in this PR (recommended);
  - (b) the routed seven too, where a direct call keeps the whole chain today (`llm.py:864-865`; only tests call them
    so).
- **D6, scope:**
  - (a) I-1 is these six; R1's paths, the autopilot's planner observation and its `_progress` replies included, stay
    for I-2 (recommended);
  - (b) bring the autopilot's two into I-1. They are in `ptt.py` and `autopilot.py`, both at their line budgets
    (1,943 and 1,092, `tests/test_size_budget.py:16`).
- **D7, the C0.x ratchet:**
  - (a) pin the four new names, each with the reason "acts only by a cloud send, which its question covers": the pin
    rises by four, on Ahmad's word (recommended);
  - (b) change `_acts` so a tier raised only by a cloud route does not count as acting, which weakens a C0.x rule;
  - (c) give them an effect check: a cloud reply is all a step could check, which is self-reported.
- **D8, how the failing tests land:**
  - (a) as strict expected failures, so the suite stays green until the fix removes them (recommended);
  - (b) as plain failing tests, so the suite and every gate run fail until the fix.

## 10. Live checks (MANUAL-PENDING, need Ahmad)

A regression test is not evidence of live behaviour. After the fix, with Ahmad's go-ahead (each check costs a few
cloud requests on his key), push to talk only:
1. "summarize this page" on a real page: the question names the providers and the page. "reject": no new line in
   `state/logs/model-usage.jsonl`. "approve": the summary, and one usage line.
2. "which one is about …" over DuckDuckGo results: the question names the words and the results.
3. In read-only mode, "summarize this page" is refused. The evidence is the spoken refusal and the step's
   `audit.jsonl` record (approval rejected, evidence "read only"), not the usage log: read-only mode writes no usage
   line even when a request goes out (`restricted.quiet`, `llm.record_usage`). The provider's own usage page is a
   second check.

Hands-free stays off (`hands_free: false`); its nameless phrases are checked live only if Ahmad turns it on.

## 11. Implementation (2026-11-16)

**Where it is.** `voice_os.cloudsend` holds the binder: `SENDS`, `KINDS`, `route_tier` and `sends_binder`.
- The four pack capabilities declare it in their own definitions. `tests/test_capability_contract.py` requires a pack
  capability in the registry to be the pack's own object, so the registry could not replace them.
- The registry binds `summarize_page`, a control, as it binds `ROUTED`; `Runtime.spec_for` binds the six ahead.
- `llm.bound_model` is `routed` with failing closed: no bound route, no cloud model.
- `registry.validate` sets `route` and `sends` aside before a capability's own check, and refuses a `sends` that is not
  in `KINDS`.
- The handlers send only what `sends` names (`choose._bound_list`). It fails closed: a cloud route bound without
  `sends` lets no list go.

**Differences from §1–§10, for Ahmad to confirm:**
- **The color theme picker.** It has a sends kind of its own, `words,themes`, found by reading the list in front
  (`choose.front_list_kind`). Its question says "your words and every installed theme"; §2's table gave it as a note,
  "(for the color theme picker: every installed theme)". The first version said only "the options in that list" while
  sending every installed theme: the independent review's E1, corrected.
- **The folder list.** It is said with parentheses so the sentence still reads: "your words and your folder list (each
  folder's name, where it is and what it holds) to …". §2 has a colon.
- **A schedule's refusal names what it would send.** "Where it would send your words changed since you scheduled it
  (now: …)", or "this page's title and text" for a summary, whatever the route is now.
- **"choose for me" with nothing liked yet** binds a local route: nothing would be sent, so it asks nothing and says
  "Tell me what you like, …" as before.

**Found, not changed (needs Ahmad's word, a separate change).** "I matched your words; the folder names did not leave
this computer." (`folderpick.py:184` in this fix) and "… the list itself did not leave this computer." (`choose.py:479`)
are said whenever the pick fell back to matching words. That includes a pick where the list was sent, with approval,
but the model's answer could not be read. Since this fix, such a reply can contradict the question just approved. This
predates I-1.

**Verification** (this batch's test log):
- an independent review of `684bb37` (request changes; every finding fixed, or put to Ahmad: the folder list's
  parentheses and the reply above), and its re-check of `4a2ea09` (approve);
- ten mutations of the fix, each caught by `tests/test_cloud_disclosure.py`;
- the whole suite, ruff, `mypy --strict` and the gate.

**Live checks:** the three of §10 stay MANUAL-PENDING.

