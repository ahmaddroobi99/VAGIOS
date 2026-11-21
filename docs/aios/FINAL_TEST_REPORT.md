# Final test report

**Canonical for the release.** What the automated tests and the development gate show, at which commit, and what
they do not show. Figures that depend on the release commit (the effect-guard merge and the final whole-suite run
were still in progress when this was written, 2026-11-21) carry a `@@FINAL` placeholder; every other figure is from a
record named in its row.

Earlier reports are history: [GATE2_FINAL_VERIFICATION.md §3](GATE2_FINAL_VERIFICATION.md) (`7bf83ef`, 3,522
passed), [RC1_REPORT.md §3](RC1_REPORT.md) (`c58b4c8`, 3,133 passed) and [../TEST_MATRIX.md](../TEST_MATRIX.md)
(`b6d6c64`, 1,741 passed, with its coverage gaps by risk). The 2026-11-21 verification records are in
`docs/verification/2026-11-21/` on the local branch `verify/post-consolidation` (not on `main` at `19b68814`):
`AUTOMATED_VERIFICATION.md`, `GATE3_REVIEW.md`, `STABILITY_REPORT.md`, `FINAL_INTEGRATION_CERTIFICATION.md`.

## 1. Release identity

| Item | Value |
|---|---|
| Release commit | @@FINAL:release-commit (full SHA)@@ |
| Effect-guard change in it | @@FINAL:effect-guard-merge (commit, and `authgate.MODE` at the release: off / observe / enforce)@@ |
| Code baseline this report was written against | `main` `19b68814d24edac8aec262791e62325cae504620` (code identical to the consolidation merge `11dd422c`) |
| Interpreter | `/home/ahmad/Desktop/OS/.venv/bin/python`, Python 3.14 (pinned dev tools: pytest 9.0.3, mypy 1.19.1, ruff 0.16.10, `pyproject.toml`) |
| Test files | 176 `tests/test_*.py` at `19b68814`, each in exactly one category of `scripts/test_report.py` (the gate's `categories` check) |

## 2. Whole suite

| Run | Commit | Result | Time, memory | Record |
|---|---|---|---|---|
| **Final** | @@FINAL:release-commit@@ | @@FINAL:whole-suite-result (passed, failed, errors, skipped, subtests)@@ | @@FINAL:whole-suite-time-and-peak-RSS@@ | @@FINAL:whole-suite-record (log path)@@ |
| Post-consolidation | `19b68814` | **3,571 passed, 0 failed, 0 errors, 0 skipped; 9,761 subtests**; 3 warnings (the system `gi` package's deprecation and version notices) | pytest 925.8 s, wall 15:43; peak RSS 1,334,388 KiB (heavy paging during the run) | `AUTOMATED_VERIFICATION.md` run 1 |
| main + #69 (A8, observe mode), staged, not committed | `19b68814` + `52c6ef8` | 3,578 passed, 0 failed, 0 skipped; 9,832 subtests (the 7 new `test_effect_guard` cases included) | pytest 857.2 s, wall 14:36; peak RSS 1,520,044 KiB | `GATE3_REVIEW.md` §3 |
| Consolidation | `11dd422c` tree | 3,568 passed, 3 skipped, 0 failed; 9,761 subtests (the 3 skips needed the small speech model, absent in that worktree; with it they pass) | 859.84 s; peak RSS 1.32 GiB | [../../TABLE.md](../../TABLE.md) |

The command, under the shared lock: `flock -w 3600 state/pytest.lock .venv/bin/python -m pytest -q -p no:cacheprovider
--junitxml=<file>` (the `models` link to the speech models must exist in the worktree, or three speech tests skip).

### By category (`scripts/test_report.py`)

| Category | Files | Passed at `19b68814` | Failed | Final (@@FINAL:release-commit@@) |
|---|---:|---:|---:|---|
| unit | 51 | 816 | 0 | @@FINAL:category-unit@@ |
| integration | 19 | 458 | 0 | @@FINAL:category-integration@@ |
| speech | 10 | 248 | 0 | @@FINAL:category-speech@@ |
| browser | 15 | 298 | 0 | @@FINAL:category-browser@@ |
| memory | 3 | 117 | 0 | @@FINAL:category-memory@@ |
| safety | 70 | 1,397 | 0 | @@FINAL:category-safety@@ |
| agents | 8 | 237 | 0 | @@FINAL:category-agents@@ |
| **all** | 176 | 3,571 | 0 | @@FINAL:category-all@@ |

### By release-relevant area at `19b68814`

One test file belongs to one area (the file lists are in `AUTOMATED_VERIFICATION.md`, "By area").

| Area | Test files | Passed | Failed |
|---|---:|---:|---:|
| Consent and approval | 23 | 517 | 0 |
| Stop and cancellation | 8 | 139 | 0 |
| Capability registry | 8 | 124 | 0 |
| Browser integration (on fakes) | 15 | 298 | 0 |
| Memory and persistence | 6 | 172 | 0 |
| Recovery and rollback | 10 | 211 | 0 |
| End-to-end scenarios (fakes) | 1 | 16 | 0 |

## 3. Development gate

`scripts/gate.py` (`voice_os.devgate`): base, mypy --strict on `src`, ruff on `src tests scripts`, catalog,
contracts, size, append_only, categories, secrets, commits, mic, revert, logs, and targeted pytest.

| Run | Result | Record |
|---|---|---|
| **Final**, on the release commit | @@FINAL:gate-result (command, exit status, failing checks if any)@@ | @@FINAL:gate-record@@ |
| `--committed --base 4336587c --targeted` over the consolidation | **exit 1**: 11 checks pass (targeted: 76 files, 1,873 passed, 6,739 subtests), `base` advisory; `secrets` and `commits` fail on imported historical commits (`e691027`'s test fixture key; four imported commits without the trailer) | `AUTOMATED_VERIFICATION.md` |
| `--base 19b68814` on main + #69 staged | exit 1: `append_only` only (#69 edits two `docs/log.d` files that are on `main`) | `GATE3_REVIEW.md` §3 |

The `secrets` and `commits` failures cannot be fixed without rewriting `main`'s published history; they are an open
exception for Ahmad to accept or refuse ([REMAINING_OWNER_ACTIONS.md](REMAINING_OWNER_ACTIONS.md)). A gate run with
a base at or after `19b68814` no longer sees those commits.

## 4. Other automated evidence

| Evidence | Result | Record |
|---|---|---|
| Static architecture inventory (`scripts/arch_inventory.py`, `ast` only) | 185 modules, 79,074 lines; 622 eager, 382 lazy and 25 dynamic import edges; 0 import cycles over eager imports; 4 over eager and lazy imports (61, 4, 2 and 2 modules) | [ARCH_INVENTORY.md](ARCH_INVENTORY.md), [FINAL_ARCHITECTURE.md §13](FINAL_ARCHITECTURE.md) |
| GATE-2 mutation testing (historical, `397af7b`–`8eb7a21`) | four rounds; every mutation (17, 38, 48, 57) caught by some suite, apart from equivalent ones | [GATE2_FINAL_VERIFICATION.md §4](GATE2_FINAL_VERIFICATION.md) |
| GATE-2 independent tests (B1, B2, sweeps) | 68 tests written from Ahmad's requirements without reading the engineer's tests; in the whole suite | GATE2_FINAL_VERIFICATION.md §5 |
| Guard micro-benchmark (`authgate.require`, main + #69) | off 68 ns; observe with a grant 197 ns; observe without a grant, record written to the real trail, 62 µs | `GATE3_REVIEW.md` §3 |
| Idle stability of the running build (`19b68814` code, pid 243318) | 2 h 0 min 6 s observed read-only, 240 samples: no restart, no growth after the test load, 0.45 % CPU, no error logged. No action was taken, so no latency or Stop figure | `STABILITY_REPORT.md` |

## 5. What the tests do not show

Every automated test runs on stand-ins: fake desktops and windows, a Python stand-in for the Bridge add-on, fake
agent command lines, scripted models, temporary folders. No test hears the microphone, plays audio, drives the real
X11 desktop, pairs or uses the real Firefox, calls a real model provider, or measures Stop on the live system. Those
are the live checks in [FINAL_ACCEPTANCE_MATRIX.md](FINAL_ACCEPTANCE_MATRIX.md): 0 run by a person, 28
MANUAL-PENDING, 6 BLOCKED and 1 host query in its rows A–E at `19b68814` (the source matrix's summary says 31;
its rows add up to 28), plus 8 MANUAL-PENDING RC1 rows (F).

Known automated gaps still open at `19b68814`:

- **F1**: a decision that was never asked (for example a proofread that changes nothing) leaves a lone `requested`
  in the effect log. Fixed on branch `chore/finish-2026-11-21` by `da844438` (`Gateway.withdraw` ends such a
  decision with one `denied`, reason `stopped` when a Stop came since the decision;
  `FindingF1NeverAskedDecisionTests`, 5 tests in `tests/test_e2e_scenarios.py`, each fails on the old source and
  passes on the fix: that branch's `docs/log.d/2026-11-21-finish-2026-11-21.testlog.md`), which goes to `main` with
  that branch; on the release: @@FINAL:f1-fix-on-release (commit, or not merged)@@.
- **F2**: read-back clipboard operations outside the gateway: "read that" presses keys and swaps the clipboard with
  no gateway decision and no effect event. F1 and F2 come from the end-to-end scenario batch
  (`docs/log.d/2026-11-20-aios-e2e-scenarios.*`); the findings themselves are in its full record,
  `state/backups/program/aios-2026-11-18-phase3/integration-cert/SCENARIOS.md` (outside the repository).
- **Spoken Stop while busy**: the panel suspends hands-free capture while its action worker runs or it speaks
  (`docs/SYSTEM_DESIGN_CURRENT.md` §5); only the typed, button and hotkey Stop paths are tested.
- **Stop-to-last-effect latency**: never measured live (target < 500 ms, AGENTS.md §4).
- **Effect guard**: `authgate.MODE = "off"` at `19b68814` (`src/voice_os/authgate.py:699`), so no test exercises
  observe or enforce on `main`; the #69 cases ran only on the staged merge. At the release:
  @@FINAL:effect-guard-tests (which guard tests ran at the release commit, and their result)@@.

## 6. How to reproduce

**The one command:** `scripts/test_all.sh`, the test-everything script, which lands on `main` with branch
`chore/finish-2026-11-21` (@@FINAL:test-all-commit@@). What it does, from its header and body (the file staged on
that branch, read on 2026-11-21 at 08:31): it runs the tests on a clean `git archive` of `HEAD` (or of `--ref <ref>`)
in a temporary folder with a link to the speech models, so they never write the running Voice OS's state; the gate
step judges the checkout itself, and `--in-place` tests the working tree instead. The heavy steps (mypy, pytest, the
benchmark, the voice runs, the soak) take `state/pytest.lock`, and the gate takes it itself. By its header it never
speaks, records, clicks, types, uses the network or changes `state/settings.json`; of the running Voice OS it only
reads the `/proc` entry, the log and the hands-free setting. It writes `summary.md`, `results.tsv`, one log per step,
the JUnit report and the per-category counts to `state/test-all/<date-time>/` (or to `--out <folder>`), and exits 0
only when no step failed (a WARN or a SKIP is not a failure). Its first full run, on `19b68814`'s code without the
gate step, passed every step but the soak, whose stale expected answer the same branch corrects (that branch's
`docs/log.d/2026-11-21-finish-2026-11-21.testlog.md`).

```bash
cd /home/ahmad/Desktop/OS            # or a worktree at the release commit (it uses the main checkout's .venv)
scripts/test_all.sh --list           # the steps and what each checks
scripts/test_all.sh                  # the full run: the first took about 40 min, without the gate step
scripts/test_all.sh --quick          # static checks, safety, integration and speech tests, e2e, benchmark, phrases
scripts/test_all.sh --live           # at the end, the guided live checks; Ahmad answers them
```

The same evidence, step by step (a worktree has no `.venv` of its own and needs the `models` link):

```bash
cd /home/ahmad/Desktop/OS            # or a worktree at the release commit
PY=/home/ahmad/Desktop/OS/.venv/bin/python
flock -w 3600 /home/ahmad/Desktop/OS/state/pytest.lock $PY -m pytest -q -p no:cacheprovider --junitxml=/tmp/suite.xml
$PY scripts/test_report.py /tmp/suite.xml
$PY scripts/gate.py --committed --base 19b68814
$PY scripts/arch_inventory.py --check --groups docs/aios/WS10_PROPOSED_PACKAGES.json
```

The suite needs about 1.3–1.5 GiB for the test process and 14–16 minutes on this 7.4 GiB machine; run it when Voice
OS is idle (`STABILITY_REPORT.md`: available memory fell to 325 MiB during the `19b68814` run).
