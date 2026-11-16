# I-1: words and page text sent to cloud models with no question

Status: written before the fix, for Ahmad's implementation approval (2026-11-16). This branch adds this write-up and
failing regression tests only; no production code changes. Finding I-1 of `docs/gios/phase-c/C1_ACTION_REGISTRY.md`
§5.3; priority P0; Ahmad's requirement: "Require authorization before transmitting user or page content", decided as
"Ask every time": "Name the cloud provider and disclose what data will be transmitted", with no standing consent.
Line numbers are those of `f9d8455`, whose `src/` is `main`'s (`8fbc3bb`).

## 1. Current behaviour

Six registered capabilities send the person's words or a page's text to the first ready model of a model route, at
tier 0 or 1, so `policy.gate` lets them run with no question (`policy.py:71-82`):

| Capability | Tier | Route asked | What the request holds |
|---|---:|---|---|
| `choose_option` | 0 | `plan` (`choose.py:372-382`) | the person's words (`options.py:565`); the numbered option list too (`options.py:556`) when `_shares_options` allows it (`choose.py:385-393`) |
| `open_best` | 1 | `plan` (picks with `run_choose`, `choose.py:456`, then opens) | as `choose_option` |
| `find_folder` | 0 | `plan` (`folderpick.py:168-178`) | the words; the folder names and where they are only with `cloud_choice_text` |
| `open_folder_for` | 1 | `plan` (the same `_pick`, then opens) | as `find_folder` |
| `summarize_page` | 0 | `summary` (`codehelp.py:218-224`) | "Page title: …" and up to 6,000 characters of the page's text, lines shaped like keys withheld (`codehelp.py:259-260`) |
| `summarize_it` | 0 | `summary` (`remember.py:555-558` runs `run_summarize_page`) | as `summarize_page`, for the page opened last while it is in front |

- **Where it goes.** The handler asks `agent_model` (the window's chain, `panel.py:341-342`), else `local_model`. The
  shipped `config/agent.txt` routes `plan` to OpenRouter, Groq, Gemini, Developers Digest and OpenRouter's free router,
  and `summary` to OpenRouter, Groq, Gemini and the free router (lines 23 and 25); each route ends with the local model
  (`llm.default_chain`). The first ready provider gets the request; a failing one falls through to the next.
- **What the switches decide.** `cloud_page_text` (shipped `yes`, `config/agent.txt:29`) lets page text and search
  results go; `cloud_choice_text` (default `no`, `report.py:56`) lets other option lists and folder names go. With
  `cloud_page_text no` a summary sends nothing (key sentences or "sending page text to a cloud model is off").
  **The person's words go whatever the switches say.** Nothing in these six asks.
- **Modes.** In read-only mode the four tier-0 capabilities run and send (`gate` blocks only tier above 0); the two
  tier-1 ones are blocked. A dry run sends nothing (every step is previewed).
- **Hands-free.** Of 759 fixed command phrases, 415 act without her name (`handsfree.direct`, probe below). Nine of them
  reach the four choice capabilities: "choose for me", "pick the best one for me", "which one should i choose",
  "which one is about robots", "open the one about robots", "play the one about robots", "where do i keep my notes",
  "which folder has my projects", "open the folder for my projects". With search results in front, any of them said
  by anyone, a video included, sends the words and the visible results. The summaries need the name
  (`_CHANGES_DATA`, `handsfree.py:94-95`). Hands-free is off on this machine (`state/settings.json`).
- **What the person hears.** No provider is named. After a cloud model's words were used, the reply says "I matched
  your words; the list itself did not leave this computer.": true of the list, silent about the words, which did leave
  (test output, §6). `codehelp.py:11-13` still says "nothing leaves the computer".

Contrast: the seven routed capabilities (`registry.py:1121-1150`) bind the route before the tier is computed, become
tier 2 on a cloud route with a question naming the providers (`controls.py:1043-1051`, `1235-1247`), compute the route
again before the run and send nothing if it changed (`llm.py:775`, `856-871`), and ask only the models named.

Evidence, read only at `f9d8455`:
- the probe of `handsfree.direct` over `parse.command_phrases()` (this batch's test log);
- the 13 tests of §6, each run with `--runxfail` and failing on today's code with the request it sent. The page summary
  test, for instance: "no question first; said 'Install notes. It explains how to install the program.'; the cloud
  model got 1 request(s): 'Page title: Install notes\n<page_text>\nInstallation\n\nRun the installer once.…'".

## 2. Proposed behaviour

The six join the mechanism the routed seven already use. There is no new policy engine and no new kind of question:
the runtime's tier-2 question, `policy.gate` unchanged. Ahmad's five requirements map to it as follows.

1. **Identify the provider.** Before the tier is computed, a binder writes the bound argument `route`: every concrete
   cloud model the run may ask, in order, from the configured chain and the handler's purpose (`plan` or `summary`),
   computed in code and never from a model (`llm.route_label`). Routers that pick their own model (OpenRouter's free
   and auto routers, a service's default) are never asked for this text (`llm.ROUTER_MODELS`). The question names the
   makers and services (`controls.route_phrase`); "show the plan" and the audit record hold the full list.
2. **Describe the data.** The question says what is sent (sentences below). The plan text adds the detail: for a
   summary, "the page's title and up to 6,000 characters of its text; lines that look like keys or passwords are left
   out".
3. **Ask for explicit approval.** On a cloud route the step is tier 2 (`registry.route_tier`), so the gate asks "Say
   approve to …" and nothing is sent before "approve", spoken or pressed in the window.
4. **Bind the approval to the operation and its data.** The approval covers:
   - the step's capability and arguments (`approvals.digest`, as for every step);
   - the bound route. It is computed again before the run; a different list sends nothing ("The cloud models changed
     since I asked, so I sent nothing. Say it again.", existing), and only the named models are asked;
   - the kinds of data named in the question, in a second bound argument. The run sends no other kind, so a list that
     the switches would now let go, but that the question did not name, stays here;
   - for the four steps tied to a window or tab, that window or tab (`targets.locate` at tier 1 and above: window id,
     class, title and process, plus the tab and its address when the Bridge add-on reports them). A changed page or
     window sends nothing ("The tab in the window titled … changed since you asked, so I did nothing.", existing).

   One approval is one send. Each new "summarize this page" asks again. No lease covers these: the fix job's lease
   lists run, apply and undo only. There is no standing consent.
5. **Refuse when authorization is absent or denied.**
   - Reject, a timeout, a newer command in its place and Stop all send nothing.
   - Read-only mode refuses before anything is asked or sent (D4).
   - A dry run sends nothing, and its preview says what would go where.
   - A run without a bound route sends nothing to a cloud model: it behaves as if no cloud model were set up (D5).
     That covers a direct handler call, or `open_best`'s inner pick if the binding were not passed on.

**Unchanged.**
- On a local route (the first ready model of the route runs here) nothing is asked, as today.
- The switches keep their meaning, which is what may go at all. They no longer authorize by themselves.
- With `cloud_page_text no`, summaries say the key sentences, or why not, exactly as today; `tests/test_routes.py`
  pins it.

**Proposed sentences** (D2). `<models>` is `controls.route_phrase`, for example "DeepSeek, then OpenAI models through
OpenRouter, cloud models each named in the plan". `<words>` is the person's words as the goal line already shows them.

| Capability | Question |
|---|---|
| `summarize_page` | Say approve to send this page's title and text to `<models>`, to summarize the page in front. |
| `summarize_it` | Say approve to send that page's title and text to `<models>`, to summarize the page I opened last. |
| `choose_option`, search results with `cloud_page_text` | Say approve to send your words and the search results on the screen to `<models>`, to pick the option that fits: `<words>`. |
| `choose_option`, another list with `cloud_choice_text` | … your words and the options on the screen … |
| `choose_option`, words only | Say approve to send your words to `<models>`, to pick the option that fits: `<words>`. |
| `open_best` | as `choose_option`, ending "to open the one that fits: `<words>`." |
| `find_folder` | Say approve to send your words to `<models>`, to find the folder for `<words>`. With `cloud_choice_text`: "your words and your folder names". |
| `open_folder_for` | as `find_folder`, ending "to open the folder for `<words>`." |

No other approval sentence changes, and no wake-word rule changes (D3 is the consequence of an existing rule).

## 3. Affected command paths

- **Phrases.**
  - `choose_option`: "choose for me", "pick the best one for me", "which one should i choose", "which one is about …",
    and "i like …" or "i prefer …" while a list is in front (`choose.py:200-236`).
  - `open_best`: "open the one about …", "play the one about …".
  - `find_folder`: "which folder has …", "where do i keep …"; `open_folder_for`: "open the folder for …"
    (`folderpick.py:84-95`).
  - `summarize_page`: "summarize this page", "summarize the page", "give me a summary of this page", "what is this page
    about" (`controls.py:418-419`); `summarize_it`: "summarize it".
  - A pack also claims words for the screen in front: "i want the one that explains …" over search results.
- **Other ways in**, each gated at the step by the same runtime:
  - a model's plan (`planning.build_plan`: each line planned again);
  - autopilot steps (`stepcheck.check_step` plans each at the tier of its words, `stepcheck.py:80`; the runtime asks at
    the step, as for the routed seven today);
  - multi-step tasks and schedules (`Runtime.spec_for`, which binds the route ahead for routed capabilities,
    `runtime.py:281-287`).
- **Send sites.** `options.choose` (called only at `choose.py:435` and `folderpick.py:178`) and `codehelp.py:260`
  (reached only by the two summary handlers). A grep of every model request in `src/` finds no other caller.
- **Not I-1** (other model requests, already asking or decided elsewhere):
  - the routed seven, `explain_with_claude` and the rewrite already ask;
  - the free question answer, compose, write-into-a-field, the model plan and autopilot planning are I-2 (§5).

## 4. Authorisation boundaries

| Situation | Today | After the fix |
|---|---|---|
| Ordinary mode, cloud route | runs at tier 0 or 1, sends, no question | asks (tier 2); sends after approve, to the named models only, only the named data |
| Ordinary mode, local route | runs, the local model reads it | unchanged |
| Read-only mode, cloud route | the four tier-0 ones send | refused before anything is asked or sent (D4) |
| Dry run | nothing runs | nothing runs; the preview names what and where |
| Hands-free, no name | 9 phrases send | the 9 need her name (D3); with it, the question as above |
| Hands-free, answer | — | "approve" answers a waiting tier-2 question without her name, as for every tier-2 question |
| Autopilot, model plan | the step runs at tier 0 or 1 | the step asks when it runs; the task waits for that approve and goes on after it (`orchestrator.py:159-165`, `393-419`) |
| Schedule | fires at tier 0 or 1 | its preview says it will ask; each fire asks |

- **Who decides.** `policy.gate`, from the tier the registry computes. The tier rises only from the bound route, which
  the binder always overwrites, so a step that names its own route (a model's plan) cannot lower it.
- **Where the send happens.** Inside the handler, after the gate. Until RFC-01's effect guard exists (unit A8), the
  handler's own check and the tests are what keep a send within the bound route and data.
- **Owner and trail.** The question is the runtime's (owner `runtime`); asking writes "requested" to the approvals
  trail (`approvals.py:126`) and the step's audit record carries tier 2 and the bound route.

## 5. Cloud disclosure risks

**Today (P0).** In ordinary and in read-only mode, the person's words, the visible search results and a page's title
with up to 6,000 characters of its text go to the first ready cloud provider (OpenRouter on the shipped config) with
no question and no provider named. In hands-free mode 9 nameless phrases can trigger it.

**After the fix, still open:**
- **R1, I-2's paths.** These send the person's words or page-derived text with no question:
  - the free question answer (`ptt.py:1052-1069`), compose (`ptt.py:941`), write-into-a-field (`ptt.py:914`) and the
    model plan;
  - autopilot planning, whose observation (`ptt.py:989-1008`, `planner_notes`) carries window titles and notes and,
    with `cloud_page_text` on, the last page summary and the search result titles.

  I-2 fixes these after the five (D6); Ahmad's wording "user text … page summaries" touches them.
- **R2.** OpenRouter may forward a model id to another company's host; the question names makers and services, not
  hosts (DECISIONS 2026-11-11, round-3 notes; open).
- **R3.** In hands-free mode an "approve" without the name answers a waiting tier-2 question (the existing rule for
  every tier-2 question).
- **R4.** The approval binds the kinds of data and the page, not the exact text. A page that changes its text without
  changing its title or address is sent as read when the step runs. Binding a digest of the text would mean reading
  the page, and scrolling it, before asking; that is not proposed.
- **R5.** Once sent, the provider's terms and retention apply (I-7's concern).

**Risks in the fix itself** (each gets a test in its PR):
- `registry.validate` calls a pack's `valid` with every argument (`registry.py:172-173`) before it sets the route aside
  (`197-199`). The packs check `set(arguments) == {"want"}`, so the bound arguments must be set aside first.
- `summarize_it` already has a binder, its page check (`remember.py:533`): the route binder must add to it.
- `open_best` picks through `run_choose` (`choose.py:456`) and must pass the binding on. Otherwise failing closed makes
  it pick with the local model only.
- Autopilot plans these at the tier of their words, and `autopilot._repeats` (`autopilot.py:870-876`) judges repeats by
  that tier, so a research plan keeps summarizing each opened result and asks before each send. This must be pinned.
- A schedule recorded before the fix fires on a cloud route at tier 2 and is refused with "Where it would send its
  files changed since you scheduled it …" (`runtime.py:573-580`). "its files" is the wrong noun for these six (D2).
- `ptt.py` (1,943 lines, its budget) and `autopilot.py` (1,092) are not touched.

## 6. Regression tests

`tests/test_cloud_disclosure.py`, added to the safety category of `scripts/test_report.py`. Every model is a fake.
- **The 13 marked tests** are strict expected failures (`pytest.mark.xfail(strict=True, raises=AssertionError)`). Each
  fails on today's code at an assertion, and only an assertion failure counts as the expected one. The fix removes the
  markers; a marker left on a test that passes fails the run.
- **The other 3** pin what must not change and pass today.

| Test | Shows | Today (`--runxfail`) |
|---|---|---|
| summary asks first, naming the provider and the page; approve sends once, tier 2 | requirements 1–3 | the summary is said at once; the cloud model got the page |
| a rejected summary sends nothing | 5 | the page went before the reject |
| read-only mode sends no page text | 5 | the page went |
| providers changed after the question get nothing | 4 | no question; the page went |
| a page changed after the question is not sent | 4 | no question; the page went |
| a summary run without a bound route sends nothing | 5 (fail closed) | the page went |
| local route: summarized at once, the cloud gets nothing (unmarked) | unchanged | passes |
| `cloud_page_text` off: the existing sentence, nothing sent (unmarked) | unchanged | passes |
| choosing among search results asks first, naming the provider, the words and the results | 1–3 | picked at once; the words and four titles went |
| the words alone are asked about too | 2, 3 | picked at once; the words went, and the reply said the list did not leave |
| "open the one about" asks before it sends or opens | 3 | opened at once |
| hands-free words without the name send nothing | wake word | admitted; the words and titles went |
| a local model chooses at once (unmarked) | unchanged | passes |
| "which folder has" asks first, naming the provider and the words | 1–3 | picked at once; the words went |
| "open the folder for" asks before it sends or opens | 3 | opened at once |
| read-only mode sends no words | 5 | the words went |

The hands-free test holds under any answer to D3: it asserts only that nothing leaves before an approve.

**Existing tests the fix changes** (found by search; the fix's whole-suite run gives the final list):
- `tests/test_folderpick.py`, `test_a_cloud_model_gets_your_words_and_never_the_folder_names`;
- `tests/test_choose.py`, `test_a_cloud_model_gets_only_the_words_unless_choice_text_is_on` and
  `test_result_titles_are_page_text_and_follow_cloud_page_text`.

Each expects a pick at once from a cloud model and gains the question and an approve. The fix's PR also pins:
- the exact sentences (D2);
- the 9 phrases' status (D3);
- the plan text;
- a schedule's preview and fire;
- an autopilot research plan that asks before each summary.

## 7. Expected compatibility effects

1. On a cloud route each of the six asks before it sends: one more exchange per use, every time.
2. Research goals ask before each page summary is sent (the plan waits at each).
3. Hands-free: the 9 nameless phrases need her name; the direct phrases go from 415 to 406 (D3). The grammar, the
   planner and the golden phrases (`tests/fixtures/parse-golden.json`) are unchanged.
4. Read-only mode: on a cloud route, the six are refused before anything is sent (D4); on a local route, unchanged.
5. `open_best` and `open_folder_for`: one question covers the send and the open (tier 2 covers their tier 1).
6. Schedules of these commands say they will ask, and each fire asks. One made before the fix is refused at its next
   fire on a cloud route and must be made again.
7. The audit record of these steps gains the bound route and the kinds of data sent; the approvals trail gains one
   "requested" event per question.
8. A local route, the switches' meaning, dry runs and every other capability's sentences: unchanged.

## 8. What the fix would change

**Files** (an outline for approval; each claim is tested in the fix's PR):
- `registry.py`: the six join the routed mechanism next to `ROUTED`: a binder, `route_tier`, and the bound arguments
  `route` and the data kinds. `validate` sets the bound arguments aside before a pack's `valid`.
- `choose.py`, `folderpick.py`, `codehelp.py`, `remember.py`: ask through `llm.routed` (no bound route: no cloud),
  send only the bound kinds; `open_best` passes its binding on; the `codehelp` docstring corrected.
- `controls.py`: the goal line says what is sent for the six; `task.py`: the plan text says it too.
- `runtime.py`: the schedule refusal's noun, if D2 approves it.

**Not touched:** `ptt.py`, `autopilot.py`, `handsfree.py`, `policy.py`, `approvals.py`, other capabilities' sentences
and the wake-word rules.

**Order in the PR:** the markers come off one test at a time, each with the code that makes it pass. Then come the
whole suite, ruff, `mypy --strict`, the gate, an independent review and Ahmad's word before merge.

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
  - (b) keep them nameless and let them ask: a rule change in `handsfree.py` that lets a video start a question;
  - (c) nameless only on a local route: `direct` would read the live route, where today it reads the words alone.
- **D4, read-only mode on a cloud route:**
  - (a) refuse before anything is sent, as the routed seven do today (recommended);
  - (b) run without a cloud model (key sentences, word match) and say so.
- **D5, failing closed without a bound route:**
  - (a) for the six in this PR (recommended);
  - (b) the routed seven too, where a direct call keeps the whole chain today (`llm.py:864-865`; only tests call them
    so).
- **D6, scope:**
  - (a) I-1 is these six; the paths of R1, including the autopilot planner's page summary and result titles, stay for
    I-2 (recommended);
  - (b) bring the planner's observation into I-1. It is in `ptt.py`, which is at its line budget.

## 10. Live checks (MANUAL-PENDING, need Ahmad)

A regression test is not evidence of live behaviour. After the fix, with Ahmad's go-ahead (each check costs a few
cloud requests on his key), push to talk only:
1. "summarize this page" on a real page: the question names the providers and the page. "reject": nothing in
   `state/logs/model-usage.jsonl`. "approve": the summary, and one usage line.
2. "which one is about …" over DuckDuckGo results: the question names the words and the results.
3. In read-only mode, "summarize this page" is refused and no usage line is written.

Hands-free stays off (`hands_free: false`); its nameless phrases are checked live only if Ahmad turns it on.
