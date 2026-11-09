"""A model's plan step, checked: the phrase the actor runs, its tier and tool, and the ActionSpec it runs from.

What a model may do is enforced here, in code: a ``do`` step must be one registered capability through the fixed
planner, a ``run`` step an allowlisted command (voice_os.commands), nothing tier 4, and no text shaped like a key;
the tier comes from the registry, never from the model. A step accepted here carries its ActionSpec
(voice_os.contracts), made from this one parse of its words, so the plan's rounds run it without planning the words
again (voice_os.orchestrator). The few phrases the actor itself handles (the fix job, starting dictation, writing a
model's text, the clock and reminders) have no capability yet, so they carry no spec and are checked when they run
(REQ-P8-002.2 is to end that). Moved out of voice_os.autopilot, which must not grow (PHASE8_REQUIREMENTS NFR-005.2).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from voice_os.commands import RUN_COMMAND, parse_line
from voice_os.contracts import ActionSpec
from voice_os.llm import scrub
from voice_os.registry import CAPABILITIES, tier_for, validate

MAX_PHRASE = 160


@dataclass
class Checked:
    """A model step accepted by Voice OS: the phrase the actor runs, its tier, tool and whether it may be repeated,
    and the ActionSpec it runs from (None for the actor's own phrases)."""

    phrase: str
    tier: int
    capability: str = ""
    idempotent: bool = False
    spec: ActionSpec | None = None


def _clean_phrase(phrase: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 '-]", " ", phrase.casefold()).split())


def check_step(item: Any, plan: Callable[[str], Any]) -> Checked | str:
    """One model step → the phrase to run, its tier, tool and spec, or why it was refused."""
    from voice_os.runtime import command_task, spec_from

    if isinstance(item, str):
        item = {"do": item}
    if not isinstance(item, dict) or len(item) != 1:
        return "a step must be {\"do\": ...} or {\"run\": ...}"
    kind, raw = next(iter(item.items()))
    if not isinstance(raw, str) or not raw.strip() or len(raw) > MAX_PHRASE:
        return "a step was empty or too long"
    if scrub(raw) != raw:
        return "a step carried text shaped like a key or password, so it was refused"
    if kind == "run":
        checked = parse_line(raw)
        if isinstance(checked, str):
            return f"{raw}: {checked}"
        phrase = f"run command {checked.shown()}"
        made = command_task(checked.shown())
        spec = None if isinstance(made, str) else spec_from(made, phrase, checked.tier, CAPABILITIES[RUN_COMMAND])
        return Checked(phrase, checked.tier, RUN_COMMAND, False, spec)
    if kind != "do":
        return f"unknown step kind {kind}"
    phrase = _clean_phrase(raw)
    if not phrase:
        return "a step was empty"
    own = actor_step(phrase)
    if own is not None:
        return f"{phrase}: no registered capability; say this command on its own"
    task = plan(phrase)
    if isinstance(task, str):
        return f"{phrase}: {task}"
    steps = getattr(task, "steps", None)
    if not isinstance(steps, list) or len(steps) != 1:
        return f"{phrase}: not one command Voice OS knows"
    step = steps[0]
    capability = CAPABILITIES.get(step.capability)
    tier = tier_for(step.capability, step.arguments, CAPABILITIES)
    if capability is None or tier is None or validate(capability, step.arguments) is not None:
        return f"{phrase}: not a valid command"
    if tier >= 4:
        return f"{phrase}: never allowed"
    return Checked(phrase, tier, step.capability, capability.idempotent, spec_from(task, phrase, tier, capability))


def actor_step(phrase: str) -> Checked | None:
    """Phrases the actor itself handles that a plan may use: the bounded fix job (it asks its own approve),
    starting dictation, and the clock. Anything else the fixed planner does not know is refused."""
    from voice_os.everyday import DATE_PHRASES, TIME_PHRASES, _REMIND_IN, _REMIND_TO, _TIMER
    from voice_os.controls import control_command
    from voice_os.ptt import _FIX_LOOP, _START, COMPOSE

    if phrase in _FIX_LOOP:
        # A tier-2 job: one approve opens its task-scoped lease (voice_os.autofix).
        return Checked(phrase, 2, "fix_loop", False)
    if phrase in _START:
        return Checked(phrase, 1, "start_dictation", False)
    if COMPOSE.match(phrase) and control_command(phrase) is None:
        # A model's text typed into Mousepad, read back like dictation (Actor._compose).
        return Checked(phrase, 1, "compose_write", False)
    if phrase in TIME_PHRASES or phrase in DATE_PHRASES:
        return Checked(phrase, 0, "clock", True)
    if _TIMER.match(phrase) or _REMIND_IN.match(phrase) or _REMIND_TO.match(phrase):
        return Checked(phrase, 0, "reminder", False)
    return None
