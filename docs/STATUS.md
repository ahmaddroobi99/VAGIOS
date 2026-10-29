# Status

**Milestone:** M6 is built. Page follow-ups and Ryan are in the 50-commit history. M7 has not started.

**Approval in force:** Your reply was 1A and 2A. Stay here until you approve M7. Keep the laptop mic and leave the C920 muted. Amy is still on disk. Say `amy voice` to use her.

## Published

- `main` is 50 commits. The last three are the page library, the Ryan window, and these notes. The first 47 were already on `origin/main`.

## Verified

- `PYTHONPATH=src .venv/bin/python -m unittest tests.test_voice_os tests.test_m1 tests.test_m2 tests.test_m3 tests.test_m4 tests.test_m5 tests.test_m6 -q` ran 145 tests in 2.210 s, OK. This is the run before the push.
- `voice_label()` was `Ryan (en_US-ryan-medium)`. One process spoke “Voice OS is using Ryan.” in 4.097 s. The file is the existing `en_US-ryan-medium.onnx`.
- On a fake actor, `amy voice` selects Amy and `sound cloud voice` selects Ryan. Neither downloads a file.
- An earlier window of this code was pid 546031, parent 546028, `microphone: sof-hda-dsp DMIC (plughw:0,6)`. This session did not re-check that process. The idle window was black, the Hold to talk button was orange, the name Ryan was shown, and the lamp was not red.

## Not claimed

SoundCloud does not publish this voice. A person has not spoken `sound cloud voice` into the window. The first reply in a new process waits while Ryan loads. The C920 was not changed. Proofreading and M7 are not started. Live titles for the new section names were not checked in this push.

## Next

Wait for approval. Do not start M7. The open choice is a checked live page title, or a deeper read-only project map that still refuses edits.
