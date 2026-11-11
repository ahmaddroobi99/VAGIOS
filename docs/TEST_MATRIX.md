# Test matrix

**Written:** 2026-11-08, for TST-01 of `docs/AUTONOMOUS_20H_PLAN.md`. **Tree described:** `main` at `b6d6c64`.
**Nothing here is a live result.** Every test on `main` runs on stand-ins (fake desktops, a Python stand-in for the
Bridge add-on, fake agent command lines, scripted models, temporary folders). No test drives the real desktop, a
browser, the microphone, Bridge pairing or a paid agent. Every live, hardware, microphone, pairing, agent-job and user
check is **pending (not run)**: they are P7-04 in the plan and Ahmad's to run.

## 1. Sources and how the counts were made

- **Case counts:** the latest full-suite JUnit record, `state/backups/program/junit-p8a-02301a7.xml` (taken at
  `02301a7`; `src/`, `tests/` and `scripts/` are identical there and at `b6d6c64`, checked with `git diff`): 1741 passed, 4997 subtests, 0 failed, 0 errors, 0 skipped, 180.770 s. Counted
  per test file with a short `python3 -I` script over the XML (the file name is the second part of `classname`).
  A count is **test cases** (unittest `subTest` runs are not in it; they are 4997 more in the run). A row's total is
  the sum of the **whole files** it names, though the classes listed are the ones that cover the validation.
  Files appear in several rows, so row totals must not be added together.
- **Which tests cover what:** names of files, classes and tests in an export of `b6d6c64`
  (`git archive`), read by `grep`; every file and class named below exists there and in the JUnit record.
- **Branch column:** `git diff --stat b6d6c64...feat/p8-contract -- tests/` (tip `dc5b83a`: 28 files, 1334
  insertions, 134 deletions; 83 added lines define a test: 67 in five new files, 16 in changed files). The branch has moved past `dc5b83a`: its tip is now `1643bfc`, one more commit that adds
  `tests/test_form_fill_target.py` (188 lines), and these counts are as of `dc5b83a`. These tests are
  **not yet in `main`**. They are counted as test functions in the branch source, not as JUnit cases: a parametrized
  function runs more than once, and no JUnit record of the branch was used.
- **Coverage mode:** every row is simulated. There is no live test. A column says what kind of stand-in.
- **Plan tasks:** "task N" is `docs/PHASE8_ROADMAP.md` task N; P8-nn, SEC-nn, P10-nn and the others are the IDs of
  `docs/AUTONOMOUS_20H_PLAN.md`. A gap marked "no task yet" has no row in either document.
- **Not counted:** Codex's uncommitted edits in the main checkout (`contextstore.py`, `remember.py`, `folderpick.py`,
  `runtime.py`, `contracts.py`, `registry.py`, `packs.py` and their tests) and the `fix/p7-form-submit` branch (a wip
  commit based on `4b3efc8`, listed only where it fills a gap).

## 2. The ten categories against the seven of `scripts/test_report.py`

`scripts/test_report.py` puts every test file into exactly one of seven categories (unit, integration, speech,
browser, memory, safety, agents). Its latest result on the same JUnit record:

| Category | Files | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|---:|
| unit | 39 | 610 | 0 | 0 | 0 |
| integration | 9 | 155 | 0 | 0 | 0 |
| speech | 9 | 206 | 0 | 0 | 0 |
| browser | 12 | 198 | 0 | 0 | 0 |
| memory | 3 | 43 | 0 | 0 | 0 |
| safety | 20 | 360 | 0 | 0 | 0 |
| agents | 7 | 169 | 0 | 0 | 0 |
| all | 99 | 1741 | 0 | 0 | 0 |

How Ahmad's categories map (the files named in section 3, counted once per category; "other" files are in the report's
category shown):

| Ahmad's category | Matches report category | Files named in section 3, by report category (cases) | Where they differ |
|---|---|---|---|
| Voice | speech | unit 6 files (178), safety 5 files (130), speech 5 files (102), integration 3 files (72) | Closest to `speech`, which also holds `dictation`, `readiness`, `m1` and `m4`; the interruption tests are in `safety` and `integration`. |
| Browser | browser | browser 12 files (198), unit 5 files (161), speech 1 file (47), memory 1 file (24), safety 1 file (6) | Same as `browser`; but `dictation` (Firefox fields) is in `speech` and `context` and `extract` are in `unit`. |
| Desktop | none | unit 10 files (200), safety 6 files (156), integration 2 files (40), speech 1 file (21), browser 1 file (19) | No report category. Windows, accessibility and perception are `unit`; key actions and target binding are `safety`. |
| Memory | memory | integration 2 files (68), agents 1 file (43), memory 3 files (43), safety 2 files (23) | Same as `memory` (3 files: `contextstore`, `recall`, `remember`); `private_state` is in `safety`. |
| Files | none | safety 11 files (178), agents 2 files (27), unit 2 files (26), integration 1 file (12) | No report category. `fileops`, `organize`, `patches`, `revision` are `safety`; `makefiles`, `homefiles` are `unit`; `fileagent` is `integration`. |
| Agents | agents | agents 4 files (90), speech 1 file (47), safety 2 files (28), browser 1 file (26), unit 1 file (26) | Same as `agents`, but `agents` also holds `autonomy` (cloud models, autopilot) and `codehelp`; cancellation of agents is also in `safety`. |
| Security | safety (partly) | safety 13 files (250), agents 5 files (145), unit 4 files (98), browser 2 files (52), speech 2 files (42), memory 2 files (39) | Close to `safety`, which also holds files, process control and key actions; redaction and isolation tests are spread over `unit`, `agents`, `memory`. |
| Autonomy | none | integration 5 files (100), agents 2 files (78), unit 2 files (23), safety 1 file (22) | No report category. Spread over `unit` (`taskplan`), `integration` (`scenario`, `phase7_flow`, `action_specs`, `engine`), `agents` (`autonomy`). |
| Reliability | none | safety 6 files (119), integration 3 files (91), agents 2 files (66), memory 1 file (24), unit 2 files (22) | No report category. `integration` holds `reliability` and `faults` is `safety`. |
| Performance | none | unit 2 files (10), integration 1 file (4) | No report category; only `memwatch` (`unit`), `reliability` (`integration`) and `size_budget` (`unit`). |

Differences in short:
- The report's categories are partly **kinds of test** (unit, integration) and partly **subsystems** (speech, browser,
  memory, agents), plus **safety**, which is a property. Ahmad's ten are all subsystems or properties. A test file is
  in one report category, but covers several of his: `test_cross_safety` is Security, Desktop and Voice (stop).
- Desktop, Files, Autonomy, Reliability and Performance have **no report category**. Their numbers come only from the
  file lists in section 3. Adding a mapping to `scripts/test_report.py` is a change to that script (TST-01 lists it).
- On `feat/p8-contract`, `scripts/test_report.py` is changed by one line: the five new test files go into `safety`.
  Without that line the script exits with "test files in no category".
- The report counts a file once; this matrix counts a file in every row it serves.

## 3. The matrix

### Voice

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Command parsing | `test_parse_golden` (1): GoldenParseTests; `test_voice_regression` (10): GrammarTests, VocabularyTests, SpokenNameTests, SentenceSlipTests, DictationReadingTests, Phase7SlipTests; `test_voice_os` (22): ParseTests, EngineTests; `test_keyactions` (88): ParseTests; `test_controls` (36): ParseTests; `test_fuzzy` (28): SoundTests, SuggestTests, DecideTests, ActorTests; `test_planning` (11): ParseTests, BuildTests; `test_hints` (48): PhraseTests | 244 | Simulated: text only, no audio (phrases as text; the Vosk vocabulary test ran, 0 skipped). Parse-golden fixture records 748 phrases (the count `scripts/perf_probe.py` used). | None. (`test_controls` changed by 9 lines, stand-in desktop methods only.) | Recognition of real speech: only the synthetic harness `scripts/voice_conditions.py` (a script; `test_voice_conditions` tests its scoring, not Voice OS) and the microphone checks MIC-06..12, pending (not run), P7-04 (Ahmad). A negated or misheard approval word ("do not approve" heard as "approve"): SEC-07 (P0), no test yet. Negation guards in whole-plan validation: roadmap task 3 (P8-02). "parse runs once per phrase": exit criterion 1 of M8.1, covered in part by `test_action_specs`. |
| Wake word | `test_handsfree` (23): AddressTests, GateTests, LoopTests, DefaultTests, LampTests, SegmentTests, AwarenessTests; `test_voice_conditions` (40): WakeTests; `test_voice_os` (22): EngineTests; `test_aios` (12): NameTests | 97 | Simulated: text only, no audio; the wake table of the harness is counted on synthetic audio, not a microphone. | None. | False and missed wakes with a real microphone and room: pending (not run), P7-04 MIC-06..12 (Ahmad). The harness wake metric is to be relabelled and the wake sets rerun: P7-03. No threshold test fixes an acceptable false-wake rate: no task yet. |
| Interruption (stop, cancel, pause while Voice OS works or speaks) | `test_cancel_safety` (8); `test_step_tokens` (9); `test_reliability` (4): StopTests; `test_handsfree` (23): GateTests; `test_orchestrator` (20): PauseTests; `test_task_approvals` (22): CancelTaskTests, PauseInRoundTests; `test_engine` (48): PauseAndStateTests; `test_cross_safety` (3): CancellationAcrossApprovalAndWindowChange; `test_clicks` (49): ClickTests | 186 | Simulated: stop is a call on the cancel token or a typed command; stand-in desktop and real helper processes. | None. (`test_step_tokens` and `test_cancel_safety` are already in main.) | A spoken stop, pause or status while a step runs: nothing decodes speech during a running step (roadmap findings `no-spoken-supervision-while-running`, `missing-supervision-commands`); roadmap task 14 (P8-05). Listening is muted while Voice OS speaks (docstring of `handsfree.py`), so talking over the reply is untested and has no task; task 14 keeps the mute. Time from a spoken stop to the last effect: task 14 step 7 (not measured). "Nothing said during a run can approve": task 14 unit tests, not yet written. |

### Browser

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Navigation | `test_browse` (26); `test_webplace` (26); `test_webcatalog` (22); `test_webresults` (14); `test_bridge_results` (19): AddressTests, ResultListTests, PickTests; `test_resultlist` (5); `test_sourcelinks` (9); `test_m3` (38): SiteTests, SiteFollowTests, GateTests; `test_browser_trials` (1) | 160 | Simulated: the Bridge protocol with a Python add-on stand-in, fake desktop; `test_browser_trials` is 1 test case that plays the 20 simulated trials (`scripts/browser_trials.py`). | `test_m3` changed (+64 lines: `ProcessIdentityTests`, 5 tests on process identity of the daily profile); `test_browser_trials` changed (3 lines). No new navigation test. | Real Firefox with the Bridge paired, and the 20 live browser trials (`scripts/browser_trials.py --live`): pending (not run), P7-04 (Ahmad). No test on main shows that the identity of a tab matters when its title and URL are unchanged; the branch has one (P8-01). |
| DOM (page reports, fields, forms) | `test_bridge` (12): BridgeTests, ReportTests, ClickTests; `test_bridge_protocol` (10): ParseTests, ProtocolTests, ScreenTests; `test_m5` (14): FillTests, SafetyTests, ParseTests; `test_dictation` (47): FirefoxFieldTests, FormTests; `test_pageverify` (7); `test_extract` (8); `test_context` (51): FirefoxPartsTests | 149 | Simulated: page reports are dicts fed to the real parser; the add-on is a Python stand-in. The add-on JavaScript (`browser-extension/voice-os-bridge`) has no test file in `tests/`. | `test_form_target.py`, new, 10 test functions (4 parametrized): a replaced form, a changed submit button or another window never receives the approval; `test_prepared_specs.py`, new, 4. | Web form submission claimed on a bare click: SEC-05 (P0, S1), branch `fix/p7-form-submit` (wip commit `5f40d6f`, 11 test functions in `tests/test_form_submit.py`, not reviewed, not in main). Form fields with read-back, password and payment fields refused: roadmap task 4 (P8-04). Bridge accepts any listener (`addon-trusts-any-listener`): P8-03 (HMAC proof), no test yet. Add-on JavaScript: no task yet. Real page DOM: P7-04 (Ahmad). |
| Fallback (add-on absent or silent) | `test_bridge_protocol` (10): ScreenTests; `test_bridge_results` (19): PickTests; `test_bridge` (12): ClickTests; `test_faults` (6): SilentBridgeTests; `test_hints` (48); `test_clicks` (49): ClickTests, DownloadTests | 144 | Simulated: add-on stand-in goes silent (`tests/faults.py`, `AddOnStandIn`); OCR and accessibility tree are fakes. | None specific. | Network drop and browser crash are not injected (`tests/faults.py` has five faults; roadmap task 13a lists seven): fault harness extension in task 13a/13b; recovery by failure class (`browser-crash-network-generic`): roadmap task 8 (P8-05, M8.3). OCR on a real screen: pending (not run). |
| Redirects and wrong pages | `test_bridge_results` (19): PickTests; `test_pageverify` (7): AddressTests, JudgeTests; `test_browser_trials` (1); `test_webresults` (14): BlockedPlayerTests; `test_contextstore` (24): OpenedPageTests | 65 | Simulated: 20 trial kinds (ordinary page, document, redirect, moved result, ad, mirror, robot check, vanished link, add-on absent), latency on fakes. | None. | A title-only match to a sibling page counts as success (`title-only-sibling-success`): roadmap task 6 (P8-02, "UNCERTAIN"). Real redirects, ads and robot checks: P7-04 live trials (Ahmad). |

### Desktop

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Window focus | `test_windows` (12); `test_keyactions` (88): KeyRunTests, DesktopActionTests, DesktopMethodTests; `test_target_binding` (17); `test_a11y_focus` (10); `test_projects` (26): SwitchTests, OpenProjectTests, HereTests; `test_m2` (16): RuntimeTests; `test_m4` (21): FocusTests; `test_faults` (6): WindowSwitchTests; `test_folderpick` (10): InWindowTests | 206 | Simulated: fake window managers (`WindowDesk`, `KeyDesk`); no real GNOME or XFCE ("not real GNOME/XFCE acceptance", `test_a11y_focus` docstring). | `test_file_window_targeting.py`, new, 13 test functions (a file opened in another workspace, a new window with the same name, two matching windows); `test_bound_targets.py`, new, 22 (6 parametrized). | `window-cls-always-empty`: window class from `xprop`, branch test `WindowClassTests`, roadmap task 5 (P8-01, on branch, not in main). Real window manager: pending (not run). X11 calls have no time limit (`x11-calls-unbounded`): roadmap task 6 (P8-02). |
| Stale targets (window, tab, file, project, job changed after approval) | `test_target_binding` (17); `test_action_specs` (23): WindowSwitchTests; `test_cross_safety` (3); `test_approvals` (20): RuntimeBindingTests; `test_clicks` (49): WindowGoneTests; `test_faults` (6): WindowSwitchTests; `test_task_approvals` (22): SupersededTests; `test_bridge_results` (19): PickTests; `test_a11y_focus` (10) | 169 | Simulated: the fault harness switches the window between approval and run (`tests/faults.py`); stand-in desktops. | The main gap closer: `test_bound_targets` (22), `test_form_target` (10), `test_prepared_specs` (4), `test_file_window_targeting` (13); `test_capability_contract` (18). Exit criterion 3 of M8.1 asks one test per target kind (window, tab, file, project, job); the branch tests carry them. Not merged. | On main, binding covers keys, close and terminals (`test_target_binding`), the window switch after approve (`test_action_specs`, `test_cross_safety`, `test_faults`) and clicks; tests that a tab, file, project, job or form identity is re-checked are on the branch only (P8-01, TST-02). Duplicate-label or stale perception elements before a click: P9-02 (waiting). `test_scenario` on the branch replaces three existing tests with different assertions: the reviewer checks that none is weakened. |
| Accessibility tree | `test_a11y_focus` (10); `test_a11y_target_scope` (5); `test_perception` (17); `test_perception_paths` (17); `test_hints` (48); `test_menus` (7); `test_clicks` (49): ClickTests | 153 | Simulated: tuples and fake frames; `test_perception` states "Stand-in screens only". `scripts/vscode_a11y_probe.py` is a live probe, not a test. | None specific. | Focused element (role and name) in the desktop context, typing with read-back: roadmap task 4 (P8-04). Perception fusion on a real screen: pending (not run). Freshness of an observation by tier: roadmap task 6 (P8-02). |

### Memory

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Persistence | `test_contextstore` (24): StoreTests, ActorTests, RestoredSearchTests, OpenedPageTests, ExpiryTests; `test_remember` (15): RestartTests, ReferenceTests; `test_recall` (4); `test_private_state` (15): HelperTests, WriterTests | 58 | Simulated: real files in temporary folders; a restart is a new object over the same file. | None. | Memory keyed by project and task, written only from verified results, retention counted from use, schema migration (`no-task-or-project-separation`, `retention-from-change-not-use`, `schema-no-migration`): roadmap task 10 (P8-06, Codex). Codex has uncommitted edits to `contextstore.py`, `remember.py` and their tests in the main checkout; they are not in this matrix. |
| Forgetting | `test_contextstore` (24): ForgetTests, ExpiryTests, SanitizerTests; `test_remember` (15): ForgetTests, SecretTests; `test_injection` (8): SecretShapeTests | 47 | Simulated: temporary folders. | None. | Correction ("no, the folder is X"), deleting one project's memory, provenance and age on every item, one secret detector for every store (`secret-scrub-misses-common-token-shapes`): roadmap task 12 (P8-06, Codex). Forgetting from backups or logs: no task yet. |
| Recovery (damaged or old store) | `test_contextstore` (24): DamageTests; `test_private_state` (15): HelperTests, SetAsideTests; `test_orchestrator` (20): CrashTests; `test_engine` (48): RestartTests; `test_agentjobs` (43): JobTests | 150 | Simulated: garbage and foreign-schema files written into temporary folders. | None. | Partial corruption and a locked task store degrade instead of stopping the window (`taskstore-partial-corruption-handling`); restart rebuilds context from produced URLs (`restart-loses-navigation-context`): roadmap task 7 (P8-04). |

### Files

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Preview | `test_fileops` (54): OrganizeTests, ParseTests, NamingTests; `test_organize` (7); `test_fileagent` (12); `test_makefiles` (12); `test_patches` (8); `test_revision` (14): RevisionTests; `test_approvals` (20): SpokenQuestionTests | 127 | Simulated: real file operations inside temporary folders (`tempfile.mkdtemp`), no user files. | `test_capability_contract` (18): `archive_result` approval bound to its destination. | Organize race between link and unlink (`organize-link-unlink-race`), move without replacing: roadmap task 6 (P8-02). Preview of every file-writing capability follows from the capability contract: branch. |
| Approval | `test_fileops` (54): ApprovalBindingTests; `test_patch_safety` (13); `test_patches` (8); `test_revision` (14); `test_approvals` (20); `test_task_approvals` (22): PackStepTests; `test_fixes` (11) | 142 | Simulated: temporary folders; the broker is the real one. | `test_bound_targets`: a replaced download does not consume the original file's approval; a summary approval binds its exact text; folder parent replacement refused. | Tests of file, folder and project binding on main: `test_fileops.ApprovalBindingTests` and `test_patch_safety`; the others arrive with P8-01 (branch). |
| Undo | `test_fileops` (54): UndoTests, UndoThatTests, CrashRecoveryTests, MoveAndRenameTests, FailureTests; `test_patch_safety` (13); `test_patches` (8); `test_revision` (14); `test_organize` (7): MoveTests; `test_fixes` (11): FixTests; `test_autofix` (8): FixLoopTests | 115 | Simulated: temporary folders; restarts as new objects over the journal. | None. | Undo is tested for moves, renames, patches, rewrites and fix rounds. No test name mentions undo for `test_makefiles` (file creation); no task yet. Disk full and permission loss other than a read-only folder: no task yet. |
| Protection (secrets, links, outside roots) | `test_fileops` (54): OrganizeTests, SymlinkTests, ReviewFindingTests, FailureTests; `test_private_state` (15); `test_patch_safety` (13); `test_homefiles` (14); `test_faults` (6): ReadOnlyFolderTests; `test_injection` (8): FileTextTests; `test_codehelp` (19): OpenFileTests | 129 | Simulated: temporary folders; one real read-only folder (chmod 0o500). | `test_bound_targets`: parent-directory replacement of a folder target. | Reading a secret file through a tool: see Security (git show REV:.env). |

### Agents

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Routing (which agent, which repository) | `test_agentjobs` (43): AvailabilityTests, PlanAndApprovalTests; `test_agentpipes` (23): PlanTests; `test_projects` (26): OpenProjectTests, HereTests; `test_dictation` (47): TerminalAgentTests, AskAgentTests; `test_browse` (26): RepositoryTests, OwnRepositoryTests | 165 | Simulated: fake agent command lines (no Codex or Claude process, no paid API). | `test_bound_targets`: an agent approval cannot start in a replacement repository; unused pipeline repositories do not bind the current directory. | Repository chosen by name ("my robotics repository"), progress reports, error classes, result checks: P10-02 (waiting). Review of merged pipelines: P10-01 (running). `test_routes` is model routing (providers per purpose), not agent routing. A live agent job: pending (not run), P7-04 (Ahmad). |
| Cancellation | `test_agentjobs` (43): CancelTests, TerminalStillWinsTests; `test_agentpipes` (23): StopTests, RestartTests; `test_autofix` (8): FixLoopTests, LeaseTests; `test_cancel_safety` (8) | 82 | Simulated: stand-in programs as real processes (process group, SIGTERM then SIGKILL measured). | None. | A stop that ends a job says which job (task 14 item 5); agent-job output is unbounded (`job-output-unbounded`): roadmap task 9 (P8-05). A real agent process: pending (not run). |
| Authorization (read-only, bound approval) | `test_agentjobs` (43): PlanAndApprovalTests, CommandLineTests; `test_agentpipes` (23): PlanTests, RunTests; `test_approvals` (20): SpokenAgentPlanTests; `test_assistant` (16): ExplainTests; `test_dictation` (47): TerminalAgentTests | 149 | Simulated: command lines checked, not run. | `test_bound_targets` (agent approval); `test_capability_contract`. | The environment given to a real agent and its real write behaviour: only the command line is tested. Agent-job approval re-checked just before the run: P8-01 (branch). |

### Security

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Approval bypass | `test_approvals` (20); `test_m2` (16): PolicyTests, RuntimeTests; `test_task_approvals` (22); `test_target_binding` (17); `test_cross_safety` (3); `test_click_tiers` (3); `test_keyactions` (88): TierTests, DangerousBindingTests, NeverBoundTests; `test_procctl` (38): RefusalTests; `test_send_verification` (8); `test_step_tokens` (9) | 224 | Simulated: real broker and runtime, stand-in desktops. | `test_bound_targets` (22), `test_form_target` (10), `test_prepared_specs` (4), `test_capability_contract` (18), `test_file_window_targeting` (13); `test_task_approvals` changed (92 lines); `test_approvals` changed (6). | A confirmed or candidate bypass has no test in main until SEC-03/SEC-04 fix it. SEC-01: 45 findings, 36 confirmed, 9 fixed already; SEC-02: 70 candidates (1 S0, 19 S1, 33 S2, 17 S3), not yet verified (progress file, 19:20). Misheard approval words: SEC-07. Scheduled clicks or keys landing on the window in front: named in the sweep summary, no test on main (SEC-02). Spoken approval during a run: task 14. |
| Redaction (secrets out of logs, models and memory) | `test_injection` (8): SecretShapeTests; `test_contextstore` (24): SanitizerTests; `test_remember` (15): SecretTests; `test_context` (51): PrivacyTests; `test_autonomy` (55): CommandTests; `test_devtools` (5); `test_fixes` (11): PieceTests; `test_codehelp` (19); `test_homefiles` (14) | 202 | Simulated: strings with secret shapes; cloud models are fake openers. | None. | Common token shapes the detector misses (`secret-scrub-misses-common-token-shapes`) and one detector for every store and cloud-bound text: roadmap task 12 (P8-06). `git show REV:.env` reading a secret file: named in the sweep summary, no test on main (SEC-02). A secret in an unlisted tool output: no task yet. |
| Isolation (prompt injection, processes, files, network) | `test_injection` (8): PageTextTests, ModelAnswerTests, FileTextTests; `test_private_state` (15); `test_m1` (21): IsolationTests; `test_m2` (16): IsolationTests; `test_m3` (38): IsolationTests; `test_m4` (21): IsolationTests; `test_m5` (14): IsolationTests; `test_m6` (17): IsolationTests; `test_cancel_safety` (8): UnrelatedProcesses; `test_agentjobs` (43): CommandLineTests; `test_agentpipes` (23): RunTests | 224 | Simulated. The six `IsolationTests` check that the command, runtime, writing, form and file modules do not import the network, an installer or a shell. | `test_m3` `ProcessIdentityTests` (5): a recycled PID never lets cleanup signal a daily-profile process; `test_voice_conditions` `ActorProbeTests`: an approval for send cannot reach a replacement browser window. | Bridge authentication (HMAC): P8-03. A process "shared by every tab": named in a cut-off line of the sweep summary, not verified here. Sandboxing of agent processes: no task yet. |

### Autonomy

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Multi-step execution | `test_orchestrator` (20); `test_engine` (48); `test_taskplan` (11); `test_autonomy` (55): LoopTests, ActorAutopilotTests, AutopilotParseTests; `test_scenario` (6); `test_phase7_flow` (3); `test_action_specs` (23); `test_plan_eval` (12); `test_task_approvals` (22) | 200 | Simulated: scripted models, stand-in desktops; `test_scenario` runs complete workflows on fakes (6 cases). | `test_scenario` changed (67 lines): three scenario tests replaced by tests with other assertions; `test_capability_contract` `BehaviourTests`; `test_task_approvals` changed. | Whole-plan validation before anything runs, explicit dependencies: roadmap task 3 (P8-02). Time and step budgets: task 9 (P8-05). At least 20 end-to-end workflows with pass/fail, latency and unsafe-action counters: task 13b (P8-07). Ten release scenarios: DOC-03. |
| Checkpointing (resume without repeating verified steps) | `test_orchestrator` (20): CrashTests, ValidationTests; `test_engine` (48): RestartTests, OutcomeTests; `test_action_specs` (23): StoreTests, OrchestratedSpecTests; `test_task_approvals` (22): RestartPlanTests, FixJobTests; `test_agentpipes` (23): RestartTests | 136 | Simulated: a crash is a stop between steps in a temporary store; no process is killed mid-step. | `test_action_specs` changed (+34): a stored row whose time limit, retries, idempotence or expected outcome changed is refused; `test_bound_targets`: a stored bound target is not rebound on resume. | Step outputs stored, restart rebuilds context from produced URLs, store damage degrades: roadmap task 7 (P8-04). Long tasks with progress reports and partial completion: P11-01. Restart at every step (fault 13a item): not in `tests/faults.py`, no task beyond 13b. |

### Reliability

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Timeouts | `test_step_tokens` (9): StepTimeoutTests, TaskTimeoutTests; `test_faults` (6): HangingStepTests; `test_m2` (16): RuntimeTests; `test_contracts` (6): StepOutcomeTests; `test_agentjobs` (43): JobTests; `test_approvals` (20): BrokerTests; `test_cancel_safety` (8): TimeoutLeavesOpenedAppsRunning | 108 | Simulated: short limits on real helper processes. | `test_capability_contract`: tier 3 is never idempotent; the digest of a spec covers its time limit. | X11 calls without a time limit (`x11-calls-unbounded`): roadmap task 6 (P8-02); no test makes X11 hang (13a item). A wall-clock deadline for a whole plan (`no-plan-time-budget`): roadmap task 9 (P8-05). |
| Retries | `test_engine` (48): RecoveryTests, CheckAndLimitsTests; `test_m2` (16): RuntimeTests; `test_orchestrator` (20): OrchestratorTests; `test_contracts` (6): StepOutcomeTests; `test_action_specs` (23): RunSpecTests | 113 | Simulated. | `test_capability_contract`: only repeatable low-tier steps are retried; "a search that did not show is not searched again by itself"; "a repeatable step is still tried once more". | Typed failures with a bounded recovery each, in one place: roadmap task 8 (P8-05). Retry only after checking the step did not happen (supervision): task 14. A retry budget per plan: task 9. |
| Crash recovery | `test_engine` (48): RestartTests; `test_orchestrator` (20): CrashTests; `test_agentjobs` (43): JobTests; `test_agentpipes` (23): RestartTests; `test_fileops` (54): CrashRecoveryTests; `test_task_approvals` (22): FixJobTests, RestartPlanTests; `test_faults` (6): ProcessTests; `test_contextstore` (24): DamageTests | 240 | Simulated: restart is a new object; `ProcessTests` uses a real `sleep` process that exits. | `test_bound_targets`: reused process identity cannot spend an earlier approval. | Kill of Voice OS itself at an arbitrary instant: not tested (no task yet). Browser crash and network loss: tasks 13a and 8. Long soak: `scripts/soak.py` is a script, outside `tests/`. |

### Performance

| Minimum validation | Covering tests on `main` (file, cases in whole file; classes) | Cases | Mode | Added by `feat/p8-contract` (not yet in main) | Gaps and the task meant to fill them |
|---|---|---:|---|---|---|
| Reproducible resource benchmarks | `test_memwatch` (9); `test_reliability` (4): LongSessionTests; `test_size_budget` (1) | 14 | Simulated. These tests check the memory watcher, bounded growth (commands, audit log) and line budgets of `ptt.py` and `autopilot.py`. No test measures time or memory of Voice OS against a limit. | None. M8.1 exit criterion 5 (`ptt.py` and `autopilot.py` do not grow) is checked by `test_size_budget`. | The benchmarks are scripts, not tests: `scripts/perf_probe.py`, `scripts/soak.py`, `scripts/voice_conditions.py`, `scripts/browser_trials.py` (no test file references them). Baseline of `4b3efc8` is saved in `state/backups/program/perf-baseline-4b3efc8.json`: import 0.274 s, actor 1.0 ms, planning median 355.4 microseconds (p95 518.5, max 1443.6) over 748 phrases, 39.5 MiB resident; the machine was busy. No regression gate: the end measurement is PERF-01; the benchmark with latency counters is roadmap task 13b (P8-07). Memory headroom before a launch, tab or job (`no-memory-headroom-check`): roadmap task 9; `HeadroomTests` cover only large starts and Firefox. |

### The new tests of `feat/p8-contract`, by file

| File | New test functions | Parametrized | What they guard |
|---|---:|---:|---|
| `tests/test_bound_targets.py` | 22 | 6 | an approval is spent only on the window, tab, file, project, job, process or folder it was given for |
| `tests/test_capability_contract.py` | 18 | 0 | every capability states its whole contract; tier 3 is never idempotent; no defaults |
| `tests/test_file_window_targeting.py` | 13 | 0 | a file open is proved by the right workspace and a new window |
| `tests/test_form_target.py` | 10 | 4 | a form approval is spent only on the same form, button, process and window |
| `tests/test_prepared_specs.py` | 4 | 0 | a prepared spec keeps its bound target and its preview |

Changed files: `faults.py`, `test_action_specs` (+34), `test_approvals`, `test_assistant`, `test_autonomy`,
`test_bridge_results`, `test_browser_trials`, `test_cancel_safety`, `test_clispeak`, `test_contracts`, `test_controls`,
`test_devtools`, `test_dictation`, `test_engine`, `test_m2`, `test_m3` (+64), `test_m6`, `test_perception_paths`,
`test_scenario` (67 lines, three tests replaced), `test_target_binding`, `test_task_approvals` (92 lines),
`test_taskplan`, `test_voice_conditions` (+30). The independent review of the branch (plan, P8-01) checks that no
existing test was weakened; this matrix does not repeat that check.

## 4. Gaps ordered by risk

The order is the plan's own security classes (S0 worst), then how much a failure can do without Ahmad noticing. "Test
status" is on `main`.

| # | Gap | Why it ranks here | Test status on main | Task that fills it |
|---|---|---|---|---|
| 1 | Confirmed and candidate approval bypasses of the security sweeps (45 findings: 36 confirmed; 70 sweep candidates: 1 S0, 19 S1, unverified) | an action runs without its approval | no reproduction test for any of them | SEC-01, SEC-02, then SEC-03/SEC-04 (a failing test per problem) |
| 2 | Approval spent on a changed window, tab, file, project, job or form | a consequential action lands on the wrong target (S1) | keys, close, terminals, clicks and the window switch after approve; the rest is on the branch | P8-01 (review running), TST-02 |
| 3 | A web form said to be submitted on a bare click | false success on an external submission (S1) | none; wip tests on `fix/p7-form-submit` | SEC-05 |
| 4 | Approval words misheard from other words ("do not approve", "approved" as "approve") | a waiting tier-2 action runs from noise (S2) | typed exact-word rule tested (`test_voice_conditions::test_only_the_exact_words_of_the_tier_run_the_waiting_step`: typed "approved" and "don't approve" do not approve); recognizer mishearing ("approved" or "do not approve" heard as "approve") not tested | SEC-07 (needs P7-03) |
| 5 | A spoken stop, pause or status during a running step; talking over a reply | the person cannot stop the system by voice while it works | none; typed stop is covered | roadmap task 14 (P8-05); the microphone check is Ahmad's |
| 6 | Secret shapes the detector misses; one detector for every store and cloud-bound text; `git show REV:.env` | a secret reaches a model, a log or memory | examples of known shapes only | roadmap task 12 (Codex); SEC-02 for the `.env` item |
| 7 | Bridge accepts any listener; add-on JavaScript has no tests | a page could be fed to Voice OS by a stranger on the loopback | add-on stand-in only | P8-03; JavaScript: no task yet |
| 8 | Unbounded X11 calls, no plan-wide deadline, unbounded agent-job output, no memory headroom for every launch | a hang or memory exhaustion (memory pressure ended the desktop session on 2026-10-30, `docs/PERFORMANCE_REPORT.md`) | hang of one step and large starts only | roadmap tasks 6 and 9 |
| 9 | Title-only page match counted as success; stale or duplicate-label element clicked | false success, wrong click (S2) | `test_pageverify` covers address-and-title cases | roadmap task 6 (P8-02); P9-02 |
| 10 | Checkpoints hold no step outputs; a damaged or locked task store stops the window | work repeated or lost after a crash | resume without repeating verified steps is tested | roadmap task 7 (P8-04); P11-01 |
| 11 | No bounded recovery by failure class; network loss and browser crash not injected; no restart-at-every-step fault | wrong recovery after a failure | one retry and replan cases | roadmap tasks 8 and 13a/13b |
| 12 | Memory not keyed by project; no correction, provenance or deletion by project | wrong context used, wrong thing forgotten | session and file behaviour only | roadmap tasks 10 to 12 (Codex) |
| 13 | Agent routing by repository name, progress and error classes | the wrong repository is read | availability, version, plan and approval | P10-02 |
| 14 | Performance has no tests: benchmarks are scripts with no limit and no regression gate | a slowdown or growth goes unseen | `memwatch`, bounded growth, line budgets | PERF-01; roadmap task 13b (P8-07) |
| 15 | All live checks: Bridge pairing, 20 live browser trials, MIC-06..12, a live agent job, the ten live tasks, UAT-01..10 | every simulated result is unproved on the real machine | pending (not run) | P7-04 (Ahmad), P7-02 (checklist) |

Gaps 1 to 4 are P0 in the plan. Gap 15 is last by risk per item but blocks every claim that a category "works":
until it is run, each cell above means "passes on stand-ins".
