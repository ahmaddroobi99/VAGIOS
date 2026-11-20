# Decisions: Phase C, I-1 cloud disclosure, the fix (branch fix/i1-cloud-disclosure-fix, 2026-11-16)

Per-batch entry file. It continues `docs/log.d/2026-11-16-i1-cloud-disclosure.decisions.md`. Ahmad merged that
batch's write-up and failing tests as PR #61 (`be0c6ca`, 19:03 MST), at `7c6fbba`, before the fix reached its
branch. The fix's commits (`684bb37`, `a41520d`, `844fd50`) are unchanged. Their entries were written onto the old
batch's files, which are on `main` and append-only, so they are moved here word for word.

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
