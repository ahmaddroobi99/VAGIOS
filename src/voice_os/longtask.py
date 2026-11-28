"""Long tasks (Phase 11): a task of several steps with a step and time budget of its own, a checkpoint after each
verified step, a spoken progress report, and resume after a restart without repeating a verified step.

Said as "long task within thirty minutes and twenty steps, make a folder called alpha in my documents folder, then
…": the words after "long task" may give the budget (a number of steps, minutes or hours, in any order; by default
twice as many steps as were said, at most MAX_LONG_STEPS, and DEFAULT_SECONDS), and the rest are the steps, split as
any sentence of several commands is (voice_os.agent.split_steps). The task runs through the orchestrator
(voice_os.orchestrator) like any other, from its stored ActionSpecs, with every step's own permission check: a step
of tier 2 or 3 still asks "approve" or "approve submit" when it is its turn. The budget only stops work; it never
approves anything.

The budget (voice_os.taskstore.Budget, kept in tasks.sqlite3) counts each step that ran and the seconds it ran,
measured by the orchestrator's clock within a session and added up across restarts, so time Voice OS was not running
does not count. Before every step, and before a resume, a spent budget stops the task (cancelled: nothing more of it
runs) and says why.

Every step of every task gets its data checkpoint after it ran (voice_os.taskstore.StepCheckpoint, Phase 8: its
outcome, evidence and what it produced). For every verified step a confirmation is also written before the next one
starts (voice_os.taskstore.Confirmation): the step's capability, its spec's digest, how it was confirmed and when.
Never what was said or read.

"How far along are you" (PROGRESS) says, for the task in hand, or else the newest one on record: how many steps are
done, when the last was confirmed, what the next step is or what it waits for, and what the budget has used.

Resume after a restart ("resume the task", with its approve as before): verified steps are never run again. A step a
restart cut off while it ran may have happened. For a long task it is never run again without a check that it did
not: a step whose effect can be looked at (PROBES: a folder or file it makes) is looked at; there, it is reported as
done (a "found" confirmation) and the task goes on after it; not there, it runs again. A step that only reads (tier 0
and idempotent) runs again. Any other is reported, not repeated: the task goes on after it once the person has
checked it and said approve. An ordinary task keeps its earlier offer (check it first, then approve runs it again,
and a step of tier 2 or 3 asks its own approval then).
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from voice_os import questions
from voice_os.agent import is_step, split_steps
from voice_os.controls import spoken_number
from voice_os.makefiles import already_made
from voice_os.parse import PROGRESS_PHRASES, strip_aios
from voice_os.taskstore import Budget, Confirmation, StoredTask, forget_question

MAX_LONG_STEPS = 30
MAX_LONG_SECONDS = 8 * 3600
DEFAULT_SECONDS = 30 * 60
PROGRESS = frozenset(PROGRESS_PHRASES)
# The actor's own questions that run or resume a task or a plan: "cancel the task" refuses them with it.
TASK_QUESTIONS = frozenset({"resume_task", "resume_plan", "run_plan"})
_START = re.compile(r"^(?:please )?(?:start |run |begin |do )?(?:a |this as a |as a )?long task\b ?(?P<rest>.*)$")
_CONNECT = frozenset({"for", "within", "in", "up", "to", "at", "most", "of", "with", "and", "a", "budget", "then",
                      "taking", "no", "more", "than", "over", "under", "that", "do", "max", "maximum"})
_UNITS = {"minute": 60, "minutes": 60, "hour": 3600, "hours": 3600, "step": 0, "steps": 0}
# A check of whether a step a restart cut off had happened, by capability: (True, what was seen) when its effect is
# there, (False, …) when it is not, (None, "") when it cannot be told. Each looks only; nothing is changed.
PROBES: dict[str, Callable[[str, dict[str, str], Any], tuple[bool | None, str]]] = {
    "create_folder": already_made,
    "create_file": already_made,
}


@dataclass(frozen=True)
class LongRequest:
    """A long task as said: its steps and its budget."""

    steps: tuple[str, ...]
    budget: Budget


@dataclass(frozen=True)
class Resumption:
    """How a stored task goes on: the step it runs from, the step a restart cut off that is not run again (-1 for
    none) and whether a check found it had happened, and what is said about it. ``mark``: the state the step left
    out gets ("skipped" for a resume; "verified" for a retry whose check found its effect, REQ-P8-003.5)."""

    start: int
    skip: int
    found: bool
    lines: tuple[str, ...]
    mark: str = "skipped"


def understand(text: str) -> LongRequest | str | None:
    """A long task from its words, why they are not one (a whole sentence), or None when they do not start one."""
    found = _START.match(text)
    if found is None:
        return None
    tokens = found.group("rest").split()
    said_steps: int | None = None
    said_seconds: int | None = None
    at = 0
    while at < len(tokens):
        length = _limit_at(tokens, at)
        if length:
            number = spoken_number(" ".join(tokens[at:at + length - 1])) or 0
            unit = tokens[at + length - 1]
            if _UNITS[unit]:
                said_seconds = number * _UNITS[unit]
            else:
                said_steps = number
            at += length
        elif tokens[at] in _CONNECT:
            at += 1
        else:
            break
    rest = " ".join(tokens[at:])
    if not rest:
        return "Say the steps of the long task after the words long task."
    steps = split_steps(rest)
    if len(steps) == 1 and not is_step(steps[0]):
        return f"I did not find the steps in {rest}. Say them as commands, one after another."
    count = said_steps if said_steps is not None else min(MAX_LONG_STEPS, 2 * len(steps))
    if not 1 <= count <= MAX_LONG_STEPS:
        return f"A long task's budget is at most {MAX_LONG_STEPS} steps. Nothing ran."
    seconds = said_seconds if said_seconds is not None else DEFAULT_SECONDS
    if not 60 <= seconds <= MAX_LONG_SECONDS:
        return f"A long task's time budget is from one minute to {MAX_LONG_SECONDS // 3600} hours. Nothing ran."
    return LongRequest(tuple(steps), Budget(count, float(seconds)))


def _limit_at(tokens: list[str], at: int) -> int:
    """How many tokens from ``at`` say one limit ("twenty steps", "forty five minutes"); 0 when none do."""
    for size in (3, 2, 1):
        unit = at + size
        if unit < len(tokens) and tokens[unit] in _UNITS:
            number = spoken_number(" ".join(tokens[at:unit]))
            if number is not None and number > 0:
                return size + 1
    return 0


def spent(budget: Budget) -> str:
    """Why ``budget`` stops its task now (a clause), or "" while it has room."""
    if budget.stopped:
        return budget.stopped
    if budget.used_steps >= budget.steps:
        return f"its budget of {_count(budget.steps, 'step')} is used up"
    if budget.used_seconds >= budget.seconds:
        return f"its time budget of {amount(budget.seconds)} is used up"
    return ""


def plan_resume(task: StoredTask, ctx: Any) -> Resumption:
    """How a long task goes on after a restart: from its first step that is not verified, after checking a step that
    may have happened (PROBES). Nothing runs or changes here."""
    index = task.next_index()
    step = task.steps[index]
    if task.step_states[index] != "running":
        return Resumption(index, -1, False, (f"Next is step {index + 1}, {step}.",))
    spec = task.specs[index] if index < len(task.specs) else None
    probe = PROBES.get(spec.capability) if spec is not None else None
    happened, seen = probe(spec.capability, dict(spec.arguments), ctx) if probe is not None and spec is not None \
        else (None, "")
    head = f"Step {index + 1}, {step}, was running when it stopped"
    after = (f" Next is step {index + 2}, {task.steps[index + 1]}." if index + 1 < len(task.steps)
             else " No step is left after it.")
    if happened is False:
        return Resumption(index, -1, False, (f"{head}, and it did not happen: {seen}. So I run it again.",))
    if happened:
        return Resumption(index + 1, index, True, (f"{head}, and it had happened: {seen}. I will not run it again.{after}",))
    if spec is not None and spec.tier == 0 and spec.idempotent:
        return Resumption(index, -1, False, (f"{head} and may have happened. It only reads, so it is safe to repeat, "
                                             "and I run it again.",))
    return Resumption(index + 1, index, False, (f"{head} and may have happened. I cannot check it, so I will not run it "
                                                f"again; check it yourself.{after}",))


def progress_line(task: StoredTask, budget: Budget | None, points: list[Confirmation], now: float, waiting: int = -1,
                  running: bool = False) -> str:
    """The spoken progress of ``task``: steps done, the last confirmation's age, where it is, and its budget."""
    total = len(task.steps)
    # A found confirmation counts only for a step that was not run again (skipped), as the resume offer sees it.
    found = {point.index for point in points if point.how == "found" and point.index < total
             and task.step_states[point.index] == "skipped"}
    done = sum(1 for state in task.step_states if state == "verified") + len(found)
    parts = [f"Task: {_short(task.goal)}.", f"{done} of {total} steps are done."]
    if points:
        parts.append(f"The last one was confirmed {ago(now - max(point.at for point in points))}.")
    index = task.next_index()
    stopped = spent(budget) if budget is not None else ""
    if task.status == "completed":
        parts.append("It is finished.")
    elif waiting >= 0 or task.status == "awaiting_approval":
        at = waiting if waiting >= 0 else min(index, total - 1)
        parts.append(f"Step {at + 1}, {task.steps[at]}, is waiting for your approval.")
    elif stopped and not running:
        # Spent, whether or not a resume has ended it yet: it never goes on.
        parts.append(f"It stopped because {stopped}, so nothing more of it runs.")
    elif task.status == "cancelled":
        parts.append("It was cancelled.")
    elif index < total and (running or task.status in {"created", "planned", "running", "verifying"}):
        parts.append(f"Step {index + 1}, {task.steps[index]}, is running now.")
    elif index < total and task.step_states[index] == "running":
        parts.append(f"It stopped while step {index + 1}, {task.steps[index]}, was running, so that step may have "
                     "happened, and I check it before going on. Say resume the task to go on.")
    elif index < total and task.status == "interrupted":
        parts.append(f"It is on hold before step {index + 1}, {task.steps[index]}. Say resume the task to go on.")
    elif index < total:
        parts.append(f"It stopped at step {index + 1}, {task.steps[index]}.")
    passed = sum(1 for number, state in enumerate(task.step_states) if state == "skipped" and number not in found)
    if passed and task.source == "long":
        parts.append(f"{_count(passed, 'step')} may have happened and {'was' if passed == 1 else 'were'} not run again.")
    if budget is not None:
        parts.append(f"Budget used: {budget.used_steps} of {_count(budget.steps, 'step')} and "
                     f"{amount(budget.used_seconds)} of {amount(budget.seconds)}.")
    return " ".join(parts)


def amount(seconds: float) -> str:
    """A length of time in words: "less than a minute", "12 minutes", "2 hours"."""
    if seconds < 60:
        return "less than a minute"
    minutes = int(seconds // 60)
    if minutes % 60 == 0:
        return _count(minutes // 60, "hour")
    return _count(minutes, "minute")


def ago(seconds: float) -> str:
    return "just now" if seconds < 60 else f"{amount(seconds)} ago"


def _short(words: str, most: int = 160) -> str:
    """``words`` on one line, cut after the last whole word that fits in ``most`` characters."""
    line = " ".join(words.split())
    return line if len(line) <= most else line[:most + 1].rsplit(" ", 1)[0]


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


class LongTasks:
    """The actor's long tasks: the orchestrator's budget and confirmation hooks, "long task …", "how far along are
    you", and "resume the task" (the offer the actor asks, with its approve)."""

    def __init__(self, actor: Any, wall: Callable[[], float] = time.time) -> None:
        self.actor = actor
        self.wall = wall
        # The task store, for "export my task history" (voice_os.taskexport, a pack: its run is given the runtime).
        runtime = getattr(actor, "runtime", None)
        if runtime is not None:
            runtime.task_store = actor.tasks

    def budget(self, task: StoredTask, _index: int) -> str | None:
        """Hooks.budget: None for a task with no budget, "" while it has room, or why it stops (kept with it)."""
        store = self.actor.tasks
        kept = store.budget(task.task_id)
        if kept is None:
            return None
        why = spent(kept)
        if why and not kept.stopped:
            store.set_budget(task.task_id, replace(kept, stopped=why))
        return why

    def begins(self, task: StoredTask, _index: int) -> None:
        """Hooks.begins: one more step goes on the task's budget, on disk before the step can have any effect."""
        store = self.actor.tasks
        kept = store.budget(task.task_id)
        if kept is not None:
            store.set_budget(task.task_id, replace(kept, used_steps=kept.used_steps + 1))

    def ran(self, task: StoredTask, _index: int, seconds: float) -> None:
        """Hooks.ran: the seconds a step's run (or its approved run) took go on the task's budget."""
        store = self.actor.tasks
        kept = store.budget(task.task_id)
        if kept is not None:
            store.set_budget(task.task_id, replace(kept, used_seconds=kept.used_seconds + max(0.0, seconds)))

    def marked(self, task: StoredTask, index: int, state: str,
               then: Callable[[str, int, str], None] = lambda _task, _index, _state: None) -> None:
        """Hooks.marked: a verified step's confirmation, written before the next step starts; then ``then`` (the task's
        id, the step's index, the state), what shows the task's progress (voice_os.autopilot.Autopilot.track)."""
        if state == "verified":
            self._confirm(task, index)
        then(task.task_id, index, state)

    def _confirm(self, task: StoredTask, index: int) -> None:
        spec = task.specs[index] if index < len(task.specs) else None
        self.actor.tasks.confirm(task.task_id, Confirmation(
            index, spec.capability if spec is not None else "", spec.digest() if spec is not None else "", "verified",
            self.wall()))

    def handle(self, text: str) -> str | None:
        """"How far along are you" and "long task …"; None for any other words."""
        if text in PROGRESS:
            return self.progress()
        # The name in front ("AIOS, long task …") is dropped as for any command (voice_os.parse.strip_aios).
        request = understand(strip_aios(text, accept=lambda rest: _START.match(rest) is not None))
        if request is None:
            return None
        if isinstance(request, str):
            return request
        actor = self.actor
        if actor.agent_steps:
            return "A long task starts on its own, not as a step of another task. Nothing ran."
        if actor.runtime.pending is not None:
            return "Say approve or reject first."
        steps = list(request.steps)
        said = actor._orchestrated(lambda: actor.orchestrator.start(
            " ".join(steps), steps, source="long", budget=request.budget, most=MAX_LONG_STEPS), steps)
        budget = request.budget
        return f"Long task, with a budget of {_count(budget.steps, 'step')} and {amount(budget.seconds)}. {said}"

    def progress(self) -> str:
        actor = self.actor
        orchestrator = actor.orchestrator
        task = orchestrator.running or orchestrator.waiting_task
        if task is None:
            recent = actor.tasks.recent(1)
            if not recent:
                return "No task of several steps is in progress or on record."
            task = recent[0]
        waiting = orchestrator.waiting_index if task is orchestrator.waiting_task else -1
        return progress_line(task, actor.tasks.budget(task.task_id), actor.tasks.confirmations(task.task_id),
                             self.wall(), waiting, task is orchestrator.running)

    def offer_resume(self) -> str:
        """"resume the task": what is done and how it goes on, then one approve (Actor._ask_confirm) to go on."""
        actor = self.actor
        store = actor.tasks
        task = store.resumable()
        if task is None:
            return "There is no interrupted task to resume."
        index = task.next_index()
        refused = actor.orchestrator.resumable(task, index)
        if refused:
            return f"I cannot resume {task.goal}. {refused}"
        total = len(task.steps)
        if store.budget(task.task_id) is not None:
            plan = plan_resume(task, actor.runtime)
        elif task.step_states[index] == "running":
            plan = Resumption(index, -1, False, (f"Step {index + 1}, {task.steps[index]}, was running when it stopped "
                                                 "and may have happened; check it first.",))
        else:
            plan = Resumption(index, -1, False, (f"Next is step {index + 1}, {task.steps[index]}.",))
        lines = [f"Task: {task.goal}. {index} of {total} steps are done.", *plan.lines]
        now = actor._screen_note()
        if task.screen and now and now != task.screen:
            lines.append(f"The screen changed since then: it was {task.screen}, now {now}.")
        lines.append(f"Say approve to continue from step {plan.start + 1}, or reject." if plan.start < total
                     else "Say approve to finish the task, or reject.")
        return self.ask_go_on(task, plan, " ".join(lines))

    def offer_forget(self) -> str:
        """"forget my task history": deleting stored data is tier 3, bound to the tasks counted now (a task stored later
        is kept). Read-only and dry-run mode delete nothing and ask nothing (F1, 2026-11-13)."""
        actor = self.actor
        ids = actor.tasks.ids()
        if not ids:
            return "There is no stored task to forget."
        kept = f"{len(ids)} stored task{'s' if len(ids) != 1 else ''}"
        # The gateway decides and records the refusal; the words stay these (the auth review's M-3, E4).
        if actor.runtime.read_only:
            return questions.refused(actor, "forget_tasks", {"tasks": ids},
                                     f"I am in read-only mode, so I kept the {kept}. Nothing was deleted.")
        if actor.dry_run:
            return questions.refused(actor, "forget_tasks", {"tasks": ids},
                                     f"I would delete {kept}. This is a dry run, so nothing was deleted.")
        return str(actor._ask_confirm(forget_question(len(ids)), lambda: f"Deleted {actor.tasks.forget(ids)} stored tasks. "
                                      "The audit log is kept.", "forget_tasks", {"tasks": ids}))

    def cancel_task(self) -> str:
        """"cancel the task": the task in hand ends, never an older stored one while one is in hand.

        In hand, in this order: a task or plan one of the actor's own questions offers to run or resume, a task whose
        step waits for its approve (and the plan that round belongs to), a plan Pause holds or a step of it waits on.
        The request that waits for it is refused, so a later "approve" runs nothing of it; a plan is dropped with its
        file (state/autopilot.json) and its last round; the stored task ends cancelled. With nothing in hand, the
        newest task that stopped part way (the one "resume the task" offers) is cancelled. Moved out of
        voice_os.ptt (Actor._cancel_task), which must not grow (tests/test_size_budget.py).
        """
        actor = self.actor
        held = actor.confirm_ticket
        question, arguments = (held[1], held[2]) if held is not None else ("", {})
        waiting = actor.orchestrator.waiting_task
        last = actor.autopilot.last
        task: Any = None
        plan: Any = None
        goal = ""
        if question == "resume_task":
            task = actor.tasks.get(str(arguments.get("task", "")))
        elif question == "run_plan" and "goal" in arguments:
            # The local model's plan, not stored before its approve.
            goal = str(arguments["goal"])
        elif question in {"run_plan", "resume_plan"}:
            plan = last if last is not None and last.state not in {"completed", "failed", "cancelled"} else None
        elif waiting is not None:
            task = waiting
            paused = actor.autopilot.paused
            plan = paused if paused is not None and waiting.task_id.startswith(f"{paused.task_id}-") else None
        else:
            plan = actor.autopilot.paused or actor.autopilot.held
            if plan is None and actor._plan_to_resume():
                # A plan kept on disk over a restart: the task "resume the task" would go on with.
                plan = actor.autopilot.restore()
        if task is None and plan is None and not goal:
            task = actor.tasks.resumable()
            if task is None:
                return "There is no unfinished task to cancel."
            actor.tasks.move(task, "cancelled")
            return f"Cancelled the task {task.goal}. Nothing more of it will run."
        ours = waiting is not None and ((task is not None and waiting.task_id == task.task_id)
                                        or (plan is not None and waiting.task_id.startswith(f"{plan.task_id}-")))
        asked = actor.approvals.current
        if asked is not None and ((held is not None and asked is held[0] and question in TASK_QUESTIONS)
                                  or (ours and asked is actor.orchestrator.waiting_request)):
            # A later "approve" runs nothing of the task: its step's request, or the question that offers it, is gone.
            actor._refuse(asked)
        if ours:
            actor.orchestrator.stop_waiting()
        if plan is not None:
            goal = plan.goal
            latest = actor.tasks.get(f"{plan.task_id}-{plan.runs}") if plan.runs else None
            actor.autopilot.drop()
            if plan.state not in {"completed", "failed"}:
                plan.state = "cancelled"
            # The plan's last round is not offered on its own by "resume the task" afterwards.
            if latest is not None and latest.status not in {"completed", "cancelled"}:
                actor.tasks.move(latest, "cancelled", actor._screen_note())
        if task is not None:
            goal = goal or task.goal
            stored = actor.tasks.get(task.task_id)
            if stored is not None and stored.status not in {"completed", "cancelled"}:
                actor.tasks.move(stored, "cancelled", actor._screen_note())
        return f"Cancelled the task {goal}. Nothing more of it will run."


    def ask_go_on(self, task: StoredTask, plan: Resumption, question: str) -> str:
        """Ask ``question`` (Actor._ask_confirm, its tier from the owner table); its approve goes on with ``task`` as ``plan`` says (go_on).
        The approve is the question's own: a step of tier 2 or 3 still asks its approval when it runs."""
        return str(self.actor._ask_confirm(question, lambda: self.go_on(task, plan), "resume_task",
                                           {"task": task.task_id, "from": plan.start, "steps": task.steps}))

    def go_on(self, task: StoredTask, plan: Resumption) -> str:
        """After the approve: the step ``plan`` leaves out is marked skipped (with a "found" confirmation when its
        check found it done), then the task runs from ``plan.start``, or ends completed when nothing is left."""
        actor = self.actor
        store = actor.tasks
        total = len(task.steps)
        # The approved resume: only inside it may the task and its step leave interrupted or failed (TaskStore.resuming).
        with store.resuming(task.task_id):
            if plan.skip >= 0:
                # Not run again: found done by its check, or left to the person, who checked it and said approve.
                store.mark_step(task, plan.skip, plan.mark)
                if plan.found:
                    spec = task.specs[plan.skip] if plan.skip < len(task.specs) else None
                    store.confirm(task.task_id, Confirmation(plan.skip, spec.capability if spec else "",
                                                              spec.digest() if spec else "", "found", self.wall()))
            if plan.start >= total:
                store.move(task, "completed", actor._screen_note())
                return f"Done: {task.goal}. Nothing else was left to run."
            return str(actor._orchestrated(lambda: actor.orchestrator.run(task, plan.start), task.steps, plan.start))
