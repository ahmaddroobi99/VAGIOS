# Runbook: no microphone

Written 2026-11-22 against `250b2449`. Back to the [runbook index](README.md).

## Symptom

`./voice-os check` prints this line and exits 1:

```text
Microphone: none listed
```

Hands-free listening and the hold-to-talk button say "No microphone is available." (`src/voice_os/ptt.py`), and the
details window's hint starts with "No microphone is available." (`src/voice_os/panel.py`). Typed commands still work.

## Cause

`listen.capture_devices()` runs `arecord -l` and lists every capture device it prints (`src/voice_os/listen.py`). The
list is empty when:

- no capture device is connected or enabled (on this laptop the usual one is the HD Pro Webcam C920, `docs/ENV.md`);
- `arecord` itself is missing (it is caught as an `OSError` and gives the same empty list; `check` then also prints
  `arecord: MISSING`, see [tool-missing.md](tool-missing.md));
- the sound system does not show the device to this user.

A muted microphone is still listed, so muting does not cause this line; a muted one records silence, which
`./voice-os hear` shows in its level and verdict (not tried for this page).

## Fix

1. Read what the system sees (reads only):

   ```bash
   arecord -l
   wpctl status
   ```

2. Plug the webcam or headset in again, or choose it in the desktop's sound settings. Choosing, enabling or unmuting
   an input device is a desktop setting: **your action** (Voice OS never changes it). For example, unmuting the default
   input:

   ```bash
   wpctl set-mute @DEFAULT_AUDIO_SOURCE@ 0      # your setting; Voice OS does not run this
   ```

3. If `arecord` is missing, see [tool-missing.md](tool-missing.md) (`alsa-utils`, needs Ahmad's word).

## Confirm

`arecord -l` lists a card; `./voice-os check` prints `Microphone: <name> (plughw:<card>,<device>)` and no other
failure; `./voice-os hear`, Enter, then a command: its level is not "silent". (MANUAL-PENDING: not run for this page.)
