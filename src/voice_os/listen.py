"""Microphone loop. One utterance in, one outcome out."""

from __future__ import annotations

import re
import struct
import subprocess
import time
from collections.abc import Callable, Iterable, Iterator
from typing import Any

from voice_os.engine import Engine, Outcome


# A muted capture device returns exact zeros. A quiet room is still above this.
_HEARD = 1.0
_LISTING = re.compile(r"card (\d+): \S+ \[([^\]]+)\], device (\d+): (.+)")


def capture_devices() -> list[tuple[str, str]]:
    """Return (plughw id, label) with the better microphones first; none when `arecord -l` is missing or does not
    answer within 5 s (as playback_devices)."""
    try:
        listing = subprocess.run(["arecord", "-l"], capture_output=True, text=True, timeout=5, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return devices_from_listing(listing)


def devices_from_listing(listing: str) -> list[tuple[str, str]]:
    """Parse `arecord -l`. An empty name in brackets still counts as a device."""
    found: list[tuple[int, str, str]] = []
    for line in listing.splitlines():
        match = _LISTING.search(line)
        if match is None:
            continue
        card, card_name, device, rest = match.groups()
        label = f"{card_name} {_device_name(rest)}".strip()
        found.append((_mic_score(label), f"plughw:{card},{device}", label))
    found.sort(key=lambda item: item[0])
    return [(device_id, label) for _score, device_id, label in found]


# What `voice-os check` says when nothing can play a reply (base SPEC-4.3.1): the window still shows every reply.
NO_SPEAKER = "No speaker is available; replies are shown only."
# The sink PipeWire and PulseAudio show when there is no real output.
_DUMMY_SINKS = frozenset({"auto_null"})


def playback_devices() -> list[str]:
    """The speakers replies can play on: the sound server's sinks (`pactl list short sinks`), or, when there is no
    pactl or no server answers, ALSA's playback devices (`aplay -l`). Both only list: nothing is opened or played."""
    try:
        sinks = subprocess.run(["pactl", "list", "short", "sinks"], capture_output=True, text=True, timeout=5,
                               check=False)
    except (OSError, subprocess.SubprocessError):
        sinks = None
    if sinks is not None and sinks.returncode == 0:
        names = [line.split("\t")[1].strip() for line in sinks.stdout.splitlines() if line.count("\t") >= 1]
        return [name for name in names if name and name not in _DUMMY_SINKS]
    try:
        listing = subprocess.run(["aplay", "-l"], capture_output=True, text=True, timeout=5, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    found: list[str] = []
    for line in listing.splitlines():
        match = _LISTING.search(line)
        if match is not None:
            _card, card_name, _device, rest = match.groups()
            found.append(f"{card_name} {_device_name(rest)}".strip())
    return found


def select_device(
    devices: list[tuple[str, str]], energy: dict[str, float]
) -> tuple[str, str] | None:
    """Use the first ranked microphone that is not silent."""
    for device_id, label in devices:
        if energy.get(device_id, 0.0) >= _HEARD:
            return device_id, label
    for device_id, label in devices:
        if device_id in energy:
            return device_id, label
    return None


def pick_device() -> tuple[str, str] | None:
    devices = capture_devices()
    energy: dict[str, float] = {}
    for device_id, label in devices:
        levels = _sample(device_id, chunks=3)
        if not levels:
            continue
        energy[device_id] = max(levels)
        if energy[device_id] >= _HEARD:
            return device_id, label
    chosen = select_device(devices, energy)
    if chosen is not None:
        return chosen
    levels = _sample("default", chunks=3)
    if levels:
        return "default", "default"
    return None


def calibrate(device: str) -> float:
    levels = _sample(device, chunks=6)
    if not levels:
        return 800.0
    levels.sort()
    ambient = levels[len(levels) // 2]
    return max(450.0, ambient * 4)


def segment(
    chunks: Iterable[bytes],
    threshold: float,
    keep_going: Callable[[], bool] = lambda: True,
    max_chunks: int = 140,
    quiet_chunks: int = 8,
) -> bytes:
    """One stretch of speech from 0.1 s chunks: from the first loud chunk (with 0.3 s before
    it) until 0.8 s of quiet. Empty when stopped first or when nothing was loud."""
    frames: list[bytes] = []
    preroll: list[bytes] = []
    started = False
    quiet = 0
    for data in chunks:
        if not keep_going():
            return b""
        if not data:
            break
        level = rms(data)
        if not started:
            preroll = (preroll + [data])[-3:]
            if level >= threshold:
                started = True
                frames.extend(preroll)
            continue
        frames.append(data)
        if level < threshold:
            quiet += 1
            if quiet >= quiet_chunks and len(frames) > 4:
                break
        else:
            quiet = 0
        if len(frames) >= max_chunks:
            break
    return b"".join(frames) if started else b""


class _NoSound(bytes):
    """The type of NO_SOUND: a recording of no bytes that is told apart by identity."""


# What a recording gives when the recorder started but delivered no sound at all: arecord ended before its first tenth
# of a second, as it does when its device is unplugged or another program holds it ("audio open error"; panel findings
# C1 and A1, 2026-11-25). It is empty bytes, so a caller that only measures the audio reads it as before; the window
# tells it apart (``audio is NO_SOUND``) from silence and from a recorder that could not start (None).
NO_SOUND: bytes = _NoSound()
# A running arecord never ends by itself, so one that ends with no speech before it delivered this much (one second at
# 16 kHz, 16-bit, mono) is a device that went away or gave out, not a quiet room (review r1 F3, 2026-11-27).
_ALIVE_BYTES = 32000


def record_utterance(
    device: str, threshold: float, max_seconds: float = 14, keep_going: Callable[[], bool] = lambda: True
) -> bytes | None:
    """Wait for speech and return it. ``keep_going`` lets the window take the microphone back.

    b"" is silence, or the window took the microphone back; NO_SOUND is a recorder that ended with no speech before it
    delivered a second of sound (_ALIVE_BYTES); None is a recorder that could not start (no arecord)."""
    process = _arecord(device)
    if process is None or process.stdout is None:
        return None
    stream = process.stdout
    delivered = [0]
    ended: list[bool] = []

    def chunks() -> Iterator[bytes]:
        while True:
            data = stream.read(3200)  # 0.1 s at 16 kHz, 16-bit, mono
            delivered[0] += len(data)
            if not data and delivered[0] < _ALIVE_BYTES:
                ended.append(True)
            yield data

    try:
        audio = segment(chunks(), threshold, keep_going, max_chunks=int(max_seconds / 0.1))
    finally:
        _stop(process)
    return NO_SOUND if ended and not audio else audio


def rms(data: bytes) -> float:
    count = len(data) // 2
    if count == 0:
        return 0.0
    samples = struct.unpack("<" + "h" * count, data[: count * 2])
    return float((sum(sample * sample for sample in samples) / count) ** 0.5)


def hearing_report(audio: bytes, transcriber: Any, clock: Callable[[], float] = time.monotonic) -> list[str]:
    """What one recording sounded like to Voice OS: length, level, clipping, and each pass.

    For `./voice-os hear`. Nothing is written anywhere.
    """
    from voice_os.panel import decode_hold
    from voice_os.parse import parse

    count = len(audio) // 2
    if count == 0:
        return ["Nothing was recorded. Check that the microphone is not muted."]
    samples = struct.unpack("<" + "h" * count, audio[: count * 2])
    peak = max(abs(sample) for sample in samples)
    clipped = sum(1 for sample in samples if abs(sample) >= 32000) / count
    level = rms(audio)
    if level < _HEARD:
        verdict = "silent: the device gave zeros, so it is muted or the wrong one"
    elif level < 150:
        verdict = "very quiet: move closer or raise the input level"
    elif clipped > 0.01:
        verdict = "too loud: lower the input level"
    else:
        verdict = "usable"
    lines = [f"Recorded {count / 16000:.1f} s. Level {level:.0f} RMS, peak {peak}, clipped {clipped:.1%}: {verdict}."]
    started = clock()
    heard = decode_hold(transcriber, audio, "commands")
    command_seconds = clock() - started
    started = clock()
    free = str(transcriber.transcribe(audio))
    free_seconds = clock() - started
    meaning = parse(heard).name or parse(heard).kind
    lines.append(f"Command pass ({command_seconds:.2f} s): {heard or 'nothing'} -> {meaning}")
    lines.append(f"Free pass ({free_seconds:.2f} s): {free or 'nothing'}")
    return lines


def run_voice(engine: Engine, transcriber: Any, speaker: Callable[[str], Any]) -> None:
    chosen = pick_device()
    if chosen is None:
        raise RuntimeError("No microphone opened. Check that a capture device is connected.")
    device, label = chosen
    threshold = calibrate(device)
    print(f"Microphone: {label} ({device}). Threshold {threshold:.0f}.", flush=True)
    speaker("Layla is listening. Say Layla, then what you want.")
    follow_until = 0.0
    while True:
        time.sleep(0.2)
        audio = record_utterance(device, threshold)
        if audio is None or len(audio) < 8000:
            continue
        heard = transcriber.transcribe(audio)
        if not heard:
            continue
        print(f"heard: {heard}", flush=True)
        follow = time.time() < follow_until
        outcome = engine.handle(heard, follow=follow)
        follow_until = time.time() + 8 if outcome.follow else 0.0
        _report(outcome, speaker)


def run_text(engine: Engine, phrase: str, speaker: Callable[[str], Any]) -> Outcome:
    print(f"heard: {phrase}", flush=True)
    outcome = engine.handle(phrase, follow=True)
    _report(outcome, speaker)
    return outcome


def _report(outcome: Outcome, speaker: Callable[[str], Any]) -> None:
    if outcome.ignore or not outcome.say:
        return
    speaker(outcome.say)


def record_held(device: str, still_held: Callable[[], bool], cancel: Any, max_seconds: float = 14) -> bytes | None:
    """Record only while still_held() is true. None means the recorder could not start; NO_SOUND that it started and
    ended before delivering anything (the device is gone or busy); b"" that the hold ended before it began."""
    if cancel.cancelled or not still_held():
        return b""
    process = _arecord(device, new_session=True)
    if process is None or process.stdout is None:
        return None
    cancel.track(process)
    frames: list[bytes] = []
    chunk = 3200  # 0.1s at 16 kHz, 16-bit, mono
    limit = int(max_seconds / 0.1)
    try:
        while len(frames) < limit:
            if cancel.cancelled or not still_held():
                break
            data = process.stdout.read(chunk)
            if not data:
                if not frames:
                    return NO_SOUND
                break
            frames.append(data)
            if cancel.cancelled or not still_held():
                break
    finally:
        _stop(process)
        cancel.untrack(process)
    return b"".join(frames)


def _arecord(device: str, *, new_session: bool = False) -> subprocess.Popen[bytes] | None:
    try:
        return subprocess.Popen(
            ["arecord", "-D", device, "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "raw", "-q"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=new_session,
        )
    except OSError:
        return None


def _device_name(rest: str) -> str:
    bracket = re.search(r"\[([^\]]*)\]\s*$", rest.strip())
    if bracket is None:
        name = rest.strip()
    elif bracket.group(1).strip():
        name = bracket.group(1).strip()
    else:
        name = rest.strip()[: bracket.start()].strip()
    return re.sub(r"\s*\(\*\)\s*$", "", name).strip()


def _mic_score(label: str) -> int:
    blob = label.lower()
    if any(word in blob for word in ("c920", "webcam", "usb")):
        return 0
    if "dmic" in blob or "mic" in blob:
        return 1
    return 2


def _sample(device: str, chunks: int) -> list[float]:
    process = _arecord(device)
    if process is None or process.stdout is None:
        return []
    levels = []
    try:
        for _ in range(chunks):
            data = process.stdout.read(3200)
            if not data:
                break
            levels.append(rms(data))
    finally:
        _stop(process)
    return levels


def _stop(process: subprocess.Popen[bytes]) -> None:
    """End a capture child even when ALSA makes it ignore SIGTERM (2026-12-19).

    A recorder that survives terminate keeps the device open, so the next capture has no sound. Escalate to SIGKILL
    and swallow a final wait timeout: a stop path must never raise and leave another child behind.
    """
    for step in (0, 1):
        if process.poll() is not None:
            return
        try:
            if step == 0:
                process.terminate()
                wait_seconds = 0.5
            else:
                process.kill()
                wait_seconds = 1.5
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=wait_seconds)
        except subprocess.TimeoutExpired:
            continue
