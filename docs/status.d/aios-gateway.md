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

Next (second agent): A6 actor (E4 test first; BC-1/BC-2 are F1's words), A7 field, Q2 listen path (BC-5), A8 observe,
A9 enforce (BC-6, Ahmad's word), A10 fallbacks. Live checks MANUAL-PENDING (testlog). Merge on Ahmad's word only.
