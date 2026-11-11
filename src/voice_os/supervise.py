"""Voice supervision of the task in hand (Phase 8 M8.3, roadmap task 14; REQ-P8-003).

The words (voice_os.parse.SUPERVISION_PHRASES, in both grammars):

- "show me the plan": every step of the task, by its number in the whole plan, with its state (done, failed, may have
  happened, not run again, running now, waiting for your approval, to do) and, for a step still to do that asks, the
  words that approve it. "Show the plan" says the same while a task of several steps is in hand.
- "pause the task": this task holds before its next step (voice_os.orchestrator.Hooks.held). The step in flight
  finishes and is checked; nothing after it starts, and nothing is marked failed. The microphone is not paused. A
  step that waits for its approve is held with its request withdrawn, so a later "approve" runs nothing of it.
  "Resume the task" (or "resume this task") goes on: it asks once, and every step of tier 2 or 3 asks its own
  approval again when it runs (voice_os.longtask.LongTasks.offer_resume).
- "retry the failed step": the step that failed, only after a check that it did not happen. A step whose effect can
  be looked at (voice_os.longtask.PROBES) is looked at: there, it is not run again and the task goes on after it; not
  there, it runs again. A step whose own check found its effect missing (outcome failed or blocked) runs again. One
  that may have happened unseen is never run again, unless it only reads (tier 0 and idempotent). Every way asks one
  approve first, and a step of tier 2 or 3 still asks its own when it runs.
- "why did it fail": the failed step's failure class (voice_os.recovery) and the evidence its checkpoint kept, quoted
  as data.
- "what is done and what is left": the steps done and the steps left, by number.

Every answer comes from one read model, TaskView, built from the task store and the orchestrator; route() reads only
the view and acts only through Controls (pause, retry). Nothing here approves: "approve", "approve submit" and "yes"
are not supervision words, and supervision never grants or makes a request it could grant.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from voice_os.contracts import APPROVALS, Outcome, classify
from voice_os.longtask import PROBES, Resumption
from voice_os.parse import LEFT_PHRASES, PAUSE_TASK_PHRASES, PLAN_PHRASES, RETRY_PHRASES, WHY_FAILED_PHRASES
from voice_os.recovery import CHECK_FAILED, NOT_RUN, STOPPED, UNCONFIRMED, spoken
from voice_os.taskstore import StepCheckpoint, StoredTask

PLAN = frozenset(PLAN_PHRASES)
PAUSE = frozenset(PAUSE_TASK_PHRASES)
RETRY = frozenset(RETRY_PHRASES)
WHY = frozenset(WHY_FAILED_PHRASES)
LEFT = frozenset(LEFT_PHRASES)
WORDS = PLAN | PAUSE | RETRY | WHY | LEFT
# Evidence is said as data: at most this many characters, in quotes it cannot close.
EVIDENCE_CHARS = 200
_QUOTES = re.compile(r"[\"“”«»]")
# The words that approve each tier, as a step still to do says them.
_ASKS = {2: "approve", 3: "approve submit"}


@dataclass(frozen=True)
class StepView:
    """One step as supervision says it: its number in the whole plan (from 1), its words, its state in the task store
    (voice_os.taskstore.STEP_STATES), its tier, and its checkpoint (None before it ran)."""

    number: int
    words: str
    state: str
    tier: int
    checkpoint: StepCheckpoint | None


@dataclass(frozen=True)
class TaskView:
    """The task in hand, read once: what every supervision answer is made from. ``running``: a step of it runs now;
    ``waiting``: the index of its step that waits for an approve (-1 for none)."""

    task_id: str
    goal: str
    source: str
    status: str
    steps: tuple[StepView, ...]
    running: bool
    waiting: int

    @staticmethod
    def of(task: StoredTask, running: bool = False, waiting: int = -1) -> TaskView:
        steps = tuple(StepView(number, words, task.step_states[number - 1],
                               task.tiers[number - 1] if number - 1 < len(task.tiers) else 0,
                               task.results[number - 1] if number - 1 < len(task.results) else None)
                      for number, words in enumerate(task.steps, 1))
        return TaskView(task.task_id, task.goal, task.source, task.status, steps, running, waiting)

    @property
    def next(self) -> StepView | None:
        """The first step not done or left out (StoredTask.next_index), None when every step is."""
        return next((step for step in self.steps if step.state not in {"verified", "skipped"}), None)

    def failed(self) -> StepView | None:
        """The step that failed, or one a stop or restart cut off unconfirmed (it may have happened); None."""
        for step in reversed(self.steps):
            if step.state == "failed" or (step.state == "running" and not self.running):
                return step
        return None


@dataclass(frozen=True)
class Controls:
    """What supervision may do besides answering: hold the task, or ask to retry its failed step. Neither approves."""

    pause: Callable[[TaskView], str]
    retry: Callable[[TaskView], str]


def route(text: str, view: TaskView, controls: Controls) -> str | None:
    """The answer to a supervision phrase about ``view``; None for any other words (approve among them)."""
    if text in PLAN:
        return plan_line(view)
    if text in LEFT:
        return left_line(view)
    if text in WHY:
        return why_line(view)
    if text in PAUSE:
        return controls.pause(view)
    if text in RETRY:
        return controls.retry(view)
    return None


def state_word(view: TaskView, step: StepView) -> str:
    """A step's state as it is said in the plan."""
    if step.number - 1 == view.waiting:
        return "waiting for your approval"
    if step.state == "verified":
        return "done"
    if step.state == "skipped":
        return "not run again" if view.source == "long" or step.checkpoint is not None else "skipped"
    if step.state == "failed":
        return "failed"
    if step.state == "running":
        return "running now" if view.running else "may have happened, not confirmed"
    asks = _ASKS.get(step.tier)
    return f"to do, and it asks {asks} when it runs" if asks else "to do"


def plan_line(view: TaskView) -> str:
    """The whole plan: every step, by number, with its state."""
    status = {"interrupted": "paused", "awaiting_approval": "waiting for your approval"}.get(
        view.status, view.status.replace("_", " "))
    parts = [f"The plan for {_short(view.goal)}, {_count(len(view.steps), 'step')}, {status}."]
    parts += [f"Step {step.number}, {step.words}: {state_word(view, step)}." for step in view.steps]
    return " ".join(parts)


def left_line(view: TaskView) -> str:
    """What is done and what is left, by step number."""
    done = [step for step in view.steps if step.state == "verified"]
    left = [step for step in view.steps if step.state not in {"verified", "skipped"}]
    passed = [step for step in view.steps if step.state == "skipped"]
    parts = [f"Task: {_short(view.goal)}."]
    parts.append("Done: " + "; ".join(f"step {step.number}, {step.words}" for step in done) + "." if done
                 else "Nothing is done yet.")
    if passed:
        parts.append("Not run again: " + "; ".join(f"step {step.number}, {step.words}" for step in passed) + ".")
    parts.append("Left: " + "; ".join(f"step {step.number}, {step.words}" for step in left) + "." if left
                 else "Nothing is left.")
    return " ".join(parts)


def why_line(view: TaskView) -> str:
    """The failed step's failure class and its evidence, quoted as data."""
    step = view.failed()
    if step is None:
        return f"No step of the task {_short(view.goal)} failed."
    head = f"The task {_short(view.goal)}: step {step.number}, {step.words},"
    point = step.checkpoint
    if point is None:
        return f"{head} did not finish, and its outcome was not recorded."
    failure = point.failure or {"cancelled": STOPPED, "blocked": NOT_RUN, "unknown": UNCONFIRMED}.get(
        point.outcome, CHECK_FAILED)
    evidence = quoted(point.evidence)
    said = f" The evidence it recorded, quoted as data: “{evidence}”." if evidence else " It recorded no evidence."
    return f"{head} failed: {spoken(failure)}.{said}"


def quoted(evidence: str) -> str:
    """Evidence as data: on one line, without quote marks that could close its quotes, at most EVIDENCE_CHARS."""
    from voice_os.llm import scrub

    line = " ".join(_QUOTES.sub("'", scrub(evidence)).split())
    return line if len(line) <= EVIDENCE_CHARS else line[:EVIDENCE_CHARS].rsplit(" ", 1)[0] + " …"


def _short(words: str, most: int = 160) -> str:
    line = " ".join(words.split())
    return line if len(line) <= most else line[:most + 1].rsplit(" ", 1)[0]


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


class Supervisor:
    """The actor's supervision: its TaskView, its Controls, and the hold Hooks.held reads."""

    def __init__(self, actor: Any) -> None:
        self.actor = actor
        # The run "pause the task" holds before its next step: the very task object that runs (Orchestrator.running),
        # so a later run of the same task, loaded from the store again, is never held by an old pause.
        self.hold: StoredTask | None = None
        # The id of the task last paused by voice, for "show the plan" while it is held.
        self.held = ""
        # Every read of the task in hand and what is done on it (handle) and the orchestrator's check of the hold
        # (holds) take this lock, so a step that ends while words are handled on another thread is never claimed
        # paused, and a retry never acts on a task that started running meanwhile. Reentrant: words handled on the
        # thread a step runs on (Actor.accept inside a step) take it again.
        self.lock = threading.RLock()

    def handle(self, text: str) -> str | None:
        """A supervision phrase's answer; None for any other words, and for every word while dictation is on (field,
        writer or page): then "why did it fail" or "what is left" are words to write, as before M8.3."""
        actor = self.actor
        if text not in WORDS or actor.field.drafting or actor.writer.drafting or actor.page.drafting:
            return None
        with self.lock:
            view = self.view()
            if view is None:
                return "No task of several steps is in progress or on record."
            if text in WHY:
                single = self.single_failure(view)
                if single:
                    return single
            return route(text, view, Controls(self.pause, self.retry))

    def single_failure(self, view: TaskView) -> str:
        """For "why did it fail" about the newest task on record (none in hand): when the last thing done was a single
        command that failed (its audit record is no step of that task), that failure, said as not a task's; ""."""
        orchestrator = self.actor.orchestrator
        if orchestrator.running is not None or orchestrator.waiting_task is not None:
            return ""
        records = self.actor.runtime.audit.records
        last = records[-1] if records else None
        if last is None or classify(last) in {Outcome.SUCCEEDED, Outcome.WAITING}:
            return ""
        if str(last.get("action_id") or "").startswith(f"{view.task_id}:"):
            return ""
        return ("The last command was a single command, not a step of a task of several steps: "
                f"{self.actor.runtime.audit.last_failure()}")

    def history(self) -> str:
        """"Task history": the three newest tasks of several steps, each with its state and how many steps are done."""
        tasks = self.actor.tasks.recent(3)
        if not tasks:
            return "There are no tasks of several steps on record."
        parts = []
        for task in tasks:
            done = sum(1 for state in task.step_states if state == "verified")
            status = task.status.replace("_", " ")
            parts.append(f"{task.goal}: {status}, {done} of {len(task.steps)} steps done")
        return "Most recent first. " + ". ".join(parts) + "."

    def view(self) -> TaskView | None:
        """The task in hand (running, or waiting for an approve), else the newest one on record."""
        orchestrator = self.actor.orchestrator
        if orchestrator.running is not None:
            return TaskView.of(orchestrator.running, running=True)
        if orchestrator.waiting_task is not None:
            return TaskView.of(orchestrator.waiting_task, waiting=orchestrator.waiting_index)
        recent = self.actor.tasks.recent(1)
        return TaskView.of(recent[0]) if recent else None

    def plan_in_hand(self) -> str:
        """"Show the plan" while a task of several steps runs, waits, or was paused by voice: its whole plan; ""."""
        orchestrator = self.actor.orchestrator
        if orchestrator.running is None and orchestrator.waiting_task is None:
            held = self.actor.tasks.get(self.held) if self.held else None
            return plan_line(TaskView.of(held)) if held is not None and held.status == "interrupted" else ""
        view = self.view()
        return plan_line(view) if view is not None else ""

    def holds(self, task: StoredTask) -> bool:
        """Hooks.held: True once, before the next step of the run "pause the task" holds."""
        with self.lock:
            if self.hold is None or task is not self.hold:
                return False
            self.hold = None
            self.held = task.task_id
            return True

    def pause(self, view: TaskView) -> str:
        actor = self.actor
        orchestrator = actor.orchestrator
        goal = _short(view.goal)
        if view.source == "autopilot":
            return ("That is a round of a plan; the window's Pause holds a plan. Say cancel the task to end it, or "
                    "continue the plan.")
        running = orchestrator.running
        if running is not None and running.task_id == view.task_id:
            # Read again under the lock: a view that said running for a step that has ended since holds nothing.
            self.hold = running
            step = view.next
            now = f" after step {step.number}, {step.words}, which runs now" if step is not None else ""
            return (f"I will pause the task {goal}{now}: it finishes and is checked first, and nothing after it "
                    "starts until you say resume the task. The microphone stays on.")
        waiting = orchestrator.waiting_task
        if waiting is not None and waiting.task_id == view.task_id:
            # The step's own request is withdrawn, current or not, so no "approve" said now runs the step it asked
            # about; one that cannot be withdrawn leaves the task as it is (never a pending action outside its task).
            asked = orchestrator.waiting_request
            if asked is not None:
                actor._refuse(asked)
            if self._live(asked):
                return ("I could not withdraw the approval this task waits for, so I did not pause it. Say reject "
                        "to refuse it.")
            index = orchestrator.waiting_index
            orchestrator.hold_waiting()
            self.held = view.task_id
            return (f"Paused the task {goal} at step {index + 1}, {waiting.steps[index]}. It was waiting for your "
                    "approval; that request is withdrawn, so approve runs nothing of it now. Say resume the task to "
                    "go on; that step asks its approval again when it runs. The microphone stays on.")
        if view.running:
            # The step ended between the view and now: answer from the task as it is now.
            stored = actor.tasks.get(view.task_id)
            view = TaskView.of(stored) if stored is not None else view
        step = view.next
        if view.status == "interrupted" and step is not None:
            return (f"The task {goal} is already paused before step {step.number}, {step.words}. Say resume the task "
                    "to go on.")
        status = view.status.replace("_", " ")
        return f"The task {goal} is {status}, not running, so there is nothing to pause."

    def retry(self, view: TaskView) -> str:
        """Ask to retry the failed step of the newest task that stopped part way, after a check that it did not
        happen; never run here, and never a step that may have happened without a way to tell."""
        actor = self.actor
        if actor.orchestrator.running is not None:
            return "A step runs now; I retry nothing while it runs. Say pause the task first."
        if actor.runtime.pending is not None or actor.confirm_wait is not None:
            return "Say approve or reject first."
        task = actor.tasks.resumable()
        if task is None:
            return "No task on record has a failed step to retry."
        index = task.next_index()
        state = task.step_states[index]
        goal = _short(task.goal)
        if state not in {"failed", "running"}:
            return (f"No step of the task {goal} failed. Next is step {index + 1}, {task.steps[index]}: say resume "
                    "the task to go on.")
        if task.source == "autopilot":
            return "That step belongs to a plan: say continue the plan, and the plan tries it again if it can."
        refused = actor.orchestrator.resumable(task, index)
        if refused:
            return f"I cannot retry step {index + 1} of {goal}. {refused}"
        plan = self.check(task, index)
        total = len(task.steps)
        question = [f"Task: {goal}.", *plan.lines]
        spec = task.specs[index] if index < len(task.specs) else None
        if plan.start == index and spec is not None and spec.tier >= 2:
            question.append(f"It is a step of tier {spec.tier}: it asks {APPROVALS[spec.tier].replace('_', ' ')} "
                            "itself when it runs.")
        question.append(f"Say approve to run step {index + 1} again, then the rest, or reject." if plan.start == index
                        else f"Say approve to go on from step {plan.start + 1}, or reject." if plan.start < total
                        else "Say approve to finish the task, or reject.")
        return str(actor.long.ask_go_on(task, plan, " ".join(question)))

    def check(self, task: StoredTask, index: int) -> Resumption:
        """Whether the failed step at ``index`` happened, and so how the retry goes on. Nothing changes here."""
        step = task.steps[index]
        spec = task.specs[index] if index < len(task.specs) else None
        point = task.results[index] if index < len(task.results) else None
        head = f"Step {index + 1}, {step},"
        after = (f" Next is step {index + 2}, {task.steps[index + 1]}." if index + 1 < len(task.steps)
                 else " No step is left after it.")
        probe = PROBES.get(spec.capability) if spec is not None else None
        happened, seen = probe(spec.capability, dict(spec.arguments), self.actor.runtime) \
            if probe is not None and spec is not None else (None, "")
        if happened:
            # REQ-P8-003.5: the effect is present, so the step is verified (a "found" confirmation), not run again.
            return Resumption(index + 1, index, True, (f"{head} did not finish, but its effect is there now: {seen}. "
                                                       f"I will not run it again.{after}",), "verified")
        if happened is False:
            return Resumption(index, -1, False, (f"{head} did not happen: {seen}. So it is safe to run again.",))
        if point is not None and point.outcome in {"failed", "blocked"} and task.step_states[index] == "failed":
            why = spoken(point.failure) or "its own check found the effect missing"
            return Resumption(index, -1, False, (f"{head} failed: {why}. It did not take effect, so it is safe to run "
                                                 "again.",))
        if spec is not None and spec.tier == 0 and spec.idempotent:
            return Resumption(index, -1, False, (f"{head} may have happened. It only reads, so it is safe to run "
                                                 "again.",))
        return Resumption(index + 1, index, False, (f"{head} may have happened, and I cannot check it, so I will not "
                                                    f"run it again; check it yourself.{after}",))

    def _live(self, request: Any) -> bool:
        """True while ``request`` can still be granted: the runtime's step or a form's fill or submit still waits on
        it, or the broker still has it as current."""
        actor = self.actor
        if request is None:
            return actor.runtime.pending is not None or actor.forms.pending is not None or actor.confirm_wait is not None
        return ((actor.runtime.pending is not None and request is actor.runtime.ticket)
                or (actor.forms.pending is not None and request is actor.forms.fill_ticket)
                or (bool(actor.forms.submit_pid) and request is actor.forms.submit_ticket)
                or request is actor.approvals.current)
