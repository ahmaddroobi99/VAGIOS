# Installing Voice OS on Xubuntu

> **Superseded on 2026-11-28.** This document describes commit `4c8b5aa6` as certified on 2026-11-27 and is kept as the
> record of that certification. The current state of every requirement, the known limits and the release status are in
> [VOICE_OS_SYSTEM_SPECIFICATION.md](VOICE_OS_SYSTEM_SPECIFICATION.md) and
> [VOICE_OS_RELEASE_REPORT.md](VOICE_OS_RELEASE_REPORT.md).

Written 2026-11-27 23:02 MST for the owner's certification directive of 2026-11-27. Tested commit: `4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9`
(local branch `integrate/finish-2026-11-22`, version 1.0.0). Release decision for that commit: **FAIL**
([VOICE_OS_RELEASE_CERTIFICATION.md](VOICE_OS_RELEASE_CERTIFICATION.md)).

The README's sections on prerequisites and the first run stay the reference. This page gives the installation in
order, as the tested commit implements it, and says which steps were verified and which were not.

## What is supported

Documents: README.md:64-74 'Voice OS supports an X11 session; it is developed and run on Ubuntu 26.04 with the Xfce desktop (Xubuntu) under X11 ... Wayland is not supported'; docs/ENV.md:7-9 Ubuntu 26.04.1 LTS (resolute), x11 XFCE :0.0; pyproject.toml:9 requires-python >=3.14. gates/environment.txt: Ubuntu 26.04.1 LTS, kernel 7.0.0-44, X11, XFCE, Python 3.14.4 (venv and system), PipeWire 1.6.2, Firefox 161.0. The machine matches the one documented configuration; no other Ubuntu or Xubuntu version, desktop or Python is claimed or was ever tested, and check only warns (exit 0) on Wayland.

The machine this certification ran on:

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

## Install

1. `sudo apt install python3-venv python3-gi gir1.2-gtk-3.0 python3-pyatspi alsa-utils xdotool wmctrl x11-utils tesseract-ocr xclip espeak imagemagick firefox` (owner's word)
2. in the checkout `python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt` (owner's word, downloads)
3. put models/vosk-model-small-en-us-0.15/ (required) and models/vosk-model-en-us-0.22-lgraph/ (optional: the window started by `./voice-os` loads only the small model) in models/ by hand
4. optional `./voice-os install` or `./voice-os install --autostart` (menu entry 'Layla'; `scripts/install.sh` runs the same).

- Where it is in the code: README.md:83-133; voice-os:5 (the venv line); src/voice_os/paths.py (model folders); src/voice_os/__main__.py:41-42,178-181 and src/voice_os/lifecycle.py:123 (install)
- How it was checked: Recorded in certification/e153b9ea-idle/install-isolated.txt (the same code as 4c8b5aa6): the launcher's refusal without `.venv` (`./voice-os check`, exit 1); then, on the same clean export with the main checkout's `.venv` and a throwaway home, `python -m voice_os install`, `autostart` and `uninstall` (exit 0). Steps 1 to 3 were only read: nothing was installed.
- Note: There is no single install command. `./voice-os install` only adds the menu entry, and it needs `.venv`: without it the launcher refuses. An install made another way (for example `python -m voice_os install` with a different Python), or a `.venv` that is removed later, leaves a menu entry that cannot start, and nothing says so (D1).

## Check the installation

`./voice-os check` (exit 1 on a missing speech model, one of arecord/xdotool/tesseract/xclip/espeak/firefox/import, no microphone listed, no GTK, or an unreadable host); also `scripts/diagnose.sh` (check + autostart status), `./voice-os bridge status`, `./voice-os memory`, `./voice-os hear`.

- Where it is in the code: src/voice_os/__main__.py:38,70,361-440; scripts/diagnose.sh:4-7; __main__.py:203-206 (bridge status), 145 (memory), 118 (hear)
- How it was checked: Recorded output: certification/4c8b5aa6-final/health.log (exit 0 on this machine, run as `python -m voice_os check` from the export with the main .venv). Tests: tests/test_cli_check.py (fakes). hear/memory/bridge status: reading only.
- Note: There is no `voice-os doctor`. check misses vosk/anthropic (D2) and several areas (D3).

## First-run checklist for Xubuntu

1. System packages (owner's word): `sudo apt install python3-venv python3-gi gir1.2-gtk-3.0 python3-pyatspi alsa-utils xdotool wmctrl x11-utils tesseract-ocr xclip espeak imagemagick firefox` (README.md:87-88).
2. In the checkout (owner's word, downloads): `python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt` (README.md:97; the same line voice-os:5 prints).
3. Put the speech models in models/ with their conf folder directly inside: models/vosk-model-small-en-us-0.15/ (required), models/vosk-model-en-us-0.22-lgraph/ (optional: the window started by `./voice-os` loads only the small model); download is the owner's step (docs/runbooks/speech-model-missing.md).
4. Optional: provider keys in ~/.config/voice-os/.env (mode 600) or a local Ollama (its model and address are in config/local-model.txt; `providers local` in config/agent.txt keeps every request on this computer); the Firefox Bridge add-on (browser-extension/voice-os-bridge/README.md, `./voice-os bridge on`, `./voice-os bridge pair`).
5. `./voice-os check` must exit 0 and print `Desktop session: X11`; fix each failing line with its page in docs/runbooks/. Note: it does not prove vosk imports (D2).
6. `./voice-os hear`, press Enter and say a command such as "open firefox" within 4 seconds; nothing is saved.
7. Optional, only after step 2: `./voice-os install` (or `./voice-os install --autostart`) adds the menu entry Layla.
8. Start in an X11 session: `./voice-os` in a terminal, or the menu entry Layla. The orb appears; a red lamp means the microphone is on.
9. Say `what can I say`, then `Layla, search the web for cats`.
10. To stop a task: keep the details window open (right-click the orb before the step starts; while it works the orb lets clicks through) and press Stop there. A spoken stop is not heard while a step runs; between commands, say `stop`.
11. To quit: right-click the orb, then Settings → Quit Layla (or Ctrl+C in the starting terminal).

## If it does not start

There is no recovery command. Start `./voice-os` from a terminal to see why it does not start: the refusals are printed there and never reach `state/logs/panel.log`. 'Missing <checkout>/.venv. Create it with: ...': run that line in the checkout. 'The status window needs a graphical session.' or '... needs GTK 3 ...': run `./voice-os check`. 'Voice OS is already running.' is not a failure: the running one shows its details window (right-click the orb if you do not see it); only if `./voice-os memory` reports more than one Voice OS process (a second checkout), quit the one you do not want with Settings → Quit Layla in its details window. Errors after a start from the menu or at login are in `state/logs/panel.log`. Then `./voice-os check`, and the page in docs/runbooks/ for each failing line.

- How it was checked: Launcher message recorded (install-isolated.txt step 1); runbooks pinned by tests/test_release_docs.py RunbookTests; none of the runbook Confirm steps was run (docs/runbooks/README.md:28-30).
- Note: A stale lock needs no action (flock is freed when the process dies). 'The speech model did not load.' has no runbook (D2).

## What was verified, and what was not

| ID | Requirement | Implemented | Tests cited, each one in the recorded run as passed | Live | Verdict | Open defects |
|---|---|---|---|---|---|---|
| R01 | Installation | partly | 3 cited | pending | **pending: needs a person** | - |
| R02 | Application startup | yes | 3 cited | older result only | **tests on fakes pass; live check pending** | - |
| I01 | Dependencies | partly | 2 cited | not needed | **FAILED: an open defect fails it** | D2 |
| I02 | Python environments | partly | none | pending | **pending: needs a person** | - |
| I03 | Package installation | partly | none | pending | **pending: needs a person** | - |
| I04 | Native libraries | partly | 1 cited | not needed | **FAILED: an open defect fails it** | D2 |
| I05 | Executable permissions | yes | 1 cited | not needed | **verified by reading the tested commit** | - |
| I06 | Configuration | yes | 2 cited | not needed | **verified by automated tests** | - |
| I07 | Startup scripts | yes | 3 cited | pending | **FAILED: an open defect fails it** | D1 |
| I08 | CLI entry points | yes | 3 cited | not needed | **verified by automated tests** | - |
| I09 | Browser integration dependencies | partly | 2 cited | pending | **pending: needs a person** | - |
| I10 | Audio subsystem dependencies | yes | 4 cited | older result only | **tests on fakes pass; live check pending** | - |
| I11 | Diagnostics | partly | 5 cited | not needed | **FAILED: an open defect fails it** | D2, D3 |
| GB1 | Installation succeeds from a clean checkout | partly | 1 cited | pending | **pending: needs a person** | - |
| GB2 | Dependencies and configurations are reproducible | partly | none | pending | **pending: needs a person** | - |
| GB3 | No undocumented installation steps are required | partly | 2 cited | pending | **pending: needs a person** | - |
| GB4 | Diagnostics accurately identify missing dependencies | partly | 2 cited | not needed | **FAILED: an open defect fails it** | D2, D3 |

**R01 Installation**: pending: needs a person.

- Voice OS has no installer: installation is apt packages + a venv + pip + hand-placed models (README.md:76-149), and `./voice-os install` only writes a menu entry. Tests use real files in a temp XDG home; the apt/venv/pip/model steps were never run (pip needs network and Ahmad's word). D1 and D2 (see GF1, GB4) make a broken install look successful.
- Code: `voice-os:4 launcher refuses to run without .venv/bin/python and prints the venv + pip command`, `requirements.txt:1 vosk==0.3.45, anthropic==1.15.0 (the only pinned packages)`, `src/voice_os/__main__.py:166 _lifecycle (install / uninstall / autostart: menu and login entries only)`, `src/voice_os/lifecycle.py:87 write_entry (atomic .desktop write, foreign entries left alone)`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`, `tests/test_aios.py::LifecycleTests::test_menu_entry_and_the_first_run_question`, `tests/test_aios.py::LifecycleTests::test_entries_follow_xdg_and_quote_the_command`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): steps 1-4 (launcher refuses without .venv, exit 1; install/autostart/uninstall exit 0 in a throwaway home)
- Live: pending. README.md:79-80 says the clean-checkout procedure 'has never been tried on a clean machine (MANUAL-PENDING)'; no recorded fresh venv/pip/model install for any commit.

**R02 Application startup**: tests on fakes pass; live check pending.

- No test calls run_panel itself; its parts (flock lock on a real file, request file, quiet_output in a real child process) are tested, the window and orb only on fake GTK. Not started at 4c8b5aa6 (gates/environment.txt: not running). Live check: README.md steps 7-9 and HARDWARE_ACCEPTANCE_CHECKLIST.md section 0.1 (start, `tail -n 3 state/logs/panel.log`, `./voice-os memory`). A start from a terminal writes its start line to the terminal, not to panel.log, so that check needs a start from the menu entry.
- Code: `voice-os:8 exec .venv/bin/python -m voice_os`, `src/voice_os/__main__.py:68 default command is panel -> _panel (212) -> panel.run_panel`, `src/voice_os/panel.py:257 run_panel (DISPLAY and GTK checks, SingleInstance lock, quiet_output when no tty, start/stop lines)`, `src/voice_os/panel.py:833 SIGTERM/SIGHUP/SIGINT handlers`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_one_window_at_a_time`, `tests/test_orb.py::SettingTests::test_a_second_launch_asks_the_running_window_and_falls_back_when_nobody_answers`, `tests/test_aios.py::LifecycleTests::test_without_a_terminal_errors_are_logged_and_heard_words_are_not`
- Simulated run: certification/4c8b5aa6-final/health.log: `python -m voice_os check` exit 0 on the real machine (not a window start); certification/4c8b5aa6-final/instance.log: 'Voice OS is not running.'
- Live: older result only. historical: /home/ahmad/Desktop/OS/state/logs/panel.log (real window starts on this laptop from the main checkout; 48 'Voice OS started' lines, the last 2026-11-21T18:58:36 start and 2026-11-21T19:42:18 'stopped: signal SIGTERM'; older code than 4c8b5aa6, run by Ahmad/agents, not a check of the tested commit)

**I01 Dependencies**: FAILED: an open defect fails it.

- The declared dependencies are present on this machine, but the health check cannot tell when the Python dependencies are missing (D2: check exits 0 with vosk unimportable). Transitive dependencies are unpinned (N-install-2). Fix for D2 is on fix/first-run, not merged.
- Code: `requirements.txt:1-3 vosk==0.3.45, anthropic==1.15.0`, `pyproject.toml:9-13 requires-python >=3.14, same two pins, dev extra pytest/mypy/ruff`, `src/voice_os/__main__.py:374 _check looks up 7 tools on PATH; it never imports vosk (src/voice_os/stt.py:102 imports it lazily)`
- Tests that passed in the recorded run: `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`, `tests/test_release_docs.py::RunbookTests::test_every_tool_is_named_with_its_package`
- Simulated run: certification/4c8b5aa6-final/env.log: modules vosk, gi, numpy, anthropic ok and 11 tools found, in the main checkout's .venv (not a fresh one)
- Live: not needed. Read-only on this machine 2026-11-27: pip freeze of /home/ahmad/Desktop/OS/.venv has vosk==0.3.45 and anthropic==1.15.0; dpkg-query shows every package of README.md:87-88 installed; pip check lists 15 broken requirements, none of vosk's or anthropic's.
- Open defects: D2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**I02 Python environments**: pending: needs a person.

- The launcher's venv check is verified by a recorded run on a clean export, but no test asserts it. Creating the venv from the documented command was not run (downloads). Live check: README.md steps 2 and 3 in a clean clone (the venv, then the models), then `./voice-os check` exit 0 and no 'GTK: MISSING'.
- Code: `voice-os:4-7 refuses without $ROOT/.venv/bin/python and prints `python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt`, `pyproject.toml:9 requires-python = ">=3.14"`
- Tests that passed in the recorded run: none cited
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): step 1 prints the launcher's 'Missing <tree>/.venv. Create it with: ...' and exits 1
- Live: pending. No fresh .venv was created at any recorded point of this run. The existing /home/ahmad/Desktop/OS/.venv/pyvenv.cfg: system site packages true, Python 3.14.4 (read 2026-11-27).

**I03 Package installation**: pending: needs a person.

- What is verified without it: the pins exist and match pyproject.toml, and the main .venv holds those exact versions. Not verified: that the pins resolve and install on Python 3.14 today, the transitive versions, and that Voice OS starts from such a venv.
- Code: `requirements.txt:1-3 (pip input)`, `README.md:93-101 step 2 (the documented pip command)`, `voice-os:5 (the same command in the launcher's message)`
- Tests that passed in the recorded run: none cited
- Live: pending. Not run: `pip install -r requirements.txt` in a fresh .venv downloads packages and needs Ahmad's word (brief). Nothing recorded for any commit.

**I04 Native libraries**: FAILED: an open defect fails it.

- GTK and AT-SPI are checked with real imports on the real machine. The one bundled native library, libvosk.so (in the vosk wheel, present in the main .venv), is never loaded by check, so a broken or missing one passes (D2); the window then only says 'The speech model did not load.' (panel.py:1112).
- Code: `src/voice_os/__main__.py:407-416 _check imports gi and Gtk 3.0 (GTK: MISSING -> exit 1)`, `src/voice_os/__main__.py:401-406 pyatspi import, optional`, `src/voice_os/stt.py:102 `from vosk import ...` only when a Transcriber is built; vosk/__init__.py dlopens libvosk.so at import`
- Tests that passed in the recorded run: `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`
- Simulated run: certification/4c8b5aa6-final/health.log lines 26-27: 'Accessibility: available', 'GTK: available' (real imports on this machine); env.log 'module vosk: ok'
- Live: not needed
- Open defects: D2 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**I05 Executable permissions**: verified by reading the tested commit.

- No test asserts the git modes; they were read with git ls-files -s; the recorded run on a clean export exercised the launcher only for its refusal. The entry mode 644 is asserted on a real file in a temp folder.
- Code: `git ls-files -s at 4c8b5aa6: voice-os 100755, scripts/install.sh, scripts/uninstall.sh, scripts/diagnose.sh, scripts/test_all.sh 100755`, `src/voice_os/lifecycle.py:94 written .desktop entries chmod 0o644`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_start_at_login_on_off_and_foreign_entries_are_left_alone`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): `./voice-os` ran from the export once and refused with exit 1 (no `.venv`); the other steps ran through `python -m voice_os` with the main checkout's `.venv`
- Live: not needed

**I06 Configuration**: verified by automated tests.

- Settings are read and written on real files in temp folders. The shipped config/approved-roots.txt and speech.py's Piper paths name folders of this laptop (N-install-1); README documents the Piper part only. Nothing to configure is required for a first start.
- Code: `src/voice_os/lifecycle.py:130-149 load_settings / save_settings (mode 600) / hands_free_wanted default True`, `config/approved-roots.txt (voice-os . and classroomos /home/ahmad/Projects/ClassroomOS)`, `src/voice_os/files.py:208 load_library (missing file -> this repository only)`, `src/voice_os/__main__.py:421 _check_optional prints the configured state`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_menu_entry_and_the_first_run_question`, `tests/test_private_state.py::WriterTests::test_settings_lock_token_reports_and_summaries`
- Simulated run: certification/4c8b5aa6-final/health.log lines 28-34: approved projects, model chain, cloud_files, Claude key, hands-free on, start at login off
- Live: not needed

**I07 Startup scripts**: FAILED: an open defect fails it.

- Entries are written and removed correctly in a temp XDG home (real files). D1 is shown by the recorded run itself: run through `python -m voice_os` with another checkout's `.venv`, install and autostart on report success in a tree whose own launcher cannot start, and a menu start then fails with no window and no log line. `./voice-os install` itself is refused without `.venv`. Fix on fix/first-run (989da6dd, 793ea92b), not merged.
- Code: `src/voice_os/lifecycle.py:60 entry_text (Name=Layla, Exec=<checkout>/voice-os, Terminal=false)`, `src/voice_os/lifecycle.py:116-127 set_autostart / set_launcher`, `scripts/install.sh:3, scripts/uninstall.sh:3, scripts/diagnose.sh:4-7 (thin wrappers of ./voice-os)`, `src/voice_os/__main__.py:166-187 _lifecycle: no check that ROOT/.venv/bin/python exists`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_start_at_login_on_off_and_foreign_entries_are_left_alone`, `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`, `tests/test_aios.py::LifecycleTests::test_entries_follow_xdg_and_quote_the_command`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): in a tree with no .venv, `python -m voice_os install` (run with the main checkout's .venv) printed 'Layla is in the applications menu.' exit 0 and `autostart on` 'Layla will start when you log in.' exit 0, right after the launcher in the same tree exited 1
- Live: pending. No menu start or login start is recorded at 4c8b5aa6. The autostart entry was never exercised by a real login in this run (TESTLOG.md line 502: 'start at login after a real login' MANUAL-PENDING).
- Open defects: D1 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**I08 CLI entry points**: verified by automated tests.

- Tests call __main__.main in process; the shell launcher is exercised only by the recorded scripted run. The `panel` help still says 'Show the push-to-talk window.' though the default is the orb with hands-free on (D8, low, fix not merged).
- Code: `voice-os:8 (the documented entry point)`, `pyproject.toml:15-16 [project.scripts] voice-os = voice_os.__main__:main (only used by a `pip install .`, which no document gives)`, `src/voice_os/__main__.py:29-65 argparse: panel, listen, check, memory, hear, install, uninstall, autostart, bridge, console, studio, theater, run`
- Tests that passed in the recorded run: `tests/test_cli_flags.py::FlagTests::test_flags_before_or_after_run_are_kept`, `tests/test_cli_flags.py::DryRunTests::test_a_dry_run_of_several_steps_starts_nothing_and_says_so_in_the_log`, `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): step 5 `--help` exit 0 lists the 13 subcommands; certification/4c8b5aa6-final/phrases.log (23 of 23 through the typed path)
- Live: not needed

**I09 Browser integration dependencies**: pending: needs a person.

- Firefox is present; the Bridge add-on is unsigned and loads only as a temporary add-on by hand, and `check` has no Bridge line (part of D3). Live check: browser-extension/voice-os-bridge/README.md 'Pair and try it', then `./voice-os bridge status` says a pairing token exists.
- Code: `src/voice_os/__main__.py:374 check looks up `firefox` on PATH only`, `src/voice_os/__main__.py:190-209 _bridge on/off/status/pair`, `browser-extension/voice-os-bridge/README.md:1,20-29 (not installed; temporary add-on via about:debugging; permanent install needs Mozilla signing)`
- Tests that passed in the recorded run: `tests/test_release_docs.py::RunbookTests::test_the_bridge_and_the_model_chain_have_runbooks`, `tests/test_release_docs.py::BridgeFrameTests::test_the_bridge_manifest_reads_the_top_frame_only_and_known_limits_says_so`
- Simulated run: certification/4c8b5aa6-final/health.log line 9: firefox: /usr/bin/firefox; env.log: tool firefox found
- Live: pending. No recorded add-on load or pairing at 4c8b5aa6 (certification/4c8b5aa6-final/summary.md lists 'the Firefox Bridge (pair it first: ./voice-os bridge pair)' as needing a person). gates/environment.txt: Mozilla Firefox 161.0 (snap per dpkg firefox 1:1snap1).

**I10 Audio subsystem dependencies**: tests on fakes pass; live check pending.

- Tools are found and devices listed on the real machine; tests fake every probe. pactl is absent on this machine (command -v), so speakers come from aplay. Opening the microphone is never tested by check (D3 notes 'listed, not tested'); live check: `./voice-os hear` (USER_GUIDE.md section 7).
- Code: `src/voice_os/listen.py:20 capture_devices (`arecord -l`, lists, opens nothing)`, `src/voice_os/listen.py:50 playback_devices (`pactl list short sinks`, else `aplay -l`)`, `src/voice_os/__main__.py:374-392 check: arecord/espeak on PATH, 'Microphone: none listed' -> exit 1, speakers never fail`, `src/voice_os/__main__.py:118 _hear (records ~4 s, user-started)`
- Tests that passed in the recorded run: `tests/test_cli_check.py::SpeakerTests::test_without_pactl_aplay_lists_the_playback_devices`, `tests/test_cli_check.py::SpeakerTests::test_pactl_sinks_are_listed_and_the_dummy_sink_is_not`, `tests/test_cli_check.py::CheckTests::test_no_speaker_is_said`, `tests/test_speech_health.py::SpeakTests::test_espeak_still_speaks_when_piper_fails_and_that_counts_as_spoken`
- Simulated run: certification/4c8b5aa6-final/health.log lines 4,8,11-19: arecord, espeak found, 3 microphones and 5 speakers listed on the real machine (listed only, nothing opened)
- Live: older result only. docs/USER_GUIDE.md:23-24 and docs/TESTLOG.md: MIC-01 to MIC-05 confirmed by Ahmad at the microphone on 2026-10-31 (older code); TESTLOG.md:582 live hands-free restart with arecord -D plughw:0,6 running (2026-11 older commit).

**I11 Diagnostics**: FAILED: an open defect fails it.

- check is tested on fakes for every failure it knows, and ran for real on this machine. It does not detect a missing or broken vosk/anthropic (D2), does not look up wmctrl or xprop, has no Bridge, state/ or running-instance line, and only warns on Wayland (D3). D2's fix is on fix/first-run; D3 (W5-F) was never started.
- Code: `src/voice_os/__main__.py:361-418 _check (models, 7 tools, voice, microphones, speakers, session, host tier, accessibility, GTK)`, `src/voice_os/__main__.py:421-440 _check_optional (never changes the exit code)`, `scripts/diagnose.sh:4-7 (check + autostart status)`, `docs/runbooks/README.md (one page per check failure)`
- Tests that passed in the recorded run: `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`, `tests/test_cli_check.py::CheckTests::test_every_line_is_printed_and_exit_is_0_when_all_is_present`, `tests/test_cli_check.py::CheckTests::test_the_host_tier_is_printed_and_an_unreadable_host_exits_1`, `tests/test_cli_check.py::CheckTests::test_wayland_is_warned_and_x11_is_not`, `tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook`
- Simulated run: certification/4c8b5aa6-final/health.log: exit 0 on this machine (summary.md 'health PASS')
- Live: not needed
- Open defects: D2, D3 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**GB1 Installation succeeds from a clean checkout**: pending: needs a person.

- Verified on a clean export: the launcher refuses without .venv and install/autostart/uninstall write and remove only their entries. Not verified: apt packages, the venv, pip, the models, and a first start from that checkout (needs Ahmad's word for downloads).
- Code: `README.md:76-149 'From a clean checkout to a running Layla'`, `voice-os:4-7`, `src/voice_os/__main__.py:166 _lifecycle`
- Tests that passed in the recorded run: `tests/test_aios.py::LifecycleTests::test_command_line_install_status_and_uninstall`
- Simulated run: certification/e153b9ea-idle/install-isolated.txt (clean git-archive export of e153b9ea, throwaway home, 2026-11-27 17:26 MST; git diff e153b9ea..4c8b5aa6 touches only 6 document files): only the parts that need no download (launcher refusal, menu/login entries, uninstall, --help)
- Live: pending. README.md:79-80: never tried on a clean machine. No fresh venv, pip install or model placement recorded.

**GB2 Dependencies and configurations are reproducible**: pending: needs a person.

- Top-level pins are exact and the main .venv matches them, but about 13 transitive packages are unpinned and the models carry no version check or checksum (N-install-2); two configuration values name this laptop (N-install-1). Reproducibility can only be shown by a rebuild in a clean checkout.
- Code: `requirements.txt:1-3 (two exact pins, no transitive pins, no hashes)`, `pyproject.toml:10,13 (same pins, dev extra pinned)`, `config/approved-roots.txt (a laptop folder as second root)`, `src/voice_os/speech.py:25,35 Piper paths fixed to /home/ahmad/Projects/ClassroomOS`
- Tests that passed in the recorded run: none cited
- Simulated run: certification/4c8b5aa6-final/env.log ran with the main checkout's long-lived .venv (scripts/test_all.sh:25-27) and symlinked models (test_all.sh:103), not with an environment rebuilt from requirements.txt
- Live: pending. No rebuild of the environment from the declared files is recorded.

**GB3 No undocumented installation steps are required**: pending: needs a person.

- The steps are now written in order and each names the code it runs (D4 fixed in part). Still not written: a download address for the dictation model (optional), and the small model's address is marked 'not checked'. Only a run on a clean machine shows whether a step is missing.
- Code: `README.md:76-149 ordered procedure (merged with docs-first-run, e153b9ea)`, `docs/runbooks/speech-model-missing.md:32-52 model placement and the only download address`, `README.md:897-903 dev tools for the engineering checks`
- Tests that passed in the recorded run: `tests/test_release_docs.py::ReadmeTests::test_readme_has_prerequisites_and_supported_desktop`, `tests/test_release_docs.py::RunbookTests::test_an_install_in_a_runbook_waits_for_ahmads_word`
- Live: pending. README.md:79-80 says the procedure was written from a laptop where everything was already installed and was never tried on a clean machine.

**GB4 Diagnostics accurately identify missing dependencies**: FAILED: an open defect fails it.

- Missing models, the seven tools, no microphone, GTK and an unreadable host are detected (fakes). A missing vosk or anthropic is not (D2), nor wmctrl, xprop, the Bridge, an unwritable state/ or a Wayland session as a failure (D3).
- Code: `src/voice_os/__main__.py:361-418 _check`, `src/voice_os/stt.py:102 lazy vosk import`, `src/voice_os/panel.py:1107-1114 'The speech model did not load.'`
- Tests that passed in the recorded run: `tests/test_cli_check.py::CheckTests::test_a_missing_tool_model_or_microphone_exits_1`, `tests/test_release_docs.py::RunbookTests::test_every_check_failure_has_a_runbook`
- Simulated run: certification/4c8b5aa6-final/health.log exit 0 (everything present, so nothing missing was detected)
- Live: not needed. panel/D/out/nodeps.txt (panel D, 820742e3; code of _check unchanged at 4c8b5aa6): check exits 0 with vosk unimportable.
- Open defects: D2, D3 ([VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md))

**Not run: the package installation itself.** Creating a fresh `.venv` and `pip install -r requirements.txt` in a
clean checkout downloads packages. AGENTS.md section 3 makes installing a package a gate that waits for the owner's
"approved", so it was left undone. Until it is run, nobody has shown that a clean checkout installs with the
documented steps alone.

The recorded check on a clean export of `e153b9ea` (the same code as the tested commit) with a throwaway
home folder: `./voice-os check` in a tree without `.venv` (the launcher refuses, exit 1), then `install`,
`autostart` and `uninstall` run as `python -m voice_os …` with the main checkout's `.venv`.

```text
== clean export of e153b9ea at <scratch>/tree; throwaway home <scratch>/home; 2026-11-27 17:26:33 MST
== 1. ./voice-os check in a checkout with no .venv (the launcher's own message is expected, exit 1)
Missing <scratch>/tree/.venv. Create it with: python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt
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
Exec=<scratch>/tree/voice-os
Icon=audio-input-microphone
Terminal=false
Categories=Utility;Accessibility;
StartupNotify=false
X-Voice-OS-Entry=true
== 3. autostart status, on, status
Start at login is off. Entry: <scratch>/home/.config/autostart/voice-os.desktop
exit 0
Layla will start when you log in.
exit 0
Start at login is on. Entry: <scratch>/home/.config/autostart/voice-os.desktop
exit 0
-- files written:
./.config/autostart/voice-os.desktop
./.local/share/applications/voice-os.desktop
== 4. uninstall
Layla will not start when you log in.
Layla is not in the applications menu.
exit 0
-- files left:
```

