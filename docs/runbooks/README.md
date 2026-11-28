# Runbooks

One page per failure `./voice-os check` reports, and for the two features it does not check that fail the same way
(the Firefox Bridge and the model chain). Each page says what you see, why, the commands that fix it, and how to
confirm. Written 2026-11-22 against `250b2449` (`src/voice_os/__main__.py` `_check`, `_check_optional`, `_bridge`);
`tests/test_release_docs.py::RunbookTests` fails when `_check` gains a failure with no page here, or when a page no
longer quotes the code's words.

`./voice-os check` exits 1 when one of the first five pages applies (a speech model, the speech recognizer, the
microphone, a tool or GTK, the host's CPU or memory); its other lines (the voice, accessibility, the Claude library, the approved projects, the model chain, what may go to a cloud model,
the Claude key, hands-free listening, start at login) never change the exit code.

| What `./voice-os check` (or the command named) prints | Page |
|---|---|
| `Command model: missing at …`, `Speech model: missing. …` | [speech-model-missing.md](speech-model-missing.md) |
| `Speech recognizer (vosk): MISSING. Run: .venv/bin/pip install -r requirements.txt` | [speech-recognizer-missing.md](speech-recognizer-missing.md) |
| The window: `The speech recognizer (vosk) is not installed. Run ./voice-os check.` | [speech-recognizer-missing.md](speech-recognizer-missing.md) |
| `Microphone: none listed` | [no-microphone.md](no-microphone.md) |
| `arecord: MISSING` (or `xdotool`, `tesseract`, `xclip`, `espeak`, `firefox`, `import`), `GTK: MISSING` | [tool-missing.md](tool-missing.md) |
| `Tier: none (the CPU model could not be read)`, `Tier: none (the memory total could not be read)` | [host-not-read.md](host-not-read.md) |
| `./voice-os bridge status`: `… not paired yet.` | [bridge-not-paired.md](bridge-not-paired.md) |
| `Model (config/agent.txt, config/cloud-models.txt): No model is configured.` or `No model is ready. …` | [model-chain-empty.md](model-chain-empty.md) |

Rules every page keeps (AGENTS.md section 3): installing a package, downloading a model, starting a service and
changing a desktop, browser, audio or Voice OS setting are your decisions. Commands that do one of those are marked
**needs Ahmad's word** (or "your setting"); Voice OS and its agents never run them on their own. The other commands
read, or make a link or a file inside this repository.

The host page was added on 2026-11-26 against `1dccb53b`, when the whole suite first ran with the host tier and
these pages together. The speech-recognizer page was added on 2026-11-27 against `820742e3` (the seventh failure of
`check`; the Claude library's line beside it never changes the exit code). The words on these pages are read from the code; `_check` itself has no unit test at `250b2449` (next-steps A-1,
planned on `feat/startup-check-and-speech-health`), and no page was tried on this machine by breaking what it fixes:
each "Confirm" step is MANUAL-PENDING until you run it.
