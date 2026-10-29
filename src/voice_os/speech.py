"""Spoken replies.

Ryan is the Piper voice ``en_US-ryan-medium`` (US English, male). Amy is
``en_US-amy-medium``. Both files are already on this machine. SoundCloud does
not publish either file. One Piper process loads the selected file and stays
up for this Voice OS process. espeak speaks if the file, Piper, or aplay is
missing. There is no shell.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

from voice_os.cancel import CancelToken

_VOICES = Path("/home/ahmad/Projects/ClassroomOS/services/classroom-api/data/voices")
_AMY = _VOICES / "en_US-amy-medium.onnx"
_RYAN = _VOICES / "en_US-ryan-medium.onnx"
# Ryan is the current voice. Amy remains on disk.
_ACTIVE = "ryan"
_PIPER = Path("/home/ahmad/Projects/ClassroomOS/services/classroom-api/.venv/bin/piper")
_MAX_TEXT = 20000
_MAX_WAV = 8_000_000

# Runs under the Piper interpreter, which is not this process.
_WORKER = """
import sys
import wave
from io import BytesIO

from piper import PiperVoice

def main() -> None:
    voice = PiperVoice.load(sys.argv[1])
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        header = stdin.read(4)
        if len(header) < 4:
            return
        size = int.from_bytes(header, "big")
        if size <= 0 or size > 20000:
            return
        raw = stdin.read(size)
        if len(raw) != size:
            return
        text = raw.decode("utf-8")
        buf = BytesIO()
        with wave.open(buf, "wb") as wav:
            voice.synthesize_wav(text, wav)
        payload = buf.getvalue()
        stdout.write(len(payload).to_bytes(4, "big"))
        stdout.write(payload)
        stdout.flush()

if __name__ == "__main__":
    main()
"""


def _ready(path: Path) -> bool:
    return path.is_file() and Path(str(path) + ".json").is_file()


def _selected_model() -> Path | None:
    """The voice file for the current choice. Amy is the fallback."""
    first = _RYAN if _ACTIVE == "ryan" else _AMY
    second = _AMY if first == _RYAN else _RYAN
    if _ready(first):
        return first
    if _ready(second):
        return second
    return None


def use_voice(name: str) -> str:
    """Select Amy or Ryan. The next reply loads that file. Nothing is downloaded."""
    global _ACTIVE
    key = "ryan" if name == "ryan" else "amy"
    path = _RYAN if key == "ryan" else _AMY
    if not _ready(path):
        who = "Ryan" if key == "ryan" else "Amy"
        return f"{who} is not on this computer."
    if _ACTIVE != key:
        _ACTIVE = key
        _ENGINE.reset()
    who = "Ryan" if key == "ryan" else "Amy"
    return f"{who} is speaking."


def speak_argv(
    text: str,
    *,
    piper: Path | None = None,
    model: Path | None = None,
) -> list[str]:
    """Program that would speak ``text``. Piper's argv does not include the words."""
    if not text.strip():
        return []
    piper_path = _PIPER if piper is None else piper
    model_path = _selected_model() if model is None else model
    if model_path is not None:
        config = Path(str(model_path) + ".json")
        if piper_path.is_file() and os.access(piper_path, os.X_OK) and model_path.is_file() and config.is_file():
            return [str(piper_path), "-m", str(model_path), "-c", str(config)]
    if shutil.which("espeak"):
        return ["espeak", "-s", "155", text]
    return []


def voice_label() -> str:
    """Name of the voice the next reply will use."""
    argv = speak_argv("ready")
    if argv and Path(argv[0]).name == "piper":
        model = Path(argv[argv.index("-m") + 1])
        who = "Ryan" if "ryan" in model.name else "Amy"
        return f"{who} ({model.stem})"
    if argv and Path(argv[0]).name == "espeak":
        return "espeak"
    return "none"


class _Amy:
    """One Piper process for this Voice OS process."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[bytes] | None = None
        self._loaded: Path | None = None

    def reset(self) -> None:
        with self._lock:
            self._stop()

    def wav(self, text: str) -> bytes | None:
        with self._lock:
            self._ensure()
            payload = self._ask(text)
            if payload is None:
                self._stop()
                self._ensure()
                payload = self._ask(text)
            return payload

    def _ensure(self) -> None:
        model = _selected_model()
        if self._proc is not None and self._proc.poll() is None and self._loaded == model:
            return
        self._stop()
        python = _PIPER.with_name("python")
        if model is None or not python.is_file():
            self._proc = None
            self._loaded = None
            return
        self._loaded = model
        self._proc = subprocess.Popen(
            [str(python), "-c", _WORKER, str(model)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )

    def _ask(self, text: str) -> bytes | None:
        proc = self._proc
        if proc is None or proc.stdin is None or proc.stdout is None or proc.poll() is not None:
            return None
        raw = text.encode("utf-8")
        if not raw or len(raw) > _MAX_TEXT:
            return None
        try:
            proc.stdin.write(len(raw).to_bytes(4, "big") + raw)
            proc.stdin.flush()
            header = proc.stdout.read(4)
            if len(header) < 4:
                return None
            size = int.from_bytes(header, "big")
            if size <= 0 or size > _MAX_WAV:
                return None
            payload = proc.stdout.read(size)
        except (BrokenPipeError, OSError):
            return None
        if len(payload) != size:
            return None
        return payload

    def _stop(self) -> None:
        proc = self._proc
        self._proc = None
        self._loaded = None
        if proc is None:
            return
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()


_ENGINE = _Amy()


def speak(text: str, token: CancelToken | None = None) -> None:
    """Speak ``text``. A cancel token stops playback and leaves the voice loaded."""
    if token is not None and token.cancelled:
        return
    words = text.strip()
    if not words:
        return
    argv = speak_argv(words)
    if argv and Path(argv[0]).name == "piper" and shutil.which("aplay"):
        wav = _ENGINE.wav(words)
        if token is not None and token.cancelled:
            return
        if wav and _play(wav, token):
            return
        if token is not None and token.cancelled:
            return
    if shutil.which("espeak"):
        _speak_direct(["espeak", "-s", "155", words], token)


def _play(wav: bytes, token: CancelToken | None) -> bool:
    player = subprocess.Popen(
        ["aplay", "-q", "-"],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    if player.stdin is not None:
        try:
            player.stdin.write(wav)
            player.stdin.close()
        except BrokenPipeError:
            pass
    _wait([player], token)
    return player.returncode == 0


def _speak_direct(argv: list[str], token: CancelToken | None) -> None:
    process = subprocess.Popen(
        argv,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    _wait([process], token)


def _wait(processes: list[subprocess.Popen[bytes]], token: CancelToken | None) -> None:
    for process in processes:
        if token is not None:
            token.track(process)
    try:
        while any(process.poll() is None for process in processes):
            if token is not None and token.cancelled:
                break
            time.sleep(0.05)
    finally:
        for process in processes:
            if token is not None:
                token.untrack(process)
            if process.poll() is None:
                try:
                    process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    process.kill()
