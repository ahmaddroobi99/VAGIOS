# Phase C, C0 baseline: main at `d57e031`

**What this is.** The record Ahmad asked for before any Phase C change ("Recommended Next Steps", 2026-11-14): the exact
`main` commit, the gate and the whole suite there, the defects that already exist (listed apart from the results), and
the policy and approval behaviour as the code has it now. Nothing here changes behaviour; it is the point later
increments (C0.x ratchet tests, then C1–C6) are measured against.

**Conventions.** *Fact* = produced by a command named here, run on this tree, or read in the code at the cited line.
*Inference* = my reading, not tested. Nothing below was run live (microphone, Firefox add-on, two-hour run): every live
acceptance item stays MANUAL-PENDING (§3).

## 1. The commit and the runs

| | |
|---|---|
| Commit | `d57e031` "Merge pull request #51 from ahmaddroobi99/fix/latecancel-sync" (first parent `c40d1a1`, #50 merged on `95c0a43`) |
| Tree | `7f8e2bb`, the same tree that was verified before the merges as a local merge of #50 and #51 (`0554a16`) |
| Machine | Linux 7.0.0-43-generic, Python 3.14.4 (`.venv`), 2026-11-14 |
| How | worktree `.claude/worktrees/c0-baseline` at `d57e031`; tests under `flock state/pytest.lock` with `TMPDIR` set to a fresh folder on the `/tmp` tmpfs outside the repository (§3, D-2), deleted after the run |

| Check | Command | Result (fact) |
|---|---|---|
| Lint | `ruff check src tests scripts` | All checks passed |
| Types | `mypy --strict src` | Success: no issues found in 130 source files |
| Catalog | `scripts/capability_catalog.py --check` | docs/CAPABILITIES.md is up to date |
| Gate | `scripts/gate.py` (every check but pytest) | OK: no violation; PASS mypy, ruff, catalog, size, append_only, categories, secrets, commits, mic, revert, logs; 1 advisory: the base had no recorded green whole-suite run (this record is that run); `--committed`: OK, same advisory |
| Whole suite | `python -m pytest -q -p no:cacheprovider --junitxml=…` | **2715 passed, 0 failed**, 0 errors, 0 skipped, 6853 subtests passed, 382.90 s; 1 warning (`PyGIDeprecationWarning: GLib.unix_signal_add_full is deprecated`, from `gi/overrides`, in `tests/test_approvals.py`); the run left 2,920 entries in its `TMPDIR` (D-1), deleted after |

By category (`scripts/test_report.py` on the JUnit report of that run):

| Category | Files | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|---:|
| unit | 39 | 636 | 0 | 0 | 0 |
| integration | 15 | 404 | 0 | 0 | 0 |
| speech | 10 | 241 | 0 | 0 | 0 |
| browser | 15 | 298 | 0 | 0 | 0 |
| memory | 3 | 113 | 0 | 0 | 0 |
| safety | 36 | 786 | 0 | 0 | 0 |
| agents | 8 | 237 | 0 | 0 | 0 |
| **all** | 126 | 2715 | 0 | 0 | 0 |

JUnit totals: 9,568 tests including subtests (2,715 test cases, 6,853 subtests), 0 failures, 0 errors, 0 skipped.
Output kept outside the repository: `state/backups/program/phase-c/fullrun-d57e031.txt`, `c0-baseline-d57e031.xml`,
`c0-baseline-d57e031.txt` (main checkout, gitignored).

## 2. Policy and approval behaviour at `d57e031` (facts, from the code and a read-only probe)

The probe imported `voice_os.policy`, `voice_os.approvals` and `voice_os.registry` on this tree and printed what is below;
it changed nothing.

### 2.1 The step gate (`policy.gate`, `src/voice_os/policy.py`; one caller, `runtime.py:587`)

| Base tier | Ordinary | `--read-only` | `--dry-run` | both |
|---|---|---|---|---|
| 0, `stores=False` | allow | allow | preview | preview |
| 0, `stores=True` | allow | **block** | preview | preview |
| 1 | allow | block | preview | preview |
| 2 | confirm ("approve") | block | preview | preview |
| 3 | confirm_echo ("approve submit") | block | preview | preview |
| 4 | block | block | block | block |

- `stores=True` (a tier-0 step that changes what Voice OS keeps) on 6 capabilities: `clear_task_context`,
  `correct_remembered_place`, `correct_wrong_memory`, `forget_context`, `forget_last`, `forget_project_context`.
- `policy.persists(read_only, dry_run)` is True only in ordinary mode; `policy.keeps(ctx)` reads it from a runtime or
  context. In both restricted modes the task store, context memory, autopilot plan file, schedule file and agent
  jobs board keep changes in memory for the session only (#50).
- `policy.AUDIT_SINKS = ("audit.jsonl", "approvals.jsonl", "approvals.old.jsonl")`: the only files a restricted
  session still writes, as the security audit trail (Ahmad, 2026-11-14).

### 2.2 The actor's own questions (`policy.ACTOR_QUESTIONS`, `policy.question_refusal`)

| Question | Class | Read-only / dry run |
|---|---|---|
| `forget_tasks`, `create_schedule`, `lease`, `resume_task`, `rewrite_draft` | EFFECT | refused before asking: "I am in read-only mode, so I changed nothing and did not ask." / "This is a dry run, so I changed nothing and did not ask." |
| `run_plan`, `resume_plan` | DELEGATED | asked; each step then goes through the step gate |
| any name not in the table | — | refused in both modes (default deny) |

None of the 7 names is a registered capability (`registry.CAPABILITIES`).

### 2.3 The approval broker (`approvals.Broker`, `src/voice_os/approvals.py`)

- Grant words come from the tier alone: tier 2 "approve" or "approve step", tier 3 "approve submit"; tier 4 has none
  (`PHRASES`), and `ask` refuses a tier without words.
- One request waits at a time; a new one supersedes it. A grant must come before the deadline, for the request that
  waits, with the same capability, argument digest (`approvals.digest`) and tier, and is spent at once; a changed
  action ends the request as refused. The deadline restarts once, when the reply that asked has been said in full
  (`heard`). Stop cancels what waits and ends a lease.
- Lease: only from a just-granted tier-2 `lease` request, only capabilities in `LEASABLE` (`apply_change`,
  `run_tests`, `undo_change`), one project, a bounded number of uses, until a deadline; never tier 3 or 4.
- Trail: ids, capabilities, tiers and digests (no arguments) in `state/approvals.jsonl`, moved to
  `approvals.old.jsonl` past `TRAIL_LIMIT` = 256,000 bytes.

### 2.4 The registry (`registry.CAPABILITIES`)

- 145 capabilities; base tier 0: 64, 1: 60, 2: 15, 3: 6.
- `verify_level`: effect 76, self_reported 60, delivered 9. Of tier ≥ 1: effect 57, self_reported 15, delivered 9.
- Method: read 47, subprocess 38, file 20, keys 15, model 10, click 7, atspi 4, speech 4.
- 15 compute their tier from the arguments (`tier_of`), 6 have a `preview`, 43 are `private`.

## 3. Defects that already exist (recorded apart from the results)

| # | Defect | Evidence | State |
|---|---|---|---|
| D-1 | The tests leave every `tempfile.mkdtemp()` folder behind: ~2,900 entries per whole run; on 2026-11-14 the `/tmp` tmpfs had 1,048,574 of its 1,048,576 inodes used and held 204,693 top-level `tmpXXXXXXXX` folders; every one sampled held test fixtures | `df -i /tmp` that day; the leftover count of this run (§1) | fix in a separate test-only PR (`fix/test-temp-cleanup`), Ahmad's answer of 2026-11-14; not merged |
| D-2 | Some tests need their temp folder outside a git repository and on tmpfs: with `TMPDIR` inside the repository (ext4), 6 tests fail (a git "demo" folder finds the outer repository; ext4 reuses a removed file's inode) | `docs/log.d/2026-11-14-latecancel-sync.testlog.md` | test-environment constraint; D-1's fix keeps the folder where tempfile would put it |
| D-3 | A crash between the cancel's save and step 1's settle in `agentpipes` leaves step 1 `cancelled` on disk though its job answered (restart recovery settles only running pipelines) | independent review of #51; `docs/log.d/2026-11-14-latecancel-sync.decisions.md` | low; not fixed |
| D-4 | Restricted sessions still write at process start or from Settings clicks: single-instance lock, autostart and launcher entries, `save_settings`, bridge pairing token, `state/debug/firefox.log` and `install.log` | `docs/log.d/2026-11-14-readonly-strict.decisions.md` ("for Ahmad's decision") | open decision |
| D-5 | A read-only read of a WAL database copies it to a private temp folder; a SIGKILL during that read can leave the copy | same file, review follow-ups | low; not fixed |
| D-6 | Two window-only paths of the restricted modes have no automated test: `panel._spoken_hands_free` and `panel._watch_memory` (GTK) | `docs/log.d/2026-11-14-readonly-strict.testlog.md` (with the manual steps) | MANUAL-PENDING |
| D-7 | The earlyoom avoid list does not include the desktop session's processes, so a memory squeeze can still end the session (logout) independent of Voice OS | `docs/SECURITY_REVIEW.md` §4; `/etc/default/earlyoom` unchanged | needs sudo; Ahmad's separate approval of the exact commands; not applied |
| D-8 | Live acceptance has not been run: MIC-06 to MIC-12, Bridge pairing with the real add-on, the two-hour run | `docs/ACCEPTANCE_REPORT.md`, `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`, `docs/PERFORMANCE_REPORT.md` | MANUAL-PENDING; Phase C is not complete without them |
| D-9 | `ptt.py` (1,943 lines) and `autopilot.py` (1,092) are exactly at their budgets in `tests/test_size_budget.py` | `wc -l`; the budget test | any C increment that touches them must move code out first |

Resolved since the last record: the flaky `test_agentpipes.py::LateCancelTests` (the test read the cancel's save before
step 1's settle; #51, merged); "forget my task history" and the memory forgets in read-only and dry-run (#49); the
writes of read-only and dry-run sessions to protected state, including context-memory write-through after tier-0 reads
(#50).

## 4. Inputs for the C0.x ratchet tests (facts, lexical counts on this tree)

These are the numbers the C0.x tests will pin so that a later increment can lower them and nothing can raise them.
They are `grep` counts; the tests will count with the AST.

| What | Count | Command (from the repository root) |
|---|---|---|
| Callers of `policy.gate` | 1 (`runtime.py:587`) | `grep -rn '\bgate(' src/voice_os \| grep -v 'def gate('` |
| Calls that change the approval broker | 26, in 7 modules: ptt 9, forms 7, runtime 4, writing 3, actorschedules 1, engine 1, panel 1 | `grep -rnE '\.(approvals\|broker)\.(ask\|grant\|reject\|cancel\|open_lease\|use_lease\|end_lease\|heard)\(' src/voice_os` |
| Audit records written outside `Runtime._log` | 9: `actorschedules.py:251, 328, 333, 396`, `ptt.py:619, 627, 1064, 1900`, `forms.py:699` | `grep -rnE '\.append\(' src/voice_os \| grep -i audit` (minus `runtime.py:855` in `_log` and `audit.py` itself) |
| Tier ≥ 1 capabilities not verified by their effect | 24 (self_reported 15, delivered 9); of tier ≥ 2: 5 (`explain_with_claude`, `install_option`, `start_agent_job`, `start_agent_pipeline`, `use_option`) | the probe of §2 |
| Actor questions outside the registry | 7 (§2.2) | the probe of §2 |
| Mode checks outside `policy` (lexical, upper bound: includes the CLI flags in `__main__` and plumbing) | 58 lines in 19 modules (66 with `policy.py`) | `grep -rnE '(\bif\b\|\band\b\|\bor\b\|\bnot\b\|return).*\b(read_only\|dry_run)\b\|\bkeeps\(\|\bpersists\(' src/voice_os` |

Acting paths outside the registry (from the Phase C gap analysis of 2026-11-13, re-read at this commit, line numbers
not re-pinned): the actor questions, form fill and the forms-path submit, draft revision, field dictation typing,
resume-draft save, the free question answer, the brainstorm "apply the notes" typing, schedule create and cancel
records, and the prototype listen path's private broker (`engine.py`).

## 5. What this baseline does not show

- Nothing live: no microphone, no real Firefox or add-on, no two-hour run, no memory-growth measurement (D-8).
- No measurement of runtime resources; the suite's wall time is not a performance figure.
- The RFC questions are not settled (PR #46, draft, not merged; `docs/gios/rfcs/DECISIONS_NEEDED.md` on its branch):
  16 distinct questions, of which 4 are resolved by Ahmad's direction pending his confirmation and 12 are open; D1
  (one append-only audit-writing interface) and D2 (action-specific descriptions for tier-3 approvals) have his
  provisional answers of 2026-11-14, not final. No C increment here assumes an answer to an open one.
