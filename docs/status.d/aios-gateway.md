# aios-gateway (RFC-01 A1–A5 and C2 audit completeness; GATE-1 of Phase 3)

Branch `feat/aios-gateway` (worktree `.claude/worktrees/aios-gateway`), base `3651fb2`. Not pushed, not merged.

- [x] 0. Inventory `ccbf646`: `docs/aios/GATEWAY_INVENTORY.md`, 66 paths (C1's 60 plus 6 new); finding F-1.
- [x] A1 `fecddea`: `authz.Verdict`, `verdict_for`; `policy.gate` delegates.
- [x] C2 `b6466f6`: the effect-event contract and reader (`authz`), the writer (`authgate.EffectLog`,
  `state/effects.jsonl`).
- [x] A2 `a33f796`: `authgate.Gateway`, one per actor; Stop through it; BC-4 lines in the approvals trail.
- [x] A3 `46cfaff` (+ `472926a`): the runtime through the gateway; T6 sentinel; mutation check 88 errors.
- [x] A4 `ddc13d4`, A5 `c807252`: forms and the writer's revision through the gateway.
- Whole suite at `c807252`: 3202 passed, 0 failed, 9176 subtests, 423 s, runner peak RSS 1.09 GB.
- `ptt.py` 1,878 lines (budget 1,878). T1: 11 direct broker calls left outside the gateway (actor, window, listen path).

- [x] Review round (2026-11-18): the authorisation review (approve with fixes: H1, M1–M3, L1–L8, I2) and the C2
  review (request changes: C2-1 to C2-14) fixed in ten commits `9703cd7`..`e0372ba`, each gated; whole suite at
  `e0372ba`: 3256 passed, 0 failed, 9177 subtests, 423 s, runner peak RSS 1.15 GB. New sentence BC-12 (enforce mode
  only). Effect events schema `aios.effect-event/2`. For Ahmad: I1 (`effects.jsonl`, `.1` and `.lock` as audit sinks).

- [x] Review round 2 (2026-11-18): both re-checks at `51d79ae` failed (C2 N1 = auth N3, blocking: Stop waited on the
  effect log's lock; auth L6, blocking, latent). Fixed in five commits `c8e67da`..`749bd61`, each gated: Stop in two
  parts (in memory first, its records after), every wait for the log's locks bounded (0.2 s, then fail closed with
  the event kept back), fsync after the locks, the lock polled finely; the auth items (L6 pinned, N1, N2, N4
  `timed_out`, M1's pin by position); the C2 lows N2–N8 (recovery under the lock and once per log, the scripts'
  real-desktop parts on the durable log, shapes pinned, a failed folder sync fails the write, the lock file checked
  against its path). One reply changed (a Stop before the writer's question: "Stopped."). `PART_WAY` renumbered BC-12.
  `ptt.py` 1,877 lines (budget 1,877). Whole suite at `749bd61`: 3270 passed, 0 failed, 9189 subtests, 426 s, runner
  peak RSS 1.26 GB. Residuals: decisions entry 29. GATE-2 not started.

- [x] Review round 3 (2026-11-18): both re-checks at `d24bb36` passed; six hardening items done in two commits
  `25d6f7d`, `24f5627`, each gated: Stop's first part writes no file (the approvals-trail lines wait for its second
  part, and the trail is written only into a regular file of this user, never waited on); halt's token, jobs and keys
  survive a raising hook; kept events written at close and at exit; a rotation that carries an open attempt syncs the
  new file; drops past the 256 kept are counted (`lost`, a writer field, schema unchanged); a recovery that met the
  lock is tried again. No spoken word changed. Whole suite at `24f5627`: 3277 passed, 0 failed, 9191 subtests, 426 s,
  runner peak RSS 1.25 GB. GATE-2 not started.

Next: GATE-3 (A8 observe, A9 enforce on Ahmad's word, the coverage report); the open timing failure (testlog).

- [x] GATE-2 (2026-11-18): every remaining acting path through the gateway, one commit per unit, each gated:
  residuals `34b7061` (a raising drop hook contained, the trail written whole); A6 `1a42803` (the actor's questions
  and the lease; E4 tested first); A7/A7+ `90808b9` (every typing phrase a decision, typed under its grant; F-2);
  Q2 `6e011a9` (the listen path's one gateway, BC-5; F-3); step 4 `e2e0597` (the model requests on the configured
  consent, E2–E6, BC-11); step 5 `aff5186` (E7 the derived undo, BC-9; E8 cancel all asks, BC-10); E1 `b55ab27` (the
  add-on lookup, BC-8); E9/E10 `09206bb`; M1/M7 `1fabdbf` (M1 partial); C2/concurrency `b97a747`; A10 `3437789`; inventory `72e7456`. T1 and C0's private
  brokers at zero. `ptt.py` 1,827 lines (budget 1,827). Whole suite at `72e7456`: 1 failed (a timing test, order-dependent, OPEN), 3344 passed, 9269 subtests, 442 s, runner peak RSS 1.32 GB. `authgate.MODE` still "off"
  (GATE-3). For Ahmad: the decisions marked "decided overnight" (entries 33–45), the BCs' words (BC-1, BC-2,
  BC-5, BC-8–BC-11), F-2 and F-3, and the open I-2 items (entry 37).

- [x] GATE-2 fix round 1 (2026-11-18): the consent review (FAILED: H-1–H-3, M-1, L-1–L-5, I-1–I-5), the
  authorisation review (PASS WITH FIXES: M-1–M-4, L-1–L-6, Info) and the C2 review (FAILED: H1, M1–M7, L1–L7, I1, I2)
  fixed in fifteen commits `d22fec1`..`38dd7f3`, each gated: each reply kept with what it reveals and a request
  declaring what it carries (H-1); Stop ends every send (H-2); `config/agent.txt` read at each decision, failing closed
  (H-3, L-2); the gateway accepts only a consent it computed, by identity, once (M-1); the undo names the revision it
  restores and the original stays recoverable (E7); every schedule asked about recorded with its outcome (E8); paths end
  with what they proved, Stop's as cancelled (C2 M1); the typing helpers tracked, time-limited and failing the call (C2
  M2); no window forward for a refused phrase (auth M-1); the callers' mode checks decided by the gateway first (auth
  M-3); the tests now kill the reviewer's mutants (C2 M5–M7, I1, I2); the lease only inside its block; the approvals
  trail locked across processes; the route and kinds on a send's record, and read-only sending nothing it cannot type.
  Entries 37, 42 and 43 corrected (47, 57, 54). `ptt.py` 1,822 lines (budget 1,822). Whole suite at `38dd7f3`: 3403
  passed, 0 failed, 9366 subtests, 450 s, runner peak RSS 1.35 GB. Report `gate2-fixes.md`. For Ahmad: the new words
  (BC-10 and BC-11 variants, Stop's "Stopped." for a send, the dictator's helper failure) and the decisions marked
  "decided overnight" in entries 47–61; open: a model asked directly (GATE-3's `require("cloud_send")`), I-2.

- [x] GATE-2 fix round 2 (2026-11-18 to 19): the consent re-check (FAIL: N-1 High, N-2–N-4; lows N-5, N-6), the C2
  re-check (FAIL: N1; lows N2–N4) and the authorisation re-check (PASS; lows N-1–N-7), and the independent tests B1
  and B2 (`tests/test_autopilot_private_text.py`, 33, and `tests/test_single_schedule_cancel.py`, 13, committed
  unchanged; 12 failed at `397af7b`), fixed in six commits `5adad87`..`b384d78`, each gated: kinds travel with every
  text the autopilot keeps and its requests are built from parts, each step's reply on its own, the person's words sent
  whole (H-1 redesigned; D1–D6); nothing goes to the Claude API after Stop (N-4); Stop while a model answers said as
  Stop (D7); a send no model answered, and a schedule write that raised, end `failed` (D8, D10); a single cancel matched
  again inside its grant, and ended `cancelled` by Stop (D9, D11); the page draft's aim records only what it proved
  (C2 N1); the lows. For Ahmad (decided, to confirm): a missing or doubtful `config/agent.txt` sends nothing (entry
  73, replacing entry 49's default) and a consented send's `completed` names the model that answered (74). `ptt.py`
  1,822 lines (budget 1,822). Whole suite at `b384d78`: 3480 passed, 0 failed, 9412 subtests, 463 s, runner peak RSS 1.36 GB. Report `gate2-fixes.md` (round 2). New words: entry
  76's BC-9 repeat, `voice-os check`'s "Sharing" line; open: entry 85.

- [x] GATE-2 fix round 3 (2026-11-19): the consent re-check 2 (FAIL: R2-1) and the re-checks' lows, fixed in
  `9308cae`, gated: the "reveals nothing" class audited where each reply is built (22 kept with their reasons pinned,
  52 moved to what they quote; a window's class name counts as screen text, for Ahmad); config/agent.txt read
  strictly ("-", ":" and "=" normalised; an unreadable line reads CLOSED and is named); the ask pin by module path; an
  earlier revision's original kept; one hold of the book's lock for a single cancel; kept trail lines written at exit;
  a send's `failed` saying `unreached` or `sent_no_answer`; the answering model kept only as an id. Its whole-suite run
  was cut by the reboot at about 09:24 (void).
- [x] GATE-2 fix round 4 (2026-11-19): the consent re-check 3 (FAIL: R3-1) and the C2 re-check 3 (FAIL: N8), the auth
  leftovers and the independent test author's second files, fixed in `0286c01` and `8eb7a21`, gated: summarize_it is
  page text, and a pin keeps every capability that runs another's handler at least as wide; a send that left stays
  `sent_no_answer` whatever its retries did; a paste not attempted keeps the earlier revision's original; "cancel all"
  matches and removes in one hold of the lock; the record names the model the chain asked; a window's class name in the
  observation is screen text; an empty kinds list is every kind; N6 (Stop before the write `not_started`, after it
  `cancelled` then the proof). The reviewer's `test_recheck2_consent_findings.py` and `test_recheck3_consent_findings.py`
  and the author's sweep, B2 additions and revised #13 committed byte for byte. `ptt.py` 1,822 lines (budget 1,822).
  Whole suite at `8eb7a21`: 3520 passed, 0 failed, 9674 subtests, 746 s, runner peak RSS 1.39 GB. For Ahmad: entries 73, 74, 86 (the window class), 87 (normalisation); GATE-3's:
  the N-5 residual shapes and entry 85's items.
- [x] GATE-2 fix round 5 (2026-11-19): tests and contract text only, no behaviour change: the flaky "4111" check made
  exact (entry 103), N6 on a question's action tested for "cancel all" and making a schedule (N10, entry 104), the
  contract's `cancelled` row names execution `returned` (N9, entry 105). The certification suite is the coordinator's.
