# Next development cycle: Stage 0 baseline

**Written:** 2026-11-08 about 19:07 MST, from read-only sources. **Question answered:** what was the state when the
cycle started (16:45), and what changed by 19:05. **Not done here:** no test was run, no source file of the
repository was read from the main checkout, and nothing was started, stopped or signalled. Every figure below carries
its source. Where a fact came from the task statement and not from a file I opened, the text says so ("task note").

**Reading rules.** "Committed" means read with `git show <commit>:<path>`. "Record" means a file under
`state/backups/`. Times are MST from git (`%ad`), file modification times or the records. Test counts: pytest's
JUnit counts every subtest as a test case, so a JUnit total is passed cases plus subtests (4b3efc8: 1741 + 4997 =
6738, `docs/PHASE7_FINAL_REPORT.md`, "Status on 2026-11-08").

## 0. The two clocks

| Moment | `main` | Voice OS | Source |
|---|---|---|---|
| 16:45 start of the cycle | `4b3efc8` = `origin/main` (merge of pull request 20, 16:24:44) | pid 1045127 running from `main` | `state/backups/program/state-20261108T164547.txt` (branch list, `git log -15`); `checkpoint-2026-11-08T1646.md` line "main = origin/main = 4b3efc8; Voice OS pid 1045127 running from main" |
| 19:05 and after | `b6d6c64` = `origin/main` (merge of pull request 21, 17:12:31) | pid 1045127, started 16:24:46, still running at 19:07 (`ps -o etime` 02:43:07) | `git branch -vv`; `git log -1 b6d6c64`; `gh pr view 21` (`mergedAt 2026-11-09T00:12:31Z` = 17:12:31 MST, merged by `ahmaddroobi99`) |

`b6d6c64` changes only documents: `git diff --stat 4b3efc8 b6d6c64 -- src tests scripts` prints nothing;
`git diff --stat 4b3efc8 b6d6c64` ends "8 files changed, 2955 insertions(+), 4 deletions(-)". So the code of `main` is
still `4b3efc8`'s, and the running Voice OS (started 16:24:46, after the 16:24:44 merge) runs that code.

What changed between 16:45 and 19:05 (all from git, `gh`, `ps`):

| Time | Change | Source |
|---|---|---|
| 16:44:37 (just before the capture) | `ad661c1` on `feat/p8-contract`: a stored spec's digest covers time limit, retries, idempotence and expected outcome | `git log feat/p8-contract ^4b3efc8` |
| 16:54:52 | `9d27efa` on `docs/p7-acceptance`: the Phase 7 acceptance documents | `git log` |
| 16:57:59 | pull request 21 created | `gh pr view 21` (`createdAt`) |
| 16:57:17 and 16:59:04 | `81ce497`, `16ed202` on `docs/next-cycle`: the 20-hour plan, progress log, resume procedure | `git log docs/next-cycle ^4b3efc8` |
| 16:58:54 | `08d7a15` on local `integrate/aios-20h`: merge of `docs/p7-acceptance` (2 commits ahead of `4b3efc8`) | `git log integrate/aios-20h ^4b3efc8` |
| 17:12:31 | Ahmad merged pull request 21 on GitHub: `b6d6c64` | `gh pr view 21` |
| about 17:25 | usage limit stopped this session's agents (task note; the form-submit WIP commit message says "at about 17:25") | `git show 5f40d6f` |
| 17:41 | OpenAI Codex started in the main checkout (task note; process `codex-code-mode-host` pid 1099629 has start time 17:41:08, elapsed 01:26:15 at 19:07) | `ps` |
| 18:23:46 and 18:25:30 | `679b436`, `dc5b83a` on `feat/p8-contract` (Codex, task note) | `git log` |
| 18:10 to 18:26 | Codex's logs in `state/backups/program/p8-contract-resume/` (file times) | `ls -l` |
| 19:01:53 | `5f40d6f` on `fix/p7-form-submit`: a WIP commit (the message says the work was stopped at about 17:25) | `git log` |

## 1. Features implemented, by phase, with the merge commit

"Implemented" and "automatically tested" are not "live tested" or "user accepted". For Phase 7 the acceptance matrix
says: Live tested, none; User accepted, none (`docs/PHASE7_ACCEPTANCE_MATRIX.md`, status words;
`docs/PHASE7_FINAL_REPORT.md`, "Where each status stands"). I found no record that any later phase was live tested.

| Phase | What is in `main` | Merge commit (first-parent history of `main`) | Source |
|---|---|---|---|
| Before Phase 6 (first commit `637e2a7`, 2026-10-28) | Prototype and milestones M0 to M5; Phase 4 and 4.5 records; Phase 5 click-safety branch recorded; voice-to-action integration; fixes of 2026-11-03; reasoning layer (choose in apps, folders by meaning, dictation, results by meaning, terminal agents) | `1551e98` (10-31, Phase 5 click safety recorded), `7fcda9c` (11-03 13:11, integrate/voice-to-action), `834054e` (11-03 20:17), `542dd22` (11-03 20:45); GitHub pull requests 1 to 5 (10-31 to 11-01) | `git log --first-parent main`; `gh pr list` |
| 6 | Goals understood, planned and carried out across applications | `e8fc9a3` (11-03 22:08), pushed 2026-11-06 22:26 | `git log --first-parent`; `docs/PHASE7_FINAL_REPORT.md`; `docs/TESTLOG.md` |
| 7 | Firefox Bridge (add-on 0.2.0, protocol v2), verified web picks (`pageverify.py`), semantic targets, persistent context (`contextstore.py`, `remember.py`), preview before approval, reversible file operations (`fileplan.py`, `filejournal.py`, `fileops.py`), cross-application goals (`recipes.py`), read-only Claude Code / Codex jobs (`agentjobs.py`), measurement tools | Pull requests 7 (`43e3617`, 11-07 08:50) and 6 (`b190ffe`, 08:50); fixes by pull requests 8 to 14 (`7366704`, `3a7532f`, `c3df00b`, `20518f4`, `9a48a19`, `de94a98`, `9fa7dc8`, 08:52 to 08:58); repair of a broken GitHub merge by pull request 15 (`a4bf428`, 11-08 13:45); closure (REQ-P7-001 to 005 and three reviewed fixes) by pull request 16 (`e1b9358`, 11-08 14:45); acceptance documents by pull request 21 (`b6d6c64`, 17:12) | `docs/PHASE7_FINAL_REPORT.md` section 1 and "Status on 2026-11-08"; `git log --first-parent` |
| 8, M8.1 part 1 | `ActionSpec` per plan step, run without re-parsing; child cancel tokens; fault harness (`tests/faults.py`); schedules checked through `Runtime.spec_for` and moved to `actorschedules.py`; size budget test (`ptt.py` 1987, `autopilot.py` 1159 lines) | Pull request 20, `4b4bdf8`..`02301a7`, merge `4b3efc8` (11-08 16:24) | `state/backups/program/p8-bound-steps-1.md`; `docs/TESTLOG.md` entry "2026-11-08 16:16 MST" |
| 9, slice 1 | Perception: `UIElement` fused from Bridge, accessibility and OCR; "where is the <label> button"; shared visual verification (`visualcheck.py`); a window gone after a click is "unconfirmed" | Pull request 17, merge `0c33ce4` (11-08 15:17) | `state/backups/program/p9-perception.md` |
| 10, slice 1 | Coding-agent pipelines (`agentpipes.py`): one approval for the whole pipeline, board, compare, cancel, restart-safe, read-only jobs only | Pull request 18, merge `9176012` (15:39) | `state/backups/program/p10-agent-pipelines.md` |
| 12, slice 1 | In-app schedules and a download trigger (`schedules.py`): tier 2 and above asks again when it fires; missed runs reported, not replayed | Pull request 19, merge `17d5996` (15:49) | `state/backups/program/p12-proactive.md` |
| 11, 8 (M8.2 to M8.5) | Not started: "planned" | none | `docs/PROGRAM_PHASES_8_12.md` table |

## 2. Features under development

Two agents work on the same repository at once. **How the work is split between them is Ahmad's to set.** Nothing in
the repository assigns it: the overlap below is a fact, not a decision.

### 2a. This session (Claude), branches and commits

| Item | Branch / worktree | Commits | State | Source |
|---|---|---|---|---|
| P8-01 M8.1 part 2 (capability contract, digest fields, target binding) | `feat/p8-contract`, `.claude/worktrees/p8-contract` | `ad661c1` (16:44:37, mine, signed Claude Opus 5.5) | The slice notes record only item (b) committed; items (a) and (c) were uncommitted in the worktree when the limit stopped the agent | `state/backups/program/p8-contract.md`; `git log` |
| SEC-05 form submit evidence (REQ-P7-002) | `fix/p7-form-submit`, `.claude/worktrees/p7-form-submit` | `5f40d6f` (WIP, 19:01:53): "Not reviewed and not complete ... never merge as is" | Fail-before on a `4b3efc8` export: 15 failed, 39 passed (the new tests fail as intended). No pass-after record | `state/backups/program/p7-form-submit.md`; `git show 5f40d6f` |
| Phase 7 acceptance documents | `docs/p7-acceptance` | `9d27efa` | Merged by Ahmad as pull request 21 | `gh pr view 21` |
| 20-hour plan, progress, resume | `docs/next-cycle`, `.claude/worktrees/next-cycle` | `81ce497`, `16ed202`; this document is uncommitted | Plan names workflows `wf_eb407060-428` (P8-01), `wf_ee46a97b-712` (SEC-05), `wf_0af773d3-e2e` (SEC-01), `wf_cd6d41bc-aef` (SEC-02) | `docs/AUTONOMOUS_20H_PLAN.md`, `_PROGRESS.md` |
| Local integration | `integrate/aios-20h`, `.claude/worktrees/integrate-20h` | `08d7a15` (merge of the Phase 7 documents; now also in `main` through `b6d6c64`) | Nothing else integrated yet | `git rev-list --count 4b3efc8..integrate/aios-20h` = 2 |
| SEC-01 re-verification, SEC-02 sweep, PERF-01 | records only | none in git | SEC-01 done (45 verdicts, section 3); SEC-02 has no record yet: `state/backups/program/security/` holds 0 files at 19:07 | `ls` |

### 2b. Codex (OpenAI), started by Ahmad at 17:41

Branch `feat/p8-contract` (same branch, same worktree as my `ad661c1`):

| Commit | Time | Content (from `git show --stat`) |
|---|---|---|
| `679b436` | 18:23:46 | "feat(runtime): bind approvals to canonical action contracts": touches `registry.py`, `runtime.py`, `contracts.py`, `targets.py` (new, 219 lines), `forms.py`, `fileops.py`, `procctl.py`, `keyactions.py`, `docs/CAPABILITIES.md` and about 40 more files. `git diff --shortstat 4b3efc8 feat/p8-contract`: 74 files changed, 4142 insertions, 724 deletions |
| `dc5b83a` | 18:25:30 | "docs(phase8): record M8.1 evidence and acceptance gate": `docs/PHASE8_M8_1_ACCEPTANCE.md`, `PHASE8_M8_1_PROGRESS.md`, `STATUS.md`, `TESTLOG.md`, `DECISIONS.md`, `README.md` |

Main checkout, uncommitted (`git status --short`, 14 files, modified; I listed them and did not read their contents):
`docs/DECISIONS.md`, `docs/STATUS.md`, `docs/TESTLOG.md`, `src/voice_os/contextstore.py`, `contracts.py`,
`folderpick.py`, `packs.py`, `registry.py`, `remember.py`, `runtime.py`, `tests/test_contextstore.py`,
`tests/test_contracts.py`, `tests/test_m2.py`, `tests/test_remember.py`. `git diff --stat`: 801 insertions, 107
deletions. Task note: this is Phase 8 context and project memory work.

**Overlap, as a fact.** Of those 14 files, 11 are also changed between `4b3efc8` and `feat/p8-contract`
(`DECISIONS.md`, `STATUS.md`, `TESTLOG.md`, `contracts.py`, `folderpick.py`, `packs.py`, `registry.py`,
`remember.py`, `runtime.py`, `tests/test_contracts.py`, `tests/test_m2.py`; computed from `git diff --name-only`).
Codex's own progress note says the same: "main, which acquired overlapping uncommitted observed-context work ...
Reconcile that work before merging" (`dc5b83a:docs/PHASE8_M8_1_PROGRESS.md`; also in the PR body draft
`state/backups/program/p8-contract-resume/pr-body.md`). The three files that do not overlap are `contextstore.py`,
`tests/test_contextstore.py` and `tests/test_remember.py`.

Also noted: the `ad661c1` digest change and Codex's `679b436` are on one branch; I did not compare what `679b436`
kept of the three-part design in `p8-contract.md`.

## 3. Outstanding security findings

### 3a. The 45 older Phase 7 findings, re-verified

Source: `state/backups/2026-11-06-phase7/reverify/` (57 `.json` files: `open-findings.json` listing 45; 45 verdict files
`<area>--<name>.json`, each with `verdict` and `severity`; 11 `*.skeptic.json`; plus 45 `*.test.py` reproduction scripts). Counted with a
script over `verdict` and `severity`.

| Verdict | S0 | S1 | S2 | S3 | Total |
|---|---:|---:|---:|---:|---:|
| confirmed | 0 | 0 | 11 | 25 | **36** |
| fixed-already | 0 | 0 | 1 | 8 | **9** |
| total | 0 | 0 | 12 | 33 | 45 |

`open-findings.json` before the re-verification: 42 `open`, 3 `partially-fixed` (all 45 have severity null there).
Confirmed by area: bridge 12, memory 12, safety 5, orchestration 3, tests 2, critic 1, desktop 1 (= 36). Fixed already:
agents 3, orchestration 2, safety 2, bridge 1, tests 1 (= 9).

**The 11 confirmed S2, with the skeptic's answer** (all 11 skeptic files say `upheld: true`; the third column is the
skeptic file's own `severity` field):

| Finding | Skeptic upheld | Skeptic severity |
|---|---|---|
| bridge/covered-controls-reported | yes | S2 |
| bridge/ddg-result-filter-drops-results | yes | S2 |
| memory/failed-write-not-retried-forget-claims-success | yes | S2 |
| memory/stale-memory-to-planner | yes | S2 |
| safety/organize-topic-substring-match | yes | S2 |
| bridge/centre-outside-viewport | yes | S3 |
| memory/damaged-row-stops-window-start | yes | S3 |
| memory/report-summaries-outlive-retention | yes | S3 |
| memory/sanitizer-blocklist-gaps | yes | S3 |
| safety/save-summary-approval-not-bound-to-content | yes | S3 |
| tests/T3 | yes | S3 |

So 5 of the 11 stay S2 after the skeptic and 6 are rated S3 by it. The one fixed S2 is
`safety/click-labels-miss-git-and-publish-words`. Each of the 45 findings has a `.test.py` script (a reproduction, not a fix); the evidence is in each JSON's `evidence` field.

Before this, the full audit had 173 findings (`docs/PHASE7_AUDIT_FINDINGS.md`, committed at `b6d6c64`).

### 3b. The security sweep of this cycle

Task note: the first round of the sweep (SEC-02) found 70 candidates: 1 S0, 19 S1, 33 S2, 17 S3 (sum 70), not
verified or deduplicated. I did not find those records: `state/backups/program/security/` has 0 files at 19:07. They
are not counted as findings here. Results are to go to `docs/SECURITY_REMEDIATION_REPORT.md`, which does not exist
yet (DOC-02, "waiting", in `docs/AUTONOMOUS_20H_PLAN.md`).

### 3c. Ten security classes, committed review at `4b3efc8`

`docs/PHASE7_SECURITY_REVIEW.md` (read by name, not by running tests): 2 closed (unsafe shell execution; application
termination side effects, "closed (automatic)"), 8 partly closed (approval bypasses; prompt injection; browser-origin
trust; stale target references; secrets in logs; unverified completion; duplicate non-idempotent operations;
permission escalation through coding agents), 0 open. Main items it lists:
- spoken approval: "approved" and, in noise, "do not approve" heard as "approve" in synthetic speech (plan item SEC-07);
- `forms.py` `confirm_submit` says "Submitted" on a bare click (SEC-05; WIP `5f40d6f`);
- target not bound to the approval (audit `approval-target-not-bound`, REQ-P7-003; addressed by `feat/p8-contract`, not in `main`);
- the Bridge was never paired live; any `moz-extension://` origin with the token is accepted; private windows not excluded.

## 4. Failing or incomplete tests

**Records of the latest full runs** (`state/backups/program/junit-*.xml`, counted with a script over `<testsuite>`;
file times are modification times; "belongs to" is the commit named in the file, checked with `git log`):

| File | Tests (incl. subtests) | Failures | Errors | Skipped | Time | Belongs to | File time |
|---|---:|---:|---:|---:|---:|---|---|
| `junit-p9-f639074.xml` | 6562 | 0 | 0 | 0 | 163.6 s | `f639074` on `feat/p9-perception` (15:13:16; that branch's head `235d085` is 15:16:44) | 15:16 |
| `junit-p10-ebde932.xml` | 6610 | 0 | 0 | 0 | 174.6 s | `ebde932`, head of `feat/p10-agent-pipelines` (15:33:48) | 15:37 |
| `junit-p12-fea4cc9.xml` | 6674 | **1** | 0 | 0 | 175.1 s | `fea4cc9` on `feat/p12-proactive` (15:40:46) | 15:44 |
| `junit-p12-bcdcc71.xml` | 6674 | 0 | 0 | 0 | 175.6 s | `bcdcc71`, head of `feat/p12-proactive` (15:45:58) | 15:48 |
| `junit-p8a-d930e55.xml` | 6735 | **6** | 0 | 0 | 180.6 s | `d930e55` on `feat/p8-bound-steps` (15:50:16) | 15:53 |
| `junit-p8a-02301a7.xml` | 6738 | 0 | 0 | 0 | 180.8 s | `02301a7`, second parent of `4b3efc8` (16:21:11); `git diff --stat 02301a7 4b3efc8` prints nothing, so the same files | 16:24 |

The seven failing tests (1 + 6) in those two files, from the XML: `fea4cc9`: `tests.test_agentjobs.CancelTests.test_quitting_voice_os_ends_running_jobs_before_it_exits`
(`SimpleNamespace` has no `_schedule_stop`), fixed by `bcdcc71`. `d930e55`: five `tests.test_schedules` tests
(`'Actor' object has no attribute '_check_step'`) and `tests.test_size_budget` (`ptt.py` has 2195 lines, budget 1987),
fixed by `cc79973` and `4b4bdf8` (`docs/TESTLOG.md`, entry "2026-11-08 16:16 MST").

**Result: for `main`'s code (`4b3efc8`, equal to `b6d6c64`) the last full-suite record has no failing test.** That
run is `junit-p8a-02301a7.xml`. `docs/TESTLOG.md` at `b6d6c64` has no entry for it (`docs/PHASE7_FINAL_REPORT.md`:
"`docs/TESTLOG.md` has no entry that describes this run"). The last full run described in the TESTLOG for the
closure is `87cc695`: 1611 passed, 4880 subtests, 0 failed, `mypy --strict src` no issues (111 files), ruff clean.
No full run exists for `b6d6c64` as a commit (documents only), nor for `integrate/aios-20h`.

**`feat/p8-contract` at `679b436` (Codex):** `state/backups/program/p8-contract-resume/full-4.log`:
`1840 passed, 1 warning, 5549 subtests passed in 184.40s`; `full-4.xml` and `full-4-categories.md`: 7389 tests incl.
subtests, 0 failures, 104 files; `mypy-final.log`: "no issues found in 118 source files"; `ruff-final.log`: "All
checks passed!"; `catalog-check.log`: "docs/CAPABILITIES.md is up to date". Earlier runs of that work in the same
folder failed: `full-2.log` "72 failed, 1754 passed", `full-3.log` "8 failed, 1835 passed, 5546 subtests". Codex's
note says the original reviewer gave no second verdict and calls this "an automated implementation gate, not complete
M8.1 acceptance" (`dc5b83a:docs/PHASE8_M8_1_PROGRESS.md`).

**Codex's uncommitted work in the main checkout** (task note): targeted runs only, no mypy run. I did not open its
`docs/TESTLOG.md` to confirm.

**Incomplete:**
- `fix/p7-form-submit` has red tests written first (15 failed on `4b3efc8`) and WIP code; no green record.
- All live and microphone checks: `MANUAL-PENDING` (section 8).
- Codex lists six independent-review findings for M8.1 that "remain WIP" until the coordinator's final run
  (`dc5b83a:docs/PHASE8_M8_1_PROGRESS.md`, ledger), and then says the final suite covers them. Both statements are in
  that file.
- I ran no test for this document.

## 5. Missing integration points

From the slice notes, the roadmap and the committed review:

1. **M8.1 part 2 is on a branch, not in `main`.** `feat/p8-contract` is 3 commits ahead of `main`'s `4b3efc8` (and
   `git branch -vv` says "ahead 3, behind 2" against `origin/main`). Roadmap exit criteria 2, 3 and 5 (all capabilities
   state `idempotent`, `verify_level`, `method`, `expects`, `target_kind`; one fault-harness test per target kind) are
   the content of that branch (`docs/PHASE8_ROADMAP.md` section 4). It overlaps the main checkout's uncommitted files (section 2b).
2. **Actor-only phrases still run by words** (dictation, follow-ups, fix job, compose, clock, reminders): no capability
   yet, spec `None`; site follow-ups re-resolve at run time (`p8-bound-steps-1.md`, "Pending").
3. **Target identity is not in the approval digest on `main`** (task 5 of the roadmap): `p8-bound-steps-1.md`; the
   security review class 5 says `click_control` and `run_tests`/`run_command` resolve their target at run time.
4. **Perception (Phase 9):** sub-window (element box) region signatures not built; no click-selection use of freshness
   yet (`p9-perception.md`; plan P9-02 "waiting").
5. **Agent pipelines (Phase 10):** read-only jobs only; no live job; repository-by-name routing is plan item P10-02 (`p10-agent-pipelines.md`, plan).
6. **Schedules (Phase 12):** a schedule inside a multi-step sentence, "half past" / "quarter to", editing a schedule,
   a recurring download trigger, and a live window check are listed as pending (`p12-proactive.md`).
7. **Phase 8 beyond M8.1:** tasks 3, 4, 6, 7, 8, 9 (budgets), 10 to 15 have no code; M8.2 to M8.5 are "planned"
   (`docs/PROGRAM_PHASES_8_12.md`); Phase 11 "planned". The spoken stop channel waits for M8.3 (a spoken "stop" is not
   heard while a command runs: `docs/STATUS.md` pending item 2, MIC-06).
8. **Bridge:** never paired; authentication of the listener to the add-on is plan item P8-03 (security review class 4).
9. **Form submit evidence:** `forms.py` `confirm_submit` (WIP `5f40d6f`).
10. **Stale Phase 7 WIP branches.** Local `fix/p7-bridge` (305dc67), `fix/p7-memory` (a0b0481), `fix/p7-orch`
    (406cc81), `fix/p7-safety` (1c69154), `fix/p7-save` (bcc47c6) carry commits "wip ... not reviewed, do not merge as
    is" and are ahead of `main` (2, 1, 1, 2, 1 commits: `git rev-list --count b6d6c64..<branch>`); so are `fix/p7-agents`
    (1), `fix/p7-cancel` (2), `fix/p7-keys` (5), `fix/p7-send` (3). Same-named branches were merged by pull requests 7
    to 14 earlier; the local tips are different commits from what was merged. Whether their content is covered
    by `main` was not checked here.

## 6. Performance

Measured 2026-11-08 16:49:44 MST on `4b3efc8` (exported tree, five fresh processes per figure, medians) under the
pytest lock. Records: `state/backups/program/perf-baseline-4b3efc8.json` and `perf-baseline-4b3efc8-conditions.txt`;
CPU time from `/usr/bin/time -v` in `.../scratchpad/sweep/time.txt` (I re-read it: user 4.83 s, system 0.41 s, 99% of
one CPU, 5.28 s wall, max RSS 47368 KB). The probe's JSON (read again): `import_s` 0.274, `actor_ms` 1.0,
`plan_median_us` 355.4, `plan_p95_us` 518.5, `plan_max_us` 1443.6, `rss_mib` 39.5, `phrases` 748.

| Metric | `e8fc9a3` (`perf-baseline-main.json`) | Phase 7 final | **`4b3efc8` now** | Change vs Phase 7 |
|---|---:|---:|---:|---:|
| Import of `voice_os.panel` (s) | 0.208 | 0.224 | **0.274** | +0.050 (+22%) |
| Actor setup (ms) | 0.4 | 0.8 | **1.0** | +0.2 |
| Planning median (us) | 272.6 | 287.1 | **355.4** | +24% |
| Planning p95 (us) | 406.2 | 442.5 | **518.5** | +17% |
| Planning max (us) | 1209.4 | 1371.3 | **1443.6** | +5% |
| Memory after setup and planning (MiB) | 36.7 | 38.7 | **39.5** | +0.8 |
| Golden phrases planned | 678 | 706 | 748 | +42 |

(Figures for `e8fc9a3` and Phase 7: `docs/PHASE7_FINAL_REPORT.md` section 5. Percentages recomputed by me.)

**Conditions.** At 16:49:44 the load average was 3.30 (Firefox web content 21.8% CPU, firefox 19.4%); the machine was
not idle. The phrase sets differ (678, 706, 748) and earlier loads were not recorded in the JSON files, so the 22 to
32% rise in import and planning time cannot be separated from machine load. Only one set of five per figure was taken.
CPU of the probe is the probe's cost, not a running Voice OS's. At 19:07 the running Voice OS (pid 1045127) showed
RSS 24944 KB in `ps -o rss`; the report's earlier figure for a running window was 222 MiB after 40 minutes (pid 3218,
`docs/PHASE7_FINAL_REPORT.md` section 5). These two are different processes and times; I did not investigate the gap.

**Voice-command latency, recorded and not re-run on `4b3efc8`:** decode median 0.178 s (Piper to Vosk small model,
after `09f54c4`, `PHASE7_FINAL_REPORT.md` section 4b). Under load the Phase 7 harness recorded 0.603 s median / 0.897 s
p95 / 1.732 s max over 1452 decodes and 0.555 s / 1.27 s / 3.1 s over 1100 decodes (task note, citing
`voice-conditions-report.md:312` and `:528`; I did not reopen that report). So decode time depends on host load.
**Browser navigation:** recorded Phase 6 live pick-by-meaning median 14.4 s (6 runs); Phase 7 live: not measured;
simulated decision logic median 0.006 s, p95 0.306 s. **Task recovery:** no timing exists. Other recorded Phase 7
figures: context write-through 5.85 ms median (6.86 ms p95), Stop to agent job gone 31.8 ms median (427 ms if the
agent ignores SIGTERM). `p10-agent-pipelines.md`: cancel a pipeline median 33.9 ms, Stop 21.4 ms (8 trials, fakes).

**Bottlenecks.** No record shows one; no profile was taken. The only observed change is the rise above, not attributed
to any cause.

## 7. Unfinished agent jobs and stale worktrees

**Jobs named at the checkpoint (16:46)** (`checkpoint-2026-11-08T1646.md`, "Running at this time"):
- `wf_eb407060-428`, p8-contract (M8.1 part 2): stopped by the usage limit; the branch now has Codex's `679b436` and `dc5b83a`.
- `wf_05152d6a-8e9`, Phase 7 acceptance docs: finished; `9d27efa`, merged as pull request 21.
- `wf_ee46a97b-712`, p7-form-submit: stopped; WIP commit `5f40d6f`; worktree clean for tracked files.
- `wf_0af773d3-e2e`, re-verification of the 45 findings: 45 verdict files exist (section 3a). Whether the workflow ended
  cleanly I did not check.
- `wf_cd6d41bc-aef`, security sweep and baseline: the performance baseline was saved (section 6); no sweep record is in
  `state/backups/program/security/` (0 files).

Processes at 19:07 (`ps`, read only): Voice OS pid 1045127; Codex `codex-code-mode-host` pid 1099629 (started 17:41:08);
the VS Code extension hosts `codex` pid 9454 and `claude` pid 11793 (both since 2026-11-06). I did not look for workflow
processes by name beyond this list.

**Worktrees and branches.** `git worktree list` at 16:45 and at 19:05 differ by `integrate-20h` and `next-cycle`;
local branches: 60 at the checkpoint, 62 at 19:07 (`git branch | wc -l`); 46 directories under
`.claude/worktrees/`, plus 2 under `state/worktrees/` (`codex-click-safety`, `codex-patch-safety`) and one prunable
scratch entry under `/tmp`. Tracked-file edits uncommitted at 19:07: `.claude/worktrees/fixes` (4 files),
`integrate` (3), `release` (4). The checkpoint snapshotted five worktrees' uncommitted work as
`refs/checkpoints/2026-11-08T1646/{fixes,integrate,release,codex-click-safety,p7-docs}` = `f6e8460`, `c5a2add`,
`4b8e86d`, `39e073c`, `53b75fe`; 67 refs exist under `refs/checkpoints` now (60 heads plus the five snapshots plus
two I did not identify). The `p7-docs` snapshot is now committed work (`9d27efa`). **None of these was deleted or reset.**

Old branches not merged and not covered here: the `pack/*`, `integ/*`, `feat/*-2026-11-01`, `worktree-*` branches
(git list in `state-20261108T164547.txt`). Their value was not reviewed.

## 8. Pending human acceptance (nothing is passed)

From `docs/STATUS.md` ("Pending for Ahmad"), `docs/PHASE7_FINAL_REPORT.md` and `dc5b83a:docs/PHASE8_M8_1_ACCEPTANCE.md`:
1. Pair the Firefox Bridge (`./voice-os bridge on`, `./voice-os bridge pair`, load add-on 0.2.0), then P7-1 to P7-4 and
   `scripts/browser_trials.py --live --yes-drive-my-desktop` (20 live browser trials). Evidence on disk: in the main
   checkout, `state/browser-bridge.token` does not exist (`PHASE7_SECURITY_REVIEW.md`, header).
2. Microphone acceptance: `docs/PHASE7_MICROPHONE_ACCEPTANCE.md` (MIC-06 to MIC-12, Test I). The synthetic speech
   results are not microphone results.
3. One approved live coding-agent job (calls the agents' services; needs his word). `state/agentjobs/` does not exist
   in the main checkout (same review).
4. M8.1 part 2: six human checks (save to a replaced window; two Firefox tabs with one title; a form changed before
   approval; two projects with a same-named file; "go back" in VS Code; a multi-step plan with an actor-only step),
   status `MANUAL-PENDING` (`dc5b83a:docs/PHASE8_M8_1_ACCEPTANCE.md`).
5. The ten live tasks and UAT-01..10 (`docs/PHASE7_FINAL_ACCEPTANCE.md`), a restart of Voice OS from merged code.
6. Keep-until-he-says list: old worktrees, branches and 1.8 GB of test material under `state/` (`docs/STATUS.md`).

The acceptance matrix: "Live tested: no; User accepted: no" for every row.

## 9. Documentation inconsistencies I can show

Each is a statement about a committed file at `b6d6c64` unless noted.

1. **CLAUDE.md is two phases old.** It says "Phase 6 is merged into local `main` (e8fc9a3, not pushed). Phase 7 ... is
   in progress on `feat/phase7-bridge-memory`". Facts: `main` is `b6d6c64` = `origin/main`; Phase 6 was pushed
   2026-11-06 22:26 (`docs/TESTLOG.md`, `PHASE7_INTEGRATION_REPORT.md`); `feat/phase7-bridge-memory` is in `main`.
2. **`docs/STATUS.md` at `b6d6c64` is dated "Updated: 2026-11-08 14:45 MST"** and says "GitHub `main` a4bf428 ... until
   the closure PR merges", Voice OS "pid 901632", "`p9-perception` in progress; next: `p8-bound-steps`". Facts: `main`
   is `b6d6c64`; pull requests 16 to 21 are merged; Voice OS runs as pid 1045127 since 16:24:46; Phases 9, 10, 12 and
   M8.1 part 1 are merged.
3. **Uncommitted `docs/STATUS.md` in the main checkout** is dated 2026-11-09, a day ahead of the clock (19:07 on
   2026-11-08). Source: task note; I did not open the file. It is an uncommitted file; only Ahmad or Codex can say
   whether the date is intended.
4. **`docs/PHASE8_ROADMAP.md` section 4** ends "Phase 8 implementation, M8.1 included, is not authorized until Ahmad
   approves it", while `docs/DECISIONS.md` ("2026-11-08 ... Phase 8 approved") records Ahmad's "go" at 13:5x. And its exit
   criterion 2 says "All 136 capabilities"; `f639074` says "137 capabilities, 728 phrases" (catalog commit); the
   `feat/p8-contract` PR body says "All 142 registered capabilities and the separate installation capability".
   Different commits, so not necessarily a contradiction, but the count in the roadmap is out of date.
5. **`docs/CAPABILITIES.md` was stale on `main`** (two counts "102" and "136", duplicate rows):
   `p12-proactive.md`; `p9-perception.md` ("`capability_catalog.py --check` exits 1 on a4bf428"). `679b436`
   regenerates it (`catalog-check.log` "up to date" on that branch only).
6. **`docs/PHASE7_FINAL_REPORT.md`** section 4 says "1470 passed" for the final run, and its added section says 1741
   test cases, 4997 subtests; `docs/AUTONOMOUS_20H_PLAN.md` REG-01 says "1741 passed, 4997 subtests". Those are
   consistent only if "passed" means the TESTLOG convention; the JUnit file counts 6738. The report notes this itself.
7. **`docs/AUTONOMOUS_20H_PROGRESS.md` times.** The commit that holds it (`16ed202`) is dated 16:59:04, but its
   headings are "17:05" and "17:15" and it records the refusal of the merge "at 17:12" and says pull request 21 "is
   open for Ahmad". Pull request 21 was merged at 17:12:31 (`gh`). The plan's text "Pull request 21 ... is open on
   GitHub" is therefore out of date, and the entry times are later than the commit time, so they were written ahead
   of the clock or the commit date is not the writing date. I cannot tell which.
8. **`fix/p7-form-submit` `5f40d6f`** is dated 19:01:53 but its message says the work was stopped "at about 17:25".
   Both can be true (the commit was made later), the date is the commit time.
9. **`docs/PHASE8_M8_1_PROGRESS.md` (`dc5b83a`)** carries both "All six remain WIP pending ... this ledger does not mark
   them ... accepted" and, further down, "all six independent review findings are now covered by the final suite".
   The second paragraph is dated later in the same file; the first was not removed.

## 10. Next authorized milestone and blockers

**Next authorized milestone** (`docs/AUTONOMOUS_20H_PLAN.md` sections 3 and 4): P0 security first (SEC-01 done,
SEC-02 results awaited, SEC-05 form submit), with **P8-01, M8.1 part 2**, beside it, then the SEC-03 batches (S0 and
S1) before any feature slice; then Phase 8 in the roadmap's dependency order (P8-02 with P8-03, then P8-04, P8-05 and
P8-06, P11-01, P8-07). The plan's own next step: "land P8-01 and SEC-05 when their reviews approve; then the SEC-03
batches" (`docs/AUTONOMOUS_20H_PROGRESS.md`, 17:15 entry).

**Blockers:**
1. **Merging into `main`, pushing, restarting Voice OS from merged code.** The 20-hour directive allows protected
   operations only "for the exact operation"; this session's permission system refused the merge of pull request 21
   at 17:12 (task note; plan section 1). Pull request 21 was then merged by Ahmad on GitHub at 17:12:31. So integration
   continues on the local branch `integrate/aios-20h` (worktree `.claude/worktrees/integrate-20h`, 2 commits ahead of
   `4b3efc8`, tip `08d7a15`), and `main` is not moved by the agent. Note: local `main` is `b6d6c64`, and
   `integrate/aios-20h` does not yet contain `b6d6c64` itself (it merged the same documents as `08d7a15`); a merge of
   `main` into it will be needed.
2. **Two agents on overlapping files.** 11 of Codex's 14 uncommitted files are changed on `feat/p8-contract` too
   (section 2b). Neither can be merged without reconciling the other; the division is Ahmad's to set.
3. **Security sweep evidence:** 70 candidates (task note) with no record in the repository; S0 and S1 fixes wait for
   verified results.
4. **Live acceptance** (section 8): needs Ahmad, the microphone, a paired Firefox and his word for a live agent job.
5. **Review not final for M8.1 part 2:** no second verdict from the original reviewer (Codex's note).
6. **Resources:** at 19:07, `free -m` shows 7.4 GiB total, 1.1 GiB available, 527 MiB free; the plan's rule is no new
   workflow below 1 GiB available and none below 0.7 GiB (plan section 2). Load average 2.40.

## Sources read

`state/backups/program/state-20261108T164547.txt`, `checkpoint-2026-11-08T1646.md`, `p7-form-submit.md`,
`p8-bound-steps-1.md`, `p8-contract.md`, `p9-perception.md`, `p10-agent-pipelines.md`, `p12-proactive.md`,
`perf-baseline-4b3efc8.json`, `perf-baseline-4b3efc8-conditions.txt`, the six `junit-*.xml` files, the folder
`p8-contract-resume/` (logs, `pr-body.md`, `full-4-categories.md`); `state/backups/2026-11-06-phase7/reverify/*.json`;
committed at `b6d6c64`: `docs/STATUS.md`, `PROGRAM_PHASES_8_12.md`, `PHASE8_ROADMAP.md` (sections 3, 4),
`PHASE7_FINAL_REPORT.md`, `PHASE7_SECURITY_REVIEW.md`, `PHASE7_ACCEPTANCE_MATRIX.md`, `PHASE7_AUDIT_FINDINGS.md`
(first lines), `TESTLOG.md` (entries 2026-11-08), `DECISIONS.md` (entries 2026-11-08), `AGENTS.md` (sections 3, 6),
`CLAUDE.md`; committed at `dc5b83a`: `PHASE8_M8_1_PROGRESS.md`, `PHASE8_M8_1_ACCEPTANCE.md`; in the `next-cycle`
worktree: `docs/AUTONOMOUS_20H_PLAN.md`, `AUTONOMOUS_20H_PROGRESS.md`; `gh pr list` and `gh pr view 21` (read only); `git
log`, `git status --short`, `git diff --stat`, `git worktree list`, `git branch -vv`; `ps`, `free`, `uptime`. I did not
read any uncommitted file of the main checkout.
