# Test log: AIOS program, EFFECTS workstream: C1.1, C1.2, C1.3, C1.5 (branch aios/effects, 2026-11-17)

Per-batch entry file. Setup for every run: the worktree `.claude/worktrees/aios-effects`, its `src` first
(`PYTHONPATH=src` for probes, pytest's `pythonpath` for tests), `models` linked to the main checkout's, the shared
lock for every pytest and mypy run outside the gate
(`flock -w 1800 /home/ahmad/Desktop/OS/state/pytest.lock /home/ahmad/Desktop/OS/.venv/bin/python -m pytest -q -p
no:cacheprovider …`). Fakes only: nothing touches the real desktop, browser, microphone or network.

## 2026-11-17 — counts at the base (`0733483`)

- Registry probe (`installcap.browser_capabilities()`, `registry.CAPABILITIES`, `packs.capabilities()`): 146 total,
  145 in the registry, 70 from packs; tiers 0/1/2/3 = 64/60/15/7; methods read 47, subprocess 38, file 20, keys 15,
  model 10, click 8, speech 4, atspi 4; `stores`: clear_task_context, correct_remembered_place, correct_wrong_memory,
  forget_context, forget_last, forget_project_context; 21 with `tier_of`, 30 with a binder. PASS (facts).
- Direct-phrase probe (`handsfree.direct` over `sorted(set(parse.command_phrases()))`): 759 phrases, **406** act
  without her name; sha256 of the newline-joined list `8674dc1cac4a16b7…`. Saved as `tests/fixtures/direct-phrases.txt`.
  PASS (fact).
- Decision probe (scratch `golden.py`: `policy.gate(tier, read_only, dry_run, stores=capability.stores)` for the 146 at
  their base tier and `registry.tier_for` over 62 golden argument rows of the 23 rising capabilities), run on the base
  code before any change; its output became `DECISIONS` and `GOLDEN_TIERS` in `tests/test_c1_contracts.py`. PASS (fact).

## 2026-11-17 — C1.1

- After the change, the same decision probe (now reading `"memory" in capability.effects`): `diff` against the base
  output: identical. The direct-phrase probe: 759 / 406, `diff` against the base list: identical. PASS.
- `mypy --strict src`: "Success: no issues found in 132 source files". `ruff check src tests scripts`: "All checks
  passed!". PASS.
- Targeted: `pytest tests/test_c1_contracts.py tests/test_c0_ratchets.py tests/test_readonly_confirm_gap.py
  tests/test_handsfree.py tests/test_capability_contract.py tests/test_m2.py tests/test_observed.py
  tests/test_approvals.py tests/test_cancel_safety.py tests/test_step_tokens.py tests/test_packs.py
  tests/test_contracts.py`: first run 1 failed, 211 passed, 1871 subtests: my own expectation in the new reader test
  was wrong twice (`AuditLog.last_failure` leaves out evidence already in the outcome; `recall` says the time in the
  local zone). Fixed in the test; `tests/test_c1_contracts.py`: 18 passed, 978 subtests passed. PASS.
- Mutation checks (each on a backed-up file, restored and compared with `cmp` after):
  - M1 `forget_last` declares `frozenset()` instead of `{"memory"}`: `test_c1_contracts` + `test_readonly_confirm_gap`
    8 failed, 30 passed (the MEMORY pin, its DECISIONS row "abpp" → "aapp", the read-only suites). Caught.
  - M2 `open_site` declares `cloud_send` too: 3 failed (the CLOUD_SEND pin, a direct phrase that declares a deciding
    kind, the reverse rule). Caught.
  - M3 `Runtime._log` without the contract keys: 3 failed (the three audit-key tests). Caught.
  - M4 a misspelt kind (`"netwrok"`): importing `voice_os.registry` raises "ValueError: open_site: effect 'netwrok' is
    not one of […]" (`contract_problem`). Caught.
  - All three files restored (`cmp`: identical). PASS.
- `scripts/gate.py --targeted --message-file <the commit message>` on the staged C1.1 (72 test files selected): every
  check passed; 7 advisories (the base `4cb28e9` has no recorded green whole-suite run; the entry files are named
  `aios-effects` while the branch is `aios/effects`, as the brief names them). Exit 0. Committed `c1fc74e`. PASS.
- **Whole suite at `c1fc74e`**, on an export of the commit (`git archive c1fc74e`, `models` linked, `TMPDIR` in the
  scratchpad), under the lock, with `--junitxml`: **2798 passed, 0 failed**, 0 errors, 0 skipped, 8011 subtests passed
  in 382.80 s; 130 test files (unit 641, integration 404, speech 247, browser 298, memory 114, safety 857, agents 237);
  exit 0; the `TMPDIR` held 0 entries after it. 2798 = I-1's 2780 at `844fd50` + the 18 tests of
  `tests/test_c1_contracts.py`. PASS.

## 2026-11-17 — C1.2

- After the change: the decision probe `diff` against the base output: identical; the direct-phrase probe: 406,
  identical to the base list. Counts: categories as the inventory, reversible yes 95 / partial 32 / no 19. PASS.
- `mypy --strict src`: "Success: no issues found in 132 source files"; `ruff check src tests scripts`: all passed. PASS.
- Targeted (the C1.1 list plus `test_action_specs`, `test_audit_log`, `test_recall`, `test_supervise`): 2 failed, 279
  passed, 2087 subtests. Both were my new tests: the fake capability with no effects declared "partial", which the new
  `contract_problem` rule refuses (a read is reversible); and the Ctrl+S step lacked the arguments the planner binds
  (refused by `validate`, not previewed). Fixed in the tests; then `tests/test_c1_contracts.py
  tests/test_capability_contract.py`: 41 passed, 1709 subtests passed. PASS.
- `scripts/gate.py --targeted --message-file <the commit message>` on the staged C1.2: every check passed, the same 7
  advisories. Exit 0. Committed `a8fb805`. PASS.
- **Whole suite at `a8fb805`** (export, `models` linked, scratch `TMPDIR`, lock, `--junitxml`): **2803 passed, 0
  failed**, 0 errors, 0 skipped, 8189 subtests passed in 368.86 s; 130 test files (unit 641, integration 404, speech
  247, browser 298, memory 114, safety 862, agents 237); exit 0; `TMPDIR` empty after it. 2803 = 2798 + the 5 new
  tests (four of `UndoContractTests`, one for `step_tier`). PASS.

## 2026-11-17 — C1.3

- **Failing first** (on a `git checkout-index` export of the staged C1.2 tree, with only the new and changed tests
  added, no source change): `pytest tests/test_c0_ratchets.py tests/test_readonly_confirm_gap.py
  tests/test_c1_owners.py`: 14 failed, 38 passed. Then the two existing files alone (`-rf`): "SUBFAILED
  (question='no_such_question', read_only=False, dry_run=False) …test_a_question_is_refused_by_its_class_and_mode_and_an_unknown_one_by_default"
  and "FAILED …test_ordinary_mode_asks_every_classed_question_and_refuses_an_unknown_one": 2 failed, 30 passed, 129
  subtests passed. Exactly the approved cell (an unknown question in ordinary mode) and nothing else of the C0.x
  tables. PASS (as a failing-first run).
- After the change: `mypy --strict src`: no issues in 132 source files; `ruff check src tests scripts`: all passed;
  `ptt.py` 1,943 lines (budget 1,943). PASS.
- Targeted (`test_c1_owners`, `test_c1_contracts`, `test_c0_ratchets`, `test_readonly_confirm_gap`, `test_longtask`,
  `test_schedules`, `test_revision`, `test_form_fill_target`, `test_form_submit`, `test_form_target`, `test_autonomy`,
  `test_task_approvals`, `test_supervise`, `test_handsfree`, `test_approvals`, `test_size_budget`): 1 failed, 401
  passed, 1704 subtests. The failure was `ActorQuestionBackstop`'s ordinary-mode test approving `forget_tasks` with
  "approve": its helper had forced tier 2; the table gives 3, as the question's one real caller always asked
  (decisions entry). Fixed in the test; `test_readonly_confirm_gap` + `test_c1_owners`: 29 passed, 167 subtests. PASS.
- Mutation checks (on a copy of the working tree; each file restored and compared with `cmp`; `test_c1_owners`):
  - M5 `("forms", "submit_form")` lowered to 2: 1 failed (the owner-table equality). Caught.
  - M6 a literal `tier=2` back at the form fill's ask: 1 failed (no literal tier where they ask). Caught.
  - M7 a new function in `longtask` that asks an actor question: 1 failed (a site of the four kinds with no path).
    Caught.
  - M8 a new module `newacting` that calls `ctx.desktop.key` and imports `subprocess`: 2 failed (both T5 lists).
    Caught.
  - All restored; the new module removed. PASS.
- `scripts/gate.py --targeted --message-file <the commit message>` on the staged C1.3: every check passed, the same 7
  advisories. Exit 0. (The test log lines above were added after the gate run: documents only.) PASS.
- Committed `7a667d1`. **Whole suite at `7a667d1`** (export, `models` linked, scratch `TMPDIR`, lock,
  `--junitxml`): **2818 passed, 0 failed**, 0 errors, 0 skipped, 8313 subtests passed in 386.19 s; 131 test files
  (unit 641, integration 404, speech 247, browser 298, memory 114, safety 877, agents 237); exit 0; `TMPDIR` empty
  after it. 2818 = 2803 + the 15 tests of `tests/test_c1_owners.py`. PASS.

## 2026-11-17 — C1.5

- `mypy --strict src`: no issues in 132 source files; `ruff check src tests scripts`: all passed.
  `pytest tests/test_gate.py -k Contract`: 4 passed. PASS.
- `scripts/gate.py --targeted --json --message-file <the commit message>` on the staged C1.5: ok; the new `contracts`
  check ran its 3 files: "55 passed, 1354 subtests passed in 6.03s"; targeted (85 files): "2285 passed, 1 warning, 7800
  subtests passed in 267.66s"; mypy, ruff, catalog and the git checks passed; 1 advisory check (base). Exit 0.
  Committed `0874871`. PASS.

## 2026-11-17 — the catalog and ARCHITECTURE.md

- `scripts/capability_catalog.py` (category, effects, reversible, rollback columns; the schema version), run: "145
  capabilities in docs/CAPABILITIES.md"; `--check`: up to date. PASS.
- `docs/ARCHITECTURE.md` edited (§10, §11, the new "Action contracts" subsection). `scripts/gate.py --targeted
  --message-file <the commit message>` on the staged documents and catalog script: every check passed, the
  `contracts` check included; 7 advisories. Exit 0. Committed `34a516c`. PASS.

## 2026-11-18 — the gate's contract check against mutations (C1.5's proof)

- In a scratch clone of `aios/effects` at `0874871` (`git clone --branch aios/effects`, `models` linked), each
  mutation applied, `scripts/gate.py --base HEAD --lock /home/ahmad/Desktop/OS/state/pytest.lock --checks contracts`
  run, the file restored (the clone's `git status` empty after):
  - G0 unchanged: "PASS contracts", "OK: no violation". (A first attempt without `--lock` failed on the clone's missing
    `state/pytest.lock`: a setup error, not a finding.)
  - G1 `open_site` without its `category`: FAIL contracts (the registry no longer imports). Caught.
  - G2 a new actor question in a new `longtask` function: FAIL contracts, "FAILED
    …test_every_site_of_the_four_kinds_belongs_to_a_path_or_is_named" and the C0.x question-site ratchet. Caught.
  - G3 a new module calling `ctx.desktop.key`: FAIL contracts, "FAILED
    …test_the_modules_that_call_a_desktop_effect_are_the_pinned_ones" (1 failed, 54 passed). Caught.
  - G4 `Runtime._log` without the contract keys: FAIL contracts, the audit-key tests. Caught. PASS.

## 2026-11-18 — whole suite at the head (`34a516c`)

- Export of `34a516c`, `models` linked, scratch `TMPDIR`, lock, `--junitxml`: **2822 passed, 0 failed**, 0 errors, 0
  skipped, 8313 subtests passed in 387.36 s; 131 test files (unit 641, integration 408, speech 247, browser 298,
  memory 114, safety 877, agents 237); exit 0; `TMPDIR` empty after it. 2822 = 2818 + the 4 tests of
  `tests/test_gate.py` `ContractCheckTests` (C1.5). PASS.
- Not run: anything live (no microphone, desktop or browser check was needed: no spoken line, approval sentence or
  wake-word rule changed). MANUAL-PENDING: none added by this batch.
