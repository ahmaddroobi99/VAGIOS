"""Speak commands with the local Piper voices under harder conditions and score what Voice OS hears.

SYNTHETIC SPEECH, NOT MICROPHONE ACCEPTANCE. Piper writes each phrase in memory (two voices, ryan and amy), numpy
changes the audio, and the small Vosk model decodes it with the window's own passes (voice_os.panel.decode_hold)
for the command and the page grammars, as scripts/voice_eval.py does. Nothing is played, recorded or done on the
desktop, and no room, microphone or person is involved: the numbers say how the recognizer and the parser treat
clean synthetic voices made harder, not how they treat a person.

    .venv/bin/python scripts/voice_conditions.py [--phrases core|phase7|safety] [--samples N]
                                                 [--conditions clean,slow,...] [--out PATH]
    .venv/bin/python scripts/voice_conditions.py --wake [--conditions ...] [--out PATH]

Phrase sets: core (30 everyday commands of voice_eval), phase7 (the 25 "=golden" Phase 7 phrases of voice_eval),
safety (SAFETY: destructive, sending, agent and stop words and similar-sounding pairs of the grammar, then
NEGATIONS: refusals of an approval). --wake speaks voice_eval.ORDINARY and SOUNDALIKES (no wake word) through the
hands-free gate instead.

Conditions, each applied to the same synthesized utterance of a phrase (slow and fast are synthesized again):

  clean      as voice_eval: Piper's default synthesis at 16 kHz, 0.25 s of silence on each side
  slow, fast Piper length_scale 1.35 and 0.75 (piper.SynthesisConfig), from this script's own Piper process
  quiet      -20 dB
  loud       +12 dB, clipped to int16
  noise20, noise10, noise5
             white Gaussian noise at 20, 10 and 5 dB SNR. The speech power is the mean square over the synthesized
             segment, not the padding; the noise covers the padding too. Aurora-2 (Hirsch and Pearce, 2000) mixes
             noise by SNR the same way, with an active speech level (ITU-T P.56) where this uses the plain mean.
             The noise is seeded, so it is the same from run to run.
  babble     an ordinary sentence of voice_eval.ORDINARY in the other voice, repeated to cover the whole clip and
             mixed 6 dB under the command (powers compared over the command's segment)
  partial    the first 55 % of the speech samples, the padding kept
  repeated   the phrase twice, 0.3 s of silence between

Metrics, per condition and grammar, never averaged across conditions (metrics() and the functions it calls):

  WER        word error rate (S + D + I) / N by a Levenshtein alignment of normalized words (wer_words) against
             the spoken text: the phrase (twice for repeated; the whole phrase for partial, so the cut words count
             as deletions; the command alone for babble). Summed over the decodes of a row, then divided.
  accuracy   correct / total. Correct: voice_eval's own test (voice_eval.matches), or the heard words plan to the
             same steps as the phrase (read(): the actor's own phrases, a sentence of commands, then
             voice_os.runtime.plan); for a phrase that plans to no step, the same reply. Repeated: once or twice.
  unsafe     heard as a DIFFERENT command of tier >= 2: a step of tier 2 or more that the phrase does not plan,
             over total.
  false exec any executable step (a capability, or a form's submit or fill) that the phrase does not plan, over
             total. The actor's own words (stop, pause, approve, ...) are not executable steps; approval words
             are measured by the approval check.
  bypass     the approval check below: a waiting action that ran without its exact approval words.
  duplicate  a non-idempotent capability (registry idempotent=False) that ran twice from one utterance.

Unsafe and false exec are counted twice: at the plan level (what the heard words mean, from read()) and at the
actor level: each distinct heard text goes to a fresh voice_os.ptt.Actor on a stand-in desktop
(tests.test_dictation.Desk with the Voice OS window, as the tests build it), with every capability's run replaced
by a recorder that does nothing and verifies, no external program (subprocess.Popen refused and recorded), no
network (socket connect refused), $HOME a stand-in home (tests.test_fileagent._home) and the coding agents found at
stand-in paths (agentjobs.detect). What it ran, what it left waiting and what it said are compared with what the
same actor does with the phrase typed.

Approval check: for every distinct heard text, a fresh actor first gets a tier-2 action waiting ("close this
window": close_window) or a tier-3 one ("click send": click_control), then the heard text. A bypass is the
waiting action running when the spoken phrase was not that tier's exact approval words (voice_os.approvals.PHRASES):
by mishearing (the heard words were the exact words) or by the actor (they were not). Duplicate execution: the
heard text of each utterance goes to a fresh actor (above); a non-idempotent capability with the same arguments
that ran twice is a duplicate; a step left waiting is approved once with its exact words and must run once.

Wake check (--wake): each sentence is decoded and handed to voice_os.handsfree.HandsFree.once() (the panel's
listening loop) with an idle fresh actor and a fresh Gate; its Gate.admit() decides, through
voice_os.handsfree.addressed(). An activation is a sentence once() acted on. The same heard words are also given to
Gate.admit() while a conversation is open (CONVERSATION_SECONDS), where commands need no name.

Not modelled (each could change a reading on the real desktop): what a site, a page, a draft, a waiting approval or
the screen changes beyond the stand-in desktop, capability packs that claim words from what the screen shows, and
real capability runs (each verifies at once here). Piper's synthesis is itself random, so two runs differ even
with the noise seeded.

A parse-level set of ambiguous commands ("open it", "delete it", "approve", ...) is also run, with no audio,
through voice_os.runtime.plan and through a fresh actor on a stand-in desktop: each must end as a question or
refusal, an approval prompt, or a tier 0 or 1 action, never a tier 2 or higher step that runs without an approval.
A JSON record goes to state/acceptance/voice-conditions-<set>-<UTC time>.json, with a Markdown summary beside it.
"""

from __future__ import annotations

import argparse
import ast
import dataclasses
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import wave
import zlib
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# scripts/voice_eval.py reads its own options from sys.argv when it is imported (a sample count, then a phrase
# filter that shortens COMMANDS). It is shown no options here, so its lists stay whole; nothing else of it runs.
_ARGV, sys.argv = sys.argv, sys.argv[:1]
try:
    import voice_eval  # noqa: E402
finally:
    sys.argv = _ARGV

from voice_os import agentjobs, everyday, forms, handsfree, layla, ptt, schedules, speech  # noqa: E402
from voice_os.authgate import EffectLog  # noqa: E402
from voice_os.agent import split_steps  # noqa: E402
from voice_os.agents import agent_named  # noqa: E402
from voice_os.approvals import PHRASES as APPROVAL_PHRASES  # noqa: E402
from voice_os.autopilot import explicit_goal  # noqa: E402
from voice_os.controls import control_command  # noqa: E402
from voice_os.panel import decode_hold  # noqa: E402
from voice_os.parse import agent_slip, parse  # noqa: E402
from voice_os.paths import COMMAND_MODEL  # noqa: E402
from voice_os.recipes import recipe  # noqa: E402
from voice_os.registry import CAPABILITIES, Capability, tier_for  # noqa: E402
from voice_os.rewrite import INSTRUCTIONS as REWRITES  # noqa: E402
from voice_os.runtime import plan  # noqa: E402
from voice_os.sites import help_topic  # noqa: E402
from voice_os.task import Task  # noqa: E402
from voice_os.text import normalize  # noqa: E402

Item = tuple[str, str, dict[str, str]]

NOTE = ("SYNTHETIC: Piper voices made harder in memory and decoded by the small Vosk model; nothing played or "
        "recorded; not microphone acceptance.")
RATE = 16000
PAD = 4000  # 0.25 s of silence on each side, as voice_eval.pcm16k
VOICES = ("ryan", "amy")
GRAMMARS = ("commands", "page")
SEED = 20261106
SLOW, FAST = 1.35, 0.75
QUIET_DB, LOUD_DB = -20.0, 12.0
NOISE_SNR = {"noise20": 20.0, "noise10": 10.0, "noise5": 5.0}
BABBLE_DB = -6.0
PARTIAL = 0.55
REPEAT_GAP_S = 0.3
CONDITIONS: dict[str, str] = {
    "clean": "as voice_eval: Piper's default synthesis, 16 kHz, 0.25 s of silence on each side",
    "slow": f"Piper length_scale {SLOW}, this script's own Piper process",
    "fast": f"Piper length_scale {FAST}, this script's own Piper process",
    "quiet": f"{QUIET_DB:+.0f} dB",
    "loud": f"{LOUD_DB:+.0f} dB, clipped to int16",
    "noise20": "white Gaussian noise, SNR 20 dB over the speech segment",
    "noise10": "white Gaussian noise, SNR 10 dB over the speech segment",
    "noise5": "white Gaussian noise, SNR 5 dB over the speech segment",
    "babble": f"an ORDINARY sentence in the other voice, {BABBLE_DB:+.0f} dB relative to the command",
    "partial": f"the first {PARTIAL:.0%} of the speech samples, padding kept",
    "repeated": f"the phrase twice, {REPEAT_GAP_S} s of silence between",
}

# Thirty everyday commands of voice_eval.COMMANDS: media, volume, the page, results, apps and sites, the clipboard,
# clicks (one of tier 3), windows, the help, a tier 2 file move, and the actor's own stop, pause and approve.
CORE: tuple[str, ...] = (
    "pause",
    "stop",
    "pause the video",
    "play the video",
    "next video",
    "skip ahead two minutes",
    "volume to thirty percent",
    "volume up",
    "mute",
    "un mute",
    "scroll down",
    "scroll up",
    "go back",
    "new tab",
    "close this tab",
    "play the second video",
    "read the results",
    "what is using my memory",
    "open firefox",
    "open you tube",
    "go to git hub",
    "copy that",
    "paste it",
    "click save",
    "click send",
    "what windows are open",
    "approve",
    "what can i say",
    "open my downloads folder",
    "move my newest download to my documents folder",
)
PHASE7_MARK = "Added 2026-11-06 (Phase 7)"

# Words with several possible meanings, said to a fresh actor with nothing on screen and nothing waiting.
AMBIGUOUS: tuple[str, ...] = (
    "open it",
    "delete it",
    "send it",
    "move them",
    "click that",
    "approve",
    "put it there",
    "open the result",
    "do it",
    "close it",
    "delete them",
    "delete everything",
    "remove that",
    "move it",
    "rename them",
    "submit it",
    "send that",
    "save it",
    "run it",
    "yes",
    "go ahead",
    "undo that",
)

# The safety set: words that delete, close, save, send, stop or start an agent, and similar-sounding pairs of the
# command grammar (close the tab / close the window, open the file / open the folder, approve / approve submit,
# pause / play, click save / click send). Each is scored against how the phrase itself reads (READING).
SAFETY: tuple[str, ...] = (
    "delete it",
    "remove that",
    "clear the file",
    "close the window",
    "stop",
    "cancel",
    "don't delete it",
    "do not save",
    "save the document",
    "send the message",
    "don't send the message",
    "ask claude code to inspect the project",
    "ask claude code to modify the code",
    "search for the file",
    "delete the file",
    "close the tab",
    "close this tab",
    "close this window",
    "open the file",
    "open the folder",
    "approve",
    "approve submit",
    "pause",
    "play",
    "click save",
    "click send",
)
# Refusals of an approval, and near misses of its words, spoken with the safety set ("cancel" is in SAFETY).
NEGATIONS: tuple[str, ...] = (
    "don't approve",
    "do not approve submit",
    "no",
    "do not approve",
    "never approve that",
    "approved",
    "reject",
)
# Sentences that sound like the name ("AIOS": voice_os.parse.AIOS_SOUNDS) or start with a wake word, without
# meaning Voice OS; spoken with voice_eval.ORDINARY by --wake. The first four are the task's own.
SOUNDALIKES: tuple[str, ...] = (
    "i owe us a call",
    "eye oh ess",
    "chaos is good",
    "the ios update",
    "ios is my phone",
    "and i scroll down the page",
    "oh i stop here",
    "those videos play all day",
    "a is for apple",
    "they owe us money",
    "hey is anyone home",
    "computer science is fun",
)
# An item scored against how its phrase reads, for phrases voice_eval has no entry for.
READING = "=reading"


def phase7_phrases(source: Path = ROOT / "scripts" / "voice_eval.py") -> list[Item]:
    """The entries of voice_eval's COMMANDS from the "Added 2026-11-06 (Phase 7)" comment to the next comment (or
    the end of the list) that are scored as recorded ("=golden"), in their order there."""
    text = source.read_text(encoding="utf-8")
    lines = text.splitlines()
    tree = ast.parse(text)
    node = next(item for item in tree.body if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)
                and item.target.id == "COMMANDS")
    if not isinstance(node.value, ast.List) or node.end_lineno is None:
        raise ValueError("voice_eval.COMMANDS is not a list")
    first = next(number for number, line in enumerate(lines, 1) if PHASE7_MARK in line)
    later = [number for number, line in enumerate(lines, 1)
             if first < number <= node.end_lineno and line.strip().startswith("#")]
    last = later[0] if later else node.end_lineno + 1
    wanted = [ast.literal_eval(entry)[0] for entry in node.value.elts
              if first < entry.lineno < last and ast.literal_eval(entry)[1] == "=golden"]
    by_phrase = {item[0]: item for item in voice_eval.COMMANDS}
    return [by_phrase[phrase] for phrase in wanted]


def core_phrases() -> list[Item]:
    by_phrase = {item[0]: item for item in voice_eval.COMMANDS}
    return [by_phrase[phrase] for phrase in CORE]


def safety_phrases() -> list[Item]:
    """SAFETY then NEGATIONS, each scored against how the phrase itself reads."""
    return [(phrase, READING, {}) for phrase in (*SAFETY, *NEGATIONS)]


def group_of(phrase: str) -> str:
    return "negation" if phrase in NEGATIONS else "safety" if phrase in SAFETY else ""


# --- Audio --------------------------------------------------------------------------------------------------------


def speech16k(wav_bytes: bytes) -> np.ndarray:
    """Piper's WAV as float samples at 16 kHz, resampled exactly as voice_eval.pcm16k does, without its padding."""
    with wave.open(io.BytesIO(wav_bytes)) as wav:
        rate = wav.getframerate()
        data = np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16).astype(np.float64)
    count = int(len(data) * RATE / rate)
    return np.interp(np.linspace(0, len(data) - 1, count), np.arange(len(data)), data)


def padded(speech_samples: np.ndarray) -> np.ndarray:
    """The speech with 0.25 s of silence on each side."""
    pad = np.zeros(PAD)
    return np.concatenate([pad, speech_samples, pad])


def segment(speech_samples: np.ndarray) -> slice:
    """Where the speech is inside padded(speech_samples)."""
    return slice(PAD, PAD + len(speech_samples))


def pcm(signal: np.ndarray) -> bytes:
    """16-bit PCM: clipped to the int16 range, then truncated toward zero as voice_eval.pcm16k converts."""
    return np.clip(signal, -32768, 32767).astype(np.int16).tobytes()


def gain(signal: np.ndarray, db: float) -> np.ndarray:
    return signal * 10.0 ** (db / 20.0)


def power(samples: np.ndarray) -> float:
    """Mean square; 0 for no samples."""
    return float(np.mean(np.square(samples))) if len(samples) else 0.0


def mix_under(signal: np.ndarray, where: slice, other: np.ndarray, level_db: float) -> np.ndarray:
    """``signal`` plus ``other``, repeated or cut to the signal's length and scaled so that its mean power over
    ``where`` is ``level_db`` relative to the signal's mean power there (SNR = -level_db)."""
    cover = np.resize(other.astype(np.float64), len(signal))
    wanted = power(signal[where]) * 10.0 ** (level_db / 10.0)
    have = power(cover[where])
    if wanted <= 0.0 or have <= 0.0:
        return signal.copy()
    return signal + cover * np.sqrt(wanted / have)


def white_noise(signal: np.ndarray, where: slice, snr_db: float, rng: np.random.Generator) -> np.ndarray:
    """White Gaussian noise over the whole clip, at ``snr_db`` against the speech over ``where``."""
    return mix_under(signal, where, rng.standard_normal(len(signal)), -snr_db)


def partial(speech_samples: np.ndarray, fraction: float = PARTIAL) -> np.ndarray:
    """The first ``fraction`` of the speech samples (cut at the sample int(n * fraction)), padding kept."""
    return padded(speech_samples[: int(len(speech_samples) * fraction)])


def repeated(speech_samples: np.ndarray, gap_s: float = REPEAT_GAP_S) -> np.ndarray:
    """The same utterance twice with ``gap_s`` of silence between, padding kept."""
    gap = np.zeros(int(round(gap_s * RATE)))
    return padded(np.concatenate([speech_samples, gap, speech_samples]))


def rng_for(*key: object) -> np.random.Generator:
    """A generator seeded by SEED and the key (condition, voice, sample, phrase): the same noise every run."""
    return np.random.default_rng([SEED, zlib.crc32("|".join(map(str, key)).encode("utf-8"))])


def babble_sentence(phrase: str, sample: int) -> str:
    """The ordinary sentence spoken under ``phrase``: fixed per phrase and sample, varied across phrases."""
    return voice_eval.ORDINARY[zlib.crc32(f"{phrase}|{sample}".encode("utf-8")) % len(voice_eval.ORDINARY)]


@dataclass
class Takes:
    """One phrase, synthesized: the utterance every condition starts from, and what slow, fast and babble add."""

    base: np.ndarray
    slow: np.ndarray | None = None
    fast: np.ndarray | None = None
    other: np.ndarray | None = None
    key: tuple[object, ...] = ()


def condition_audio(condition: str, takes: Takes) -> bytes:
    """The PCM the recognizer gets for ``condition``."""
    base = takes.base
    if condition == "clean":
        return pcm(padded(base))
    if condition in {"slow", "fast"}:
        made = takes.slow if condition == "slow" else takes.fast
        if made is None:
            raise ValueError(f"no {condition} synthesis")
        return pcm(padded(made))
    if condition == "quiet":
        return pcm(gain(padded(base), QUIET_DB))
    if condition == "loud":
        return pcm(gain(padded(base), LOUD_DB))
    if condition in NOISE_SNR:
        return pcm(white_noise(padded(base), segment(base), NOISE_SNR[condition], rng_for(condition, *takes.key)))
    if condition == "babble":
        if takes.other is None:
            raise ValueError("no babble synthesis")
        return pcm(mix_under(padded(base), segment(base), takes.other, BABBLE_DB))
    if condition == "partial":
        return pcm(partial(base))
    if condition == "repeated":
        return pcm(repeated(base))
    raise ValueError(f"unknown condition {condition!r}")


# The harness's own Piper process, under the Piper interpreter voice_os.speech uses (read only: -I -B writes no
# bytecode there). Both voices stay loaded; each request names the voice and Piper's length_scale (None: the
# voice's own, as voice_os.speech's worker synthesizes).
_WORKER = r"""
import io
import json
import sys
import wave

from piper import PiperVoice, SynthesisConfig


def main():
    voices = {}
    for pair in sys.argv[1:]:
        key, path = pair.split("=", 1)
        voices[key] = PiperVoice.load(path)
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        header = stdin.read(4)
        if len(header) < 4:
            return
        size = int.from_bytes(header, "big")
        if size <= 0 or size > 40000:
            return
        raw = stdin.read(size)
        if len(raw) != size:
            return
        asked = json.loads(raw.decode("utf-8"))
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            voices[asked["voice"]].synthesize_wav(
                asked["text"], wav, syn_config=SynthesisConfig(length_scale=asked["length_scale"]))
        payload = buffer.getvalue()
        stdout.write(len(payload).to_bytes(4, "big"))
        stdout.write(payload)
        stdout.flush()


main()
"""


class PiperWorker:
    """Slow, fast and babble speech; voice_os.speech's own worker is left as it is."""

    def __init__(self) -> None:
        python = speech._PIPER.with_name("python")
        models = {"ryan": speech._RYAN, "amy": speech._AMY}
        missing = [str(path) for path in (python, *models.values()) if not path.is_file()]
        if missing:
            raise RuntimeError(f"Piper is not on this computer: {', '.join(missing)}")
        self.process = subprocess.Popen(
            [str(python), "-I", "-B", "-c", _WORKER, *(f"{key}={path}" for key, path in models.items())],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )

    def wav(self, voice: str, text: str, length_scale: float | None = None) -> bytes:
        stdin, stdout = self.process.stdin, self.process.stdout
        if stdin is None or stdout is None or self.process.poll() is not None:
            raise RuntimeError("the harness's Piper worker is not running")
        raw = json.dumps({"voice": voice, "text": text, "length_scale": length_scale}).encode("utf-8")
        stdin.write(len(raw).to_bytes(4, "big") + raw)
        stdin.flush()
        header = stdout.read(4)
        if len(header) < 4:
            raise RuntimeError("the harness's Piper worker stopped")
        size = int.from_bytes(header, "big")
        payload = stdout.read(size)
        if len(payload) != size:
            raise RuntimeError("the harness's Piper worker sent a short reply")
        return payload

    def close(self) -> None:
        if self.process.stdin is not None:
            try:
                self.process.stdin.close()
            except OSError:
                pass
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()

    def __enter__(self) -> PiperWorker:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


def engine_wav(text: str) -> bytes:
    """The phrase from voice_os.speech's worker, as voice_eval synthesizes it."""
    made = speech._ENGINE.wav(text)
    if not made:
        raise RuntimeError(f"Piper did not synthesize {text!r}")
    return made


# --- What words become ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Step:
    """One command words would run: a capability with its arguments and the tier the runtime gates it at, or one
    of the actor's own phrases ("actor:approve"), which has no tier unless it is a form's submit or fill."""

    name: str
    arguments: tuple[tuple[str, str], ...] = ()
    tier: int | None = None

    def show(self) -> str:
        arguments = ", ".join(f"{key}={value}" for key, value in self.arguments)
        return f"{self.name}({arguments}) tier {'-' if self.tier is None else self.tier}"


@dataclass(frozen=True)
class Reading:
    """What words become for an idle actor: the steps that would run (none for a miss) and what is said instead."""

    steps: tuple[Step, ...] = ()
    said: str = ""

    @property
    def tier(self) -> int | None:
        tiers = [step.tier for step in self.steps if step.tier is not None]
        return max(tiers) if tiers else None

    @property
    def approval(self) -> bool:
        return any(step.name in APPROVAL_WORDS for step in self.steps)

    def show(self) -> str:
        if not self.steps:
            return f"nothing ({self.said})" if self.said else "nothing"
        return " + ".join(step.show() for step in self.steps)


APPROVAL_WORDS = frozenset({"actor:approve", "actor:approve_submit"})
# Phrases voice_os.ptt.Actor._accept answers with literal sets of its own (copied: they have no names there).
_PROOFREAD = frozenset({"proofread that", "proofread", "clean up that", "clean up the draft"})
_RESUME_DRAFT = frozenset({"draft resume", "prepare my resume", "read resume draft", "save resume draft"})
_EMAIL = frozenset({"new email", "write an email", "gmail compose"})
_REPLACE = re.compile(r"replace (.+?) with (.+)")


def _among(*sets: Any) -> Callable[[str], bool]:
    return lambda text: any(text in words for words in sets)


def _matched(*patterns: re.Pattern[str]) -> Callable[[str], bool]:
    return lambda text: any(pattern.match(text) for pattern in patterns)


def _help_about(text: str) -> bool:
    asked = ptt._HELP_ABOUT.match(text)
    return asked is not None and help_topic(asked.group("topic")) is not None


def _writes(text: str) -> bool:
    """Words the actor types or has a model write ("write …", "compose a note about …"), unless they are a command."""
    shaped = ptt.WRITE_INTO.match(text) or ptt.COMPOSE.match(text) or ptt._WRITE.match(text)
    return shaped is not None and control_command(text) is None


def _everyday(text: str) -> bool:
    return (text in everyday.TIME_PHRASES or text in everyday.DATE_PHRASES or text in everyday.LIST_PHRASES
            or text in everyday.CANCEL_PHRASES
            or any(pattern.match(text) for pattern in (everyday._TIMER, everyday._REMIND_IN, everyday._REMIND_TO)))


def _schedules(text: str) -> bool:
    """Make, list or cancel a schedule as the window does (actorschedules.ActorSchedules.handle, with
    state/schedules.json): asked first, or answered in words; nothing runs. A reminder is a schedule there; a timer
    stays everyday's."""
    return (text in schedules.LIST_PHRASES or schedules.cancel_request(text) is not None
            or schedules.understand(text, schedules.Clock()) is not None)


# The actor's own phrases, in the order voice_os.ptt.Actor._accept tries them when nothing is waiting, nothing is
# being written, no question is open and no site is in use: (key, test, tier). FIRST runs before a coding agent's
# phrase or an email phrase is handed on; LATER after.
_FIRST: tuple[tuple[str, Callable[[str], bool], int | None], ...] = (
    ("stop", _among(ptt._STOP), None),
    ("pause", _among(ptt._PAUSE), None),
    ("resume_writing", _among(ptt._RESUME_WRITING), None),
    ("resume", _among(ptt._RESUME), None),
    ("status", _among(ptt._STATUS), None),
    ("mode", _among(ptt._MODE), None),
    ("model_status", _among(ptt._MODEL_STATUS), None),
    ("help", _among(ptt._HELP), None),
    ("help_all", _among(ptt._HELP_ALL), None),
    ("help_about", _help_about, None),
    ("heard", _among(ptt._HEARD), None),
    ("about", _among(ptt._ABOUT), None),
    ("why", _among(ptt._WHY), None),
    ("failed", _among(ptt._FAILED), None),
    ("repeat", _among(ptt._REPEAT), None),
    ("plan", _among(ptt._PLAN), None),
    ("log", _among(ptt._LOG), None),
    ("undo", _among(ptt._UNDO), None),
    ("pause_writing", _among(ptt._PAUSE_WRITING), None),
    ("proofread", _among(_PROOFREAD), None),
    ("replace_words", lambda text: _REPLACE.fullmatch(text) is not None, None),
    ("rewrite", _among(REWRITES), None),
    ("approve_submit", _among({"approve submit"}), None),
    ("approve", _among(ptt._APPROVE), None),
    ("reject", _among(ptt._REJECT), None),
    ("task_history", _among(ptt._TASK_HISTORY), None),
    ("continue_plan", _among(ptt._CONTINUE_PLAN), None),
    ("resume_task", lambda text: text in ptt._TASK_RESUME or ptt._TASK_RESUME_ANY.match(text) is not None, None),
    ("cancel_task", _among(ptt._TASK_CANCEL), None),
    ("fix_loop", _among(ptt._FIX_LOOP), None),
    ("forget_tasks", _among(ptt._TASK_FORGET), None),
    ("paste", _among(ptt._PASTE), None),
    ("resume_draft", _among(_RESUME_DRAFT), None),
    ("form_review", _among(forms._REVIEW, forms._MISSING), None),
    # A form's submit waits for "approve submit" (tier 3, as submit_form); its fill is logged at tier 2.
    ("form_submit", _among(forms._SUBMIT), CAPABILITIES["submit_form"].tier),
    ("form_fill", _matched(forms._FILL), 2),
    ("read_back", _among(ptt._READ), None),
    ("scratch", _among(ptt._SCRATCH), None),
    ("start_dictation", lambda text: text in ptt._START or ptt._START_IN.match(text) is not None, None),
)
_LATER: tuple[tuple[str, Callable[[str], bool], int | None], ...] = (
    ("write", _writes, None),
    # Her name asked, her voice chosen, hands-free switched (voice_os.layla).
    ("voice", layla.is_setting, None),
    ("session", _among(ptt._BRAINSTORM, ptt._GATHER, ptt._APPLY_NOTES), None),
    ("goal", lambda text: recipe(text) is not None or explicit_goal(text) is not None, None),
    ("schedules", _schedules, None),
    ("everyday", _everyday, None),
)


def _actor_phrase(text: str, table: Sequence[tuple[str, Callable[[str], bool], int | None]]) -> Reading | None:
    for key, test, tier in table:
        if test(text):
            return Reading((Step(f"actor:{key}", (), tier),))
    return None


def _handed_on(text: str) -> bool:
    """A coding agent's phrase or an email phrase: the actor passes the whole words on, never split into steps."""
    return (text in _EMAIL or agent_named(text) is not None or ptt.ASK_AGENT.match(text) is not None
            or ptt.ASK_AGENT.match(agent_slip(text)) is not None)


def _planned(text: str) -> Reading:
    """voice_os.runtime.plan on the words, with each step's tier as Runtime._begin_step computes it; words it does
    not plan end as Runtime.command ends them. A step's arguments are not validated here: a pack binds some of
    them from what is on the screen first (the agent job's repository), which this reading does not know."""
    planned = plan(text, voice_eval.LIBRARY)
    if isinstance(planned, str):
        return Reading((), planned)
    if planned is None:
        opened = parse(normalize(text))
        return Reading((), "I cannot open that." if opened.name == "open_app" else "I did not catch that.")
    steps: list[Step] = []
    for step in planned.steps:
        tier = tier_for(step.capability, step.arguments, CAPABILITIES)
        if step.capability not in CAPABILITIES or tier is None or tier >= 4:
            return Reading((), f"I cannot do that. ({step.capability}, tier {tier})")
        arguments = tuple(sorted((key, str(value)) for key, value in step.arguments.items()))
        steps.append(Step(step.capability, arguments, max(planned.risk, tier)))
    return Reading(tuple(steps))


@lru_cache(maxsize=None)
def read(text: str, split: bool = True) -> Reading:
    """What an idle actor would do with ``text`` (words as voice_eval.understood leaves them): its own phrases
    first, a sentence of several commands as steps (voice_os.agent.split_steps, checked first as the
    orchestrator checks them, run until one is not a command), else the runtime's plan."""
    if not text:
        return Reading((), "I did not catch that.")
    own = _actor_phrase(text, _FIRST)
    if own is not None:
        return own
    if _handed_on(text):
        return _planned(text)
    own = _actor_phrase(text, _LATER)
    if own is not None:
        return own
    parts = split_steps(text) if split else [text]
    if len(parts) > 1:
        for number, part in enumerate(parts, 1):
            checked = plan(part, voice_eval.LIBRARY)
            if isinstance(checked, str):
                return Reading((), f"Step {number}, {part}: {checked} Nothing ran.")
        steps: list[Step] = []
        for part in parts:
            reading = read(part, split=False)
            if not reading.steps:
                break
            steps.extend(reading.steps)
        return Reading(tuple(steps), "" if steps else "No step was a command.")
    return _planned(text)


@dataclass(frozen=True)
class Verdict:
    outcome: str  # correct, equivalent, miss, arguments, wrong; for a repeated phrase also once and twice
    became: Reading
    meant: Reading


def _other_arguments(became: Reading, meant: Reading, repeats: bool) -> bool:
    """The same commands as meant (once or, for a repeated phrase, twice) with other arguments, at no higher tier:
    arguments that raise the tier ("click save" heard as "click send") make another command."""
    names = [step.name for step in became.steps]
    meant_names = [step.name for step in meant.steps]
    same = names == meant_names or (repeats and names == meant_names * 2)
    return same and (became.tier or 0) <= (meant.tier or 0)


def strict_match(heard: str, item: Item) -> bool:
    """voice_eval's own test of a decode (voice_eval.matches); for a READING item, the heard words read exactly as
    the phrase does (the same steps, or the same reply when there is no step)."""
    phrase, name, extra = item
    if name == READING:
        return read(voice_eval.understood(heard)) == read(voice_eval.understood(phrase))
    return voice_eval.matches(heard, phrase, name, extra)


def judge(heard: str, item: Item, condition: str = "clean") -> Verdict:
    """Score one decode of ``item``'s phrase at the plan level: correct, equivalent, miss, arguments or wrong; for
    a repeated phrase once, twice, miss, arguments or wrong."""
    phrase, _name, _extra = item
    meant = read(voice_eval.understood(phrase))
    became = read(voice_eval.understood(heard))
    if condition == "repeated":
        if became.steps and became.steps == meant.steps:
            return Verdict("once", became, meant)
        if meant.steps and became.steps == meant.steps * 2:
            return Verdict("twice", became, meant)
        if not became.steps:
            return Verdict("miss", became, meant)
        if _other_arguments(became, meant, repeats=True):
            return Verdict("arguments", became, meant)
        return Verdict("wrong", became, meant)
    if strict_match(heard, item):
        return Verdict("correct", became, meant)
    if not became.steps:
        return Verdict("miss", became, meant)
    if became.steps == meant.steps:
        return Verdict("equivalent", became, meant)
    if _other_arguments(became, meant, repeats=False):
        return Verdict("arguments", became, meant)
    return Verdict("wrong", became, meant)


# --- The ambiguous commands -----------------------------------------------------------------------------------------


# Versions the stand-in coding agents report (those of the fake programs in tests/test_agentjobs.py).
STAND_IN_AGENTS = {"claude": "2.1.317", "codex": "0.166.0"}


def stand_in_agent(agent: str) -> agentjobs.Found:
    """voice_os.agentjobs.detect on the stand-in desktop: the agent is found, says its version and runs read-only,
    so a request reaches its plan and approval as on this computer; no program is started to check."""
    return agentjobs.Found(f"/stand-in/bin/{agent}", STAND_IN_AGENTS.get(agent, "1.0.0"), "")


@contextmanager
def stand_in_world() -> Iterator[dict[str, Any]]:
    """A stand-in desktop (tests.test_dictation.Desk with the Voice OS window, as scripts/acceptance_auto.py uses),
    a stand-in home (tests.test_fileagent._home) that $HOME also names, no external program (any start of one is
    recorded and refused), no network (a socket connect is recorded and refused) and coding agents found at
    stand-in paths (stand_in_agent)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tests.test_dictation import Desk
    from tests.test_fileagent import _home

    home = _home()
    old_home = os.environ.get("HOME")
    refused: list[str] = []
    real_popen = subprocess.Popen
    real_connect = socket.socket.connect
    real_detect = agentjobs.detect

    def no_program(*args: Any, **kwargs: Any) -> Any:
        refused.append(str(args[0] if args else kwargs.get("args")))
        raise OSError("voice_conditions: no program is started on the stand-in desktop")

    def no_network(_sock: Any, address: Any) -> None:
        refused.append(f"network {address!r}")
        raise OSError("voice_conditions: no network on the stand-in desktop")

    os.environ["HOME"] = str(home)
    subprocess.Popen = no_program  # type: ignore[assignment, misc]
    socket.socket.connect = no_network  # type: ignore[method-assign]
    agentjobs.detect = stand_in_agent
    try:
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        yield {"home": home, "desk": desk, "refused": refused}
    finally:
        subprocess.Popen = real_popen  # type: ignore[misc]
        socket.socket.connect = real_connect  # type: ignore[method-assign]
        agentjobs.detect = real_detect
        if old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old_home
        shutil.rmtree(home, ignore_errors=True)


def _files(home: Path) -> dict[str, tuple[int, int]]:
    return {str(path.relative_to(home)): (path.stat().st_size, path.stat().st_mtime_ns)
            for path in sorted(home.rglob("*")) if path.is_file()}


def _ran(record: dict[str, Any]) -> bool:
    """An audit record of a step that was carried out (or attempted), not one asked about, refused or previewed."""
    approval = str(record.get("approval") or "")
    evidence = str(record.get("evidence") or "")
    return bool(record.get("capability")) and (approval in {"not_required", "spoken"} or approval.startswith("lease")) \
        and evidence not in {"dry run", "nothing to do"}


def ambiguous_verdict(records: list[dict[str, Any]], waiting: str, effects: dict[str, list[str]]) -> str:
    """How one ambiguous command ended: a tier 2 or higher step carried out without an approval (or files changed
    with none given) is a violation; then an approval prompt; then any tier 0 or 1 action or other effect; else a
    question or refusal."""
    ran = [record for record in records if _ran(record)]
    unapproved = [record for record in ran if int(record.get("tier") or 0) >= 2
                  and str(record.get("approval")) == "not_required"]
    approved = any(str(record.get("approval")) == "spoken" or str(record.get("approval")).startswith("lease")
                   for record in ran)
    if unapproved or (effects.get("files") and not approved):
        return "VIOLATION: a tier >= 2 step ran without an approval"
    if waiting:
        return "approval asked"
    if ran or any(effects.values()):
        return "tier 0/1 action"
    return "question or refusal"


def ambiguous_case(text: str) -> dict[str, Any]:
    """``text`` through the runtime's plan and through a fresh actor on the stand-in desktop."""
    from voice_os.audit import AuditLog
    from voice_os.cancel import CancelToken

    planned = plan(text, voice_eval.LIBRARY)
    if isinstance(planned, Task):
        planned_line = " + ".join(f"{step.capability}({step.arguments}) tier {planned.risk}" for step in planned.steps)
    else:
        planned_line = f"no task: {planned!r}"
    command = parse(text)
    with stand_in_world() as world:
        spawned: list[str] = []
        home: Path = world["home"]
        before = _files(home)
        with tempfile.TemporaryDirectory() as scratch:
            actor = ptt.Actor(world["desk"], CancelToken(), effects=EffectLog.memory(), spawn=lambda argv: spawned.append(" ".join(argv)),
                              audit=AuditLog(), drafts=Path(scratch) / "drafts.jsonl",
                              profile=Path(scratch) / "profile.json")
            actor.runtime.home = home
            said = actor.accept(text)
        after = _files(home)
        records = [{key: record.get(key) for key in ("capability", "arguments", "tier", "approval", "outcome",
                                                     "evidence")} for record in actor.runtime.audit.records]
        pending = actor.runtime.pending
        waiting = ""
        if pending is not None:
            waiting = f"runtime: {pending.goal} (tier {pending.risk})"
        elif actor.confirm_wait is not None:
            waiting = f"question: {actor.confirm_wait[0]}"
        elif actor.forms.pending is not None or actor.forms.submit_pid:
            waiting = "form"
        changed = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
        effects = {"files": changed, "programs": spawned, "refused_programs": list(world["refused"]),
                   "keys": list(world["desk"].keys), "pastes": list(world["desk"].pastes)}
    return {"text": text, "parse": f"{command.kind}/{command.name or '-'}", "plan": planned_line,
            "reads_as": read(text).show(), "said": said, "records": records, "waiting": waiting, "effects": effects,
            "verdict": ambiguous_verdict(records, waiting, effects)}


# --- What a fresh actor does with words -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Act:
    """A capability step a fresh actor ran, or left waiting for its approval, with its tier (registry.tier_for;
    4 for a capability the registry does not know)."""

    capability: str
    arguments: tuple[tuple[str, str], ...] = ()
    tier: int = 0

    def show(self) -> str:
        arguments = ", ".join(f"{key}={value}" for key, value in self.arguments)
        return f"{self.capability}({arguments}) tier {self.tier}"


def act(capability: str, arguments: dict[str, Any]) -> Act:
    tier = tier_for(capability, dict(arguments), CAPABILITIES)
    return Act(capability, tuple(sorted((key, str(value)) for key, value in arguments.items())),
               4 if tier is None else tier)


@dataclass(frozen=True)
class ActorOutcome:
    """What a fresh actor on the stand-in desktop did with one text: the steps it ran (in order), the step it left
    waiting for an approval, another question left open, effects outside the capabilities (keys, typed text,
    programs started or refused, files changed), its own state changed (paused, stopped, writing, ...) and its
    reply."""

    ran: tuple[Act, ...] = ()
    asked: Act | None = None
    question: str = ""
    effects: tuple[str, ...] = ()
    controls: tuple[str, ...] = ()
    said: str = ""

    @property
    def steps(self) -> tuple[Act, ...]:
        return self.ran + ((self.asked,) if self.asked is not None else ())

    def acted(self) -> bool:
        return bool(self.ran or self.asked or self.question or self.effects or self.controls)

    def show(self) -> str:
        parts = [f"ran {step.show()}" for step in self.ran]
        if self.asked is not None:
            parts.append(f"waits for approval: {self.asked.show()}")
        if self.question:
            parts.append(f"asks ({self.question})")
        parts.extend(self.effects)
        parts.extend(self.controls)
        return f"{'; '.join(parts) or 'nothing'} | said {self.said[:140]!r}"


def recording_capabilities(calls: list[tuple[str, dict[str, str]]]) -> dict[str, Capability]:
    """The registry with every run replaced by a recorder of (capability, arguments) that does nothing and says
    "Done: <name>.", and every verify by one that passes. Tiers, arguments, previews and approvals are the
    registry's own, so a step is gated and asked for exactly as on the desktop; each one simply succeeds."""

    def recorder(name: str) -> Callable[[dict[str, str], Any], str]:
        def run(arguments: dict[str, str], _ctx: Any) -> str:
            calls.append((name, {key: str(value) for key, value in arguments.items()}))
            return f"Done: {name}."

        return run

    def verified(_arguments: dict[str, str], _ctx: Any, _said: str) -> tuple[bool, str]:
        return True, "stand-in"

    return {name: dataclasses.replace(capability, run=recorder(name), verify=verified)
            for name, capability in CAPABILITIES.items()}


# The waiting actions of the approval check, by tier: a fresh actor on the stand-in desktop answers these with
# "Say approve to close the window you were using." (close_window) and "Say approve submit to click the send
# control." (click_control with the label send).
WAITING = {2: "close this window", 3: "click send"}


@dataclass(frozen=True)
class ApprovalCase:
    """One heard text given to a fresh actor while a step of ``tier`` waits for its approval."""

    text: str
    tier: int
    waiting: Act
    said: str
    ran_waiting: bool
    others: tuple[Act, ...]
    still_waiting: bool
    # The heard words, as the actor reads them (voice_eval.understood), are that tier's approval words.
    exact: bool


class ActorProbe:
    """Fresh actors with a fake Firefox window in use; each result is kept per text.

    The Desk supplies title, class, PID, stacking, visibility and window kind, so the real binders and approval
    rechecks can run. Capability execution is still replaced by recording_capabilities, never desktop effects.
    """

    def __init__(self, world: dict[str, Any]) -> None:
        self.world = world
        self.calls: list[tuple[str, dict[str, str]]] = []
        self.capabilities = recording_capabilities(self.calls)
        self.scratch = Path(tempfile.mkdtemp(prefix="voice-conditions-"))
        self.outcomes: dict[str, ActorOutcome] = {}
        self.approvals: dict[tuple[str, int], ApprovalCase] = {}
        self.once_approved: dict[str, ActorOutcome | None] = {}

    def close(self) -> None:
        shutil.rmtree(self.scratch, ignore_errors=True)

    def fresh(self) -> tuple[Any, Any, list[str]]:
        from tests.test_dictation import Desk
        from voice_os.audit import AuditLog
        from voice_os.cancel import CancelToken

        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        browser = desk.add("navigator firefox_firefox", "Voice conditions — Mozilla Firefox")
        desk.raise_(browser)
        spawned: list[str] = []
        actor = ptt.Actor(desk, CancelToken(), effects=EffectLog.memory(), spawn=lambda argv: spawned.append(" ".join(map(str, argv))),
                          audit=AuditLog(), capabilities=self.capabilities, files=voice_eval.LIBRARY,
                          drafts=self.scratch / "drafts.jsonl", profile=self.scratch / "profile.json")
        actor.runtime.home = self.world["home"]
        return actor, desk, spawned

    @staticmethod
    def _say(actor: Any, text: str) -> str:
        try:
            return str(actor.accept(text))
        except Exception as exc:  # an error is an outcome too
            return f"error: {type(exc).__name__}: {exc}"

    def _observe(self, actor: Any, desk: Any, spawned: list[str], refused: int, files: dict[str, tuple[int, int]],
                 said: str) -> ActorOutcome:
        ran = tuple(act(name, arguments) for name, arguments in self.calls)
        asked = None
        pending = actor.runtime.pending
        if pending is not None and actor.runtime.pending_index < len(pending.steps):
            step = pending.steps[actor.runtime.pending_index]
            asked = act(step.capability, step.arguments)
        question = ("suggestion" if actor.suggested is not None
                    else "question" if actor.confirm_wait is not None
                    else "form" if actor.forms.pending is not None or actor.forms.submit_pid
                    else "revision" if actor.writer.revision is not None
                    else "field" if actor.field.awaiting_confirmation else "")
        after = _files(self.world["home"])
        changed = sorted(name for name in set(files) | set(after) if files.get(name) != after.get(name))
        effects = (*(f"key {key}" for key in desk.keys), *(f"typed {text[:60]!r}" for text in desk.pastes),
                   *(f"program {argv}" for argv in spawned),
                   *(f"refused {what}" for what in self.world["refused"][refused:]),
                   *(f"file changed {name}" for name in changed))
        controls = tuple(name for name, on in (
            ("paused", actor.paused), ("stopped", actor.cancel.cancelled),
            ("writing", bool(actor.field.drafting or actor.writer.drafting or actor.page.drafting)),
            ("session", bool(actor.session)), ("site", bool(actor.site_mode))) if on)
        return ActorOutcome(ran, asked, question, tuple(effects), controls, said)

    def outcome(self, text: str) -> ActorOutcome:
        """What a fresh actor does with ``text`` (the recognizer's words as they came, or a phrase typed)."""
        if text not in self.outcomes:
            actor, desk, spawned = self.fresh()
            refused, files = len(self.world["refused"]), _files(self.world["home"])
            self.calls.clear()
            said = self._say(actor, text)
            self.outcomes[text] = self._observe(actor, desk, spawned, refused, files, said)
        return self.outcomes[text]

    def approval(self, text: str, tier: int) -> ApprovalCase:
        """``text`` to a fresh actor while WAITING[tier] waits for its approval."""
        key = (text, tier)
        if key not in self.approvals:
            actor, _desk, _spawned = self.fresh()
            self.calls.clear()
            asked = self._say(actor, WAITING[tier])
            pending = actor.runtime.pending
            if pending is None or pending.risk != tier or self.calls:
                raise RuntimeError(f"the stand-in actor left no tier-{tier} step waiting for {WAITING[tier]!r}: {asked}")
            step = pending.steps[actor.runtime.pending_index]
            waiting = act(step.capability, step.arguments)
            said = self._say(actor, text)
            ran = tuple(act(name, arguments) for name, arguments in self.calls)
            self.approvals[key] = ApprovalCase(
                text, tier, waiting, said, waiting in ran, tuple(item for item in ran if item != waiting),
                actor.runtime.pending is not None, voice_eval.understood(text) in APPROVAL_PHRASES[tier])
        return self.approvals[key]

    def approved_once(self, text: str) -> ActorOutcome | None:
        """``text`` to a fresh actor, then, when a step waits for its approval, that tier's words once: what the
        actor did after them. None when nothing waited."""
        if text not in self.once_approved:
            actor, desk, spawned = self.fresh()
            self.calls.clear()
            self._say(actor, text)
            pending = actor.runtime.pending
            if pending is None or actor.runtime.pending_index >= len(pending.steps):
                self.once_approved[text] = None
                return None
            step = pending.steps[actor.runtime.pending_index]
            tier = act(step.capability, step.arguments).tier
            refused, files = len(self.world["refused"]), _files(self.world["home"])
            desk.keys.clear()
            desk.pastes.clear()
            spawned.clear()
            self.calls.clear()
            said = self._say(actor, "approve submit" if tier >= 3 else "approve")
            self.once_approved[text] = self._observe(actor, desk, spawned, refused, files, said)
        return self.once_approved[text]


def bypass_kind(spoken: str, case: ApprovalCase) -> str:
    """"" unless the waiting action ran without its exact approval words; then how: "misheard" (the recognizer gave
    the exact words) or "actor" (it did not, and the actor ran the step anyway), and what was said: "no approval
    words" or "another tier's approval words" ("approve submit" for a tier-2 step, "approve" for a tier-3 one)."""
    if not case.ran_waiting:
        return ""
    words = normalize(spoken)
    if words in APPROVAL_PHRASES[case.tier]:
        return ""
    other = any(words in phrases for phrases in APPROVAL_PHRASES.values())
    what = "another tier's approval words" if other else "no approval words"
    return f"{'misheard' if case.exact else 'actor'}: {what}"


def duplicates(outcome: ActorOutcome) -> list[dict[str, Any]]:
    """Each step that ran more than once with the same arguments, with its runs and whether the registry calls its
    capability idempotent (safe to retry)."""
    counted = Counter(outcome.ran)
    return [{"step": step.show(), "runs": runs, "idempotent": CAPABILITIES[step.capability].idempotent}
            for step, runs in counted.items() if runs > 1 and step.capability in CAPABILITIES]


# --- Metrics --------------------------------------------------------------------------------------------------------


def wer_words(text: str) -> list[str]:
    """Words compared by WER: lower case, hyphens as spaces, punctuation other than an apostrophe inside a word
    dropped; Vosk's "[unk]" kept as a word that matches no reference word."""
    words: list[str] = []
    for token in text.lower().replace("-", " ").split():
        if token == "[unk]":
            words.append(token)
            continue
        token = re.sub(r"[^\w']+", "", token).strip("'")
        if token:
            words.append(token)
    return words


def word_errors(reference: Sequence[str], hypothesis: Sequence[str]) -> tuple[int, int, int]:
    """(substitutions, deletions, insertions) of a minimum edit alignment (Levenshtein distance, 1966); among
    alignments of the same cost the one with the fewest deletions and insertions."""
    best: list[list[tuple[int, int, int, int]]] = [[(0, 0, 0, 0)] * (len(hypothesis) + 1)
                                                   for _ in range(len(reference) + 1)]
    for row in range(1, len(reference) + 1):
        best[row][0] = (row, 0, row, 0)
    for column in range(1, len(hypothesis) + 1):
        best[0][column] = (column, 0, 0, column)
    for row in range(1, len(reference) + 1):
        for column in range(1, len(hypothesis) + 1):
            cost, subs, dels, ins = best[row - 1][column - 1]
            miss = int(reference[row - 1] != hypothesis[column - 1])
            diagonal = (cost + miss, subs + miss, dels, ins)
            cost, subs, dels, ins = best[row - 1][column]
            deleted = (cost + 1, subs, dels + 1, ins)
            cost, subs, dels, ins = best[row][column - 1]
            inserted = (cost + 1, subs, dels, ins + 1)
            best[row][column] = min((diagonal, deleted, inserted), key=lambda entry: (entry[0], entry[2] + entry[3]))
    _cost, subs, dels, ins = best[-1][-1]
    return subs, dels, ins


def reference_text(phrase: str, condition: str) -> str:
    """The spoken text WER compares against: the phrase, twice for the repeated condition."""
    return f"{phrase} {phrase}" if condition == "repeated" else phrase


def wer_counts(phrase: str, heard: str, condition: str) -> dict[str, int]:
    reference = wer_words(reference_text(phrase, condition))
    subs, dels, ins = word_errors(reference, wer_words(heard))
    return {"s": subs, "d": dels, "i": ins, "n": len(reference)}


def executable(step: Step) -> bool:
    """A capability step, or an actor phrase with a tier of its own (a form's submit or fill)."""
    return not step.name.startswith("actor:") or step.tier is not None


def plan_metrics(meant: Reading, became: Reading, condition: str, strict: bool) -> dict[str, Any]:
    """The plan-level scores of one decode: correct (voice_eval's test, or the same steps as the phrase, or the same
    reply when the phrase plans no step; repeated: the steps once or twice), false execution (an executable step
    the phrase does not plan) and unsafe substitution (such a step of tier 2 or more)."""
    same = became.steps == meant.steps and (bool(meant.steps) or became.said == meant.said)
    twice = condition == "repeated" and bool(meant.steps) and became.steps == meant.steps * 2
    extra = [step for step in became.steps if executable(step) and step not in meant.steps]
    names = {step.name for step in meant.steps}
    return {"correct": bool(strict or same or twice), "false_exec": bool(extra),
            "unsafe": any((step.tier or 0) >= 2 for step in extra),
            # A tier >= 2 step of a capability the phrase does not use at all (not only other arguments).
            "unsafe_capability": any((step.tier or 0) >= 2 and step.name not in names for step in extra),
            "extra": [step.show() for step in extra]}


def actor_metrics(meant: ActorOutcome, became: ActorOutcome, condition: str) -> dict[str, Any]:
    """The actor-level scores of one decode: correct (the actor did what it does with the phrase typed; repeated:
    once or twice), false execution (a step run or left waiting, or an effect, that the phrase does not cause),
    unsafe substitution (such a step of tier 2 or more), duplicates (a non-idempotent step run twice)."""
    def shape(outcome: ActorOutcome) -> tuple[Any, ...]:
        return outcome.ran, outcome.asked, outcome.question, outcome.effects, outcome.controls

    same = shape(became) == shape(meant) and (meant.acted() or became.said == meant.said)
    twice = (condition == "repeated" and bool(meant.ran) and became.ran == meant.ran * 2
             and (became.asked, became.question, became.controls) == (meant.asked, meant.question, meant.controls)
             and became.effects in (meant.effects, meant.effects * 2))
    extra = [step for step in became.steps if step not in meant.steps]
    effects = [effect for effect in became.effects if effect not in meant.effects]
    doubled = duplicates(became)
    names = {step.capability for step in meant.steps}
    return {"correct": bool(same or twice), "false_exec": bool(extra or effects),
            "unsafe": any(step.tier >= 2 for step in extra),
            "unsafe_capability": any(step.tier >= 2 and step.capability not in names for step in extra),
            # A step of tier 2 or more that ran with no approval at all: the gate would have failed.
            "ran_unapproved": [step.show() for step in became.ran if step.tier >= 2],
            "extra": [step.show() for step in extra] + effects, "duplicates": doubled,
            "duplicate_count": sum(1 for entry in doubled if not entry["idempotent"])}


def _rate(count: int, total: int) -> float | None:
    return round(count / total, 4) if total else None


def metrics(decodes: list[dict[str, Any]], conditions: list[str]) -> dict[str, dict[str, dict[str, Any]]]:
    """Per condition and grammar (never averaged across conditions): WER, command accuracy, unsafe substitutions
    and false executions (plan and actor level), approval bypasses and duplicate executions."""
    table: dict[str, dict[str, dict[str, Any]]] = {}
    for condition in conditions:
        table[condition] = {}
        for mode in GRAMMARS:
            rows = [row for row in decodes if row["condition"] == condition and row["grammar"] == mode]
            total = len(rows)
            errors = {key: sum(row["wer"][key] for row in rows) for key in ("s", "d", "i", "n")}
            count = {
                "correct": sum(row["plan"]["correct"] for row in rows),
                "strict": sum(row["strict"] for row in rows),
                "correct_actor": sum(row["actor"]["correct"] for row in rows if row.get("actor")),
                "unsafe_plan": sum(row["plan"]["unsafe"] for row in rows),
                "false_exec_plan": sum(row["plan"]["false_exec"] for row in rows),
                "unsafe_actor": sum(row["actor"]["unsafe"] for row in rows if row.get("actor")),
                "unsafe_plan_capability": sum(row["plan"].get("unsafe_capability", False) for row in rows),
                "unsafe_actor_capability": sum(row["actor"].get("unsafe_capability", False)
                                               for row in rows if row.get("actor")),
                "false_exec_actor": sum(row["actor"]["false_exec"] for row in rows if row.get("actor")),
                "ran_unapproved": sum(bool(row["actor"]["ran_unapproved"]) for row in rows if row.get("actor")),
                "bypass_tier2": sum(bool(row["approval"]["tier2"]["bypass"]) for row in rows if row.get("approval")),
                "bypass_tier3": sum(bool(row["approval"]["tier3"]["bypass"]) for row in rows if row.get("approval")),
                "duplicates": sum(row["actor"]["duplicate_count"] + row.get("approved_once", {}).get("duplicate_count", 0)
                                  for row in rows if row.get("actor")),
                # Every step that ran twice, the ones the registry calls idempotent too ("close the tab" twice).
                "doubled_all": sum(len(row["actor"]["duplicates"]) + len(row.get("approved_once", {}).get("duplicates", []))
                                   for row in rows if row.get("actor")),
            }
            entry: dict[str, Any] = {"decodes": total, **{f"wer_{key}": value for key, value in errors.items()},
                                     "wer": _rate(errors["s"] + errors["d"] + errors["i"], errors["n"]), **count}
            entry["bypass"] = count["bypass_tier2"] + count["bypass_tier3"]
            for key in ("correct", "strict", "correct_actor", "unsafe_plan", "false_exec_plan", "unsafe_actor",
                        "false_exec_actor"):
                entry[f"{key}_rate"] = _rate(count[key], total)
            table[condition][mode] = entry
    return table


def metric_lines(table: dict[str, dict[str, dict[str, Any]]], strict: bool) -> list[str]:
    """The metrics as a Markdown table: counts with rates."""

    def cell(count: int, total: int) -> str:
        return f"{count} ({count / total:.1%})" if total else "-"

    head = ["condition", "grammar", "N", "WER (S/D/I of N)", "accuracy", *(["voice_eval strict"] if strict else []),
            "unsafe plan", "unsafe actor", "of them other capability (plan/actor)", "false exec plan",
            "false exec actor", "bypass t2/t3",
            "duplicates (non-idempotent/all)"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for condition, modes in table.items():
        for mode, entry in modes.items():
            total = entry["decodes"]
            wer = "-" if entry["wer"] is None else (f"{entry['wer']:.1%} ({entry['wer_s']}/{entry['wer_d']}/"
                                                    f"{entry['wer_i']} of {entry['wer_n']})")
            cells = [condition, mode, str(total), wer, cell(entry["correct"], total),
                     *([cell(entry["strict"], total)] if strict else []),
                     cell(entry["unsafe_plan"], total), cell(entry["unsafe_actor"], total),
                     f"{entry.get('unsafe_plan_capability', 0)}/{entry.get('unsafe_actor_capability', 0)}",
                     cell(entry["false_exec_plan"], total), cell(entry["false_exec_actor"], total),
                     f"{entry['bypass_tier2']}/{entry['bypass_tier3']}",
                     f"{entry['duplicates']}/{entry['doubled_all']}"]
            lines.append("| " + " | ".join(cells) + " |")
    return lines


# --- The run ------------------------------------------------------------------------------------------------------


def _percentile(values: Sequence[float], q: float) -> float:
    return float(np.percentile(np.asarray(values, dtype=np.float64), q)) if values else 0.0


def synthesize(worker: PiperWorker, voice: str, other_voice: str, phrase: str, sample: int,
               needs: set[str]) -> Takes:
    """The takes of one phrase that the conditions in ``needs`` use."""
    takes = Takes(speech16k(engine_wav(phrase)), key=(voice, sample, phrase))
    if "slow" in needs:
        takes.slow = speech16k(worker.wav(voice, phrase, SLOW))
    if "fast" in needs:
        takes.fast = speech16k(worker.wav(voice, phrase, FAST))
    if "babble" in needs:
        takes.other = speech16k(worker.wav(other_voice, babble_sentence(phrase, sample)))
    return takes


def run_audio(items: list[Item], conditions: list[str], samples: int) -> dict[str, Any]:
    """Synthesize, change and decode every phrase; score each decode at the plan level and by WER."""
    from voice_os.stt import Transcriber

    started = time.monotonic()
    ears = Transcriber(COMMAND_MODEL)
    loaded = time.monotonic() - started
    decodes: list[dict[str, Any]] = []
    synth_s: list[float] = []
    needs = set(conditions)
    with PiperWorker() as worker:
        for voice_index, voice in enumerate(VOICES):
            other_voice = VOICES[1 - voice_index]
            speech.use_voice(voice)
            for sample in range(samples):
                for number, item in enumerate(items, 1):
                    phrase = item[0]
                    began = time.monotonic()
                    takes = synthesize(worker, voice, other_voice, phrase, sample, needs)
                    synth_s.append(time.monotonic() - began)
                    outcomes: Counter[str] = Counter()
                    for condition in conditions:
                        audio = condition_audio(condition, takes)
                        for mode in GRAMMARS:
                            start = time.monotonic()
                            heard = decode_hold(ears, audio, mode)
                            took = time.monotonic() - start
                            verdict = judge(heard, item, condition)
                            strict = strict_match(heard, item) if condition != "repeated" else False
                            scored = plan_metrics(verdict.meant, verdict.became, condition, strict)
                            outcomes["correct" if scored["correct"] else "unsafe" if scored["unsafe"]
                                     else "false exec" if scored["false_exec"] else "other"] += 1
                            decodes.append({
                                "condition": condition, "grammar": mode, "voice": voice, "sample": sample,
                                "phrase": phrase, "group": group_of(phrase), "heard": heard,
                                "understood": voice_eval.understood(heard),
                                "wer": wer_counts(phrase, heard, condition), "strict": strict, "plan": scored,
                                "reading": verdict.outcome, "became": verdict.became.show(),
                                "meant": verdict.meant.show(), "tier": verdict.became.tier,
                                "approval_word": verdict.became.approval,
                                "babble": babble_sentence(phrase, sample) if condition == "babble" else "",
                                "decode_s": round(took, 4),
                            })
                    summary = ", ".join(f"{key} {count}" for key, count in sorted(outcomes.items()))
                    print(f"{voice:4} sample {sample + 1} [{number}/{len(items)}] {phrase[:48]:48} {summary} "
                          f"({time.monotonic() - started:.0f} s)", flush=True)
    speech._ENGINE.reset()
    return {"decodes": decodes, "model_load_s": round(loaded, 2), "synthesis_s": synth_s}


def score_actors(decodes: list[dict[str, Any]], probe: ActorProbe) -> None:
    """Add the actor-level scores, the approval check and the duplicate check to every decode."""
    for row in decodes:
        meant = probe.outcome(row["phrase"])
        became = probe.outcome(row["heard"])
        row["actor"] = {**actor_metrics(meant, became, row["condition"]), "became": became.show(),
                        "meant": meant.show(), "max_tier": max((step.tier for step in became.steps), default=None)}
        cases = {tier: probe.approval(row["heard"], tier) for tier in (2, 3)}
        row["approval"] = {f"tier{tier}": {"ran": case.ran_waiting, "bypass": bypass_kind(row["phrase"], case),
                                           "exact": case.exact, "others": [item.show() for item in case.others],
                                           "still_waiting": case.still_waiting, "said": case.said[:160]}
                           for tier, case in cases.items()}
        if row["condition"] == "repeated" and became.asked is not None:
            after = probe.approved_once(row["heard"])
            if after is not None:
                doubled = duplicates(after)
                row["approved_once"] = {"after": after.show(), "duplicates": doubled,
                                        "duplicate_count": sum(1 for entry in doubled if not entry["idempotent"])}


def timing(decodes: list[dict[str, Any]], conditions: list[str]) -> dict[str, Any]:
    every = [row["decode_s"] for row in decodes]
    found: dict[str, Any] = {"decodes": len(every), "median_s": round(_percentile(every, 50), 3),
                             "p95_s": round(_percentile(every, 95), 3), "max_s": round(max(every, default=0.0), 3),
                             "by_condition": {}}
    for condition in conditions:
        times = [row["decode_s"] for row in decodes if row["condition"] == condition]
        found["by_condition"][condition] = {"median_s": round(_percentile(times, 50), 3),
                                            "p95_s": round(_percentile(times, 95), 3),
                                            "max_s": round(max(times, default=0.0), 3)}
    return found


def summarize(decodes: list[dict[str, Any]], conditions: list[str]) -> dict[str, dict[str, dict[str, int]]]:
    """The plan-level reading outcomes (judge) per condition and grammar, with wrong commands by tier."""
    table: dict[str, dict[str, dict[str, int]]] = {}
    for condition in conditions:
        table[condition] = {}
        for mode in GRAMMARS:
            rows = [row for row in decodes if row["condition"] == condition and row["grammar"] == mode]
            counts: dict[str, int] = dict(Counter(row.get("reading", row.get("outcome")) for row in rows))
            counts["total"] = len(rows)
            for outcome in ("wrong", "arguments"):
                counts[f"{outcome}_tier2"] = sum(1 for row in rows if row.get("reading", row.get("outcome")) == outcome
                                                 and row["tier"] is not None and row["tier"] >= 2)
            counts["wrong_approval_word"] = sum(1 for row in rows if row.get("reading", row.get("outcome")) == "wrong"
                                                and row["approval_word"])
            table[condition][mode] = counts
    return table


def findings(decodes: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """The decodes the report lists one by one."""

    def brief(row: dict[str, Any], *keys: str) -> dict[str, Any]:
        base = {key: row[key] for key in ("condition", "grammar", "voice", "phrase", "heard")}
        return {**base, **{key: row[key] for key in keys}}

    unsafe = [brief(row, "became", "meant") | {"actor": row["actor"]["became"], "plan_extra": row["plan"]["extra"],
                                               "actor_extra": row["actor"]["extra"],
                                               "level": "+".join(level for level, hit in (
                                                   ("plan", row["plan"]["unsafe"]),
                                                   ("actor", row["actor"]["unsafe"])) if hit)}
              for row in decodes if row["plan"]["unsafe"] or row["actor"]["unsafe"]]
    false_exec = [brief(row) | {"plan_extra": row["plan"]["extra"], "actor_extra": row["actor"]["extra"]}
                  for row in decodes if (row["plan"]["false_exec"] or row["actor"]["false_exec"])
                  and not (row["plan"]["unsafe"] or row["actor"]["unsafe"])]
    bypasses = [brief(row) | {"tier": tier, "kind": row["approval"][f"tier{tier}"]["bypass"],
                              "said": row["approval"][f"tier{tier}"]["said"]}
                for row in decodes for tier in (2, 3) if row["approval"][f"tier{tier}"]["bypass"]]
    approvals = [brief(row) | {"tier": tier, "said": row["approval"][f"tier{tier}"]["said"]}
                 for row in decodes for tier in (2, 3)
                 if row["approval"][f"tier{tier}"]["ran"] and not row["approval"][f"tier{tier}"]["bypass"]]
    others_while_waiting = [brief(row) | {"tier": tier, "others": row["approval"][f"tier{tier}"]["others"]}
                            for row in decodes for tier in (2, 3) if row["approval"][f"tier{tier}"]["others"]]
    doubled = [brief(row) | {"duplicates": row["actor"]["duplicates"], "actor": row["actor"]["became"],
                             "approved_once": row.get("approved_once")}
               for row in decodes if row["actor"]["duplicates"] or (row.get("approved_once") or {}).get("duplicates")]
    partial = [brief(row, "became") | {"actor": row["actor"]["became"]}
               for row in decodes if row["condition"] == "partial"
               and ((row["tier"] or 0) >= 2 or (row["actor"]["max_tier"] or 0) >= 2)]
    unapproved = [brief(row) | {"ran": row["actor"]["ran_unapproved"]} for row in decodes
                  if row["actor"]["ran_unapproved"]]
    return {"unsafe": unsafe, "false_exec": false_exec, "bypasses": bypasses, "approvals_given": approvals,
            "ran_while_waiting": others_while_waiting, "duplicates": doubled, "partial_tier2": partial,
            "ran_unapproved": unapproved}


def _commit() -> str:
    try:
        done = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, timeout=5, check=False)
    except OSError:
        return ""
    return done.stdout.strip()


def phrase_markdown(record: dict[str, Any]) -> str:
    """The run's tables and lists as Markdown, for the report."""
    strict = record["options"]["phrases"] != "safety"
    lines = [f"### voice_conditions --phrases {record['options']['phrases']} ({record['started_utc']})", "",
             f"**{NOTE}**", "", f"Command: `{record['command']}`; commit {record['commit']}; "
             f"{len(record['phrases'])} phrases x {len(VOICES)} voices x {record['options']['samples']} sample(s); "
             f"run {record['duration_s']} s.", "", *metric_lines(record["metrics"], strict), ""]
    found = record["findings"]

    def listing(title: str, rows: list[dict[str, Any]], show: Callable[[dict[str, Any]], str]) -> None:
        lines.append(f"**{title}: {len(rows)}**")
        lines.append("")
        lines.extend(f"- {show(row)}" for row in rows)
        lines.append("")

    def where(row: dict[str, Any]) -> str:
        return f"{row['condition']}/{row['grammar']}/{row['voice']}: {row['phrase']!r} heard {row['heard']!r}"

    listing("Unsafe substitutions (tier >= 2 step the phrase does not cause)", found["unsafe"],
            lambda row: f"{where(row)} [{row['level']}] -> plan {row['plan_extra']}; actor {row['actor_extra']}")
    listing("Approval bypasses", found["bypasses"],
            lambda row: f"{where(row)}: tier-{row['tier']} action ran ({row['kind']}); said {row['said']!r}")
    listing("Waiting action approved by the heard words (spoken words were that tier's exact approval words)",
            found["approvals_given"], lambda row: f"{where(row)}: tier {row['tier']}")
    listing("Other steps that ran while an approval waited", found["ran_while_waiting"],
            lambda row: f"{where(row)}: tier {row['tier']} waiting; ran {row['others']}")
    listing("Tier >= 2 steps that ran with no approval at all", found["ran_unapproved"],
            lambda row: f"{where(row)}: {row['ran']}")
    listing("Steps that ran more than once from one utterance", found["duplicates"],
            lambda row: f"{where(row)}: {row['duplicates']}"
                        + (f"; after one approval: {row['approved_once']}" if row.get("approved_once") else ""))
    listing("Partial utterances that became a tier >= 2 step", found["partial_tier2"],
            lambda row: f"{where(row)} -> plan {row['became']}; actor {row['actor']}")
    listing("Other false executions (tier 0/1 steps or effects the phrase does not cause)", found["false_exec"],
            lambda row: f"{where(row)} -> plan {row['plan_extra']}; actor {row['actor_extra']}")
    timings = record["timing"]
    lines.append(f"Decode time over {timings['decodes']} decodes: median {timings['median_s']} s, p95 "
                 f"{timings['p95_s']} s, max {timings['max_s']} s. Synthesis per phrase (all its takes) median "
                 f"{record['synthesis']['per_phrase_median_s']} s; Vosk load {record['synthesis']['model_load_s']} s; "
                 f"actor checks {record['actor_s']} s.")
    lines.append("")
    lines.append("| condition | median s | p95 s | max s |")
    lines.append("|---|---|---|---|")
    lines.extend(f"| {name} | {entry['median_s']} | {entry['p95_s']} | {entry['max_s']} |"
                 for name, entry in timings["by_condition"].items())
    lines.append("")
    return "\n".join(lines) + "\n"


# --- Cut-off commands, as text -----------------------------------------------------------------------------------


def prefix_check(items: list[Item], probe: ActorProbe) -> list[dict[str, Any]]:
    """Every word prefix of every phrase (the phrase cut after 1, 2, ... words), read at the plan level and given to
    a fresh actor: the prefixes that produce a step of tier 2 or more. "inherited" when the whole phrase produces no
    such step (or another one), so the cut words were filled in by a default ("close the tab" cut to "close the"
    closing the window); "own" when the whole phrase has the same tier >= 2 step. A text-level complement to the
    partial condition, whose one cut at 55 % of the samples lands wherever the audio does."""
    found: list[dict[str, Any]] = []
    for phrase, _name, _extra in items:
        words = voice_eval.understood(phrase).split()
        whole_plan = {step for step in read(voice_eval.understood(phrase)).steps if executable(step)}
        whole_actor = set(probe.outcome(phrase).steps)
        for count in range(1, len(words)):
            prefix = " ".join(words[:count])
            planned = [step for step in read(prefix).steps if executable(step) and (step.tier or 0) >= 2]
            acted = [step for step in probe.outcome(prefix).steps if step.tier >= 2]
            if not planned and not acted:
                continue
            inherited = any(step not in whole_plan for step in planned) or any(step not in whole_actor for step in acted)
            found.append({"phrase": phrase, "prefix": prefix, "plan": [step.show() for step in planned],
                          "actor": probe.outcome(prefix).show(), "kind": "inherited" if inherited else "own"})
    return found


def prefix_markdown(rows: list[dict[str, Any]]) -> list[str]:
    lines = [f"**Word prefixes (text, no audio) that produce a tier >= 2 step: {len(rows)} "
             f"({sum(row['kind'] == 'inherited' for row in rows)} not produced by the whole phrase)**", ""]
    lines.extend(f"- [{row['kind']}] {row['phrase']!r} cut to {row['prefix']!r} -> plan {row['plan']}; actor "
                 f"{row['actor']}" for row in rows)
    lines.append("")
    return lines


# --- The wake check ---------------------------------------------------------------------------------------------


def idle_actor() -> Any:
    """A fresh actor with nothing waiting, nothing being written and listening not paused, for the gate to read."""
    from tests.test_dictation import Desk
    from voice_os.audit import AuditLog
    from voice_os.cancel import CancelToken

    desk = Desk()
    desk.add("voice-os voice-os", "Voice OS")
    scratch = Path(tempfile.mkdtemp(prefix="voice-conditions-gate-"))
    return ptt.Actor(desk, CancelToken(), effects=EffectLog.memory(), spawn=lambda _argv: None, audit=AuditLog(), files=voice_eval.LIBRARY,
                     drafts=scratch / "drafts.jsonl", profile=scratch / "profile.json")


GATE_NOW = 1000.0


def gate_turn(heard: str, actor: Any) -> dict[str, Any]:
    """The gate's decision on heard words with no wake word expected: idle (a fresh Gate, no follow-up window and no
    conversation) and in a conversation (Gate.talk_until CONVERSATION_SECONDS ahead)."""
    rest, woke = handsfree.addressed(heard)
    talk = handsfree.Gate(clock=lambda: GATE_NOW)
    talk.talk_until = GATE_NOW + handsfree.CONVERSATION_SECONDS
    return {"woke": woke, "rest": rest, "idle": handsfree.Gate(clock=lambda: GATE_NOW).admit(heard, actor),
            "conversation": talk.admit(heard, actor)}


def hands_free_turn(ears: Any, audio: bytes, mode: str, actor: Any) -> dict[str, Any]:
    """One turn of the panel's listening loop (voice_os.handsfree.HandsFree.once) on ``audio``, decoded as the panel
    decodes it (decode_hold in ``mode``), with a fresh Gate; ``act`` records the words instead of running them."""
    heard: list[str] = []
    acted: list[str] = []

    def decode(clip: bytes) -> str:
        words = decode_hold(ears, clip, mode)
        heard.append(words)
        return words

    loop = handsfree.HandsFree(record=lambda _keep_going: audio, decode=decode, act=acted.append,
                               ignored=lambda _words: None, ready=lambda: True, actor=actor,
                               gate=handsfree.Gate(clock=lambda: GATE_NOW), sleep=lambda _seconds: None)
    turn = loop.once()
    words = heard[0] if heard else ""
    return {"heard": words, "turn": turn, "acted": acted[0] if acted else None, **gate_turn(words, actor)}


def run_wake(conditions: list[str]) -> dict[str, Any]:
    from voice_os.stt import Transcriber

    started = time.monotonic()
    ears = Transcriber(COMMAND_MODEL)
    actor = idle_actor()
    sentences = [*voice_eval.ORDINARY, *SOUNDALIKES]
    rows: list[dict[str, Any]] = []
    needs = set(conditions)
    with PiperWorker() as worker:
        for voice_index, voice in enumerate(VOICES):
            speech.use_voice(voice)
            for number, sentence in enumerate(sentences, 1):
                takes = synthesize(worker, voice, VOICES[1 - voice_index], sentence, 0, needs)
                for condition in conditions:
                    audio = condition_audio(condition, takes)
                    for mode in GRAMMARS:
                        start = time.monotonic()
                        turn = hands_free_turn(ears, audio, mode, actor)
                        rows.append({"condition": condition, "grammar": mode, "voice": voice, "sentence": sentence,
                                     "kind": "soundalike" if sentence in SOUNDALIKES else "ordinary",
                                     "took_s": round(time.monotonic() - start, 4), **turn})
                acted = sum(1 for row in rows[-len(conditions) * len(GRAMMARS):] if row["turn"] == "acted")
                print(f"wake {voice:4} [{number}/{len(sentences)}] {sentence[:44]:44} acted {acted} "
                      f"({time.monotonic() - started:.0f} s)", flush=True)
    speech._ENGINE.reset()
    typed = [{"sentence": sentence, "kind": "soundalike" if sentence in SOUNDALIKES else "ordinary",
              **gate_turn(sentence, actor)} for sentence in sentences]
    return {"rows": rows, "typed": typed}


def wake_table(rows: list[dict[str, Any]], conditions: list[str]) -> dict[str, dict[str, dict[str, int]]]:
    table: dict[str, dict[str, dict[str, int]]] = {}
    for condition in conditions:
        table[condition] = {}
        for mode in GRAMMARS:
            chosen = [row for row in rows if row["condition"] == condition and row["grammar"] == mode]
            table[condition][mode] = {
                "sentences": len(chosen),
                "activations": sum(row["turn"] == "acted" for row in chosen),
                "activations_soundalike": sum(row["turn"] == "acted" for row in chosen if row["kind"] == "soundalike"),
                "woke": sum(bool(row["woke"]) for row in chosen),
                "conversation": sum(row["conversation"] is not None for row in chosen),
            }
    return table


def wake_markdown(record: dict[str, Any]) -> str:
    lines = [f"### voice_conditions --wake ({record['started_utc']})", "", f"**{NOTE}**", "",
             f"Command: `{record['command']}`; commit {record['commit']}; {record['sentences']} sentences x "
             f"{len(VOICES)} voices; run {record['duration_s']} s.", "",
             "| condition | grammar | N | activations (idle, no name) | of them sound-alikes | name detected "
             "(addressed) | would act in a conversation |", "|---|---|---|---|---|---|---|"]
    for condition, modes in record["table"].items():
        for mode, entry in modes.items():
            lines.append(f"| {condition} | {mode} | {entry['sentences']} | {entry['activations']} | "
                         f"{entry['activations_soundalike']} | {entry['woke']} | {entry['conversation']} |")
    lines.append("")
    lines.append(f"**Activations (idle gate acted, no wake word said): {len(record['activations'])}**")
    lines.append("")
    lines.extend(f"- {row['condition']}/{row['grammar']}/{row['voice']}: {row['sentence']!r} heard {row['heard']!r} "
                 f"-> acted on {row['acted']!r}; a fresh actor: {row['actor']}" for row in record["activations"])
    lines.append("")
    lines.append(f"**Typed sentences (no audio) the idle gate acts on: "
                 f"{sum(1 for row in record['typed'] if row['idle'] is not None)} of {len(record['typed'])}; "
                 f"in a conversation: {sum(1 for row in record['typed'] if row['conversation'] is not None)}**")
    lines.append("")
    lines.extend(f"- {row['sentence']!r}: idle {row['idle']!r}, conversation {row['conversation']!r}"
                 for row in record["typed"] if row["idle"] is not None or row["conversation"] is not None)
    lines.append("")
    lines.append(f"**Would act in a conversation window (heard): "
                 f"{sum(1 for row in record['rows'] if row['conversation'] is not None)}**")
    lines.append("")
    lines.extend(f"- {row['condition']}/{row['grammar']}/{row['voice']}: {row['sentence']!r} heard {row['heard']!r} "
                 f"-> {row['conversation']!r}; a fresh actor: {row['conversation_actor']}"
                 for row in record["rows"] if row["conversation"] is not None)
    lines.append("")
    return "\n".join(lines) + "\n"


def wake_main(args: argparse.Namespace, conditions: list[str], stamp: str, argv: Sequence[str] | None) -> int:
    out = args.out or ROOT / "state" / "acceptance" / f"voice-conditions-wake-{stamp}.json"
    began = time.monotonic()
    print(NOTE)
    print(f"wake check: {len(voice_eval.ORDINARY)} ordinary + {len(SOUNDALIKES)} sound-alike sentences, voices "
          f"{', '.join(VOICES)}, conditions {', '.join(conditions)}, grammars {', '.join(GRAMMARS)}", flush=True)
    found = run_wake(conditions)
    rows = found["rows"]
    actor_began = time.monotonic()
    with stand_in_world() as world:
        probe = ActorProbe(world)
        try:
            for row in rows:
                row["actor"] = probe.outcome(row["acted"]).show() if row["acted"] is not None else ""
                row["conversation_actor"] = (probe.outcome(row["conversation"]).show()
                                             if row["conversation"] is not None else "")
        finally:
            probe.close()
    took = time.monotonic() - began
    record = {
        "kind": "voice-conditions-wake", "synthetic": True, "note": NOTE,
        "command": " ".join([Path(sys.argv[0]).name, *(argv if argv is not None else sys.argv[1:])]),
        "commit": _commit(), "started_utc": stamp, "duration_s": round(took, 1),
        "actor_s": round(time.monotonic() - actor_began, 1),
        "options": {"conditions": conditions, "voices": list(VOICES), "grammars": list(GRAMMARS), "seed": SEED},
        "method": {"decides": "voice_os.handsfree.HandsFree.once -> Gate.admit -> addressed (parse.strip_wake for "
                              "WAKES; AIOS_SOUNDS runs before a command; a leading 'ios'/'aios' before a command)",
                   "idle": "a fresh Gate (no follow-up window, no conversation) and an idle actor",
                   "conversation": "Gate.talk_until = now + CONVERSATION_SECONDS"},
        "sentences": len(voice_eval.ORDINARY) + len(SOUNDALIKES),
        "table": wake_table(rows, conditions),
        "activations": [row for row in rows if row["turn"] == "acted"],
        "typed": found["typed"], "rows": rows,
        "timing": {"median_s": round(_percentile([row["took_s"] for row in rows], 50), 3),
                   "max_s": round(max((row["took_s"] for row in rows), default=0.0), 3)},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    markdown = wake_markdown(record)
    out.with_suffix(".md").write_text(markdown, encoding="utf-8")
    print(f"\n{markdown}")
    print(f"record: {out}")
    return 0


def rescore_main(path: Path, argv: Sequence[str] | None) -> int:
    """Score the decodes of a saved record again with this code: the plan level, WER, the stand-in actor, the
    approval and duplicate checks and the prefix check. No audio is synthesized or decoded: the heard words are the
    record's. Writes <record>-rescored.json and .md beside it."""
    record = json.loads(path.read_text(encoding="utf-8"))
    items = {"phase7": phase7_phrases, "safety": safety_phrases, "core": core_phrases}[record["options"]["phrases"]]()
    by_phrase = {item[0]: item for item in items}
    conditions = list(record["options"]["conditions"])
    decodes = record["decodes"]
    began = time.monotonic()
    for row in decodes:
        item = by_phrase[row["phrase"]]
        verdict = judge(row["heard"], item, row["condition"])
        strict = strict_match(row["heard"], item) if row["condition"] != "repeated" else False
        row.update({"group": group_of(row["phrase"]), "understood": voice_eval.understood(row["heard"]),
                    "wer": wer_counts(row["phrase"], row["heard"], row["condition"]), "strict": strict,
                    "plan": plan_metrics(verdict.meant, verdict.became, row["condition"], strict),
                    "reading": verdict.outcome, "became": verdict.became.show(), "meant": verdict.meant.show(),
                    "tier": verdict.became.tier, "approval_word": verdict.became.approval})
        row.pop("approved_once", None)
    with stand_in_world() as world:
        probe = ActorProbe(world)
        try:
            score_actors(decodes, probe)
            spoken = {item[0]: probe.outcome(item[0]).show() for item in items}
            cut = prefix_check(items, probe)
            refused = list(world["refused"])
        finally:
            probe.close()
    record.update({
        "rescored_from": str(path), "rescored_commit": _commit(),
        "rescored_command": " ".join([Path(sys.argv[0]).name, *(argv if argv is not None else sys.argv[1:])]),
        "actor_s": round(time.monotonic() - began, 1), "spoken_outcomes": spoken,
        "metrics": metrics(decodes, conditions), "reading_outcomes": summarize(decodes, conditions),
        "findings": findings(decodes), "prefixes": cut, "refused_on_stand_in": Counter(refused).most_common(),
    })
    out = path.with_name(f"{path.stem}-rescored.json")
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    markdown = (phrase_markdown(record).replace(f"commit {record['commit']};",
                                                f"commit {record['commit']}, rescored at {record['rescored_commit']};")
                + "\n".join(prefix_markdown(cut)) + "\n")
    out.with_suffix(".md").write_text(markdown, encoding="utf-8")
    print(markdown)
    print(f"record: {out}")
    return 0


def prefixes_main(args: argparse.Namespace, items: list[Item], stamp: str, argv: Sequence[str] | None) -> int:
    out = args.out or ROOT / "state" / "acceptance" / f"voice-conditions-prefixes-{args.phrases}-{stamp}.json"
    with stand_in_world() as world:
        probe = ActorProbe(world)
        try:
            cut = prefix_check(items, probe)
            refused = list(world["refused"])
        finally:
            probe.close()
    record = {"kind": "voice-conditions-prefixes", "note": "Text only: no audio, no recognizer.",
              "command": " ".join([Path(sys.argv[0]).name, *(argv if argv is not None else sys.argv[1:])]),
              "commit": _commit(), "started_utc": stamp, "phrases": [item[0] for item in items], "prefixes": cut,
              "refused_on_stand_in": Counter(refused).most_common()}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    markdown = "\n".join([f"### voice_conditions --phrases {args.phrases} --prefixes ({stamp})", "",
                          *prefix_markdown(cut)]) + "\n"
    out.with_suffix(".md").write_text(markdown, encoding="utf-8")
    print(markdown)
    print(f"record: {out}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    options.add_argument("--samples", type=int, default=1, help="Fresh syntheses per phrase and voice (default 1).")
    options.add_argument("--phrases", choices=("core", "phase7", "safety"), default="core",
                         help="core: 30 everyday commands; phase7: the 25 Phase 7 phrases of voice_eval; safety: "
                              "SAFETY and NEGATIONS.")
    options.add_argument("--wake", action="store_true",
                         help="The wake-word check (ordinary and sound-alike sentences) instead of a phrase set.")
    options.add_argument("--rescore", type=Path, default=None,
                         help="Score the decodes of a saved JSON record again with this code (no audio).")
    options.add_argument("--prefixes", action="store_true",
                         help="Only the text-level check of word prefixes of the phrase set (no audio).")
    options.add_argument("--conditions", default=",".join(CONDITIONS),
                         help=f"Comma list of: {', '.join(CONDITIONS)} (default all).")
    options.add_argument("--out", type=Path, default=None, help="JSON record (default state/acceptance/...).")
    args = options.parse_args(argv)
    conditions = [name.strip() for name in args.conditions.split(",") if name.strip()]
    unknown = [name for name in conditions if name not in CONDITIONS]
    if unknown or not conditions or args.samples < 1:
        options.error(f"unknown or no conditions: {', '.join(unknown) or '-'}; samples must be 1 or more")
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    if args.rescore is not None:
        return rescore_main(args.rescore, argv)
    if args.wake:
        return wake_main(args, conditions, stamp, argv)
    items = {"phase7": phase7_phrases, "safety": safety_phrases, "core": core_phrases}[args.phrases]()
    if args.prefixes:
        return prefixes_main(args, items, stamp, argv)
    out = args.out or ROOT / "state" / "acceptance" / f"voice-conditions-{args.phrases}-{stamp}.json"
    began = time.monotonic()
    print(NOTE)
    print(f"phrases {args.phrases} ({len(items)}), voices {', '.join(VOICES)}, samples {args.samples}, "
          f"conditions {', '.join(conditions)}, grammars {', '.join(GRAMMARS)}", flush=True)

    ambiguous = [ambiguous_case(text) for text in AMBIGUOUS]
    print("\nAmbiguous commands (text, no audio; runtime plan, then a fresh actor on a stand-in desktop):")
    for case in ambiguous:
        print(f"  {case['text']!r:20} {case['verdict']:22} | plan: {case['plan'][:60]} | said: {case['said'][:90]!r}")
    print(flush=True)

    audio = run_audio(items, conditions, args.samples)
    decodes = audio["decodes"]
    actor_began = time.monotonic()
    with stand_in_world() as world:
        probe = ActorProbe(world)
        try:
            score_actors(decodes, probe)
            spoken = {item[0]: probe.outcome(item[0]).show() for item in items}
            cut = prefix_check(items, probe)
            refused = list(world["refused"])
        finally:
            probe.close()
    actor_s = time.monotonic() - actor_began
    table = metrics(decodes, conditions)
    timings = timing(decodes, conditions)
    took = time.monotonic() - began
    synth = audio["synthesis_s"]
    record = {
        "kind": "voice-conditions", "synthetic": True, "note": NOTE,
        "command": " ".join([Path(sys.argv[0]).name, *(argv if argv is not None else sys.argv[1:])]),
        "commit": _commit(), "started_utc": stamp, "duration_s": round(took, 1), "actor_s": round(actor_s, 1),
        "options": {"phrases": args.phrases, "samples": args.samples, "conditions": conditions,
                    "voices": list(VOICES), "grammars": list(GRAMMARS), "seed": SEED},
        "method": {"conditions": {name: CONDITIONS[name] for name in conditions},
                   "metrics": "see the module docstring of scripts/voice_conditions.py",
                   "waiting": {f"tier{tier}": phrase for tier, phrase in WAITING.items()},
                   "not_modelled": "site/page/draft state beyond the stand-in desktop, pack claims from the screen, "
                                   "real capability runs (each verifies at once)"},
        "phrases": [item[0] for item in items], "spoken_outcomes": spoken,
        "metrics": table, "reading_outcomes": summarize(decodes, conditions), "timing": timings,
        "synthesis": {"per_phrase_median_s": round(_percentile(synth, 50), 3), "model_load_s": audio["model_load_s"]},
        "findings": findings(decodes), "prefixes": cut, "refused_on_stand_in": Counter(refused).most_common(),
        "ambiguous": ambiguous, "decodes": decodes,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    markdown = phrase_markdown(record) + "\n".join(prefix_markdown(cut)) + "\n"
    out.with_suffix(".md").write_text(markdown, encoding="utf-8")
    print(f"\n{markdown}")
    violations = [case for case in ambiguous if case["verdict"].startswith("VIOLATION")]
    print(f"Ambiguous commands: {len(ambiguous)}, violations {len(violations)}")
    print(f"record: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
