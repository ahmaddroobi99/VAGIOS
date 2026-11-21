"""The actor's own questions through the authorisation gateway (RFC-01 unit A6, §4.4).

A question of the actor's own (``Actor._ask_confirm``: run a model's plan, resume a task or a plan, forget the task
history, keep or cancel a schedule, the fix job's lease, a cloud rewrite) is decided by the gateway
(voice_os.authgate.Gateway): its pair and tier from the owner table (voice_os.authz.OWNER_TIERS), the session's mode,
the effect log's health, a revoked scope and Stop, every decision recorded (C2, state/effects.jsonl). When the gateway
asks, its question waits in the broker as before; the person's words are checked by ``Gateway.confirm`` (the tier
recomputed from the table, the arguments the question was bound to) and the question's action runs only inside
``Gateway.executing`` with the grant they gave, so Stop, a revocation or an unwritable record stops it before it starts.

The words are the ones the actor said before the gateway: F1's for a restricted mode (voice_os.policy.question_refusal,
RFC-01 BC-1 and BC-2, which Ahmad approved on 2026-11-14), "I cannot do that." for a pair the table does not list,
and the replies of the approve, the reject and an expiry. Only refusals that could not happen before add a line, and
it is an existing one: C2's when no record of the action can be kept, Stop's when Stop came first.

Moved out of voice_os.ptt (Actor._ask_confirm, _answer_confirm), which must not grow (tests/test_size_budget.py).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from voice_os.approvals import EXPIRED, Request
from voice_os.authgate import UNRECORDED, Refused, Stopped, Unrecorded
from voice_os.authz import AuthorisationRequest, Decision, Owner, Refusal, owner_tier
from voice_os.cancel import Ended
from voice_os.policy import UNLISTED, question_refusal

# How long a question of the actor's own waits for approve or reject (as dictation.CONFIRM_SECONDS).
SECONDS = 30.0
NO_LONGER = "That approval is no longer valid. Nothing ran."
EXPIRED_LINE = "That question expired. Ask again."


@dataclass(frozen=True)
class Outcome:
    """What a question's action did, when it knows (GATE-2 fix round 1, the auth review's M-4): its words, and whether
    its effect was proved (``verified``, at ``level``), which ``answer`` reports to the gateway after the action's block
    so its record does not end at "completed"."""

    said: str
    verified: bool
    level: str = "effect"


class Failed(Exception):
    """An action whose effect did not happen because its write raised (a schedule file that could not be written):
    raised inside its grant's block with what is said, so the gateway records it ``failed``, never ``completed`` then
    ``verification_failed`` (GATE-2 fix round 2, B2's D10; a write that returned but was not read back stays that);
    ``answer`` says ``said``."""

    def __init__(self, said: str) -> None:
        super().__init__(said)
        self.said = said


def ask(actor: Any, question: str, capability: str, arguments: dict[str, Any]) -> Decision:
    """The gateway's decision on the actor's question for ``capability``, bound to ``arguments`` and asked now when
    it asks (the broker's request is the decision's ``request``); its owner forgets it when it is dropped."""
    decision: Decision = actor.gateway.authorise(AuthorisationRequest(
        owner="actor", capability=capability, tier=owner_tier("actor", capability), tier_source="code",
        arguments=arguments, summary=question, seconds=SECONDS, read_only=actor.runtime.read_only,
        dry_run=actor.dry_run, on_drop=actor._confirm_dropped))
    return decision


def refused(actor: Any, capability: str, arguments: dict[str, Any], said: str) -> str:
    """A caller whose own check of the session's mode answers before its question (read-only, a dry run) still has the
    gateway decide it, so the refusal is recorded (``requested``, then ``denied read_only`` or ``dry_run``; the auth
    review's M-3); ``said``, the caller's own sentence, is unchanged. Nothing is asked, and anything the gateway
    allowed is given up unused."""
    decision: Decision = actor.gateway.authorise(AuthorisationRequest(
        owner="actor", capability=capability, tier=owner_tier("actor", capability), tier_source="code",
        arguments=arguments, summary=said, seconds=SECONDS, read_only=actor.runtime.read_only, dry_run=actor.dry_run))
    actor.gateway.release(decision.grant)
    return said


def typing_refused(actor: Any, said: str) -> str:
    """"apply the notes" in read-only mode or a dry run (the auth re-check's N-1, M-3's pattern): the gateway decides
    the typing it would do first, on the typing phrase's own pair (("writer" for Mousepad, else "page", "type_text"),
    voice_os.phrases), so the refusal is recorded (``requested``, then ``denied read_only`` or ``dry_run``); ``said``,
    the actor's own sentence, is unchanged. Nothing is typed, and anything the gateway allowed is given up unused."""
    owner: Owner = "writer" if getattr(actor, "site_mode", "") == "mousepad" else "page"
    decision: Decision = actor.gateway.authorise(AuthorisationRequest(
        owner=owner, capability="type_text", tier=owner_tier(owner, "type_text"), tier_source="code", arguments={},
        summary=said, seconds=SECONDS, read_only=actor.runtime.read_only, dry_run=actor.runtime.dry_run))
    actor.gateway.release(decision.grant)
    return said


def refusal(actor: Any, decision: Decision, capability: str) -> str:
    """What the actor says when the gateway did not ask: the mode's words first (policy.question_refusal, as before
    the gateway), else C2's when no record can be kept, Stop's when Stop came first, and UNLISTED otherwise. An allow,
    which no question of the actor's has, is given up unused."""
    actor.gateway.release(decision.grant)
    said = question_refusal(capability, read_only=actor.runtime.read_only, dry_run=actor.dry_run)
    if said:
        return said
    if decision.reason == "unrecorded":
        return UNRECORDED
    return "Stopped." if decision.reason == "stopped" else UNLISTED


def _tasks(actor: Any) -> dict[str, tuple[str, tuple[str, ...]]] | None:
    """The newest stored tasks, each with its status and its steps' states; None when the snapshot is unreadable."""
    try:
        return {task.task_id: (task.status, tuple(task.step_states)) for task in actor.tasks.recent(20)}
    except Exception:
        return None


def _before(actor: Any, capability: str) -> Any:
    """What a question's proof (``proved_by``) compares its action's end with, read just before the action runs."""
    if capability in TASK_PROOFS:
        return _tasks(actor)
    if capability == "lease":
        return actor.runtime.notes.get("tests")
    if capability == "rewrite_draft":
        return getattr(getattr(actor, "writer", None), "revision", None)
    return None


# The questions whose action runs a task (its steps each decided and proved by the runtime): proved when every task
# the action started or moved ended completed (level "task").
TASK_PROOFS = frozenset({"resume_task", "run_plan", "resume_plan"})


def proved_by(actor: Any, capability: str, arguments: dict[str, Any], before: Any) -> tuple[bool, str]:
    """What a question's action that returned only words proved (GATE-3 step 0, decisions entry 85's N-5: none ends
    at a bare "completed"), read back from Voice OS's own state after it, never from what it said:

    - ``forget_tasks``: none of the tasks asked about is stored any more (level "effect");
    - ``lease`` (the fix job): a new test run from this action passed for the approved project;
    - ``resume_task``, ``run_plan``, ``resume_plan``: every task the action started or moved ended completed, and there
      was one, with both snapshots readable (level "task");
    - ``rewrite_draft``: a new proposed revision is held for the person to approve;
    - any other: not proved."""
    try:
        if capability == "forget_tasks":
            return not set(map(str, arguments.get("tasks") or ())) & set(actor.tasks.ids()), "effect"
        if capability == "lease":
            from voice_os.devtools import TestRun

            run = actor.runtime.notes.get("tests")
            return (isinstance(run, TestRun) and run is not before and run.project == arguments.get("project")
                    and run.exit_code == 0 and not run.timed_out), "effect"
        if capability in TASK_PROOFS:
            now = _tasks(actor)
            if before is None or now is None:
                return False, "task"
            moved = [state for task_id, state in now.items() if before.get(task_id) != state]
            return bool(moved) and all(status == "completed" for status, _steps in moved), "task"
        if capability == "rewrite_draft":
            revision = getattr(getattr(actor, "writer", None), "revision", None)
            return revision is not None and revision is not before, "effect"
    except Exception:
        return False, "effect"
    return False, "effect"


def answer(actor: Any, held: tuple[Request, str, dict[str, Any]], said: str, action: Any, rejected: bool) -> str:
    """The person's words ``said`` for the question ``held`` (its request, capability and arguments): ``rejected``
    ends it; otherwise the gateway's grant for exactly that action, and ``action`` run inside the grant's block, which
    the actor's cancel token (Stop) also ends before it starts. A refusal before the action began is said; anything
    the action itself raises goes on up, as before."""
    gateway = actor.gateway
    ticket, capability, arguments = held
    if ticket.expired():
        gateway.reject(ticket)
        return EXPIRED_LINE
    if rejected:
        gateway.reject(ticket)
        return "Rejected. Nothing ran."
    grant = gateway.confirm(ticket, said, arguments, owner_tier("actor", capability), capability)
    if isinstance(grant, Refusal):
        return EXPIRED_LINE if grant.why == EXPIRED else NO_LONGER
    actor.last_granted = grant
    before = _before(actor, capability)
    try:
        with gateway.executing(grant, stopped=lambda: actor.cancel.cancelled):
            done = action()
            if getattr(actor.cancel, "cancelled", False) is True:
                # Stop came while the action ran: recorded cancelled (the C2 review's M1); an action that returned what
                # it proved has that proof recorded after it (the coordinator's N6 decision).
                proof = isinstance(done, Outcome)
                raise Ended(done, returned=proof, proved=proof and bool(getattr(done, "verified", False)))
    except Ended as ended:
        stopped = ended.result
        if ended.returned and isinstance(stopped, Outcome):
            gateway.verified(grant, ok=stopped.verified, level=stopped.level)
        return stopped.said if isinstance(stopped, Outcome) else str(stopped)
    except Failed as failed:
        return failed.said
    except Refused as error:
        if error.part_way:
            raise
        return UNRECORDED if isinstance(error, Unrecorded) else "Stopped." if isinstance(error, Stopped) else NO_LONGER
    finally:
        actor.last_granted = None
    if isinstance(done, Outcome):
        gateway.verified(grant, ok=done.verified, level=done.level)
        return done.said
    proved, level = proved_by(actor, capability, arguments, before)
    gateway.verified(grant, ok=proved, level=level)  # what it proved, never a bare "completed" (entry 85, N-5)
    return str(done)
