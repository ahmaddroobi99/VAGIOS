# Runbook: the speech model is missing

Written 2026-11-22 against `250b2449`. Back to the [runbook index](README.md).

## Symptom

`./voice-os check` prints one or both of these lines and exits 1:

```text
Command model: missing at /home/ahmad/Desktop/OS/models/vosk-model-small-en-us-0.15
Speech model: missing. Download requires explicit approval.
```

The details window says "The speech model is missing." (`src/voice_os/panel.py`), and `./voice-os listen` stops with
"Speech model is missing at … Model download requires explicit approval." (`src/voice_os/stt.py`, `ensure_model`).
Typed commands (`./voice-os run "…"`) still work; nothing can be heard.

## Cause

Voice OS reads two offline Vosk models from `models/` in the checkout (`src/voice_os/paths.py`):

- `models/vosk-model-small-en-us-0.15` (68 MB, `docs/ENV.md`): the command model (`COMMAND_MODEL`), always this one,
  because commands must finish in 1.5 s.
- `models/vosk-model-en-us-0.22-lgraph` (205 MB): the dictation model (`MODEL`) when its `conf` folder is there; when
  it is not, `MODEL` is the small model too, so "Speech model: missing" means neither is there.

A model counts as present when its `conf` folder exists. `models/` is not in git (`.gitignore`), so a fresh clone or a
new worktree has none. Voice OS never downloads a model (`stt.ensure_model`; AGENTS.md section 3).

## Fix

1. In a worktree of this repository, point at the main checkout's models instead of downloading (this only makes a
   link inside the repository):

   ```bash
   ln -s /home/ahmad/Desktop/OS/models /path/to/the/worktree/models
   ```

2. In the main checkout, see what is there (reads only):

   ```bash
   /bin/ls -d /home/ahmad/Desktop/OS/models/*/conf
   ```

3. If a model is really gone, downloading it again **needs Ahmad's word** (a model download, AGENTS.md section 3). The
   models are the Vosk project's English models; the address below was not checked from here (no network was used):

   ```bash
   cd /home/ahmad/Desktop/OS/models
   wget https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip      # needs Ahmad's word
   unzip vosk-model-small-en-us-0.15.zip && rm vosk-model-small-en-us-0.15.zip
   ```

   The dictation model is optional: without it the small model is used for dictation too.

## Confirm

`./voice-os check` prints `Command model: /home/ahmad/Desktop/OS/models/vosk-model-small-en-us-0.15` and
`Speech model: <a path under models/>` and no other failure, and exits 0. Then `./voice-os hear`, press Enter and say
"open firefox": it shows what the command pass heard. (MANUAL-PENDING: not run for this page.)
