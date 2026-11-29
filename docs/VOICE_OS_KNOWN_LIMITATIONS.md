# Voice OS known limitations and the register of unresolved defects

> **Superseded on 2026-11-28.** This document describes commit `4c8b5aa6` as certified on 2026-11-27 and is kept as the
> record of that certification. The current state of every requirement, the known limits and the release status are in
> [VOICE_OS_SYSTEM_SPECIFICATION.md](VOICE_OS_SYSTEM_SPECIFICATION.md) and
> [VOICE_OS_RELEASE_REPORT.md](VOICE_OS_RELEASE_REPORT.md).

Written 2026-11-27 23:02 MST for the owner's certification directive of 2026-11-27. Tested commit: `4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9`
(local branch `integrate/finish-2026-11-22`, version 1.0.0). Release decision for that commit: **FAIL**
([VOICE_OS_RELEASE_CERTIFICATION.md](VOICE_OS_RELEASE_CERTIFICATION.md)).

This page lists what is known to be wrong or unproven in the tested commit. What the product does not try to do
by design is in [KNOWN_LIMITS.md](KNOWN_LIMITS.md); this page does not repeat it.

## Summary

- Defects in the register: 72. Still open: 68 (2 release-blocking, 5 high, 18 medium, 30 low, 12 rated on another scale by their source, 1 not rated). No longer in the tested commit: 4.
- Besides them, 22 low or informational notes of the reviews of the four batches merged on 2026-11-27 are open
  (the table near the end).
- "Release-blocking" and the other ratings are the ratings of the reviewer who found the defect.
- "Requirements it fails" names the rows of [VOICE_OS_ACCEPTANCE_MATRIX.md](VOICE_OS_ACCEPTANCE_MATRIX.md) whose verdict is
  FAILED because of the defect. "It also bears on" names rows the reader connected it with, whose verdict does
  not rest on it.
- A fix that is "built, not merged" is on a local branch and is **not** in the tested commit.
- Where an entry cites `VOICE_OS_RELEASE_CERTIFICATION.md` with a line number, it means the edition of 17:27 that is
  in the tested commit (`git show 4c8b5aa6:docs/VOICE_OS_RELEASE_CERTIFICATION.md`), which the new one replaces.
- No row of the acceptance matrix was verified live on the tested commit.

## Release-blocking

### B1: Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local'

- Found by: independent panel, lens B, on `35652896`, reproduced by a second reviewer (`src/voice_os/autopilot.py:891`)
- State: still in the tested commit. git diff 35652896 4c8b5aa6 -- src/ is empty; read src/voice_os/autopilot.py:864-914 (_decide) and :785-820 (_replan) at 4c8b5aa6: steps admitted only by read_steps/check_step, goal_problems and summary_file_problems; stepcheck.py:43-91 checks shape, allowlist and tier only. (Looked up by 3 readers: tasks, controllers, security.)
- Requirements it fails: GE3, GE4, S06, X01, X05, X06, X07, X12
- Fix: none (W5-S authz/untrusted-steps at 35652896, stage implement, 0 commits, 9 uncommitted files; not merged)
- Until it is fixed: No setting stops it. With the shipped `autonomy auto`, any request the fixed commands do not understand goes to the autopilot when a model is ready, not only `autopilot <goal>`. `autonomy plan` makes every model plan wait for `approve`, but after that one approve a decided step still ran the page's command and search (the second reviewer's third case). Until the fix is merged, do not let Voice OS read a page or a file you do not trust while a model is ready.

### B2: With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output

- Found by: independent panel, lens B, on `35652896`, reproduced by a second reviewer (`src/voice_os/consent.py:74`)
- State: still in the tested commit. Read src/voice_os/consent.py:60-95 at 4c8b5aa6: run_command and cli_answer are only in the OUTPUT kind; FILES list has no command; config/agent.txt ships cloud_command_output yes (per refute-B2). tests/test_autopilot_private_text.py:479-487 pins the behaviour.
- Requirements it fails: GE3, GE4, X05, X12
- Fix: none (W5-S authz/untrusted-steps, nothing committed; not merged)
- Until it is fixed: Set both `cloud_command_output no` and `cloud_files no` in `config/agent.txt` (both ship as `yes`): with both off, the second reviewer's control run sent nothing. `cloud_command_output no` alone, with `cloud_files yes`, was not tested. The price: with `cloud_command_output no` no command output, test failures included, goes to a cloud model. The settings are the owner's to change. The text leaves only in the autopilot's rounds with a cloud model; a spoken `run command …` without the autopilot sent nothing.

## High

### A1: A microphone lost mid-session is never detected: push-to-talk answers "I did not catch that.", the hint keeps naming the gone device, it is never picked again, and hands-free restarts arecord back to back with the lamp saying the microphone is on

- Found by: independent panel, lens A, on `820742e3`; also lens C (C1) (`src/voice_os/panel.py:1018`)
- State: still in the tested commit. Read at 4c8b5aa6: listen.py:152-168 record_utterance returns segment() of an empty stream -> b''; handsfree.py:427-428 returns 'silence' with no sleep; handsfree.py:444-450 run() loops; panel.py:1116 picks the device once, 1168-1176 _start_hands_free never re-picks.
- Requirements it fails: L04, MG8
- Fix: built on fix/mic-lost at a0557577, stage fix (review r1 full: F1-F7 open), not merged

### A2: The terminal and multi-step requests DIRECTIVE_4 Phases 5 and 6 name do not run as worded; opening a terminal in a folder and copying a file have no capability, and KNOWN_LIMITS does not say so

- Found by: independent panel, lens A, on `820742e3` (`src/voice_os/ptt.py:756`)
- State: partly still in the tested commit. Documentation half fixed: commit b655ebb2 'docs(known-limits): name the directive's everyday requests that have no capability (A2)' is in 4c8b5aa6; docs/KNOWN_LIMITS.md:49-60 and :141-151 now name them. Capability half still absent: apps.py:37-49 passes no working folder to xfce4-terminal; controls.py:414-415 PROJECT_CHANGES phrases do not include 'check the git status'; docs/CAPABILITIES.md has no copy capability.
- Requirements it fails: none
- Fix: Documentation: merged as b655ebb2. Capabilities: none (planned W5-H in plan/WAVES.md:565, not started).

### D1: install and autostart on write menu and login entries that cannot start, and the failure is invisible

- Found by: independent panel, lens D, on `820742e3` (`src/voice_os/__main__.py:166`)
- State: still in the tested commit. src/voice_os/__main__.py:166-187 and src/voice_os/lifecycle.py:87-127 at 4c8b5aa6 have no check of ROOT/.venv/bin/python; voice-os:4-7 exits before any log; git diff 820742e3..4c8b5aa6 of these files is empty; reproduced by certification/e153b9ea-idle/install-isolated.txt steps 1-3. It is reached when the install is run another way than through the launcher, or when `.venv` is removed afterwards: `./voice-os install` itself is refused without `.venv` (fact check, commands C1).
- Requirements it fails: GF1, GF5, I07
- Fix: built on fix/first-run at 12253597 (989da6dd, 793ea92b), review round 1, not merged

### D2: check exits 0 when the speech recognizer (vosk) cannot be imported; the window then blames the model and no runbook covers it

- Found by: independent panel, lens D, on `820742e3` (`src/voice_os/__main__.py:361`)
- State: still in the tested commit. src/voice_os/__main__.py:361-418 at 4c8b5aa6 imports gi and pyatspi but never vosk; stt.py:102 imports vosk lazily; vosk/__init__.py dlopens libvosk.so at import; panel.py:1107-1114; docs/runbooks/README.md table has no row for 'did not load' (Looked up by 2 readers: voice, install.)
- Requirements it fails: GB4, GF5, I01, I04, I11
- Fix: built on fix/first-run at 12253597 (07c3538b), review round 1, not merged

### S1: No safety property has been shown on the live desktop: Stop, approvals, rejection, changed targets, rollback, the Bridge

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:80
- State: still in the tested commit. docs/HARDWARE_ACCEPTANCE_CHECKLIST.md at 4c8b5aa6: HW-4.x and HW-5.x tables 'pending (not run)' (e.g. :720, :747); certification/4c8b5aa6-final/ holds only simulated steps.
- Requirements it fails: none. It also bears on: GE3, GE5, X05, X06, X08, X09, X12
- Fix: none (needs the owner's live sitting)

## Medium

### A3: Key presses whose effect Voice OS cannot see are recorded as verified, succeeded and "proved"

- Found by: independent panel, lens A, on `820742e3` (`src/voice_os/keyactions.py:1077`)
- State: still in the tested commit. keyactions.py:1076-1079 returns True 'is still in front; the effect of the keys is not visible to Voice OS' and True 'another window came to the front'; authgate.py:1488-1490 writes verification='proved' for any ok; contracts.py:575-576 verified True -> SUCCEEDED; git diff --stat 820742e3 4c8b5aa6 empty for these files. (Looked up by 2 readers: tasks, controllers.)
- Requirements it fails: R12, S13, S14, V01
- Fix: none (planned as W5-C honest-outcomes, not started; plan/WAVES.md:551-556)

### A4: scripts/acceptance_auto.py (test_all's voice_auto step) always exits 0: the dry-run plan is never compared with the expected capabilities, though test_all.sh says the step fails on a wrong plan

- Found by: independent panel, lens A, on `820742e3` (`scripts/acceptance_auto.py:154`)
- State: still in the tested commit. `scripts/acceptance_auto.py` ends its main() in an unconditional `return 0` at the tested commit, so the voice_auto step cannot fail on a wrong plan; `scripts/voice_eval.py` ends the same way. The reader had left this one unchecked. (Fact check, claims C2.)
- Requirements it fails: none
- Fix: built on fix/first-run at 12253597, stage review, not merged

### A5: A step that timed out and may have finished is classified FAILED, so its task is offered "say resume the task to try again"

- Found by: independent panel, lens A, on `820742e3` (`src/voice_os/runtime.py:959`)
- State: still in the tested commit. runtime.py:956-959 returns evidence 'outcome unknown after its time limit'; contracts.py:78-90 _UNCONFIRMED does not contain it, so classify (contracts.py:565-579) gives FAILED; orchestrator.py:335-342 then offers the resume and :299-313 may retry an idempotent tier 0/1 step.
- Requirements it fails: L13, R12
- Fix: none (planned as W5-C honest-outcomes, not started)

### A6: In hands-free mode an error inside Actor.accept ends the turn with no reply and no lamp

- Found by: independent panel, lens A, on `820742e3` (`src/voice_os/panel.py:1244`)
- State: still in the tested commit. panel.py:1244-1245 at 4c8b5aa6: 'except Exception as exc: print(str(exc), file=sys.stderr)' with said left '' and no audit record, so outcome_lamp gives '' and the resting line is shown (panel.py:1248-1255). (Looked up by 2 readers: voice, tasks.)
- Requirements it fails: L13, S14
- Fix: built on fix/mic-lost at a0557577, stage fix (round 1, 1 uncommitted file), not merged (CHECKPOINT.md:61)

### A7: No test drives the window's composition root; the end-to-end scenarios say they compose the actor "as the window composes it" but leave out its screen reader, browser planner, browser capabilities and models

- Found by: independent panel, lens A, on `820742e3` (`tests/test_e2e_scenarios.py:326`)
- State: still in the tested commit. tests/test_e2e_scenarios.py:325-337 at 4c8b5aa6: docstring 'An actor composed as the window composes it' and Actor(...) without capabilities/planner/screen/models; no change to the file since 820742e3. (Looked up by 3 readers: voice, tasks, controllers.)
- Requirements it fails: none. It also bears on: T03
- Fix: none (planned as W5-G composition-root-test, not started)

### B3: Build targets and scripts whose names say delete run at tier 2 (approve), while names that say publish are raised to tier 3

- Found by: independent panel, lens B, on `35652896` (`src/voice_os/commands.py:113`)
- State: still in the tested commit. Read src/voice_os/commands.py:113 _PUBLISHES = ('publish', 'push', 'deploy', 'release', 'upload') and :286-300 _named_effect at 4c8b5aa6: no delete words.
- Requirements it fails: GE3, GE5, X01, X05, X07, X08, X12
- Fix: none (assigned to W5-S authz/untrusted-steps third item; nothing committed)

### C2: Quitting or a SIGTERM leaves a running helper that ignores SIGTERM orphaned: the SIGKILL escalation is a daemon timer that dies with the process

- Found by: independent panel, lens C, on `820742e3` (`src/voice_os/cancel.py:163`)
- State: still in the tested commit. src/voice_os/cancel.py:153-167 at 4c8b5aa6 (threading.Timer, daemon=True); panel.py:1397-1409 _on_destroy does not wait; file unchanged since 820742e3 (Looked up by 3 readers: tasks, controllers, install.)
- Requirements it fails: GF4, L01, L11
- Fix: none (W5-D quit-cleanly planned, not started)

### D3: check covers part of the DIRECTIVE_4 Phase 8 health list, gives no status per line, and passes things it never tested

- Found by: independent panel, lens D, on `820742e3` (`src/voice_os/__main__.py:380`)
- State: still in the tested commit. _check at 4c8b5aa6 (__main__.py:374 tool list has no wmctrl or xprop; no Bridge, state/ or running-instance line; desktop_session_line is a warning; microphones listed with arecord -l only)
- Requirements it fails: GB4, I11
- Fix: none (W5-F check-by-area planned, not started)

### D4: There is no ordered install procedure; creating the .venv and getting the models need knowledge the user documents only hint at

- Found by: independent panel, lens D, on `820742e3` (`README.md:810`)
- State: partly still in the tested commit. README.md:76-149 at 4c8b5aa6 has the ordered procedure; still never tried on a clean machine (README.md:79-80), the dictation model has no download address and the small model's is 'not checked' (docs/runbooks/speech-model-missing.md:42-50), and the launcher's message still uses relative paths (voice-os:5)
- Requirements it fails: none
- Fix: merged as e153b9ea (docs-first-run, f94f1150) in part

### D5: USER_GUIDE's Status and Layla sections describe an old branch, with failing tests and a pending live build, as the current state

- Found by: independent panel, lens D, on `820742e3` (`docs/USER_GUIDE.md:10`)
- State: partly still in the tested commit. docs/USER_GUIDE.md:8-24 now describes 820742e3 with no counts (fixed); README.md:19-21 still says the code described is 250b2449 (also docs-first-run review r1 C5)
- Requirements it fails: none
- Fix: merged as e153b9ea (docs-first-run, b0c51018) for USER_GUIDE; README sentence not changed

### N-security-1: An autopilot step may name an irreversible tier-0 forget, so page or model text can delete remembered context with no question

- Found by: own reading (security slice auditor)
- State: still in the tested commit. src/voice_os/stepcheck.py:43-91 check_step accepts any phrase the fixed planner turns into one registered step with tier < 4 (no effect or category filter); docs/CAPABILITIES.md:47 'forget_context \| 0 \| persistent-memory \| memory \| no' with example phrase 'forget the context (0)'; grep of autopilot.py, taskplan.py, stepcheck.py finds no exclusion of memory capabilities from model steps; B1 shows decided tier-0 steps run unasked. Not executed (rule 2).
- Requirements it fails: GE5, X08, X10
- Fix: none (would be closed by W2-A making the forgets tier 2 plus W5-S)

### N-tasks-2: 24 acting capabilities (tier 1-3) are reported successful on their own return, without an effect check, and the effect log calls it 'proved'

- Found by: own reading; documented in docs/KNOWN_LIMITS.md:115-116 (p7-p8 REQ-P8-006.4)
- State: still in the tested commit. docs/CAPABILITIES.md at 4c8b5aa6 parsed: 67 self_reported, 28 of them with effects other than none (e.g. use_option tier 2, install_option tier 3, open_here, propose_change); tests/test_c0_ratchets.py:688 pins 24 at tier >= 1; authgate.py:1488-1489 writes 'proved' for any ok; contracts.py:575 SUCCEEDED for any verified True.
- Requirements it fails: R12, S13, V01
- Fix: none (W3-A1 step-outcomes, REQ-P8-006.4, not started)

### N-voice-1: MIC-07's procedure and pass criterion contradict the code: 'open firefox' and 'scroll down' said without the name act at 4c8b5aa6 (safe direct)

- Found by: own reading (voice auditor)
- State: still in the tested commit. docs/PHASE7_MICROPHONE_ACCEPTANCE.md:40-43 'Say: "open firefox" (no AIOS). Then "scroll down" (no AIOS)... Pass: no window opens, nothing scrolls, no new audit line'; same in scripts/acceptance_guide.py:152-154 and HARDWARE_ACCEPTANCE_CHECKLIST.md:296-305. Code: handsfree.py:3-7 and 143-180 direct(), handsfree.py:364-367 Gate.admit returns the text for a direct phrase; tests/test_handsfree.py:125-133 asserts ('open firefox','open firefox') and ('scroll down','scroll down') are admitted (passed in junit). The MIC docs were last changed 2026-11-11 (6a35376f); safe direct landed 2026-11-15 (3ce660d9, 4ecb8252).
- Requirements it fails: none. It also bears on: MIC-07
- Fix: none

### S2: Stop-to-last-effect latency never measured live (target < 500 ms)

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:81
- State: still in the tested commit. No live measurement in certification/4c8b5aa6-final/ (perf.json measures import, actor and plan times only); tests/test_cancel_safety.py asserts < 0.5 s on real child processes, not on the desktop.
- Requirements it fails: none. It also bears on: X09
- Fix: none

### S3: A spoken Stop is not heard while a step runs (hands-free capture suspended during the action worker and speech)

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:82
- State: still in the tested commit. docs/KNOWN_LIMITS.md:98 and docs/SYSTEM_DESIGN_CURRENT.md:138 at 4c8b5aa6 still say so; W2-D stop-anywhere (orb Stop, voice-os stop) has no commits.
- Requirements it fails: MG7. It also bears on: X09
- Fix: none (W2-D feat/stop-anywhere, stage implement, nothing committed)

### S4: The effect guard is off in the running product: an effect reached outside the gateway is not refused

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:83
- State: still in the tested commit. src/voice_os/authgate.py:718 LIMIT = 'off'; __main__.py:289-292 and the panel call authgate.limit(guard_setting()); config/agent.txt has no effect_guard line (grep), so read_guard gives 'off'.
- Requirements it fails: none. It also bears on: GE3
- Fix: none (owner's decision on the guard mode)

### S6: Synchronous trail writes before the effect, up to 0.2 s when the trail lock is busy, on a path Stop also needs (Pipelines._lock)

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:85
- State: partly still in the tested commit. Observation writes are off the effect path (b65eb86c 'observes off the effect's path'; tests/test_effect_guard.py::ObserveContainmentTests passed), but the pipeline's own continuation write still runs under Pipelines._lock (agentpipes.py:312-336, = R7).
- Requirements it fails: none
- Fix: observation half merged as b65eb86c; pipeline half (R7) built on fix/phase9-security at a7cadd41, not merged

### S8: 'Live' ignores the grant's expiry and the step's time limit, so an overdue worker's effects read as granted

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:87
- State: still in the tested commit. src/voice_os/authgate.py:1355-1357 at 4c8b5aa6: live() = active and no Stop since and not revoked; no expiry or time-limit test.
- Requirements it fails: none
- Fix: built on fix/phase9-security at a7cadd41 (guard readiness (a)), not merged

## Low

### B4: Command and test logs keep secrets in clear and are never pruned, though the reply and the model's copy withhold them

- Found by: independent panel, lens B, on `35652896` (`src/voice_os/commands.py:641`)
- State: still in the tested commit. Read src/voice_os/commands.py:636-642 (handle.write of the raw output) and src/voice_os/devtools.py:283 at 4c8b5aa6; no pruning code for state/commands found (grep keep/prune/unlink in commands.py).
- Requirements it fails: GE4, X03, X07, X11
- Fix: none

### B5: The key scrubber does not know the key shape of a provider Voice OS itself configures (Cerebras, csk-...)

- Found by: independent panel, lens B, on `35652896` (`src/voice_os/files.py:105`)
- State: still in the tested commit. Read src/voice_os/files.py:105-114 at 4c8b5aa6: no csk- pattern; the sk- pattern has the look-behind (?<![A-Za-z0-9]) so 'csk-' does not match; llm.py:124 configures Provider('cerebras', ..., 'CEREBRAS_API_KEY').
- Requirements it fails: GE4, X03
- Fix: none

### B6: The fix-the-tests question promises 'I will not ... change anything outside {project}' while the job runs model-written code that is never shown

- Found by: independent panel, lens B, on `35652896` (`src/voice_os/autofix.py:49`)
- State: still in the tested commit. Read src/voice_os/autofix.py:44-51 at 4c8b5aa6: the sentence is unchanged.
- Requirements it fails: X07
- Fix: none

### BC-S2: (unconfirmed browser behaviour) The add-on's challenge, poll and result fetches do not set credentials: 'omit'

- Found by: state/verification/mission-2026-11-25/bridge-challenge/review-r1-security.json (S2; batch merged as b1741c3b)
- State: still in the tested commit. grep 'credentials' browser-extension/voice-os-bridge/background.js at 4c8b5aa6: no match.
- Requirements it fails: none
- Fix: none

### C3: The soak's 'no stray children' check cannot see the failure it is cited for: it counts only live direct children, never orphans or zombies

- Found by: independent panel, lens C, on `820742e3` (`scripts/soak.py:55`)
- State: still in the tested commit. scripts/soak.py:55-62 at 4c8b5aa6 (_children walks /proc for children of this pid)
- Requirements it fails: none
- Fix: none (W5-H, planned)

### C4: Twenty of 48 recorded window sessions ended with no logged stop, though the start/stop log is meant to make every exit explainable

- Found by: independent panel, lens C, on `820742e3` (`src/voice_os/panel.py:279`)
- State: partly still in the tested commit. panel.py:279-296 logs the stop in a finally block, which a SIGKILL or a lost session never reaches; /home/ahmad/Desktop/OS/state/logs/panel.log holds 48 start lines
- Requirements it fails: none
- Fix: none (W5-H, planned)

### C5: `./voice-os listen` (documented in README) takes no single-instance lock and runs beside the window

- Found by: independent panel, lens C, on `820742e3` (`src/voice_os/__main__.py:218`)
- State: still in the tested commit. src/voice_os/__main__.py:218-229 _listen at 4c8b5aa6 builds an Engine and runs run_voice with no SingleInstance
- Requirements it fails: L02
- Fix: none (W5-D quit-cleanly planned, not started)

### C6: The audit log is read whole at every start to keep one line, and a half-written last line loses even that

- Found by: independent panel, lens C, on `820742e3` (`src/voice_os/audit.py:117`)
- State: still in the tested commit. audit.py:117-129 at 4c8b5aa6: read_text().splitlines(), reversed, json.loads of the last non-empty line, 'except json.JSONDecodeError: return' with no record kept.
- Requirements it fails: L13
- Fix: none (W5-H, not started; the audit rotation item of task-history is deferred: plan/WAVES.md:286-288)

### D6: The documents name the menu entry and the Quit and login controls differently from what the screen shows

- Found by: independent panel, lens D, on `820742e3` (`src/voice_os/panel.py:623`)
- State: partly still in the tested commit. `README.md` and `docs/USER_GUIDE.md` were corrected by e153b9ea. `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` still names the control "Quit Voice OS" on lines 54, 409, 531 and 876, and the changelog's "Upgrading" section does once; on the screen it is "Quit Layla" (`src/voice_os/panel.py:623`). The reader's search had covered only the first two files. (Fact check, commands C11.)
- Requirements it fails: none
- Fix: `README.md` and `docs/USER_GUIDE.md`: merged as e153b9ea. `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` and `CHANGELOG.md`: none started.

### D8: --help and scripts/install.sh describe the start and install wrongly

- Found by: independent panel, lens D, on `820742e3` (`src/voice_os/__main__.py:36`)
- State: partly still in the tested commit. src/voice_os/__main__.py:36 still 'Show the push-to-talk window. This is the default.' (also in install-isolated.txt step 5); scripts/install.sh:2 now says it adds the menu entry but not that .venv is needed first
- Requirements it fails: none
- Fix: built on fix/first-run at 12253597 (44350324), review round 1, not merged

### N-controllers-1: KNOWN_LIMITS and the live checklist describe the Bridge as it was before the merged fixes: 'there is no challenge' and 'dead-poll-and-stale-connection is open'

- Found by: own reading at 4c8b5aa6
- State: still in the tested commit. docs/KNOWN_LIMITS.md:46-47: 'The Bridge server proving it holds the token (p7-p8 NFR-002.3): the add-on trusts 127.0.0.1:47863 with the pairing token; there is no challenge'. But src/voice_os/bridge.py:11-13 and :466-490 implement POST /v1/challenge with an HMAC proof (merged b1741c3b, commit 5fc8b9b5). docs/HARDWARE_ACCEPTANCE_CHECKLIST.md:240-241 says the add-on counts as connected for up to 45 s 'audit finding dead-poll-and-stale-connection is open', while bridge.py:432-435 marks it not connected after one unanswered request (tests/test_faults.py::SilentBridgeTests). A reader is told a fixed security boundary is missing.
- Requirements it fails: none
- Fix: none

### N-controllers-2: 'save the file' cannot confirm a save whose window title carries no path outside VS Code, and never compares the saved content

- Found by: own reading at 4c8b5aa6
- State: still in the tested commit. src/voice_os/keyactions.py:980-1002 _document: a file is known only from a path in the title ('/home/ahmad/notes.txt - Mousepad', gedit's '(~/Documents)') or from an approved VS Code project; otherwise Saving has no files and _check_save (:1017-1058) can only answer 'not confirmed'. The confirmation is a changed mtime plus no unsaved mark (:1029-1031), not the bytes the person dictated. Whether this Mousepad shows the path in its title was not checked (that would need the desktop). Honest (no false success) but W09's 'saved content verified' is reachable only in VS Code projects or path-showing titles; benchmark save-approved checks only that ctrl+s was delivered (tests/benchmark_workflows.py:313-318).
- Requirements it fails: none
- Fix: none

### N-controllers-3: Workflow 02 (search ROS 2 documentation) has no documented phrase and no test by name, though docs/VOICE_OS_RELEASE_CERTIFICATION.md says README and USER_GUIDE give the phrase for each of the ten

- Found by: own reading at 4c8b5aa6
- State: still in the tested commit. docs/VOICE_OS_RELEASE_CERTIFICATION.md:378-380 ('README.md and docs/USER_GUIDE.md give the phrase for each'); grep -i 'ros docs\|ros_docs\|docs.ros' over README.md, docs/USER_GUIDE.md, tests/, scripts/ at 4c8b5aa6 finds nothing; the only code is webcatalog.py:119-120 (site ros_docs). 'Check Git status' likewise is not caught as worded (KNOWN_LIMITS.md:145).
- Requirements it fails: none
- Fix: none

### N-install-1: The shipped configuration names folders of this laptop: an approved project root and the Piper voice

- Found by: own reading
- State: still in the tested commit. config/approved-roots.txt at 4c8b5aa6: 'classroomos /home/ahmad/Projects/ClassroomOS'; src/voice_os/speech.py:25,35 fixed to /home/ahmad/Projects/ClassroomOS/...; README.md:112-114 documents the Piper part, README.md:237 says the default root is this repository
- Requirements it fails: none
- Fix: none

### N-install-2: Only the two top-level packages are pinned; their transitive dependencies and the speech models are not, so a later install can differ from the tested environment

- Found by: own reading
- State: still in the tested commit. requirements.txt:1-3 and pyproject.toml:10 at 4c8b5aa6; `pip show vosk anthropic` in the main .venv: Requires cffi, requests, srt, tqdm, websockets / anyio, docstring-parser, httpx2, jiter, opentelemetry-api, pydantic, sniffio, typing-extensions, none pinned; no lock file or hashes; models checked only by their conf folder (paths.py, __main__.py:364-373)
- Requirements it fails: none
- Fix: none

### N-tasks-1: A Stop during a running step is logged without the step and counted cancelled, never 'may have acted'; the task is cancelled (not resumable) with the step marked failed

- Found by: own reading; documented in docs/KNOWN_LIMITS.md:117-118 (p7-p8 REQ-P8-006.10)
- State: still in the tested commit. runtime.py:526-533 _stopped logs step None, approval 'cancelled', evidence 'cancelled'; orchestrator.py:324-327 marks the step 'failed' and the task 'cancelled' and says 'Stopped after N of M steps.'; lifecycle_states.py:63 RESUMABLE excludes cancelled. The gateway's effect log does keep attempted then cancelled.
- Requirements it fails: L13, R12
- Fix: none (Wave 3 W3-A1 step-outcomes lists REQ-P8-006.10, not started)

### N-tasks-3: Stop exists only in the details window (button, Escape) and as a spoken word between commands: the orb lets clicks through while working, there is no 'voice-os stop', and a spoken stop is not heard while a step runs

- Found by: own reading; plan/WAVES.md:242-262 (W2-D stop-anywhere: detailed-b SEC-007, UI-004); docs/KNOWN_LIMITS.md:98-99
- State: still in the tested commit. orb.py:648 _let_through(state == 'Working'); __main__.py:36-57 subcommands have no 'stop' or 'status'; KNOWN_LIMITS.md:98; CHECKPOINT.md:62 stop-anywhere stage implement, 0 commits.
- Requirements it fails: none
- Fix: none (feat/stop-anywhere, stage implement, nothing committed, not merged)

### N-tasks-4: The 'integration' and 'unit' counts are file groupings, not test kinds: 'integration' (496) includes 126 document/tooling cases and 'unit' includes CV-resume tests

- Found by: own reading
- State: still in the tested commit. scripts/test_report.py:19-20 CATEGORIES; junit-files.tsv: test_gate.py 105, test_release_docs.py 17, test_traceability_refs.py 4; tests/test_resume.py cases are ResumeTests on profile facts.
- Requirements it fails: none
- Fix: none

### N-tasks-5: The simulated benchmark result does not record the commit it ran on

- Found by: own reading
- State: still in the tested commit. certification/4c8b5aa6-final/benchmark.json: "commit": "unknown", "mode": "simulated" (the export's summary.md names 4c8b5aa6; the file itself does not).
- Requirements it fails: none
- Fix: none

### N-voice-2: MIC-10's title and purpose ('Pause turns the microphone off', 'stops microphone processing') are stale: paused hands-free keeps the microphone on and decodes with a tiny grammar

- Found by: own reading (voice auditor)
- State: still in the tested commit. docs/PHASE7_MICROPHONE_ACCEPTANCE.md:65-67 vs src/voice_os/panel.py:158 PAUSED_LINE 'Paused: listening only for "Layla, resume" ... The microphone is on.' and handsfree.py docstring 'Paused ... still listens'; the pass criterion (no open while paused, lamp both ways) still matches.
- Requirements it fails: none
- Fix: none

### S9: F1: a decision never asked leaves 'requested' without an end; F2: read-back clipboard operations outside the gateway

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:88
- State: partly still in the tested commit. F1: da844438 is an ancestor of 4c8b5aa6 and tests/test_e2e_scenarios.py::FindingF1NeverAskedDecisionTests passed (certification e2e.log). F2: docs/aios/REMAINING_OWNER_ACTIONS.md:82 still lists 'The F2 fix batch' as owed; not re-traced in code.
- Requirements it fails: none
- Fix: F1 merged as da844438; F2 none

### S10: A local model request already in flight is not interrupted by Stop; its late answer is discarded

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:89
- State: not re-checked at the tested commit. Not re-read at 4c8b5aa6 (open by design per the review; llm.py and consent.py not diffed against 19b68814 for this).
- Requirements it fails: none
- Fix: none (design)

### S12: Approval-trail lines that cannot be written are kept up to 256, then dropped and counted as lost

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:91
- State: not re-checked at the tested commit. Not re-read at 4c8b5aa6; open by design per the review; tests/test_approvals.py::TrailKeptTests passed.
- Requirements it fails: none
- Fix: none (design)

### S13: An undo's verification counts a file back when its identity is at the old name; it does not test the moved name separately

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:92
- State: still in the tested commit. src/voice_os/filejournal.py:690-697 verified_back calls _where (:424-440), which returns 'done' on the identity at the destination without checking the other name is gone; the docstring says 'with the moved name gone'.
- Requirements it fails: none
- Fix: none

### S14: 'voice-os studio <path>' on the command line is not confined to home

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:93
- State: still in the tested commit. src/voice_os/studio/cli.py:18-30 at 4c8b5aa6: only is_dir and resolve, no home check.
- Requirements it fails: none
- Fix: none (person-invoked)

### S15: Approved build and test commands run project-controlled code; Codex's sandbox read scope is unverified

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:94
- State: still in the tested commit. By design: run_command executes allowlisted build/test lines in the project (commands.py:630-642); B6 shows the autofix question overstates the limit. Codex scope not checkable without running it.
- Requirements it fails: none. It also bears on: X07
- Fix: none (design)

### S16: Retention: audit.jsonl never rotated; Studio and Theater stores never pruned; session.json, profile.json and drafts hold sensitive text

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:95
- State: still in the tested commit. W2-G task-history (audit rotation) not merged (CHECKPOINT section 3, review round 2); B4 adds state/commands and state/test-runs, also never pruned.
- Requirements it fails: none. It also bears on: X11
- Fix: audit rotation built on feat/task-history-controls at a1f1b3bd, review round 2, not merged

### S17: An instance started from inside VS Code carries VS Code's AppArmor label and cannot control the browser's player

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:96
- State: not re-checked at the tested commit. An environment property of how the process is started, not of the code; no running instance at the certification (instance.log 'not running'); not checkable read-only for 4c8b5aa6.
- Requirements it fails: none
- Fix: none

### S18: The gate fails 'secrets' and 'commits' over the consolidation range

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:97
- State: not re-checked at the tested commit. state/verification/mission-2026-11-25/verify-4c8b5aa6/gate-committed.txt: 'secrets' PASS and 'commits' PASS, but with --committed the gate judged HEAD alone; the consolidation range the finding names was not re-gated.
- Requirements it fails: none
- Fix: none recorded

### docs-first-run-r1-C2: README step 8 says 'what can I say' speaks the list of phrases; it speaks a short overview of topics

- Found by: state/verification/mission-2026-11-25/docs-first-run/review-r1-full.json
- State: still in the tested commit. README.md:145-146 at 4c8b5aa6; certification/4c8b5aa6-final/phrases.log 'what can I say' -> "I'm Layla. Simple commands such as open firefox need no name; ..."
- Requirements it fails: none
- Fix: none

## Rated on another scale by their source

The security review of 2026-11-25 rates its findings P1 (highest) to P3. A few entries have another kind of
rating or none.

### BC-S4: The S11 cap lets any local program, without the token, keep the add-on out by holding 32 idle connections (rated info by its source)

- Found by: state/verification/mission-2026-11-25/bridge-challenge/review-r1-security.json (S4)
- State: still in the tested commit. src/voice_os/bridge.py:338-350: acquire(blocking=False) before any token check; a 33rd connection is closed.
- Requirements it fails: none
- Fix: none

### FC-1: A refused start is seen nowhere after a start from the menu or at login: the three refusals are printed before the log file is opened (not rated)

- Found by: the fact check of these documents (commands lens), by reading
- State: still in the tested commit. `src/voice_os/panel.py:257-279` at the tested commit: 'The status window needs a graphical session.', '... needs GTK 3, which did not load' and 'Voice OS is already running.' are printed to the terminal before `quiet_output` sends errors to `state/logs/panel.log`.
- Requirements it fails: none. It also bears on: GF5
- Fix: none started

### I-7: read_report's summary is written in full to the audit log while the same words through summarize_page are private (length only) (rated P1 by its source)

- Found by: docs/gios/phase-c/C1_ACTION_REGISTRY.md:545, :696 (P1)
- State: still in the tested commit. Read src/voice_os/registry.py:1255-1258 (READ_REPORT spec, no private=True) against :1171-1173 (SUMMARIZE_PAGE private=True) at 4c8b5aa6.
- Requirements it fails: X11
- Fix: built on authz/confirm-forgets at 37c927b2, stage fix, not merged

### I-8: Irreversible forgets (forget_last, forget_context, forget_project_context, clear_task_context, correct_wrong_memory) and discard_change run at tier 0 with no question (rated P1 by its source)

- Found by: docs/gios/phase-c/C1_ACTION_REGISTRY.md:549, :693 (P1; Ahmad decided 'fix all nine' on 2026-11-16, Q6)
- State: still in the tested commit. docs/CAPABILITIES.md:31, :35, :37, :47, :48, :49 at 4c8b5aa6 (generated from the code; catalog --check PASS in CHECKPOINT): base tier 0, reversible 'no' for the five forgets; src/voice_os/registry.py:1205 discard_change spec tier 0.
- Requirements it fails: GE3, GE5, X05, X08, X10, X12
- Fix: built on authz/confirm-forgets at 37c927b2, stage fix (review round 1 approve_with_nits, 5 uncommitted files), not merged

### N-security-2: The release's canonical security review at the tested commit is unfinished and dated before the candidate (rated process by its source)

- Found by: own reading (security slice auditor)
- State: still in the tested commit. docs/aios/FINAL_SECURITY_REVIEW.md at 4c8b5aa6: line 4 'Written 2026-11-21 against main 19b68814'; every 'Status at the release' and the release identity are unfilled placeholders ('@@FINAL:release-commit@@' :17, '@@FINAL:S1@@' to '@@FINAL:S18@@' :80-97, '@@FINAL:security-verdict@@' :117); it does not list B1-B6, SEC-1..5 or I-7/I-8. The gates brief calls it 'the security review of 2026-11-25'; the review of 2026-11-25 is state/verification/finish-2026-11-21/phase9/security.md.
- Requirements it fails: none
- Fix: none

### N-voice-3: A waiting tier-2 action runs when the recognizer turns 'approved' (31 of 44 at 5 dB noise) or 'do not approve' (2 times) into exactly 'approve' (rated unrated in source by its source)

- Found by: docs/HARDWARE_ACCEPTANCE_CHECKLIST.md HW-2.5 (synthetic-speech finding of FINAL UAT-10)
- State: not re-checked at the tested commit. The gate admits the exact answer text while an approval waits (handsfree.py:331-332); whether a real voice produces the near-miss is a live question; no live result is recorded.
- Requirements it fails: none
- Fix: none

### R7: A later pipeline step runs Gateway.continuing (fsync'd writes, up to 0.2 s each) while holding Pipelines._lock, which Stop's stop_all also takes (rated P3 by its source)

- Found by: state/verification/finish-2026-11-21/phase9/architecture-reliability.md (W2-0a item); equals FINAL_SECURITY_REVIEW S6
- State: still in the tested commit. Read src/voice_os/agentpipes.py:312-336 and :344-356 at 4c8b5aa6: _launch (with ctx.gateway.continuing(later)) is called inside 'with self._lock'.
- Requirements it fails: none
- Fix: built on fix/phase9-security at a7cadd41 (round 1 review S2/S3 medium against the fix), not merged

### S19: The Console's /api/info says read_only: true while the Studio and Theater routes write their own stores (rated Info by its source)

- Found by: docs/aios/FINAL_SECURITY_REVIEW.md:98
- State: still in the tested commit. src/voice_os/console/server.py:250-256 at 4c8b5aa6: 'read_only': True unchanged.
- Requirements it fails: none
- Fix: none (wording)

### SEC-1: 'The official one' means 'the only listing named exactly the query': an impostor under the short name is recommended and the real add-on ruled out (rated P1 by its source)

- Found by: state/verification/finish-2026-11-21/phase9/security.md (the Phase 9 security review, 2026-11-25 22:47)
- State: still in the tested commit. Read src/voice_os/amo.py:124-150 (verdict) at 4c8b5aa6: 'The official one is {spoken(chosen)}: the only listing named exactly ...' and 'Not it: ... (its name only starts the same)'; tests/test_addon_store.py:217-218 pin that sentence.
- Requirements it fails: X06
- Fix: built on fix/phase9-security at a7cadd41, stage review round 2 (round 1 request_changes: S1 medium 'store mark can be said for a look-alike'), not merged

### SEC-2: Saying 'never mind' to an add-on tie can pick the listing whose publisher is named 'Never mind' (a bare publisher name picks) (rated P2 by its source)

- Found by: state/verification/finish-2026-11-21/phase9/security.md
- State: still in the tested commit. Read src/voice_os/installcap.py:197-216 (_chosen) at 4c8b5aa6: who = by.group('who') if by else words, so the bare words match a publisher; no decline words. The pick is still planned as install_extension, tier 3 'approve submit'.
- Requirements it fails: none. It also bears on: X06
- Fix: built on fix/phase9-security at a7cadd41, review round 2, not merged

### SEC-3: The effect_guard switch fails open with no message: an invalid value, or an unrelated bad line, reads 'off' (rated P2 by its source)

- Found by: state/verification/finish-2026-11-21/phase9/security.md
- State: still in the tested commit. Read src/voice_os/report.py:208-223 (read_guard) at 4c8b5aa6: settings_problem -> 'off'; another word -> 'off'; nothing said.
- Requirements it fails: none. It also bears on: GE3
- Fix: built on fix/phase9-security at a7cadd41 (and the start-log half handed to W2-D stop-anywhere, nothing committed), not merged

### SEC-4: The code rollback named in the guard's comment ('in the code, MODE = "off"') does nothing, because each kind has its own mode in MODES (rated P3 by its source)

- Found by: state/verification/finish-2026-11-21/phase9/security.md
- State: still in the tested commit. Read src/voice_os/authgate.py:699-711 at 4c8b5aa6: the comment still says 'in the code, MODE = "off"', and MODES maps every kind to 'enforce'.
- Requirements it fails: none
- Fix: built on fix/phase9-security at a7cadd41, not merged

### SEC-5: Add-on listing names and publishers go into spoken and shown questions unsanitized (newlines, U+202E, any length) (rated P3 by its source)

- Found by: state/verification/finish-2026-11-21/phase9/security.md
- State: still in the tested commit. Read src/voice_os/amo.py:205-226 (_addon: name=str(name)) and :153-157 (spoken) at 4c8b5aa6; only the summary is cleaned (:232-240).
- Requirements it fails: none. It also bears on: X06
- Fix: built on fix/phase9-security at a7cadd41, not merged

## No longer in the tested commit

| ID | Rating | Defect | How it was checked |
|---|---|---|---|
| S5 | medium | Observe-mode observations share state/approvals.jsonl and could push the approval history off disk | src/voice_os/authgate.py:796-800 at 4c8b5aa6: observations go to their own file OBSERVED = 'effect_guard.jsonl'; introduced by b65eb86c (2026-11-21, ancestor of 4c8b5aa6). Fix: merged as b65eb86c |
| S7 | medium | The guard is not at every spawn: agents._spawn and lifecycle.raise_window | src/voice_os/authgate.py:743 'agents._spawn': ('spawn',) in PRIMITIVES and :784 'lifecycle.raise_window' in INTERNAL with its reason, at 4c8b5aa6; added by bbccd457 (2026-11-23, ancestor). Fix: merged as bbccd457 |
| D7 | low | The documented update and engineering checks need pytest, mypy and ruff, which the documented install never installs | README.md:879-903 at 4c8b5aa6 marks them developer-only and gives the pinned install line Fix: merged as e153b9ea (docs-first-run, f0d32547) |
| S11 | low | The Bridge server has no cap on concurrent connections | src/voice_os/bridge.py:61 MAX_CONNECTIONS = 32 and :338-350 BoundedSemaphore at 4c8b5aa6 (1cbd8cbf is an ancestor). Residual: bridge-challenge review S4 (info) any local program can hold the 32 slots. Fix: merged as 1cbd8cbf (bridge-challenge, merge b1741c3b) |

## Open notes of the reviews of the merged batches

Each merged batch was approved by an independent reviewer with notes that did not block the merge. They are
open unless a later batch closed them.

| ID | Rated | Note | Review | State |
|---|---|---|---|---|
| reliability-full-F1 | low | R5: Stop is only looked at inside the file loop, so a walk through folders that hold no files never looks at it after the start | review-fixes-reliability/review-r1-full.json at `be944535` | open when reviewed; not looked up again |
| reliability-full-F2 | low | The test log's times for R3 and R4 do not match the saved outputs or the commits | review-fixes-reliability/review-r1-full.json at `be944535` | open when reviewed; not looked up again |
| reliability-full-F3 | low | Unconfirmed: a page field (chrome False) is never checked against the address-bar label, so a browser that shows its own bars inside a document-role object would lose the R3 protection | review-fixes-reliability/review-r1-full.json at `be944535` | open when reviewed; not looked up again |
| reliability-full-F4 | info | Two guards have no test that fails without them, and one R10 setting is never exercised | review-fixes-reliability/review-r1-full.json at `be944535` | open when reviewed; not looked up again |
| reliability-full-F5 | info | test_a_window_with_no_page_tells_no_field_apart does not build a window without a page | review-fixes-reliability/review-r1-full.json at `be944535` | open when reviewed; not looked up again |
| bridge-correctness-C1 | low | The replay audit test does not pin the guard it describes: a second result before the first is read is never exercised | bridge-challenge/review-r1-correctness.json at `3e04996b` | open when reviewed; not looked up again |
| bridge-correctness-C2 | low | The add-on's limit bounds are not pinned: if content.js drops its 1,000,000 cap, Python refuses the whole report and tests stay green | bridge-challenge/review-r1-correctness.json at `3e04996b` | open when reviewed; not looked up again |
| bridge-correctness-C3 | low | Test log times do not match the runs: rows are timed after the commits that contain them, and the gate4 row is missing | bridge-challenge/review-r1-correctness.json at `3e04996b` | open when reviewed; not looked up again |
| bridge-correctness-C4 | low | If storage or WebCrypto throws at the first proof, serve() ends until the add-on is reloaded, and the options page keeps showing the last state | bridge-challenge/review-r1-correctness.json at `3e04996b` | open when reviewed; not looked up again |
| bridge-correctness-C5 | low | options.js has no test: the onChanged refresh and the clearing of the state line can be removed with every test green | bridge-challenge/review-r1-correctness.json at `3e04996b` | open when reviewed; not looked up again |
| bridge-correctness-C6 | info | Python ChallengeTests::test_a_wrong_or_replayed_proof_is_not_accepted checks the server's proof binding with a test-local 'accepted' helper, not any acceptance code | bridge-challenge/review-r1-correctness.json at `3e04996b` | open when reviewed; not looked up again |
| bridge-security-S1 | low | Forget pairing (or a new pairing line) during a long poll does not stop the page already being read: the second proof reuses the old token and port | bridge-challenge/review-r1-security.json at `3e04996b` | open when reviewed; not looked up again |
| bridge-security-S3 | low | A throw inside proved() outside its fetch try (storage write in say(), WebCrypto) at the first proof ends serve() until the add-on is reloaded (fails closed, but stays dead) | bridge-challenge/review-r1-security.json at `3e04996b` | open when reviewed; not looked up again |
| bridge-security-S5 | info | The residual in D4 (the token still travels with poll and result after a proof) is real, described correctly, and its window is milliseconds | bridge-challenge/review-r1-security.json at `3e04996b` | open when reviewed; not looked up again |
| bridge-security-S6 | low | options.js is not tested: clearing the state line on Save and Forget can be undone and every test still passes | bridge-challenge/review-r1-security.json at `3e04996b` | open when reviewed; not looked up again |
| budget-full-F1 | low | The day's spend-cap mark is written from read paths (status/ready), so `voice-os check` writes the usage log and takes the running app's one spoken notice | budget-and-guards/review-r1-full.json at `88107254` | open when reviewed; not looked up again |
| budget-full-F2 | low | Network guard: a name given straight to connect/sendto is resolved (DNS) before the audit event, and socket.getnameinfo (reverse DNS) is not judged | budget-and-guards/review-r1-full.json at `88107254` | open when reviewed; not looked up again |
| budget-full-F3 | low | The capability ratchet's 'the list may only shrink' is not enforced: adding a name to NEVER_RUN passes | budget-and-guards/review-r1-full.json at `88107254` | open when reviewed; not looked up again |
| docs-first-run-full-C1 | low | README step 3 says dictation uses the large model when it is there; the window started in step 7 never loads it | docs-first-run/review-r1-full.json at `b655ebb2` | still in the tested commit (the files it names are unchanged since the review) |
| docs-first-run-full-C3 | low | KNOWN_LIMITS says `run command cp` is refused because cp is not on the allowlist; it is on the never list, with a different reply | docs-first-run/review-r1-full.json at `b655ebb2` | still in the tested commit (the files it names are unchanged since the review) |
| docs-first-run-full-C4 | low | KNOWN_LIMITS gives 'I did not catch that.' as the reply to copy and rename requests; with a model set up those requests go to the model planner instead | docs-first-run/review-r1-full.json at `b655ebb2` | still in the tested commit (the files it names are unchanged since the review) |
| docs-first-run-full-C5 | low | Dated stale sentences stay next to the corrected ones in owned files (session type, _check unit test, the README's base) | docs-first-run/review-r1-full.json at `b655ebb2` | still in the tested commit (the files it names are unchanged since the review) |

## Rows that wait for a person or are unknown

No row of the matrix was verified live on the tested commit (0 of 118). 56 rows wait for a person or are
unknown, and none of them counts as passed:

- GB1 Installation succeeds from a clean checkout: pending: needs a person
- GB2 Dependencies and configurations are reproducible: pending: needs a person
- GB3 No undocumented installation steps are required: pending: needs a person
- GC3 Browser control is verified: tests on fakes pass; live check pending
- GD4 Unsupported or ambiguous commands fail safely: tests on fakes pass; live check pending
- GF2 Startup commands are verified: pending: needs a person
- GF3 Voice activation commands are verified: pending: needs a person
- I02 Python environments: pending: needs a person
- I03 Package installation: pending: needs a person
- I09 Browser integration dependencies: pending: needs a person
- I10 Audio subsystem dependencies: tests on fakes pass; live check pending
- L03 Browser disconnection recovery: tests on fakes pass; live check pending
- L06 Interrupted task recovery: tests on fakes pass; live check pending
- L07 Cancellation: tests on fakes pass; live check pending
- L08 Stop behaviour: tests on fakes pass; live check pending
- L09 Memory usage: pending: needs a person
- L10 CPU usage: pending: needs a person
- MG1 Microphone detection: tests on fakes pass; live check pending
- MG2 Audio capture: tests on fakes pass; live check pending
- MG3 Push-to-talk: tests on fakes pass; live check pending
- MG4 Hands-free activation: tests on fakes pass; live check pending
- MG5 Speech recognition: tests on fakes pass; live check pending
- MG6 Command execution from speech: tests on fakes pass; live check pending
- MIC-06 Stop during several steps (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:22-34): tests on fakes pass; live check pending
- MIC-07 No name, no action (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:36-44): not run; it cannot be run as its procedure is written
- MIC-08 Focus change while dictating (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:46-54): tests on fakes pass; live check pending
- MIC-09 A risky action needs approval (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:56-63): tests on fakes pass; live check pending
- MIC-10 Pause turns the microphone off (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:65-72): tests on fakes pass; live check pending
- MIC-11 A target in VS Code (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:74-83): pending: needs a person
- MIC-12 Restart and history (docs/PHASE7_MICROPHONE_ACCEPTANCE.md:85-93): tests on fakes pass; live check pending
- R01 Installation: pending: needs a person
- R02 Application startup: tests on fakes pass; live check pending
- R03 Voice input works: tests on fakes pass; live check pending
- R04 Speech recognition works: tests on fakes pass; live check pending
- R06 Desktop application control: tests on fakes pass; live check pending
- R07 Browser navigation: tests on fakes pass; live check pending
- R09 Task management: tests on fakes pass; live check pending
- R10 Safe cancellation: tests on fakes pass; live check pending
- R11 Crash recovery: tests on fakes pass; live check pending
- S01 Microphone / push-to-talk (architecture stage): tests on fakes pass; live check pending
- S02 Audio capture (architecture stage): tests on fakes pass; live check pending
- S03 Speech recognition (architecture stage): tests on fakes pass; live check pending
- S07 Permission / approval gate (exists; where every action passes it): tests on fakes pass; live check pending
- S08 Browser controller: tests on fakes pass; live check pending
- S09 Desktop controller: tests on fakes pass; live check pending
- W01 Open Firefox (actual browser opens): tests on fakes pass; live check pending
- W02 Search ROS 2 documentation (relevant page opens): tests on fakes pass; live check pending
- W03 Open VS Code (actual editor opens): tests on fakes pass; live check pending
- W04 Open project folder (correct authorized folder opens): tests on fakes pass; live check pending
- W05 Open terminal (terminal opens): tests on fakes pass; live check pending
- W06 Check Git status (actual repository status reported): tests on fakes pass; live check pending
- W07 Create text document (file created in a safe test directory): tests pass on real files; live check pending
- W08 Dictate paragraph (recognized text entered): tests on fakes pass; live check pending
- W09 Save document (saved content verified): tests on fakes pass; live check pending
- W10 Stop active task (task stops safely): tests on fakes pass; live check pending
- X09 Task cancellation: tests on fakes pass; live check pending

Not run live either, though their verdict rests on tests or on a defect: GE3, GE5, GF1, GF4, GF5, I07, L01, L02, L04, L11, L13, MG7, MG8, R08, R12, S06, S10, S11, S13, S14, T03, T04, T05, V01, X01, X02, X05, X06, X07, X08, X10, X12.
