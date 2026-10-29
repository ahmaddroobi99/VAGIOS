# Status

**Milestone:** M6 file reads are built. Stopped at the M6 gate. M7 has not started.

**Approval in force:** `approve` started M6. This session did not start M7 and did not change the microphone.

## Verified

- `PYTHONPATH=src .venv/bin/python -m unittest tests.test_voice_os tests.test_m1 tests.test_m2 tests.test_m3 tests.test_m4 tests.test_m5 tests.test_m6 -q` ran 118 tests in 1.781 s, OK.
- `./voice-os run` spoke four phrases through espeak. Explain cited `src/voice_os/__main__.py`, `tests`, and `requirements.txt`. Read of README.md reported 83 lines and quoted the heading and the first sentence. Edit was refused.
- `find cancel token` found 19 files whose text contains both words. The first five were documents. The earlier one-word query `canceltoken` listed `src/voice_os/cancel.py`.
- The first panel, pid 26693, heard nine empty transcripts and closed. The C920 capture was exact silence. `wpctl` shows it `Volume: 0.78 [MUTED]`. This session did not change that.
- The laptop DMIC was missing from the device list because `arecord -l` prints `DMIC (*) []`. That parser now keeps those lines and skips a silent device. 119 tests passed in 1.808 s. `pick_device()` returned `plughw:0,6`, `sof-hda-dsp DMIC`.
- Those two Firefox phrases now resolve to Firefox. Spoken again, both said “Firefox is not open.” No Firefox process was started. “can you open visual studio code” focused the existing window. 120 tests passed in 1.808 s.
- `vscode` is allowlisted. Firefox still only focuses a window that is already open.

## Not claimed

A person spoke into the laptop microphone. The small model returned “open fire folks” and “open the scored”, not firefox. The window is closed. No second repository was added. Editing a file was not added. Panel idle and peak RSS were not measured.

## Gate

Reply with a letter:

1. Next milestone — A. Stop here until you approve M7 (recommended). B. Start M7 now.
2. The microphone — A. Keep the laptop mic and leave the C920 muted (recommended). B. Unmute the C920 and use that.
