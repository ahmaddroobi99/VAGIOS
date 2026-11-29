"""The automatable part of the five acceptance workflows: synthetic voice in, the plan out, nothing on the desktop.

    .venv/bin/python scripts/acceptance_auto.py [samples]

For each workflow the request is spoken with both local Piper voices (in
memory; nothing is played or recorded), decoded by the small Vosk model with
the window's own passes (decode_hold), checked for the wake word exactly as
hands-free listening does (handsfree.addressed), split into steps
(agent.split_steps) and parsed; each step must become the expected
capability. Dictation is checked from speech to the text that would be
typed (spoken punctuation applied). Then each request runs once through the
real actor in dry-run mode against a fake desktop, so the whole path
including permission checks runs without touching a window.

Recognition is a score and never fails the run. The script exits 1 when a
workflow's dry run logs other capabilities than expected (PLAN_CAPABILITY
maps a parser name to the capability the actor logs), when a step was not a
dry run, when a step was refused (its record is neither a dry run's preview
nor, by voice_os.contracts.classify, succeeded: "The editor is not in focus."
would not have run), when a program was started, or when the first
workflow's answer is not the help answer itself (help logs no capability).
The fake desktop holds a Mousepad window under the Voice OS window, the one
"start dictation" writes in.

This is not human acceptance: a real microphone, the speakers and the live
desktop are not used, and the guide (scripts/acceptance_guide.py) stays the
only way to mark a MIC step passed. A JSON record goes to state/acceptance/.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from scripts.voice_eval import SPOKEN_PROJECT, pcm16k, project_of  # noqa: E402
from voice_os import speech  # noqa: E402
from voice_os.agent import split_steps  # noqa: E402
from voice_os.audit import AuditLog  # noqa: E402
from voice_os.contracts import Outcome, classify  # noqa: E402
from voice_os.handsfree import addressed  # noqa: E402
from voice_os.panel import decode_hold  # noqa: E402
from voice_os.parse import parse  # noqa: E402
from voice_os.paths import COMMAND_MODEL  # noqa: E402
from voice_os.ptt import _HELP  # noqa: E402
from voice_os.sites import help_speech  # noqa: E402
from voice_os.stt import Transcriber  # noqa: E402
from voice_os.text import apply_punctuation  # noqa: E402

# Spoken request, then what each step must become ("" for a phrase the actor answers itself).
WORKFLOWS: list[tuple[str, str, list[str]]] = [
    ("W1 voice activation", "AIOS, what can I say?", ["help"]),
    ("W2 browser navigation", "AIOS, open Firefox and go to GitHub.", ["open_app", "open_site"]),
    ("W3 dictation (command)", "AIOS, start dictation.", ["start_dictation"]),
    ("W4 multi-step navigation", "AIOS, open GitHub, find my classroom os repository, and summarize its read me.",
     ["open_site", "open_own_repository", "open_readme", "summarize_page"]),
    ("W5 cross-application", "AIOS, open a text editor and write a summary of my current project.",
     ["open_app", "project_summary"]),
]
# Words dictated after "start dictation", and the text that must be typed.
DICTATION = [
    ("Hello world period", "Hello world."),
    ("this is a test comma with punctuation question mark", "This is a test, with punctuation?"),
    ("first comma second comma third period", "First, second, third."),
    ("see you tomorrow period", "See you tomorrow."),
    ("are you coming question mark", "Are you coming?"),
    ("thanks for your help exclamation mark", "Thanks for your help!"),
]
# A parser name whose dry run logs another capability; "" for a phrase the actor answers itself (nothing is logged).
PLAN_CAPABILITY = {"open_app": "launch_application", "start_dictation": "start_writing", "help": ""}


def planned(expected: list[str]) -> list[str]:
    """The capabilities the dry run of a workflow must log, in order."""
    return [name for name in (PLAN_CAPABILITY.get(step, step) for step in expected) if name]


def plan_problems(expected: list[str], plan: dict[str, Any]) -> list[str]:
    """What is wrong with a workflow's dry run: other capabilities, a step not dry-run or refused, a program started,
    a help request not answered with the help answer."""
    problems = []
    if plan["capabilities"] != planned(expected):
        problems.append(f"planned {plan['capabilities']}, expected {planned(expected)}")
    if "help" in expected and not (plan["said"] and help_speech().startswith(plan["said"])):
        problems.append(f"said {plan['said'][:60]!r}, not the help answer")
    if not plan["all_dry_run"]:
        problems.append("not every step was a dry run")
    problems.extend(f"refused {step}" for step in plan["refused"])
    if plan["programs_started"]:
        problems.append(f"{plan['programs_started']} program(s) started")
    return problems


def step_names(rest: str) -> list[str]:
    from voice_os.ptt import _START

    names = []
    for step in split_steps(rest):
        text = " ".join(step.lower().strip(" ?.!,").split())
        if text in _HELP:
            names.append("help")
        elif text in _START:
            names.append("start_dictation")
        else:
            command = parse(text)
            names.append(command.name or command.kind)
    return names


def repositories_ok(rest: str) -> bool:
    """A repository step must resolve to ClassroomOS the way the step resolves a spoken name."""
    for step in split_steps(rest):
        command = parse(step)
        if command.name == "open_own_repository" and project_of(str(command.extra.get("name", ""))) != SPOKEN_PROJECT:
            return False
    return True


def dry_run(request: str, editor: bool = True) -> dict[str, Any]:
    """The request through the real actor, dry-run, on a fake desktop: the capabilities it logged, the steps it
    refused, nothing started. ``editor``: a Mousepad window under the Voice OS window, to dictate in."""
    import voice_os.__main__ as cli
    from tests.test_dictation import Box, Desk

    desk = Desk()
    if editor:
        desk.add("mousepad mousepad", "notes - Mousepad", [Box()])
    desk.add("voice-os voice-os", "Voice OS")
    started: list[tuple[str, ...]] = []
    audit = AuditLog(Path(tempfile.mkdtemp()) / "audit.jsonl")
    said = cli.answer_phrase(request, dry_run=True, desktop=desk, audit=audit, spawn=lambda argv: started.append(tuple(argv)))
    records = [record for record in audit.records if record.get("capability")]
    return {"said": said[:300], "capabilities": [record["capability"] for record in records],
            "all_dry_run": all(record.get("dry_run") for record in records), "programs_started": len(started),
            "refused": [f"{record['capability']}: {record.get('outcome', '')} ({record.get('evidence', '')})"
                        for record in records if refused(record)]}


# The evidence of a dry run's preview (the runtime's, voice_os.writing's): the step was planned, nothing ran.
PREVIEW = frozenset({"dry run", "dry-run"})


def refused(record: dict[str, Any]) -> bool:
    """A step the dry run did not plan: not a preview, and not succeeded (a mode turned on, such as writing in
    Mousepad, is succeeded) by the audit's own judgement of a record."""
    return record.get("evidence") not in PREVIEW and classify(record) is not Outcome.SUCCEEDED


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    samples = int(args[0]) if args else 2
    ears = Transcriber(COMMAND_MODEL)
    results: list[dict[str, Any]] = []
    for name, request, expected in WORKFLOWS:
        heard_ok = 0
        total = 0
        misses: list[str] = []
        for voice in ("ryan", "amy"):
            speech.use_voice(voice)
            for _sample in range(samples):
                audio = pcm16k(speech._ENGINE.wav(request) or b"")
                start = time.monotonic()
                heard = decode_hold(ears, audio, "commands")
                # As hands-free listening does: the wake word is judged on the raw words (handsfree.Gate.admit).
                rest, woke = addressed(heard)
                good = woke and step_names(rest) == expected and repositories_ok(rest)
                heard_ok += good
                total += 1
                if not good:
                    misses.append(f"{voice}: {heard!r} -> woke={woke} steps={step_names(rest)} ({time.monotonic() - start:.2f}s)")
        plan = dry_run(request.removeprefix("AIOS, ").rstrip("."))
        results.append({"workflow": name, "request": request, "expected": expected,
                        "voice": f"{heard_ok}/{total}", "misses": misses, "dry_run": plan,
                        "problems": plan_problems(expected, plan)})
    dictated: list[dict[str, str]] = []
    for voice in ("ryan", "amy"):
        speech.use_voice(voice)
        for spoken, typed in DICTATION:
            heard = decode_hold(ears, pcm16k(speech._ENGINE.wav(spoken) or b""), "free")
            got = apply_punctuation(heard)
            dictated.append({"voice": voice, "spoken": spoken, "heard": heard, "typed": got, "expected": typed,
                             "ok": str(got == typed)})
    speech._ENGINE.reset()
    for item in results:
        plan = item["dry_run"]
        print(f"{item['workflow']:28} voice {item['voice']:5} dry-run {plan['capabilities']} "
              f"all_dry_run={plan['all_dry_run']} started={plan['programs_started']}")
        for miss in item["misses"]:
            print(f"    MISS {miss}")
        for problem in item["problems"]:
            print(f"PLAN WRONG {item['workflow']}: {problem}")
    for item in dictated:
        print(f"W3 dictation {item['voice']:4} {item['ok']:5} {item['spoken']!r} -> {item['typed']!r}")
    out = ROOT / "state" / "acceptance"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"auto-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps({"workflows": results, "dictation": dictated,
                                "note": "synthetic voice and a fake desktop; not human acceptance"}, indent=2),
                    encoding="utf-8")
    print(f"record: {path.relative_to(ROOT)}")
    wrong = sum(bool(item["problems"]) for item in results)
    if wrong:
        print(f"FAIL: {wrong} of {len(results)} workflows planned wrong (see PLAN WRONG above)")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
