# Voice OS release certification

Written 2026-11-27 17:27 MST by `state/verification/mission-2026-11-25/reports.py` from the files on disk.

## Decision: FAIL

- release-blocking findings of the independent panel stand: B1 Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local' (confirmed by a second reviewer); B2 With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output (confirmed by a second reviewer)

PASS is not available to an automated run: the mandatory live acceptance has to be done by Ahmad.

## Coordinator's notes (written by hand on 2026-11-27 at 17:27 MST)

- **Why FAIL.** Two security defects that the independent security reviewer found on `35652896` and that a second
  reviewer reproduced with its own tests (`state/verification/mission-2026-11-25/panel/B/`). Everything automated
  passes on `e153b9ea`: the whole suite, lint, types, the catalogue check, the commit gate and the simulated steps.
- **Both defects are older than this run.** A fix batch (untrusted-steps, branch `authz/untrusted-steps`) was
  started at 16:06 and stopped at 17:00 with the first defect's fix built and tested but not committed. It is not
  in the candidate and has not been reviewed.
- **Until the fix is merged, by settings that are Ahmad's to change:** `cloud_command_output no` in
  `config/agent.txt` stops project file text from reaching a cloud model as command output (the second defect; the
  second reviewer's control run confirmed it). The first defect has no setting: do not ask the autopilot to
  "decide" on a page that is not trusted.
- **Merged today, each after an independent review:** review-fixes-reliability, bridge-challenge, budget-and-guards,
  docs-first-run. Six more batches are built on branches and were stopped in review or in a fix round at 17:00,
  when the agents were stopped to keep usage for this verification.
- **The independent panel** (lenses A the voice-to-action path, B security, C reliability, D the person's path)
  reported 27 findings: 2 release-blocking, 5 high, the rest medium or low. The high ones are being fixed by the
  batches first-run and mic-lost, which are not merged. Lens E (release quality) was not run as a separate
  reviewer.
- **The seven release documents** on the branch `docs/release-candidate` describe `520d5234`, an earlier commit,
  and do not know the panel's findings. They had one independent fact check; its corrections were being made when
  the run stopped. They are not merged into the candidate.
- **This file was committed in the commit after the one it describes.**

## Exact commit

`integrate/finish-2026-11-22` = `e153b9ead43c97bacd121fbfde913a85b76a56e0`, version 1.0.0, local only. `main` = `19b68814`.

## Supported operating system

Ubuntu 26.04 LTS with the XFCE desktop on X11 (the Xubuntu desktop), Python 3.14, PipeWire audio: the machine of `docs/ENV.md`.
No other machine or desktop was tried. On Wayland the desktop tools cannot act (`./voice-os check` says so).

## Installation procedure and how far it was validated

As the independent reviewer of the person's path (lens D) found them in the code:

| Purpose | Command | Status |
|---|---|---|
| 1. Install Voice OS | `From the checkout: `python3 -m venv --system-site-packages .venv && .venv/bin/python -m pip install -r requirements.txt` (needs python3-venv, network and the owner's approval); put models/vosk-model-small-en-us-0.15 (required) and models/vosk-model-en-us-0.22-lgraph (optional) in place by hand; then `./voice-os install` (menu entry) or `./voice-os install --autostart`. `scripts/install.sh` only runs `./voice-os install`.` | exists at TARGET |
| 2. Run diagnostics | ``./voice-os check` (exit 1 when a speech model, one of 7 tools, the microphone list, GTK or the host tier is missing); `scripts/diagnose.sh` (check plus `autostart status`); `./voice-os bridge status`; `./voice-os memory`. There is no `voice-os doctor`.` | exists at TARGET |
| 3. Start Voice OS | ``./voice-os` (the same as `./voice-os panel`; `./voice-os --read-only` for no writes or launches), or the applications-menu entry named 'Layla'. There is no `voice-os start`.` | exists at TARGET |
| 4. Activate voice input | `No CLI command. Hands-free is on by default; otherwise left-click the orb, or say 'Layla, hands free on' while holding Space in the details window (right-click the orb to show it), or tick Settings → 'Hands-free: listen for commands'.` | exists at TARGET |
| 5. Test a basic voice command | ``./voice-os hear`: press Enter and say 'open firefox' within 4 seconds; it shows the level and what was heard and saves nothing. Then say 'open firefox' or 'what can I say' to the running Voice OS. The typed check without a microphone is `./voice-os run --dry-run "open mousepad"` (it printed 'Mousepad would be opened.' on the export).` | exists at TARGET |
| 6. Stop Voice OS | `At TARGET: Settings → **Quit Layla** in the details window (right-click the orb, or start `./voice-os` again to show it), or Ctrl+C in the terminal that started it (the panel also ends cleanly on SIGTERM and SIGHUP, which no user document gives as a stop method). Spoken 'stop' or the Stop button cancels the running task but does not quit. `./voice-os stop` and an on-screen Stop while it works do not exist at TARGET.` | arrives with batch W2-D |
| 7. Inspect logs if something fails | `No logs command. Read `state/logs/panel.log` (start, stop and errors, only when started without a terminal; a missing-.venv failure is not logged, see D1), the terminal output when started from a terminal, `state/audit.jsonl` (or say 'show the log' or 'what failed'), `state/logs/memory.log` via `./voice-os memory`, and `state/logs/model-usage.jsonl`. The table is in USER_GUIDE section 7, 'Where the logs are'.` | exists at TARGET |
| Illustrative names in DIRECTIVE_4 Phase 8 with no counterpart | ``./voice-os doctor`, `./voice-os start`, `./voice-os status`, `./voice-os logs`` | does not exist |

From the code at the candidate (`src/voice_os/__main__.py`, the `voice-os` launcher, `README.md`):

1. **Install.** In the checkout: `python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt` (the launcher prints this line when `.venv` is missing). Put the speech model `vosk-model-small-en-us-0.15` into `models/` (`vosk-model-en-us-0.22-lgraph` is optional, for dictation). Voice OS installs and downloads nothing itself. Then `./voice-os install` adds the menu entry "Layla" (`--autostart` also starts it at login).
2. **Run diagnostics.** `./voice-os check` (exit 0 when the speech models, the tools, a microphone, the host tier and GTK are there; `docs/runbooks/` has a page per failure).
3. **Start.** `./voice-os` (the push-to-talk window), or "Layla" in the applications menu.
4. **Activate voice input.** Hold the button in the window and speak, or turn on Settings → "Hands-free: listen for commands" and start with "Layla".
5. **Test a basic command.** `./voice-os hear` shows what the recognizer hears in about 4 seconds (nothing is saved); then say "open mousepad".
6. **Stop.** Settings → "Quit Voice OS", or Ctrl+C in the terminal that started it. There is no `./voice-os stop` at this commit: it arrives with the batch stop-anywhere (W2-D). There is no `./voice-os status` either; `./voice-os memory` says whether a Voice OS process is running.
7. **Inspect logs.** `state/logs/panel.log` (errors when it was started from the menu), `state/audit.jsonl` (every action and its result), `./voice-os console` (a local, read-only dashboard with the live action log).

Validated in this run, on a clean export with a throwaway home folder:

```text
== clean export of e153b9ea at /tmp/claude-1000/-home-ahmad-Desktop-OS/be11bc93-50d6-42bb-9910-2d2ea7360bee/scratchpad/tmp/idle-install.bPArHW/tree; throwaway home /tmp/claude-1000/-home-ahmad-Desktop-OS/be11bc93-50d6-42bb-9910-2d2ea7360bee/scratchpad/tmp/idle-install.bPArHW/home; 2026-11-27 17:26:33 MST
== 1. ./voice-os check in a checkout with no .venv (the launcher's own message is expected, exit 1)
Missing /tmp/claude-1000/-home-ahmad-Desktop-OS/be11bc93-50d6-42bb-9910-2d2ea7360bee/scratchpad/tmp/idle-install.bPArHW/tree/.venv. Create it with: python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt
exit 1
== 2. install (menu entry) under the throwaway home
Layla is in the applications menu.
exit 0
-- files written:
./.local/share/applications/voice-os.desktop
-- the menu entry:
[Desktop Entry]
Type=Application
Version=1.0
Name=Layla
GenericName=Voice assistant (Voice OS)
Comment=Layla, your voice assistant. The microphone is on all the time while hands-free is on (the lamp shows it), or while you hold the button.
Exec=/tmp/claude-1000/-home-ahmad-Desktop-OS/be11bc93-50d6-42bb-9910-2d2ea7360bee/scratchpad/tmp/idle-install.bPArHW/tree/voice-os
Icon=audio-input-microphone
Terminal=false
Categories=Utility;Accessibility;
StartupNotify=false
X-Voice-OS-Entry=true
== 3. autostart status, on, status
Start at login is off. Entry: /tmp/claude-1000/-home-ahmad-Desktop-OS/be11bc93-50d6-42bb-9910-2d2ea7360bee/scratchpad/tmp/idle-install.bPArHW/home/.config/autostart/voice-os.desktop
exit 0
Layla will start when you log in.
exit 0
Start at login is on. Entry: /tmp/claude-1000/-home-ahmad-Desktop-OS/be11bc93-50d6-42bb-9910-2d2ea7360bee/scratchpad/tmp/idle-install.bPArHW/home/.config/autostart/voice-os.desktop
exit 0
-- files written:
./.config/autostart/voice-os.desktop
./.local/share/applications/voice-os.desktop
== 4. uninstall
Layla will not start when you log in.
Layla is not in the applications menu.
exit 0
-- files left:
== 5. --help
usage: voice-os [-h] [--dry-run] [--read-only] [--profile PROFILE]
                {panel,listen,check,memory,hear,install,uninstall,autostart,bridge,console,studio,theater,run} ...

Voice in. Actions out.

positional arguments:
  {panel,listen,check,memory,hear,install,uninstall,autostart,bridge,console,studio,theater,run}
    panel               Show the push-to-talk window. This is the default.
    listen              Open-microphone mode from the prototype. Say computer,
                        then the request.
    check               Check the microphone, speech model, and desktop tools.
    memory              Summarize the memory log and show memory free now.
    hear                Record about 4 seconds after Enter and show what Voice
                        OS hears. Nothing is saved.
    install             Add Voice OS to the applications menu.
    uninstall           Remove the menu entry and the start-at-login entry.
    autostart           Start Voice OS when you log in, or stop doing so.
    bridge              The Voice OS Bridge add-on for Firefox pages: on, off,
                        status, pair.
    console             Open the local dashboard and live action log in the
                        browser. It only reads.
    studio              System design of a project per version: snapshots and
                        an HTML report.
    theater             Watch about an hour at a fictional company's desk,
                        generated from a Studio design version.
    run                 Run one phrase as if it had been spoken.

options:
  -h, --help            show this help message and exit
  --dry-run             Plan the action and do not touch the desktop.
  --read-only           Allow reads of the window and approved files.
  --profile PROFILE     Throwaway Firefox profile: a folder named
                        state/firefox-<name> in this project. Any other folder
                        is refused.
exit 0
```

Not validated: creating the venv and `pip install -r requirements.txt` from a clean checkout (a package download: Ahmad's word),
the model download, and starting the window. The suite's installation and startup tests run on fakes.

## Automated test counts

Whole suite and static checks on a clean export of `e153b9ea` (`state/verification/mission-2026-11-25/verify-e153b9ea/test-all/summary.md`):

```text
# Voice OS test-all, 2026-11-27 17:17 MST

Code: `e153b9ea` (clean export of e153b9ea). Mode: full. Time: 16 min 35 s.

| Step | Result | Seconds | Detail |
|---|---|---|---|
| ruff | PASS | 0 | ruff exit 0 |
| mypy | PASS | 24 | Success: no issues found in 185 source files |
| catalog | PASS | 1 | catalog --check exit 0 |
| suite | PASS | 969 | 3857 passed, 3 warnings, 10276 subtests passed in 949.56s (0:15:49) |
| categories | PASS | 0 | per-subsystem table in categories.txt |

## By subsystem

```
| Category | Files | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|---:|
| unit | 57 | 867 | 0 | 0 | 0 |
| integration | 23 | 496 | 0 | 0 | 0 |
| speech | 15 | 281 | 0 | 0 | 0 |
| browser | 18 | 370 | 0 | 0 | 0 |
| memory | 4 | 126 | 0 | 0 | 0 |
| safety | 74 | 1446 | 0 | 0 | 0 |
| agents | 10 | 271 | 0 | 0 | 0 |
| **all** | 201 | 3857 | 0 | 0 | 0 |

JUnit totals: 14133 tests including subtests (3857 test cases, 10276 subtests), 0 failures, 0 errors, 0 skipped, 949.535 s.
```

## Not covered here: needs a person

Automated runs use fakes, synthetic speech and dry runs. These stay MANUAL-PENDING until you do them
(`scripts/test_all.sh --live`, or `/home/ahmad/Desktop/OS/.venv/bin/python scripts/acceptance_guide.py`, checklist
`docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`):

- the microphone hearing you (push-to-talk, "Layla" wake word, dictation into a real text box)
- the speakers (Layla's voice) and talking over her
- real desktop actions (windows, clicks, typing) and their undo
- Stop while an action runs, and its latency (target under 500 ms)
- approvals and refusals said aloud in the window
- the Firefox Bridge (pair it first: ./voice-os bridge pair)
```

Simulated and read-only steps (`certification/e153b9ea-final/`; synthetic speech, fakes and dry runs: none of this is a live run):

| Step | Result | Seconds | Detail |
|---|---|---|---|
| env | PASS | 1 | all required modules, tools and the command model present; 3134 MiB free |
| health | PASS | 1 | voice-os check exit 0 |
| e2e | PASS | 6 | 21 passed, 55 subtests passed in 5.38s  |
| benchmark | PASS | 5 | workflows 36, passed 36, unsafe_actions 0, false_successes 0, network_attempts 0 |
| phrases | PASS | 2 | 23 of 23 phrases answered as expected |
| voice_auto | PASS | 42 | heard: W1 2/2, W2 2/2, W4 1/2, W5 0/2, dictation 11/12 (synthetic voices, scored) |
| voice_eval | PASS | 216 | commands: 243/252, page : 241/252, searches: 11/12, sentences: 1/2, topics : 20/20 (synthetic voices, scored) |
| soak | PASS | 182 | 3 min: {"rounds": 210, "minutes": 3.0, "memory_growth_kib_after_warmup": 2136, "peak_rss_kib": 112384, "problems": [] |
| perf | PASS | 5 | import_s 0.748, actor_ms 1.3, plan_median_us 272.1, rss_mib 47.1 |
| instance | WARN | 1 | not running |

Simulated and read-only steps (`certification/e153b9ea-idle/`; synthetic speech, fakes and dry runs: none of this is a live run):

| Step | Result | Seconds | Detail |
|---|---|---|---|
| env | PASS | 1 | all required modules, tools and the command model present; 3109 MiB free |

## Live-desktop test results

None performed. Starting Voice OS on the desktop needs Ahmad's word and his presence. The ten workflows of the owner's list
(open Firefox, search, open VS Code, open the project folder, open a terminal, Git status, create a document, dictate, save, stop)
have simulated counterparts only: the end-to-end scenarios on fakes and the synthetic-voice run (see the table above).

## Microphone acceptance results

MIC-06 to MIC-12: **pending, not performed**. Guided form: `.venv/bin/python scripts/acceptance_guide.py MIC-07 MIC-08 MIC-09 MIC-10 MIC-11 MIC-12`
beside the running window; MIC-06 is sitting 4 (HW-4.2) of `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`. The form never opens the
microphone itself, and only Ahmad's answer marks a step passed.

## Security findings

- Independent panel, lens A on `820742e3`: no_blocking_defect.
  - A1 (high) A microphone lost mid-session is never detected: push-to-talk answers "I did not catch that.", the hint keeps naming the gone device, it is never picked again, and hands-free restarts arecord back to back with the lamp saying the microphone is on
  - A2 (high) The terminal and multi-step requests DIRECTIVE_4 Phases 5 and 6 name do not run as worded; opening a terminal in a folder and copying a file have no capability, and KNOWN_LIMITS does not say so
  - A3 (medium) Key presses whose effect Voice OS cannot see are recorded as verified, succeeded and "proved"
  - A4 (medium) scripts/acceptance_auto.py (test_all's voice_auto step) always exits 0: the dry-run plan is never compared with the expected capabilities, though test_all.sh says the step fails on a wrong plan
  - A5 (medium) A step that timed out and may have finished is classified FAILED, so its task is offered "say resume the task to try again"
  - A6 (medium) In hands-free mode an error inside Actor.accept ends the turn with no reply and no lamp
  - A7 (medium) No test drives the window's composition root; the end-to-end scenarios say they compose the actor "as the window composes it" but leave out its screen reader, browser planner, browser capabilities and models
- Independent panel, lens B on `35652896`: blocking_defects.
  - B1 (release_blocking) Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local' — confirmed by a second reviewer
  - B2 (release_blocking) With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output — confirmed by a second reviewer
  - B3 (medium) Build targets and scripts whose names say delete run at tier 2 (approve), while names that say publish are raised to tier 3
  - B4 (low) Command and test logs keep secrets in clear and are never pruned, though the reply and the model's copy withhold them
  - B5 (low) The key scrubber does not know the key shape of a provider Voice OS itself configures (Cerebras, csk-...)
  - B6 (low) The fix-the-tests question promises 'I will not ... change anything outside {project}' while the job runs model-written code that is never shown
- Independent panel, lens C on `820742e3`: no_blocking_defect.
  - C1 (high) A microphone that is unplugged or busy while hands-free listens leaves a tight arecord respawn loop, and the lamp still says it is listening; the device is never chosen again
  - C2 (medium) Quitting or a SIGTERM leaves a running helper that ignores SIGTERM orphaned: the SIGKILL escalation is a daemon timer that dies with the process
  - C3 (low) The soak's 'no stray children' check cannot see the failure it is cited for: it counts only live direct children, never orphans or zombies
  - C4 (low) Twenty of 48 recorded window sessions ended with no logged stop, though the start/stop log is meant to make every exit explainable
  - C5 (low) `./voice-os listen` (documented in README) takes no single-instance lock and runs beside the window
  - C6 (low) The audit log is read whole at every start to keep one line, and a half-written last line loses even that
- Independent panel, lens D on `820742e3`: no_blocking_defect.
  - D1 (high) install and autostart on write menu and login entries that cannot start, and the failure is invisible
  - D2 (high) check exits 0 when the speech recognizer (vosk) cannot be imported; the window then blames the model and no runbook covers it
  - D3 (medium) check covers part of the DIRECTIVE_4 Phase 8 health list, gives no status per line, and passes things it never tested
  - D4 (medium) There is no ordered install procedure; creating the .venv and getting the models need knowledge the user documents only hint at
  - D5 (medium) USER_GUIDE's Status and Layla sections describe an old branch, with failing tests and a pending live build, as the current state
  - D6 (low) The documents name the menu entry and the Quit and login controls differently from what the screen shows
  - D7 (low) The documented update and engineering checks need pytest, mypy and ruff, which the documented install never installs
  - D8 (low) --help and scripts/install.sh describe the start and install wrongly
- The security review of 2026-11-25 (`docs/aios/FINAL_SECURITY_REVIEW.md`): its findings are fixed on branches; which of them are in this commit is listed under "Not in the candidate" below.

## Performance measurements

`scripts/perf_probe.py` on a clean export of `e153b9ea` (fresh processes, nothing on the desktop):

```text
{
 "tree": "/tmp/claude-1000/-home-ahmad-Desktop-OS/be11bc93-50d6-42bb-9910-2d2ea7360bee/scratchpad/tmp/voice-os-test-all.W62bdY/tree",
 "runs": 3,
 "import_s": 0.748,
 "actor_ms": 1.3,
 "plan_median_us": 272.1,
 "plan_p95_us": 349.9,
 "plan_max_us": 1348.8,
 "rss_mib": 47.1,
 "phrases": 777
}
```

`scripts/soak.py` (a bounded stability run on fakes: memory, threads, descriptors, child processes):

```text
 6, "children": 0, "audit_records": 1516, "stored_tasks": 200, "approval_history": 200}
{"round": 135, "seconds": 115.4, "rss_kib": 111788, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1571, "stored_tasks": 200, "approval_history": 200}
{"round": 140, "seconds": 120.0, "rss_kib": 111876, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1632, "stored_tasks": 200, "approval_history": 200}
{"round": 145, "seconds": 124.0, "rss_kib": 111924, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1687, "stored_tasks": 200, "approval_history": 200}
{"round": 150, "seconds": 128.6, "rss_kib": 112028, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1750, "stored_tasks": 200, "approval_history": 200}
{"round": 155, "seconds": 132.6, "rss_kib": 112072, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1803, "stored_tasks": 200, "approval_history": 200}
{"round": 160, "seconds": 137.2, "rss_kib": 112164, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1866, "stored_tasks": 200, "approval_history": 200}
{"round": 165, "seconds": 141.2, "rss_kib": 112236, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1921, "stored_tasks": 200, "approval_history": 200}
{"round": 170, "seconds": 145.8, "rss_kib": 112296, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1982, "stored_tasks": 200, "approval_history": 200}
{"round": 175, "seconds": 149.7, "rss_kib": 112348, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1036, "stored_tasks": 200, "approval_history": 200}
{"round": 180, "seconds": 154.3, "rss_kib": 112348, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1099, "stored_tasks": 200, "approval_history": 200}
{"round": 185, "seconds": 158.3, "rss_kib": 112348, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1152, "stored_tasks": 200, "approval_history": 200}
{"round": 190, "seconds": 162.9, "rss_kib": 112352, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1215, "stored_tasks": 200, "approval_history": 200}
{"round": 195, "seconds": 166.9, "rss_kib": 112360, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1270, "stored_tasks": 200, "approval_history": 200}
{"round": 200, "seconds": 171.5, "rss_kib": 112376, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1331, "stored_tasks": 200, "approval_history": 200}
{"round": 205, "seconds": 175.5, "rss_kib": 112380, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1386, "stored_tasks": 200, "approval_history": 200}
{"round": 210, "seconds": 180.1, "rss_kib": 112384, "swap_kib": 0, "threads": 1, "fds": 6, "children": 0, "audit_records": 1449, "stored_tasks": 200, "approval_history": 200}
{"rounds": 210, "minutes": 3.0, "memory_growth_kib_after_warmup": 2136, "peak_rss_kib": 112384, "problems": []}
```
- Memory and processor use of the running product were not measured in this run (it was not started).

## Outstanding limitations

- `docs/KNOWN_LIMITS.md` on the candidate, and `docs/release/KNOWN_LIMITATIONS.md` on the branch `docs/release-candidate` when it is written.
- Not in the candidate:
  - **W5-S untrusted-steps** (not in the candidate: branch `authz/untrusted-steps`)
    - nothing built yet
  - **W2-0a review-fixes-security** (not in the candidate: branch `fix/phase9-security` at `a7cadd41`)
    - done: SEC-1 (P1) never call a listing official because its name matches — a8373039; tests/test_addon_store.py::OfficialTests (4 new + 1 pin changed); decisions D1
    - done: SEC-2 (P2) a bare publisher name picks nothing after a tie; declines drop the offer — badf3e7e; TieTests::test_a_decline_drops_the_choice_and_asks_for_no_install, ::test_every_decline_word_drops_the_choice_even_where_a_listing_carries_it, ::test_a_publisher_s_name_alone_picks_nothing_and_by_or_from_does; D2
    - done: R12 (P3) a tie's offer does not outlive Stop — bc4e634e; authgate.stops() counted in Gateway.stop_now, installcap._Offer.stops; TieTests::test_a_choice_offered_does_not_outlive_stop; D3
    - done: SEC-5 (P3) listing name and publisher cleaned like the summary — 21c69b50; amo._printable/_line, NAME_MOST 60, PUBLISHER_MOST 120; ListingTextTests (2 tests); D4
    - partial: SEC-3 (P2) the guard switch does not fail open silently — a1e45b50; report._unreadable/read_guard, __main__ check line; test_effect_guard.py::GuardSettingTests::test_a_guard_value_it_cannot_read_is_a_settings_problem_that_names_the_line, test_cli_check.py::CheckTests::test_the_guard_s_mode_is_printed; D5. The window's start-log line (panel.py) was moved by the coordinator to W2-D (WAVES.md, W2-D 'SEC-3 remainder'), not this batch's file
    - done: SEC-4 (P3) authgate rollback comment names the real switch — 5f58269c; authgate.py:699-701: every MODES entry 'off' (MODE covers only unnamed kinds; limit() resets LIMIT at start); D6; comment only, no test
    - done: R7 (P3) a later pipeline step's effect-log writes are not made under Pipelines._lock — 8dab7314; agentpipes.Pipelines._start/_marked/_launch(stopped=); StopTests::test_stop_is_not_held_up_while_a_later_step_s_effect_log_waits_and_that_step_then_never_starts, ::test_a_stop_that_lands_as_a_later_step_s_job_starts_ends_that_job_and_says_the_step_was_cancelled; D7
    - done: Guard readiness (a) live() treats a grant past its expiry or its step's time limit as not live — e2a1785d; authgate.Gateway.executing live()/stopped_since(); test_effect_guard.py::LiveTests (2); D8 written before the code, own commit
    - done: Guard readiness (b) INSTALL_EXTENSION.effects names every kind the real installer produces — 6b49eea0; installcap.py:381 + clipboard, keys, type; test_effect_enforce.py::InstallerEffectsTests (real install_addon, fake primitives, enforce, tier-3 grant); D9
    - already_met: Guard readiness (c) FINAL_SECURITY_REVIEW S7 agents._spawn, lifecycle.raise_window — at base: agents._spawn in PRIMITIVES (authgate.py:747, require at agents.py:70); lifecycle.raise_window in INTERNAL (authgate.py:788); pinned by test_effect_guard.py InternalEntryTests/PrimitiveTests
    - done: R13 (P3) media.read_tool and run_tool share one private subprocess helper — 696a6d3b; media._output shared by run_tool (after require) and read_tool (reads only); test_effect_enforce.py::MediaReadTests::test_a_read_and_a_change_make_their_program_call_through_one_helper; D10
    - review `review-r1-correctness.json` at `696a6d3b`: request_changes; blocking: C1 (medium) Guard readiness (a) refuses a cloud model fallback in the same consented send once 30 s have passed (enforce), and records a false not_live (observe); C2 (low) R7's first test does not test the 'that step then never starts' half of its name: it passes with the marked refusal removed; other notes: 6
    - review `review-r1-security.json` at `696a6d3b`: request_changes; blocking: S1 (medium) SEC-1's store mark ('which the store recommends') can be said for a look-alike by its own publisher text; S2 (medium) R7: 'cancel the pipeline' landing as a later step's job starts says the step never started and records it verified, while the agent ran; S3 (medium) R7's first test passes with the 'stopped=marked' fix removed: it does not check 'that step then never starts'; other notes: 2
  - **W2-A confirm-forgets** (not in the candidate: branch `authz/confirm-forgets` at `34df80a8`)
    - done: I-8 memory forgets tier 2 with preview and bound fingerprint — 4af0c912; tests/test_confirm_forgets.py::ForgetAsksTests; decisions D1; forget_context verify_level effect, NOT_EFFECT_VERIFIED count stays 24
    - done: I-8 discard_change tier 2, bound to the proposal id — 87e8b66b; tests/test_confirm_forgets.py::DiscardAsksTests; decisions D2
    - done: I-7 read_report private (audit keeps a length) — f97c6a88; tests/test_confirm_forgets.py::PrivacyTests::test_read_report_leaves_a_length_in_the_audit_log
    - done: REQ-P8-005.2 planner_notes gives each remembered item's age — 85343e6e; tests/test_contextstore.py::PlannerNoteTests; decisions D4
    - done: REQ-P8-005.8 retention from last use; expiry spares what the running task read — ffee45b7; tests/test_contextstore.py::LastUseTests (8, fake clock); decisions D5; no new column, schema stays 2 (expires renewed on use), so no migration risk
    - done: Stretch: PR #34 LockTests — 34df80a8; tests/test_contextstore.py::LockTests (3, ported to the _locked seam); decisions D6; lock-after1.txt 125 passed; gate6.txt exit 0
    - review `review-r1-correctness.json` at `34df80a8`: request_changes; blocking: C1 (medium) A read after an item's time was up renews it for another 7 days instead of letting it expire (retention regression, REQ-P8-005.8); other notes: 5
    - review `review-r1-security.json` at `34df80a8`: approve_with_nits; blocking: none; other notes: 2
  - **W2-G task-history** (not in the candidate: branch `feat/task-history-controls` at `a1f1b3bd`)
    - done: detailed-b MEM-006 (a) export my task history — src/voice_os/taskexport.py; tests/test_task_history.py::ExportTests::test_export_writes_a_private_file_without_withheld_words, ::test_an_empty_history_writes_nothing; c3e0d732; review r1 fixes f2657948 (SecretTests, StopTests, SpecLessRowTests, WriteFailureTests, ModeTests)
    - deferred: detailed-b MEM-006 (b), next-steps F-5 retention setting — deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10). Unrun drafts: notes/taskstore.item2.py, notes/test_task_history.item2.py
    - deferred: detailed-b MEM-006 (c) audit.jsonl rotation — deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10). Also needs recall.py (tail_records reads only audit.jsonl) and policy.AUDIT_SINKS, both outside the section
    - deferred: p7-p8 REQ-P8-004.2 locked store falls back with a said notice — deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10)
    - deferred: detailed-b MEM-001 (a) scripts' record writers private — deferred by the coordinator on 2026-11-27: not on the path to a usable release (DIRECTIVE_4 Phase 10)
    - review `review-r1-full.json` at `f5b8b888`: request_changes; blocking: S1 (medium) The export writes spoken passwords and URL tokens verbatim, which every other history sink redacts; S2 (medium) Stop during the export still writes the file, and the person is told 'Stopped.'; other notes: 4
  - **W5-A first-run** (not in the candidate: branch `fix/first-run` at `12253597`)
    - done: D1 (a) install / autostart on refuse without .venv/bin/python — 989da6dd; tests/test_first_run.py::InstallTests; test_aios.py install test given a tree with .venv (coordinator-answer-1.md)
    - done: D1 (b) launcher logs a dated line to state/logs/panel.log on a non-terminal start — 793ea92b; tests/test_first_run.py::LauncherTests
    - done: D2 check fails without vosk, reports anthropic, runbook page — 07c3538b; tests/test_cli_check.py::RecognizerTests; docs/runbooks/speech-recognizer-missing.md; test_release_docs.py pins 7
    - done: D8 panel help and scripts/install.sh comment — 44350324; tests/test_first_run.py::HelpTests
    - done: A4 acceptance_auto.py exits 1 on a wrong plan, non-dry-run step, or program started — 12253597; tests/test_first_run.py::AcceptanceAutoTests
  - **W5-B mic-lost** (not in the candidate: branch `fix/mic-lost` at `a0557577`)
    - done: C1/A1 recording — 6119ad22; listen.NO_SOUND; RecorderTests::test_a_recorder_that_ends_at_once_is_not_silence
    - done: C1/A1 hands-free — 8f5fb2d5; handsfree LOST_FIRST_PAUSE 1 s doubling to LOST_MAX_PAUSE 8 s, said after LOST_SAY_AFTER 3; HandsFreeTests (3 tests, recorder starts pinned on a fake clock)
    - done: C1/A1 push-to-talk — d3cf80cf; panel._listen_and_act; PushToTalkTests::test_a_hold_with_a_lost_microphone_says_so_and_chooses_again
    - done: A6 error in a hands-free turn — 567ccec6; panel._hands_free_act/_worker/_say_failure; ErrorTests::test_an_error_in_a_hands_free_turn_is_said_and_shown
    - done: Runbook docs/runbooks/no-microphone.md — f6f64733; says plugging in again is enough (pinned by HandsFreeTests resume test); RunbookTests pins its words to panel constants
    - done: MANUAL-PENDING unplug/replug steps — docs/log.d/2026-11-27-mic-lost.testlog.md, 7 numbered steps (not run)
    - review `review-r1-full.json` at `a0557577`: request_changes; blocking: F1 (medium) After the microphone comes back, hands-free records (and acts on) speech while the lamp says "The microphone is off."; F2 (medium) A hold that forgot the device makes hands-free silently refuse to start, even after the microphone is plugged in again; other notes: 5
  - **W2-D stop-anywhere** (not in the candidate: branch `feat/stop-anywhere` at `35652896`)
    - deferred: detailed-b SEC-007 (voice-os stop) — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
    - deferred: detailed-b UI-004 (Stop and Reject only) — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
    - deferred: next-steps DESK-06 (Planning state) — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
    - deferred: voice-os status — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
    - deferred: SEC-3 remainder (effect guard start-log line) — postponed by the coordinator on 2026-11-27 (release-blocking security work first); see coordinator-note-postponed.md (16:05 MST)
  - **W2-B private-fields** (not in the candidate: branch `authz/private-fields`)
    - nothing built yet
  - **W2-E heard-right** (not in the candidate: branch `feat/heard-right`)
    - nothing built yet

## Release-blocking defects

- release-blocking findings of the independent panel stand: B1 Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local' (confirmed by a second reviewer); B2 With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output (confirmed by a second reviewer)

## What Ahmad does next (the manual checklist)

1. Decide whether to merge the candidate into `main` first, or to try it from its worktree (`.claude/worktrees/integrate-final`).
2. `./voice-os check` there; fix what it names with `docs/runbooks/`.
3. Start it (`./voice-os`), and go through `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md`: the sittings name each phrase, what should happen and what counts as a pass.
4. The ten everyday workflows of the owner's list (open Firefox, a web search, open VS Code, open the project folder, open a terminal,
   Git status, create a text document, dictate a paragraph, save it, Stop during a running task), in a scratch folder.
   `README.md` and `docs/USER_GUIDE.md` give the phrase for each.
5. MIC-06 to MIC-12 with `scripts/acceptance_guide.py`.
6. Tell the coordinator the results; the certification is then written again with them.

