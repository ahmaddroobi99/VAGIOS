"""Run one spoken command through the whole Voice OS path and print every stage.

Only the microphone is replaced: Piper speaks the words in memory and that audio
enters the recognizer the window uses. After that the path is the real one:
intent, plan, permission check, the desktop action, its verification, and the
reply. The reply is synthesized; add --speak to play it. Focus goes back to the
window that was active before, unless --keep-focus is given.

    .venv/bin/python scripts/slice_demo.py "AIOS, open Firefox."
    .venv/bin/python scripts/slice_demo.py --dry-run "AIOS, go to GitHub."
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE))

from voice_eval import pcm16k  # noqa: E402

from voice_os import speech  # noqa: E402
from voice_os.audit import AuditLog, redact  # noqa: E402
from voice_os.authgate import EFFECTS_FILE, EffectLog  # noqa: E402
from voice_os.cancel import CancelToken  # noqa: E402
from voice_os.desktop import Desktop  # noqa: E402
from voice_os.installcap import browser_capabilities, browser_planner  # noqa: E402
from voice_os.media import Media, Volume  # noqa: E402
from voice_os.panel import decode_hold  # noqa: E402
from voice_os.parse import parse, strip_aios  # noqa: E402
from voice_os.paths import AUDIT, COMMAND_MODEL, STATE  # noqa: E402
from voice_os.policy import gate  # noqa: E402
from voice_os.ptt import Actor, _words  # noqa: E402
from voice_os.runtime import plan  # noqa: E402
from voice_os.screen import Screen  # noqa: E402
from voice_os.stt import Transcriber  # noqa: E402
from voice_os.sysinfo import SystemInfo  # noqa: E402
from voice_os.task import Task  # noqa: E402


def stage(number: int, name: str, line: str, started: float) -> None:
    print(f"{number}. {name:<18} {line}  [{(time.monotonic() - started) * 1000:.0f} ms]", flush=True)


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("words", help="What to say, for example: AIOS, open Firefox.")
    options.add_argument("--voice", choices=("ryan", "amy"), default="ryan")
    options.add_argument("--dry-run", action="store_true", help="Plan and check, but do not act.")
    options.add_argument("--speak", action="store_true", help="Play the reply aloud.")
    options.add_argument("--keep-focus", action="store_true", help="Leave the target window in front.")
    options.add_argument("--audit", type=Path, default=AUDIT, help="Action log to append to.")
    args = options.parse_args()

    speech.use_voice(args.voice)
    started = time.monotonic()
    wav = speech._ENGINE.wav(args.words) or b""
    audio = pcm16k(wav)
    stage(1, "microphone", f"replaced by Piper '{args.voice}': {len(audio)} bytes, {len(audio) / 32000:.2f} s of 16 kHz audio", started)

    started = time.monotonic()
    ears = Transcriber(COMMAND_MODEL)
    loaded = time.monotonic() - started
    started = time.monotonic()
    heard = decode_hold(ears, audio, "commands", log=lambda line: print(f"   {line}"))
    stage(2, "speech to text", f"heard {heard!r} (model load {loaded:.2f} s)", started)

    started = time.monotonic()
    text = strip_aios(_words(heard))
    command = parse(text)
    stage(3, "intent", f"{text!r} -> {command.kind} {command.name or ''} {command.target or command.extra or ''}".rstrip(), started)

    started = time.monotonic()
    planned = plan(text)
    if not isinstance(planned, Task):
        stage(4, "plan", f"no task: {planned!r}", started)
        return 1
    step = planned.steps[0]
    stage(4, "plan", f"{planned.goal} -> {step.capability} {step.arguments} tier {planned.risk}", started)

    started = time.monotonic()
    decision = gate(planned.risk, read_only=False, dry_run=args.dry_run)
    stage(5, "permission", f"tier {planned.risk} -> {decision}", started)

    desktop = Desktop()
    before = desktop.active_window()
    planner = browser_planner()
    actor = Actor(
        desktop,
        CancelToken(),
        dry_run=args.dry_run,
        audit=AuditLog(args.audit),
        capabilities=browser_capabilities(),
        planner=planner,
        drafts=STATE / "form-drafts.jsonl",
        profile=STATE / "profile.json",
        media=Media(),
        volume=Volume(),
        screen=Screen(desktop),
        system=SystemInfo(),
        # Its effects on the real desktop, recorded with the window's (voice_os.authgate; the C2 re-check's N3).
        effects=EffectLog(STATE / EFFECTS_FILE, redact=redact),
    )
    actor.runtime.addon_stash = planner.stash
    started = time.monotonic()
    said = actor.accept(heard)
    stage(6, "action", f"reply {said!r}", started)

    record = actor.runtime.audit.records[-1] if actor.runtime.audit.records else {}
    after = desktop.active_window()
    started = time.monotonic()
    stage(
        7,
        "observed result",
        f"verified={record.get('verified')} evidence={record.get('evidence')!r} active={after.title if after else None!r}",
        started,
    )

    started = time.monotonic()
    reply = speech._ENGINE.wav(said) or b""
    if args.speak:
        speech.speak(said)
    stage(8, "voice feedback", f"{len(reply)} bytes of Piper audio{' played' if args.speak else ' (not played; add --speak)'}", started)
    speech._ENGINE.reset()

    if not args.dry_run and not args.keep_focus and before is not None and after is not None and before.id != after.id:
        desktop.activate(before.id)
        print(f"   focus returned to {before.title!r}")
    return 0 if record.get("verified") or args.dry_run else 1


if __name__ == "__main__":
    raise SystemExit(main())
