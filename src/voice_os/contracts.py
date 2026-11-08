"""Typed observation, action and result records over the existing runtime.

These name what the code already does; the registry, the policy gate and the
audit log stay where they are. A result's outcome is read from the audit
records a step wrote, so every caller judges success the same way:
docs/architecture/task-orchestration.md has the table.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Outcome(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"
    WAITING = "waiting_approval"
    # The action may have happened but was not confirmed. It is never retried.
    UNKNOWN = "unknown"


# Worst first: a step's outcome is the worst among the records it wrote.
_SEVERITY = (Outcome.UNKNOWN, Outcome.FAILED, Outcome.CANCELLED, Outcome.BLOCKED, Outcome.WAITING, Outcome.SUCCEEDED)
_NOT_RUN = frozenset(
    {"dry run", "read only", "blocked", "unknown capability", "arguments do not match", "privileged argument"}
)
# The key may already have been pressed or the work may have started. A click after which its window was no longer
# shown (voice_os.clicks) may have done anything.
_UNCONFIRMED = frozenset({"timeout", "error", "title unchanged", "no read-back", "nothing changed after click",
                          "window gone after click"})


@dataclass(frozen=True)
class Observation:
    """The window the person was using, as the window manager reported it. Not ground truth."""

    captured_at: float
    window_id: int | None
    app_kind: str
    app_label: str
    title: str
    source: str = "window_manager"

    def fresh(self, now: float, max_age: float) -> bool:
        return now - self.captured_at <= max_age


@dataclass(frozen=True)
class ActionRequest:
    operation_id: str
    capability: str
    arguments: Mapping[str, str]
    tier: int
    idempotent: bool


@dataclass(frozen=True)
class ActionResult:
    outcome: Outcome
    said: str
    evidence: tuple[str, ...] = field(default_factory=tuple)
    capabilities: tuple[str, ...] = field(default_factory=tuple)

    @property
    def done(self) -> bool:
        return self.outcome is Outcome.SUCCEEDED


def observe(desktop: Any, clock: Callable[[], float] = time.time) -> Observation:
    """The window under Voice OS, or the active one when Voice OS is not in front."""
    from voice_os.dictation import window_in_use

    target = window_in_use(desktop)
    if target is None:
        return Observation(clock(), None, "", "", "")
    return Observation(clock(), target.wid, target.kind, target.label, target.title)


def request_for(capability: str, arguments: Mapping[str, str], capabilities: Mapping[str, Any], operation_id: str = "") -> ActionRequest | None:
    """The typed request for a registered capability; None for a name the registry does not have."""
    spec = capabilities.get(capability)
    if spec is None:
        return None
    return ActionRequest(operation_id, capability, dict(arguments), int(spec.tier), bool(spec.idempotent))


def classify(record: Mapping[str, Any]) -> Outcome:
    """One audit record's outcome."""
    approval = str(record.get("approval") or "")
    evidence = str(record.get("evidence") or "")
    if approval == "pending":
        return Outcome.WAITING
    if approval == "cancelled" or evidence == "cancelled":
        return Outcome.CANCELLED
    if approval in {"rejected", "expired"} or evidence in _NOT_RUN:
        return Outcome.BLOCKED
    if record.get("verified") is True:
        return Outcome.SUCCEEDED
    if evidence in _UNCONFIRMED or (record.get("capability") == "insert_text" and evidence == "read-back differed"):
        return Outcome.UNKNOWN
    return Outcome.FAILED


def result_from_records(records: Iterable[Mapping[str, Any]], said: str) -> ActionResult:
    """What one spoken step achieved, judged from the audit records it wrote.

    A step that wrote nothing could not be checked, so it is UNKNOWN.
    """
    items = list(records)
    if not items:
        return ActionResult(Outcome.UNKNOWN, said)
    outcomes = [classify(item) for item in items]
    worst = min(outcomes, key=_SEVERITY.index)
    return ActionResult(
        worst,
        said,
        tuple(str(item.get("evidence") or "") for item in items),
        tuple(str(item.get("capability") or "") for item in items),
    )
