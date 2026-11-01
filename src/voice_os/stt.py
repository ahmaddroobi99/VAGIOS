"""Offline speech to text."""

from __future__ import annotations

import json
import re
import urllib.request
import zipfile
from pathlib import Path
from dataclasses import dataclass

from voice_os import paths
from voice_os.paths import ROOT

MODEL = paths.MODEL

_MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-en-us-0.22-lgraph.zip"


def ensure_model() -> Path:
    if (MODEL / "conf").is_dir():
        return MODEL
    raise RuntimeError(f"Speech model is missing at {MODEL}. Model download requires explicit approval.")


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
    if not isinstance(payload, dict):
        return ""
    text = payload.get("text")
    return text.strip() if isinstance(text, str) else ""


# Spoken punctuation that dictation turns into marks (text.apply_punctuation).
SPOKEN_MARKS = ("comma", "period", "full stop", "question mark", "exclamation mark", "exclamation point",
                "colon", "semicolon", "new line", "new paragraph")
# Readings within this much of the best score count as just as likely.
MARK_MARGIN = 2.0


def _marks(text: str) -> int:
    padded = f" {text} "
    return sum(padded.count(f" {mark} ") for mark in SPOKEN_MARKS)


def mend_marks(text: str) -> str:
    """"com a" is how the small model spells a spoken "comma" (6 of 12 synthetic readings, 2026-11-01); nothing else
    says "com a", except after "dot" in an address."""
    return re.sub(r"(?<!\bdot )\bcom a\b", "comma", text)


def pick_dictation(readings: list[tuple[str, float]]) -> str:
    """Of the decoder's n-best readings, the one with the most spoken punctuation among those as likely as the best.

    "comma" lost to "karma", "come up" or "common" by under two points of score in the 2026-11-01 synthetic runs,
    while the same lattice held "comma" a little lower. Words that are not punctuation never decide.
    """
    if not readings:
        return ""
    best = max(score for _text, score in readings)
    close = [(text, score) for text, score in readings if best - score <= MARK_MARGIN]
    chosen = max(close, key=lambda item: (_marks(mend_marks(item[0])), item[1]))[0]
    return mend_marks(chosen)


def _alternatives(raw: str) -> list[tuple[str, float]]:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(payload, dict) or not isinstance(payload.get("alternatives"), list):
        return []
    readings = []
    for item in payload["alternatives"]:
        if not isinstance(item, dict):
            continue
        text = item.get("text")
        score = item.get("confidence")
        if isinstance(text, str):
            readings.append((text.strip(), float(score) if isinstance(score, (int, float)) else 0.0))
    return readings


@dataclass(frozen=True)
class SpeechConfig:
    # Budget includes the measured 170 MiB small model process plus headroom.
    minimum_available_bytes: int = 256 * 1024 * 1024


def available_memory_bytes() -> int | None:
    """Read Linux MemAvailable without allocating memory or changing the host."""
    try:
        for line in Path('/proc/meminfo').read_text(encoding='ascii').splitlines():
            if line.startswith('MemAvailable:'):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        return None
    return None


class Transcriber:
    def __init__(self, model_path: Path | None = None, config: SpeechConfig | None = None):
        from vosk import KaldiRecognizer, Model, SetLogLevel

        # Kaldi logs every grammar it builds; hands-free builds one per utterance
        # (2.2 MB of panel.log in seven hours on 2026-10-30). Warnings and errors stay.
        SetLogLevel(-1)
        available = available_memory_bytes()
        budget = config or SpeechConfig()
        if available is not None and available < budget.minimum_available_bytes:
            raise RuntimeError("Not enough available memory to load speech recognition safely. Close other apps and retry.")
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

    def dictation(self, pcm: bytes, rate: int = 16000) -> str:
        """Free speech for typing, with spoken punctuation preferred among equally likely readings (pick_dictation)."""
        readings = self.choices(pcm, None, count=8, rate=rate)
        return pick_dictation(readings) if readings else self.transcribe(pcm, rate)

    def choices(self, pcm: bytes, grammar: str | None, count: int = 5, rate: int = 16000) -> list[tuple[str, float]]:
        """The decoder's best few readings under a grammar with their scores, best first.

        Kaldi n-best from the decoding lattice (Vosk ``SetMaxAlternatives``).
        The single answer from ``transcribe`` is a minimum Bayes risk merge
        of these. With a grammar it can stitch words from different phrases:
        in the 2026-10-30 evaluation it gave "first" for "pause" while the
        first n-best reading was "pause".
        """
        if not pcm:
            return []
        recognizer = self._recognizer(self._model, rate)
        if grammar:
            recognizer.SetGrammar(grammar)
        recognizer.SetMaxAlternatives(count)
        head: list[str] = []
        step = 8000
        for start in range(0, len(pcm), step):
            if recognizer.AcceptWaveform(pcm[start : start + step]):
                earlier = _alternatives(recognizer.Result())
                if earlier:
                    head.append(earlier[0][0])
        prefix = " ".join(head)
        readings: list[tuple[str, float]] = []
        for text, score in _alternatives(recognizer.FinalResult()):
            joined = " ".join(part for part in (prefix, text) if part)
            if joined and all(joined != seen for seen, _score in readings):
                readings.append((joined, score))
        if not readings and prefix:
            readings = [(prefix, 0.0)]
        return readings
