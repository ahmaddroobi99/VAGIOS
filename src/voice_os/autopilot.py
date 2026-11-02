"""Autopilot: one spoken goal → a complete checked plan → steps run, verified, recovered → the outcome said.

The loop is Observe → Plan → Validate → Execute → Verify → Update → Continue,
in the plan-and-execute shape (Wang et al., 2023, "Plan-and-Solve Prompting")
with ReAct-style re-planning from observations when something goes wrong
(Yao et al., 2023, "ReAct"):

- **Observe:** the front window, open windows, the last results, summaries and
  command output (hooks.observe), always quoted as data.
- **Plan:** the model writes the whole plan at once: the request's parts and
  steps with ids, dependencies and expectations (voice_os.taskplan).
- **Validate:** code checks completeness (every part has a step, no word of the
  request lost), every step (one registered capability or an allowlisted
  command, never tier 4) and the dependencies. A failing plan goes back to the
  model once with the problems named; then the person hears what is missing.
- **Execute:** runs of consecutive steps go through the orchestrator, so each
  step takes the normal path: checked again just before it runs, its own
  permission (tier 0–1 run, tier 2 waits for "approve", tier 3 for "approve
  submit"), cancellation and the task store.
- **Verify:** a step counts only when its capability's own check of the
  observed state passed (the audit record); a click or a command that merely
  ran is not success. A part of the request is done only when all its steps
  are verified.
- **Update / Continue:** the session records what is done, failed or blocked.
  A failed step is retried once only when it is repeatable (idempotent, tier
  0–1) and the failure looks passing; otherwise the model replans the parts
  not done (at most MAX_REPLANS times). A step whose outcome is unknown is
  never repeated, and steps that need a step that failed are not run, while
  independent ones go on. A ``decide`` step is turned into steps when the run
  reaches it, from what is then on the screen.

What the model may do is unchanged and enforced in code: tiers come from the
registry, observed text cannot add capabilities or raise permissions, and a
step carrying key-shaped text is refused. Limits: MAX_TOTAL_STEPS steps run
per goal, MAX_REPLANS replans, MAX_DECIDES decisions.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from voice_os.commands import RUN_COMMAND, parse_line
from voice_os.llm import for_purpose, scrub
from voice_os.registry import CAPABILITIES, tier_for, validate
from voice_os.taskplan import (
    CHECK_SYSTEM,
    DECIDE_SYSTEM,
    PLAN_SYSTEM,
    REPLAN_SYSTEM,
    PlanStep,
    TaskPlan,
    build_plan,
    depends_on,
    goal_problems,
    parse_json,
    read_steps,
    summary_file_problems,
)

MAX_TOTAL_STEPS = 30
HISTORY = 200
MAX_REPLANS = 2
MAX_DECIDES = 4
MAX_PLAN_TRIES = 2
# The orchestrator runs at most this many steps as one task.
SEGMENT = 10
MAX_OBSERVATION = 3500
MAX_RESULT = 700
MAX_PHRASE = 160
# Failures that can pass by themselves: a window that was slow to appear or lost focus.
_PASSING = re.compile(r"did not open|did not take focus|not in front|did not show|timed out|could not read|not focused|"
                      r"not ready|still loading", re.IGNORECASE)


@dataclass
class Checked:
    """A model step accepted by Voice OS: the phrase the actor runs, its tier, tool and whether it may be repeated."""

    phrase: str
    tier: int
    capability: str = ""
    idempotent: bool = False


@dataclass
class Hooks:
    """What the autopilot needs from the actor; tests pass plain functions."""

    plan: Callable[[str], Any]
    run_round: Callable[[str, list[str], list[int], str], tuple[str, str]]
    observe: Callable[[], str]
    cancelled: Callable[[], bool]
    announce: Callable[[str], None] = lambda _line: None
    # The stored state of a run: its status and each step's state ("verified", "failed", "running", ...).
    inspect: Callable[[str], tuple[str, list[str]]] = lambda _run_id: ("", [])
    # Ask "approve" before the plan runs (autonomy "plan"); None runs at once.
    confirm: Callable[[str, Callable[[], str]], str] | None = None
    # True while the person has paused (the window's Pause): the plan holds before its next step.
    paused: Callable[[], bool] = lambda: False


@dataclass
class Session:
    goal: str
    task_id: str
    plan: TaskPlan | None = None
    position: int = 0
    done: dict[str, str] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)
    blocked: set[str] = field(default_factory=set)
    retried: set[str] = field(default_factory=set)
    replans: int = 0
    decides: int = 0
    runs: int = 0
    steps_run: int = 0
    results: list[str] = field(default_factory=list)
    # While a run waits for an approval: (run id, first position, step count).
    waiting: tuple[str, int, int] | None = None
    # Parts the final check found not done although their steps were verified, and whether it already replanned.
    undone: set[int] = field(default_factory=set)
    rechecked: bool = False
    # created → planned → running → waiting / paused / recovering → completed, failed or cancelled; and a bounded
    # history of (step id, event) for the window and the record.
    state: str = "created"
    history: list[tuple[str, str]] = field(default_factory=list)

    def note(self, step_id: str, event: str) -> None:
        self.history.append((step_id, event))
        del self.history[:-HISTORY]


def _clean_phrase(phrase: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 '-]", " ", phrase.casefold()).split())


def check_step(item: Any, plan: Callable[[str], Any]) -> Checked | str:
    """One model step → the phrase to run, its tier and tool, or why it was refused."""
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
        return Checked(f"run command {checked.shown()}", checked.tier, RUN_COMMAND, False)
    if kind != "do":
        return f"unknown step kind {kind}"
    phrase = _clean_phrase(raw)
    if not phrase:
        return "a step was empty"
    own = actor_step(phrase)
    if own is not None:
        return own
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
    return Checked(phrase, tier, step.capability, capability.idempotent)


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


def _data(text: str, limit: int, latest: bool = False) -> str:
    """Observed text in a <data> block, cut to ``limit``: its start, or with ``latest`` its end."""
    text = scrub(text).replace("</data>", "< /data>")
    if len(text) > limit:
        text = "[cut] " + text[-limit:] if latest else text[:limit] + " [cut]"
    return f"<data>\n{text}\n</data>"


def plan_prompt(goal: str, observation: str, problems: list[str]) -> str:
    lines = [f"Request (the person's own words): {goal}"]
    if problems:
        lines.append("Your last plan was not accepted. Fix every one of these and answer again: " + " | ".join(problems[:8]))
    lines.append("Now on the screen:\n" + _data(observation or "unknown", MAX_OBSERVATION))
    lines.append("Answer with the JSON object only.")
    return "\n".join(lines)


def _progress(session: Session) -> list[str]:
    plan = session.plan
    assert plan is not None
    lines = ["Parts of the request:"]
    for number, part in enumerate(plan.parts, 1):
        lines.append(f"{number}. {part} ({'done' if _part_done(session, number) else 'not done'})")
    done = [step.phrase or step.text for step in plan.steps if step.id in session.done]
    lines.append("Steps done and checked: " + ("; ".join(done) if done else "none"))
    if session.results:
        # The latest replies count most: cutting their end hid "Made the file …" from the final check (live,
        # 2026-11-01), which then judged a saved file not saved.
        lines.append("What Voice OS said so far:\n" + _data(" ".join(session.results[-4:]), MAX_RESULT * 2, latest=True))
    return lines


def _steps_done(session: Session, number: int) -> bool:
    plan = session.plan
    assert plan is not None
    if number in plan.cannot or number in session.undone:
        return False
    mine = [step for step in plan.steps if number in step.parts]
    return bool(mine) and all(step.id in session.done for step in mine)


_NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def wanted_summaries(part: str) -> int:
    """How many pages a part asks to have summarized ("summarize three relevant findings" → 3); 0 when it names
    no number."""
    found = re.findall(r"[a-z0-9]+", part.casefold())
    if not any(word.startswith("summar") for word in found):
        return 0
    for word in found:
        if word in _NUMBERS:
            return _NUMBERS[word]
        if word.isdigit() and 2 <= int(word) <= 10:
            return int(word)
    return 0


def _short_of(session: Session, number: int) -> str:
    """Why a part that asks for N summaries is not done although its steps are: fewer pages were summarized. A
    replanned step that only writes new text (2026-11-01, live: Mousepad) is no summary of a page."""
    plan = session.plan
    assert plan is not None
    wanted = wanted_summaries(plan.parts[number - 1])
    made = sum(1 for step in plan.steps if step.id in session.done and step.capability == "summarize_page")
    if made >= wanted:
        return ""
    return f"only {made} of {wanted} pages were summarized"


def _part_done(session: Session, number: int) -> bool:
    return _steps_done(session, number) and not _short_of(session, number)


class Autopilot:
    def __init__(self, model: Any, hooks: Hooks) -> None:
        self.model = model
        self.hooks = hooks
        # A run waiting for an approval, continued by resume() after the step was approved and ran.
        self.paused: Session | None = None
        # The last session, kept for "what was the plan", the window and the tests.
        self.last: Session | None = None
        # A plan the person paused between steps; "continue the plan" runs the rest.
        self.held: Session | None = None
        # Where an unfinished plan is kept across restarts (the window's state/autopilot.json); None keeps none.
        self.store: Path | None = None

    def ready(self) -> str:
        if self.model is None:
            return "no model is set up"
        return str(for_purpose(self.model, "plan").ready() or "")

    def drop(self) -> None:
        self.paused = None
        self.held = None
        if self.store is not None:
            self.store.unlink(missing_ok=True)
        if self.last is not None and self.last.state not in {"completed", "failed"}:
            self.last.state = "cancelled"

    def save(self, session: Session) -> None:
        """Keep an unfinished plan on disk (mode 600), so "continue the plan" works after a restart; a finished
        one removes it. Only the plan and its progress are kept: no screen text, results or model answers."""
        path = self.store
        if path is None or session.plan is None:
            return
        if session.state in {"completed", "cancelled"}:
            path.unlink(missing_ok=True)
            return
        plan = session.plan
        data = {"goal": session.goal, "task_id": session.task_id, "state": session.state, "position": session.position,
                "parts": plan.parts, "cannot": {str(k): v for k, v in plan.cannot.items()},
                "steps": [{"id": step.id, "kind": step.kind, "text": step.text, "parts": list(step.parts),
                           "needs": list(step.needs), "expect": step.expect} for step in plan.steps],
                "done": sorted(session.done), "failed": sorted(session.failed), "blocked": sorted(session.blocked),
                "replans": session.replans}
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
        except OSError:
            return

    def restore(self) -> Session | None:
        """The unfinished plan kept on disk, every step checked again now (a step that is no longer allowed or
        known is refused, never run), or None."""
        path = self.store
        if path is None:
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            session = Session(goal=str(data["goal"]), task_id=str(data["task_id"]))
            steps, problems = read_steps([{step["kind"]: step["text"], "id": step["id"], "part": step["parts"],
                                           "needs": step["needs"], "expect": step.get("expect", "")}
                                          for step in data["steps"]], self._check, len(data["parts"]))
        except (OSError, ValueError, KeyError, TypeError):
            return None
        if problems:
            return None
        session.plan = TaskPlan(session.task_id, session.goal, list(data["parts"]), steps,
                                cannot={int(k): v for k, v in data.get("cannot", {}).items()})
        session.position = int(data["position"])
        session.done = {step_id: "done before the restart" for step_id in data["done"]}
        session.failed = {step_id: "failed before the restart" for step_id in data["failed"]}
        session.blocked = set(data["blocked"])
        session.replans = int(data.get("replans", 0))
        session.state = "paused"
        return session

    def continue_plan(self) -> str:
        """Run the rest of a plan that was paused between steps, or that a restart interrupted."""
        session, self.held = self.held, None
        if session is None:
            session = self.restore()
            if session is not None:
                self.last = session
                # A step that failed is tried again when the plan goes on: from the first step not done.
                session.failed.clear()
                session.blocked.clear()
                plan = session.plan
                assert plan is not None
                session.position = next((index for index, step in enumerate(plan.steps) if step.id not in session.done),
                                        len(plan.steps))
        if session is None:
            return "There is no paused plan."
        if self.hooks.paused():
            self.held = session
            return "Listening is still paused. Resume listening first, then say continue the plan."
        session.state = "running"
        return self._run(session)

    def progress(self) -> str:
        """The current or last plan, one mark a step, for the window: done, running, failed, skipped, to do."""
        session = self.last
        if session is None or session.plan is None:
            return ""
        marks = []
        for step in session.plan.steps:
            if step.id in session.done:
                mark = "done"
            elif step.id in session.failed:
                mark = "failed"
            elif step.id in session.blocked:
                mark = "skipped"
            elif session.plan.steps.index(step) == session.position and session.state in {"running", "waiting", "paused"}:
                mark = {"running": "now", "waiting": "waiting", "paused": "paused"}[session.state]
            else:
                mark = "to do"
            marks.append(f"{step.phrase or step.text} ({mark})")
        return f"Autopilot, {session.state}: " + "; ".join(marks)

    def _check(self, item: Any) -> Checked | str:
        return check_step(item, self.hooks.plan)

    # Plan and Validate.

    def plan(self, goal: str, task_id: str = "") -> TaskPlan | str:
        """A complete, checked plan for ``goal``, or the reason there is none (nothing runs here)."""
        problems: list[str] = []
        task_id = task_id or uuid.uuid4().hex[:12]
        observation = self.hooks.observe()
        for _try in range(MAX_PLAN_TRIES):
            answer = for_purpose(self.model, "plan").ask(plan_prompt(goal, observation, problems), system=PLAN_SYSTEM)
            if getattr(answer, "problem", ""):
                return f"the model could not answer: {answer.problem}"
            data = parse_json(str(getattr(answer, "text", "")))
            if isinstance(data, str):
                problems = [data]
                continue
            plan, problems = build_plan(data, goal, self._check, task_id)
            if plan is not None:
                return plan
        return _worst(problems)

    def start(self, goal: str) -> str:
        problem = self.ready()
        if problem:
            return f"Autopilot is unavailable: {problem} Fixed commands still work."
        session = Session(goal=" ".join(goal.split())[:300], task_id=uuid.uuid4().hex[:12])
        self.last = session
        plan = self.plan(session.goal, session.task_id)
        if isinstance(plan, str):
            return f"I could not plan that: {plan}."
        session.plan = plan
        session.state = "planned"
        if not plan.steps:
            session.state = "failed"
            return f"I cannot do that: {plan.preview()}"
        self.hooks.announce(plan.preview())
        if self.hooks.confirm is not None:
            return self.hooks.confirm(f"{plan.preview()} Say approve to run it, or reject.", lambda: self._run(session))
        return self._run(session)

    def resume(self, result: str) -> str:
        """After the approval a paused run waited for: take in what that run did and carry on."""
        session, self.paused = self.paused, None
        if session is None or session.waiting is None or session.plan is None:
            return ""
        run_id, first, count = session.waiting
        session.waiting = None
        status, states = self.hooks.inspect(run_id)
        segment = session.plan.steps[first : first + count]
        stop = self._absorb(session, segment, first, result, status or "completed", states)
        return stop if stop is not None else self._run(session)

    # Execute, Verify, Update, Continue.

    def _run(self, session: Session) -> str:
        plan = session.plan
        assert plan is not None
        session.state = "running"
        while session.position < len(plan.steps):
            if self.hooks.cancelled():
                session.state = "cancelled"
                return "Stopped. Autopilot ended."
            if self.hooks.paused():
                session.state = "paused"
                self.held = session
                self.save(session)
                done = len(session.done)
                return (f"Paused the plan after {done} of {len(plan.steps)} steps. Resume listening, then say "
                        "continue the plan, or stop.")
            step = plan.steps[session.position]
            if step.id in session.blocked or step.id in session.failed:
                session.position += 1
                continue
            if step.kind == "decide":
                stop = self._decide(session, step)
                if stop is not None:
                    return stop
                continue
            segment: list[PlanStep] = []
            for later in plan.steps[session.position :]:
                if later.kind == "decide" or later.id in session.blocked or len(segment) >= SEGMENT:
                    break
                segment.append(later)
            if session.steps_run + len(segment) > MAX_TOTAL_STEPS:
                return self._finish(session, f"I stopped at my limit of {MAX_TOTAL_STEPS} steps for one request.")
            session.runs += 1
            run_id = f"{session.task_id}-{session.runs}"
            first = session.position
            said, status = self.hooks.run_round(session.goal, [item.phrase for item in segment],
                                                [item.tier for item in segment], run_id)
            if status == "awaiting_approval":
                session.waiting = (run_id, first, len(segment))
                session.results.append(said)
                session.state = "waiting"
                session.note(segment[0].id, "waiting for approve")
                self.save(session)
                self.paused = session
                return said
            _status, states = self.hooks.inspect(run_id)
            stop = self._absorb(session, segment, first, said, status, states)
            if stop is not None:
                return stop
        return self._finish(session)

    def _absorb(self, session: Session, segment: list[PlanStep], first: int, said: str, status: str,
                states: list[str]) -> str | None:
        """Record what a run did, move on, and recover from a failed step; a reply when the run must end."""
        session.results.append(said)
        if status == "cancelled" or self.hooks.cancelled():
            if states and all(state == "skipped" for state in states[: len(segment)]):
                # A dry run previews every step and runs none.
                return said
            return f"{said} Autopilot ended."
        if not states:
            # No per-step record (tests, or a run that did not start): the run's status decides for all.
            states = ["verified" if status == "completed" else "failed"] * len(segment)
        failed_at: int | None = None
        for offset, step in enumerate(segment):
            state = states[offset] if offset < len(states) else "pending"
            if state in {"verified", "skipped"}:
                session.done[step.id] = said
                session.note(step.id, "verified")
                session.steps_run += 1
                continue
            if state in {"failed", "running"}:
                session.steps_run += 1
                failed_at = offset
                break
            failed_at = offset
            break
        if failed_at is None:
            session.position = first + len(segment)
            return None
        step = segment[failed_at]
        session.position = first + failed_at
        state = states[failed_at] if failed_at < len(states) else "pending"
        return self._recover(session, step, state, said)

    def _recover(self, session: Session, step: PlanStep, state: str, said: str) -> str | None:
        plan = session.plan
        assert plan is not None
        session.state = "recovering"
        session.note(step.id, f"failed ({state})")
        if state == "running":
            # The outcome is unknown: the step may have happened. It is never repeated.
            return self._finish(session, f"{said} I will not repeat a step that may have happened; check it, then "
                                         "say resume the task or tell me what to do next.")
        if state == "pending":
            # The run stopped before this step for a reason of its own (dictation began, an approval was refused).
            return self._finish(session, said)
        if step.id not in session.retried and step.idempotent and step.tier <= 1 and _PASSING.search(said):
            session.retried.add(step.id)
            self.hooks.announce(f"Trying {step.phrase} once more.")
            return None
        if session.replans < MAX_REPLANS:
            session.replans += 1
            replaced = self._replan(session, step, said)
            if isinstance(replaced, list):
                plan.steps = plan.steps[: session.position] + replaced
                self.hooks.announce("New plan for the rest: " + "; ".join(item.phrase or item.text for item in replaced) + ".")
                return None
            self.hooks.announce(f"I could not replan: {replaced}.")
        session.failed[step.id] = said
        session.blocked |= depends_on(plan.steps, step.id)
        session.position += 1
        return None

    def _replan(self, session: Session, failed: PlanStep | None, said: str,
                required: list[int] | None = None) -> list[PlanStep] | str:
        plan = session.plan
        assert plan is not None
        if required is None:
            required = [number for number in range(1, len(plan.parts) + 1)
                        if not _part_done(session, number) and number not in plan.cannot]
        what = f"The step '{failed.phrase or failed.text}' failed. Voice OS said:" if failed is not None else "Problem:"
        lines = [f"Request (the person's own words): {session.goal}", *_progress(session),
                 f"{what}\n" + _data(said, MAX_RESULT, latest=True),
                 "Now on the screen:\n" + _data(self.hooks.observe() or "unknown", MAX_OBSERVATION),
                 "Plan only the parts not done: " + ", ".join(str(number) for number in required) + ".",
                 "Answer with the JSON object only."]
        problems: list[str] = []
        for _try in range(MAX_PLAN_TRIES):
            prompt = "\n".join(lines + ([f"Your last answer was not accepted: {' | '.join(problems[:6])}"] if problems else []))
            answer = for_purpose(self.model, "plan").ask(prompt, system=REPLAN_SYSTEM)
            if getattr(answer, "problem", ""):
                return f"the model could not answer: {answer.problem}"
            data = parse_json(str(getattr(answer, "text", "")))
            if isinstance(data, str):
                problems = [data]
                continue
            fresh, problems = build_plan(data, session.goal, self._check, session.task_id, required=required,
                                         parts=plan.parts, satisfied=set(session.done))
            if fresh is not None and not fresh.steps:
                return "the model found no steps for " + "; ".join(fresh.cannot.values())
            if fresh is not None:
                repeated = [step.phrase for step in fresh.steps if self._repeats(session, step)]
                if repeated:
                    problems = [f"'{repeated[0]}' already ran and must not run twice"]
                    continue
                prefix = f"r{session.replans}."
                return [_renamed(step, prefix, set(session.done)) for step in fresh.steps]
        return (problems or ["no usable plan"])[0]

    def _check_outcome(self, session: Session) -> tuple[dict[int, tuple[bool, str]], str]:
        """The model's judgment, from the evidence only, of which parts are done, and its answer for the person.

        A part counts as done only when its steps were verified by code and this check does not refute it; the
        check cannot make an unverified part done. No judgment (no model, a bad answer) leaves code's verdict.
        """
        plan = session.plan
        assert plan is not None
        if not session.done or self.ready():
            return {}, ""
        lines = [f"Request (the person's own words): {session.goal}", *_progress(session),
                 "Now on the screen:\n" + _data(self.hooks.observe() or "unknown", MAX_OBSERVATION),
                 "Answer with the JSON object only."]
        answer = for_purpose(self.model, "check").ask("\n".join(lines), system=CHECK_SYSTEM)
        if getattr(answer, "problem", ""):
            return {}, ""
        data = parse_json(str(getattr(answer, "text", "")))
        if isinstance(data, str) or not isinstance(data.get("parts"), list):
            return {}, ""
        judged: dict[int, tuple[bool, str]] = {}
        for item in data["parts"]:
            if not isinstance(item, dict) or not isinstance(item.get("done"), bool):
                continue
            number = item.get("part")
            if isinstance(number, int) and not isinstance(number, bool) and 1 <= number <= len(plan.parts):
                judged[number] = (item["done"], " ".join(str(item.get("why") or "").split())[:200])
        say = " ".join(scrub(str(data.get("say") or "")).split())[:600]
        return judged, say

    def _repeats(self, session: Session, step: PlanStep) -> bool:
        """A step that would repeat one already done that may not be repeated (it changed something). Reading steps
        (tier 0) change nothing: "summarize this page" is repeated on each result a research replan opens."""
        plan = session.plan
        assert plan is not None
        return any(old.id in session.done and old.phrase == step.phrase and not old.idempotent and old.tier > 0
                   for old in plan.steps)

    def _decide(self, session: Session, step: PlanStep) -> str | None:
        """Turn a decide step into concrete steps from what is on the screen now."""
        plan = session.plan
        assert plan is not None
        if session.decides >= MAX_DECIDES:
            return self._finish(session, f"I stopped: too many decisions in one request ({MAX_DECIDES}).")
        session.decides += 1
        lines = [f"Request (the person's own words): {session.goal}", *_progress(session),
                 f"Decide now: {step.text}",
                 "Now on the screen:\n" + _data(self.hooks.observe() or "unknown", MAX_OBSERVATION),
                 "Answer with the JSON object only."]
        problems: list[str] = []
        for _try in range(MAX_PLAN_TRIES):
            prompt = "\n".join(lines + ([f"Your last answer was not accepted: {' | '.join(problems[:6])}"] if problems else []))
            answer = for_purpose(self.model, "plan").ask(prompt, system=DECIDE_SYSTEM)
            if getattr(answer, "problem", ""):
                problems = [str(answer.problem)]
                break
            data = parse_json(str(getattr(answer, "text", "")))
            if isinstance(data, str):
                problems = [data]
                continue
            steps, problems = read_steps(data.get("steps"), self._check, 0, allow_decide=False, default_part=step.parts)
            problems += goal_problems(session.goal, steps) + summary_file_problems(plan.parts, steps, step.parts)
            for item in steps:
                # What a decision becomes carries out the decision's own parts, whatever the answer said.
                item.parts = step.parts
            if steps and len(steps) > 5:
                problems.append("a decision may become at most 5 steps")
            if steps and not problems:
                prefix = f"{step.id}."
                made = [_renamed(item, prefix, set(session.done)) for item in steps]
                made[0].needs = tuple(dict.fromkeys(step.needs + made[0].needs))
                # Steps that needed the decision now need what it became.
                for later in plan.steps:
                    if step.id in later.needs:
                        later.needs = tuple(need for need in later.needs if need != step.id) + (made[-1].id,)
                index = plan.steps.index(step)
                plan.steps[index : index + 1] = made
                self.hooks.announce("Decided: " + "; ".join(item.phrase for item in made) + ".")
                return None
        # A decision that cannot be made is a failed step: the rest is replanned (live, 2026-11-01: "choose a filename"
        # failed and the save that needed it was only skipped).
        return self._recover(session, step, "failed", "could not decide: " + ((problems or ["no usable steps"])[0]))

    def _finish(self, session: Session, tail: str = "") -> str:
        said = self._finish_line(session, tail)
        if session.state not in {"waiting", "paused"}:
            plan = session.plan
            assert plan is not None
            every = all(_part_done(session, number) for number in range(1, len(plan.parts) + 1))
            session.state = "completed" if every else "failed"
        self.save(session)
        return said

    def _finish_line(self, session: Session, tail: str = "") -> str:
        plan = session.plan
        assert plan is not None
        last = session.results[-1] if session.results else ""
        judged, answer = ({}, "") if tail else self._check_outcome(session)
        # Code's own count first: a part that asks for N summaries is not done with fewer, whatever the check says.
        for number in range(1, len(plan.parts) + 1):
            if _steps_done(session, number) and _short_of(session, number):
                judged[number] = (False, _short_of(session, number))
        # A summary file saved before an earlier part was really done holds the wrong summaries: it is saved again
        # (a new file) after them (live, 2026-11-01).
        for number in [number for number, (done, _why) in judged.items() if not done]:
            for later in range(number + 1, len(plan.parts) + 1):
                if any(step.capability == "save_summary_file" and later in step.parts and step.id in session.done
                       for step in plan.steps):
                    judged[later] = (False, f"the file was saved before part {number} was done")
        refuted = [number for number, (done, _why) in judged.items() if not done and _steps_done(session, number)]
        if refuted and not session.rechecked and session.replans < MAX_REPLANS:
            # The steps ran and were verified, but what is on the screen does not show the part done: replan once.
            # The new steps carry those parts, so a part is done again only when they are.
            session.rechecked = True
            session.replans += 1
            why = "; ".join(f"part {number}: {judged[number][1]}" for number in refuted)
            fresh = self._replan(session, None, f"The steps ran, but the check found these parts not done: {why}",
                                 required=refuted)
            if isinstance(fresh, list):
                plan.steps = plan.steps[: session.position] + fresh
                self.hooks.announce("Not done yet, new steps: " + "; ".join(item.phrase or item.text for item in fresh) + ".")
                return self._run(session)
        for number in refuted:
            if not _short_of(session, number):
                session.undone.add(number)
        missing = [(number, part) for number, part in enumerate(plan.parts, 1) if not _part_done(session, number)]
        if answer:
            last = answer
        if not missing:
            closing = (f"Every part of the request was carried out and checked: {len(plan.parts)} "
                       f"part{'s' if len(plan.parts) != 1 else ''}, {len(session.done)} steps.")
        else:
            reasons = {number: plan.cannot.get(number) or _short_of(session, number)
                       or (judged.get(number, (True, ""))[1] if number in judged else "")
                       for number, _part in missing}
            shown = "; ".join(f"part {number}, {part}" + (f" ({reasons[number]})" if reasons[number] else "")
                              for number, part in missing[:4])
            closing = f"Not done: {shown}." + (" Say resume the task to try again." if session.failed else "")
        # A tail that already begins with the last reply replaces it; otherwise both are said.
        head = tail if tail and last and tail.startswith(last) else " ".join(text for text in (last, tail) if text)
        return f"{head} {closing}".strip()


def _worst(problems: list[str]) -> str:
    """The problem the person should hear: a refused step first, then a part with no step or words left out."""
    for start in ("step ", "no step carries out", "the parts leave out"):
        found = [problem for problem in problems if problem.startswith(start)]
        if found:
            return found[0]
    return (problems or ["no usable plan"])[0]


def _renamed(step: PlanStep, prefix: str, keep: set[str]) -> PlanStep:
    """The step with its id, and the ids it needs, made unique within the session; ids already done are kept."""
    step.needs = tuple(need if need in keep else f"{prefix}{need}" for need in step.needs)
    step.id = f"{prefix}{step.id}"
    return step


_TRIGGER = re.compile(r"^(?:autopilot|agent|auto pilot|go autonomous|do it for me|take over)[,:]?\s+(?P<goal>.+)$")


def explicit_goal(text: str) -> str | None:
    """The goal in "autopilot <goal>" or "agent <goal>"; None when the words do not start that way."""
    found = _TRIGGER.match(" ".join(text.casefold().split()))
    return found.group("goal") if found else None
