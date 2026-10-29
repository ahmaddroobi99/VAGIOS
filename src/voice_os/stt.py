"""Offline speech to text."""

from __future__ import annotations

import json
import urllib.request
import zipfile
from pathlib import Path

from voice_os import paths
from voice_os.paths import ROOT

MODEL = paths.MODEL

_MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-en-us-0.22-lgraph.zip"


def ensure_model() -> Path:
    if (MODEL / "conf").is_dir():
        return MODEL
    if not _download_with_python():
        raise RuntimeError(f"Speech model is missing at {MODEL}")
    return MODEL


def _download_with_python() -> bool:
    archive = ROOT / "models" / "vosk-small.zip"
    archive.parent.mkdir(parents=True, exist_ok=True)
    try:
        urllib.request.urlretrieve(_MODEL_URL, archive)
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(ROOT / "models")
        global MODEL
        from voice_os import paths
        paths.MODEL = paths._LARGE if (paths._LARGE / "conf").is_dir() else paths._SMALL
        MODEL = paths.MODEL
    except (OSError, zipfile.BadZipFile):
        return False
    finally:
        archive.unlink(missing_ok=True)
    return (MODEL / "conf").is_dir()


def _result_text(raw: str) -> str:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return ""
    return str(payload.get("text") or "").strip()


class Transcriber:
    def __init__(self, model_path: Path | None = None):
        from vosk import KaldiRecognizer, Model

        path = model_path or ensure_model()
        self._model = Model(str(path))
        self._recognizer = KaldiRecognizer

    def transcribe(self, pcm: bytes, rate: int = 16000, grammar: str | None = None) -> str:
        if not pcm:
            return ""
        recognizer = self._recognizer(self._model, rate)
        if grammar:
            recognizer.SetGrammar(grammar)
        parts: list[str] = []
        step = 8000
        for start in range(0, len(pcm), step):
            if recognizer.AcceptWaveform(pcm[start : start + step]):
                # Silence ended an utterance. Result() holds it; FinalResult() will not repeat it.
                parts.append(_result_text(recognizer.Result()))
        parts.append(_result_text(recognizer.FinalResult()))
        return " ".join(part for part in parts if part).strip()
