# aios-guard (GATE-3: RFC-01 A8 and A9, the effect guard measured then enforced; coverage report)

Branch `feat/aios-guard` (worktree `.claude/worktrees/aios-guard`), draft PR #69. Not pushed by this agent, not merged.
The guard ships **off**: `authgate.LIMIT = "off"`, and only config/agent.txt `effect_guard observe|enforce` turns it on
(Ahmad's decision of 2026-11-21: #69 merges with the guard off; observe or enforce in the live Voice OS is not
authorised, review condition 6). The tests run it at the code's own table (`tests/conftest.py`). `gate3/` is
`state/backups/program/aios-2026-11-18-phase3/gate3/`; the commands and results are in
`docs/log.d/2026-11-21-aios-guard-step2.testlog.md`.

Done before: GATE-2's residuals (N4-1, N4-2; R4-1 and N-5; entry 85; C2 information): `2c26f74`, `17812ed`,
`2289571`. A8, `require(kind, where)` at 65 primitives, observe mode: `52c6ef8`.

## Ahmad's MUST list for the merge of #69 (2026-11-21): all five done (head of the records commit on `feat/aios-guard`)

- [x] 1. Step 2 (a)-(e): the pipeline's later steps under a continuation of its grant, its own ends of a job through
      the internal `_cancel`, Stop before every provider request, a grant Stop ended refused as Stop, the recorder's
      places and `_end_group`: `b65eb86`. Before: 29 failed, 4 passed on `52c6ef8`'s code
      (`gate3/step2-before-2026-11-21.txt`); after: ruff and `mypy --strict src` clean, the eleven files it reaches
      most 405 passed, 508 subtests.
- [x] 2. The review's conditions 1-5 (A8's records moved, the switch shipped off, observations in their own file
      written with one lock try, the observe branch contained): `b65eb86`, decisions entries 18-22, pinned in
      `tests/test_effect_guard.py`.
- [x] 3. Measurement 2, the whole suite in observe mode under both recorders: production `unauthorised_effect` 0
      (measurement 1: 24 in 4 rows); its two failures were this change's pins, fixed (`gate3/measure-2-summary.txt`,
      `gate3/measure-2-fixes.txt`).
- [x] 4. origin/main `19b6881` merged: `dc2f609`, no conflict; `scripts/gate.py --targeted --committed` (base
      `19b6881`) every check PASS, exit 0 (`gate3/gate-merge-main.txt`).
- [x] 5. The whole suite at `dc2f609` under both recorders: 3594 passed, 0 failed, 0 skipped, 3 warnings, 9853 subtests passed in 979.94 s (wall 19:39, peak RSS 1.53 GB, exit 0) (`gate3/whole-suite-dc2f609.txt`);
      measurement 3: production `unauthorised_effect` 0 calls in 0 rows, as in measurement 2 (`gate3/measure-3-summary.txt`).

## SHOULD (Ahmad's list, until 15:00): open

- [ ] A9: enforce, per kind, behind the same switch (prepared as a patch, not on this branch: `gate3/drafts/a9.patch`).
- [ ] Static and pin tests (`tests/test_effect_guard.py`), beyond what steps 1 and 2 pinned.
- [ ] Coverage report (`docs/aios/EFFECT_COVERAGE.json`, `.md`), the scanner re-run.
- [ ] The whole suite at the final head, if A9 lands.

Measured (the whole suite at `dc2f609`, `/usr/bin/time -v`): wall 19:39 for 3594 tests under the recorders, peak RSS 1.53 GB, user 353.6 s, system 41.4 s, 33 % of a CPU (other agents shared the machine).

Blockers: none in the code. Open for Ahmad: condition 6 (his word to run observe mode in his session), the
decisions marked "for Ahmad to confirm" (entries 13-22), the merge of #69.

Next: A9 behind the switch (SHOULD); then the whole suite at the final head.
