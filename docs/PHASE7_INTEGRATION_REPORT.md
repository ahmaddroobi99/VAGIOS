# Phase 7 — Integration report

How Phase 7 reached `main`, merge by merge. Written 2026-11-08 from `git log`, `gh pr list` / `gh pr view` (read
only) and the test records in `state/backups/2026-11-06-phase7/` and `state/backups/program/`. Times are MST (UTC−7)
as git records them; `gh` times are UTC and are given where they are the only source. Nothing here was re-run for
this report except the counts of the JUnit files and a syntax check of `report.py` at four commits (section 5).

Status words used in this report: **Implemented**, **Automatically tested**, **Live tested**, **User accepted**,
**Blocked or pending**. Everything below is at most *Automatically tested*. No live test, microphone test, Firefox
Bridge pairing test or user test has a record (section 8).

## 1. Summary

- Phase 7 was developed on `feat/phase7-bridge-memory` and its sub-branches (commits from 2026-11-06 21:09 to 22:15 MST,
  per the correction entry in `docs/TESTLOG.md`). On 2026-11-06 22:26 MST Ahmad chose to push `main` (`542dd22..e8fc9a3`) and the Phase 7
  branch; pull request 6 was opened at 22:26:53 MST (05:26:53 UTC).
- On 2026-11-07 between 08:50 and 08:58 MST, Ahmad merged pull requests 6 to 14 into `main` on GitHub, nine merges in
  7 minutes 52 seconds (first-parent merge times 08:50:11 to 08:58:03).
- One of those merges broke `main`: a GitHub web merge (71c9c72) left an unterminated docstring in
  `src/voice_os/report.py`, so `main` did not import (73 test collection errors). It was found on 2026-11-08 and
  repaired by pull request 15 (c859e5d, merged 13:45:20 MST).
- Pull request 16 (Phase 7 closure, merged 14:45:16 MST) added the wave-2 safety fixes (REQ-P7-001..005), the
  remaining reviewed fixes, the Phase 8 design and the Phases 8 to 12 program plan.
- Since then four program slices were merged (pull requests 17 to 20). `main` is 4b3efc8 (2026-11-08 16:24:44 MST).
- Nine local fix branches still carry commits that are not in `main` (section 6).

## 2. Pull requests, in the order they entered `main`

First-parent history of `main` from e8fc9a3 (`git log --first-parent --format='%h %ci %s' main`). "Non-merge
commits" counts `git log --no-merges <merge>^1..<merge>^2`. "Diff" is `git diff --shortstat <merge>^1 <merge>`.

| Order | PR | Branch | Merge commit | Merged (MST) | Non-merge commits | Diff against its first parent |
|---|---|---|---|---|---|---|
| 1 | 7 | `fix/p7-memory` | 43e3617 | 2026-11-07 08:50:11 | 40 | 69 files, +10690 −175 |
| 2 | 6 | `feat/phase7-bridge-memory` | b190ffe | 2026-11-07 08:50:54 | 2 | 2 files, +242 |
| 3 | 8 | `fix/p7-save` | 7366704 | 2026-11-07 08:52:30 | 2 | 6 files, +326 −35 |
| 4 | 9 | `fix/p7-safety` | 3a7532f | 2026-11-07 08:53:15 | 2 | 7 files, +193 −10 |
| 5 | 10 | `integrate/fixes-2026-11-03` | c3df00b | 2026-11-07 08:55:06 | 4 | 5 files, +239 |
| 6 | 11 | `fix/p7-orch` | 20518f4 | 2026-11-07 08:55:27 | 5 | 9 files, +629 −36 |
| 7 | 12 | `feat/p7-speech` | 9a48a19 | 2026-11-07 08:56:32 | 3 | 2 files, +2367 |
| 8 | 13 | `fix/p7-agents` | de94a98 | 2026-11-07 08:57:14 | 4 | 6 files, +297 −28 |
| 9 | 14 | `fix/p7-bridge` | 9fa7dc8 | 2026-11-07 08:58:03 | 3 | 4 files, +271 −18 |
| 10 | 15 | `fix/main-report-merge` | a4bf428 | 2026-11-08 13:45:20 | 1 | 1 file, +7 −15 |
| 11 | 16 | `integrate/phase7-closure` | e1b9358 | 2026-11-08 14:45:16 | 20 | 53 files, +5751 −336 |

`gh pr view` agrees on the dates: PR 6 created 2026-11-07T05:26:53Z, merged 15:50:54Z; PR 15 created 20:44:53Z, merged
20:45:20Z (2026-11-08); PR 16 created 21:44:55Z, merged 21:45:16Z. All were merged by `ahmaddroobi99`, base `main`.

### What each contained

- **PR 7 (`fix/p7-memory`, 43e3617) and PR 6 (`feat/phase7-bridge-memory`, b190ffe).** PR 7 was merged first and its
  branch history already held the Phase 7 work, so it carried 40 commits: the Bridge results and verification
  (protocol v2, `pageverify.py`), the persistent context (`contextstore.py`, `remember.py`), reversible file
  operations (`fileops.py`, `filejournal.py`), read-only coding-agent jobs (`agentjobs.py`), the preview before
  approval, the end-to-end test `tests/test_phase7_flow.py`, the Phase 7 final report and test log (dbde9cb), the
  correction of two estimated times (a3cf624) and three memory fixes (8290e21, 19115bf, 297703a). PR 6 then added only
  its last two commits: the requirements file `docs/AIOS_REQUIREMENTS_PHASE7_8.md` (7791bac) and
  `scripts/test_report.py` (8870ba3). GitHub shows PR 6 as 42 commits, 70 files, +10616 −170, because it still lists
  the 40 commits PR 7 had already brought in.
- **PR 8 (`fix/p7-save`).** `f192928` a goal saves only the summaries it made; `420c205` a failed write leaves no
  empty file and keeps its cause. Audit findings `summaries-accumulate-across-goals`, `failed-write-leaves-empty-file`.
- **PR 9 (`fix/p7-safety`).** `0c7dd69` an approval is timed from the end of the reply that asks it
  (`approval-expires-while-preview-is-spoken`, `approval-expires-during-plan-speech`); `7d439f3` git and publishing
  click labels wait for "approve submit" (`click-labels-miss-git-and-publish-words`, recorded as partially fixed).
- **PR 10 (`integrate/fixes-2026-11-03`).** Four documentation and housekeeping commits (capability catalog,
  decisions and test log of the reconciliation, status, `.gitignore` for worktrees). No source change.
- **PR 11 (`fix/p7-orch`).** Five orchestration fixes: cancel the task, Pause during a round, the task and plan phrases
  in both grammars, status within a round, resume after a restart.
- **PR 12 (`feat/p7-speech`).** The synthetic-speech harness `scripts/voice_conditions.py` and
  `tests/test_voice_conditions.py` (2367 added lines, two files). Its first commit (f7a89cd) is marked `wip` in its
  subject: the harness as an agent left it when a usage limit cut it off, "not yet run or reviewed"; the next two
  commits (7ddc1a9, 99b08d1) extend and test it.
- **PR 13 (`fix/p7-agents`).** "In this project" names no folder (`repo-words-misparse`); a job that finished while
  Voice OS was away keeps its answer; quitting Voice OS ends its agent jobs and waits; the last check in `unsafe()`
  refuses `=`-forms, aliases and subcommands (c9ef145).
- **PR 14 (`fix/p7-bridge`).** Three Bridge verification fixes: an error page at the result's address is never
  "opened" (30613a1); the page's private query and fragment never reach the audit log (e12f45b); only places reached
  after the click confirm a redirect (e71b2aa).
- **PR 15 (`fix/main-report-merge`, c859e5d).** One file, `src/voice_os/report.py`: see section 3.
- **PR 16 (`integrate/phase7-closure`, e1b9358).** 20 commits:
  - wave 2 fixes for REQ-P7-001 (c235a44, Stop and step timeouts never terminate user-facing applications),
    REQ-P7-002 (2d14048, an unverified submission is never reported "Sent."; test 61ee386), REQ-P7-003 (10dba99,
    key, click and close approvals bound to the window), REQ-P7-005 (628bd2a, close only the terminal Voice OS
    opened), REQ-P7-004 (b875b0f, a save is confirmed only by the file written on disk; test 361e9cb);
  - e1cb679 (secret shapes withheld from cloud prompts and command output, finding severity S0), db91447 (the plan
    says Codex may run commands and where what an agent reads goes), b665b26 (results the add-on cannot tell apart
    are read from the screen);
  - tests: 4688a09 (orchestration tests that save a real file), 87cc695 (the closure test files in their categories);
  - documents: Phase 8 architecture, requirements, a 15-task roadmap, the AIOS stages after Phase 8, the Phases 8 to
    12 program (`docs/PROGRAM_PHASES_8_12.md`) and the closure evidence (46f8a1c).

The reviewed fixes landed in `main` under new commit ids (e1cb679, db91447, b665b26, c235a44, 2d14048, 10dba99,
628bd2a, b875b0f). The branch commits with the earlier ids are the ones listed in section 6.

## 3. The merge that broke `main`, and its repair

- **Cause.** Commit 71c9c72, "Merge branch 'main' into fix/p7-save", was made by GitHub (committer
  `GitHub <noreply@github.com>`, author Ahmad Droobi) on 2026-11-07 08:52:20 MST, in the web interface, to bring `main`
  (parent 420c205 is the branch; parent b190ffe is `main` after PR 6) into the `fix/p7-save` branch before PR 8.
  `fix/p7-save` and `fix/p7-memory` had both changed `add_to_report` in `src/voice_os/report.py`. The merge kept the
  task-aware version from `fix/p7-save` and left the tail of the `fix/p7-memory` version after `report_task`, which
  is an unterminated docstring (`c859e5d` commit message).
- **Check made for this report.** `git show <commit>:src/voice_os/report.py`, compiled with the project's Python:
  71c9c72 and 9fa7dc8 → `SyntaxError: unterminated triple-quoted string literal (detected at line 198)`, line 148;
  c859e5d and a4bf428 → compiles. 71c9c72 is an ancestor of 9fa7dc8, so every merge from PR 8 to PR 14 on
  `main` (7366704 onward) carried the broken file.
- **Effect.** `docs/TESTLOG.md`, entry "2026-11-08 13:40–14:44 MST": on GitHub `main` 9fa7dc8, `pytest` gave 73
  collection errors; mypy and ruff failed. The record is `state/backups/2026-11-06-phase7/junit-main-9fa7dc8.xml`: 73
  test cases, 73 errors, 0 failures, with the run stamped 2026-11-07T09:13:27 MST, 15 minutes after the last merge
  (08:58:03); the TESTLOG entry that reports it is dated 2026-11-08. From PR 8 (7366704, 08:52:30 on 2026-11-07) to the
  repair (13:45:20 on 2026-11-08), `main` held the broken file for about 28 hours 53 minutes (computed from the two git
  times).
- **Repair.** Pull request 15, `fix/main-report-merge`, commit c859e5d (2026-11-08 13:43:39 MST), merge a4bf428 at
  13:45:20. One file, 22 lines changed (+7 −15 against its first parent). The repaired function keeps both fixes: a summary made
  in a task carries that task, and the same page summarized again keeps only its newest summary. Voice OS was then
  restarted on a4bf428 (TESTLOG: SIGTERM to the old process, new process started 13:46:03).

## 4. Phase 7 closure (pull request 16)

Merge e1b9358, 2026-11-08 14:45:16 MST, 20 non-merge commits, 53 files, +5751 −336. Its contents are in section 2.
Evidence recorded for it in `docs/TESTLOG.md` ("2026-11-08 13:40–14:44 MST"):

- 23 post-merge reviews of the Phase 7 fixes: all approved, each with "fails before: yes, passes after: yes"
  (`state/backups/2026-11-06-phase7/fixes/post-*-review.jsonl`).
- Wave 2: each of the five requirement fixes approved by an independent reviewer with fail-before and pass-after
  (`fixes/w2-*-review.jsonl`).
- First full run at 361e9cb: 6 tests failed (`junit-closure-361e9cb.xml`): orchestration tests whose stand-in editor
  never wrote the file met REQ-P7-004's evidence rule. Fixed in the tests (4688a09: an editor stand-in that really
  saves; reviewed, no source change, no assertion weakened).
- Final full run at 87cc695: 0 failed (`junit-closure-87cc695.xml`).

What the record says is still open after PR 16 (TESTLOG): live Bridge pairing and the 20 live browser trials,
microphone acceptance (MIC-06 to MIC-12, Test I), one approved live agent job, the `forms.py` `confirm_submit` path
(it did not get REQ-P7-002's treatment) and the work-in-progress commits of the second fix batches (section 6).

## 5. Full-suite results at each integration point

Counts come from the `<testcase>` and `<testsuite tests=…>` elements of the JUnit files, read with a short script
(`python3 -I`, `xml.etree.ElementTree`). "Cases" is the number of `<testcase>` elements; "Subtests" is the suite's
`tests` total minus the cases (the file counts each subtest as a test). A JUnit file is a fact for the commit its name
or the TESTLOG gives, no other. "Failed" counts cases with a `<failure>`, "Errors" cases with an `<error>`; no file has
skipped cases.

| Record (in `state/backups/…`) | Commit it belongs to | Why that commit | Cases | Subtests | Failed | Errors | Run started (MST) |
|---|---|---|---|---|---|---|---|
| `2026-11-06-phase7/junit-dbde9cb.xml` | dbde9cb (Phase 7 release candidate) | name; TESTLOG 2026-11-06 22:20 | 1470 | 4620 | 0 | 0 | 2026-11-06 22:20:36 |
| `2026-11-06-phase7/junit-main-9fa7dc8.xml` | 9fa7dc8 (`main` after PR 14) | name; TESTLOG 2026-11-08 | 73 | 0 | 0 | 73 | 2026-11-07 09:13:27 |
| `2026-11-06-phase7/junit-main-fix.xml` | the repair, PR 15 (c859e5d) | TESTLOG: "repaired by PR #15 (c859e5d … full suite 1558 passed, 4837 subtests)" | 1558 | 4837 | 0 | 0 | 2026-11-08 13:40:57 |
| `2026-11-06-phase7/junit-closure-361e9cb.xml` | 361e9cb (closure branch) | name; TESTLOG "First full run (361e9cb)" | 1611 | 4880 | 6 | 0 | 2026-11-08 14:27:05 |
| `2026-11-06-phase7/junit-closure-87cc695.xml` | 87cc695 (closure branch, in PR 16) | name; TESTLOG "Final full run at 87cc695" | 1611 | 4880 | 0 | 0 | 2026-11-08 14:41:10 |
| `program/junit-p9-f639074.xml` | f639074 (PR 17 branch) | name; `docs/PROGRAM_PHASES_8_12.md` "1656 passed" | 1656 | 4906 | 0 | 0 | 2026-11-08 15:13:16 |
| `program/junit-p10-ebde932.xml` | ebde932 (PR 18 branch) | name | 1679 | 4931 | 0 | 0 | 2026-11-08 15:34:49 |
| `program/junit-p12-fea4cc9.xml` | fea4cc9 (PR 19 branch, earlier) | name | 1702 | 4972 | 1 | 0 | 2026-11-08 15:41:15 |
| `program/junit-p12-bcdcc71.xml` | bcdcc71 (PR 19 branch, final) | name | 1702 | 4972 | 0 | 0 | 2026-11-08 15:45:58 |
| `program/junit-p8a-d930e55.xml` | d930e55 (PR 20 branch, earlier) | name | 1740 | 4995 | 6 | 0 | 2026-11-08 15:50:16 |
| `program/junit-p8a-02301a7.xml` | 02301a7 (PR 20 branch tip) | name | 1741 | 4997 | 0 | 0 | 2026-11-08 16:21:11 |

Checks on these figures:

- The first four rows agree with `docs/TESTLOG.md`: 1470 passed and 4620 subtests; 1558 passed and 4837 subtests; 1611
  passed and 4880 subtests (the 361e9cb run: "6 failed, 1605 passed"; the file shows 6 failed of 1611 cases).
  `docs/PROGRAM_PHASES_8_12.md` gives 1611 and 1656 passed for the closure and perception slices.
- The failures named in the files: `junit-closure-361e9cb.xml`, 6 cases in `tests/test_task_approvals.py` (SupersededTests 1, PauseInRoundTests 2, LiveStatusTests 1, RestartPlanTests 2; the
  messages seen say "I saw no sign that it saved"); `junit-p12-fea4cc9.xml`, 1 case, `tests.test_agentjobs.CancelTests
  .test_quitting_voice_os_ends_running_jobs_before_it_exits` (`AttributeError: 'SimpleNamespace' object has no
  attribute '_schedule_stop'`, the next commit, bcdcc71, is titled "test(agentjobs): the quit test's stand-in window has the schedules' stop event, and quitting must set it");
  `junit-p8a-d930e55.xml`, 5 cases in `tests/test_schedules.py` (`'Actor' object has no attribute '_check_step'`) and 1 in
  `tests/test_size_budget.py`, which `docs/TESTLOG.md` entry "2026-11-08 16:16 MST" records as the failure before the fix in 4b4bdf8.
- **Latest full-suite record for `main`.** `main` is 4b3efc8, the merge of PR 20. The commit 02301a7 is its second
  parent, and `git diff --stat 02301a7 4b3efc8` prints nothing, so both commits have the same files. The record
  `program/junit-p8a-02301a7.xml` therefore covers the tree of `main`: **1741 cases, 4997 subtests, 0 failed, 0
  errors, 0 skipped, 180.8 s.** `docs/TESTLOG.md` has no entry that describes this run (its last entry, 16:16 MST,
  says "Full suite: not run here (left to the integration run)"); the only evidence is the file and its name. No
  full-suite record exists for the merge commits of PR 17, 18 and 19 themselves; the files named after their branch
  heads (above) are the nearest records.

### mypy and ruff

From `docs/TESTLOG.md` and the commit message of c859e5d (the commands are as the log gives them):

| Point | Command and result, as logged |
|---|---|
| Phase 7 release candidate (dbde9cb) | `mypy --strict src` → "no issues (111 files)"; `ruff check src tests scripts` → "clean" (entry 2026-11-06, "Final") |
| `main` 9fa7dc8 | "`pytest` → 73 collection errors (`src/voice_os/report.py:148` unterminated docstring …); mypy and ruff failed." (no counts logged) |
| Repair, PR 15 (c859e5d) | "mypy --strict src clean (111 files); ruff clean" (commit message and TESTLOG) |
| Closure, 87cc695 | "`mypy --strict src` no issues (111 files); `ruff check src tests scripts` clean" |
| PR 20 branch, 4b4bdf8 | "`mypy --strict src` → no issues (117 files); `ruff check src tests scripts` → clean" |

For PR 17, 18 and 19 the records give mypy and ruff only for the slices' own changes, not as a log entry for the
integration: `state/backups/program/p9-perception.md` ("mypy --strict clean (113 files)", ruff clean),
`p10-agent-pipelines.md` ("mypy --strict src: no issues in 112 files; ruff: all checks passed"), `p12-proactive.md`
("mypy --strict src clean (112 files); ruff clean"). I did not run mypy or ruff for this report.

## 6. Fix branches that still carry commits not in `main`

`git log --oneline main..<branch>` for each local branch named `fix/p7-*` or `feat/p7-*`, on 2026-11-08 with `main` at
4b3efc8. All listed commits are **not merged**. `TESTLOG.md` and the commit subjects record the `wip(…)` commits as
work in progress left when a usage limit stopped a fix agent ("not reviewed, do not merge as is"); they are not to be
merged as they are. `git cherry main <branch>` marks a commit `-` when `main` already holds a patch-equivalent change;
that is noted.

| Branch | Commits ahead of `main` | Commit ids and subjects | Status |
|---|---|---|---|
| `fix/p7-keys` | 5 | bd73b1a test(keys): a window change, a Save As and several terminals…; 5ef7deb fix(keys): a save is confirmed only by the file written on disk; 4b5cd95 fix(windows): close only the terminal Voice OS opened…; 155b8bf fix(keys): bind key, click and close approvals to the window…; bbbd562 wip(keys): partial work… | not merged. `git cherry`: 5ef7deb and 4b5cd95 have an equivalent in `main` (b875b0f, 628bd2a); bbbd562, 155b8bf and bd73b1a do not (`main` holds 10dba99 and 361e9cb instead) |
| `fix/p7-send` | 3 | e6ba787 test(cross-safety): scenario C…; 41837e2 fix(send): an empty read-back after Enter is not "Sent."…; c14b099 wip(send)… | not merged. `main` holds the same fix under 2d14048 and 61ee386; `git cherry` finds no patch-equivalent |
| `fix/p7-cancel` | 2 | d1b7b70 test(cancel): Stop after an approval and a window change…; 92bfb07 wip(cancel)… | not merged. `main` holds c235a44 for REQ-P7-001; `git cherry` finds no patch-equivalent |
| `fix/p7-bridge` | 2 | 305dc67 wip(bridge)…; 87804db fix(bridge): results the add-on cannot tell apart are read from the screen | not merged under these ids; 87804db is in `main` as b665b26 (`git cherry`: equivalent). 305dc67 not merged |
| `fix/p7-safety` | 2 | 1c69154 wip(safety)…; e691027 fix(safety): withhold more secret shapes… | not merged under these ids; e691027 is in `main` as e1cb679 (equivalent). 1c69154 not merged |
| `fix/p7-agents` | 1 | 6983c6e fix(agents): the plan says Codex may run commands… | not merged under this id; in `main` as db91447 (equivalent) |
| `fix/p7-memory` | 1 | a0b0481 wip(memory)… | not merged |
| `fix/p7-orch` | 1 | 406cc81 wip(orch)… | not merged |
| `fix/p7-save` | 1 | bcc47c6 wip(save)… | not merged |
| `fix/p7-form-submit` | 0 | none (the branch points at 4b3efc8, `main`; a worktree `.claude/worktrees/p7-form-submit` uses it) | no commits of its own yet |
| `feat/p7-speech`, `feat/p7-files`, `feat/p7-agents`, `feat/p7-memory` | 0 | none | fully in `main` |

The `wip(…)` commits are dated 2026-11-08 13:44:26 and 13:47:39 MST; their subjects say the fix agent was stopped by a
usage limit "2026-11-07 ~09:00". Their findings and what they would
change are in `docs/PHASE7_AUDIT_FINDINGS.md`; the unreviewed parts remain unmerged.

## 7. After Phase 7: Phases 8 to 12

`docs/PROGRAM_PHASES_8_12.md` is the program plan (Ahmad, 2026-11-08: "finish the interfaces from phase 8 to phase 12
without keep asking me things"). Four slices were merged after PR 16, each by a pull request:

| PR | Branch | Merge commit | Merged (MST) | Slice |
|---|---|---|---|---|
| 17 | `feat/p9-perception` | 0c33ce4 | 2026-11-08 15:17:04 | Phase 9 slice 1: perception |
| 18 | `feat/p10-agent-pipelines` | 9176012 | 2026-11-08 15:39:55 | Phase 10 slice 1: coding-agent pipelines |
| 19 | `feat/p12-proactive` | 17d5996 | 2026-11-08 15:49:30 | Phase 12 slice 1: authorized schedules and download triggers |
| 20 | `feat/p8-bound-steps` | 4b3efc8 | 2026-11-08 16:24:44 | Phase 8 M8.1 part 1: typed action specs, child cancel tokens, fault harness |

Planned and not merged: Phase 8 M8.1 part 2, M8.2 to M8.5, and Phase 11. Details are in the program file, not here.

## 8. What this report does not show

- No live test, microphone test, Firefox Bridge pairing test or user test is recorded for any merge above. Pairing the
  Bridge, the browser trials with `--live`, microphone acceptance (`docs/PHASE7_MICROPHONE_ACCEPTANCE.md`) and one live
  agent job remain with Ahmad. See `docs/PHASE7_FINAL_REPORT.md`, "Status on 2026-11-08".
- Merge times for PRs 6 to 14 are 08:50 to 08:58 MST on 2026-11-07 (git first-parent times; `gh` gives the same
  moments in UTC).
- I did not run tests, mypy or ruff. Every result above is a record I read.
