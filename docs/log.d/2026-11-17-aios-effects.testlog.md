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
