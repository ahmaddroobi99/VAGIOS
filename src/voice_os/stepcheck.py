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
from typing import TYPE_CHECKING, Any

from voice_os.commands import RUN_COMMAND, parse_line, prints_content
from voice_os.contracts import ActionSpec
from voice_os.llm import scrub
from voice_os.registry import CAPABILITIES, tier_for, validate

if TYPE_CHECKING:
    from voice_os.consent import Part

MAX_PHRASE = 160
# W5-I R5 (E2): said before the question is asked again, as voice_os.llm.ROUTE_CHANGED says it for a file explanation.
CHANGED = "The cloud models changed since I asked, so I ran nothing."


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


# B1 (panel B, 2026-11-27; docs/log.d/2026-11-27-untrusted-steps.decisions.md D1): what a step can do that a page's
# words must never start unasked: run a command line, or reach out (a search, an address, a program).
_REACHES = frozenset({"network", "spawn"})
# Arguments the fixed planner fills from its own grammar (a result's number, one of its own words), which cannot carry a
# word of a page or a file (a number of seconds too); every other argument is the step's own words.
_GRAMMAR = frozenset({"index", "action", "kind", "change", "seconds"})


def _read(step: Any) -> frozenset[str]:
    """The text Voice OS read that the model answer which wrote ``step`` was shown: every kind beyond the person's own
    words and window titles (unknown: every kind)."""
    from voice_os.consent import FREE, step_kinds

    return step_kinds(step) - FREE


def _line(step: Any) -> str:
    spec = getattr(step, "spec", None)
    line = str(spec.arguments.get("line", "")) if spec is not None else ""
    return line or str(step.phrase).removeprefix("run command ")


def _free_words(step: Any) -> list[str]:
    """The words a step chose itself: a command line's (without the flags its allowlist rule names exactly), a
    capability's argument values (without the planner's own grammar: a step that only picks among what is shown has
    none), or, for a capability that takes no arguments, its phrase without its action verb."""
    from voice_os.taskplan import _ACTIONS, words

    if step.capability == RUN_COMMAND:
        checked = parse_line(_line(step))
        if isinstance(checked, str):
            return ["?"]
        flags = {flag for flag in checked.rule.flags if not flag.endswith("*")}
        return words(" ".join(token for token in checked.argv
                              if token not in flags and not re.fullmatch(r"-\d{1,4}", token)))
    spec = getattr(step, "spec", None)
    if spec is None or not spec.arguments:
        return [word for word in words(str(step.phrase or step.text)) if word not in _ACTIONS]
    bound = CAPABILITIES[spec.capability].bound_arguments if spec.capability in CAPABILITIES else frozenset()
    return words(" ".join(str(value) for key, value in spec.arguments.items() if key not in _GRAMMAR | bound))


def _stems(found: list[str]) -> set[str]:
    """Words compared with their plural ending gone (taskplan.words drops an "s": "repositories" and "repository")."""
    return {word[:-2] + "y" if word.endswith("ie") else word for word in found}


def _reaches(step: Any) -> bool:
    capability = CAPABILITIES.get(step.capability)
    return step.capability == RUN_COMMAND or (capability is not None and not _REACHES.isdisjoint(capability.effects))


def _from_reading(goal: str, step: Any) -> str:
    """D1: a step that runs a command line or reaches out, which a model wrote after it was shown text Voice OS read,
    and whose own words the person did not all say."""
    from voice_os.consent import SPOKEN
    from voice_os.taskplan import words

    if not _reaches(step):
        return ""
    read = _read(step)
    if not read or _stems(_free_words(step)) <= _stems(words(goal)):
        return ""
    shown = sorted(SPOKEN.get(kind, kind.replace("_", " ")) for kind in read)
    named = (shown[0] if len(shown) == 1 else " and ".join(shown) if len(shown) == 2 else
             "text Voice OS read on this computer")
    return f"the model wrote it after reading {named}, and you did not ask for it in your own words"


def prints_files(step: Any) -> bool:
    """B2 (D2): a command step whose line prints project content (voice_os.commands.prints_content), and a plain
    question that runs such a line through run_command itself (voice_os.clispeak's cli_answer, "show the first lines of
    plans dot txt"; review r1 S1, D7)."""
    from voice_os.clispeak import CLI_ANSWER

    return bool(step.capability in {RUN_COMMAND, CLI_ANSWER} and prints_content(_line(step)))


def _reply_kinds(step: Any) -> frozenset[str]:
    """What a step's reply may hold (voice_os.consent.reply_kinds of its capability; every kind for one the table does
    not name), with project files and command output for a line that prints project content (D2)."""
    from voice_os.consent import FILES, OUTPUT, reply_kinds

    printed = frozenset({FILES, OUTPUT}) if prints_files(step) else frozenset()
    return reply_kinds([str(step.capability or "")]) | printed


def _file_routes(step: Any, model: Any) -> list[str]:
    """The cloud routes of the plan's next requests (its check, and a decision or a replan) that ``step``'s project
    files would reach now (``_sends_files``); none when its reply holds none, a switch keeps it here, or the requests
    stay on this computer."""
    from voice_os.consent import FILES, _allowed
    from voice_os.llm import LOCAL_ROUTE, route_label
    from voice_os.report import load_settings

    kinds = _reply_kinds(step)
    if model is None or FILES not in kinds:
        return []
    settings = load_settings()
    if not all(_allowed(kind, settings) for kind in kinds):
        return []
    inner = getattr(model, "inner", model)  # a gated model's own chain (voice_os.consent.Gated)
    return [route for route in dict.fromkeys(route_label(inner, purpose) for purpose in ("check", "plan"))
            if route != LOCAL_ROUTE]


def _sends_files(step: Any, model: Any) -> str:
    """B2 (D2) and W5-I S5 (E1): a step whose reply may hold project files (a line that prints project content, a
    capability whose reply holds file text such as read_document), while config/agent.txt lets that reply go to a cloud
    model (every kind it carries allowed: for a command line cloud_files and cloud_command_output) and the plan's next
    requests (its check, a decision or a replan) go to one: where it would go. On a local route, or with a switch off
    (the reply is then withheld whole, voice_os.consent.compose), ""."""
    from voice_os.controls import route_phrase

    routes = _file_routes(step, model)
    named = ", and to ".join(route_phrase(route) for route in routes)  # every route, not the first (review r2 R1, D10)
    verb = "prints" if prints_files(step) else "reads"
    return f"it {verb} project files, and the plan's next requests send that text to {named}" if routes else ""


def must_ask(goal: str, step: Any, model: Any = None) -> str:
    """Why ``step`` must wait for the person's approve before it runs, or "": a step below tier 2 (tiers 2 and 3 ask
    already, in the step's words) that a page's words may have written (D1), or a step at any tier whose printed
    project files the plan's next requests would send to a cloud model (D2; ``model`` is the autopilot's): a tier-2
    script's own question does not say where its output goes, so it is asked after this one (review r1 S2, D8)."""
    if step.kind == "decide" or step.approved:
        return ""
    read = _from_reading(goal, step) if step.tier < 2 else ""
    return "; and ".join(reason for reason in (read, _sends_files(step, model)) if reason)


def round_said(text: Any, segment: list[Any]) -> Part:
    """A round's reply with its steps' own words' kinds (voice_os.consent.widened, N-3, D6) and, in a round with a line
    that prints project content (B2, D2), project files on each part that holds command output: with cloud_files no,
    nothing of it reaches a cloud model."""
    from voice_os.consent import FILES, OUTPUT, Part, Prompt, steps_kinds, widened

    said = widened(text, steps_kinds(segment))
    if not any(prints_files(step) for step in segment):
        return said

    def grown(part: Part) -> Part:
        return Part(part, part.kinds | {FILES}) if OUTPUT in part.kinds else part

    return Prompt([grown(part) for part in said.parts]) if isinstance(said, Prompt) else grown(said)


def ask_first(self: Any, session: Any, step: Any) -> str | None:
    """None when ``step`` may run now; else the plan waits and the person is asked, in the step's own words, through
    the actor's plan question (Hooks.ask, decided and recorded by the gateway). Approve runs that step at its own tier
    and the plan goes on; reject runs nothing. With no way to ask, the step is not run and the plan ends (fail
    closed). ``self`` is the Autopilot: this is its own step, moved out of voice_os.autopilot, which must not
    grow, and its question is the hooks' (tests/test_consent_fixes.QUESTION_ASKS: a question, never a model)."""
    reason = must_ask(session.goal, step, self.model)
    if not reason:
        return None
    steps = session.plan.steps
    named = f"Step {steps.index(step) + 1}, {step.phrase or step.text}: {reason}"
    if self.hooks.ask is None:
        session.refused.append(step.id)
        return str(self._finish(session, f"I did not run it. {named}, and I cannot ask you to approve it here."))

    def approved() -> str:
        from voice_os.consent import FILES, bind_files

        if self.last is not session or self.paused is not None or step not in steps:
            return "That plan was replaced, so I did not continue it."
        now = must_ask(session.goal, step, self.model)
        if now and now != reason:
            # W5-I R5 (E2): the cloud models changed while the question waited; ask again with those of now.
            return f"{CHANGED} {ask_first(self, session, step)}"
        step.approved = True
        if FILES in _reply_kinds(step):
            bind_files(session, _file_routes(step, self.model))  # the plan's later requests: only the models named
        return str(self._go_on(session, steps.index(step)))

    session.state = "waiting"
    session.note(step.id, "waiting for approve")
    self.save(session)
    return str(self.hooks.ask(f"{named}. Say approve to run it, or reject.", approved))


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
