"""One vocabulary for where a task or a step is in its life (lifecycle vocabulary 1).

Five vocabularies grew for the same idea: a planned command's ``Task.status`` (voice_os.runtime), a stored task's
status and a stored step's state (voice_os.taskstore), what an audit record says happened (voice_os.contracts.Outcome)
and a goal plan's state (voice_os.autopilot.Session). Each is mapped here onto one ``State``; the stored and spoken
strings stay exactly as they are, so nothing on disk changes (docs/gios/phase-b/EXECUTION_STATE_MACHINE.md, ADR-0004,
ADR-0009). Only states some existing vocabulary produces are members (ADR-0001).

The transition tables say which moves are allowed, at the task level and the step level. Every allowed move names a
line of code that makes it; moves no code makes are not in them. tests/test_lifecycle_states.py records the moves the
code makes while its tests run and fails on one the tables do not allow; nothing enforces the tables at run time yet. A move out of ``interrupted`` or ``failed`` is a resume: only "resume the task" makes it, after its stored plan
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
# Each allowed move with a line that makes it (at 5f3afbf; docs/gios/phase-b/EXECUTION_STATE_MACHINE.md §3 has them
# all). V1 runtime.Task.status, V2 taskstore task, V5 autopilot.Session.state.
TASK_TRANSITIONS: Mapping[State, frozenset[State]] = MappingProxyType({
    # V2 orchestrator.py:215, V5 autopilot.py:618; V5 restore autopilot.py:357; V5 drop autopilot.py:276-277; V2
    # interrupt_open taskstore.py:363-374.
    _S.CREATED: frozenset({_S.READY, _S.PAUSED, _S.CANCELLED, _S.INTERRUPTED}),
    # running orchestrator.py:361, autopilot.py:650; V1 runtime.py:637, :699, :612/:708, :559, :476/:901, :589; V5
    # autopilot.py:620; interrupted orchestrator.py:280/285 and interrupt_open.
    _S.READY: frozenset({_S.RUNNING, _S.WAITING_APPROVAL, _S.COMPLETED, _S.FAILED, _S.BLOCKED, _S.CANCELLED,
                         _S.PREVIEWED, _S.INTERRUPTED}),
    # running orchestrator.py:400, autopilot.py:678; recovering autopilot.py:742/765; paused autopilot.py:740/751;
    # completed runtime.py:699 and a resume with nothing left (longtask.py:362-364); V1 failed runtime.py:708, blocked
    # runtime.py:498/:536; cancelled orchestrator.py:475, runtime.py:476; interrupted interrupt_open, orchestrator.py:280.
    _S.WAITING_APPROVAL: frozenset({_S.RUNNING, _S.RECOVERING, _S.PAUSED, _S.COMPLETED, _S.FAILED, _S.BLOCKED,
                                    _S.CANCELLED, _S.INTERRUPTED}),
    # verifying orchestrator.py:372; waiting orchestrator.py:409, autopilot.py:687; recovering autopilot.py:765; paused
    # autopilot.py:657; completed orchestrator.py:339/425, autopilot.py:934; failed autopilot.py:934; cancelled
    # autopilot.py:653; interrupted interrupt_open.
    _S.RUNNING: frozenset({_S.VERIFYING, _S.WAITING_APPROVAL, _S.RECOVERING, _S.PAUSED, _S.COMPLETED, _S.FAILED,
                           _S.CANCELLED, _S.INTERRUPTED}),
    # running orchestrator.py:361 (next step); orchestrator.py:324, :352, :316/:331/:344, :320/:350; interrupt_open.
    _S.VERIFYING: frozenset({_S.RUNNING, _S.WAITING_APPROVAL, _S.COMPLETED, _S.FAILED, _S.CANCELLED,
                             _S.INTERRUPTED}),
    # V5 only: autopilot.py:650 (a retry or new plan runs), _finish autopilot.py:934 (a recovery that ends the plan), drop autopilot.py:276-277.
    _S.RECOVERING: frozenset({_S.RUNNING, _S.FAILED, _S.CANCELLED}),
    # V5 only: "continue the plan" autopilot.py:484/650; drop autopilot.py:276-277, autopilot.py:1011.
    _S.PAUSED: frozenset({_S.RUNNING, _S.CANCELLED}),
    # Resumes (RESUME_FROM): running orchestrator.py:361; cancelled by a spent budget orchestrator.py:229/:272;
    # completed when nothing is left (longtask.py:362-364).
    _S.INTERRUPTED: frozenset({_S.RUNNING, _S.CANCELLED, _S.COMPLETED}),
    # As for interrupted, and held again at the resumed run's first check (orchestrator.py:278-285).
    _S.FAILED: frozenset({_S.RUNNING, _S.CANCELLED, _S.COMPLETED, _S.INTERRUPTED}),
})
STEP_TRANSITIONS: Mapping[State, frozenset[State]] = MappingProxyType({
    # running orchestrator.py:362; verified by after_approval orchestrator.py:423 (the actor marks it running first,
    # ptt.py:556/1177, so only a direct call makes this move); skipped after a rejection orchestrator.py:482.
    _S.READY: frozenset({_S.RUNNING, _S.COMPLETED, _S.SKIPPED}),
    # Back to ready only when it asked for approval and was not granted, so it did not run (orchestrator.py:323/:408);
    # verified orchestrator.py:347/:423; failed orchestrator.py:319/:330/:343; skipped by a dry run orchestrator.py:310
    # or a resume longtask.py:357.
    _S.RUNNING: frozenset({_S.READY, _S.COMPLETED, _S.FAILED, _S.SKIPPED}),
    # Tried again orchestrator.py:362; found done by a retry's check (supervise.py:372-373, longtask.py:357).
    _S.FAILED: frozenset({_S.RUNNING, _S.COMPLETED}),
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
