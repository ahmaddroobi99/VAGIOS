"""Speak commands with the local Piper voices and score what Voice OS hears.

Nothing is played or recorded. Piper writes the audio in memory, the small
Vosk model decodes it with the panel's own passes (``decode_hold``), and the
parser decides the command. Topics are spoken on a YouTube page too, to count
controls that steal ordinary words.

    .venv/bin/python scripts/voice_eval.py
"""

from __future__ import annotations

import io
import sys
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voice_os import speech  # noqa: E402
from voice_os.panel import decode_hold  # noqa: E402
from voice_os.parse import parse, strip_aios  # noqa: E402
from voice_os.paths import COMMAND_MODEL  # noqa: E402
from voice_os.ptt import _words  # noqa: E402
from voice_os.stt import Transcriber  # noqa: E402

# Phrase, then the command name and arguments it must become. "pause" alone is the actor's.
COMMANDS: list[tuple[str, str, dict[str, str]]] = [
    ("pause", "", {}),
    ("pause the video", "media_control", {"action": "pause"}),
    ("play the video", "media_control", {"action": "play"}),
    ("resume the video", "media_control", {"action": "play"}),
    ("next video", "media_control", {"action": "next"}),
    ("skip ahead two minutes", "media_seek", {"seconds": "120"}),
    ("go back ten seconds", "media_seek", {"seconds": "-10"}),
    ("volume to thirty percent", "set_volume", {"change": "30"}),
    ("volume up", "set_volume", {"change": "up"}),
    ("mute", "set_volume", {"change": "mute"}),
    ("mute everything", "set_volume", {"change": "mute"}),
    ("mute the sound", "set_volume", {"change": "mute"}),
    ("un mute", "set_volume", {"change": "unmute"}),
    ("sound on", "set_volume", {"change": "unmute"}),
    ("turn the sound on", "set_volume", {"change": "unmute"}),
    ("scroll down", "page_control", {"action": "down"}),
    ("scroll up", "page_control", {"action": "up"}),
    ("go back", "page_control", {"action": "back"}),
    ("new tab", "page_control", {"action": "new_tab"}),
    ("close this tab", "page_control", {"action": "close_tab"}),
    ("play the second video", "pick_result", {"index": "2"}),
    ("play the first one", "pick_result", {"index": "1"}),
    ("read the results", "list_results", {}),
    ("what is using my memory", "system_status", {"topic": "memory"}),
    ("how much disk space do i have", "system_status", {"topic": "disk"}),
    ("open firefox", "open_app", {}),
    ("open you tube", "open_site", {}),
    ("stop", "stop", {}),
    ("AIOS, open Firefox.", "open_app", {}),
    ("A I O S, open Firefox.", "open_app", {}),
    ("Hey AIOS, open Firefox.", "open_app", {}),
    ("AIOS, scroll down.", "page_control", {"action": "down"}),
    ("Stop AIOS.", "stop", {}),
    ("AIOS, stop.", "stop", {}),
]
# Searches spoken from the idle window: the topic must survive the command grammar.
SEARCHES: list[tuple[str, str, str]] = [
    ("search you tube for cats", "search_site", "cats"),
    ("search you tube for john nash movie", "search_site", "john nash movie"),
    ("search google maps for beach", "search_maps", "beach"),
    ("search the web for kalman filter", "search_web", "kalman filter"),
]
SAMPLES = 3  # Piper's synthesis is stochastic, so each phrase is spoken afresh this many times.
TOPICS = [
    "john nash movie",
    "stephen wolfram",
    "a beautiful mind",
    "cats",
    "music",
    "transformers",
    "cooking pasta",
    "kalman filter",
    "jazz piano",
    "news today",
]


def pcm16k(wav_bytes: bytes) -> bytes:
    with wave.open(io.BytesIO(wav_bytes)) as wav:
        rate = wav.getframerate()
        data = np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16).astype(np.float64)
    count = int(len(data) * 16000 / rate)
    resampled = np.interp(np.linspace(0, len(data) - 1, count), np.arange(len(data)), data)
    pad = np.zeros(4000)
    return np.concatenate([pad, resampled, pad]).astype(np.int16).tobytes()


def understood(heard: str) -> str:
    """What the window's actor acts on: unknown words, a stop and the spoken name handled."""
    return strip_aios(_words(heard))


def matches(heard: str, name: str, extra: dict[str, str]) -> bool:
    text = understood(heard)
    if name == "":
        return text == "pause"
    command = parse(text)
    if command.name != name:
        return False
    return not extra or command.extra == extra


def main() -> int:
    ears = Transcriber(COMMAND_MODEL)
    keys = ("commands", "page", "searches", "topics")
    score = dict.fromkeys(keys, 0)
    total = dict.fromkeys(keys, 0)
    timings: list[float] = []
    for voice in ("ryan", "amy"):
        speech.use_voice(voice)
        for _sample in range(SAMPLES):
            for phrase, name, extra in COMMANDS:
                audio = pcm16k(speech._ENGINE.wav(phrase) or b"")
                for mode in ("commands", "page"):
                    start = time.monotonic()
                    heard = decode_hold(ears, audio, mode)
                    timings.append(time.monotonic() - start)
                    good = matches(heard, name, extra)
                    score[mode] += good
                    total[mode] += 1
                    if not good:
                        print(f"MISS {voice:4} {mode:8} | {phrase:30} -> {heard!r}")
            for phrase, name, query in SEARCHES:
                heard = decode_hold(ears, pcm16k(speech._ENGINE.wav(phrase) or b""), "commands")
                command = parse(understood(heard))
                good = command.name == name and command.query == query
                score["searches"] += good
                total["searches"] += 1
                if not good:
                    print(f"MISS {voice:4} search   | {phrase:30} -> {heard!r}")
            for topic in TOPICS:
                heard = decode_hold(ears, pcm16k(speech._ENGINE.wav(topic) or b""), "page")
                command = parse(understood(heard))
                stolen = command.kind in {"action", "control", "refuse"} and command.name not in {
                    "search_site",
                    "search_web",
                    "search_maps",
                }
                score["topics"] += not stolen
                total["topics"] += 1
                if stolen:
                    print(f"STOLEN {voice:4} page     | {topic:30} -> {heard!r} ({command.name})")
    speech._ENGINE.reset()
    for key in keys:
        print(f"{key:8}: {score[key]}/{total[key]}")
    timings.sort()
    print(f"decode median {timings[len(timings) // 2]:.3f}s, max {timings[-1]:.3f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
