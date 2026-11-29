# Runbook: the speech recognizer (vosk) is missing

Written 2026-11-27 against `820742e3`. Back to the [runbook index](README.md).

## Symptom

`./voice-os check` prints this line and exits 1:

```text
Speech recognizer (vosk): MISSING. Run: .venv/bin/pip install -r requirements.txt
```

The model folders can be in place at the same time (`Command model: …` and `Speech model: …` lines with a path).
When Voice OS is started anyway, the window says "The speech recognizer (vosk) is not installed. Run ./voice-os check.
The microphone is off." (before 2026-11-28 it said "The speech model did not load."): the model is there, but the
library that reads it is not.

## Cause

Voice OS hears through the `vosk` Python package (`requirements.txt`, `src/voice_os/stt.py`). `check` looks for it
in the interpreter that runs Voice OS (`.venv/bin/python`, which `./voice-os` uses) without loading a model. It is
missing when `.venv/bin/pip install -r requirements.txt` was never run, failed part way (no network, too little
disk), or ran with another interpreter than the `.venv` (for example a `pip` outside it).

The line `Claude library (anthropic): …` below it is the same kind of check for the package "ask claude" answers
need. It never changes the exit code.

## Fix

1. See which interpreter `./voice-os` runs and whether it has the package (reads only):

   ```bash
   ls -l .venv/bin/python
   .venv/bin/python -c "import importlib.util; print(importlib.util.find_spec('vosk'))"
   ```

   `None` means it is missing there.
2. Install the pinned packages into the `.venv`. Installing a package is your step and needs Ahmad's word
   (AGENTS.md section 3); Voice OS and its agents never run it on their own:

   ```bash
   .venv/bin/pip install -r requirements.txt
   ```

3. If there is no `.venv` at all, `./voice-os` says so and prints the command that makes it (`python3 -m venv
   --system-site-packages .venv`, then the line above).

## Confirm

`./voice-os check` prints `Speech recognizer (vosk): available` and no other failure, and the window starts with
the microphone lamp on. (MANUAL-PENDING: not run for this page by removing the package; the lines are pinned on fakes
by `tests/test_cli_check.py::RecognizerTests`.)
