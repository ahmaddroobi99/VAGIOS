# Runbook: no microphone

Written 2026-11-22 against `250b2449`; the part on a microphone lost while Voice OS runs added 2026-11-27 on
`fix/mic-lost`. Back to the [runbook index](README.md).

## Symptom

`./voice-os check` prints this line and exits 1:

```text
Microphone: none listed
```

Hands-free listening and the hold-to-talk button say "No microphone is available." (`src/voice_os/ptt.py`), and the
details window's hint starts with "No microphone is available." (`src/voice_os/panel.py`). Typed commands still work.

While Voice OS runs, a microphone that is unplugged or taken by another program looks like this
(`src/voice_os/panel.py`, `src/voice_os/handsfree.py`):

- Hands-free: the lamp turns grey and the line says "The microphone stopped delivering sound. Plug it in again:
  listening goes on by itself. The microphone is off." After three tries in a row (about 3 s: pauses of 1 and 2 s)
  Layla says "The microphone stopped delivering sound." once, and not again while it stays away.
- Holding the button: the reply is "No microphone is available." and the hint says the same, instead of naming the
  device that went away.
- Hands-free turned on (or Voice OS started with it on) while no microphone is known: the same grey line, and the
  same one sentence; it listens as soon as one is plugged in.

## Cause

`listen.capture_devices()` runs `arecord -l` and lists every capture device it prints (`src/voice_os/listen.py`). The
list is empty when:

- no capture device is connected or enabled (on this laptop the usual one is the HD Pro Webcam C920, `docs/ENV.md`);
- `arecord` itself is missing (it is caught as an `OSError` and gives the same empty list; `check` then also prints
  `arecord: MISSING`, see [tool-missing.md](tool-missing.md));
- the sound system does not show the device to this user.

A muted microphone is still listed, so muting does not cause this line; a muted one records silence, which
`./voice-os hear` shows in its level and verdict (not tried for this page).

While Voice OS runs, `arecord` ends at once without delivering any sound when its device was unplugged or another
program holds it; `listen.record_utterance` and `listen.record_held` then give `listen.NO_SOUND`, which the window
tells apart from silence.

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

   If another program holds the microphone, close it (`fuser -v /dev/snd/*` lists which; it only reads).

3. If `arecord` is missing, see [tool-missing.md](tool-missing.md) (`alsa-utils`, needs Ahmad's word).

When the microphone went away while Voice OS ran, plugging it in again is enough and no restart is needed: hands-free
tries again after 1 s, then 2 and 4 s, then every 8 s, and chooses the device again on each try (a re-plugged USB card
can come back under another card number); the next hold of the button chooses it again too.

## Confirm

`arecord -l` lists a card; `./voice-os check` prints `Microphone: <name> (plughw:<card>,<device>)` and no other
failure; `./voice-os hear`, Enter, then a command: its level is not "silent". (MANUAL-PENDING: not run for this page.)

After plugging in again while hands-free listens: within about 8 s the lamp turns red (from the moment the device is
chosen again, before anything is recorded from it) and, once it delivered sound, the line starts with "The
microphone works again." Pinned by `tests/test_mic_lost.py::HandsFreeTests::test_sound_coming_back_resumes_listening`
with fake devices; on the real webcam it is MANUAL-PENDING (steps in `docs/log.d/2026-11-27-mic-lost.testlog.md`).
