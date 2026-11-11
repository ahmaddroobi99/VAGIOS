"""One vocabulary for where a task or a step is in its life (lifecycle vocabulary 1).

Five vocabularies grew for the same idea: a planned command's ``Task.status`` (voice_os.runtime), a stored task's
status and a stored step's state (voice_os.taskstore), what an audit record says happened (voice_os.contracts.Outcome)
and a goal plan's state (voice_os.autopilot.Session). Each is mapped here onto one ``State``; the stored and spoken
strings stay exactly as they are, so nothing on disk changes (docs/gios/phase-b/EXECUTION_STATE_MACHINE.md, ADR-0004,
ADR-0009). Only states some existing vocabulary produces are members (ADR-0001).

The transition tables say which moves are allowed, at the task level and the step level. They were written from what
the code does, recorded while its tests ran (tests/test_lifecycle_states.py checks it again); nothing enforces them
yet. A move out of ``interrupted`` or ``failed`` is a resume: only "resume the task" makes it, after its stored plan
is checked again and approved (voice_os.orchestrator.Orchestrator.resumable).

This module imports nothing from voice_os (ADR-0005), so any module may import it at load time.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from enum import Enum
from types import MappingProxyType
from typing import Any, Literal


class State(str, Enum):
    CREATED = "created"
    # Planned and checked; nothing of it has run.
    READY = "ready"
    WAITING_APPROVAL = "waiting_approval"
    # A step has started, so its effect may have happened from here on.
    RUNNING = "running"
    VERIFYING = "verifying"
    RECOVERING = "recovering"
    PAUSED = "paused"
    # An exit, a crash or "pause the task" left it open; it never goes on by itself.
    INTERRUPTED = "interrupted"
    # Done, and proved by a verified record (record_completed).
    COMPLETED = "completed"
    FAILED = "failed"
    # Refused before it acted: tier 4, read only, rejected, expired, a changed target or desktop.
    BLOCKED = "blocked"
    CANCELLED = "cancelled"
    # May have happened but was not seen. Never tried again.
    UNCONFIRMED = "unconfirmed"
    # A dry run showed it; nothing ran.
    PREVIEWED = "previewed"
    # A step not run: a dry run's, or one a restart found done or left as may have happened.
    SKIPPED = "skipped"


LIVE = frozenset({State.CREATED, State.READY, State.WAITING_APPROVAL, State.RUNNING, State.VERIFYING,
                  State.RECOVERING, State.PAUSED})
SETTLED = frozenset({State.COMPLETED, State.FAILED, State.BLOCKED, State.CANCELLED, State.UNCONFIRMED,
                     State.PREVIEWED, State.SKIPPED})
# What "resume the task" may offer (voice_os.taskstore.TaskStore.resumable).
RESUMABLE = frozenset({State.INTERRUPTED, State.FAILED, State.WAITING_APPROVAL})
# The states a resume leaves; no other move leaves a settled or held state.
RESUME_FROM = frozenset({State.INTERRUPTED, State.FAILED})
# What "what failed" reports (voice_os.audit.AuditLog.last_failure): not a wait, a stop or a preview.
NOT_ACHIEVED = frozenset({State.FAILED, State.BLOCKED, State.UNCONFIRMED})


def _table(pairs: Iterable[tuple[str, State]]) -> Mapping[str, State]:
    return MappingProxyType(dict(pairs))


# voice_os.task.Task.status, as voice_os.runtime sets it.
RUNTIME_TASK = _table([
    ("planned", State.READY), ("awaiting_confirmation", State.WAITING_APPROVAL), ("verified", State.COMPLETED),
    ("failed", State.FAILED), ("blocked", State.BLOCKED), ("rejected", State.BLOCKED), ("expired", State.BLOCKED),
    ("cancelled", State.CANCELLED), ("preview", State.PREVIEWED),
])
# voice_os.taskstore.STATUSES, in their order.
STORED_TASK = _table([
    ("created", State.CREATED), ("planned", State.READY), ("awaiting_approval", State.WAITING_APPROVAL),
    ("running", State.RUNNING), ("verifying", State.VERIFYING), ("completed", State.COMPLETED),
    ("failed", State.FAILED), ("cancelled", State.CANCELLED), ("interrupted", State.INTERRUPTED),
])
# voice_os.taskstore.STEP_STATES, in their order.
STORED_STEP = _table([
    ("pending", State.READY), ("running", State.RUNNING), ("verified", State.COMPLETED), ("failed", State.FAILED),
    ("skipped", State.SKIPPED),
])
# voice_os.contracts.Outcome values.
OUTCOME = _table([
    ("succeeded", State.COMPLETED), ("failed", State.FAILED), ("blocked", State.BLOCKED),
    ("cancelled", State.CANCELLED), ("waiting_approval", State.WAITING_APPROVAL), ("unknown", State.UNCONFIRMED),
])
# voice_os.autopilot.Session.state.
AUTOPILOT = _table([
    ("created", State.CREATED), ("planned", State.READY), ("running", State.RUNNING),
    ("waiting", State.WAITING_APPROVAL), ("paused", State.PAUSED), ("recovering", State.RECOVERING),
    ("completed", State.COMPLETED), ("failed", State.FAILED), ("cancelled", State.CANCELLED),
])

_S = State
TASK_TRANSITIONS: Mapping[State, frozenset[State]] = MappingProxyType({
    _S.CREATED: frozenset({_S.READY, _S.PAUSED, _S.FAILED, _S.BLOCKED, _S.CANCELLED, _S.INTERRUPTED}),
    _S.READY: frozenset({_S.RUNNING, _S.WAITING_APPROVAL, _S.COMPLETED, _S.FAILED, _S.BLOCKED, _S.CANCELLED,
                         _S.PREVIEWED, _S.INTERRUPTED, _S.PAUSED}),
    _S.WAITING_APPROVAL: frozenset({_S.RUNNING, _S.RECOVERING, _S.PAUSED, _S.COMPLETED, _S.FAILED, _S.BLOCKED,
                                    _S.CANCELLED, _S.INTERRUPTED}),
    _S.RUNNING: frozenset({_S.VERIFYING, _S.WAITING_APPROVAL, _S.RECOVERING, _S.PAUSED, _S.COMPLETED, _S.FAILED,
                           _S.CANCELLED, _S.INTERRUPTED}),
    _S.VERIFYING: frozenset({_S.RUNNING, _S.WAITING_APPROVAL, _S.COMPLETED, _S.FAILED, _S.CANCELLED,
                             _S.INTERRUPTED}),
    _S.RECOVERING: frozenset({_S.RUNNING, _S.WAITING_APPROVAL, _S.PAUSED, _S.FAILED, _S.CANCELLED, _S.INTERRUPTED}),
    _S.PAUSED: frozenset({_S.RUNNING, _S.RECOVERING, _S.WAITING_APPROVAL, _S.CANCELLED, _S.INTERRUPTED}),
    # Resumes.
    _S.INTERRUPTED: frozenset({_S.READY, _S.RUNNING, _S.FAILED, _S.CANCELLED}),
    _S.FAILED: frozenset({_S.READY, _S.RUNNING, _S.CANCELLED, _S.INTERRUPTED}),
})
STEP_TRANSITIONS: Mapping[State, frozenset[State]] = MappingProxyType({
    # A pending step completes without running only when a check after a restart found it done (voice_os.longtask).
    _S.READY: frozenset({_S.RUNNING, _S.COMPLETED, _S.FAILED, _S.SKIPPED}),
    # Back to ready only when it asked for approval and was not granted, so it did not run.
    _S.RUNNING: frozenset({_S.READY, _S.COMPLETED, _S.FAILED, _S.SKIPPED}),
    _S.FAILED: frozenset({_S.RUNNING, _S.COMPLETED, _S.SKIPPED}),
})
_LEVELS = {"task": TASK_TRANSITIONS, "step": STEP_TRANSITIONS}


def can_move(level: Literal["task", "step"], before: State, after: State) -> bool:
    """Whether ``before`` may become ``after`` at that level. Writing the same state again is always allowed."""
    table = _LEVELS.get(level)
    if table is None:
        raise ValueError(f"unknown level {level!r}")
    return before is after or after in table.get(before, frozenset())


def names(vocabulary: Mapping[str, State], states: Iterable[State]) -> tuple[str, ...]:
    """The words of one vocabulary that mean any of ``states``, in that vocabulary's order."""
    wanted = frozenset(states)
    return tuple(name for name, state in vocabulary.items() if state in wanted)


def record_completed(record: Mapping[str, Any]) -> bool:
    """Whether one audit record proves its action took effect: its own check verified it (True itself, not a truthy
    value) and it was not a dry run. A model's word that something is done never makes a record so."""
    return record.get("verified") is True and not record.get("dry_run")
