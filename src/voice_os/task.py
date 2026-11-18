"""One planned task. The permission check does not trust these fields alone."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from voice_os.contracts import ActionSpec, TargetRef

if TYPE_CHECKING:
    from voice_os.snapshot import ContextSnapshot


@dataclass
class Step:
    id: str
    capability: str
    arguments: dict[str, str]
    expects: str
    timeout_s: float
    retry_limit: int
    idempotent: bool
    recovery: str
    on_cancel: str
    target: TargetRef | None = None
    prepared: ActionSpec | None = None
    # What Voice OS saw when a tier 2 or 3 step was prepared, compared again just before it runs (voice_os.snapshot).
    # Observation only: never part of its approval.
    seen: ContextSnapshot | None = None
    # The tier registry.tier_for computed for this step when it began (Runtime._begin_step), which the gate decided
    # with; None before. Its audit records carry it as step_tier (C1 §9 Q2).
    computed_tier: int | None = None


@dataclass
class Task:
    id: str
    goal: str
    risk: int
    steps: list[Step]
    status: str = "planned"
    evidence: list[str] = field(default_factory=list)
    # The stored ActionSpec this task was made from ("<task id>:<step index>", voice_os.contracts); "" for none.
    action_id: str = ""


# What a page summary sends, said in its plan (voice_os.codehelp: MAX_CONTEXT_CHARS, files._withhold).
PAGE_SENT = (" It sends the page's title and up to 6,000 characters of its text; lines that look like keys or "
             "passwords are left out.")


def describe(task: Task) -> str:
    state = task.status.replace("_", " ")
    goal = task.goal.strip().rstrip(".")
    # A step that sends files, screen words, the person's words or a page to cloud models lists every one, in order
    # (voice_os.llm.route_label); a page's text says how much of it goes (cloudsend.SENDS, codehelp.MAX_CONTEXT_CHARS).
    cloud = [step for step in task.steps if step.arguments.get("route") not in (None, "local")]
    sent = "".join(f" It may send them to, in order: {step.arguments['route']}."
                   + (PAGE_SENT if step.arguments.get("sends") == "page" else "") for step in cloud)
    return f"Plan: {goal}. {state}.{sent}"
