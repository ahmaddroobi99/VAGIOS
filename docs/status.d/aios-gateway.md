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
