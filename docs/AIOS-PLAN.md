# AIOS on Voice OS — environment report and plan

Brief: "AIOS — Autonomous General Intelligence Operating System, Master
Engineering Prompt", pasted 2026-10-30. It says to inspect first and to adapt
an existing repository. This repository already runs the brief's first
vertical slice, so AIOS is built here as Voice OS, not as a second app.
`~/Desktop/aios` (a different spec, phase 0) and `~/Desktop/OS-req-Claudi` were
read, not changed.

## Environment (read-only inspection, 2026-10-30)

| Item | Found |
|---|---|
| Distribution | Ubuntu 26.04.1 LTS, kernel 7.0.0-38 |
| Desktop, display | XFCE on X11 (`DISPLAY=:0.0`, no Wayland) |
| CPU, memory, GPU | Intel i3-N305, 8 threads; 7.4 GiB RAM (2.3 GiB free at the check); Intel UHD (Alder Lake-N), no discrete GPU |
| Disk | 237 GB free of 303 GB on /home |
| Audio | PipeWire with pipewire-pulse; capture: DMIC (`plughw:0,6`), DMIC16kHz, analog; playback: analog speaker and HDMI; `wpctl` present, `pactl` absent |
| Runtimes | Python 3.14.4 (`.venv`, system site packages); Node 22.22.1, npm 9.2.0 |
| Git | 2.53.0, user Ahmad Droobi; remote `ahmaddroobi99/voice-os` |
| Browsers | Firefox 159 snap (rev 9137, `mpris` slot); no Chromium or Chrome; `geckodriver` from the snap |
| Accessibility | AT-SPI bus running, pyatspi works; Firefox is not in the tree |
| Speech | Vosk 0.3.45 with small en-us 0.15 and lgraph 0.22; Piper 1.8 voices Ryan and Amy (ClassroomOS venv, onnxruntime 1.31); no Whisper, Silero or wake-word engine |
| Automation | xdotool, wmctrl, xprop, xwininfo, xclip, ImageMagick `import`, Tesseract, gdbus; no python-xlib, Playwright or Selenium |
| Python libraries | PySide6, PyQt6, PyGObject, pydantic and PyYAML importable (system packages) |
| Model runtimes | No Ollama; port 11434 closed; Docker present |
| Other repositories | `~/Desktop/aios` (private AIOS spec repo, phase 0), `~/Desktop/OS-req-Claudi` (its run harness, at the phase 1 install gate), `~/Desktop/AIOS-main (2)` (unrelated agiresearch/AIOS download) |

## The brief's slice on this machine

| Brief stage | Voice OS today |
|---|---|
| Microphone | Push-to-talk window; `arecord` only while the button or Space is held |
| Speech to text | Vosk small model; command grammar with n-best whole-phrase rule; free speech on pages; median decode 0.155 s |
| Wake word | "AIOS" is accepted before any command ("a i o s", "a is", "i owe us", …); push-to-talk decides when to listen |
| Intent | Deterministic phrase tables and parser; no model call |
| Permission | Tier computed in code (`registry.py`, `policy.py`); tier 2 asks approve; tier 4 refused; dry-run and read-only modes |
| Action | Typed capabilities with timeouts; xdotool, MPRIS, wpctl, allowlisted URLs |
| Observed result | Each capability has an independent `verify()`; audit line in `state/audit.jsonl` |
| Voice feedback | Piper (Ryan), espeak fallback |

Demonstrated 2026-10-30 with `scripts/slice_demo.py "AIOS, open Firefox."`:
Piper audio in place of the microphone → heard "a i o s open firefox" (176 ms)
→ open_app firefox → launch_application tier 1 → allow → "Firefox is open."
(297 ms) → verified by the active window → reply synthesized. A real
microphone run is a manual step.

## Technology choices

| Brief candidate | Choice now | Why |
|---|---|---|
| PySide6 | Keep GTK 3 | Working window; PySide6 is importable if a tray or overlay rewrite is wanted |
| faster-whisper / whisper.cpp | Keep Vosk | 0.155 s decodes and ~170 MB on this CPU; Whisper needs installs and a model download (gate) — benchmark first |
| Silero VAD | Not needed yet | Push-to-talk bounds each utterance; always-on listening is not allowed by AGENTS.md |
| Piper | Kept | Already local |
| AT-SPI2 | Used where exposed | Firefox is absent from the tree |
| python-xlib / XTest | xdotool, wmctrl, xprop | Present, unprivileged |
| Playwright | Not installed | It cannot drive the signed-in daily Firefox. Current adapters: allowlisted URLs, keys and wheel, OCR clicks checked by window title, MPRIS. A Playwright adapter for an automation-owned profile is a later option |
| Ollama / cloud adapters | Not installed | One small model at a time fits 7.4 GiB; install and provider choice are gates |
| SQLite | Not yet | Audit log is JSONL; a context store with view and delete is planned |
| XDG autostart | Built | First-run question and a Settings switch; nothing written without your choice |

## Brief milestones (§11)

| Milestone | State |
|---|---|
| 1 Desktop foundation | Partial: window, microphone, speech, voice, launcher and start-at-login code, one instance, error log. "Log in → starts → speak" is manual |
| 2 OS control | Mostly: open, focus and start apps; switch; scroll; tabs; window title. Missing: minimize, maximize, close window |
| 3 Dictation | Built for Firefox fields, listed text editors and VS Code (spoken confirmation), proven by keys, stops on focus change; terminals refused. Microphone run manual |
| 4 Browser intelligence | Partial: pages, searches, scrolling, tabs by name, YouTube results, page reading, find on page, selection, your GitHub repositories by address, README, web forms with approved submit. Missing: picking elements by meaning, summaries |
| 5 AI planning | Several commands in one hold run as checked steps; model provider and open-ended planner are not built |
| 6 Hardening | Partial: tests, diagnostics, logs, install and uninstall; performance profile incomplete |

## Brief scenarios (§12)

| # | Instruction | State |
|---|---|---|
| 1 | Open Firefox | Live, verified with synthetic speech; microphone run manual |
| 2 | Go to GitHub | Built (`go to git hub`); live manual |
| 3 | Search for ClassroomOS | Built as the GitHub follow-up; live manual |
| 4 | Scroll down | Built; live manual |
| 5 | Click the relevant repository | Built: by name or position, checked by title; live 2/2 signed out |
| 6 | Read this page | Built (OCR of the visible page); live |
| 7 | Summarize it | Needs a model provider (gate) |
| 8 | Start dictation | Built for Firefox fields, text editors, VS Code; live synthetic |
| 9 | Write a paragraph | Dictation inserts the spoken words; generated text needs a model |
| 10 | Stop dictation | Built |
| 11 | Switch to VS Code | Built |
| 12 | Stop AIOS | Built: spoken, Stop button, Escape |

## Decisions recorded 2026-10-30

1. No new models or installs yet.
2. Start at login: enabled by you at 12:03; left as it is.
3. Dictation: browser fields, text editors and VS Code (spoken confirmation);
   terminals excluded; Enter never pressed.
4. `~/Desktop/aios` stays separate. Voice OS is the desktop layer; AIOS
   orchestration (intent, planner, permission) sits above it later.

## Next steps, in order

1. Your microphone run: `scripts/acceptance_guide.py`, steps 1–29.
2. Phase 5, universal desktop interaction: minimize, maximize and close
   windows (close waits for approve), menus, horizontal scroll, copy and
   paste between apps, folders, clicking a visible label by OCR.
3. Phase 6, browser agent: page elements by meaning, summaries (needs a
   model decision), downloads, history.
4. Phase 7, read-only repository investigation by voice; tests and commits
   only after approval.
5. Phase 8, a local context store with view and delete.
6. Phases 9–10: orchestration over the registry, then benchmarks and limits.
