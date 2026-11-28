"""Spoken replies.

Layla is the assistant's voice: the Piper voice ``en_US-amy-medium`` (US
English, female), chosen over ``en_US-lessac-medium`` (also female) because
the small command model heard Amy's commands better (docs/DECISIONS.md,
2026-11-10). Ryan (``en_US-ryan-medium``, male) and Lessac stay selectable.
The files are already on this machine; nothing is downloaded. One Piper
process loads the selected file and stays up for this Voice OS process.
espeak speaks if the file, Piper, or aplay is missing, with a female variant
while Layla is the voice. There is no shell.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from voice_os.cancel import CancelToken

_VOICES = Path("/home/ahmad/Projects/ClassroomOS/services/classroom-api/data/voices")
_AMY = _VOICES / "en_US-amy-medium.onnx"
_LESSAC = _VOICES / "en_US-lessac-medium.onnx"
_RYAN = _VOICES / "en_US-ryan-medium.onnx"
# Layla speaks with Amy's file; the others remain on disk and selectable by voice.
_FILES = {"layla": _AMY, "lessac": _LESSAC, "ryan": _RYAN}
_NAMES = {"layla": "Layla", "lessac": "Lessac", "ryan": "Ryan"}
_ACTIVE = "layla"
# espeak's female English variant (espeak 1.48 ships "+f1" to "+f5"); its default voice is male.
_ESPEAK_FEMALE = ["-v", "en-us+f3"]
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
    """The voice file for the current choice; another voice's file when it is missing (Layla's first)."""
    order = [_FILES.get(_ACTIVE, _AMY), *_FILES.values()]
    return next((path for path in order if _ready(path)), None)


def use_voice(name: str) -> str:
    """Select Layla (Amy's file, also called "amy"), Lessac or Ryan. The next reply loads that file. Nothing is
    downloaded."""
    global _ACTIVE
    key = name if name in _FILES else "layla"
    who = _NAMES[key]
    if not _ready(_FILES[key]):
        return f"{who}'s voice is not on this computer."
    if _ACTIVE != key:
        _ACTIVE = key
        _ENGINE.reset()
    return f"{who} is speaking."


def _espeak(text: str) -> list[str]:
    female = _ESPEAK_FEMALE if _ACTIVE != "ryan" else []
    return ["espeak", *female, "-s", "155", text]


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
        return _espeak(text)
    return []


def voice_label() -> str:
    """Name of the voice the next reply will use: "Layla (en_US-amy-medium)", "Ryan (en_US-ryan-medium)"."""
    argv = speak_argv("ready")
    if argv and Path(argv[0]).name == "piper":
        model = Path(argv[argv.index("-m") + 1])
        who = next((_NAMES[key] for key, path in _FILES.items() if path.name == model.name), model.stem)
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


def speak(text: str, token: CancelToken | None = None) -> bool:
    """Speak ``text``. A cancel token stops playback and leaves the voice loaded.

    True when the words played to the end (or there were none to play); False when Stop came first, or when neither
    Piper nor espeak could play them, which is logged as "could not speak" (base SPEC-6.12). The log never holds the
    words. Callers that ignore the answer work as before."""
    if token is not None and token.cancelled:
        return False
    words = text.strip()
    if not words:
        return True
    argv = speak_argv(words)
    if argv and Path(argv[0]).name == "piper" and shutil.which("aplay"):
        wav = _ENGINE.wav(words)
        if token is not None and token.cancelled:
            return False
        if wav and _play(wav, token):
            return True
        if token is not None and token.cancelled:
            return False
    if shutil.which("espeak") and _speak_direct(_espeak(words), token):
        return True
    if token is not None and token.cancelled:
        return False
    print("speech: could not speak: neither Piper nor espeak played the reply", file=sys.stderr, flush=True)
    return False


def _play(wav: bytes, token: CancelToken | None) -> bool:
    try:
        player = subprocess.Popen(
            ["aplay", "-q", "-"],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return False
    if player.stdin is not None:
        try:
            player.stdin.write(wav)
            player.stdin.close()
        except BrokenPipeError:
            pass
    _wait([player], token)
    return player.returncode == 0


def _speak_direct(argv: list[str], token: CancelToken | None) -> bool:
    try:
        process = subprocess.Popen(
            argv,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return False
    _wait([process], token)
    return process.returncode == 0 and not (token is not None and token.cancelled)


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
