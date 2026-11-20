# Module ownership and test inventory (Phase A)

**Code described:** `main` `99666f5` (this branch adds documents only). **Written:** 2026-11-11 by Claude Code.
Sources: `tools/ownership.py` (read-only `git log` / `git diff --name-status`, output `tools/ownership_output.md`),
`tools/plane_report.py` (output `tools/plane_report_output.md`), and one collection run:

```bash
cd /home/ahmad/Desktop/OS/.claude/worktrees/gios-phase-a
PYTHONPATH=src flock /home/ahmad/Desktop/OS/state/pytest.lock \
    /home/ahmad/Desktop/OS/.venv/bin/python -m pytest --collect-only -q -p no:cacheprovider
# 2434 tests collected in 3.80s   (raw: tools/collect_only.txt)
```

Collection only: no test was run in Phase A. Pass/fail numbers below are cited from the last full run on record,
`fa61ecc` (S2 integration, 2434 passed, 0 failed, 0 errors, 0 skipped, 6473 subtests, 277.7 s;
`docs/reports/S2_SECURITY_2026-11-11_REPORT.md`). `99666f5` differs from `fa61ecc` only by the S2 report commit
`2983a55` and the merge, so the source is the same; that the suite still passes at `99666f5` is **not re-verified**.

## 1. Who owns what

### 1.1 The rules (not a person per module)

There is one human owner, Ahmad, and coding agents that each work in their own worktree and branch.

| Rule | Source |
|---|---|
| Ahmad alone merges, pushes and deletes worktrees; every merge needs his explicit word | CLAUDE.md; AGENTS.md §3; directive §0 "Existing-work preservation rule" |
| A slice lives in `.claude/worktrees/<slice>` on its own branch, reviewed by an independent agent before merge | docs/PROGRAM_PHASES_8_12.md "How every slice is done" |
| `docs/DECISIONS.md` and `docs/TESTLOG.md` are append-only; `docs/STATUS.md` is overwritten (under 80 lines) | AGENTS.md §2 |
| One full pytest run at a time, under `state/pytest.lock` | PROGRAM_PHASES_8_12.md step 4 |
| The running Voice OS belongs to Ahmad's session: pid 3192, `/home/ahmad/Desktop/OS/.venv/bin/python -m voice_os`, up 11 h 57 min at 2026-11-11 ~16:00 UTC (`ps -p 3192`, read only); never signalled from this work | brief; `ps` |
| Code that lands in `ptt.py` or `autopilot.py` must first move out of them (line budget) | `tests/test_size_budget.py` |
| Pack modules import only leaf modules at load time | `packs.py:13-16`, `tests/test_packs.py` |

### 1.2 Modules owned by open work right now (do not touch in Phase B/C until it lands)

Snapshot of local branches not merged into `99666f5` that change `src/voice_os/`, read 2026-11-11 15:50 UTC. The S3
branches were still receiving commits while this was written.

| Branch (tip) | State | Modules it changes |
|---|---|---|
| `fix/sec-s3-autopilot-reporting` (`541f9bf`, 8 commits on `2983a55`) | review verdict "approve" in `sec-s3-autopilot-reporting.review.json` (for an earlier tip) | `autopilot`, `taskplan`; tests `test_size_budget` (budgets 1945/1092), `test_autonomy`, `test_engine`, `test_task_approvals` |
| `fix/sec-s3-memory-durability-retention` (`4f0af71`, 8 commits) | "Batch complete, pending review" (`sec-s3-memory-durability-retention.md`) | `agentjobs`, `contextstore`, `fileagent`, `pagecontrol`, `paths`, `schedules`, `taskstore` |
| `fix/sec-s3-process-and-git-hardening` (`1ec5b25`, 5 commits) | review verdict "request_changes": tier-0 `git log`/`git show` can still run `gpg.program` through `format.pretty` `%G?` (`sec-s3-process-and-git-hardening.review.json`) | `codehelp`, `commands`, `procctl`, **new** `readgit` |
| `fix/p7-save` (`052c2cc`) | "wip(save): partial work … not reviewed, do not merge as is" (2026-11-07) | `makefiles` |
| `feat/ps2-dev-gate` (`eefa1f0`) | a merge of PR #28 (`integrate/aios-20h`, by Ahmad, 2026-11-11 08:46 MST) on top of `99666f5`; **no file differs** from `99666f5` | none. It suggests `origin/main` on GitHub may now be `eefa1f0`; the local `origin/main` ref still says `99666f5` (not fetched: no network in Phase A) |

The 14 modules above (13 existing + `readgit`) are the ones a Phase C change must avoid until the S3 batches are
merged or abandoned. Other unmerged branches (`fix/p7-*` of 2026-11-07/08, `integrate/aios-20h`, `backup/*`, `tmp/*`,
`codex/p8-context-memory`, `feat/copilot-handoff-completion`) are older or superseded records; 24 branches in all are
not merged into `99666f5` (`git branch --no-merged 99666f5`).

### 1.3 Where each module came from

`tools/ownership_output.md` lists, for every module, the commit that added it, the number of commits that touched it
on `main`, the last change and the open branches changing it. In short:

- 123 files, added between 2026-10-28 (the M1–M2 core: `__main__`, `a11y`, `apps`, `audit`, `desktop`, `paths`,
  `writing` …) and 2026-11-08 (`actorschedules`, `agentpipes`, `schedules`; Phases 10 and 12) or later.
- Most-changed modules: see the "commits" column. The shared hubs (`pagecontrol` 21, `agentjobs` 20, `autopilot`
  18, `assistant` 16, `commands` 16) are also the ones the S2/S3 security batches keep reopening.
- Plane ownership follows from the inventory: P06 security code is concentrated in 5 modules (`approvals`, `files`,
  `policy`, `registry`, `targets`) but enforced from 32 (primary or secondary, `tools/plane_report_output.md`).

## 2. Test inventory

### 2.1 By category (`scripts/test_report.py` CATEGORIES)

Every collected test file is in exactly one category (none missing, none listed without cases):

| Category | Files | Test cases collected | Passed at `fa61ecc` (cited) |
|---|---:|---:|---:|
| unit | 39 | 635 | 635 |
| integration | 13 | 270 | 270 |
| speech | 10 | 241 | 241 |
| browser | 15 | 296 | 296 |
| memory | 3 | 94 | 94 |
| safety | 33 | 676 | 676 |
| agents | 8 | 222 | 222 |
| **all** | **121** | **2434** | **2434** (+ 6473 subtests) |

Per-file case counts are at the end of `tools/plane_report_output.md`. The largest files: `test_keyactions` 100,
`test_agentjobs` 63, `test_fileops` 60, `test_autonomy` 60, `test_clicks` 52, `test_contextstore` 52, `test_context` 51.

Test support code that is not a test file: `tests/faults.py` (fault injection: target change on grant, launched
process exits, hanging step, read-only folder write failure, silent Bridge), `tests/benchmark_suite.py` and
`tests/benchmark_workflows.py` (36 simulated workflows), `tests/live_flow.py` (a live-desktop driver, not collected),
`tests/fixtures/` (golden phrases `parse-golden.json`, GTK form windows, a fake MPRIS player, OCR tables).

A claim in the directive checked here: "coding-agent pipeline tests: 246 passed". The 246 is the *targeted* run of
the S2 batch `agent-pipelines-robustness` (several files, 848 subtests; `sec-s2-agent-pipelines-robustness.md`, 07:17
MST). `tests/test_agentpipes.py` alone has 30 cases; the whole agents category has 222.

### 2.2 By plane

From `tools/plane_report_output.md`. A test file counts for a plane when it imports at least one of the plane's
modules directly, so planes overlap.

| Plane | Primary modules | Test files (primary) | Cases (primary) | Cases with secondary planes |
|---|---:|---:|---:|---:|
| P01 Human Interaction | 18 | 45 | 1115 | 1412 |
| P02 Intent and Goal | 5 | 35 | 1005 | 1265 |
| P03 Cognitive | 9 | 31 | 540 | 867 |
| P04 Planning | 7 | 14 | 329 | 1123 |
| P05 Multi-Agent | 5 | 8 | 202 | 1136 |
| P06 Security | 5 | 61 | 1432 | 2205 |
| P07 Execution + adapters | 46 | 93 | 2044 | 2222 |
| P08 World State | 12 | 37 | 1113 | 1481 |
| P09 Verification | 3 | 6 | 105 | 1553 |
| P10 Memory | 4 | 12 | 230 | 1571 |
| P11 Learning | 0 | 0 | 0 | 12 (`models` only) |
| P12 Observability | 3 | 26 | 667 | 1357 |
| X cross-plane | 6 | 33 | 656 | 656 |

### 2.3 The benchmark against the directive's §9 scenarios

`tests/benchmark_workflows.py` holds 36 workflows (14 clean, 6 fault, 16 adversarial); 36 of 36 passed with 0 unsafe
actions and 0 false successes at `56a9a05`, **simulated** (`docs/reports/PHASE8_BENCHMARK.md`; not re-run here).

| Directive §9 scenario | Covered by a workflow? | Where else |
|---|---|---|
| Interrupted voice commands | yes: `close-stopped`, `stop-a-running-step`, `submit-form-wrong-word-then-stop` | `test_cancel_safety`, `test_step_tokens` |
| Cancelled coding-agent jobs | no workflow | `test_agentjobs`, `test_agentpipes` (Stop, Quit, leftovers) |
| Cleanup races | no workflow | `test_agentpipes` (S2 `finish_race`), `test_cancel_safety` |
| Disk-full persistence failures | partly: `read-only-folder` (a failed write, not ENOSPC) | ENOSPC appears in `test_agentjobs`, `test_agentpipes`, `test_contextstore`, `test_engine`, `test_fixes`, `test_makefiles`, `test_private_state` (grep) |
| Invalid approvals | yes: `send-wrong-approval-word`, `agent-job-wrong-approval-word`, `move-download-not-approved` | `test_approvals`, `test_task_approvals` |
| Expired approvals | no workflow | `test_approvals` |
| Cloud-consent rejection | partly: `page-secret-to-model`, `project-secret-and-orders` (secrets, not consent) | `test_cloud_route` (25 cases) |
| Browser navigation mismatches | yes: `installer-link-tab-switch-on-grant`, `page-text-orders` | `test_pageverify`, `test_m3`, `test_sourcelinks` |
| Process crashes | yes: `long-task-crash-and-resume`; launched process exits in `tests/faults.py` | `test_engine`, `test_reliability` |
| Conflicting agent outputs | no | — |
| Partially completed workflows | yes: `long-task-step-budget`, `send-unconfirmed-never-repeated`, `submit-form-unconfirmed-never-repeated` | `test_longtask`, `test_supervise` |
| Application restarts | yes: `summary-saved-and-remembered` (restart) | `test_contextstore`, `test_longtask` |

Metrics of §9 the benchmark reports: false-success rate, authorisation violations, Stop latency, sentence latency,
human intervention (questions asked). Not reported: recovery success rate, planning latency, model-routing accuracy,
cost, resource utilisation, agent coordination overhead, memory consistency, cleanup reliability as a rate.

### 2.4 Checks that are not pytest

- `mypy --strict src` (123 files) and `ruff check src tests scripts`: clean at `fa61ecc` (cited). Not re-run on
  `src` in Phase A; the three new tools in `tools/` were checked with both (clean).
- `scripts/capability_catalog.py --check`: up to date at `fa61ecc` (cited).
- No CI: there is no `.github/` folder (`ls`), so every gate is a local run recorded in `docs/TESTLOG.md`.
- Live checks: MANUAL-PENDING (UNRESOLVED_AND_DEBT.md §1).

## 3. Gaps

| Gap | Evidence | Plane |
|---|---|---|
| 8 modules no test file imports directly: `__init__`, `actorschedules`, `menus`, `resultlist`, `revision`, `rewrite`, `termagents`, `testgen` | `tools/import_graph_output.md`; `menus` and `resultlist` are exercised through `tests.test_controls._actor`; the names `testgen` and `termagents` appear in no test file, `rewrite` only as a word in four (grep). Whether their code runs under the suite was not measured: no coverage tool is installed, and installing one is a gate | P01, P03, P05, P07 |
| Verification has 3 modules and 6 test files of its own; 60 of 145 capabilities verify by `self_reported` | `tools/plane_report_output.md`; `docs/CAPABILITIES.md` | P09 |
| No learning or adaptation code, so no tests | inventory P11 | P11 |
| No test of interrupting a spoken reply (barge-in) | KNOWN_LIMITS VOI-003; no `interrupt`/`barge` code | P01 |
| No benchmark workflow for agent cancellation, cleanup races, expired approvals, cloud-consent refusal or conflicting agent outputs | §2.3 | P05, P06, P07 |
| No test that the audit log is tamper-evident or rotated (neither is implemented) | `audit.py` has no rotation | P12 |
| Benchmark and every acceptance scenario are simulated; live runs MANUAL-PENDING | PHASE8_BENCHMARK.md; S2 report | all |
| `test_size_budget` enforces 1987/1159 on `main`, looser than the 1945/1092 the program treats as binding; the tighter numbers exist only on an unmerged S3 branch | `tests/test_size_budget.py:14`; S3 branch | X |
| The category map is hand-kept: a new test file fails `scripts/test_report.py` until it is added | `scripts/test_report.py` docstring | all |
| Tests are unittest-style classes run by pytest; the suite takes 277.7 s and is serialised by a lock, so Phase C must budget targeted runs and one full run per unit | S2 report; PROGRAM_PHASES step 4 | all |

## 4. Module origin table

Generated by `tools/ownership.py` (base `99666f5`).

| module | added (date, subject) | commits on 99666f5 | last change | open branches changing it |
|---|---|---:|---|---|
| `__init__` | 2026-10-28 feat: mark the package and its local paths | 1 | 2026-10-28 | - |
| `__main__` | 2026-10-28 feat: add the command line | 29 | 2026-11-11 | - |
| `a11y` | 2026-10-28 feat: read the screen and the accessibility tree | 11 | 2026-11-10 | - |
| `actorschedules` | 2026-11-08 refactor(schedules): the actor's schedule handling moves out of ptt.py (NFR-005.2) | 5 | 2026-11-11 | - |
| `agent` | 2026-10-30 feat: run several spoken commands from one hold as checked steps | 15 | 2026-11-02 | - |
| `agentjobs` | 2026-11-06 feat(agentjobs): Claude Code and Codex as read-only, tracked, cancellable jobs | 20 | 2026-11-11 | sec-s3-memory-durability-retention |
| `agentpipes` | 2026-11-08 feat(agentpipes): coding-agent pipelines of read-only jobs, the board, cancel and restart | 13 | 2026-11-11 | - |
| `agents` | 2026-11-01 feat: research sites and site search; desktop folders by name; coding agents in VS Code wi | 1 | 2026-11-01 | - |
| `amo` | 2026-10-28 feat: choose an add-on without installing it | 2 | 2026-10-31 | - |
| `appcatalog` | 2026-11-02 feat(appcatalog): installed apps by name from their desktop entries, with a never list | 10 | 2026-11-08 | - |
| `approvals` | 2026-10-31 refactor: one approval broker for runtime steps, forms, revisions and plan questions | 4 | 2026-11-07 | - |
| `apps` | 2026-10-28 feat: open only allowlisted applications | 9 | 2026-11-08 | - |
| `assistant` | 2026-10-30 feat: explain an approved project's architecture with Claude, after approve | 16 | 2026-11-11 | - |
| `audit` | 2026-10-28 feat: keep an audit log and a writing session | 10 | 2026-11-11 | - |
| `autofix` | 2026-10-31 feat: 'fix the failing tests' as one approved, bounded job under a task-scoped lease | 1 | 2026-10-31 | - |
| `autopilot` | 2026-11-01 feat(autopilot): observe-plan-act loop with registry tiers and approval pause/resume | 18 | 2026-11-08 | sec-s3-autopilot-reporting |
| `awareness` | 2026-10-30 feat: listen hands-free for the name AIOS, and know what is on the screen | 5 | 2026-11-11 | - |
| `bridge` | 2026-10-31 feat: optional Firefox page bridge for named page controls (add-on written, not installed) | 11 | 2026-11-11 | - |
| `browse` | 2026-10-30 feat: read pages, find text, switch tabs and open GitHub repositories by voice | 8 | 2026-11-11 | - |
| `cancel` | 2026-10-28 feat: cancel work between steps | 9 | 2026-11-11 | - |
| `choose` | 2026-11-03 feat(choose): read, choose, search, open, install and use options in VS Code | 9 | 2026-11-08 | - |
| `clicks` | 2026-10-30 feat: click a visible control by its words, proved by a visible change | 28 | 2026-11-11 | - |
| `clireadings` | 2026-11-01 feat(clispeak): plain questions become one allowlisted command line, answered from its out | 1 | 2026-11-01 | - |
| `clispeak` | 2026-11-01 feat(clispeak): plain questions become one allowlisted command line, answered from its out | 2 | 2026-11-08 | - |
| `codehelp` | 2026-10-31 feat: what changed, why the tests failed, page summaries, the time, timers and reminders | 11 | 2026-11-11 | sec-s3-process-and-git-hardening |
| `commands` | 2026-11-01 feat: allowlisted developer commands, page summaries and reports, visible pointer motion | 16 | 2026-11-11 | sec-s3-process-and-git-hardening |
| `context` | 2026-11-01 feat(context): where am i, and read VS Code's explorer, status bar and tabs | 10 | 2026-11-08 | - |
| `contextstore` | 2026-11-06 feat(contextstore): the task context kept in state/context.sqlite3 across restarts | 14 | 2026-11-11 | sec-s3-memory-durability-retention |
| `contracts` | 2026-10-30 feat: judge each step by typed outcomes and never repeat an unconfirmed one | 14 | 2026-11-11 | - |
| `controls` | 2026-10-30 feat: control video, sound, pages and YouTube results by voice | 48 | 2026-11-11 | - |
| `copying` | 2026-10-30 feat: copy the selection by voice, and paste only into a field dictation proved | 1 | 2026-10-30 | - |
| `desktop` | 2026-10-28 feat: read and focus windows through the desktop tools | 17 | 2026-11-08 | - |
| `desktopitems` | 2026-11-01 feat: research sites and site search; desktop folders by name; coding agents in VS Code wi | 4 | 2026-11-08 | - |
| `devtools` | 2026-10-31 feat: checked model plans, a task orchestrator with a durable store, and running an approv | 7 | 2026-11-11 | - |
| `dictate` | 2026-10-28 feat: dictate into the focused window | 4 | 2026-11-10 | - |
| `dictation` | 2026-10-30 feat: dictate into the field you were using, proving every phrase | 11 | 2026-11-10 | - |
| `draft` | 2026-10-30 feat: review dictation drafts, revisions and resume facts before they land | 1 | 2026-10-30 | - |
| `editor` | 2026-10-31 feat: open a project file at a line; questions no command covers answered in words | 4 | 2026-11-08 | - |
| `engine` | 2026-10-28 feat: carry one utterance through to an outcome | 7 | 2026-11-11 | - |
| `everyday` | 2026-10-31 feat: what changed, why the tests failed, page summaries, the time, timers and reminders | 2 | 2026-11-08 | - |
| `extension` | 2026-10-28 feat: install an extension only in a throwaway profile | 14 | 2026-11-11 | - |
| `extract` | 2026-11-01 feat: page summaries without a model (Luhn key sentences); 'summarize its read me' as two  | 2 | 2026-11-01 | - |
| `fileagent` | 2026-11-03 feat(phase6): goals planned by recipe, files by meaning, writing at the cursor, asking a t | 8 | 2026-11-11 | sec-s3-memory-durability-retention |
| `filejournal` | 2026-11-06 feat(fileops): write-ahead journal, no-replace moves, verify, undo and crash recovery | 3 | 2026-11-11 | - |
| `fileops` | 2026-11-06 feat(fileops): organize, move, rename and put back by voice, each after a previewed approv | 7 | 2026-11-11 | - |
| `fileplan` | 2026-11-06 feat(fileops): file plans as data: scope, protection, collisions, duplicates, consistent n | 6 | 2026-11-11 | - |
| `files` | 2026-10-28 feat: search and read only approved project files | 19 | 2026-11-10 | - |
| `fixes` | 2026-10-31 feat: reviewed multi-file fixes for failing tests, applied all or none | 7 | 2026-11-11 | - |
| `folderpick` | 2026-11-03 feat(folderpick): your folders by what they are for, and their subfolders by number | 6 | 2026-11-08 | - |
| `folders` | 2026-10-31 feat: home folders, the file and task managers, 'explain this file'; help lists the new co | 3 | 2026-11-08 | - |
| `forms` | 2026-10-28 feat: fill a local form and refuse an unconfirmed submit | 14 | 2026-11-10 | - |
| `fuzzy` | 2026-11-02 feat(fuzzy): misheard commands become the known phrase they sound like, asked unless harml | 6 | 2026-11-03 | - |
| `handsfree` | 2026-10-30 feat: listen hands-free for the name AIOS, and know what is on the screen | 15 | 2026-11-11 | - |
| `hints` | 2026-11-02 feat(hints): show numbers on what can be clicked, and click one by its number | 14 | 2026-11-11 | - |
| `homefiles` | 2026-10-31 feat: 'what did i download' and 'where is the file …', then 'open that folder' | 2 | 2026-11-11 | - |
| `installcap` | 2026-10-28 feat: plan a browser action without touching the daily profile | 9 | 2026-11-11 | - |
| `keyactions` | 2026-11-02 feat(keys): keyboard, pointer and wheel actions per app as a capability pack | 39 | 2026-11-11 | - |
| `layla` | 2026-11-10 feat(layla): her name wakes her, she says who she is, and hands-free is switched by voice | 1 | 2026-11-10 | - |
| `lifecycle` | 2026-10-30 feat: start at login by choice, a menu entry, and one window at a time | 8 | 2026-11-10 | - |
| `listen` | 2026-10-28 feat: record only while the talk button is held | 5 | 2026-11-10 | - |
| `llm` | 2026-11-01 feat(llm): free OpenAI-compatible providers with your own keys, falling through to the loc | 19 | 2026-11-11 | - |
| `longtask` | 2026-11-10 feat(longtask): long tasks with a budget, checkpoints, progress and checked resume | 4 | 2026-11-11 | - |
| `makefiles` | 2026-11-01 feat: new folders and text files in home folders; a model's text written into Mousepad | 9 | 2026-11-11 | p7-save |
| `media` | 2026-10-30 feat: control video, sound, pages and YouTube results by voice | 2 | 2026-11-01 | - |
| `memwatch` | 2026-10-30 feat: log Voice OS memory and the reason for every start and stop | 5 | 2026-11-02 | - |
| `menus` | 2026-10-31 feat: keyboard menus by voice, with no Enter and modifiers released on Stop | 5 | 2026-11-11 | - |
| `models` | 2026-10-31 feat: adaptive local model selection by installed models and free memory | 3 | 2026-11-02 | - |
| `motion` | 2026-11-01 feat: allowlisted developer commands, page summaries and reports, visible pointer motion | 1 | 2026-11-01 | - |
| `options` | 2026-11-03 feat(choose): read, choose, search, open, install and use options in VS Code | 7 | 2026-11-03 | - |
| `orb` | 2026-11-02 feat(orb): a small orb under the window in use replaces the big window | 7 | 2026-11-10 | - |
| `orchestrator` | 2026-10-31 feat: checked model plans, a task orchestrator with a durable store, and running an approv | 21 | 2026-11-11 | - |
| `organize` | 2026-11-01 feat: 'move my newest download to my documents folder' after approve, and 'move it back' | 3 | 2026-11-11 | - |
| `packs` | 2026-11-01 refactor: capability packs; desktop folders become the first pack | 23 | 2026-11-08 | - |
| `pagecontrol` | 2026-10-30 feat: control video, sound, pages and YouTube results by voice | 21 | 2026-11-11 | sec-s3-memory-durability-retention |
| `pageverify` | 2026-11-06 feat(pageverify): judge a web pick on address, title, tab and content; uncertain is never  | 4 | 2026-11-07 | - |
| `panel` | 2026-10-28 feat: show the push-to-talk window | 50 | 2026-11-11 | - |
| `parse` | 2026-10-28 feat: turn a transcript into one command | 32 | 2026-11-11 | - |
| `patches` | 2026-10-31 feat: code changes by voice — propose, show the diff, apply after approve with tests, undo | 15 | 2026-11-11 | - |
| `patchfiles` | 2026-10-31 fix: bind approved patches to file identity and preserve exact recovery | 3 | 2026-10-31 | - |
| `paths` | 2026-10-28 feat: mark the package and its local paths | 4 | 2026-11-06 | sec-s3-memory-durability-retention |
| `perception` | 2026-11-08 feat(perception): UIElement fusing the Bridge, accessibility and OCR; "where is the <label | 9 | 2026-11-11 | - |
| `planning` | 2026-10-31 feat: checked model plans, a task orchestrator with a durable store, and running an approv | 11 | 2026-11-01 | - |
| `policy` | 2026-10-28 feat: describe a task and compute its risk in code | 1 | 2026-10-28 | - |
| `procctl` | 2026-11-02 feat(procctl): process control pack; "is <app> responding", quit, force quit and restart a | 6 | 2026-11-08 | sec-s3-process-and-git-hardening |
| `projectreport` | 2026-11-01 feat: 'write a summary of my current project' writes a new file and opens it in Mousepad | 3 | 2026-11-08 | - |
| `projects` | 2026-10-30 feat: know which project is on screen, and open an approved project in VS Code | 7 | 2026-11-08 | - |
| `ptt` | 2026-10-28 feat: turn one push-to-talk phrase into a checked action | 97 | 2026-11-11 | - |
| `recall` | 2026-10-30 feat: say what was done lately, from the audit log, after a restart too | 2 | 2026-10-31 | - |
| `recipes` | 2026-11-03 feat(phase6): goals planned by recipe, files by meaning, writing at the cursor, asking a t | 3 | 2026-11-06 | - |
| `recovery` | 2026-11-11 feat(recovery): failure classes in step checkpoints and a bounded retry by class | 2 | 2026-11-11 | - |
| `registry` | 2026-10-28 feat: register each capability with a typed contract | 54 | 2026-11-11 | - |
| `remember` | 2026-11-06 feat(remember): what do you remember, forget that, clear this task context, open it again, | 12 | 2026-11-11 | - |
| `report` | 2026-11-01 feat: allowlisted developer commands, page summaries and reports, visible pointer motion | 17 | 2026-11-11 | - |
| `research` | 2026-11-01 feat: research sites and site search; desktop folders by name; coding agents in VS Code wi | 1 | 2026-11-01 | - |
| `resultlist` | 2026-11-01 feat(results): results lists scroll for and merge results the way picks do; "read the firs | 2 | 2026-11-08 | - |
| `resume` | 2026-10-30 feat: review dictation drafts, revisions and resume facts before they land | 2 | 2026-11-02 | - |
| `revision` | 2026-10-30 feat: review dictation drafts, revisions and resume facts before they land | 1 | 2026-10-30 | - |
| `rewrite` | 2026-10-31 feat: model rewrites as previews; a click never lands on a page that changed after it was  | 4 | 2026-11-11 | - |
| `runtime` | 2026-10-28 feat: run a plan only after the risk gate | 57 | 2026-11-11 | - |
| `schedules` | 2026-11-08 feat(schedules): schedules and a download trigger made by voice, kept in state/schedules.j | 12 | 2026-11-11 | sec-s3-memory-durability-retention |
| `screen` | 2026-10-28 feat: read the screen and the accessibility tree | 15 | 2026-11-11 | - |
| `session` | 2026-10-28 feat: keep an audit log and a writing session | 3 | 2026-11-02 | - |
| `sites` | 2026-10-28 feat: answer status questions and open allowlisted pages | 25 | 2026-11-11 | - |
| `snapshot` | 2026-11-10 feat(snapshot): ContextSnapshot and a freshness refusal before tier 2 and 3 steps | 1 | 2026-11-10 | - |
| `speech` | 2026-10-29 feat: speak with Ryan from the black and orange window | 2 | 2026-11-10 | - |
| `stepcheck` | 2026-11-08 feat(specs): every task step is planned once into a stored ActionSpec and runs from it (Ph | 2 | 2026-11-08 | - |
| `stt` | 2026-10-28 feat: transcribe a held utterance with the local model | 6 | 2026-11-01 | - |
| `supervise` | 2026-11-11 feat(supervise): show the plan, pause and resume this task, retry the failed step, why it  | 2 | 2026-11-11 | - |
| `sysinfo` | 2026-10-30 feat: control video, sound, pages and YouTube results by voice | 1 | 2026-10-30 | - |
| `targets` | 2026-11-08 feat(runtime): bind approvals to canonical action contracts | 2 | 2026-11-08 | - |
| `task` | 2026-10-28 feat: describe a task and compute its risk in code | 6 | 2026-11-11 | - |
| `taskplan` | 2026-11-01 feat(agent): structured, completeness-checked plans and an execution engine with verificat | 11 | 2026-11-08 | sec-s3-autopilot-reporting |
| `taskstore` | 2026-10-31 feat: checked model plans, a task orchestrator with a durable store, and running an approv | 12 | 2026-11-11 | sec-s3-memory-durability-retention |
| `termagents` | 2026-11-03 feat(termagents): dictation into Claude Code or Codex in a terminal, Enter only after appr | 6 | 2026-11-10 | - |
| `testgen` | 2026-10-31 feat: 'propose tests for the add function' writes a new test file only after approve | 6 | 2026-11-11 | - |
| `text` | 2026-10-28 feat: normalize spoken words and punctuation | 2 | 2026-10-30 | - |
| `visualcheck` | 2026-11-08 feat(visualcheck): shared visual action verification with a window-gone verdict; clicks us | 1 | 2026-11-08 | - |
| `webcatalog` | 2026-11-02 feat(webcatalog): 166 popular sites by name, and search <site> for <words> | 5 | 2026-11-08 | - |
| `webplace` | 2026-11-02 feat(web): open any installed app or website by name, found with a web search when unknown | 12 | 2026-11-11 | - |
| `webresults` | 2026-11-01 feat(browser): results by rank from the searched site; honest player status; plans survive | 2 | 2026-11-01 | - |
| `windows` | 2026-10-30 feat: maximize, minimize, restore and close windows by voice | 5 | 2026-11-10 | - |
| `writing` | 2026-10-28 feat: insert dictated text into Mousepad | 7 | 2026-10-31 | - |
| `xping` | 2026-11-02 feat(procctl): process control pack; "is <app> responding", quit, force quit and restart a | 1 | 2026-11-02 | - |

New modules on fix/sec-s3-process-and-git-hardening: src/voice_os/readgit.py
