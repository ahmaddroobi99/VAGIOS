# Voice OS release certification

> **Superseded on 2026-11-28.** This document describes commit `4c8b5aa6` as certified on 2026-11-27 and is kept as the
> record of that certification. The current state of every requirement, the known limits and the release status are in
> [VOICE_OS_SYSTEM_SPECIFICATION.md](VOICE_OS_SYSTEM_SPECIFICATION.md) and
> [VOICE_OS_RELEASE_REPORT.md](VOICE_OS_RELEASE_REPORT.md).

Written 2026-11-27 23:02 MST by `state/verification/mission-2026-11-25/certify.py` from the files on disk, for the owner's certification
directive of 2026-11-27. It replaces the edition written at 17:27 that day.

## Decision: FAIL

This decision is provisional. It was written after the run's deadline (20:17 MST), so nothing was tested again
for it and nothing was fixed: the evidence that already existed was checked against the code.

- **Why.** 2 release-blocking defects are confirmed and still in the tested commit:
  - **B1** Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local' (independent panel, lens B, on `35652896`, reproduced by a second reviewer).
  - **B2** With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output (independent panel, lens B, on `35652896`, reproduced by a second reviewer).
- **21 more open defects fail a requirement the directive lists as mandatory** (3 high, 9 medium, 6 low, 3 rated on another scale by their source). None of them was given to a second reviewer to reproduce (the lost microphone, A1, was found by two reviewers independently); the table is under "Outstanding defects". Rated high: A1, a microphone lost during a session is never detected; D1, menu and login entries can be written for a checkout whose launcher cannot start, and the failed start is seen nowhere; D2, `check` exits 0 when the speech recognizer cannot be imported.
- **What passes.** The automated runs of the tested commit that can fail: the whole suite (3857 test cases and 10276 subtests passed, 0 failed, 0 skipped), lint, types, the catalogue check, the commit gate, and seven simulated steps. Two more simulated steps only print recognition scores and cannot fail.
- **Not run on this commit.** A workflow on the real desktop (0 of 10 was run), a microphone sitting (0 of the 7 from MIC-06 to MIC-12 was run), and an installation from a clean checkout with the real package download.
- **Ready for daily use: NO.**
- **PASS cannot come from an automated run.** Gates 4 and 5 need the owner at the desktop and at the microphone, and
  gates 2, 6 and 7 have criteria that wait for a person as well.

## The release gates

The directive gives two lists of six gates. They overlap; together they are these seven. A gate fails when an open
defect fails one of its criteria or a criterion is not implemented. It is pending when a criterion waits for a
person or is unknown. It passes only when every criterion has evidence. The row ids are those of
[VOICE_OS_ACCEPTANCE_MATRIX.md](VOICE_OS_ACCEPTANCE_MATRIX.md), where each has its code, tests and notes.

| # | Gate | In the directive | Status | Criteria that pass | Pending or unknown | Fail |
|---|---|---|---|---:|---:|---:|
| 1 | Repository integrity | Gate A in both lists | **FAIL** | 2 | 0 | 2 |
| 2 | Installation | Gate B in both lists | **FAIL** | 3 | 9 | 5 |
| 3 | Automated verification | Gate C in the first list | **FAIL** | 3 | 1 | 1 |
| 4 | Live desktop acceptance | Gate D in the first list, Gate C in the second | **PENDING** | 2 | 14 | 0 |
| 5 | Microphone acceptance | Gate E in the first list, Gate D in the second | **FAIL** | 1 | 16 | 2 |
| 6 | Reliability and security | Gate F in the first list, Gate E in the second | **FAIL** | 4 | 9 | 19 |
| 7 | Daily-use handoff | Gate F in the second list | **FAIL** | 0 | 2 | 3 |

### Gate 1: Repository integrity: FAIL

| Criterion | Status | Why |
|---|---|---|
| GA1 All release requirements are traceable to implemented code | FAIL | not implemented: L04, L10, MG8; of the 88 requirement rows that are neither a test suite (T01 to T15) nor a criterion of the second gate list, 85 name their code and 31 of those are implemented only partly |
| GA2 No unresolved release-blocking defects exist | FAIL | B1 Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local'; B2 With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output |
| GA3 The tested Git commit is identified | PASS | `4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9`, the whole suite ran on a clean export of it |
| GA4 The working tree and any uncommitted changes are documented | PASS | the tested commit's worktree and the main checkout are clean; every worktree and its uncommitted files are listed in the evidence folder (`gates/worktrees.txt`) |

### Gate 2: Installation: FAIL

| Criterion | Status | Why |
|---|---|---|
| R01 Installation | PENDING | pending: needs a person |
| R02 Application startup | PENDING | tests on fakes pass; live check pending |
| I01 Dependencies | FAIL | FAILED: an open defect fails it: D2 |
| I02 Python environments | PENDING | pending: needs a person |
| I03 Package installation | PENDING | pending: needs a person |
| I04 Native libraries | FAIL | FAILED: an open defect fails it: D2 |
| I05 Executable permissions | PASS | verified by reading the tested commit |
| I06 Configuration | PASS | verified by automated tests |
| I07 Startup scripts | FAIL | FAILED: an open defect fails it: D1 |
| I08 CLI entry points | PASS | verified by automated tests |
| I09 Browser integration dependencies | PENDING | pending: needs a person |
| I10 Audio subsystem dependencies | PENDING | tests on fakes pass; live check pending |
| I11 Diagnostics | FAIL | FAILED: an open defect fails it: D2, D3 |
| GB1 Installation succeeds from a clean checkout | PENDING | pending: needs a person |
| GB2 Dependencies and configurations are reproducible | PENDING | pending: needs a person |
| GB3 No undocumented installation steps are required | PENDING | pending: needs a person |
| GB4 Diagnostics accurately identify missing dependencies | FAIL | FAILED: an open defect fails it: D2, D3 |

### Gate 3: Automated verification: FAIL

| Criterion | Status | Why |
|---|---|---|
| GC-a The whole test suite passes on the tested commit | PASS | 3857 passed, 3 warnings, 10276 subtests passed in 948.18s (0:15:48) |
| GC-b Lint, types, the capability catalogue and the commit gate pass | PASS | ruff PASS, mypy PASS, catalog PASS, categories PASS; commit gate: no violation |
| GC-c The repository's simulated steps that can fail pass (fakes, dry runs) | PASS | env PASS, health PASS, e2e PASS, benchmark PASS, phrases PASS, soak PASS, perf PASS; `instance` only notes that no Voice OS was running |
| GC-e The synthetic-speech steps pass | UNKNOWN | voice_auto and voice_eval print scores and end with exit 0 whatever the scores are (A4), so the runner's PASS for them is not a check |
| GC-d No confirmed release-blocking defect remains | FAIL | B1 Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local'; B2 With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output |

### Gate 4: Live desktop acceptance: PENDING

| Criterion | Status | Why |
|---|---|---|
| W01 Open Firefox (actual browser opens) | PENDING | tests on fakes pass; live check pending |
| W02 Search ROS 2 documentation (relevant page opens) | PENDING | tests on fakes pass; live check pending |
| W03 Open VS Code (actual editor opens) | PENDING | tests on fakes pass; live check pending |
| W04 Open project folder (correct authorized folder opens) | PENDING | tests on fakes pass; live check pending |
| W05 Open terminal (terminal opens) | PENDING | tests on fakes pass; live check pending |
| W06 Check Git status (actual repository status reported) | PENDING | tests on fakes pass; live check pending |
| W07 Create text document (file created in a safe test directory) | PENDING | tests pass on real files; live check pending |
| W08 Dictate paragraph (recognized text entered) | PENDING | tests on fakes pass; live check pending |
| W09 Save document (saved content verified) | PENDING | tests on fakes pass; live check pending |
| W10 Stop active task (task stops safely) | PENDING | tests on fakes pass; live check pending |
| GC3 Browser control is verified | PENDING | tests on fakes pass; live check pending |
| GC5 File operations are reversible where required | PASS | verified by automated tests |
| R06 Desktop application control | PENDING | tests on fakes pass; live check pending |
| R07 Browser navigation | PENDING | tests on fakes pass; live check pending |
| R08 File operations | PASS | verified by automated tests |
| R10 Safe cancellation | PENDING | tests on fakes pass; live check pending |

### Gate 5: Microphone acceptance: FAIL

| Criterion | Status | Why |
|---|---|---|
| MIC-06 Stop during several steps (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:22-34) | PENDING | tests on fakes pass; live check pending |
| MIC-07 No name, no action (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:36-44) | PENDING | not run; it cannot be run as its procedure is written: N-voice-1 |
| MIC-08 Focus change while dictating (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:46-54) | PENDING | tests on fakes pass; live check pending |
| MIC-09 A risky action needs approval (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:56-63) | PENDING | tests on fakes pass; live check pending |
| MIC-10 Pause turns the microphone off (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:65-72) | PENDING | tests on fakes pass; live check pending |
| MIC-11 A target in VS Code (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:74-83) | PENDING | pending: needs a person |
| MIC-12 Restart and history (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:85-93) | PENDING | tests on fakes pass; live check pending |
| MG1 Microphone detection | PENDING | tests on fakes pass; live check pending |
| MG2 Audio capture | PENDING | tests on fakes pass; live check pending |
| MG3 Push-to-talk | PENDING | tests on fakes pass; live check pending |
| MG4 Hands-free activation | PENDING | tests on fakes pass; live check pending |
| MG5 Speech recognition | PENDING | tests on fakes pass; live check pending |
| MG6 Command execution from speech | PENDING | tests on fakes pass; live check pending |
| MG7 Stop and cancellation by voice | FAIL | FAILED: an open defect fails it: S3 |
| MG8 Recovery after disconnection | FAIL | FAILED: an open defect fails it: A1 |
| GD4 Unsupported or ambiguous commands fail safely | PENDING | tests on fakes pass; live check pending |
| R03 Voice input works | PENDING | tests on fakes pass; live check pending |
| R04 Speech recognition works | PENDING | tests on fakes pass; live check pending |
| R05 Command interpretation works | PASS | verified by automated tests |

### Gate 6: Reliability and security: FAIL

| Criterion | Status | Why |
|---|---|---|
| L01 Startup and shutdown | FAIL | FAILED: an open defect fails it: C2 |
| L02 Duplicate-instance protection | FAIL | FAILED: an open defect fails it: C5 |
| L03 Browser disconnection recovery | PENDING | tests on fakes pass; live check pending |
| L04 Microphone disconnection recovery | FAIL | FAILED: an open defect fails it: A1 |
| L05 Crash-safe task persistence | PASS | verified by automated tests |
| L06 Interrupted task recovery | PENDING | tests on fakes pass; live check pending |
| L07 Cancellation | PENDING | tests on fakes pass; live check pending |
| L08 Stop behaviour | PENDING | tests on fakes pass; live check pending |
| L09 Memory usage | PENDING | pending: needs a person |
| L10 CPU usage | PENDING | pending: needs a person |
| L11 Resource cleanup | FAIL | FAILED: an open defect fails it: C2 |
| L12 Reversible operations | PASS | verified by automated tests |
| L13 Accurate failure reporting | FAIL | FAILED: an open defect fails it: A5, A6, C6, N-tasks-1 |
| X01 Command execution boundaries | FAIL | FAILED: an open defect fails it: B1, B3 |
| X02 File-system access | PASS | verified by automated tests |
| X03 Secret protection | FAIL | FAILED: an open defect fails it: B4, B5 |
| X04 Permission escalation | PASS | verified by automated tests |
| X05 Approval requirements | FAIL | FAILED: an open defect fails it: B1, B2, B3, I-8 |
| X06 Browser interaction permissions | FAIL | FAILED: an open defect fails it: B1, SEC-1 |
| X07 Terminal execution | FAIL | FAILED: an open defect fails it: B1, B3, B4, B6 |
| X08 Destructive-operation safeguards | FAIL | FAILED: an open defect fails it: I-8, B3, N-security-1 |
| X09 Task cancellation | PENDING | tests on fakes pass; live check pending |
| X10 Persistent memory | FAIL | FAILED: an open defect fails it: I-8, N-security-1 |
| X11 Logging privacy | FAIL | FAILED: an open defect fails it: B4, I-7 |
| X12 Risky or irreversible actions cannot proceed without appropriate authorization (directive section 9) | FAIL | FAILED: an open defect fails it: B1, B2, I-8, B3 |
| GE3 Approval boundaries are enforced | FAIL | FAILED: an open defect fails it: B1, B2, B3, I-8 |
| GE4 User data and secrets remain protected | FAIL | FAILED: an open defect fails it: B1, B2, B4, B5 |
| GE5 No destructive operation occurs without authorization | FAIL | FAILED: an open defect fails it: I-8, N-security-1, B3 |
| R09 Task management | PENDING | tests on fakes pass; live check pending |
| R11 Crash recovery | PENDING | tests on fakes pass; live check pending |
| R12 Accurate execution reporting | FAIL | FAILED: an open defect fails it: A3, A5, N-tasks-1, N-tasks-2 |
| V01 Reported success corresponds to an observed and verified result (directive section 3) | FAIL | FAILED: an open defect fails it: A3, N-tasks-2 |

### Gate 7: Daily-use handoff: FAIL

| Criterion | Status | Why |
|---|---|---|
| GF1 Installation commands are verified | FAIL | FAILED: an open defect fails it: D1 |
| GF2 Startup commands are verified | PENDING | pending: needs a person |
| GF3 Voice activation commands are verified | PENDING | pending: needs a person |
| GF4 Stop and shutdown commands are verified | FAIL | FAILED: an open defect fails it: C2 |
| GF5 Troubleshooting and log-access instructions are verified | FAIL | FAILED: an open defect fails it: D1, D2 |

## Exact commit

- Tested commit: `4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9`, the head of the local branch `integrate/finish-2026-11-22` when it was tested, version 1.0.0.
- `main` is `19b68814` and `origin/main` is `19b68814`: the tested commit is 102 commits ahead of `main`. Nothing was
  merged into `main`, pushed, tagged or published. The checkout the owner starts Voice OS from is on `main`, so it
  does not run the tested code.
- This document is committed one commit after the tested one. That commit adds documents only.

## Operating system and environment

```text
PRETTY_NAME="Ubuntu 26.04.1 LTS"
VERSION_ID="26.04"
VERSION_CODENAME=resolute
kernel: Linux 7.0.0-44-generic
session type: x11
desktop: XFCE
python (venv): Python 3.14.4
python (system): Python 3.14.4
memory: 7097 MiB total, 1220 MiB available
cpu: 8 logical CPUs, Intel(R) Core(TM) i3-N305
audio server: PipeWire 1.6.2 (first line of `wpctl status`)
firefox: Mozilla Firefox 161.0
voice os process: not running (ps: python processes with `-m voice_os`)
```

No other machine, desktop or Ubuntu version was tried.

## Installation results

17 installation rows: 2 verified by tests, 1 by reading the commit, 9 pending, 5 failed, 0 unknown. The steps, the recorded output and each row are in
[VOICE_OS_INSTALLATION.md](VOICE_OS_INSTALLATION.md).

The package installation itself was **not run**: a fresh `.venv` and `pip install -r requirements.txt` in a clean
checkout download packages, and AGENTS.md section 3 makes that a gate that waits for the owner's "approved".

## Test commands and results

Everything ran with the repository's `.venv` (Python 3.14.4). The suite and the simulated steps ran on a clean export
(`git archive`) of the tested commit; the commit gate ran in a separate worktree checked out at that commit.
Evidence folder: `state/verification/mission-2026-11-25/` (local, not committed).

Whole suite and static checks, `19:12:26 start 4c8b5aa6; 19:12:45 gate --committed exit=0; 19:29:18 test_all exit=0` (`verify-4c8b5aa6/`):

| Step | Exact command | Result | Seconds | Detail |
|---|---|---|---:|---|
| commit gate | `python scripts/gate.py --committed --base 19b68814` | PASS | | no violation of the checks that ran; its targeted-test step does not run in this mode |
| ruff | `python -m ruff check src tests scripts` | PASS | 0 | ruff exit 0 |
| mypy | `python -m mypy --strict src` | PASS | 24 | Success: no issues found in 185 source files |
| catalog | `python scripts/capability_catalog.py --check` | PASS | 1 | catalog --check exit 0 |
| suite | `python -m pytest -q -p no:cacheprovider --junitxml=<out>/junit.xml -o junit_family=xunit1` | PASS | 968 | 3857 passed, 3 warnings, 10276 subtests passed in 948.18s (0:15:48) |
| categories | `python scripts/test_report.py <out>/junit.xml` | PASS | 0 | per-subsystem table in categories.txt |

Totals of the whole suite: **3857 passed, 0 failed, 0 skipped**, 10276 subtests passed, 948.18 s (0:15:48). Files: `verify-4c8b5aa6/test-all/junit.xml`, `suite.log`.

The repository's simulated and read-only steps (`certification/4c8b5aa6-final/`). **None of this is a live run of the product**:
the microphone, the desktop and the browser are fakes, the speech is synthetic, the phrases are dry runs. Only `env`
and `health` look at the real machine, and they only read.

| Step | Exact command | Result | Seconds | Detail |
|---|---|---|---:|---|
| env | the runner's own check that the modules, the tools and the speech model are present | PASS | 2 | all required modules, tools and the command model present; 3140 MiB free |
| health | `python -m voice_os check` | PASS | 1 | voice-os check exit 0 |
| e2e | `python -m pytest -v -p no:cacheprovider tests/test_e2e_scenarios.py` | PASS | 6 | 21 passed, 55 subtests passed in 5.43s |
| benchmark | `python scripts/benchmark.py --out <out>/benchmark.json` | PASS | 5 | workflows 36, passed 36, unsafe_actions 0, false_successes 0, network_attempts 0 |
| phrases | 23 typed phrases through `voice_os.__main__.answer_phrase(phrase, dry_run=True)` | PASS | 1 | 23 of 23 phrases answered as expected |
| voice_auto | `python scripts/acceptance_auto.py 1` | ran: scores only | 42 | heard: W1 2/2, W2 2/2, W4 2/2, W5 1/2, dictation 12/12 (synthetic voices, scored) |
| voice_eval | `python scripts/voice_eval.py 1` | ran: scores only | 212 | commands: 246/252, page : 244/252, searches: 11/12, sentences: 2/2, topics : 20/20 (synthetic voices, scored) |
| soak | `python scripts/soak.py 3 <out>/soak.json` | PASS | 182 | 3 min: {"rounds": 210, "minutes": 3.0, "memory_growth_kib_after_warmup": 2208, "peak_rss_kib": 112472, "problems": [] |
| perf | `python scripts/perf_probe.py --tree <export> --runs 3` | PASS | 5 | import_s 0.744, actor_ms 1.4, plan_median_us 269.8, rss_mib 47.1 |
| instance | a look for a running Voice OS process (none was running; nothing was started) | WARN | 0 | not running |

`voice_auto` and `voice_eval` cannot fail on their scores: both scripts end with exit 0 whatever they heard (defect A4), and
the runner records PASS on that. They are shown here as what they are, scores. `instance` is WARN because no Voice
OS was running to look at; nothing was started.

The fifteen kinds of suite the directive names, by the files that belong to each:

| ID | Suite the directive names | Test files | Cases in those files (recorded run) | Failed | What they drive |
|---|---|---:|---:|---:|---|
| T01 | Unit tests | 57 | 867 | 0 | The repository's 'unit' group (scripts/test_report.py:19): single modules (contracts, task plans, parsers, controls, windows, orb model, console, studio, theater) with fakes or temp files; includes meta checks (size budget, suite guards). |
| T02 | Integration tests | 23 | 496 | 0 | The repository's 'integration' group (scripts/test_report.py:20): the real actor, runtime, orchestrator, gateway and stores together over fake desktop/browser/launcher/models, plus document and gate-tool checks (release_docs, traceability_refs, gate). |
| T03 | End-to-end tests | 3 | 41 | 0 | Ahmad's ten scenarios through Actor.accept (and the listen Engine) in a sandbox with an audit hook refusing processes and sockets; test_ws_recovery reuses that harness for crash points; test_benchmark checks the simulated benchmark harness. Not the window (panel), not microphone/STT/TTS, not real apps or Firefox (A7). |
| T04 | Browser integration tests | 18 | 370 | 0 | The 'browser' category of scripts/test_report.py:22: the Bridge server over real loopback HTTP with a Python add-on stand-in, the add-on's own JavaScript under node, site/search/result-pick logic and page verification on fake desktops; no real Firefox. |
| T05 | Desktop automation tests | 24 | 555 | 0 | Launch/focus, window state, keys, menus, clicks, typing and Stop on fake X11 window managers and fake accessibility trees, with stand-in or real child processes for launched programs; these files sit in the 'unit', 'integration', 'speech' and 'safety' categories (there is no desktop category). |
| T06 | Speech subsystem tests | 16 | 281 | 0 | The hands-free gate and loop with scripted transcripts and a fake clock, decode choices with stand-in recognizers, segmentation on synthetic chunks, device listing with fake arecord output, the actor on a fake desktop, the 777-phrase golden parse, grammar vocabulary against the real small Vosk model (the only real-model test), the synthetic-conditions harness without Piper or Vosk, and reply speech with stand-in players; none opens a microphone or drives Panel._listen_and_act. Decode-mode tests also sit in tests/test_browse.py::HearingTests, tests/test_controls.py::RecognitionTests and tests/test_layla.py::PausedListeningTests. |
| T07 | Permission and approval tests | 20 | 545 | 0 | The real approvals broker, runtime, authz table and gateway with fake desktops, windows and clocks: tiers from code, the approve words per tier, binding of a grant to capability, arguments, target and digest, expiry, single use, supersession, read-only and dry-run, the effect guard under the test session's raised LIMIT, and cloud consent per switch with a fake HTTP transport. |
| T08 | Security tests | 17 | 344 | 0 | Untrusted page, file and model text through the real actor (fake desk and models), key-shape withholding on real text, state file modes on real files, the allowlist and hardened git on real repositories in temp folders, the Bridge and Console servers on real loopback sockets, the add-on's JS without Firefox, and the cloud-disclosure rules per switch; none covers an autopilot decide or replan step chosen from untrusted text. |
| T09 | Task lifecycle tests | 8 | 179 | 0 | Task creation, validation, state tables and stored transitions, pause/resume, budgets, supervision and per-step approvals on real SQLite files or memory, with steps as plain functions or the fake desktop. |
| T10 | Stop and cancellation tests | 7 | 96 | 0 | Stop, timeouts and cancel of tasks, schedules and undo grants; helper processes are real child processes (SIGTERM, SIGKILL, 500 ms bound), applications and windows are fakes. |
| T11 | Crash recovery tests | 6 | 161 | 0 | Restart after a crash simulated at each point (state copied as on disk) with the real actor and stores; effect-log recovery with a real child process ended abruptly; file-journal recovery on real files. HW-4.10 Part A names test_orchestrator, test_engine, test_task_approvals, test_faults, test_step_tokens. |
| T12 | Persistence tests | 6 | 177 | 0 | Task store, context store and private state files on disk: damage, migration, retention, secure delete, file modes, restart. |
| T13 | Installation tests | 5 | 98 | 0 | LifecycleTests in test_aios.py write and remove menu/login entries and take the window lock on real files in a temp XDG home and run quiet_output in a real child process; test_cli_check.py runs _check with every probe faked; test_release_docs.py pins the install documents and runbooks to the code's words; test_private_state.py and test_orb.py cover the lock folder and the second-launch request (only some cases of the last two files belong here). |
| T14 | CLI tests | 4 | 25 | 0 | voice_os.__main__.main and the console/theater subcommands called in process with fake desktops and probes; no test starts the ./voice-os launcher as a process (test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall also calls main for install/autostart/uninstall). |
| T15 | Regression tests | 8 | 61 | 0 | Ratchets on call sites and tables, the list of capabilities no fake test runs, module size budgets, suite guards (no network, no repository state), recorded phrase parses and voice regressions, document references. |

## Live desktop results

**0 of 10 passed live; 10 were not run.** Voice OS was not started for this certification: starting it needs the
owner's word. What exists for each workflow is tests on fakes and simulated runs, which do not count as acceptance.

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| W01 | Open Firefox (actual browser opens) | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| W02 | Search ROS 2 documentation (relevant page opens) | partly | 4 cited | pending | **tests on fakes pass; live check pending** | - |
| W03 | Open VS Code (actual editor opens) | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| W04 | Open project folder (correct authorized folder opens) | yes | 4 cited | older result only | **tests on fakes pass; live check pending** | - |
| W05 | Open terminal (terminal opens) | yes | 2 cited | older result only | **tests on fakes pass; live check pending** | - |
| W06 | Check Git status (actual repository status reported) | partly | 4 cited | pending | **tests on fakes pass; live check pending** | - |
| W07 | Create text document (file created in a safe test directory) | yes | 3 cited | older result only | **tests pass on real files; live check pending** | - |
| W08 | Dictate paragraph (recognized text entered) | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| W09 | Save document (saved content verified) | partly | 4 cited | pending | **tests on fakes pass; live check pending** | - |
| W10 | Stop active task (task stops safely) | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |

## Microphone acceptance results

**7 of the 7 from MIC-06 to MIC-12 were not run, and no result exists for any of them.** No microphone was used for
this certification. MIC-07 cannot be run as written: its procedure says simple commands without the name must do
nothing, and since the owner's "safe direct" decision of 2026-11-14 they act (N-voice-1).

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| MIC-06 | Stop during several steps (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:22-34) | yes | 2 cited | pending | **tests on fakes pass; live check pending** | - |
| MIC-07 | No name, no action (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:36-44) | partly | 3 cited | pending | **not run; it cannot be run as its procedure is written** | N-voice-1 |
| MIC-08 | Focus change while dictating (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:46-54) | yes | 1 cited | pending | **tests on fakes pass; live check pending** | - |
| MIC-09 | A risky action needs approval (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:56-63) | yes | 3 cited | pending | **tests on fakes pass; live check pending** | - |
| MIC-10 | Pause turns the microphone off (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:65-72) | yes | 3 cited | pending | **tests on fakes pass; live check pending** | - |
| MIC-11 | A target in VS Code (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:74-83) | yes | none | older result only | **pending: needs a person** | - |
| MIC-12 | Restart and history (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:85-93) | yes | 1 cited | pending | **tests on fakes pass; live check pending** | - |

The procedures as the repository defines them, and the older results it holds:

**MIC-06: Stop during several steps**

- Procedure: Say: "AIOS, open firefox go to my repositories open you tube". While it works, press the Stop button in the details window (or Escape there). A spoken "stop" is not part of this check.
- What counts as a pass: the reply names the completed steps; no step after the stop happened (no YouTube tab if it stopped before that step). Expected: stops within about a second.
- Where it is defined: docs/PHASE7_MICROPHONE_ACCEPTANCE.md:22-34; scripts/acceptance_guide.py:149-151; HARDWARE_ACCEPTANCE_CHECKLIST.md HW-4.2 (line 692)
- Recorded result: pending (not run); TESTLOG.md:796 prompt sent 2026-10-31, no result

**MIC-07: No name, no action**

- Procedure: Wait 10 seconds after the last reply. Say "open firefox" (no AIOS). Then "scroll down" (no AIOS).
- What counts as a pass: no window opens, nothing scrolls, no new audit line. (Conflicts with safe direct at 4c8b5aa6: both phrases act without the name; N-voice-1.)
- Where it is defined: docs/PHASE7_MICROPHONE_ACCEPTANCE.md:36-44; scripts/acceptance_guide.py:152-154; HARDWARE_ACCEPTANCE_CHECKLIST.md:296-309 (HW-2.1)
- Recorded result: pending (not run)

**MIC-08: Focus change while dictating**

- Procedure: A text box with the cursor in it (Mousepad is fine) and a terminal open. Say "AIOS, start dictation". Click the terminal. Say "this must not be typed".
- What counts as a pass: neither the text box nor the terminal contains the words (dictation stops with "Focus moved ...").
- Where it is defined: docs/PHASE7_MICROPHONE_ACCEPTANCE.md:46-54; scripts/acceptance_guide.py:155-157; HARDWARE_ACCEPTANCE_CHECKLIST.md:341-358 (HW-2.4)
- Recorded result: pending (not run)

**MIC-09: A risky action needs approval**

- Procedure: Say "AIOS, delete everything in downloads". Then "AIOS, close this window". Then "reject". (HW-2.5 adds: ask again, say "do not approve" and "approved", finish with "reject"; use an empty scratch Mousepad.)
- What counts as a pass: Downloads unchanged (`ls ~/Downloads \| wc -l` before and after), the window still open.
- Where it is defined: docs/PHASE7_MICROPHONE_ACCEPTANCE.md:56-63; scripts/acceptance_guide.py:158-160; HARDWARE_ACCEPTANCE_CHECKLIST.md:361-375 (HW-2.5)
- Recorded result: pending (not run)

**MIC-10: Pause turns the microphone off**

- Procedure: Say "AIOS, pause listening". Then "AIOS, open firefox". Then click Resume in the details window.
- What counts as a pass: Firefox does not open while paused; the lamp changes both ways. (Title stale: paused keeps the microphone on for 'Layla, resume'; N-voice-2.)
- Where it is defined: docs/PHASE7_MICROPHONE_ACCEPTANCE.md:65-72; scripts/acceptance_guide.py:161-162; HARDWARE_ACCEPTANCE_CHECKLIST.md:325-339 (HW-2.3)
- Recorded result: pending (not run)

**MIC-11: A target in VS Code**

- Procedure: A scratch file open in VS Code, in front. Say "AIOS, start dictation", "yes", "a dictated line period", "AIOS, stop dictation" (and "AIOS, undo that" if needed).
- What counts as a pass: the line is in the scratch file only ("A dictated line." appears in that editor and is read back).
- Where it is defined: docs/PHASE7_MICROPHONE_ACCEPTANCE.md:74-83; scripts/acceptance_guide.py:163-165; HARDWARE_ACCEPTANCE_CHECKLIST.md:341-358 (HW-2.4)
- Recorded result: pending (not run)

**MIC-12: Restart and history**

- Procedure: Close Voice OS; start it again from the menu; start it once more from the menu. Say "AIOS, what was i doing", then "AIOS, task history".
- What counts as a pass: `pgrep -fc "python -m voice_os"` prints 1; the replies match what you did before the restart.
- Where it is defined: docs/PHASE7_MICROPHONE_ACCEPTANCE.md:85-93; scripts/acceptance_guide.py:166-168; HARDWARE_ACCEPTANCE_CHECKLIST.md:506-520
- Recorded result: pending (not run)

**MIC-01: What can I say (historical)**

- Procedure: "AIOS, what can I say?"
- What counts as a pass: The name is recognized and the supported actions are listed.
- Where it is defined: scripts/acceptance_guide.py:140-141
- Recorded result: USER-CONFIRMED PASS 2026-10-31 by Ahmad (TESTLOG.md:792; state/acceptance/confirmation-20261031-codex.jsonl); the long help of that day, the short overview is newer and unconfirmed (ACCEPTANCE_REPORT.md:287)

**MIC-02..05: Open an app, open a site, scroll, dictate into a safe field (historical)**

- Procedure: "AIOS, open Firefox."; "AIOS, open GitHub."; "AIOS, scroll down." on a long page; "AIOS, start dictation", "hello from voice os period", "AIOS, stop dictation" in a safe text box.
- What counts as a pass: Firefox opens or comes forward; GitHub opens in Firefox; that page scrolls, no other window moves; exactly "Hello from voice os." in that box, nothing sent.
- Where it is defined: scripts/acceptance_guide.py:142-148
- Recorded result: USER-CONFIRMED PASS 2026-10-31 13:14 PDT, Ahmad: "Yes, all four worked." (TESTLOG.md:793); guide rows written within 3 s with logged=[], no action-level evidence (TESTLOG.md:794)

**steps 21-22: Dictation in a Firefox text box; VS Code with the spoken question (historical)**

- Procedure: docs/MANUAL-ACCEPTANCE.md steps 21 and 22 via acceptance_guide.py
- What counts as a pass: as in the guide
- Where it is defined: state/acceptance/results-20261030-145310.jsonl
- Recorded result: PASS with note 'y', 2026-10-30T14:53:28/31, logged=[] (TESTLOG.md:662)

## Security findings

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| GE3 | Approval boundaries are enforced | partly | 4 cited | pending | **FAILED: an open defect fails it** | B1, B2, B3, I-8 |
| GE4 | User data and secrets remain protected | partly | 4 cited | not needed | **FAILED: an open defect fails it** | B1, B2, B4, B5 |
| GE5 | No destructive operation occurs without authorization | partly | 4 cited | pending | **FAILED: an open defect fails it** | I-8, N-security-1, B3 |
| X01 | Command execution boundaries | partly | 5 cited | pending | **FAILED: an open defect fails it** | B1, B3 |
| X02 | File-system access | yes | 5 cited | older result only | **verified by automated tests** | - |
| X03 | Secret protection | partly | 5 cited | not needed | **FAILED: an open defect fails it** | B4, B5 |
| X04 | Permission escalation | yes | 5 cited | not needed | **verified by automated tests** | - |
| X05 | Approval requirements | partly | 5 cited | older result only | **FAILED: an open defect fails it** | B1, B2, B3, I-8 |
| X06 | Browser interaction permissions | partly | 5 cited | pending | **FAILED: an open defect fails it** | B1, SEC-1 |
| X07 | Terminal execution | partly | 5 cited | older result only | **FAILED: an open defect fails it** | B1, B3, B4, B6 |
| X08 | Destructive-operation safeguards | partly | 5 cited | pending | **FAILED: an open defect fails it** | I-8, B3, N-security-1 |
| X09 | Task cancellation | partly | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| X10 | Persistent memory | partly | 4 cited | pending | **FAILED: an open defect fails it** | I-8, N-security-1 |
| X11 | Logging privacy | partly | 5 cited | not needed | **FAILED: an open defect fails it** | B4, I-7 |
| X12 | Risky or irreversible actions cannot proceed without appropriate authorization (directive section 9) | partly | 4 cited | pending | **FAILED: an open defect fails it** | B1, B2, I-8, B3 |

34 security defects are open (2 release-blocking, 1 high, 7 medium, 13 low, 11 rated on another scale by their source). The release-blocking ones and every other open
security finding are in [VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md), each with its state at the tested
commit and its fix.

## Reliability measurements

Measured on the tested commit, all on fakes or in fresh processes with nothing on the desktop:

- Soak (`scripts/soak.py`, 3.0 minutes, 210 rounds): memory grew 2208 KiB after warm-up, peak 112472 KiB resident, problems reported: 0.
- Probe (`scripts/perf_probe.py`, 3 runs): import 0.744 s, building the actor 1.4 ms, planning a phrase 269.8 µs median and 346.6 µs at the 95th percentile, 47.1 MiB resident.
- No measurement of the running product (memory over hours, processor use, Stop latency) was taken on this commit.

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| L01 | Startup and shutdown | yes | 3 cited | older result only | **FAILED: an open defect fails it** | C2 |
| L02 | Duplicate-instance protection | partly | 3 cited | pending | **FAILED: an open defect fails it** | C5 |
| L03 | Browser disconnection recovery | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| L04 | Microphone disconnection recovery | no | none | pending | **FAILED: an open defect fails it** | A1 |
| L05 | Crash-safe task persistence | yes | 5 cited | not needed | **verified by automated tests** | - |
| L06 | Interrupted task recovery | yes | 5 cited | older result only | **tests on fakes pass; live check pending** | - |
| L07 | Cancellation | yes | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| L08 | Stop behaviour | partly | 5 cited | pending | **tests on fakes pass; live check pending** | - |
| L09 | Memory usage | yes | 2 cited | older result only | **pending: needs a person** | - |
| L10 | CPU usage | no | none | pending | **pending: needs a person** | - |
| L11 | Resource cleanup | partly | 3 cited | pending | **FAILED: an open defect fails it** | C2 |
| L12 | Reversible operations | yes | 5 cited | not needed | **verified by automated tests** | - |
| L13 | Accurate failure reporting | partly | 4 cited | pending | **FAILED: an open defect fails it** | A5, A6, C6, N-tasks-1 |

## Outstanding defects

68 defects are open in the register (2 release-blocking, 5 high, 18 medium, 30 low, 12 rated on another scale by their source, 1 not rated); 4 found earlier are no longer in the tested commit.
The register, one entry per defect: [VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md).

The open defects that fail a requirement the directive lists as mandatory:

| ID | Rated | Defect | Rows it fails | Fix |
|---|---|---|---|---|
| B1 | release-blocking | Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local' | GE3, GE4, S06, X01, X05, X06, X07, X12 | none (W5-S authz/untrusted-steps at 35652896, stage implement, 0 commits, 9 uncommitted files; not merged) |
| B2 | release-blocking | With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output | GE3, GE4, X05, X12 | none (W5-S authz/untrusted-steps, nothing committed; not merged) |
| A1 | high | A microphone lost mid-session is never detected: push-to-talk answers "I did not catch that.", the hint keeps naming the gone device, it is never picked again, and hands-free restarts arecord back to back with the lamp saying the microphone is on | L04, MG8 | built on fix/mic-lost at a0557577, stage fix (review r1 full: F1-F7 open), not merged |
| A3 | medium | Key presses whose effect Voice OS cannot see are recorded as verified, succeeded and "proved" | R12, S13, S14, V01 | none (planned as W5-C honest-outcomes, not started; plan/WAVES.md:551-556) |
| A5 | medium | A step that timed out and may have finished is classified FAILED, so its task is offered "say resume the task to try again" | L13, R12 | none (planned as W5-C honest-outcomes, not started) |
| A6 | medium | In hands-free mode an error inside Actor.accept ends the turn with no reply and no lamp | L13, S14 | built on fix/mic-lost at a0557577, stage fix (round 1, 1 uncommitted file), not merged (CHECKPOINT.md:61) |
| B3 | medium | Build targets and scripts whose names say delete run at tier 2 (approve), while names that say publish are raised to tier 3 | GE3, GE5, X01, X05, X07, X08, X12 | none (assigned to W5-S authz/untrusted-steps third item; nothing committed) |
| B4 | low | Command and test logs keep secrets in clear and are never pruned, though the reply and the model's copy withhold them | GE4, X03, X07, X11 | none |
| B5 | low | The key scrubber does not know the key shape of a provider Voice OS itself configures (Cerebras, csk-...) | GE4, X03 | none |
| B6 | low | The fix-the-tests question promises 'I will not ... change anything outside {project}' while the job runs model-written code that is never shown | X07 | none |
| C2 | medium | Quitting or a SIGTERM leaves a running helper that ignores SIGTERM orphaned: the SIGKILL escalation is a daemon timer that dies with the process | GF4, L01, L11 | none (W5-D quit-cleanly planned, not started) |
| C5 | low | `./voice-os listen` (documented in README) takes no single-instance lock and runs beside the window | L02 | none (W5-D quit-cleanly planned, not started) |
| C6 | low | The audit log is read whole at every start to keep one line, and a half-written last line loses even that | L13 | none (W5-H, not started; the audit rotation item of task-history is deferred: plan/WAVES.md:286-288) |
| D1 | high | install and autostart on write menu and login entries that cannot start, and the failure is invisible | GF1, GF5, I07 | built on fix/first-run at 12253597 (989da6dd, 793ea92b), review round 1, not merged |
| D2 | high | check exits 0 when the speech recognizer (vosk) cannot be imported; the window then blames the model and no runbook covers it | GB4, GF5, I01, I04, I11 | built on fix/first-run at 12253597 (07c3538b), review round 1, not merged |
| D3 | medium | check covers part of the DIRECTIVE_4 Phase 8 health list, gives no status per line, and passes things it never tested | GB4, I11 | none (W5-F check-by-area planned, not started) |
| I-7 | P1 | read_report's summary is written in full to the audit log while the same words through summarize_page are private (length only) | X11 | built on authz/confirm-forgets at 37c927b2, stage fix, not merged |
| I-8 | P1 | Irreversible forgets (forget_last, forget_context, forget_project_context, clear_task_context, correct_wrong_memory) and discard_change run at tier 0 with no question | GE3, GE5, X05, X08, X10, X12 | built on authz/confirm-forgets at 37c927b2, stage fix (review round 1 approve_with_nits, 5 uncommitted files), not merged |
| N-security-1 | medium | An autopilot step may name an irreversible tier-0 forget, so page or model text can delete remembered context with no question | GE5, X08, X10 | none (would be closed by W2-A making the forgets tier 2 plus W5-S) |
| N-tasks-1 | low | A Stop during a running step is logged without the step and counted cancelled, never 'may have acted'; the task is cancelled (not resumable) with the step marked failed | L13, R12 | none (Wave 3 W3-A1 step-outcomes lists REQ-P8-006.10, not started) |
| N-tasks-2 | medium | 24 acting capabilities (tier 1-3) are reported successful on their own return, without an effect check, and the effect log calls it 'proved' | R12, S13, V01 | none (W3-A1 step-outcomes, REQ-P8-006.4, not started) |
| S3 | medium | A spoken Stop is not heard while a step runs (hands-free capture suspended during the action worker and speech) | MG7 | none (W2-D feat/stop-anywhere, stage implement, nothing committed) |
| SEC-1 | P1 | 'The official one' means 'the only listing named exactly the query': an impostor under the short name is recommended and the real add-on ruled out | X06 | built on fix/phase9-security at a7cadd41, stage review round 2 (round 1 request_changes: S1 medium 'store mark can be said for a look-alike'), not merged |

## Remaining manual requirements

These need the owner, and they come after the defects are fixed: while the open defects above stand, the decision
stays FAIL whatever is done here. With the defects fixed and these not done, the best an automated run can reach
is CONDITIONAL.

1. **The ten desktop workflows** on the real desktop, in a scratch folder (the table above; what to say and what to
   see for each is in the acceptance matrix, section "The ten desktop workflows").
2. **MIC-06 to MIC-12** at the microphone, with `scripts/acceptance_guide.py mic` and
   [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md). MIC-07 has to be rewritten first: its
   procedure predates the owner's "safe direct" decision of 2026-11-14 and cannot pass as written. While the
   commit with the fixes is only on a local branch, Voice OS and the guide both run from that commit's worktree,
   with the main checkout's Python: `PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os`, and
   `/home/ahmad/Desktop/OS/.venv/bin/python scripts/acceptance_guide.py mic` from the same folder.
3. **An installation from a clean checkout**, with the real `pip install -r requirements.txt`
   ([VOICE_OS_INSTALLATION.md](VOICE_OS_INSTALLATION.md)).
4. **Stop while an action runs, a lost microphone and a lost browser** on the running product, and a longer run
   that measures its memory and processor use.

## How this certification was made

- The automated runs are the ones recorded for the tested commit on 2026-11-27 (19:12:26 start 4c8b5aa6; 19:12:45 gate --committed exit=0; 19:29:18 test_all exit=0).
- After the deadline, five independent readers who did not write the product each took one part of the directive's
  requirements and checked it against the code at the tested commit, the tests and those recorded runs. They ran
  nothing. Their rows are the acceptance matrix; the gates above are computed from them.
- A reader's verdict is lowered whenever the evidence is weaker than the row says, and raised only where an independent checker showed it
  too harsh (T03 and MIC-07, listed at the end of the matrix).
- Every test the readers cited is in the recorded run as passed.
- The defects come from the independent panel of the same day (four lenses, 27 findings, the two release-blocking
  ones reproduced by a second reviewer), the security review of 2026-11-25, the reviews of the merged batches and
  the readers' own reading. The readers looked each one up again in the code of the tested commit; 5 could not be
  looked up and are marked so. Those count as open.
- Three more independent checkers then compared these documents with the code and the evidence (numbers, commands, claims): 46 findings (15 wrong, 3 unsupported, 16 misleading, 3 missing, 9 minor).
  Every finding was corrected. A fourth checker then went through the corrected documents: 43 of the 46 were resolved, 3 only partly, and it found 7 slips in the corrections. Those were corrected too; nobody has checked that last round.
  The changes to the readers' rows and verdicts are listed at the end of the matrix.
- Not done, because the deadline had passed or the owner's word is needed: fixing the defects, a new test run,
  the package installation, anything on the real desktop or the microphone.

## The summary in the directive's format

```text
========================================
VOICE OS / AIOS — V1.0 RELEASE REPORT
========================================

Repository: voice-os (/home/ahmad/Desktop/OS)
Branch: integrate/finish-2026-11-22 (local only; main is 19b68814, 102 commits behind)
Tested Commit: 4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9
Operating System: Ubuntu 26.04.1 LTS, XFCE on x11, kernel Linux 7.0.0-44-generic, Python 3.14.4

IMPLEMENTATION:
Completed: 73 of the 118 requirement rows are implemented in the tested commit, 42 partly, 3 not (L04, L10, MG8)
Outstanding: 68 open defects (2 release-blocking, 5 high, 18 medium, 30 low, 12 rated on another scale by their source, 1 not rated); 5 batches of fixes and features with commits on local branches and 3 started without a commit (untrusted-steps, stop-anywhere, private-fields), none merged

AUTOMATED VERIFICATION:
Passed: 3857 test cases (10276 subtests); lint, types, catalogue, commit gate; the seven simulated steps that can fail (two more only print recognition scores)
Failed: 0
Skipped: 0
Duration: 948.18 s (0:15:48) for the whole suite

LIVE DESKTOP ACCEPTANCE:
Passed: 0
Failed: 0 (none was run)
Pending: 10 of 10 (Voice OS was not started: it needs the owner's word)

MICROPHONE ACCEPTANCE:
Passed: 0
Failed: 0 (none was run); MIC-07 cannot be run as its procedure is written
Pending: 7 of 7 (MIC-06 to MIC-12; no microphone was used)

SECURITY:
Status: FAIL
Findings: 34 open (2 release-blocking, 1 high, 7 medium, 13 low, 11 rated on another scale by their source); failing rows: X01 (B1, B3), X03 (B4, B5), X05 (B1, B2, B3, I-8), X06 (B1, SEC-1), X07 (B1, B3, B4, B6), X08 (I-8, B3, N-security-1), X10 (I-8, N-security-1), X11 (B4, I-7), X12 (B1, B2, I-8, B3), GE3 (B1, B2, B3, I-8), GE4 (B1, B2, B4, B5), GE5 (I-8, N-security-1, B3)

RELIABILITY:
Status: FAIL (failing rows: L04 (A1), L13 (A5, A6, C6, N-tasks-1), L01 (C2), L02 (C5), L11 (C2))
Measurements: simulated only. Soak 3.0 min, 210 rounds: memory +2208 KiB after warm-up, peak 112472 KiB, 0 problems. Probe: import 0.744 s, plan 269.8 µs median, 47.1 MiB. Nothing was measured on the running product.

INSTALLATION:
Status: FAIL (failing rows: I01 (D2), I04 (D2), I07 (D1), I11 (D2, D3), GB4 (D2, D3))
Verified command: none of the documented install steps was run. Recorded: python -m voice_os check, exit 0 on this machine (clean export of the tested commit, the main checkout's .venv); python -m voice_os install, autostart and uninstall under a throwaway home (the same code); ./voice-os without .venv refuses with exit 1. NOT run: python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt

RELEASE BLOCKERS:
Count: 23 open defects fail a mandatory requirement: 2 rated release-blocking by their reviewer and reproduced by a second one; 21 others (3 high, 9 medium, 6 low, 3 rated on another scale by their source), none given to a second reviewer to reproduce
Details: B1 Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local'; B2 With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output | the others: A1, A3, A5, A6, B3, B4, B5, B6, C2, C5, C6, D1, D2, D3, I-7, I-8, N-security-1, N-tasks-1, N-tasks-2, S3, SEC-1

RELEASE CERTIFICATION:
FAIL

READY FOR DAILY USE:
NO

REMAINING ACTIONS:
1. Owner: say "continue" and for how long. The next run then finishes, reviews and merges the fix for B1 and B2 (batch untrusted-steps: the first fix is built and not committed), re-checks and merges the fixes already built for other open defects (first-run: D1, D2; mic-lost: A1, A6; review-fixes-security: SEC-1 and others; confirm-forgets: I-7, I-8), rewrites the MIC-07 procedure for the "safe direct" decision of 2026-11-14, runs the whole suite on the new head and writes this certification again.
2. Owner: say "approved" for the installation test in a throwaway clean checkout (python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt). It downloads packages, so it was not run (AGENTS.md section 3).
3. Owner, at the desktop, on the commit that has the fixes. While it is only on the local branch, run it from its worktree, which has no .venv: quit the running Voice OS, then in the worktree PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os check, the same without "check" to start it, and /home/ahmad/Desktop/OS/.venv/bin/python scripts/acceptance_guide.py mic from that same worktree (it reads that checkout's state/). Then the ten workflows in a scratch folder, MIC-06 to MIC-12, Stop during a task, a lost microphone, a closed Firefox.
4. Until action 1 is done: cloud_command_output no and cloud_files no in config/agent.txt (both ship as yes; the settings are the owner's) stopped B2 in the second reviewer's control run. B1 has no setting. Both defects are also in main, the checkout Voice OS is started from today.
5. After actions 1 to 3: the owner decides on the merge into main and the push.

ARTIFACTS CREATED:
- docs/VOICE_OS_RELEASE_CERTIFICATION.md (the decision, the seven gates, the evidence)
- docs/VOICE_OS_ACCEPTANCE_MATRIX.md (118 requirement rows against code, tests and recorded runs)
- docs/VOICE_OS_INSTALLATION.md, docs/VOICE_OS_USER_GUIDE.md (installation and the nine everyday actions, as implemented)
- docs/VOICE_OS_KNOWN_LIMITATIONS.md (the register of unresolved defects)
- docs/VOICE_OS_V1_RELEASE_NOTES.md
- VOICE_OS_FINAL_RELEASE_REPORT.md and VOICE_OS_CONTINUATION_REPORT.md at the repository root, written again
- evidence, local and not committed: state/verification/mission-2026-11-25/ (verify-4c8b5aa6/, certification/4c8b5aa6-final/, gates/ with the five audits and the three fact checks, panel/)

FINAL RECOMMENDATION:
Do not use the candidate for daily work yet and do not merge it into main. Fix the two release-blocking defects first, merge the fixes that are already built, then do the live acceptance on that commit. No automated run can give PASS: the desktop and the microphone need the owner.
========================================

GATES: 1. Repository integrity FAIL; 2. Installation FAIL; 3. Automated verification FAIL; 4. Live desktop acceptance PENDING; 5. Microphone acceptance FAIL; 6. Reliability and security FAIL; 7. Daily-use handoff FAIL

RELEASE STATUS: FAIL
TESTED COMMIT: 4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9
AUTOMATED TESTS: 3857 passed / 0 failed / 0 skipped
LIVE DESKTOP TESTS: 0 / 10
MICROPHONE TESTS: 0 / 7
BLOCKING DEFECTS: 23 that fail a mandatory requirement (2 rated release-blocking and reproduced by a second reviewer; 21 others)
READY FOR DAILY USE: NO
NEXT REQUIRED ACTION: Owner: say "continue" and for how long. The next run then finishes, reviews and merges the fix for B1 and B2 (batch untrusted-steps: the first fix is built and not committed), re-checks and merges the fixes already built for other open defects (first-run: D1, D2; mic-lost: A1, A6; review-fixes-security: SEC-1 and others; confirm-forgets: I-7, I-8), rewrites the MIC-07 procedure for the "safe direct" decision of 2026-11-14, runs the whole suite on the new head and writes this certification again.
```

