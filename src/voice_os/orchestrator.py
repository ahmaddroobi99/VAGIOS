"""Runs a task of several steps: one sentence with several commands, or a checked model plan.

Before anything runs, every step is planned once, into an ActionSpec
(voice_os.contracts; Hooks.spec): a step the fixed planner refuses, cannot
map to a registered capability with valid arguments, or that is tier 4
refuses the whole task, and the specs and tiers of the others are stored with
it. A plan's steps come with their specs, made when the plan was checked. A
resumed task keeps its stored specs, each checked against the registry again
(Hooks.stale): one that no longer matches refuses the task; a step stored
without one is planned now, once. Each step then runs from its stored spec,
handed to the runtime (Hooks.hand), never planned again from its words, and
takes the normal path (its own permission check, verification and audit
records); its outcome comes from those records (voice_os.contracts).
The task moves created → planned → running → verifying → completed, or to
awaiting_approval, failed or cancelled, and every move is written to the
task store first, so a crash leaves an interrupted task, not a guess. The
run ends at the first step that fails, cannot be confirmed, waits for
approval, starts dictation, or is stopped. When the person has paused (the
window's Pause), it holds before the next step: that step does not run and
is not failed, and the task is left interrupted, so "resume the task" (or a
plan's "continue the plan") goes on from it. A step that may have happened
unconfirmed is never repeated. Limits: MAX_STEPS steps, MAX_SECONDS in all,
and no command more than MAX_REPEATS times in one task. A long task
(voice_os.longtask) has a budget of its own instead of MAX_STEPS and
MAX_SECONDS (Hooks.budget), checked before every step and before a resume;
a budget only stops work, and never stands in for a step's approval.

Plan validation (Phase 8 M8.2, plan_problem) refuses the whole task before
anything runs when a step needs a step that does not come after it ran (a
dependency on itself, a later step or none), states a permission its tier
does not give, or declares no verification (no check, no level, no expected
outcome). After each step ran, its checkpoint (voice_os.taskstore
.StepCheckpoint: outcome, evidence and what it produced, read from
Hooks.observed) is written to the task store.

Supervision and recovery (Phase 8 M8.3): "pause the task" (voice_os.supervise) holds the task in hand before its
next step (Hooks.held), as the window's Pause does, but without pausing the microphone: the step in flight finishes
and is checked, the next one does not start and is not failed, and the task is left interrupted for "resume the
task". A paused task that waited for an approve is held with its request withdrawn (hold_waiting). A step that failed
is tried again only as voice_os.recovery decides by its failure class (the class is kept in its checkpoint): an
idempotent step of tier 0 or 1 whose class passes by itself, after a short wait Stop ends, within a small fixed
budget. That budget only stops work; it never approves a step.
"""

from __future__ import annotations

import time
import uuid
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from voice_os import recovery
from voice_os.contracts import (APPROVALS, STOPPED_PART_WAY, VERIFY_LEVELS, ActionResult, ActionSpec, Outcome,
                                result_from_records)
from voice_os.snapshot import ContextSnapshot
from voice_os.taskstore import Budget, StepCheckpoint, StoredTask, TaskStore

MAX_STEPS = 10
MAX_SECONDS = 300.0
MAX_REPEATS = 3


@dataclass
class Hooks:
    """What the orchestrator needs from the actor; every piece is passed in, so tests use plain functions."""

    run: Callable[[str], tuple[str, list[dict[str, Any]]]]
    cancelled: Callable[[], bool]
    waiting: Callable[[], bool]
    drafting: Callable[[], bool]
    screen: Callable[[], str] = lambda: ""
    announce: Callable[[str], None] = lambda _line: None
    # A step's tier, or why it cannot run (a full sentence); called for every step before the first runs.
    check: Callable[[str], tuple[int, str]] = lambda _step: (0, "")
    # The approval request that waits now (voice_os.approvals.Broker.current), asked when a step starts waiting.
    asked: Callable[[], Any] = lambda: None
    # True while the person has paused (the window's Pause): the task holds before its next step.
    paused: Callable[[], bool] = lambda: False
    # True when the person said "pause the task" for this task (voice_os.supervise.Supervisor.holds): it holds before
    # its next step as for ``paused``, and the microphone stays on.
    held: Callable[[StoredTask], bool] = lambda _task: False
    # A step's state was just written to the task store (the task, the step's index, the state): what shows a task's
    # progress (the autopilot's checklist, "what are you doing") follows the step in hand.
    marked: Callable[[StoredTask, int, str], None] = lambda _task, _index, _state: None
    # A step's ActionSpec, made once from its words before the task starts (voice_os.runtime.Runtime.spec_for): the
    # spec, why the step cannot run (a whole sentence), or None for the actor's own phrases (dictation, follow-ups),
    # which have no capability yet and are checked when they run. Without it (tests with plain functions) steps are
    # checked by ``check`` and run by their words.
    spec: Callable[[str], ActionSpec | str | None] | None = None
    # Why a stored spec may not run now (the registry no longer matches its capability, arguments or tier), or "".
    stale: Callable[[ActionSpec], str] = lambda _spec: ""
    # The stored spec of the step about to run, then None once it ran: the runtime runs that spec instead of planning
    # the step's words again (voice_os.runtime.Runtime.hold).
    hand: Callable[[ActionSpec | None], None] = lambda _spec: None
    # The desktop after a step ran (voice_os.runtime.Runtime.observed), for its checkpoint; None when not read.
    observed: Callable[[], ContextSnapshot | None] = lambda: None
    # Before each step (the task, the step's index): None for a task with no budget of its own (MAX_SECONDS applies),
    # "" while its budget has room, or why the budget stops it (a clause such as "its budget of 5 steps is used up").
    budget: Callable[[StoredTask, int], str | None] = lambda _task, _index: None
    # A step is about to run (the task, the step's index): written before it can have any effect, so a step a crash
    # cuts off still counts against a long task's budget.
    begins: Callable[[StoredTask, int], None] = lambda _task, _index: None
    # A step's run ended, or its approved run did (the task, the step's index, the seconds by the orchestrator's clock).
    ran: Callable[[StoredTask, int, float], None] = lambda _task, _index, _seconds: None


def check_limits(steps: list[str], most: int = MAX_STEPS) -> str:
    """Why a list of steps is refused before anything runs, or ""."""
    if len(steps) > most:
        return f"That is {len(steps)} steps; I run at most {most} in one task. Say fewer at a time."
    repeated = [step for step, count in Counter(steps).items() if count > MAX_REPEATS]
    if repeated:
        return f"The task repeats {repeated[0]} more than {MAX_REPEATS} times, so I did not start it."
    return ""


def plan_problem(steps: Sequence[str], specs: Sequence[ActionSpec | None],
                 needs: Sequence[Sequence[int]] = ()) -> str:
    """Why a plan may not start, as a sentence naming the step, or "". Nothing runs here.

    Dependencies: ``needs[i]`` are the step numbers (from 1) step i+1 needs; each must come before it, so a plan
    whose needs point at itself, a later step or no step (and so any cycle) is refused. Permissions: a step's
    approval is the one its tier gives (contracts.APPROVALS); the tier itself is the registry's (Hooks.spec and
    Hooks.stale). Verification: a step with a spec names the check that verifies it, the level that check reaches
    and what is true afterwards. A step with no spec (the actor's own phrase) is checked when it runs."""
    for number, step in enumerate(steps, 1):
        needed = needs[number - 1] if number <= len(needs) else ()
        late = [need for need in needed if not (isinstance(need, int) and 1 <= need < number)]
        if late:
            return (f"Step {number}, {step}: it needs step {late[0]}, which does not come before it. "
                    "I did not start the task, so nothing ran.")
        spec = specs[number - 1] if number <= len(specs) else None
        if spec is None:
            continue
        if spec.tier not in APPROVALS or spec.approval != APPROVALS[spec.tier]:
            return (f"Step {number}, {step}: its permission does not match its tier. "
                    "I did not start the task, so nothing ran.")
        if not spec.verification.strip() or spec.verify_level not in VERIFY_LEVELS or not spec.expects.strip():
            return (f"Step {number}, {step}: it declares no way to verify it. "
                    "I did not start the task, so nothing ran.")
    return ""


class Orchestrator:
    def __init__(self, hooks: Hooks, store: TaskStore, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.hooks = hooks
        self.store = store
        self.clock = clock
        # What a recovery's wait sleeps with (voice_os.recovery.wait); tests pass one that does not sleep.
        self.sleep = sleep
        # Tries again of failed steps, by task id, across the runs of one task in this session (an approval or a resume
        # goes on in a new run): voice_os.recovery.MAX_RECOVERIES is a task's, not a run's.
        self.recovered: dict[str, int] = {}
        # The task waiting for an approval of one of its steps; continued or ended by the actor.
        self.waiting_task: StoredTask | None = None
        self.waiting_index = 0
        # The request that step asked (Hooks.asked). Only an approve of this request goes on with the task: a newer
        # request supersedes it (voice_os.approvals), and the approve of that one is never this step's.
        self.waiting_request: Any = None
        # The task whose steps run now (run), so what a step leaves to remember belongs to it (voice_os.contextstore).
        self.running: StoredTask | None = None
        # When the waiting step's approved run began (approving), for its seconds (after_approval); None otherwise.
        self.approved_at: float | None = None
        # Each step's reply and the capabilities its records name, in the order they ran, since the last start or
        # approval: voice_os.consent labels a round's reply step by step from them (GATE-2 fix round 2, B1's D6).
        self.replies: list[tuple[str, tuple[str, ...]]] = []

    def validate(self, steps: list[str], first: int = 0, given: Sequence[ActionSpec | None] = (),
                 needs: Sequence[Sequence[int]] = ()) -> tuple[list[int], list[ActionSpec | None], str]:
        """Every step's tier and ActionSpec, and why the task may not start ("" when it may). Nothing runs here.

        From step ``first`` on, a step with a spec ``given`` keeps it, checked against the registry again; any other
        is planned from its words, once (Hooks.spec, or Hooks.check without it). Steps before ``first`` are done."""
        tiers: list[int] = []
        specs: list[ActionSpec | None] = []
        for number, step in enumerate(steps, 1):
            spec = given[number - 1] if number <= len(given) else None
            tier, problem = 0, ""
            if number > first and spec is not None:
                tier, problem = spec.tier, self.hooks.stale(spec)
            elif number > first and self.hooks.spec is not None:
                made = self.hooks.spec(step)
                if isinstance(made, str):
                    problem = made
                elif made is not None:
                    spec, tier = made, made.tier
                else:
                    problem = "That step has no registered capability and must be requested as a separate command."
            elif number > first:
                tier, problem = self.hooks.check(step)
            if problem:
                return tiers, specs, f"Step {number}, {step}: {problem} I did not start the task, so nothing ran."
            tiers.append(tier)
            specs.append(spec)
        # The steps already done (before ``first``) are not judged again.
        later = [None] * first + specs[first:]
        return tiers, specs, plan_problem(steps, later, needs)

    def start(self, goal: str, steps: list[str], tiers: list[int] | None = None, source: str = "sentence",
              task_id: str = "", specs: Sequence[ActionSpec | None] = (), needs: Sequence[Sequence[int]] = (),
              budget: Budget | None = None, most: int = MAX_STEPS) -> str:
        """Plan, store and run a task. ``specs``: the steps' ActionSpecs when a checked plan made them already;
        ``needs``: for each step, the numbers of the steps it needs (plan_problem checks they come before it);
        ``budget``: a long task's own budget, stored with it before its first step (``most``: its step limit). A long
        task is validated as any other (plan_problem included)."""
        self.replies = []
        refused = check_limits(steps, most)
        if refused:
            return refused
        checked, made, refused = self.validate(steps, given=specs, needs=needs)
        if refused:
            return refused
        task_id = task_id or uuid.uuid4().hex[:12]
        task = self.store.create(task_id, goal, steps, tiers or checked, source, _stamped(task_id, made))
        if budget is not None:
            self.store.set_budget(task_id, budget)
        self.store.move(task, "planned", self.hooks.screen())
        return self.run(task, 0)

    def resumable(self, task: StoredTask, first: int) -> str:
        """Why a stored task may not go on from step ``first`` ("" when it may). Nothing runs here.

        Its stored specs are kept, each checked against the registry again: one that no longer matches refuses the
        task. A step stored without one (the actor's own phrase, or a task kept before specs were) is planned now,
        once, and keeps that spec. A spec that could not be read back refuses the task."""
        if task.unreadable:
            return f"Its stored plan cannot be used: {task.unreadable}. I did not start it, so nothing ran."
        spent = self.hooks.budget(task, first)
        if spent:
            # Ended here, as _run ends it: never offered again, and an older unfinished task can be.
            self.store.move(task, "cancelled", self.hooks.screen())
            return f"It stopped because {spent}, so nothing more of it runs."
        _tiers, specs, refused = self.validate(task.steps, first, task.specs)
        if not refused:
            task.specs = _stamped(task.task_id, specs)
        return refused

    def run(self, task: StoredTask, start: int) -> str:
        """Run ``task`` from step ``start``; the spoken summary."""
        outer, self.running = self.running, task
        try:
            return self._run(task, start)
        finally:
            self.running = outer

    def prepared(self, spec: ActionSpec) -> None:
        """Persist the actual bound action before its approval or first effect, including any contextual claim."""
        task = self.running
        if task is None or not spec.action_id:
            return
        for index, current in enumerate(task.specs):
            if current is not None and current.action_id == spec.action_id:
                task.specs[index] = spec
                task.tiers[index] = spec.tier
                self.store.move(task, task.status)
                return

    def _run(self, task: StoredTask, start: int) -> str:
        steps = task.steps
        total = len(steps)
        done: list[str] = []
        previewed = False
        began = self.clock()
        # Tries again of failed steps this task made already (voice_os.recovery.MAX_RECOVERIES).
        used = self.recovered.get(task.task_id, 0)
        self.waiting_task, self.waiting_request = None, None
        for index in range(start, total):
            step = steps[index]
            left = steps[index + 1 :]
            rest = f" I did not run: {', '.join(left)}." if left else ""
            budget = self.hooks.budget(task, index)
            if budget:
                # A long task's own budget: it stops the task here, and nothing more of it runs.
                self.store.move(task, "cancelled", self.hooks.screen())
                return " ".join([*done, f"I stopped before step {index + 1} of {total} because {budget}. I did not "
                                        f"run: {', '.join(steps[index:])}."])
            if budget is None and self.clock() - began > MAX_SECONDS:
                self.store.move(task, "failed", self.hooks.screen())
                # As a long task's budget says it: the steps done, then every step not run, this one first (WS05-D2).
                return " ".join([*done, f"I stopped before step {index + 1}: the task ran longer than "
                                        f"{int(MAX_SECONDS // 60)} minutes. I did not run: {', '.join(steps[index:])}."])
            if self.hooks.held(task):
                # "Pause the task": held as for the window's Pause, and the microphone stays on.
                self.store.move(task, "interrupted", self.hooks.screen())
                return " ".join([*done, f"Paused the task before step {index + 1} of {total}, {step}. Nothing more "
                                        "of it runs until you say resume the task."])
            if self.hooks.paused():
                # Held, not failed: this step never started, so it stays pending and the task can go on from it.
                self.store.move(task, "interrupted", self.hooks.screen())
                if task.source == "autopilot":
                    # A plan's round: the plan's own account says where the plan holds (voice_os.autopilot).
                    return " ".join(done)
                return " ".join([*done, f"Paused before step {index + 1} of {total}, {step}. Resume listening, then "
                                        "say resume the task."])
            said, records, result = self._attempt(task, index, f"Step {index + 1} of {total}: {step}.")
            tried = 0
            while result.outcome is Outcome.FAILED and task.source != "autopilot":
                # A failure that can pass by itself: the same step once more, within its class's small budget. The
                # autopilot recovers its own rounds (voice_os.autopilot), so they are never tried again here too.
                spec = task.specs[index] if index < len(task.specs) else None
                failure = recovery.classify(result)
                pause = recovery.decide(failure, spec, tried, used)
                if pause is None or self.hooks.budget(task, index):
                    break
                self.hooks.announce(f"Step {index + 1} failed: {recovery.spoken(failure)}. I try it once more in "
                                    f"{pause:g} seconds.")
                if not recovery.wait(pause, self.hooks.cancelled, self.sleep):
                    break
                tried, used = tried + 1, used + 1
                self.recovered[task.task_id] = used
                said, records, result = self._attempt(task, index, f"Step {index + 1} of {total} again: {step}.")
            if records and all(record.get("evidence") == "dry run" for record in records):
                # A dry run previews every step and runs none of them.
                self._mark(task, index, "skipped")
                done.append(said)
                previewed = True
                continue
            if records and STOPPED_PART_WAY in result.evidence:
                # Stop came while this step ran: it may have acted, so it stays "running" (may have happened), never
                # failed, and the cancelled task is not offered for resume (decision H4a of honest-outcomes).
                self.store.move(task, "cancelled", self.hooks.screen())
                return f"Stopped during step {index + 1} of {total}. It may have taken effect."
            if records and result.outcome is Outcome.UNKNOWN:
                # A timeout also trips the stop token; this was not the person saying stop. Left "running": unknown.
                self.store.move(task, "failed", self.hooks.screen())
                return f"Step {index + 1}, {step}: {said} I could not confirm it, so I stopped and will not repeat it.{rest}"
            if self.hooks.cancelled() or said == "Stopped." or result.outcome is Outcome.CANCELLED:
                self._mark(task, index, "failed")
                self.store.move(task, "cancelled", self.hooks.screen())
                return f"Stopped after {len(done) + start} of {total} steps."
            if self.hooks.waiting() or result.outcome is Outcome.WAITING:
                self._mark(task, index, "pending")
                self.store.move(task, "awaiting_approval", self.hooks.screen())
                self.waiting_task, self.waiting_index, self.waiting_request = task, index, self.hooks.asked()
                asked = f"{said} After that, I continue with: {', '.join(left)}." if left else said
                # What the steps before the question found is said too: a grep's result must not vanish behind it.
                return " ".join([*done, asked])
            if result.outcome in {Outcome.FAILED, Outcome.BLOCKED}:
                self._mark(task, index, "failed")
                self.store.move(task, "failed", self.hooks.screen())
                # A step that failed (not one refused) can be tried again once the cause is fixed; the stored task
                # resumes from it after the usual checks and a fresh approve ("resume the task", ptt._offer_resume).
                retry = (f" Once that is fixed, say resume the task to try again from step {index + 1}."
                         if left and result.outcome is Outcome.FAILED else "")
                return f"Step {index + 1}, {step}: {said}{rest}{retry}"
            if left and self.hooks.drafting():
                self._mark(task, index, "verified")
                self.store.move(task, "completed", self.hooks.screen())
                return f"{said} Dictation is on, so I did not run: {', '.join(left)}."
            if not records:
                # Nothing was recorded, so nothing proves the step happened: never reported as done.
                self._mark(task, index, "failed")
                self.store.move(task, "failed", self.hooks.screen())
                stopped = ", so I stopped" if left else ""
                return f"Step {index + 1}, {step}: {said} I could not check it{stopped}.{rest}"
            self._mark(task, index, "verified")
            done.append(said)
        if previewed:
            self.store.move(task, "cancelled", self.hooks.screen())
            return f"Dry run, {total} steps; nothing ran. " + " ".join(done)
        self.store.move(task, "completed", self.hooks.screen())
        if start:
            return f"Done, the last {total - start} of {total} steps. " + " ".join(done)
        return f"Done, {total} steps. " + " ".join(done)

    def _attempt(self, task: StoredTask, index: int, line: str) -> tuple[str, list[dict[str, Any]], ActionResult]:
        """Run step ``index`` once from its stored spec (``line`` announces it): marked running first, on the budget
        before it can have any effect, and checkpointed after. What it said, its records and its result."""
        self.hooks.announce(line)
        self.store.move(task, "running")
        self._mark(task, index, "running")
        self.hooks.begins(task, index)
        # The step runs from its stored spec, as planned; its words are not planned again.
        self.hooks.hand(task.specs[index] if index < len(task.specs) else None)
        started = self.clock()
        try:
            said, records = self.hooks.run(task.steps[index])
        finally:
            self.hooks.hand(None)
            self.hooks.ran(task, index, self.clock() - started)
        self.replies.append((said, _capabilities(records)))
        self.store.move(task, "verifying")
        result = result_from_records(records, said)
        self._checkpoint(task, index, result)
        return said, records, result

    def _checkpoint(self, task: StoredTask, index: int, result: ActionResult) -> None:
        """The step's checkpoint after it ran: its outcome, evidence, failure class (voice_os.recovery.classify) and
        the desktop it left (Hooks.observed)."""
        try:
            after = self.hooks.observed()
        except Exception:
            after = None
        self.store.checkpoint(task, index, StepCheckpoint.of(result.outcome, result.done, result.evidence, after,
                                                             failure=recovery.classify(result)))

    def _mark(self, task: StoredTask, index: int, state: str) -> None:
        """A step's state: in the task store first, then to whoever shows the task's progress (Hooks.marked)."""
        self.store.mark_step(task, index, state)
        self.hooks.marked(task, index, state)

    def approving(self) -> None:
        """The waiting step's approve is about to be tried, and its action may run now. It is marked running first,
        as run() marks every step before it runs: a crash while it runs then leaves it as may have happened, so a
        restart warns before going on and never offers it again as not started."""
        task, index = self.waiting_task, self.waiting_index
        if task is None:
            return
        self._mark(task, index, "running")
        self.store.move(task, "running")
        self.approved_at = self.clock()

    def still_waiting(self) -> None:
        """The words said did not grant the waiting step, so it did not run: it waits for its approve again."""
        task, index = self.waiting_task, self.waiting_index
        if task is None:
            return
        self._mark(task, index, "pending")
        self.store.move(task, "awaiting_approval")

    def after_approval(self, records: list[dict[str, Any]], said: str) -> str:
        """The waiting step was approved and ran: record it and go on with the rest; "" when no task was waiting."""
        task, index = self.waiting_task, self.waiting_index
        if task is None:
            return ""
        self.waiting_task, self.waiting_request = None, None
        self.replies = [(said, _capabilities(records))]
        if self.approved_at is not None:
            self.hooks.ran(task, index, self.clock() - self.approved_at)
            self.approved_at = None
        result = result_from_records(records, said)
        self._checkpoint(task, index, result)
        if result.outcome is Outcome.SUCCEEDED:
            self._mark(task, index, "verified")
            if index + 1 >= len(task.steps):
                self.store.move(task, "completed", self.hooks.screen())
                return ""
            return self.run(task, index + 1)
        if result.outcome is Outcome.WAITING:
            self.waiting_task, self.waiting_index, self.waiting_request = task, index, self.hooks.asked()
            return ""
        left = task.steps[index + 1 :]
        if records and STOPPED_PART_WAY in result.evidence:
            # Stop came while the approved step ran: as in _run, it stays "running" (may have happened) and the task is
            # cancelled, never offered for resume. Said after the approve's own reply, which says it may have acted.
            self._mark(task, index, "running")
            self.store.move(task, "cancelled", self.hooks.screen())
            named = f"That was step {index + 1} of {len(task.steps)}, {task.steps[index]}."
            return f"{named} I did not run: {', '.join(left)}." if left else named
        # It ran but could not be confirmed, so it may have happened: left "running", as run() leaves such a step, so
        # a resume warns first and the autopilot never repeats it. Recorded as failed, it was offered again as new.
        self._mark(task, index, "running" if records and result.outcome is Outcome.UNKNOWN else "failed")
        self.store.move(task, "failed", self.hooks.screen())
        return f"I did not run: {', '.join(left)}." if left else ""

    def after_question(self, granted: bool) -> str:
        """A step that asked a question of the actor's own (a job such as "fix the failing tests") was answered.

        Approved, the job ran and the step counts as done; rejected, the task ends there. "" when no task waited.
        """
        task, index = self.waiting_task, self.waiting_index
        if task is None:
            return ""
        self.waiting_task, self.waiting_request = None, None
        left = task.steps[index + 1 :]
        if not granted:
            self._mark(task, index, "skipped")
            self.store.move(task, "cancelled", self.hooks.screen())
            return f"I did not run: {', '.join(left)}." if left else ""
        self._mark(task, index, "verified")
        if not left:
            self.store.move(task, "completed", self.hooks.screen())
            return ""
        return self.run(task, index + 1)

    def hold_waiting(self) -> None:
        """"Pause the task" while its step waits for an approve: the step did not run, so it is pending again, and the
        task is held (interrupted) for "resume the task", which asks that step's approval again when it runs. The
        request it waited on is withdrawn by the actor first, so no approve said now runs it."""
        task, index = self.waiting_task, self.waiting_index
        if task is None:
            return
        self.waiting_task, self.waiting_request = None, None
        self._mark(task, index, "pending")
        self.store.move(task, "interrupted", self.hooks.screen())

    def stop_waiting(self) -> None:
        """Stop while a step waits for approval: the task ends cancelled and nothing more of it runs."""
        task = self.waiting_task
        if task is None:
            return
        self.waiting_task, self.waiting_request = None, None
        self.store.move(task, "cancelled", self.hooks.screen())

    def after_rejection(self) -> str:
        task, index = self.waiting_task, self.waiting_index
        if task is None:
            return ""
        self.waiting_task, self.waiting_request = None, None
        self._mark(task, index, "skipped")
        self.store.move(task, "cancelled", self.hooks.screen())
        left = task.steps[index + 1 :]
        return f"I did not run: {', '.join(left)}." if left else ""


def _stamped(task_id: str, specs: list[ActionSpec | None]) -> list[ActionSpec | None]:
    """Each spec with the action id of its step in this task, "<task id>:<step index>"."""
    return [None if spec is None else replace(spec, action_id=f"{task_id}:{index}") for index, spec in enumerate(specs)]


def _capabilities(records: list[dict[str, Any]]) -> tuple[str, ...]:
    """The capabilities a step's audit records name (what its reply may reveal, voice_os.consent.reply_kinds)."""
    return tuple(str(record.get("capability", "")) for record in records if isinstance(record, dict))
