# Phase C, C0 baseline: main at `d57e031`

(`main` here is GitHub's, `origin/main`; the main checkout's local `main` ref was still `95c0a43` when this was written.)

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
| How | worktree `.claude/worktrees/c0-baseline` at `d57e031`; tests under `flock state/pytest.lock` with `TMPDIR` set to a fresh folder on the `/tmp` tmpfs outside the repository (§3, D-2), deleted after the run. The run also wrote a file-operation plan into the worktree's own `state/fileops/` (§3, D-10) |

| Check | Command | Result (fact) |
|---|---|---|
| Lint | `ruff check src tests scripts` | All checks passed |
| Types | `mypy --strict src` | Success: no issues found in 130 source files |
| Catalog | `scripts/capability_catalog.py --check` | docs/CAPABILITIES.md is up to date |
| Gate | `scripts/gate.py` (every check but pytest) | OK: no violation. Base and head were both `d57e031`, so the six checks that judge a change (append_only, secrets, commits, mic, revert, logs) had nothing to judge; mypy, ruff, catalog, size and categories judged the tree and passed. 1 advisory: the base had no recorded green whole-suite run (this record is that run). `--committed`: OK (1 advisory) |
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

| Tier passed to `gate` (as `registry.tier_for` computes it) | Ordinary | `--read-only` | `--dry-run` | both |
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
  session still writes on the paths a voice command takes, as the security audit trail (Ahmad, 2026-11-14). Process
  start and the window's Settings clicks still write other files (§3, D-4).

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
- Trail: ids, capabilities, tiers and digests (no arguments). The window's broker (`panel.py:345` to `ptt.py:253`)
  keeps it in `state/approvals.jsonl`, moved to `approvals.old.jsonl` past `TRAIL_LIMIT` = 256,000 bytes; the CLI,
  the prototype engine and a default `Broker()` keep it in memory only.

### 2.4 The registry (`registry.CAPABILITIES`)

- 145 capabilities; base tier 0: 64, 1: 60, 2: 15, 3: 6.
- `verify_level`: effect 76, self_reported 60, delivered 9. Of tier ≥ 1: effect 57, self_reported 15, delivered 9.
- Method: read 47, subprocess 38, file 20, keys 15, model 10, click 7, atspi 4, speech 4.
- 15 compute their tier from the arguments (`tier_of`), 6 have a `preview`, 43 are `private`. 13 of the 15 are not
  verified by their effect, and several can reach tier 2 or more: the 7 on the cloud route are tier 2 there
  (`registry.route_tier`: `describe_screen`, `explain_architecture`, `explain_failures`, `explain_file`,
  `propose_change`, `propose_fix`, `propose_tests`); `open_option` is at least 2 for anything but a file, folder or
  result (`choose._open_tier`); a pointer click reaches 3 (`keyactions._click_tier`); `cli_answer` takes its
  command's tier (`clispeak._tier`). The counts by tier above are base tiers.

## 3. Defects that already exist (recorded apart from the results)

| # | Defect | Evidence | State |
|---|---|---|---|
| D-1 | Most `tempfile.mkdtemp()` folders the tests make are never removed (61 test files call it; a few remove theirs): 2,859 to 2,920 entries per whole run. On 2026-11-14, before that morning's reboot, the `/tmp` tmpfs had 1,048,574 of its 1,048,576 inodes in use and 204,693 top-level `tmpXXXXXXXX` folders; the five sampled held test fixtures | the leftover counts of the runs in §1 and the testlog (saved outputs); the inode and folder counts were read that morning and are recorded in `fix/test-temp-cleanup`'s decisions entry (the raw output was not saved, and the reboot cleared `/tmp`) | fixed by a separate test-only PR, #52 (`fix/test-temp-cleanup`, Ahmad's answer of 2026-11-14); not merged |
| D-2 | Some tests need their temp folder outside a git repository and on tmpfs: with `TMPDIR` inside the repository (ext4), 6 tests fail (a git "demo" folder finds the outer repository; ext4 reuses a removed file's inode) | `docs/log.d/2026-11-14-latecancel-sync.testlog.md` | test-environment constraint; D-1's fix keeps the folder where tempfile would put it |
| D-3 | A crash between the cancel's save and step 1's settle in `agentpipes` leaves step 1 `cancelled` on disk though its job answered (restart recovery settles only running pipelines) | independent review of #51; `docs/log.d/2026-11-14-latecancel-sync.decisions.md` | low; not fixed |
| D-4 | Restricted sessions still write at process start or from Settings clicks: single-instance lock, autostart and launcher entries, `save_settings`, bridge pairing token, `state/debug/firefox.log` and `install.log` | `docs/log.d/2026-11-14-readonly-strict.decisions.md` ("for Ahmad's decision") | open decision |
| D-5 | A read-only read of a WAL database copies it to a private temp folder; a SIGKILL during that read can leave the copy | PR #50's description ("Review notes, not blocking"); `sessiononly.py:35` uses `tempfile.TemporaryDirectory` as a context manager, whose cleanup a SIGKILL skips | low; not fixed |
| D-6 | Two window-only paths of the restricted modes have no automated test: `panel._spoken_hands_free` and `panel._watch_memory` (GTK) | `docs/log.d/2026-11-14-readonly-strict.testlog.md` (with the manual steps) | MANUAL-PENDING |
| D-7 | earlyoom's avoid list (`/etc/default/earlyoom`, last changed 2026-10-06) protects Xorg, xfwm4, xfce4-session, xfce4-panel, xfdesktop, lightdm, systemd and code, but not the session bus or the XFCE settings daemon: `docs/SECURITY_REVIEW.md` §4 proposes adding dbus-daemon, dbus-broker, xfconfd, xfsettingsd, pipewire and wireplumber "so memory pressure ends a browser tab before it ends the session" | `/etc/default/earlyoom` (read); `docs/SECURITY_REVIEW.md` §4 | needs sudo; Ahmad's separate approval of the exact commands; not applied |
| D-8 | Live acceptance has not been run: MIC-06 to MIC-12, Bridge pairing with the real add-on, the two-hour run | `docs/ACCEPTANCE_REPORT.md`, `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`, `docs/PERFORMANCE_REPORT.md` | MANUAL-PENDING; Phase C is not complete without them |
| D-9 | `ptt.py` (1,943 lines) and `autopilot.py` (1,092) are exactly at their budgets in `tests/test_size_budget.py` | `wc -l`; the budget test | any C increment that touches them must move code out first |
| D-10 | A whole test run writes a file-operation plan, a batch journal and a lock into the checkout's own `state/fileops/`, outside `TMPDIR`: `MemoryTestCase.actor()` (`tests/test_remember.py`) gives the actor no `fileops_dir`, so `fileops.journal_dir` falls back to `STATE / "fileops"`. Every worktree run of 2026-11-14 left one (this run's at 17:29:36). The main checkout's live journal holds a test batch of 2026-11-13 17:20:22 ("move the pdf files into a folder called invoices", home `/tmp/tmpyq0qeptx`); as its newest batch, "put everything back" would refer to it (inference: not run) | `find state/fileops` in each checkout; the plan and batch files | not fixed; the live entries are left as they are (Ahmad's word needed to remove anything from his state folder) |

Resolved since the last record: the flaky `test_agentpipes.py::LateCancelTests` (the test read the cancel's save before
step 1's settle; #51, merged); "forget my task history" and the memory forgets in read-only and dry-run (#49); the
writes of read-only and dry-run sessions to protected state, including context-memory write-through after tier-0 reads
(#50).

## 4. Inputs for the C0.x ratchet tests (facts, lexical counts on this tree)

These are the numbers the C0.x tests will pin so that a later increment can lower them and nothing can raise them.
They are `grep` counts (commands below the table); the tests count with the AST.

| What | Count | Command (from the repository root) |
|---|---|---|
| Callers of `policy.gate` | 1 (`runtime.py:587`) | (1) |
| Calls that change the approval broker | 26, in 7 modules: ptt 9, forms 7, runtime 4, writing 3, actorschedules 1, engine 1, panel 1 | (2) |
| Audit records written outside `Runtime._log` | 9: `actorschedules.py:251, 328, 333, 396`, `ptt.py:619, 627, 1064, 1900`, `forms.py:699` | (3), minus `runtime.py:855` (in `_log`) and `audit.py` itself |
| Capabilities of base tier ≥ 1 not verified by their effect | 24 (self_reported 15, delivered 9); of base tier ≥ 2: 5 (`explain_with_claude`, `install_option`, `start_agent_job`, `start_agent_pipeline`, `use_option`). With the 3 of base tier 0 whose tier comes from their arguments (`cli_answer`, `explain_failures`, `explain_file`, §2.4): 27 | the probe of §2 |
| Actor questions outside the registry | 7 (§2.2) | the probe of §2 |
| Mode checks outside `policy` (lexical and only approximate: it counts plumbing and calls of the central functions, and misses `elif`, e.g. `engine.py:83`) | 58 lines in 19 modules (66 with `policy.py`); the AST count of the C0.x tests is 48 statements in 15 modules (§4.1) | (4) |

The commands, run from the repository root:

```sh
grep -rn '\bgate(' src/voice_os | grep -v 'def gate('                                                   # (1)
grep -rnE '\.(approvals|broker)\.(ask|grant|reject|cancel|open_lease|use_lease|end_lease|heard)\(' src/voice_os   # (2)
grep -rnE '\.append\(' src/voice_os | grep -i audit                                                     # (3)
grep -rnE '(\bif\b|\band\b|\bor\b|\bnot\b|return).*\b(read_only|dry_run)\b|\bkeeps\(|\bpersists\(' src/voice_os  # (4)
```

Acting paths outside the registry (from the Phase C gap analysis of 2026-11-13, re-read at this commit, line numbers
not re-pinned): the actor questions, form fill and the forms-path submit, draft revision, field dictation typing,
resume-draft save, the free question answer, the brainstorm "apply the notes" typing, schedule create and cancel
records, and the prototype listen path's private broker (`engine.py`; its actions are in the runtime's table, so
§4.1 counts it as a broker gap, not as an action outside the registry).

### 4.1 Owning modules

The counts are the ones the C0.x tests pin (PR #54). Sites in the code are counted with the AST and pinned by module
and function; the capability row and the 7 actor questions are checked against the runtime's own tables
(`installcap.browser_capabilities()`, `policy.ACTOR_QUESTIONS`). The test pins those capabilities by name; their
split by module below is the module of each one's `run` function, from the command after the table.

| Gap | Count | Owning modules (count) |
|---|---|---|
| 1. Actions outside the registry: places the actor asks its own questions | 8 sites asking 7 questions | ptt 5 (one hands `_ask_confirm` on to `rewrite.offer`, which asks `rewrite_draft` in `rewrite.py`), longtask 2, actorschedules 1 |
| 2. Duplicated mode enforcement: statements that read the mode outside `voice_os.policy` | 48 statements (54 reads; 6 read both flags: `forms.py:324, 380`, `ptt.py:654, 1356`, `writing.py:194, 272`) | dictation 8, forms 8, writing 7, ptt 6, actorschedules 4, `__main__` 2, dictate 2, longtask 2, panel 2, runtime 2, agents 1, appcatalog 1, apps 1, engine 1, sites 1 |
| 3. Missing postcondition verification: acting capabilities without an effect check (by the module of their `run`) | 28 | choose 5, keyactions 4, assistant 2, codehelp 2, fileagent 2, folderpick 2, agentjobs 1, agentpipes 1, awareness 1, browse 1, clicks 1, clispeak 1, fixes 1, hints 1, menus 1, patches 1, testgen 1 |
| 4. Audit writes outside the canonical interface (`Runtime._log`) | 9 | actorschedules 4, ptt 4, forms 1 |
| Also measured, not one of the directive's four (gap analysis, central policy enforcement): calls that change the approval broker | 26 | ptt 9, forms 7, runtime 4, writing 3, actorschedules 1, engine 1, panel 1 |
| Also measured: parts built with a broker of their own (actions of the runtime's table, `installcap.browser_capabilities()`, with a private broker; RFC-01 E6) | 2 | engine 2 (the prototype listen path) |

How these relate to §4:

- **Mode reads:** 58 lines in 19 modules by `grep` (4), 48 statements in 15 by the AST. The AST does not count 7 lines
  that only pass a mode on under its own name (`__main__.py:82, 89, 195`, `actorschedules.py:53`, `ptt.py:234, 1192`,
  `webplace.py:357`), 3 `keeps(ctx)` calls that read no mode themselves (`agentjobs.py:1115`, `commands.py:626`,
  `fileops.py:167`) or the `"dry_run"` field of a stored record (`lifecycle_states.py:199`), and it counts `elif
  dry_run:` (`engine.py:83`), which the `grep` misses: 58 − 11 + 1 = 48. All 48 are conditions today (44 `if` tests and
  4 conditional expressions: `forms.py:326, 382`, `panel.py:1344`, `runtime.py:596`).
- **Capabilities:** §4's 27 come from the §2 probe; the C0.x pin has 28. The only addition is `forget_context` (tier 0,
  changes what Voice OS keeps, self_reported). Counting `registry.tier_for`'s own rules adds none today
  (`click_control` is tier 1 already, `run_command` is effect-verified); it guards against a later downgrade.
- **Broker calls (26) and audit writes (9)** are the same lines as `grep` (2) and (3) find (for (3), after §4's
  exclusions). Following aliases, `getattr` on the broker and the audit log, and counting a mode read outside a
  condition change no count today. The mode rule's `getattr` does: `appcatalog.py:515` reads the mode only through
  `getattr` (a line `grep` (4) matches too). These rules catch new code the `grep` patterns would miss, such as the
  mutations M12 (a broker change through an alias), M20 (the gate through an import alias), M15 (a mode read by
  `match`) and M21 (a mode copied to a local first), and M03 (an audit alias) when its line lacks the word "audit";
  numbered as in `c0-ratchets-mutations-r2.txt`, the mutation record PR #54's test log cites.

The module split of row 3, from the root of a checkout of PR #54's tree, with the project's Python (`.venv` exists
only in the main checkout):

```sh
PYTHONPATH=src .venv/bin/python -c "import sys; sys.path.insert(0, 'tests'); import test_c0_ratchets as t; from collections import Counter; caps = t.browser_capabilities(); print(Counter(caps[n].run.__module__ for n in t.NOT_EFFECT_VERIFIED))"
```

## 5. What this baseline does not show

- Nothing live: no microphone, no real Firefox or add-on, no two-hour run, no memory-growth measurement (D-8).
- No measurement of runtime resources; the suite's wall time is not a performance figure.
- The RFC questions are not settled (PR #46, draft, not merged; `docs/gios/rfcs/DECISIONS_NEEDED.md` on its branch):
  16 distinct questions, of which 4 are resolved by Ahmad's direction pending his confirmation and 12 are open; D1
  (one append-only audit-writing interface) and D2 (action-specific descriptions for tier-3 approvals) have his
  provisional answers of 2026-11-14, not final. No C increment here assumes an answer to an open one.
