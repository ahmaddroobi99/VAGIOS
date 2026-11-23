# aios-guard (GATE-3: RFC-01 A8 and A9, the effect guard measured then enforced; coverage report)

Branch `feat/aios-guard` (worktree `.claude/worktrees/aios-guard`), draft PR #69. Not pushed by its agents, not
merged. The guard ships **off**: `authgate.LIMIT = "off"`, and only config/agent.txt `effect_guard observe|enforce`
turns it on (neither the tracked config/agent.txt nor the main checkout's has the line). The test session runs it
**enforced**, every kind (`tests/conftest.py` raises the limit). `gate3/` is
`state/backups/program/aios-2026-11-18-phase3/gate3/`, `g3a9/` is `state/verification/finish-2026-11-21/g3-a9/`.

Done before: GATE-2's residuals (`2c26f74`, `17812ed`, `2289571`); A8, `require(kind, where)` at the primitives,
observe mode (`52c6ef8`); step 2 and the review's conditions 1-5 (`b65eb86`); origin/main `19b6881` merged (`dc2f609`);
the whole suite at `dc2f609`, 3594 passed (`267598e`).

## A9 (2026-11-22): done on this branch

- [x] Enforce per kind: `authgate.MODES`, every kind "enforce", capped by `LIMIT`; rollback one line per kind
      (decisions entry 23). `bbccd457`
- [x] D3's eight requirements, BC-7, the alternate paths and the media reads tested (`tests/test_effect_enforce.py`;
      before: 94 failed, 5 passed on `267598e`'s src).
- [x] The review's finding 5 (`agents._spawn` a primitive, `lifecycle.raise_window` internal) and finding 4's media
      reads (`media.read_tool`).
- [x] Tests that call a handler, part or primitive themselves hold a real test gateway's grant (`tests/grants.py`;
      173 places in 36 files).
- [x] The whole suite enforced: 3608 passed, 0 failed, 0 skipped, 9953 subtests, 914.9 s (`g3a9/whole-suite-a9-2.txt`); with the recorders (measurement 4): production
      refusals 0 (`g3a9/measure-4-summary.txt`).
- [x] Coverage report `docs/aios/EFFECT_COVERAGE.json` and `.md`: 1054 sites, 0 unresolved (generated at `bbccd457`; committed `15d86d6d`).

## What Ahmad must decide

1. **Condition 6 (his product decision):** whether, and for how long, his own Voice OS runs `effect_guard observe`
   (the review asks for a stated period with the file `state/effect_guard.jsonl` tallied by `where`, `kind` and
   `decision` afterwards), and only after that whether it runs `effect_guard enforce`.
2. Before any `enforce` in his session: the live paths the suite cannot see (decisions entry 28): the actor raising a
   terminal agent's window and Mousepad before a phrase grant, and PICK's clipboard read. Each needs its own gateway
   decision or a reading that it is internal.
3. The decisions marked "for Ahmad to confirm" (entries 13-29); the merge of #69.

Not in this round (entry 29): cloud sends bound to the grant's route; "live" ignoring a grant's expiry (finding 6);
nested primitives counted twice (finding 9); who may call `assistant._create` (finding 10).

Measured (whole suite 1, recorders on, `/usr/bin/time -v`): wall 15:31, peak RSS 1.48 GB, user 275.1 s, system
49.0 s. Whole suite 2 (no recorders): wall 15:54, peak RSS 1.46 GB, user 276.1 s, system 47.0 s.

Blockers: none in the code. Next: Ahmad's decisions above; the integrator folds this file into docs/STATUS.md.
