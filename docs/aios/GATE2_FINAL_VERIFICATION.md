# GATE-2 final verification — every acting path through the RFC-01 gateway

**For:** Ahmad, and GATE-3's agent. **Status: CERTIFIED (engineering); human acceptance pending.**
- **Branch:** `feat/aios-gateway`, worktree `.claude/worktrees/aios-gateway`. It descends from the Phase 1–2
  documentation commit `3651fb2`, which descends from the validated feature commit `c58b4c8`.
- **Certified commit:** `7bf83ef`. Every check in §3 ran on it.
- **Branch head:** the commit that adds this document to `7bf83ef`; it changes no code, test, script or config.

On Ahmad's word (2026-11-19, "now begin implementation and push then rerun to test"), `feat/aios-gateway` was pushed to `origin` at `7bf83ef` as a new branch; nothing is merged into `main` and no pull request is open. The running Voice OS was never touched by this work: it ran as pid 3092
until the machine rebooted on 2026-11-19 at about 09:24, and the system started it again as pid 3038. Hands-free is
off (`state/settings.json`). RC1 is **not** claimed ready.

Evidence paths such as `certify-gate2/…` and `verify-gate2-round4/…` are relative to the local evidence folder
`state/backups/program/aios-2026-11-18-phase3/`, which is not in git.

Status words: DONE (verified by a command or a test named here), PARTIAL, OPEN, BLOCKED.

## 1. What GATE-2 is

GATE-1 built RFC-01's gateway and the C2 effect log, and moved the runtime's capability steps onto them. GATE-2 moved
every remaining acting path onto the same gateway, as RFC-01 A6, A7, A7+, Q2 and A10 and sink items E1–E10. It applies
Ahmad's GATE-1 security decisions of 2026-11-18:
- **E2–E6, cloud requests:** each send needs a real, scoped authorisation from the configured consent. It fails
  closed, and "recording is not authorizing".
- **E7, undo:** the undo runs without a question only when all four of these hold:
  - the operation is identified;
  - the target is still valid;
  - the restore is reliable;
  - the undo is authorised.
- **E8, bulk cancel:** it is confirmed, names its scope, and gives each item's outcome.
- **E1:** BC-8.
- **E9 and E10:** removed or refused, with no direct-call bypass.

### Units (GATE-2's agent, from `b9c1201`)

| Unit | Commit |
|---|---|
| GATE-1 residuals | `34b7061` |
| A6: the actor's questions and the fix job's lease | `1a42803` |
| A7 and A7+: field dictation and the typing pairs | `90808b9` |
| Q2: the listen path's one gateway (BC-5) | `6e011a9` |
| E2–E6: model requests on the configured consent (BC-11) | `e2e0597` |
| E7 and E8: the writer's undo (BC-9) and cancel all (BC-10) | `aff5186` |
| E1: the add-on lookup (BC-8) | `b55ab27` |
| E9 and E10 removed | `09206bb` |
| M1 and M7 non-effect proofs | `1fabdbf` |
| Concurrency and child processes | `b97a747` |
| A10: no private broker or memory log | `3437789` |
| Inventory | `72e7456` |
| Records | `e965bd1` |
| The order-dependent timing test (the coordinator, decisions entry 46) | `2701eee` |

### Fix rounds after independent review

| Round | Commits | What drove it |
|---|---|---|
| 1 | `d22fec1`..`38dd7f3`, records `397af7b` | the first three reviews: consent FAIL, C2 FAIL, auth PASS WITH FIXES |
| 2 | `5adad87`..`b384d78`, records `3812dcf` | re-check 1 (consent FAIL with a High; C2 FAIL); the independent tests B1 and B2 |
| 3 | `9308cae` | re-check 2 (consent FAIL, a Medium) |
| 4 | `0286c01`, `8eb7a21`, records `0147375` | re-check 3 (consent and C2 FAIL, a Medium each); the independent sweep and B2 additions |
| 5 | `7bf83ef` | tests and contract text only: a flaky test, C2 N10, C2 N9 |

The detail for every finding (its commit, its tests, and the test failing on the commit before its fix) is in
`state/backups/program/aios-2026-11-18-phase3/gate2-fixes.md`. The reasoning is in decisions entries 33–105
of `docs/log.d/2026-11-18-aios-gateway.decisions.md`.

## 2. What changed for the person (behaviour)

- **Cloud sends (E2–E6).**
  - Each request is decided by the gateway on `config/agent.txt` as it reads at that moment: the providers line, the
    route lines and the five sharing switches.
  - The grant is bound to its route and to the kinds of content it carries.
  - Stop ends a send before each provider, model and retry, the Claude API's included.
  - A consent the gateway did not compute itself is refused.
  - The autopilot keeps every text with what it reveals, from where the text enters (a step's reply, what a round
    says after "approve", each observation line, each model answer). It builds requests from those labelled parts.
    On a cloud route, a part whose switch is off is replaced whole by "[checked on this computer; the details stay
    private]".
  - A missing `config/agent.txt`, an unreadable one, or one with an unreadable line sends nothing. `voice-os check`
    names the line.
- **Undo (E7).** "undo last action" runs without a question only under a grant derived from the revision's own
  approved decision. The editor must hold exactly that revision, and the restore must be read back. Otherwise it
  refuses, or says BC-9's words, and keeps the original.
- **Cancel all (E8)** asks, naming the schedules and timers. It cancels only those, gives each schedule its own row
  with its outcome, and says BC-10's words when some were gone.
- **The records.**
  - Every path's C2 events now end in what was proved: `verified`, `verification_failed`, `failed` (with
    `unreached` or `sent_no_answer` for a send) or `cancelled`, with execution `not_started`, `returned` or
    `cancelled`.
  - A send's record names its route, its kinds, and the configured model that answered.
- **The exact words** (BC-8 to BC-12 and every new sentence) are in `gate2.md` §6 and in `gate2-fixes.md` "New
  words", round by round. All are listed in §8 for Ahmad to confirm.

## 3. Certification evidence

All of these ran on `7bf83ef` unless stated otherwise.

| Check | Command | Result |
|---|---|---|
| The gate's 13 static checks (base, mypy --strict, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs) | `scripts/gate.py --committed --base 3651fb2` | PASS, all 13, exit 0 (`certify-gate2/gate-7bf83ef.txt`) |
| The whole suite, on a clean export, HOME a temporary folder, under the shared lock | `pytest -q -p no:cacheprovider --junitxml=…` | **3522 passed, 0 failed, 0 errors, 0 skipped**, 9674 subtests, 753 s (wall 12:50), peak RSS 1.35 GB, exit 0 (`certify-gate2/suite-7bf83ef.txt`, JUnit `suite-7bf83ef.xml`) |
| By category (`scripts/test_report.py`) | — | unit 812, integration 441, speech 248, browser 298, memory 114, **safety 1372**, agents 237; 0 failed in every category (`certify-gate2/suite-7bf83ef-categories.txt`) |
| T6 sentinel suites (17) + every gateway, consent, approvals, routes and independent suite, on a clean export | `verify_gate2_r4.py` | 823 passed, 0 failed, 1285 subtests (at `8eb7a21`) |
| Mutation testing | the four rounds' scripts (§4) | §4 |
| Independent tests (B1, B2, the sweep, B2 additions) | in the whole suite | 68 tests, all pass |

Resource note: the suite peaks at about 1.35 GB RSS and takes about 13 minutes on this 7.4 GiB machine, alongside
Firefox and VS Code. Every heavy run held `state/pytest.lock`.

## 4. Mutation testing (each mutation puts one protection back; a test must fail)

| Round | Head | Mutations | Result | Evidence |
|---|---|---|---|---|
| 1 | `397af7b` | 17 | 17 caught | `verify-gate2-round1/SUMMARY.md` |
| 2 | `3812dcf` | 38 | all caught by some suite. One was equivalent (`Grant` has `eq=False`); its by-id form is caught. | `verify-gate2-round2/SUMMARY.md` |
| 3 | `9308cae` | 48 | all caught by some suite | `verify-gate2-round3/verify.log` |
| 4 | `8eb7a21` | 57, plus 2 re-run in a valid form | all 57 caught by some suite (2 first written invalid, re-run valid and caught); `7bf83ef` changes only comments in `src` (`certify-gate2/src-diff-8eb7a21-7bf83ef.txt`) | `verify-gate2-round4/` |

Where the independent B1, B2 and sweep files apply, they ran **alone** first, as milestone B asks.

What the independent files do not catch alone (each is caught by the other suites):
- B1's fail-closed default for unlabelled text: every path B1 drives labels its text;
- the reviewer's two-test R2-2 file alone, against the strict reader;
- the model-id shape check, which is now a second guard behind the configured name.

The reviewers ran their own mutants too: X1–X42 in round 1, Y1–Y13 in round 2, Z1–Z6 in round 3, and W1–W9 in
round 4. All were caught, apart from equivalent ones and W7, which round 5 closes (W7 at `7bf83ef`: caught by `CancelAllTests.test_n6_on_a_question_s_action_cancel_all_and_making_a_schedule`, `certify-gate2/w7-7bf83ef.txt`).

## 5. Independent reviews

Three reviewers looked at GATE-2: authorisation, consent (cloud sends) and C2 (the effect log and concurrency). Each
re-checked their own findings with their own probes after every round.

| Round | Head | Authorisation | Consent | C2 |
|---|---|---|---|---|
| first review | `2701eee` | PASS WITH FIXES (4 Medium) | FAIL (3 High, 1 Medium) | FAIL (1 High, 7 Medium) |
| re-check 1 | `397af7b` | PASS | FAIL (1 High, 3 Medium) | FAIL (1 Medium) |
| re-check 2 | `3812dcf` | PASS | FAIL (1 Medium) | PASS |
| re-check 3 | `9308cae` | PASS | FAIL (1 Medium) | FAIL (1 Medium) |
| re-check 4 | `0147375` | **PASS** | **PASS** | **PASS** |

The reports are `review-gate2-{auth,consent,c2}.md` and `…-recheck{,2,3,4}.md` in the evidence folder.

**Every finding above low is resolved.** Each was confirmed fixed by its own reviewer, with a probe, and with a test
that fails on the commit before its fix. The High and Medium findings were:
- **Consent:**
  - H-1: undeclared content in autopilot requests. It took three rounds, and the mechanism was redesigned in round 2.
  - H-2: Stop did not end the provider chain.
  - H-3: the settings were read only at start.
  - M-1: a forged consent was accepted.
  - N-1 to N-4: the approval path; leftover short pieces; model-written text; the Claude SDK's own retry after Stop.
  - R2-1 and R3-1: commands mislabelled as revealing nothing.
- **Authorisation:** M-1 to M-4: a refused phrase's window; the undo's approval; refusals made before the gateway saw
  them; E8's outcomes.
- **C2:**
  - H1: the undo's approval.
  - M1 to M7: false "completed" records; untracked typing helpers; the original lost after a failed undo; a Stop race;
    and three test-quality findings.
  - N1: the page aim recorded as proved.
  - N8: a send recorded as unreached after it had left.

**The independent test author (Ahmad's milestone B)** wrote 68 tests from his requirements, without reading the
engineer's or the reviewers' tests:
- `test_autopilot_private_text.py`, B1, 33 tests;
- `test_single_schedule_cancel.py`, B2, 13 tests;
- `test_autopilot_private_text_sweep.py`, 14 tests;
- `test_single_schedule_cancel_more.py`, 8 tests.

They found 14 defects (D1–D11 at `397af7b`, then D1–D3 at `9308cae`), and all are fixed. They were committed byte for
byte, and the coordinator checked the hashes. The one later change, B2 #13, was the author's own revision after it
agreed with the coordinator's N6 decision. Its reports are `b-tests/REPORT.md` and `b-tests2/REPORT2.md`.

## 6. Ahmad's milestone B, item by item

| Requirement | Evidence | Status |
|---|---|---|
| **B1**: private text withheld when authorisation is absent | B1 #2–#8, #9–#12; the sweep's 22-capability class sweep with canaries in 13 sources | DONE |
| **B1**: only approved data reaches cloud providers | B1 #13–#18, #27, #30 (sent and declared when the switch is on) | DONE |
| **B1**: local-only operations transmit nothing | B1 #21–#23 | DONE |
| **B1**: Stop prevents later provider attempts | B1 #24 (five subtests: no later model, provider or retry), #25 | DONE |
| **B1**: authorisation bound to the correct request | B1 #27, #28, #29; `ForgedConsentTests`; the consent bound to its owner, capability and purpose | DONE |
| **B1**: cancellation and failure reported accurately | B1 #25, #31–#33; `SendFailureTests`, `RetrySentTests` | DONE |
| **B2**: existing schedule | B2 #1 | DONE |
| **B2**: nonexistent schedule | B2 #2 | DONE |
| **B2**: already-cancelled schedule | B2 #3, #4 (two cancels at once) | DONE |
| **B2**: cancellation failure | B2 #5–#7 (failed write: `failed`; write not read back: `verification_failed`) | DONE |
| **B2**: authorisation denial | B2 #8–#11 (read-only, dry run, an unrecordable log, Stop first); B2 additions (the lock held by another process) | DONE |
| **B2**: interrupted by Stop | B2 #12, #13; B2 additions (three Stop timings, and a crash mid-cancel with SIGKILL) | DONE |
| **B2**: records distinguish requested, attempted, completed, failed and cancelled | the exact event sequences in every B2 test; `authz.outcomes` readings | DONE |

## 7. Remaining limitations, carried to GATE-3

All are low or info. None allows an unauthorised effect today. GATE-3's step 0 takes them.

- **Auth N4-1:** focus lost inside the paste helper's own ~50 ms window still drops an earlier revision's recovery.
  The undo then refuses safely.
- **Auth N4-2:** an undo whose paste was never attempted still spends its derivation.
- **Consent R4-1 and the N-5 residual:**
  - The delegation pin and the model-ask pin are static. They miss shapes absent from today's code: `import … as`, a
    dotted module path, a helper in another module, a capability-table `.run`, `getattr`/`__getattribute__`,
    `http.client`, a direct `opener`, curl in a subprocess, `messages.batches`.
  - GATE-3's `require("cloud_send")` at the send primitives is the real fix.
- **Entry 85:**
  - Helpers outside a phrase, and the clipboard helpers, are time-limited (2 s) but not tracked by Stop's token.
  - Typing's time limit has no ceiling.
  - The EXEMPT helpers must stay out of `tracking`.
  - A model asked directly, outside `consent.Gated`, is decided by nothing until the guard.
  - A fix job that fixed nothing reads `completed`.
  - The other actor questions end at a bare `completed`.
- **C2 information:**
  - With several brokers on one trail, the exit flush order can interleave lines; each line carries its time.
  - `authz.outcomes` reads both kinds of `cancelled` alike; the events tell them apart.
- **`authgate.MODE` is still `"off"`.** The second line, no effect without a live grant at the primitives, is
  GATE-3's job.

## 8. For Ahmad to confirm (decided overnight; each has its alternatives in the decisions file)

- **Behaviour changes and words:**
  - BC-8 to BC-12, with the variants of each round: BC-10's timers and dry-run preview, BC-11 on its own, the bare
    "Stopped.", the dictator's "That did not land in the field.", entry 76's BC-9 repeat, and entry 87's check
    sentence;
  - F-2 and F-3 from GATE-2's units.
- **Consent and settings:**
  - entry 73: a missing or doubtful `config/agent.txt` sends nothing (the live file reads cleanly);
  - entry 74/98: the record names the configured model that answered;
  - entry 86: a window's WM_CLASS counts as screen text;
  - entry 87: `-`, `:` and `=` spellings read as the settings they name;
  - entry 60: `model-usage.jsonl` is not written in read-only or dry run (not an audit sink);
  - L-1: the router ids the senders skip, against "preserve the configured chain".
- **Undo and schedules:**
  - entry 51 (P1b): the undo of an unverified replacement runs (all four E7 conditions are re-checked at undo time);
  - entry 70: "Cancelled 0 of N…" when everything was gone;
  - entry 71: the timers are kept when cancel all's write fails;
  - L-6: the single named cancel stays at tier 1 (AGENTS.md §6's "no delete without tier 3" and Voice OS's own
    schedules).
- **The C2 contract:** entries 92, 93 and 99–102: `unreached`/`sent_no_answer`, execution `returned`, `not_started`
  only when the body says so.
- **Audit sinks:** `approvals.jsonl.lock` is added; `effects.jsonl` is still open from GATE-1 (I1).
- **Open policy, I-2:**
  - asking every time versus the configured consent;
  - sends in read-only and dry run (the free question and the plan request still send; compose and "write here" send
    nothing in read-only);
  - the window title in plan prompts.
  - GATE-1's F-1 is still open too.
- **Incidents, for the record:**
  - One of the test author's round-2 probes ran `open_console` for real. The desktop opened a local
    `voice-os-console-*.html` page in the default browser. No data left the computer; a tab may remain.
  - The machine rebooted at about 09:24 on 2026-11-19 and wiped `/tmp`. The work was rebuilt from commits and the
    durable evidence folder, and the round-3 whole-suite run it cut was voided and redone.
  - GATE-2's first pass committed five units after a failing targeted run (`verify-gate2/SUMMARY.md`).

## 9. GATE-3 handoff contract

- **Start:** a new branch `feat/aios-guard`, in a new worktree `.claude/worktrees/aios-guard`, from `7bf83ef` (created 2026-11-19; this document's commit is merged into it).
  `feat/aios-gateway` is closed to further commits.
- **What GATE-2 guarantees the guard:**
  - Every acting path in the 66-row inventory has a gateway decision (`docs/aios/GATEWAY_INVENTORY.md`).
  - Every effect block writes `attempted` durably before its effect, or runs nothing (C2).
  - Typing parts call `phrases.acting()` before each desktop effect, and no window comes forward without a grant.
  - A consented send's grant carries its route and kinds.
  - Desktop helpers inside a phrase are tracked and time-limited.
  - `OWNER_TIERS` holds 25 pairs; `EXEMPT` is pinned.
- **What GATE-3 must deliver:** Ahmad's milestone D, as written into `GATE3_BRIEF.md`:
  - D1, observe at every primitive, with structured observations (site id, capability, declared effects,
    authorisation context, target, decision, operation, correlation id, timestamp; no content);
  - D2, the sink scanner re-run, with the five-category classification and evidence for every exemption, and zero
    unresolved bypasses;
  - D3, enforce every kind after the observe-mode compatibility gate, with the eight requirements tested.
  - A kind that cannot be enforced is BLOCKED, never left in observe silently.
- **Step 0 takes §7's residuals.**
