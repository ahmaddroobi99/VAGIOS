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
- **Keep:** a plan that can go on is on disk (state/autopilot.json, mode 600,
  replaced whole): before each round its steps are marked as started, after
  it their outcome. After a crash, "continue the plan" looks each started step
  up in the task store: done, failed, not run, or started with no outcome,
  which may have happened and runs again by itself only when it changes
  nothing (tier 0; otherwise the person checks it and says approve). A plan
  that ended is never continued, and a new plan replaces the old one.

What the model may do is unchanged and enforced in code: tiers come from the
registry, observed text cannot add capabilities or raise permissions, and a
step carrying key-shaped text is refused. Limits: MAX_TOTAL_STEPS steps run
per goal, MAX_REPLANS replans, MAX_DECIDES decisions.
"""

from __future__ import annotations

import json
import re
import time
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
from voice_os.paths import write_private

MAX_TOTAL_STEPS = 30
HISTORY = 200
MAX_REPLANS = 2
# Before the one retry of a step that failed in passing (a page that did not open, a window not yet in front): a
# short wait, so the retry does not meet the same moment (bounded: one retry, this long, then a replan or a stop).
# The wait ends at once when Stop is said.
RETRY_WAIT_SECONDS = 2.0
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
# The plan file is kept only while the plan can go on. One that ended (completed, failed or cancelled), or that never
# started running (a plan still waiting for its own approve), is never continued.
KEPT = frozenset({"running", "recovering", "waiting", "paused"})
# The plan file's format; a file without it (written before rounds were recorded) is not continued.
FORMAT = 2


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
    # One round through the orchestrator: what it said and the round's final status in the task store
    # ("interrupted" when the person paused and the round held before a step that then never started).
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
    # Ask a yes-or-no question that "approve" answers by running the action (Actor._ask_confirm); None: cannot ask.
    ask: Callable[[str, Callable[[], str]], str] | None = None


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
    # The round that has started and whose outcome is not taken in yet: (run id, first position, its step ids). It
    # is on disk before the round's first step runs, so after a crash its steps are looked up, never assumed.
    inflight: tuple[str, int, tuple[str, ...]] | None = None
    # Steps whose outcome is unknown, so they may have happened: a check that could not confirm, or a round a
    # restart cut off.
    unknown: list[str] = field(default_factory=list)
    # The step whose approve (or question) the person refused, which ended the plan.
    refused: list[str] = field(default_factory=list)
    # When the plan started (wall clock), for the elapsed time the window shows; not kept on disk.
    started: float = 0.0
    # The round in flight as it runs: each of its steps' states as the orchestrator writes them (Autopilot.track), for
    # the window and "what are you doing". Done and failed take the round in only with its outcome (_absorb).
    live: dict[str, str] = field(default_factory=dict)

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
    from voice_os.packs import private

    # A private step's words stay on this computer (its reply names folders, files or what a screen shows): the
    # check is told it was checked here, so it does not refute a part for lack of what it may not see (live Test F,
    # 2026-11-03, refuted "find my robotics project" that way).
    done = [(step.phrase or step.text) + (" (checked on this computer; details private)"
                                          if private(step.capability) else "")
            for step in plan.steps if step.id in session.done]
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


def _shown(session: Session) -> tuple[set[str], set[str]]:
    """The steps shown as done and as failed: the plan's record and, while a round is in flight, what its steps
    reached in the task store (Session.live, Autopilot.track)."""
    live = session.live if session.inflight is not None else {}
    done = set(session.done) | {step_id for step_id, state in live.items() if state == "verified"}
    failed = set(session.failed) | {step_id for step_id, state in live.items() if state == "failed"}
    return done, failed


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
        self._forget()
        if self.last is not None and self.last.state not in {"completed", "failed"}:
            self.last.state = "cancelled"

    def _forget(self) -> None:
        if self.store is not None:
            try:
                self.store.unlink(missing_ok=True)
            except OSError:
                pass

    def save(self, session: Session) -> None:
        """Keep a plan that can go on on disk, so "continue the plan" works after a restart; any other state
        removes the file. It is written whole each time (voice_os.paths.write_private: mode 600, a crash never leaves
        half a file): before a round's first step runs, with that round's steps marked as started, and after the
        round's outcome is taken in. Only the plan and its progress are kept: no screen text, results or model
        answers."""
        path = self.store
        if path is None or session.plan is None:
            return
        if session.state not in KEPT:
            self._forget()
            return
        plan = session.plan
        inflight = None
        if session.inflight is not None:
            run_id, first, ids = session.inflight
            inflight = {"run": run_id, "first": first, "steps": list(ids)}
        data = {"format": FORMAT, "goal": session.goal, "task_id": session.task_id, "state": session.state,
                "position": session.position, "parts": plan.parts, "cannot": {str(k): v for k, v in plan.cannot.items()},
                "steps": [{"id": step.id, "kind": step.kind, "text": step.text, "parts": list(step.parts),
                           "needs": list(step.needs), "expect": step.expect} for step in plan.steps],
                "done": sorted(session.done), "failed": sorted(session.failed), "blocked": sorted(session.blocked),
                "retried": sorted(session.retried), "undone": sorted(session.undone), "rechecked": session.rechecked,
                "replans": session.replans, "decides": session.decides, "runs": session.runs,
                "steps_run": session.steps_run, "inflight": inflight}
        try:
            write_private(path, json.dumps(data))
        except OSError:
            return

    def restore(self) -> Session | None:
        """The plan kept on disk, or None. Every step is checked again now: a step that is no longer allowed or
        known refuses the plan, and nothing runs. A plan that ended is never continued; its file is removed.

        The round a restart cut off is looked up in the task store (Hooks.inspect), where the orchestrator wrote
        each step's state before and after it ran: a verified step counts as done, a failed one as failed (the steps
        that need it are skipped), one that never started as not run, and one that started with no outcome may have
        happened (Session.unknown). With no record of the round, each of its steps may have happened.
        """
        path = self.store
        if path is None:
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("format") != FORMAT or data.get("state") not in KEPT:
                self._forget()
                return None
            session = Session(goal=str(data["goal"]), task_id=str(data["task_id"]))
            parts = [str(part) for part in data["parts"]]
            steps = self._restored_steps(data["steps"], len(parts))
            if steps is None:
                return None
            session.plan = TaskPlan(session.task_id, session.goal, parts, steps,
                                    cannot={int(k): str(v) for k, v in data.get("cannot", {}).items()})
            session.position = int(data["position"])
            session.done = {str(step_id): "done before the restart" for step_id in data["done"]}
            session.failed = {str(step_id): "failed before the restart" for step_id in data["failed"]}
            session.blocked = {str(step_id) for step_id in data["blocked"]}
            session.retried = {str(step_id) for step_id in data.get("retried", [])}
            session.undone = {int(number) for number in data.get("undone", [])}
            session.rechecked = bool(data.get("rechecked", False))
            session.replans = int(data.get("replans", 0))
            session.decides = int(data.get("decides", 0))
            session.runs = int(data.get("runs", 0))
            session.steps_run = int(data.get("steps_run", 0))
            inflight = data.get("inflight")
            if inflight is not None:
                self._reconcile(session, str(inflight["run"]), int(inflight["first"]),
                                [str(step_id) for step_id in inflight["steps"]])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
        session.state = "paused"
        return session

    def kept(self) -> tuple[str, float] | None:
        """The plan kept on disk that "continue the plan" would go on with: its task id and when its file was last
        written (wall clock); None when there is none. Only the file's own fields are read here; every step is checked
        again when the plan is restored (restore)."""
        path = self.store
        if path is None:
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            saved = path.stat().st_mtime
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("state") not in KEPT:
            return None
        return str(data.get("task_id", "")), saved

    def _restored_steps(self, raw: Any, part_count: int) -> list[PlanStep] | None:
        """The saved steps checked one by one as a new plan's are, keeping their ids and needs exactly (a
        replanned step's id can be longer than a model's); None when any is refused."""
        steps: list[PlanStep] = []
        for item in raw:
            found, problems = read_steps([{item["kind"]: item["text"], "part": item["parts"],
                                           "expect": item.get("expect", "")}], self._check, part_count)
            if problems or len(found) != 1:
                return None
            step = found[0]
            step.id = str(item["id"])
            step.needs = tuple(str(need) for need in item["needs"])
            steps.append(step)
        if not steps or len({step.id for step in steps}) != len(steps):
            return None
        return steps

    def _reconcile(self, session: Session, run_id: str, first: int, ids: list[str]) -> None:
        """What became of each step of the round a restart cut off, from the task store's record of that run."""
        plan = session.plan
        assert plan is not None
        try:
            _status, states = self.hooks.inspect(run_id)
        except Exception:
            # No record can be read: nothing is assumed about the round.
            states = []
        known = {step.id for step in plan.steps}
        for offset, step_id in enumerate(ids):
            if step_id not in known or step_id in session.done:
                continue
            state = states[offset] if offset < len(states) else ("pending" if states else "running")
            if state == "verified":
                session.done[step_id] = "done before the restart"
                session.steps_run += 1
            elif state == "failed":
                session.failed[step_id] = "failed before the restart"
                session.blocked |= depends_on(plan.steps, step_id)
                session.steps_run += 1
            elif state == "running":
                session.unknown.append(step_id)
            # "pending" never started and "skipped" never ran: they run when the plan goes on.
        start = max(0, min(first, len(plan.steps)))
        session.position = next((index for index in range(start, len(plan.steps))
                                 if plan.steps[index].id not in session.done), len(plan.steps))

    def continue_plan(self) -> str:
        """Run the rest of a plan that was paused between steps, or that a restart interrupted."""
        if self.paused is not None:
            # A step of the plan waits for approve; the plan goes on from there, never a second time from disk.
            return "Say approve or reject the current action first."
        session, self.held = self.held, None
        if session is None:
            session = self.restore()
        if session is None:
            return "There is no paused plan."
        self.last = session
        if self.hooks.paused():
            self.held = session
            return "Listening is still paused. Resume listening first, then say continue the plan."
        if session.unknown:
            return self._settle_unknown(session)
        return self._go_on(session, session.position)

    def _settle_unknown(self, session: Session) -> str:
        """A restored plan whose last round a restart cut off. A step that may have happened runs again by itself
        only when it changes nothing (tier 0); any other step waits until the person has checked it and says
        approve, as "resume the task" asks (voice_os.ptt.Actor._offer_resume). The registry's idempotent flag is not
        enough here: it is on unless a capability turns it off, and "close this tab", "go back", "next video" or "turn
        it up" change something more each time they run. A step that needs approve also asks this way first, so its
        own question never hides that it may have happened."""
        plan = session.plan
        assert plan is not None
        maybe = [step for step in plan.steps if step.id in session.unknown]
        if not maybe:
            session.unknown.clear()
            return self._go_on(session, session.position)
        index = plan.steps.index(maybe[0])
        named = "; ".join(f"step {plan.steps.index(step) + 1}, {step.phrase or step.text}" for step in maybe[:3])
        if len(maybe) > 3:
            named += f"; and {len(maybe) - 3} more"
        if all(step.tier == 0 for step in maybe):
            self.hooks.announce(f"{named[0].upper()}{named[1:]} may have happened before the restart. "
                                f"{'It is' if len(maybe) == 1 else 'They are'} safe to repeat, so I run "
                                f"{'it' if len(maybe) == 1 else 'them'} again.")
            return self._go_on(session, index)
        lines = [f"Plan: {session.goal}. {len(session.done)} of {len(plan.steps)} steps are done."]
        if len(maybe) == 1:
            lines.append(f"Step {index + 1}, {maybe[0].phrase or maybe[0].text}, was running when it stopped and may "
                         "have happened; check it first.")
        else:
            lines.append(f"These were running when it stopped and may have happened: {named}. Check them first.")
        if self.hooks.ask is None:
            return " ".join(lines) + " I did not go on with the plan."
        lines.append(f"Say approve to continue from step {index + 1}, or reject.")

        def approved() -> str:
            if self.last is not session or self.paused is not None:
                # A new plan, or this one restored again, came after the question.
                return "That plan was replaced, so I did not continue it."
            return self._go_on(session, index)

        return self.hooks.ask(" ".join(lines), approved)

    def _go_on(self, session: Session, index: int) -> str:
        """Run a paused or restored plan from step ``index``."""
        session.unknown.clear()
        session.inflight = None
        session.position = index
        session.state = "running"
        return self._run(session)

    def track(self, run_id: str, index: int, state: str) -> None:
        """A step of the round in flight changed state in the task store (voice_os.orchestrator, Hooks.marked).

        The plan's position follows the step that runs or waits, and its live mark what the step reached, so the
        window, the orb and "what are you doing" name the step in hand and count what is verified, not the round's
        first step. Only what is shown changes: done, failed and the plan file take the round in with its outcome
        (_absorb), and a restart looks the round up in the task store (_reconcile).
        """
        session = self.last
        if session is None or session.inflight is None:
            return
        flight, first, ids = session.inflight
        if run_id != flight or not 0 <= index < len(ids):
            return
        session.live[ids[index]] = state
        if state in {"running", "pending"}:
            session.position = first + index

    def progress(self) -> str:
        """The current or last plan, one mark a step, for the window: done, running, failed, skipped, to do."""
        session = self.last
        if session is None or session.plan is None:
            return ""
        done, failed = _shown(session)
        marks = []
        for step in session.plan.steps:
            if step.id in done:
                mark = "done"
            elif step.id in failed:
                mark = "failed"
            elif step.id in session.blocked:
                mark = "skipped"
            elif session.plan.steps.index(step) == session.position and session.state in {"running", "waiting", "paused"}:
                mark = {"running": "now", "waiting": "waiting", "paused": "paused"}[session.state]
            else:
                mark = "to do"
            marks.append(f"{step.phrase or step.text} ({mark})")
        return f"Autopilot, {session.state}: " + "; ".join(marks)

    def board(self, now: float | None = None) -> str:
        """The plan as a checklist for the window (Phase 6, Workstream I): the task, its state and time, each step
        with a mark ([✓] done, [✗] failed, [–] skipped, [▶] now, [ ] to do), and what it is waiting for."""
        session = self.last
        if session is None or session.plan is None:
            return ""
        elapsed = int(max(0.0, (now if now is not None else time.time()) - session.started)) if session.started else 0
        lines = [f"Task: {' '.join(session.goal.split())[:90]}",
                 f"Status: {session.state.upper()}, {elapsed // 60:02d}:{elapsed % 60:02d}"]
        done, failed = _shown(session)
        for index, step in enumerate(session.plan.steps):
            if step.id in done:
                mark = "✓"
            elif step.id in failed:
                mark = "✗"
            elif step.id in session.blocked:
                mark = "–"
            elif index == session.position and session.state in {"running", "waiting", "paused", "recovering"}:
                mark = "▶"
            else:
                mark = " "
            lines.append(f"[{mark}] {step.phrase or step.text}")
        waits = {"waiting": "your approval", "paused": "continue the plan", "recovering": "a retry or a new plan"}
        if session.state in waits:
            lines.append(f"Now: waiting for {waits[session.state]}")
        return "\n".join(lines)

    def spoken_status(self) -> str:
        """One sentence on the plan in progress, for "what are you doing"; "" when none is."""
        session = self.last
        if session is None or session.plan is None or session.state not in {"running", "waiting", "paused",
                                                                              "recovering"}:
            return ""
        steps = session.plan.steps
        number = min(session.position, len(steps) - 1)
        step = steps[number]
        waits = {"waiting": " Waiting for your approval.", "paused": " Paused: say continue the plan.",
                 "recovering": " Recovering from a failed step."}
        done, _failed = _shown(session)
        return (f"Working on: {' '.join(session.goal.split())[:120]}. Step {number + 1} of {len(steps)}: "
                f"{step.phrase or step.text}.{waits.get(session.state, '')} {len(done)} done so far.")

    def _check(self, item: Any) -> Checked | str:
        return check_step(item, self.hooks.plan)

    # Plan and Validate.

    def plan(self, goal: str, task_id: str = "") -> TaskPlan | str:
        """A complete, checked plan for ``goal``, or the reason there is none (nothing runs here)."""
        problems: list[str] = []
        task_id = task_id or uuid.uuid4().hex[:12]
        # A goal a recipe knows is planned here, without a model, and checked like a model's plan (voice_os.recipes).
        from voice_os.recipes import recipe

        made = recipe(goal)
        if made is not None:
            plan, _problems = build_plan(made, goal, self._check, task_id)
            if plan is not None:
                return plan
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
        session = Session(goal=" ".join(goal.split())[:300], task_id=uuid.uuid4().hex[:12], started=time.time())
        self.last = session
        plan = self.plan(session.goal, session.task_id)
        if isinstance(plan, str):
            return f"I could not plan that: {plan}."
        session.plan = plan
        session.state = "planned"
        if not plan.steps:
            session.state = "failed"
            return f"I cannot do that: {plan.preview()}"
        # The new plan replaces the old one: a plan that was paused, waiting or kept on disk is not continued any
        # more. (A goal that could not be planned leaves it as it was.)
        self.held = None
        self.paused = None
        self._forget()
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
                self.save(session)
                return "Stopped. Autopilot ended."
            if self.hooks.paused():
                return self._hold(session)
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
            # On disk before the round's first step runs: after a crash its steps are looked up, never re-run blind.
            session.state = "running"
            session.inflight = (run_id, first, tuple(item.id for item in segment))
            session.live = {}
            self.save(session)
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
        # The round's outcome is taken in now: what is shown comes from done and failed again.
        session.live = {}
        if status == "cancelled" or self.hooks.cancelled():
            # Stopped, or a dry run that previewed its steps: the plan ends here and is not kept.
            session.inflight = None
            session.state = "cancelled"
            self.save(session)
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
            self._settled(session)
            return None
        step = segment[failed_at]
        session.position = first + failed_at
        state = states[failed_at] if failed_at < len(states) else "pending"
        if status == "interrupted" and state == "pending":
            # The person paused while the round ran: it held before this step, which never started
            # (voice_os.orchestrator, Hooks.paused). Nothing failed, so there is no retry and no replan: the plan holds.
            session.inflight = None
            return self._hold(session)
        # The round stays "in flight" on disk while recovery asks the model: a crash then still finds its record.
        stop = self._recover(session, step, state, said)
        if stop is None:
            self._settled(session)
        return stop

    def _hold(self, session: Session) -> str:
        """Pause: the plan holds before its next step, kept on disk, until "continue the plan" runs the rest."""
        plan = session.plan
        assert plan is not None
        session.state = "paused"
        self.held = session
        self.save(session)
        return (f"Paused the plan after {len(session.done)} of {len(plan.steps)} steps. Resume listening, then say "
                "continue the plan, or stop.")

    def _settled(self, session: Session) -> None:
        """A round's outcome is taken in: on disk, so a restart goes on from here."""
        session.inflight = None
        self.save(session)

    def _recover(self, session: Session, step: PlanStep, state: str, said: str) -> str | None:
        plan = session.plan
        assert plan is not None
        session.state = "recovering"
        session.note(step.id, f"failed ({state})")
        if state == "running":
            # The outcome is unknown: the step may have happened. It is never repeated.
            session.unknown.append(step.id)
            return self._finish(session, f"{said} I will not repeat a step that may have happened; check it, then "
                                         "say resume the task or tell me what to do next.")
        if state == "pending":
            # The run stopped before this step for a reason of its own (dictation began, an approval was refused).
            return self._finish(session, said)
        if step.id not in session.retried and step.idempotent and step.tier <= 1 and _PASSING.search(said):
            session.retried.add(step.id)
            self.hooks.announce(f"Trying {step.phrase} once more.")
            session.note(step.id, f"retry after {RETRY_WAIT_SECONDS:g} s")
            if not self._wait(RETRY_WAIT_SECONDS):
                return self._finish(session, f"{said} Stopped before trying it again.")
            return None
        # A plan continued after a restart may have no model to replan with: then the step is failed.
        if session.replans < MAX_REPLANS and not self.ready():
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

    def _wait(self, seconds: float) -> bool:
        """Wait ``seconds`` in small slices; False as soon as the run is cancelled."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.hooks.cancelled():
                return False
            time.sleep(min(0.05, max(0.0, end - time.monotonic())))
        return not self.hooks.cancelled()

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
        problem = self.ready()
        if problem:
            # A plan continued after a restart may have no model: a decision it cannot make is a failed step.
            return self._recover(session, step, "failed", f"could not decide: {problem}")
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
        # A replan inside the final check may have run on to an approval, a pause or a stop: that state stands.
        if session.state not in {"waiting", "paused", "cancelled"}:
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
            # Every part done means every step was verified by code: there is nothing else to tell apart.
            closing = (f"Every part of the request was carried out and checked: {len(plan.parts)} "
                       f"part{'s' if len(plan.parts) != 1 else ''}, {_count(len(session.done), 'step')}.")
        else:
            reasons = {number: plan.cannot.get(number) or _short_of(session, number)
                       or (judged.get(number, (True, ""))[1] if number in judged else "")
                       for number, _part in missing}
            shown = "; ".join(f"part {number}, {part}" + (f" ({reasons[number]})" if reasons[number] else "")
                              for number, part in missing[:4])
            closing = " ".join([f"Not done: {shown}.", *outcome_lines(session)]
                               + (["Say resume the task to try again."] if self._retryable(session) else []))
        # A tail that already begins with the last reply replaces it; otherwise both are said.
        head = tail if tail and last and tail.startswith(last) else " ".join(text for text in (last, tail) if text)
        return f"{head} {closing}".strip()

    def _retryable(self, session: Session) -> bool:
        """True when "resume the task" tries a failed step again and runs nothing the plan already ran: the plan's last
        round ended at a failed step, so what came after it in that round never ran. A round the plan went on past is
        never resumed (voice_os.taskstore.TaskStore.resumable), so after one the person is not told to resume."""
        if not session.failed or not session.runs:
            return False
        try:
            status, states = self.hooks.inspect(f"{session.task_id}-{session.runs}")
        except Exception:
            return False
        return status == "failed" and "failed" in states

    def refused(self) -> str:
        """The approve or question a plan step waited for was refused, so the plan ends there: the account of it.

        The round that waited is read from the task store (the orchestrator marked the refused step skipped): steps
        verified before it are done, the refused one is blocked, and the rest did not run.
        """
        session, self.paused = self.paused, None
        self.held = None
        self._forget()
        if session is None or session.plan is None:
            return ""
        session.state = "cancelled"
        if session.waiting is not None:
            run_id, first, count = session.waiting
            session.waiting = None
            try:
                _status, states = self.hooks.inspect(run_id)
            except Exception:
                states = []
            for offset, step in enumerate(session.plan.steps[first : first + count]):
                state = states[offset] if offset < len(states) else ""
                if state != "verified":
                    session.refused.append(step.id)
                    break
                session.done[step.id] = "done"
        return " ".join(outcome_lines(session))


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _listed(steps: list[PlanStep]) -> str:
    shown = "; ".join(step.phrase or step.text for step in steps[:3])
    return shown + (f"; and {len(steps) - 3} more" if len(steps) > 3 else "")


def outcome_lines(session: Session) -> list[str]:
    """What became of each step, from its state, in short sentences that keep apart the work done and checked,
    failed, not confirmed (it may have happened), blocked (an approve refused, or a part no command can do), skipped
    (it needs a step that failed) and not run (FLOW-006). Only what happened is said; an empty group is left out."""
    plan = session.plan
    assert plan is not None
    steps = plan.steps
    done = [step for step in steps if step.id in session.done]
    failed = [step for step in steps if step.id in session.failed]
    unknown = [step for step in steps if step.id in session.unknown and step.id not in session.done]
    refused = [step for step in steps if step.id in session.refused]
    skipped = [step for step in steps if step.id in session.blocked and step.id not in session.failed]
    seen = {step.id for step in done + failed + unknown + refused + skipped}
    not_run = [step for step in steps if step.id not in seen]
    lines = [f"Done and checked: {len(done)} of {_count(len(steps), 'step')}."]
    if failed:
        lines.append(f"Failed: {_listed(failed)}.")
    if unknown:
        lines.append(f"Not confirmed, so {'it' if len(unknown) == 1 else 'they'} may have happened: {_listed(unknown)}.")
    if refused:
        lines.append(f"Blocked, not approved: {_listed(refused)}.")
    cannot = sorted(plan.cannot)
    if cannot:
        numbers = " and ".join(str(number) for number in cannot)
        lines.append(f"Blocked, no command can do part{'s' if len(cannot) > 1 else ''} {numbers}.")
    if skipped:
        lines.append(f"Skipped, because {'it needs' if len(skipped) == 1 else 'they need'} a step that failed: "
                     f"{_listed(skipped)}.")
    if not_run:
        lines.append(f"Not run: {_listed(not_run)}.")
    return lines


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
