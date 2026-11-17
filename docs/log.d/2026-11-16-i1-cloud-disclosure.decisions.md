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

## 2026-11-16 — independent review of `99b8bcb` and the corrections

A fresh agent reviewed the write-up and the tests, read only, against the code (verdict: request changes; the approach
holds). I checked each finding against the code before acting on it; all held. One sentence of E2 was imprecise ("today
they refuse a bound route"): my probe shows that today all six refuse a route as an unexpected argument, and that they
refuse it through `valid` once given the proposed bound arguments.

- **Errors, corrected:**
  - E1. The page-changed test passed with or without page binding, because the new page had no words. It now has
    words of its own, and the test asserts the refusal as well as no request.
  - E2. The `valid` call is at `registry.py:169-170`, not 172-173. It returns there, so the route set-aside at
    197-199 is never reached for the packs.
  - E3. The read-only live check relied on the usage log, which read-only mode never writes (`restricted.quiet`). It
    now uses the spoken refusal and the audit record.
- **Weaknesses, corrected in the write-up:**
  - R1 now names the autopilot's `_progress` replies, which reach the plan and check routes whatever the switches say
    (W1).
  - "choose for me" sends remembered likes the question did not name: the binder resolves them first (W2).
  - §8 and §5 now cover:
    - `spec_for` binding the six;
    - the binder reading the handler's model and switch;
    - the summary handler keeping its switch check first;
    - `validate` on both paths;
    - `summarize_it`'s binder order (W3).
  - The C0.x ratchet gains four names; that is D7 (W4).
  - Six compatibility effects were added (W5): summaries need Firefox in use; the folder steps can go stale; models
    that pick for themselves drop out; the autopilot's plan preview does not announce the waits; "what did you do"
    and the dry-run preview change wording.
  - The data descriptions now cover the folder list's places and contents and the theme picker's full list (W6).
  - Five tests were added or strengthened (W7): data kinds bound, "choose for me", "summarize it", `open_best`'s inner
    pick after approve, and the switch-off guard through the actor with a real `CloudModel`.
  - The two "did not leave this computer" replies stay, and why (W8).
  - D3's options (b) and (c) are fully costed (W9).
  - Notes taken: the "i like …" path, the hands-free sentence, the tab binding only for summaries, `openrouter-free`'s
    named free models, and what one approval covers. D8 offers landing the tests as expected failures as a choice.
- **The marker, tightened:**
  - The review found that a bare `assert` inside Voice OS would also have counted as the expected failure (42 such
    asserts in `src/`, one on this path, `runtime.py:910`).
  - The marker now expects only `Gap`, the test classes' own `failureException`.
  - A scratch test confirmed: a failed check of the test is the expected failure; a bare `assert` in the code, any
    other error, a marked test that passes and an unmarked failure all fail the run.
- **Not re-checked yet:** these corrections were not reviewed again at the time of this entry.

## 2026-11-16 — re-check of the corrections (`090ec5c`)

The same reviewer re-checked `git diff 99b8bcb 090ec5c`, read only. Every earlier finding (E1–E3, W1–W9, the notes)
is resolved, and resolved correctly. My correction of its E2 wording holds by its own probe.
- **New error:** one wrong quotation. `summarize_it`'s refusal is "invalid argument values: route" (it has no `want`),
  in the write-up and the test log.
- **Wording notes:**
  - "asks no model" with `cloud_page_text no` holds on a cloud-first summary route only (`codehelp.py:222`);
  - the hands-free bullet sends the results only while `cloud_page_text` is on;
  - the "Summary while another app is in use" row holds on a cloud route only;
  - the replan, check and decide requests also carry the observation ("Now on the screen", `autopilot.py:815`,
    `852`, `891`);
  - `autopilot.py` is at its line budget too;
  - the "choose for me" test shows requirement 2; the binding after approve is the fix's own test.
- **Marker caveat:** a failed check inside a `setUp` would also count as the expected failure; no class in this file
  has a `setUp` with checks.
- **The marker works as described in this file**, by its scratch tests: own check XFAIL; bare `assert`, `TypeError`,
  a passing marked test, `setUp` errors and a class without `failureException` all FAILED; a teardown error fails the
  run.

All corrected in the next commit, which changes documents only, so the whole-suite run at `090ec5c` stands for it.
Plain unittest's report of the 16 marked tests as failures, which the reviewer did not run, I ran (test log).

## 2026-11-16 (evening) — Ahmad's approval, and the fix

- **Ahmad's answers (2026-11-16, in reply to three questions):**
  - PR #59: "Push fix, then merge". He had already merged `f9d8455` himself (`0d2366b`, 18:10 MST) before the fix
    reached the branch, so the one-sentence fix is PR #60, made from `main`.
  - I-1: "Approve all": D1 the approach, D2 the sentences, D4 read-only refuses, D5 fail closed, D6 the autopilot
    paths stay in I-2, D7 four more names in the C0.x pin, D8 the tests as expected failures.
  - D3: "Need the name": the nine nameless phrases need her name under the existing safe-direct rule, with no change
    to `handsfree.py`.
- **Choices in the fix:**
  - **The binder lives in a new leaf module, `voice_os.cloudsend`, not in `registry.py`.**
    `tests/test_capability_contract.py` requires every pack capability in the registry to be the pack's own object,
    so the packs (`choose`, `folderpick`, `remember`) declare the binder, `route_tier` and the bound arguments
    themselves. The registry binds only `summarize_page`, a control, as it binds `ROUTED`. `cloudsend` imports what
    it reads inside its functions, so every one of them can import it without a cycle.
  - **"choose for me" with nothing liked yet binds a local route.** Nothing would be sent, so it asks no question;
    "Tell me what you like, …" is said as today. With something liked, the likes become the step's words, so the
    question says them.
  - **A summary run with no bound route, or a bound local route whose local model is gone,** says the key sentences,
    or "Summarizing needs a language model: no model on this computer is ready, and no question let a cloud model
    read this page. Say read this page instead." The second sentence is reached only by a direct call or a model
    that disappeared.
  - **A schedule's refusal names what it would send** ("Where it would send your words changed since you scheduled
    it …"). The seven routed capabilities keep "its files".
  - **No change to** `ptt.py`, `autopilot.py`, `handsfree.py`, `policy.py`, `approvals.py`, or the routed seven's
    sentences or behaviour.
- **User documents:**
  - `docs/USER_GUIDE.md`: the choice rows and the summary row say they wait for `approve` when a cloud model would
    answer, and the "What leaves the computer" paragraph says what is asked.
  - `docs/AUTONOMY.md`: the summaries line says they ask first.

## 2026-11-16 (evening) — independent review of the fix (`684bb37`) and its corrections

A fresh agent reviewed `git diff 7c6fbba 684bb37`, read only. Its verdict was request changes: the mechanism holds,
with no path that sends without the question, but one approved sentence was missing and some guarantees had no test.
I checked each finding against the code.

**What it confirmed:**
- every way in goes through `_bind`, and `spec_for` binds the six;
- schedules ask at each fire, and a research goal asks before each summary;
- route, switch, page and mode changes are handled as §2 says;
- the direct phrases go from 415 to 406, exactly the nine;
- goal, plan text, preview and refusal are identical for all 759 fixed phrases (the six included, before binding) and
  21 routed goal lines, 780 entries in all;
- `validate` differs only for the six, over 2,530 cases.

**Corrections:**
- **E1.** The color theme picker sent every installed theme while its question said "the options in that list". It
  now has the kind `words,themes`, its own sentence, and a test both ways.
- **E2.** The autopilot test checked only `check_step`'s tier. It now runs the research goal and asserts the question
  before each summary.
- **E3.** Tests now cover each mutation that went uncaught:
  - a changed route for choices and folders;
  - a folder choice with no bound route;
  - the folder list when the question named only the words;
  - `open_best` sending only what its question named;
  - "summarize it" sending after approve;
  - `spec_for("summarize it")` binding its route before its page check;
  - a schedule's refusal;
  - "choose for me" sending the bound likes after approve.
- **W1.** `_bound_list` fails closed when a cloud route is bound without `sends` (unit test).
- **W3.** A schedule's refusal names what it would send whatever the route is now.
- **W4.** `validate` refuses an unknown `sends`.
- **N1–N4.** Comments corrected, and the plan text's "6,000" tied to `codehelp.MAX_CONTEXT_CHARS` by a test.

**For Ahmad (write-up §11):**
- W2: the folder list is said with parentheses, where §2 had a colon.
- The theme picker's phrase, "your words and every installed theme".
- N5, a reply that predates I-1: "… did not leave this computer" can follow a pick whose list was sent with approval.
  It needs his word for a separate change.

## 2026-11-16 (night) — re-check of the corrections (`4a2ea09`)

The same reviewer re-checked `git diff 684bb37 4a2ea09`. Verdict: approve. E1–E3, W1, W3, W4 and N1–N4 are resolved in
the code; the tests now catch M5, M6, M8, M10, M13, M21, M23 and its theme and refusal mutations. W2 and N5 are left
for Ahmad, as §11 says.

**New findings, fixed in the next commit:**
- W5: no test covered the refusal of an unknown `sends`. It has one now, and removing the check fails it.
- W6: importing `ResearchFlowTests` made pytest collect its 3 tests a second time in this file. The module is
  imported instead, so the file holds 36 tests of its own; the "38 passed" above counted those 3.
- N7: §11 said every finding was fixed, and cited the replies at `f9d8455`'s lines. It now names the two put to Ahmad
  and cites `folderpick.py:184` and `choose.py:479`.
- N8: the review's 780 entries were all 759 fixed phrases plus 21 routed goal lines. The entry above is corrected.
