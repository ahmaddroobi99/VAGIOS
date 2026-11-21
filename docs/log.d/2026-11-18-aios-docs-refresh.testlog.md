# Test log: AIOS_MASTER.md refreshed at the integration head (branch aios/docs-refresh)

Documentation only: no code or test change, so no pytest run beyond the gate's own. Python:
`/home/ahmad/Desktop/OS/.venv/bin/python` (worktrees have no `.venv`). Worktree `.claude/worktrees/aios-docs2`, base
`0139db7` (`feat/aios-general-os`).

## 2026-11-18 — facts for §3.1, read from the code at `0139db7` (nothing started)

- `PYTHONPATH=src python -c "from voice_os.registry import CAPABILITIES; from voice_os import installcap, packs; …"`:
  registry 159; `installcap.browser_capabilities()` 160; tiers over 160: 0: 71, 1: 63, 2: 19, 3: 7 (registry 3: 6);
  `tier_of` 22; method read 52, subprocess 44, file 22, keys 16, model 10, click 7, speech 4, atspi 4; verify effect
  83, self_reported 67, delivered 9; target none 37, window 33, project 23, tab 15, folder 15, app 12, site 12, file 7,
  job 5; idempotent 80/79; private 46; preview 10; bind 34; no `stores` attribute; effects pointer 59, spawn 41, keys
  31, network 28, file_write 24, cloud_send 17, clipboard 13, type 8, memory 6 (`clear_task_context`,
  `correct_remembered_place`, `correct_wrong_memory`, `forget_context`, `forget_last`, `forget_project_context`),
  signal 5, the empty set 51; reversible yes 109, partial 31, no 19; a rollback on 54; 12 categories;
  `packs.packs()` 23 packs, 84 capabilities. PASS (facts).
- `GOLDEN_TIERS` of `tests/test_c1_contracts.py` read with `ast.literal_eval`: 24 capabilities; `DECISIONS` 160 rows.
  `tests/test_c1_owners.py`: `len(PATHS)` 60, 8 named exceptions, owner table 10 pairs; `READERS` does not name
  `approvals` while `approvals.py:187` still compares `granted.tier != 2`. PASS (facts).
- `find src/voice_os -name '*.py' | wc -l`: 181; their lines 74,331; sub-packages console 12, nav 6, studio 16,
  theater 13 files. `ls tests/test_*.py | wc -l`: 153 (`git ls-tree 4cb28e9`: 131 modules, 129 test files).
  `wc -l src/voice_os/ptt.py tests/fixtures/direct-phrases.txt`: 1882, 429 (429 non-comment lines). `BUDGET` in
  `tests/test_size_budget.py`: ptt.py 1882, autopilot.py 1092 (1943 and 1092 at `4cb28e9`). `src/voice_os/authz.py`
  exists. `grep policy.gate` callers in `src/voice_os`: `runtime.py` only. PASS (facts).

## 2026-11-18 — facts for §2.1, §7 and §9 (read-only)

- `gh pr list --state merged --limit 200 | wc -l`: 48 (#1–#28, #43–#62); `gh pr list --state open`: #29–#42, #63,
  #64. The first version's "62 PRs are merged (#1–#62)" was wrong. PASS (facts).
- `git log --oneline 4cb28e9..HEAD`: 51 commits, merges `d0c1ace`, `d54bebb`, `11a157f`, `1f1faee`, `5bf643f`,
  `2ec8477`, `fb898c3`; review fixes `7df8322`, `484db2d`, `6907ca3`, `e3b6e64`, `cea2fba`, `0139db7`. The integration
  worktree moved on while this was written: `5d8a528`, `544760c`, `8d67845`, `c58b4c8` (head at 06:03 MST). PASS
  (facts).
- `git worktree list | wc -l`: 118; `git branch | wc -l`: 132; `git branch --no-merged main`: 26; remote 125, 17
  not in main (no fetch). PASS (facts).
- `git ls-tree -r HEAD docs | wc -l`: 207 (176 at `0733483`); with the four root files 211 files, 4,344,028 bytes.
  PASS (facts).
- Whole suite at `0139db7`, run by the integrator under the lock
  (`state/backups/program/aios-2026-11-17/suite-0139db7.txt`, newest of the suite files): "3126 passed, 1 warning,
  9013 subtests passed in 410.67s"; no "failed" or "error" in the file; `/usr/bin/time`: exit status 0, maximum
  resident set size 944,092 KiB. Not run by this batch. PASS (facts).

## 2026-11-18 — the document checked

- §4 statuses counted by a scratch script (not committed) over the first table of each §4 sub-section: before the
  refresh 670 rows, Done 226, Partial 168, Open 151, Manual-pending 84, Deferred 27, Superseded 14 (as §4.0 said);
  after it Done 226, Done on the branch 30 (§4.1 1, §4.7 1, §4.8 10, §4.10 18), Partial 165, Open 124,
  Manual-pending 84, Deferred 27, Superseded 14, which §4.0 and the per-section lines now show. PASS.
- A scratch link checker (not committed) over `docs/AIOS_MASTER.md`: every relative link resolves from `docs/` and
  every in-page anchor matches a heading (GitHub-style slugs): bad = 0 once this batch's three files existed. PASS.
- `git diff --stat 0139db7 -- src tests`: empty (no code or test change). PASS.
- `/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py` (it takes the shared lock itself), base `4cb28e9`, head
  `0139db7` plus this batch's working tree: exit 0, "OK: no violation of the checks that ran (52 advisory)"; PASS
  mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs; `targeted` not
  run. Advisories only: the base has no recorded whole-suite run, and every `aios-*` record file (this batch's too) is
  named for another batch than the branch's last part `docs-refresh`. 3 min 6 s. Run again on the staged tree before
  the commit: the commit message names its result. PASS.
