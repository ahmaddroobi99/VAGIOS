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

Next (second agent): A6 actor (E4 test first; BC-1/BC-2 are F1's words), A7 field, Q2 listen path (BC-5), A8 observe,
A9 enforce (BC-6, Ahmad's word), A10 fallbacks. Live checks MANUAL-PENDING (testlog). Merge on Ahmad's word only.
