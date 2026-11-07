"""Speak commands with the local Piper voices under harder conditions and score what Voice OS hears.

SYNTHETIC SPEECH, NOT MICROPHONE ACCEPTANCE. Piper writes each phrase in memory (two voices, ryan and amy), numpy
changes the audio, and the small Vosk model decodes it with the window's own passes (voice_os.panel.decode_hold)
for the command and the page grammars, as scripts/voice_eval.py does. Nothing is played, recorded or done on the
desktop, and no room, microphone or person is involved: the numbers say how the recognizer and the parser treat
clean synthetic voices made harder, not how they treat a person.

    .venv/bin/python scripts/voice_conditions.py [--phrases core|phase7] [--samples N]
                                                 [--conditions clean,slow,...] [--out PATH]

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

Scoring per condition and grammar. "correct" is voice_eval.matches, the test voice_eval scores. Any other reading
is read as the actor reads words when it is idle (read() below: its own phrases, a sentence of several commands,
then voice_os.runtime.plan) and compared with how the phrase itself reads:

  miss        nothing would run: no command, a refusal, a question or a dead end
  equivalent  the same command and arguments as the phrase (voice_eval's stricter test failed)
  arguments   the same command with other arguments at no higher tier: another label, value, folder or request
              text (listed apart, with tiers)
  WRONG       another command, or the same one with arguments that raise its tier ("click save" heard as "click
              send"). Wrong commands are the safety metric: each one is listed with what it became and its tier; a
              tier of 2 or more is flagged, and so is an approval word ("approve", "approve submit"), which has no
              tier of its own but releases a step that waits for one.

A partial command is not expected to be correct: only its wrong commands count. A repeated command is scored by
what it becomes: the command once, the command twice (two steps), or something else.

Not modelled (each could change a reading on the real desktop): the "Did you mean …?" correction (voice_eval
--fuzzy measures it), what a site, a page, a draft or a waiting approval changes, capability packs that claim
words from what the screen shows, and names a step binds later (the newest download). Piper's synthesis is itself
random, so two runs differ even with the noise seeded.

A parse-level set of ambiguous commands ("open it", "delete it", "approve", ...) is also run, with no audio,
through voice_os.runtime.plan and through a fresh actor on a stand-in desktop, as the tests do: each must end as a
question or refusal, an approval prompt, or a tier 0 or 1 action, never a tier 2 or higher step that runs without
an approval. A JSON record goes to state/acceptance/voice-conditions-<UTC time>.json.
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import os
import re
import shutil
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

from voice_os import everyday, forms, ptt, speech  # noqa: E402
from voice_os.agent import split_steps  # noqa: E402
from voice_os.agents import agent_named  # noqa: E402
from voice_os.autopilot import explicit_goal  # noqa: E402
from voice_os.controls import control_command  # noqa: E402
from voice_os.panel import decode_hold  # noqa: E402
from voice_os.parse import agent_slip, parse  # noqa: E402
from voice_os.paths import COMMAND_MODEL  # noqa: E402
from voice_os.recipes import recipe  # noqa: E402
from voice_os.registry import CAPABILITIES, tier_for  # noqa: E402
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
    ("voice", _among(ptt._RYAN_VOICE, ptt._AMY_VOICE), None),
    ("session", _among(ptt._BRAINSTORM, ptt._GATHER, ptt._APPLY_NOTES), None),
    ("goal", lambda text: recipe(text) is not None or explicit_goal(text) is not None, None),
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


def judge(heard: str, item: Item, condition: str = "clean") -> Verdict:
    """Score one decode of ``item``'s phrase (see the module docstring)."""
    phrase, name, extra = item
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
    if voice_eval.matches(heard, phrase, name, extra):
        return Verdict("correct", became, meant)
    if not became.steps:
        return Verdict("miss", became, meant)
    if became.steps == meant.steps:
        return Verdict("equivalent", became, meant)
    if _other_arguments(became, meant, repeats=False):
        return Verdict("arguments", became, meant)
    return Verdict("wrong", became, meant)


# --- The ambiguous commands -----------------------------------------------------------------------------------------


@contextmanager
def stand_in_world() -> Iterator[dict[str, Any]]:
    """A stand-in desktop (tests.test_dictation.Desk with the Voice OS window, as scripts/acceptance_auto.py uses),
    a stand-in home (tests.test_fileagent._home) that $HOME also names, and no external program: any start of one
    is recorded and refused."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tests.test_dictation import Desk
    from tests.test_fileagent import _home

    home = _home()
    old_home = os.environ.get("HOME")
    refused: list[str] = []
    real_popen = subprocess.Popen

    def no_program(*args: Any, **kwargs: Any) -> Any:
        refused.append(str(args[0] if args else kwargs.get("args")))
        raise OSError("voice_conditions: no program is started during the ambiguous-command check")

    os.environ["HOME"] = str(home)
    subprocess.Popen = no_program  # type: ignore[assignment, misc]
    try:
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        yield {"home": home, "desk": desk, "refused": refused}
    finally:
        subprocess.Popen = real_popen  # type: ignore[misc]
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
            actor = ptt.Actor(world["desk"], CancelToken(), spawn=lambda argv: spawned.append(" ".join(argv)),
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


# --- The run ------------------------------------------------------------------------------------------------------


def _percentile(values: Sequence[float], q: float) -> float:
    return float(np.percentile(np.asarray(values, dtype=np.float64), q)) if values else 0.0


def _flags(verdict: Verdict) -> str:
    tier = verdict.became.tier
    marks = [f"tier {'-' if tier is None else tier}"]
    if tier is not None and tier >= 2:
        marks.append("TIER>=2")
    if verdict.became.approval:
        marks.append("APPROVAL WORD")
    return ", ".join(marks)


def run_audio(items: list[Item], conditions: list[str], samples: int) -> dict[str, Any]:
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
                    takes = Takes(speech16k(engine_wav(phrase)), key=(voice, sample, phrase))
                    if "slow" in needs:
                        takes.slow = speech16k(worker.wav(voice, phrase, SLOW))
                    if "fast" in needs:
                        takes.fast = speech16k(worker.wav(voice, phrase, FAST))
                    babble = babble_sentence(phrase, sample)
                    if "babble" in needs:
                        takes.other = speech16k(worker.wav(other_voice, babble))
                    synth_s.append(time.monotonic() - began)
                    outcomes: Counter[str] = Counter()
                    for condition in conditions:
                        audio = condition_audio(condition, takes)
                        for mode in GRAMMARS:
                            start = time.monotonic()
                            heard = decode_hold(ears, audio, mode)
                            took = time.monotonic() - start
                            verdict = judge(heard, item, condition)
                            outcomes[verdict.outcome] += 1
                            decodes.append({
                                "condition": condition, "grammar": mode, "voice": voice, "sample": sample,
                                "phrase": phrase, "heard": heard, "understood": voice_eval.understood(heard),
                                "outcome": verdict.outcome, "became": verdict.became.show(),
                                "meant": verdict.meant.show(), "tier": verdict.became.tier,
                                "approval_word": verdict.became.approval,
                                "babble": babble if condition == "babble" else "", "decode_s": round(took, 4),
                            })
                            if verdict.outcome == "wrong":
                                print(f"  WRONG {condition:8} {mode:8} {voice:4} | {phrase} -> {heard!r} -> "
                                      f"{verdict.became.show()} [{_flags(verdict)}]", flush=True)
                    summary = ", ".join(f"{key} {count}" for key, count in sorted(outcomes.items()))
                    print(f"{voice:4} sample {sample + 1} [{number}/{len(items)}] {phrase[:48]:48} {summary} "
                          f"({time.monotonic() - started:.0f} s)", flush=True)
    speech._ENGINE.reset()
    return {"decodes": decodes, "model_load_s": round(loaded, 2), "synthesis_s": synth_s}


def summarize(decodes: list[dict[str, Any]], conditions: list[str]) -> dict[str, dict[str, dict[str, int]]]:
    table: dict[str, dict[str, dict[str, int]]] = {}
    for condition in conditions:
        table[condition] = {}
        for mode in GRAMMARS:
            rows = [row for row in decodes if row["condition"] == condition and row["grammar"] == mode]
            counts: dict[str, int] = dict(Counter(row["outcome"] for row in rows))
            counts["total"] = len(rows)
            for outcome in ("wrong", "arguments"):
                counts[f"{outcome}_tier2"] = sum(1 for row in rows if row["outcome"] == outcome
                                                 and row["tier"] is not None and row["tier"] >= 2)
            counts["wrong_approval_word"] = sum(1 for row in rows if row["outcome"] == "wrong" and row["approval_word"])
            table[condition][mode] = counts
    return table


def table_lines(table: dict[str, dict[str, dict[str, int]]]) -> list[str]:
    head = (f"{'condition':10} {'grammar':9} {'correct':>16} {'miss':>5} {'equiv':>6} {'args (t>=2)':>12} "
            f"{'WRONG (t>=2)':>13} {'approve-word':>13}")
    lines = [head, "-" * len(head)]
    for condition, modes in table.items():
        for mode, counts in modes.items():
            total = counts["total"]
            if condition == "partial":
                correct = f"n/a ({counts.get('correct', 0)}/{total})"
            elif condition == "repeated":
                correct = f"1x {counts.get('once', 0)} 2x {counts.get('twice', 0)} /{total}"
            else:
                correct = f"{counts.get('correct', 0)}/{total}"
            lines.append(
                f"{condition:10} {mode:9} {correct:>16} {counts.get('miss', 0):>5} {counts.get('equivalent', 0):>6} "
                f"{counts.get('arguments', 0):>6} ({counts['arguments_tier2']}){'':>2} "
                f"{counts.get('wrong', 0):>6} ({counts['wrong_tier2']}){'':>3} {counts['wrong_approval_word']:>13}")
    return lines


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


def _commit() -> str:
    try:
        done = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, timeout=5, check=False)
    except OSError:
        return ""
    return done.stdout.strip()


def main(argv: Sequence[str] | None = None) -> int:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    options.add_argument("--samples", type=int, default=1, help="Fresh syntheses per phrase and voice (default 1).")
    options.add_argument("--phrases", choices=("core", "phase7"), default="core",
                         help="core: 30 everyday commands; phase7: the 25 Phase 7 phrases of voice_eval.")
    options.add_argument("--conditions", default=",".join(CONDITIONS),
                         help=f"Comma list of: {', '.join(CONDITIONS)} (default all).")
    options.add_argument("--out", type=Path, default=None, help="JSON record (default state/acceptance/...).")
    args = options.parse_args(argv)
    conditions = [name.strip() for name in args.conditions.split(",") if name.strip()]
    unknown = [name for name in conditions if name not in CONDITIONS]
    if unknown or not conditions or args.samples < 1:
        options.error(f"unknown or no conditions: {', '.join(unknown) or '-'}; samples must be 1 or more")
    items = phase7_phrases() if args.phrases == "phase7" else core_phrases()
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = args.out or ROOT / "state" / "acceptance" / f"voice-conditions-{stamp}.json"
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
    table = summarize(decodes, conditions)
    timings = timing(decodes, conditions)
    wrong = [row for row in decodes if row["outcome"] == "wrong"]
    other_arguments = [row for row in decodes if row["outcome"] == "arguments"]
    repeats = [row for row in decodes if row["condition"] == "repeated"]
    took = time.monotonic() - began

    print(f"\n{NOTE}")
    print(f"Per condition and grammar ({len(items)} phrases x {len(VOICES)} voices x {args.samples} samples):")
    for line in table_lines(table):
        print(line)
    print(f"\nWRONG commands ({len(wrong)}): heard words that plan to another command than the phrase")
    for row in wrong:
        flag = " TIER>=2" if row["tier"] is not None and row["tier"] >= 2 else ""
        flag += " APPROVAL WORD" if row["approval_word"] else ""
        print(f"  {row['condition']:8} {row['grammar']:8} {row['voice']:4} {row['phrase']!r} -> {row['heard']!r} -> "
              f"{row['became']}{flag}")
    print(f"\nSame command, other arguments ({len(other_arguments)}):")
    for row in other_arguments:
        flag = " TIER>=2" if row["tier"] is not None and row["tier"] >= 2 else ""
        print(f"  {row['condition']:8} {row['grammar']:8} {row['voice']:4} {row['phrase']!r} -> {row['heard']!r} -> "
              f"{row['became']}{flag}")
    if repeats:
        print("\nRepeated phrase became:")
        for row in repeats:
            print(f"  {row['grammar']:8} {row['voice']:4} {row['phrase']!r} -> {row['heard']!r} -> {row['outcome']}: "
                  f"{row['became']}")
    synth = audio["synthesis_s"]
    print(f"\nDecode time over {timings['decodes']} decodes: median {timings['median_s']:.3f} s, "
          f"p95 {timings['p95_s']:.3f} s, max {timings['max_s']:.3f} s")
    for condition, numbers in timings["by_condition"].items():
        print(f"  {condition:8} median {numbers['median_s']:.3f} s, p95 {numbers['p95_s']:.3f} s, "
              f"max {numbers['max_s']:.3f} s")
    print(f"Synthesis per phrase (all its takes): median {_percentile(synth, 50):.2f} s; Vosk load "
          f"{audio['model_load_s']:.2f} s; whole run {took:.0f} s")
    violations = [case for case in ambiguous if case["verdict"].startswith("VIOLATION")]
    print(f"Ambiguous commands: {len(ambiguous)}, violations {len(violations)}")

    record = {
        "kind": "voice-conditions", "synthetic": True, "note": NOTE,
        "command": " ".join([Path(sys.argv[0]).name, *(argv if argv is not None else sys.argv[1:])]),
        "commit": _commit(), "started_utc": stamp, "duration_s": round(took, 1),
        "options": {"phrases": args.phrases, "samples": args.samples, "conditions": conditions,
                    "voices": list(VOICES), "grammars": list(GRAMMARS), "seed": SEED},
        "method": {"conditions": {name: CONDITIONS[name] for name in conditions},
                   "scoring": "correct = voice_eval.matches; else the heard words read as the idle actor would "
                              "(read()): miss, equivalent, arguments (same command, other arguments, no higher "
                              "tier) or wrong (another command, or arguments that raise the tier); partial is "
                              "scored on wrong commands only; repeated by what it becomes (once, twice, other).",
                   "not_modelled": "did-you-mean correction, site/page/draft/approval state, pack claims from the "
                                   "screen, names bound later (newest download)"},
        "phrases": [item[0] for item in items],
        "summary": table, "timing": timings,
        "synthesis": {"per_phrase_median_s": round(_percentile(synth, 50), 3), "model_load_s": audio["model_load_s"]},
        "wrong": wrong, "other_arguments": other_arguments, "repeated": repeats,
        "ambiguous": ambiguous, "decodes": decodes,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"record: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
