# aios-guard (GATE-3: RFC-01 A8 and A9, the effect guard measured then enforced; coverage report)

Branch `feat/aios-guard` (worktree `.claude/worktrees/aios-guard`), draft PR #69. Not pushed by this agent, not merged.
The guard ships **off**: `authgate.LIMIT = "off"`, and only config/agent.txt `effect_guard observe|enforce` turns it on
(Ahmad's decision of 2026-11-21: #69 merges with the guard off; observe or enforce in the live Voice OS is not
authorised, review condition 6). The tests run it at the code's own table (`tests/conftest.py`).

- [x] 0. GATE-2's residuals (N4-1, N4-2; R4-1 and N-5; entry 85; C2 information): `2c26f74`, `17812ed`, `2289571`.
- [x] 1. A8: `require(kind, where)` at 65 primitives, observe mode: `52c6ef8`.
- [x] 2. Measurement under a recorder and an audit hook; the production paths given decisions; the review's
      conditions 1-5 (records moved, the switch shipped off, observations in their own file with one lock try,
      containment): see `docs/log.d/2026-11-21-aios-guard-step2.*`.
- [ ] 3. A9: enforce, per kind (behind the same switch).
- [ ] 4. Static and pin tests (`tests/test_effect_guard.py`), beyond what steps 1 and 2 pinned.
- [ ] 5. Coverage report (`docs/aios/EFFECT_COVERAGE.json`, `.md`), the scanner re-run.
- [ ] 6. The whole suite at the final head.

Blockers: none in the code. Open for Ahmad: condition 6 (his word to run observe mode in his session), the
decisions marked "for Ahmad to confirm" (entries 13-22), the merge of #69.

Next: merge origin/main at a clean point; the whole suite; then A9 behind the switch if time allows.
