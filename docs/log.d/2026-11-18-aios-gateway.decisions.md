# Decisions — aios-gateway (RFC-01 A1–A5 and C2 audit completeness, GATE-1), 2026-11-18

Branch `feat/aios-gateway` (worktree `.claude/worktrees/aios-gateway`) from `3651fb2`. Each entry: the decision, its
source, the alternatives, the reason. "For Ahmad to confirm" marks a reading of mine.

## Decisions in force (restated, with their source)

1. **Q2: the listen path gets the gateway (BC-5).** Ahmad, 2026-11-14 (RFC-01 Q2). Not this branch's unit: the
   second agent's.
2. **Q3: read-only and dry-run apply to actor questions (BC-1, BC-2).** Ahmad, 2026-11-14. At the base,
   `policy.question_refusal` (F1) already refuses an `EFFECT` question before it is asked in both modes; A6 (second
   agent) moves it behind the gateway and writes E4's failing test first.
3. **Q6: blocked and previewed decisions are recorded (BC-4).** Ahmad, 2026-11-14. The gateway writes `blocked` and
   `previewed` into `state/approvals.jsonl` (keys only added) and `denied` into `state/effects.jsonl`.
4. **Implementation approved, default-deny, one boundary.** Ahmad, 2026-11-18: "approve RFC-01 implementation …
   default-deny … every execution path through the same policy-enforcing boundary". Taken with the RFC's
   recommendations, for him to confirm: **Q1** the split as written (`authz` the leaf contract; `authgate` imports only
   `authz`, `approvals`, `paths`); **Q4** enforcement keys, pointer, typing first (A9, second agent); **Q5** no spoken
   revocation phrase now.
5. **BC-3 follows from BC-1's rule** (forms fill refused before the ask in read-only). At the base it is already so:
   `FormSession._propose` refuses read-only before `_ask_fill` (F1), and `_change` runs only while a fill waits, which
   read-only never asks. A4 therefore changes no spoken line.

## Decisions of this branch

6. **Inventory: 66 paths, not 60** (`docs/aios/GATEWAY_INVENTORY.md`). The table's 60 are all present; six came with
   the AIOS general-OS work (console's browser opener, Studio's and Theater's writers from the command line and from
   the console). Finding F-1: two console GET routes write Voice OS's own state, wider than "It only reads". Not fixed
   here (not RFC-01's scope); for Ahmad.
7. **A1: the mode ratchet names the central rule.** `tests/test_c0_ratchets.py` counts reads of the mode outside
   `voice_os.policy`; A1 moved `policy.gate`'s body to `authz.verdict_for` (RFC-01 §4.1), which `gate` returns, so
   `CENTRAL_RULE = {("authz", "verdict_for")}` is not counted. Alternative: count it and raise the pin to 50 (it would
   read as two new hand-written checks, which they are not). `verdict_for` keeps `gate`'s `stores` keyword (F1 added it
   after the RFC was written).
