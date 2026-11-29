# Using Voice OS day to day: the nine things you do

> **Superseded on 2026-11-28.** This document describes commit `4c8b5aa6` as certified on 2026-11-27 and is kept as the
> record of that certification. The current state of every requirement, the known limits and the release status are in
> [VOICE_OS_SYSTEM_SPECIFICATION.md](VOICE_OS_SYSTEM_SPECIFICATION.md) and
> [VOICE_OS_RELEASE_REPORT.md](VOICE_OS_RELEASE_REPORT.md).

Written 2026-11-27 23:02 MST for the owner's certification directive of 2026-11-27. Tested commit: `4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9`
(local branch `integrate/finish-2026-11-22`, version 1.0.0). Release decision for that commit: **FAIL**
([VOICE_OS_RELEASE_CERTIFICATION.md](VOICE_OS_RELEASE_CERTIFICATION.md)).

The full guide is [USER_GUIDE.md](USER_GUIDE.md): what you can say, the settings, privacy and the log files. This
page does not replace it. It gives the nine everyday actions the directive names, exactly as the tested commit
implements them, and says how each was checked.

## The nine actions

### C01: Install Voice OS

1. `sudo apt install python3-venv python3-gi gir1.2-gtk-3.0 python3-pyatspi alsa-utils xdotool wmctrl x11-utils tesseract-ocr xclip espeak imagemagick firefox` (owner's word)
2. in the checkout `python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt` (owner's word, downloads)
3. put models/vosk-model-small-en-us-0.15/ (required) and models/vosk-model-en-us-0.22-lgraph/ (optional: the window started by `./voice-os` loads only the small model) in models/ by hand
4. optional `./voice-os install` or `./voice-os install --autostart` (menu entry 'Layla'; `scripts/install.sh` runs the same).

- Where it is in the code: README.md:83-133; voice-os:5 (the venv line); src/voice_os/paths.py (model folders); src/voice_os/__main__.py:41-42,178-181 and src/voice_os/lifecycle.py:123 (install)
- How it was checked: Recorded in certification/e153b9ea-idle/install-isolated.txt (the same code as 4c8b5aa6): the launcher's refusal without `.venv` (`./voice-os check`, exit 1); then, on the same clean export with the main checkout's `.venv` and a throwaway home, `python -m voice_os install`, `autostart` and `uninstall` (exit 0). Steps 1 to 3 were only read: nothing was installed.
- Note: There is no single install command. `./voice-os install` only adds the menu entry, and it needs `.venv`: without it the launcher refuses. An install made another way (for example `python -m voice_os install` with a different Python), or a `.venv` that is removed later, leaves a menu entry that cannot start, and nothing says so (D1).

### C02: Run diagnostics

`./voice-os check` (exit 1 on a missing speech model, one of arecord/xdotool/tesseract/xclip/espeak/firefox/import, no microphone listed, no GTK, or an unreadable host); also `scripts/diagnose.sh` (check + autostart status), `./voice-os bridge status`, `./voice-os memory`, `./voice-os hear`.

- Where it is in the code: src/voice_os/__main__.py:38,70,361-440; scripts/diagnose.sh:4-7; __main__.py:203-206 (bridge status), 145 (memory), 118 (hear)
- How it was checked: Recorded output: certification/4c8b5aa6-final/health.log (exit 0 on this machine, run as `python -m voice_os check` from the export with the main .venv). Tests: tests/test_cli_check.py (fakes). hear/memory/bridge status: reading only.
- Note: There is no `voice-os doctor`. check misses vosk/anthropic (D2) and several areas (D3).

### C03: Start Voice OS

`./voice-os` (same as `./voice-os panel`; `./voice-os --read-only` allows no writes or launches), from a terminal in an X11 session, or the applications-menu entry 'Layla'.

- Where it is in the code: voice-os:8; src/voice_os/__main__.py:68,109,212; src/voice_os/panel.py:257; src/voice_os/lifecycle.py:65 (Name=Layla)
- How it was checked: Reading only for the tested commit (not started: environment.txt and instance.log say not running). Historical real starts in /home/ahmad/Desktop/OS/state/logs/panel.log up to 2026-11-21.
- Note: There is no `voice-os start`. A refused start prints its reason and writes nothing to `state/logs/panel.log`, so after a start from the menu or at login the reason is seen nowhere: 'The status window needs a graphical session.', 'The status window needs GTK 3, which did not load: ...'. 'Voice OS is already running.' is not a failure: the running one shows its details window.

### C04: Activate microphone input

No command: listening is on from the first start (hands-free default). To toggle: left-click the orb; the details window's big button ('Start listening' / 'Listening · say a command — click to stop'); Settings → 'Hands-free: listen for commands'; say 'hands free on'/'Layla, hands free off'. Holding Space while the details window has the keyboard records one phrase.

- Where it is in the code: src/voice_os/lifecycle.py:142-149; src/voice_os/panel.py:424 (orb on_left=_flip_listening), 179-181 (talk_label), 530, 613; src/voice_os/orb.py:702-709
- How it was checked: Reading only; orb and window tested on fake GTK (tests/test_orb.py); never seen on the screen at 4c8b5aa6.
- Note: `./voice-os listen` is the older open-microphone mode ('computer' wake word) and takes no instance lock (C5).

### C05: Execute a basic voice command

With Voice OS running, say `what can I say` or `open firefox` (simple commands need no name), then `Layla, search the web for cats`. Microphone check without the window: `./voice-os hear`. Typed check without a microphone: `./voice-os run --dry-run "open mousepad"`.

- Where it is in the code: README.md:145-147; src/voice_os/__main__.py:57-65,88-94 (run), 118 (hear)
- How it was checked: Simulated: certification/4c8b5aa6-final/phrases.log 23 of 23 typed phrases ('what can I say' answered with an overview, 'open mousepad' -> 'Mousepad would be opened.'); voice_auto/voice_eval synthetic speech. No live spoken command at 4c8b5aa6.
- Note: README step 8 says 'what can I say' speaks the list of phrases; it speaks an overview (docs-first-run review r1 C2).

### C06: Stop the current task

Press **Stop** (or Escape) in the details window. Open that window before a long step starts (right-click the orb while it is idle): while Voice OS works, the orb lets clicks through, so the window cannot be opened from the orb then (N-tasks-3). A spoken stop is not heard while a step runs or while Layla speaks (S3). Between commands, or while a question waits, say `stop` (also `cancel`, `cancel everything`, `stop listening`, `stop writing`, `stop dictation`; no name needed in hands-free).

- Where it is in the code: docs/USER_GUIDE.md:304-330; src/voice_os/panel.py:539-541 (Stop button -> stop_now at 894), 950 (Escape); src/voice_os/ptt.py:53 (stop words)
- How it was checked: Tests on fakes with real child processes (tests/test_cancel_safety.py StubbornHelpers); phrases.log 'stop' -> 'Stopped.' (typed). No live Stop at 4c8b5aa6.
- Note: Stop does not quit Voice OS. There is no `voice-os stop` command.

### C07: Shut down Voice OS

Right-click the orb → details window → Settings → **Quit Layla**; or Ctrl+C in the terminal that started it (SIGTERM and SIGHUP also end it cleanly). Closing the details window only hides it.

- Where it is in the code: src/voice_os/panel.py:623-626 (Quit Layla -> _quit 709), 833 and 870 (signals), 1397 (_on_destroy); README.md:148-149
- How it was checked: Reading only, plus tests/test_agentjobs.py::CancelTests::test_quitting_voice_os_ends_running_jobs_before_it_exits (Panel._on_destroy on a stand-in). Historical: panel.log 'stopped: signal SIGTERM' 2026-11-21.
- Note: C2: a helper that ignores SIGTERM can be orphaned on Quit. `./voice-os uninstall` removes the entries, it does not stop a running Voice OS.

### C08: Read logs

No logs command. Files under the running checkout: `state/logs/panel.log` (start/stop with reason and errors, only when started without a terminal), `state/audit.jsonl` (or say `show the log`, `what failed`, `what was i doing`), `state/logs/memory.log` (summarised by `./voice-os memory`), `state/logs/model-usage.jsonl`, `state/approvals.jsonl`; `./voice-os console` opens a read-only dashboard and live action log in the browser.

- Where it is in the code: docs/USER_GUIDE.md:715-734; src/voice_os/lifecycle.py:239 quiet_output; src/voice_os/panel.py:278,306 (_life); src/voice_os/__main__.py:48-49,86-87 (console), 145 (memory)
- How it was checked: Reading only; quiet_output tested in a real child process (tests/test_aios.py::LifecycleTests::test_without_a_terminal_errors_are_logged_and_heard_words_are_not). The real panel.log was read (start/stop lines).
- Note: Started from a terminal, start/stop and errors go to that terminal only. A menu start without .venv leaves nothing (D1 b).

### C09: Recover from a failed startup

There is no recovery command. Start `./voice-os` from a terminal to see why it does not start: the refusals are printed there and never reach `state/logs/panel.log`. 'Missing <checkout>/.venv. Create it with: ...': run that line in the checkout. 'The status window needs a graphical session.' or '... needs GTK 3 ...': run `./voice-os check`. 'Voice OS is already running.' is not a failure: the running one shows its details window (right-click the orb if you do not see it); only if `./voice-os memory` reports more than one Voice OS process (a second checkout), quit the one you do not want with Settings → Quit Layla in its details window. Errors after a start from the menu or at login are in `state/logs/panel.log`. Then `./voice-os check`, and the page in docs/runbooks/ for each failing line.

- Where it is in the code: voice-os:4-7; src/voice_os/panel.py:256-275; src/voice_os/__main__.py:145-163 (memory), 361 (check); docs/runbooks/README.md; docs/USER_GUIDE.md:598-740
- How it was checked: Launcher message recorded (install-isolated.txt step 1); runbooks pinned by tests/test_release_docs.py RunbookTests; none of the runbook Confirm steps was run (docs/runbooks/README.md:28-30).
- Note: A stale lock needs no action (flock is freed when the process dies). 'The speech model did not load.' has no runbook (D2).

## How far these are verified

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| GF1 | Installation commands are verified | yes | 2 cited | pending | **FAILED: an open defect fails it** | D1 |
| GF2 | Startup commands are verified | yes | 2 cited | older result only | **pending: needs a person** | - |
| GF3 | Voice activation commands are verified | yes | 1 cited | older result only | **pending: needs a person** | - |
| GF4 | Stop and shutdown commands are verified | yes | 2 cited | pending | **FAILED: an open defect fails it** | C2 |
| GF5 | Troubleshooting and log-access instructions are verified | partly | 3 cited | pending | **FAILED: an open defect fails it** | D1, D2 |

None of the nine was run by a person on the tested commit. Voice OS was not started for this certification.

## When something goes wrong

The runbooks in [runbooks/](runbooks/) have one page per failure, each with what you see, why, and what to do.

