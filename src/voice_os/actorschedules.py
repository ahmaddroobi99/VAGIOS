"""The actor's schedules (voice_os.schedules): made, listed and cancelled by voice, and what is due said or run.

Moved out of voice_os.ptt, which must not grow (PHASE8_REQUIREMENTS NFR-005.2). The actor keeps only its calls:
``Actor.accept`` holds a ``turn`` while it runs, ``Actor._accept`` hands words to ``handle`` before the in-memory timers
and reminders (voice_os.everyday) see them, and ``Actor.tick_schedules`` is ``tick``, which the window's schedule thread
calls (schedules.keep_ticking).

A command phrase is checked when it is scheduled as a task's step is planned (Runtime.spec_for: the fixed planner,
which has no side effects, plans it into one ActionSpec with the tier the registry gives it). A phrase refused there,
a tier-4 one among them, is never kept, nor one whose capability clicks, presses keys or picks on whatever the screen
shows (schedules.SCREEN_METHODS): nobody may be there when it runs. The preview says from the spec's tier whether it
will ask each time, and the schedule keeps that capability and tier. At its time the words run through the runtime as
if said then (Runtime.command, planned then: DECISIONS 2026-11-08), bound to what was approved (runtime.Unattended):
a step of another capability or tier is refused and said, a step of tier 2 or more asks for its own approve, which
only you can give, and never spends a lease. Every run writes an audit row naming the schedule, and its outcome, and
what became of its question, is kept in the schedule file.

One run at a time: the check that Voice OS is free and the claim of it are one step under one lock (``_claim``), and
words accepted on another thread meanwhile wait for the run to end (``turn``). Stop or Quit during a run ends the whole
check: what else was due then is said and moved on, not run (``_stopped``).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING

from voice_os import schedules as sched
from voice_os.cancel import CancelToken, Ended
from voice_os.everyday import LIST_PHRASES as TIMER_LISTS, understood as everyday_phrase
from voice_os.approvals import Request as Question
from voice_os.authgate import UNRECORDED, Refused, Unrecorded, current
from voice_os.authz import AuthorisationRequest, owner_tier
from voice_os.policy import persists
from voice_os.questions import Failed, Outcome, refused
from voice_os.runtime import Unattended
from voice_os.schedules import Clock, Request, Schedule, ScheduleBook, Scheduler

if TYPE_CHECKING:
    from voice_os.ptt import Actor


class ActorSchedules:
    """One actor's schedules and download trigger, kept in a file (``path``) by the window only, which alone runs them;
    without one there are none, and "remind me in ten minutes …" stays an in-memory reminder (voice_os.everyday)."""

    def __init__(self, actor: Actor, path: Path | None, clock: Clock | None, downloads: Path | None) -> None:
        self.actor = actor
        self.scheduler: Scheduler | None = None
        if path is not None:
            keep = persists(read_only=actor.runtime.read_only, dry_run=actor.dry_run)
            self.scheduler = Scheduler(ScheduleBook(path, clock or Clock(), persist=keep),
                                       downloads or Path.home() / "Downloads")
        # Said by the actor once, before its first reply: the schedule file could not be read and was set aside.
        self.problem = self.scheduler.book.problem if self.scheduler is not None else ""
        # How many commands are in hand now (accept): a schedule waits while any is. ``_holder``: the thread whose
        # schedule run is in hand; words accepted on any other thread wait for it. One lock for both, so the check that
        # Voice OS is free and the claim of it are one step (``_claim``), never apart.
        self._turns = 0
        self._holder: threading.Thread | None = None
        self._turn_lock = threading.Condition()
        self._tick_lock = threading.Lock()
        # The schedule whose run asked, its question and its task, until the question is answered or ends (_settle).
        self._asked: tuple[Schedule, Question, Unattended] | None = None

    @contextmanager
    def turn(self) -> Iterator[None]:
        """A command in hand while the block runs (Actor.accept): no schedule is said or run meanwhile, and words that
        come while a schedule's run is in hand wait until it ends, so the two never share the runtime's question."""
        me = threading.current_thread()
        with self._turn_lock:
            while self._holder is not None and self._holder is not me:
                self._turn_lock.wait()
            self._turns += 1
        try:
            yield
        finally:
            with self._turn_lock:
                self._turns -= 1
                self._turn_lock.notify_all()

    def _claim(self) -> bool:
        """Take Voice OS for one schedule's run when it is free, in one step with the check (``_free``)."""
        with self._turn_lock:
            if self._holder is not None or not self._free():
                return False
            self._holder = threading.current_thread()
            return True

    def _unclaim(self) -> None:
        with self._turn_lock:
            self._holder = None
            self._turn_lock.notify_all()

    def _free(self) -> bool:
        """Nothing is in hand: no command runs, no approval or question waits (the broker's live request), no words are
        being written or offered ("Did you mean", until its time runs out), and Voice OS is not paused. Each of these
        ends by itself or by your words, so a schedule is never held back for good."""
        actor = self.actor
        offered = actor.suggested
        return not (actor.paused or self._turns or actor.approvals.waiting() is not None
                    or (offered is not None and time.monotonic() <= offered[1])
                    or actor.field.drafting or actor.field.awaiting_confirmation or actor.writer.drafting
                    or actor.page.drafting)

    def tick(self, ready: Callable[[], bool] = lambda: True, closing: Callable[[], bool] = lambda: False) -> None:
        """One check of the schedules (Actor.tick_schedules), from the window's schedule thread or a test.

        What is due is said or run on this thread only when Voice OS is free (``_free``) and ``ready()`` agrees: the
        window's own check that no command of its runs and nothing is being recorded or said. Otherwise it waits for a
        later check, and past schedules.GRACE_SECONDS it is reported missed, never run late. A reminder is said
        (Actor.notify); a command runs through the runtime as if said now, and a step of tier 2 or more asks for its
        own approve, which only you can give. ``closing``: whether the window is ending (Quit): what was still due is
        then left for the next start's report of missed runs."""
        scheduler = self.scheduler
        if scheduler is None or not self._tick_lock.acquire(blocking=False):
            return
        try:
            self._settle()
            if not scheduler.pending() or not self._free() or not ready():
                return
            lines = [scheduler.report] if scheduler.report else []
            scheduler.report = ""
            due = scheduler.due()
            lines.extend(due.missed)
            finished = scheduler.downloads_done()
            if finished:
                lines.append(finished)
            for line in lines:
                self.actor.notify(line)
            actor = self.actor
            if actor.cancel.cancelled:
                # A Stop before this check ended what ran then, not what was planned: these runs have a token of their
                # own (the window gives one when it lets the check run), which Stop and Quit cancel.
                actor.use_cancel(CancelToken())
            token = actor.cancel
            for index, schedule in enumerate(due.run):
                if token.cancelled:
                    # Stop or Quit came during a run before it: the rest of this check ends too. After Stop they are
                    # said and moved on; on Quit nobody may hear it, so they stay due and the next start reports them.
                    if not closing():
                        self._stopped(scheduler, due.run[index:])
                    break
                if not self._claim():
                    # A run before it left a question; the rest wait for a later check.
                    break
                try:
                    scheduler.ran(schedule)
                    self._fire(schedule)
                finally:
                    self._unclaim()
        finally:
            self._tick_lock.release()

    def _stopped(self, scheduler: Scheduler, rest: list[Schedule]) -> None:
        """Schedules due in a check that Stop or Quit ended: moved on as missed ones are (a repeating one to its next
        time), recorded, and said; never run late."""
        try:
            said = scheduler.stopped(rest)
        except OSError:
            said = "; ".join(sched.item(item, scheduler.clock.now(), scheduler.clock) for item in rest)
        for schedule in rest:
            self._record(schedule, sched.STOPPED, "Stop came during an earlier scheduled run")
        self.actor.notify(f"Stopped, so these did not run: {said}.")

    def _fire(self, schedule: Schedule) -> None:
        actor = self.actor
        if schedule.action != sched.RUN:
            actor.notify(f"Reminder: {schedule.what}.")
            return
        if not self.scheduler or not self.scheduler.book.persist:
            # Read-only or dry run (voice_os.policy.persists): a stored command is not run. Reminders, the report of
            # missed runs and finished downloads are still said; the file is not moved on (ScheduleBook.save).
            self._record(schedule, sched.REFUSED, "this session changes nothing")
            actor.notify(actor._say(f"Scheduled: {schedule.what}. This session changes nothing, so it did not run."))
            return
        runtime = actor.runtime
        known = runtime.capabilities.get(schedule.capability)
        if known is None or known.method in sched.SCREEN_METHODS:
            # A file from before schedules kept their capability, or one edited by hand: nothing approved covers it.
            said = "It was not kept with the command you approved, so I did not run it. Schedule it again."
            self._record(schedule, sched.REFUSED, f"capability {schedule.capability or 'not kept'}")
            actor.notify(actor._say(f"Scheduled: {schedule.what}. {said}"))
            return
        bound = Unattended(schedule.capability, schedule.tier)
        failed = ""
        try:
            runtime.unattended = bound
            said = runtime.command(schedule.what)
        except Exception as error:
            said, failed = "That did not finish.", type(error).__name__
        finally:
            runtime.unattended = None
        asked = actor.approvals.waiting()
        task = bound.task
        if failed or task is None:
            self._record(schedule, sched.FAILED, failed or "no step began")
        elif bound.refused:
            self._record(schedule, sched.REFUSED, f"task {task.id} blocked")
        elif task.status == "awaiting_confirmation" and asked is not None and asked.task_id == task.id:
            self._asked = (schedule, asked, bound)
            self._record(schedule, sched.ASKED, f"task {task.id} request {asked.request_id}")
        else:
            outcome = sched.RAN if task.status == "verified" else sched.FAILED
            self._record(schedule, outcome, f"task {task.id} {task.status}")
        said = actor._say(f"Scheduled: {schedule.what}. {said}".strip())
        actor.notify(said)
        # A question it asked is timed from when it has been said, as a reply's is (approvals.Broker.heard).
        actor.gateway.heard(asked)

    def waiting_line(self) -> str:
        """Said to other words while a schedule's question waits: which one (it came unasked), "" when none does."""
        if self._asked is None:
            return ""
        schedule, question, _bound = self._asked
        if question.state != "waiting" or question.expired() or self.actor.runtime.pending is None:
            return ""
        return f"Schedule {schedule.id} is waiting for your answer: {schedule.what}. {self.actor.about_line()}"

    def _settle(self) -> None:
        """What became of the question a schedule's run asked: approved (and what the step did), rejected, expired or
        dropped by Stop or a newer question. Written to the schedule file and the audit log; said when it did not run
        and you did not reject it."""
        if self._asked is None:
            return
        schedule, question, bound = self._asked
        if question.state == "waiting" and not question.expired():
            return
        self._asked = None
        task = bound.task
        state = question.state if question.state != "waiting" else "expired"
        verified = state == "granted" and task is not None and task.status == "verified"
        if state == "granted":
            outcome, said = sched.APPROVED, "Approved; it ran." if verified else "Approved; it did not finish."
        elif state == "rejected":
            outcome, said = sched.REJECTED, "Rejected; it did not run."
        elif state == "expired":
            outcome, said = sched.EXPIRED, "Nobody said approve in time, so it did not run."
        else:
            outcome, said = sched.DROPPED, "Its question was dropped, so it did not run."
        evidence = f"request {question.request_id} {state}" + (f", task {task.id} {task.status}" if task else "")
        self._record(schedule, outcome, evidence, verified)
        if outcome in (sched.EXPIRED, sched.DROPPED):
            self.actor.notify(f"Schedule {schedule.id}, {schedule.what}: {said}")

    def _record(self, schedule: Schedule, outcome: str, evidence: str, verified: bool | None = None) -> None:
        """One audit row per run of a schedule, and per end of its question, naming the schedule; and its outcome in
        the file. Neither its words nor what was said are logged here (the runtime's own row has the step)."""
        self.actor.runtime.audit.append({
            "capability": sched.FIRED, "tier": schedule.tier, "approval": "scheduled",
            "arguments": {"schedule": schedule.id, "runs": schedule.capability},
            "outcome": outcome, "verified": outcome == sched.RAN if verified is None else verified,
            "evidence": evidence})
        if self.scheduler is not None:
            try:
                self.scheduler.record(schedule, outcome)
            except OSError:
                pass

    def handle(self, text: str) -> str | None:
        """Make, list or cancel schedules; None when the words are about none. Without a schedule file only the
        in-memory reminders and timers of voice_os.everyday answer, as before."""
        scheduler = self.scheduler
        if scheduler is None:
            if everyday_phrase(text):
                return None
            asked = sched.understand(text, Clock())
            if asked is not None or text in sched.LIST_PHRASES or sched.cancel_request(text) is not None:
                return sched.WINDOW_ONLY
            return None
        if text in sched.LIST_PHRASES or text in TIMER_LISTS:
            return self._listing(scheduler)
        cancel = sched.cancel_request(text)
        if cancel is not None:
            return self._cancel(scheduler, *cancel)
        if not scheduler.book.persist and everyday_phrase(text):
            # Read-only or dry run: no schedule is kept, but "remind me in five minutes" is an in-memory reminder
            # (voice_os.everyday), which writes nothing.
            return None
        request = sched.understand(text, scheduler.clock)
        if request is None or isinstance(request, str):
            return request
        return self._offer(scheduler, request)

    def _offer(self, scheduler: Scheduler, request: Request) -> str:
        """Check the schedule and ask for it with a preview of exactly what will run and when (the actor's own question:
        "approve" keeps it). A phrase the fixed planner knows is a command, planned once into the ActionSpec a task's
        step runs from (Runtime.spec_for), and the preview says the spec's tier; a phrase it refuses, one that plans
        to a tier-4 step and an answer word are never kept; other words are only said."""
        actor = self.actor
        if actor.runtime.read_only:
            # The gateway decides and records the refusal; the words stay these (the auth review's M-3).
            return refused(actor, sched.CREATE.name, {"what": request.what}, "Read only mode will not schedule anything.")
        action, tier, capability = sched.SAY, 0, ""
        if request.when.kind != sched.EVENT and not request.remind:
            phrase = request.what
            if phrase in sched.ANSWERS:
                return f"I will not schedule {phrase}: a schedule never answers for you."
            spec = actor.runtime.spec_for(phrase)
            if isinstance(spec, str):
                return f"I cannot schedule that. {spec}"
            if spec is not None:
                known = actor.runtime.capabilities.get(spec.capability)
                if known is None or known.method in sched.SCREEN_METHODS:
                    return sched.ON_SCREEN
                action, tier, capability = sched.RUN, spec.tier, spec.capability
        if len(scheduler.book.enabled()) >= sched.MAX_SCHEDULES:
            return f"I already keep {sched.MAX_SCHEDULES} schedules. Say cancel all reminders, or cancel one, first."
        shown = sched.preview(request, action, tier, scheduler.clock.now(), scheduler.clock,
                              scheduler.watch.folder.name)
        if actor.dry_run:
            return refused(actor, sched.CREATE.name, {"action": action, "what": request.what,
                                                      "when": asdict(request.when), "capability": capability,
                                                      "tier": tier},
                           f"I would schedule this: {shown[:1].lower()}{shown[1:]} Dry run keeps nothing.")
        return actor._ask_confirm(
            f"{shown} Schedules run only while Voice OS runs. Say approve to schedule it, or reject.",
            lambda: self._keep(scheduler, request, action, capability, tier),
            sched.CREATE.name, {"action": action, "what": request.what, "when": asdict(request.when),
                                "capability": capability, "tier": tier},
        )

    def _keep(self, scheduler: Scheduler, request: Request, action: str, capability: str, tier: int) -> Outcome:
        """After approve: the schedule is written, read back from the file, and logged without its words. What was
        proved goes to the gateway (GATE-2 fix round 2, the C2 re-check's M1 residual): read back, verified; written
        but not read back, verification_failed; a write that raised, failed (questions.Failed, B2's D10)."""
        audit = self.actor.runtime.audit
        step = sched.CREATE
        try:
            kept = scheduler.add(request, action, capability, tier)
        except OSError as error:
            audit.append({"capability": step.name, "arguments": {"action": action, "when": request.when.kind},
                          "tier": step.tier, "approval": "spoken", "outcome": "The schedule was not saved.",
                          "verified": False, "evidence": f"write failed: {error.strerror or error}"})
            raise Failed(f"I could not save the schedule: {error.strerror or error}.") from error
        verified, evidence = step.verify(scheduler.book.path, [kept.id])
        audit.append({"capability": step.name, "tier": step.tier, "approval": "spoken",
                      "arguments": {"schedule": kept.id, "action": kept.action, "when": kept.when.kind,
                                    **({"runs": kept.capability} if kept.capability else {})},
                      "outcome": f"Scheduled {kept.id}." if verified else "The schedule was not read back.",
                      "verified": verified, "evidence": evidence})
        if not verified:
            return Outcome(f"I could not confirm the schedule: {evidence}.", False)
        return Outcome(f"Scheduled. Schedule {kept.id}: {sched.item(kept, scheduler.clock.now(), scheduler.clock)}.",
                       True)

    def _listing(self, scheduler: Scheduler) -> str:
        now = scheduler.clock.now()
        kept = scheduler.book.enabled()
        line = "Nothing is scheduled."
        if kept:
            line = f"{len(kept)} scheduled. " + " ".join(
                f"Schedule {item.id}: {sched.item(item, now, scheduler.clock)}." for item in kept)
        reminders = self.actor.reminders
        if reminders.waiting:
            # Timers stay in memory (voice_os.everyday).
            line += " " + reminders.listing()
        return line

    def _cancel(self, scheduler: Scheduler, how: str, value: str) -> str:
        """Cancel all, one by its number, or the one the words describe; several that fit are named, and nothing is
        cancelled until one is chosen by its number."""
        if self.actor.runtime.read_only:
            return self._restricted(scheduler, how, "Read only mode will not cancel schedules.")
        if self.actor.dry_run:
            return self._restricted(scheduler, how, "This is a dry run, so I cancelled no schedule.", preview=True)
        now, clock = scheduler.clock.now(), scheduler.clock
        if how == "all":
            chosen = scheduler.book.enabled()
            reminders = self.actor.reminders
            if not chosen:
                return (reminders.cancel_all() if reminders.waiting else "") or "Nothing is scheduled."
            return self._ask_all(scheduler, chosen)
        if how == "number":
            chosen = [item for item in scheduler.book.enabled() if item.id == value]
        else:
            chosen = sched.matching(scheduler, value)
        if not chosen:
            return sched.NO_MATCH
        if len(chosen) > 1:
            listed = "; ".join(f"schedule {item.id}, {sched.item(item, now, clock)}" for item in chosen)
            choices = [f"cancel schedule {item.id}" for item in chosen]
            return f"{len(chosen)} schedules match: {listed}. Say {', '.join(choices[:-1])} or {choices[-1]}."
        [one] = chosen
        # One named schedule stays unasked, but is a gateway decision of its own (GATE-2's E8, the coordinator's
        # reading of Ahmad's "bulk" rule, for him to confirm): ("actor", "cancel_schedule") at tier 1.
        return self._decided(lambda: self._drop_one(scheduler, one))

    def _drop_one(self, scheduler: Scheduler, one: Schedule) -> tuple[str, bool]:
        """One named schedule's cancel, inside its grant: matched again there, as "cancel all" matches its schedules
        (the auth review's M-4), so a cancel that came second changes nothing and says what a schedule no longer kept
        gets (NO_MATCH): never "Cancelled", never verified (GATE-2 fix round 2, B2's D9). The match and the removal are
        one hold of the book's lock, so two cancels of one schedule at the same moment cancel it once (the auth re-check
        2's R2-2; the lock is re-entrant, so the removal may take it again)."""
        now, clock = scheduler.clock.now(), scheduler.clock
        with scheduler.book.lock:
            kept = [item for item in scheduler.book.enabled() if item.id == one.id]
            said, verified = self._drop(scheduler, kept, [one.id], approval="not_required")
        if not kept:
            return sched.NO_MATCH, False
        return (f"Cancelled schedule {one.id}: {sched.item(one, now, clock, upcoming=False)}.", True) if verified \
            else (said, False)

    def _restricted(self, scheduler: Scheduler, how: str, words: str, *, preview: bool = False) -> str:
        """Read-only mode and a dry run cancel nothing: the gateway decides and records that (the auth review's M-3),
        and ``words`` are the mode's own. ``preview`` (a dry run) adds what "cancel all" would cancel (a BC-10
        variant)."""
        if how != "all":
            return refused(self.actor, "cancel_schedule", {}, words)
        chosen = scheduler.book.enabled()
        if preview and chosen:
            words += f" It would cancel {self._scope(scheduler, chosen, sorted(self.actor.reminders.waiting))}."
        return refused(self.actor, "cancel_schedules", {"schedules": [item.id for item in chosen]}, words)

    def _scope(self, scheduler: Scheduler, chosen: list[Schedule], timers: list[int]) -> str:
        """What "cancel all" covers, as its question names it: the schedules (the first three and how many more) and
        the timers waiting now."""
        now, clock = scheduler.clock.now(), scheduler.clock
        shown = "; ".join(f"schedule {item.id}, {sched.item(item, now, clock)}" for item in chosen[:3])
        more = f"; and {len(chosen) - 3} more" if len(chosen) > 3 else ""
        count = f"{len(chosen)} schedule{'s' if len(chosen) != 1 else ''}"
        named = f", and {len(timers)} {'timer or reminder' if len(timers) == 1 else 'timers and reminders'}" \
            if timers else ""
        return f"{count}: {shown}{more}{named}"

    def _ask_all(self, scheduler: Scheduler, chosen: list[Schedule]) -> str:
        """"cancel all schedules" (GATE-2's E8, BC-10; Ahmad: "Require confirmation"): the actor's question names the
        schedules it cancels (the first three and how many more) and the in-memory timers waiting now (fix round 1,
        the auth review's L-2), and waits for approve; then those, and only those, are cancelled."""
        ids = [item.id for item in chosen]
        timers = sorted(self.actor.reminders.waiting)
        return self.actor._ask_confirm(
            f"That cancels {self._scope(scheduler, chosen, timers)}. Say approve to cancel "
            f"{'them' if len(chosen) + len(timers) != 1 else 'it'}, or reject.",
            lambda: self._cancel_all(scheduler, ids, timers), "cancel_schedules",
            {"schedules": ids, **({"timers": [str(number) for number in timers]} if timers else {})})

    def _cancel_all(self, scheduler: Scheduler, ids: list[str], timers: list[int]) -> Outcome:
        """After approve, inside the question's grant: the schedules asked about that are still kept, in one atomic
        write of the file (paths.write_private: all or none), and one audit row for each schedule asked about, naming
        the decision, with its outcome (cancelled, not cancelled, no longer kept; the auth review's M-4); a schedule
        gone since the question is said, never counted as cancelled. The timers the question named that still wait are
        cancelled too. What was proved goes to the gateway (questions.Outcome)."""
        with scheduler.book.lock:  # matched and removed in one hold of the book's lock (the auth re-check 3's R2-2)
            kept = [item for item in scheduler.book.enabled() if item.id in ids]
            said, verified = self._drop(scheduler, kept, ids)
        cancelled = self.actor.reminders.cancel_these(timers) if timers else ""
        return Outcome(f"{said} {cancelled}".strip(), verified)

    def _decided(self, work: Callable[[], tuple[str, bool]]) -> str:
        """``work`` (one schedule's cancel) under its gateway decision, ("actor", "cancel_schedule") at tier 1: recorded,
        and run inside its grant; refused with C2's words when no record can be kept."""
        actor = self.actor
        decision = actor.gateway.authorise(AuthorisationRequest(
            owner="actor", capability="cancel_schedule", tier=owner_tier("actor", "cancel_schedule"),
            tier_source="code", arguments={}, summary="cancel the schedule", seconds=30.0,
            read_only=actor.runtime.read_only, dry_run=actor.dry_run))
        if decision.grant is None:
            return UNRECORDED if decision.reason == "unrecorded" else "Stopped." if decision.reason == "stopped" \
                else "I cannot do that."
        try:
            with actor.gateway.executing(decision.grant, stopped=lambda: actor.cancel.cancelled):
                said, verified = work()
                if getattr(actor.cancel, "cancelled", False) is True:
                    # Stop came while it ran: recorded cancelled, as a question's action is (cancel.Ended, the C2
                    # review's M1); the words and the audit row say what the file holds (B2's D11). Its write ran to its
                    # end, so its proof follows the cancelled (the coordinator's N6 decision).
                    raise Ended(said, returned=True, proved=verified)
        except Ended as ended:
            if ended.returned:
                actor.gateway.verified(decision.grant, ok=ended.proved, level="effect")
            return str(ended.result)
        except Failed as failed:
            return failed.said  # the write raised: recorded failed (B2's D10)
        except Refused as refused:
            if refused.part_way:
                raise
            return UNRECORDED if isinstance(refused, Unrecorded) else "Stopped."
        actor.gateway.verified(decision.grant, ok=verified, level="effect")  # what was proved, not only "completed"
        return said

    def _drop(self, scheduler: Scheduler, chosen: list[Schedule], asked: list[str], *,
              approval: str = "spoken") -> tuple[str, bool]:
        """Cancel ``chosen`` in one atomic write of the file (all or none), and whether that was proved. One audit row
        for each schedule ``asked`` about, naming the decision whose grant this runs in, with its own outcome:
        cancelled, not cancelled (the write failed or was not read back), or no longer kept (GATE-2 fix round 1, the
        auth review's M-4); one gone since is said with BC-10's words ("Cancelled 3 of 4 schedules; I could not cancel
        schedule 2: it was no longer kept.")."""
        step = sched.CANCEL
        ids = [item.id for item in chosen]
        failed = ""
        verified, evidence = False, "no longer kept"
        if ids:
            if getattr(self.actor.cancel, "cancelled", False) is True:
                # Stop came before the write, as late as is safe: nothing is written (D11), so the record says it never
                # started (the coordinator's N6 decision).
                raise Ended("Stopped.", started=False)
            try:
                scheduler.cancel(ids)
            except OSError as error:
                failed = str(error.strerror or error)
                evidence = f"write failed: {failed}"
            else:
                verified, evidence = step.verify(scheduler.book.path, ids)
        held = current()
        decision = held[0].decision_id if held is not None else ""
        for schedule in asked:
            lost = schedule not in ids
            outcome = "It was no longer kept." if lost else "Cancelled." if verified else "It was not cancelled."
            self.actor.runtime.audit.append({
                "capability": step.name, "arguments": {"schedule": schedule, "decision": decision},
                "tier": step.tier, "approval": approval,
                "outcome": outcome, "verified": verified and not lost,
                "evidence": "no longer kept" if lost else evidence})
        if failed:
            # The write raised, so nothing was cancelled: the action is recorded failed (B2's D10), after its rows.
            raise Failed(f"I could not change the schedules: {failed}.")
        if ids and not verified:
            return f"I could not confirm that: {evidence}.", False
        gone = [schedule for schedule in asked if schedule not in ids]
        if gone:
            return (f"Cancelled {len(ids)} of {len(asked)} schedules; I could not cancel schedule {', '.join(gone)}: "
                    f"{'it was' if len(gone) == 1 else 'they were'} no longer kept.", bool(ids))
        return f"Cancelled {len(ids)} schedule{'s' if len(ids) != 1 else ''}.", True
