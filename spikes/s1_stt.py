"""S1: command-path latency of the Vosk model already on disk.

Real word-error on a human voice is not measured here. The default microphone
is muted, and this spike does not unmute it or record the room.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from voice_os.stt import Transcriber

COMMANDS = [
    "stop",
    "cancel",
    "pause",
    "resume",
    "approve",
    "reject",
    "open mousepad",
    "open firefox",
    "next field",
    "next sheet",
    "previous field",
    "sheet budget",
    "write hello period",
    "download extension ublock origin",
    "make it all set",
    "scratch that",
    "new paragraph",
    "resume field one",
    "close this tab",
    "what did you hear",
]
PARAGRAPHS = [
    "This is a short dictated sentence about the desktop.",
    "Please write the date and the project name clearly.",
    "The form has a name field and an email field.",
]


def _rss_kb() -> int:
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1])
    return 0


def _speak_pcm(text: str) -> tuple[bytes, float]:
    wav = Path("/tmp/voice-os-s1.wav")
    started = time.perf_counter()
    subprocess.run(["espeak", "-s", "140", "-w", str(wav), text], check=True, capture_output=True)
    synth = time.perf_counter() - started
    pcm = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(wav), "-ar", "16000", "-ac", "1", "-f", "s16le", "-"],
    )
    return pcm, synth


def main() -> None:
    before = _rss_kb()
    loaded = time.perf_counter()
    transcriber = Transcriber()
    load_s = time.perf_counter() - loaded
    after_load = _rss_kb()
    rows = []
    peak = after_load
    for kind, phrases in (("command", COMMANDS), ("paragraph", PARAGRAPHS)):
        for phrase in phrases:
            pcm, synth_s = _speak_pcm(phrase)
            audio_s = len(pcm) / 2 / 16000
            started = time.perf_counter()
            heard = transcriber.transcribe(pcm)
            latency = time.perf_counter() - started
            peak = max(peak, _rss_kb())
            rows.append((kind, phrase, heard, audio_s, latency, synth_s))
    command_rows = [row for row in rows if row[0] == "command"]
    latencies = sorted(row[4] for row in command_rows)
    print(f"rss_before_kb {before}")
    print(f"rss_after_load_kb {after_load}")
    print(f"rss_peak_kb {peak}")
    print(f"model_load_s {load_s:.3f}")
    print(f"commands {len(command_rows)}")
    print(f"latency_s min {latencies[0]:.3f} median {latencies[len(latencies)//2]:.3f} max {latencies[-1]:.3f}")
    slow = [row for row in command_rows if row[4] >= 1.5]
    print(f"commands_over_1_5s {len(slow)}")
    for kind, phrase, heard, audio_s, latency, _synth in rows:
        rtf = latency / audio_s if audio_s else 0
        print(f"{kind}\t{latency:.3f}\t{audio_s:.3f}\t{rtf:.2f}\t{phrase}\t=>\t{heard}")


if __name__ == "__main__":
    main()
