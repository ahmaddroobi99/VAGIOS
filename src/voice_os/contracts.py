"""Typed observation, action and result records over the existing runtime.

These name what the code already does; the registry, the policy gate and the
audit log stay where they are. A result's outcome is read from the audit
records a step wrote, so every caller judges success the same way:
docs/architecture/task-orchestration.md has the table.

The outcome states of REQ-P7-002 (docs/AIOS_REQUIREMENTS_PHASE7_8.md) map
onto these classes:

- PENDING: WAITING, a step waiting for its approve (approval "pending").
- RUNNING: not an outcome. The task store marks a step "running" while it
  runs (voice_os.orchestrator) and leaves it so when it ended UNKNOWN.
- VERIFIED_SUCCESS: SUCCEEDED, a record with verified true; its evidence
  says what was seen.
- UNVERIFIED: UNKNOWN. The action may have happened (a key pressed, a click
  made, work started) but its effect was not seen, as classify reads the
  evidence (_UNCONFIRMED); a step that wrote no record is UNKNOWN too. It is
  never retried.
- VERIFIED_FAILURE: FAILED, every other unverified record: the step refused
  before acting, or a check afterwards found the effect absent ("text still
  before the cursor" after Enter). An action that may have happened unseen
  records evidence from _UNCONFIRMED instead.
- CANCELLED: CANCELLED, a stop or a cancelled approval.
- TIMED_OUT: UNKNOWN with evidence "timeout": the work may have started.

BLOCKED (policy, a rejected or expired approval, a dry run, read only, a
stored spec the registry no longer matches) is a step that did not run.

A step of a task is an ActionSpec (Phase 8, REQ-P8-006.1): the capability,
its checked arguments, the target they name, the tier and approval from the
registry, idempotence, retries, time limit and the check that verifies it.
It is made once, when the step's words are planned, kept with the task, and
run from these fields, never planned again from the words.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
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
# A stored spec whose capability, arguments or tier the registry no longer gives is refused (Runtime.run_spec).
STALE_SPEC = "spec no longer matches the registry"
_NOT_RUN = frozenset(
    {"dry run", "read only", "blocked", "unknown capability", "arguments do not match", "privileged argument",
     STALE_SPEC}
)
# The key may already have been pressed or the work may have started. A click after which its window was no longer
# shown (voice_os.clicks) may have done anything.
_UNCONFIRMED = frozenset({
    "timeout", "error", "title unchanged", "no read-back", "nothing changed after click", "window gone after click",
    # send_message: Enter was pressed once and the box, or the agent's screen, did not show what it did.
    "no read-back after Enter", "screen unchanged after Enter",
})


@dataclass(frozen=True)
class TargetRef:
    """What a step acts on: a window, a browser tab, a project, a file or a job id."""

    kind: str
    name: str = ""
    window_id: int | None = None
    pid: int | None = None
    title: str = ""
    geometry: tuple[int, int, int, int] | None = None
    app_kind: str = ""
    url: str = ""
    tab_id: int | None = None
    path: str = ""
    project_root: str = ""
    job_id: str = ""
    bound_from: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.kind, str) or not self.kind or not isinstance(self.name, str):
            raise ValueError("a target has a kind and a name in words")
        if self.window_id is not None and (isinstance(self.window_id, bool) or not isinstance(self.window_id, int)):
            raise ValueError("a window id is a number")
        if self.pid is not None and (isinstance(self.pid, bool) or not isinstance(self.pid, int)):
            raise ValueError("a pid is a number")
        if self.tab_id is not None and (isinstance(self.tab_id, bool) or not isinstance(self.tab_id, int)):
            raise ValueError("a tab id is a number")
        if self.geometry is not None and (
            not isinstance(self.geometry, tuple) or len(self.geometry) != 4 or any(not isinstance(v, int) for v in self.geometry)
        ):
            raise ValueError("geometry is a 4-tuple of integers")

    def fingerprint(self) -> str:
        """A short fingerprint of the target identity."""
        items = [
            self.kind,
            self.name,
            self.window_id,
            self.pid,
            self.title,
            self.app_kind,
            self.url,
            self.tab_id,
            self.path,
            self.project_root,
            self.job_id,
            self.bound_from,
        ]
        raw = json.dumps([item for item in items if item not in (None, "")], ensure_ascii=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def matches(self, ctx: "DesktopContext") -> str:
        """A blank string means the target still matches the current observation."""
        if self.kind == "window":
            if ctx.window.window_id is not None and self.window_id is not None and ctx.window.window_id != self.window_id:
                return "window changed"
            if self.title and ctx.window.title and self.title != ctx.window.title:
                return "title changed"
            if self.app_kind and ctx.window.app_kind and self.app_kind != ctx.window.app_kind:
                return "app changed"
            return ""
        if self.kind == "tab":
            if ctx.tab is None:
                return "tab missing"
            if self.tab_id is not None and ctx.tab.tab_id is not None and self.tab_id != ctx.tab.tab_id:
                return "tab changed"
            if self.url and ctx.tab.url and self.url != ctx.tab.url:
                return "page changed"
            return ""
        if self.kind == "project":
            return "" if ctx.project == self.name else "project changed"
        return ""


@dataclass(frozen=True)
class DesktopContext:
    """The window, browser tab and user context seen at one moment, plus where each field came from."""

    captured_at: float
    window: TargetRef
    tab: TargetRef | None = None
    focused: str | None = None
    selection: str | None = None
    project: str = ""
    task_id: str = ""
    sources: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "window", self.window)
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))

    def fresh(self, now: float, max_age: float) -> bool:
        return now - self.captured_at <= max_age


@dataclass(frozen=True)
class Observation:
    """Compatibility record: the window the person was using, as the window manager reported it. Not ground truth."""

    captured_at: float
    window_id: int | None
    app_kind: str
    app_label: str
    title: str
    source: str = "window_manager"

    @property
    def window(self) -> TargetRef:
        return TargetRef(kind="window", name=self.app_label, window_id=self.window_id, title=self.title, app_kind=self.app_kind)

    def fresh(self, now: float, max_age: float) -> bool:
        return now - self.captured_at <= max_age


@dataclass(frozen=True)
class ActionRequest:
    operation_id: str
    capability: str
    arguments: Mapping[str, str]
    tier: int
    idempotent: bool


# What the person says before a step of each tier runs (voice_os.policy.gate, voice_os.approvals.PHRASES).
APPROVALS = {0: "none", 1: "none", 2: "approve", 3: "approve submit"}
# The arguments that name what a step acts on, in the order they are looked for, and the kind of target each is.
_TARGET_KEYS = (("window", "window"), ("app", "app"), ("site", "site"), ("page", "site"), ("project", "project"),
                ("path", "file"), ("file", "file"), ("folder", "folder"), ("agent", "job"))


def target_of(arguments: Mapping[str, str]) -> TargetRef:
    """The target a step's arguments name: a bound window by its id and title, else the first naming argument; a
    window not bound yet (voice_os.windows.UNBOUND) and named by nothing else is the window in use when it starts."""
    wid = str(arguments.get("wid", ""))
    if wid.isdigit():
        return TargetRef("window", str(arguments.get("title", "")), int(wid))
    for key, kind in _TARGET_KEYS:
        value = arguments.get(key)
        if value:
            return TargetRef(kind, str(value))
    return TargetRef("window") if "wid" in arguments else TargetRef("none")


@dataclass(frozen=True)
class ActionSpec:
    """One step of a task, typed and planned once (REQ-P8-006.1; the fields of docs/PHASE8_REQUIREMENTS.md §8.1).

    Made when the step's words are planned (voice_os.runtime.Runtime.spec_for), kept with the task (the task store,
    a plan's step) and run from these fields (Runtime.run_spec): the words are kept for display only. The tier and
    approval come from the registry, never from a model or a page, and are checked against it again before the
    step runs. Constructing one with a field missing or wrong raises.
    """

    # "<task id>:<step index>", given when the task is stored; "" before.
    action_id: str
    capability: str
    # As planned and checked by the registry (registry.validate); read only.
    arguments: Mapping[str, str]
    target: TargetRef
    # registry.tier_for(capability, arguments) when planned, and the words that approve that tier.
    tier: int
    approval: str
    idempotent: bool
    retry_limit: int
    timeout_s: float
    # How the step is verified: the capability's own check of the observed state, by module and name.
    verification: str
    # The goal line the plan, "Say approve to …" and the audit log use, and what should be true afterwards.
    goal: str
    expects: str
    # The words the step came from, for display only.
    phrase: str

    def __post_init__(self) -> None:
        if not isinstance(self.capability, str) or not self.capability:
            raise ValueError("an action needs a capability")
        if not all(isinstance(key, str) and isinstance(value, str) for key, value in dict(self.arguments).items()):
            raise ValueError("arguments must be words")
        object.__setattr__(self, "arguments", MappingProxyType(dict(self.arguments)))
        if not isinstance(self.target, TargetRef):
            raise ValueError("an action needs a target")
        if isinstance(self.tier, bool) or self.tier not in APPROVALS:
            raise ValueError(f"tier {self.tier!r} is not one a step can have")
        if self.approval != APPROVALS[self.tier]:
            raise ValueError(f"tier {self.tier} is approved by {APPROVALS[self.tier]!r}, not {self.approval!r}")
        if not isinstance(self.idempotent, bool):
            raise ValueError("idempotent must be true or false")
        if isinstance(self.retry_limit, bool) or not isinstance(self.retry_limit, int) or self.retry_limit < 0:
            raise ValueError("retry_limit must be a whole number, 0 or more")
        if isinstance(self.timeout_s, bool) or not isinstance(self.timeout_s, (int, float)) or self.timeout_s <= 0:
            raise ValueError("timeout_s must be a number of seconds")
        for name in ("action_id", "verification", "goal", "expects", "phrase"):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be text")

    def digest(self) -> str:
        """SHA-256 over what the step does: capability, arguments, the target's fingerprint, tier and goal line."""
        raw = json.dumps([self.capability, dict(sorted(self.arguments.items())), self.target.fingerprint(),
                          self.tier, self.goal])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def to_json(self) -> dict[str, Any]:
        return {"action_id": self.action_id, "capability": self.capability, "arguments": dict(self.arguments),
                "target": {"kind": self.target.kind, "name": self.target.name, "window_id": self.target.window_id},
                "tier": self.tier, "approval": self.approval, "idempotent": self.idempotent,
                "retry_limit": self.retry_limit, "timeout_s": self.timeout_s, "verification": self.verification,
                "goal": self.goal, "expects": self.expects, "phrase": self.phrase, "digest": self.digest()}

    @staticmethod
    def from_json(raw: Any) -> ActionSpec | str:
        """A stored spec, or why it is refused: a field missing or of the wrong kind, a tier no step can have, or a
        digest that does not match the fields (the row changed after it was written)."""
        if not isinstance(raw, Mapping):
            return "the stored step is not a record"
        try:
            target = raw["target"]
            if not isinstance(target, Mapping):
                return "its target is not a record"
            arguments = raw["arguments"]
            if not isinstance(arguments, Mapping):
                return "its arguments are not a record"
            spec = ActionSpec(
                action_id=raw["action_id"], capability=raw["capability"], arguments=arguments,
                target=TargetRef(target["kind"], target["name"], target["window_id"]), tier=raw["tier"],
                approval=raw["approval"], idempotent=raw["idempotent"], retry_limit=raw["retry_limit"],
                timeout_s=raw["timeout_s"], verification=raw["verification"], goal=raw["goal"],
                expects=raw["expects"], phrase=raw["phrase"],
            )
        except KeyError as missing:
            return f"its field {missing.args[0]} is missing"
        except (TypeError, ValueError) as wrong:
            return str(wrong)
        if raw.get("digest") != spec.digest():
            return "it was changed after it was stored"
        return spec


@dataclass(frozen=True)
class ActionResult:
    outcome: Outcome
    said: str
    evidence: tuple[str, ...] = field(default_factory=tuple)
    capabilities: tuple[str, ...] = field(default_factory=tuple)

    @property
    def done(self) -> bool:
        return self.outcome is Outcome.SUCCEEDED


def observe(
    desktop: Any,
    *,
    bridge: Any = None,
    project: str = "",
    task_id: str = "",
    focus: bool = False,
    selection: bool = False,
    clock: Callable[[], float] = time.monotonic,
) -> Observation | DesktopContext:
    """The window under Voice OS, or the active one when Voice OS is not in front.

    The legacy call path still returns a compact Observation for existing callers. Phase 8 callers may request a
    full DesktopContext with the window, the browser tab, focus and selection metadata, and the task/project ids.
    """
    from voice_os.dictation import window_in_use

    target = window_in_use(desktop)
    now = clock()
    if target is None:
        empty = Observation(now, None, "", "", "")
        if bridge is None and project == "" and task_id == "" and not focus and not selection:
            return empty
        return DesktopContext(
            captured_at=now,
            window=TargetRef(kind="window", name="", window_id=None, title="", app_kind=""),
            tab=None,
            focused=None if not focus else None,
            selection=None if not selection else None,
            project=project,
            task_id=task_id,
            sources={"window": "none", "tab": "none", "focused": "none", "selection": "none", "project": "none", "task_id": "none"},
        )

    window = TargetRef(
        kind="window",
        name=target.label,
        window_id=target.wid,
        pid=getattr(target, "pid", None),
        title=target.title,
        app_kind=getattr(target, "kind", ""),
    )
    if bridge is None and project == "" and task_id == "" and not focus and not selection:
        return Observation(now, window.window_id, window.app_kind, window.name, window.title, "window_manager")

    tab = None
    if bridge is not None:
        bridge_state = getattr(bridge, "snapshot", None)
        if callable(bridge_state):
            data = bridge_state()
            if isinstance(data, Mapping):
                tab = TargetRef(
                    kind="tab",
                    name=str(data.get("title") or data.get("name") or target.title),
                    window_id=window.window_id,
                    pid=window.pid,
                    title=str(data.get("title") or target.title),
                    app_kind=window.app_kind,
                    url=str(data.get("url") or ""),
                    tab_id=data.get("tab_id"),
                )
    if tab is None and getattr(target, "title", ""):
        tab = TargetRef(kind="tab", name=target.title, window_id=window.window_id, pid=window.pid, title=target.title, app_kind=window.app_kind)

    focused = None
    if focus:
        focused = ""
        try:
            focused = str(getattr(desktop, "focused", "") or "")
        except Exception:
            focused = None
    selection_value = None
    if selection:
        selection_value = ""  # selection is only read on explicit request; do not guess.

    sources = {
        "window": "window_manager",
        "tab": "bridge" if tab is not None and bridge is not None else "title" if tab is not None else "none",
        "focused": "atspi" if focused is not None else "none",
        "selection": "atspi" if selection_value is not None else "none",
        "project": "store" if project else "none",
        "task_id": "store" if task_id else "none",
    }
    return DesktopContext(
        captured_at=now,
        window=window,
        tab=tab,
        focused=focused if focus else None,
        selection=selection_value if selection else None,
        project=project,
        task_id=task_id,
        sources=sources,
    )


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
