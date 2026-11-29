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
  before the cursor" after Enter, "field marked invalid after submit"). An
  action that may have happened unseen records evidence from _UNCONFIRMED
  instead.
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
import re
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any

from voice_os.authz import CATEGORIES, CONTRACT_SCHEMA, EFFECT_KINDS, REVERSIBLE, Category, EffectKind, Reversible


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
# A step at tier 2 or 3 refused because the desktop it was asked about changed before it ran (voice_os.snapshot).
STALE_CONTEXT = "context stale"
# Stop came after a step's run had begun (voice_os.runtime.Runtime._stopped): it may have acted before it saw Stop.
STOPPED_PART_WAY = "stopped while it ran"
# Joined by the runtime to a step's own check when its run returned after its time limit (Runtime._once). It says
# when, not what: the check before it decides the class (round 1 of honest-outcomes, C1).
OVERDUE = "; finished after its time limit"
_NOT_RUN = frozenset(
    {"dry run", "read only", "blocked", "unknown capability", "arguments do not match", "privileged argument",
     STALE_SPEC, "target changed", "target unavailable", STALE_CONTEXT,
     # RFC-01's gateway refused it at the effect, before it began: no live grant, or no record of the attempt
     # could be kept (voice_os.authgate.Unauthorised, Unrecorded; the auth review's L3).
     "no live grant", "effect log unavailable"}
)
# The key may already have been pressed or the work may have started. A click after which its window was no longer
# shown (voice_os.clicks) may have done anything.
_UNCONFIRMED = frozenset({
    "timeout", "error", "title unchanged", "no read-back", "nothing changed after click", "window gone after click",
    # menu_key (voice_os.menus): the key was pressed and its window was no longer shown afterwards.
    "window gone after key",
    # send_message: Enter was pressed once and the box, or the agent's screen, did not show what it did.
    "no read-back after Enter", "screen unchanged after Enter",
    # submit_form (voice_os.forms): the form's submit button was pressed once and the form, read again, did not
    # show what the press did: still there, gone with no new window title, or not read again in its window.
    "form still there after submit", "form gone, no new title after submit", "form not read after submit",
    # RFC-01's effect guard refused a later effect of a step that had started (enforce mode, A9; voice_os.authgate).
    "permission ended part way",
    # A step's worker past its time limit (voice_os.runtime.Runtime._once and _late): refused its notes write after
    # its work, it finished unchecked, or it stopped at its own check after acting for its whole limit. Each may
    # have acted; tests/test_honest_outcomes.py collects every evidence the runtime writes so none is forgotten.
    "outcome unknown after its time limit", "finished after its time limit; not verified", "ended after its time limit",
    # Stop came after the step's run had begun (N-tasks-1): it may have acted before it saw Stop.
    STOPPED_PART_WAY,
})


def private_evidence(evidence: str) -> str:
    """Keep only fixed outcome codes or a length, preserving uncertainty without recording screen words."""
    if evidence.removesuffix(OVERDUE) in _NOT_RUN | _UNCONFIRMED | {
        "cancelled", "read-back differed", "VS Code's title changed while it was read",
    }:
        return evidence
    return f"Private evidence: {len(evidence)} characters."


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


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class ObservedTarget:
    """A window, or the browser tab it shows, as observe_context saw it (Phase 8, REQ-P8-001.1). Data only: it has no
    fingerprint and is never compared with an approved target. What a step acts on is a TargetRef, bound and checked
    again just before the step runs by voice_os.targets.locate and changed, which read the desktop themselves."""

    kind: str
    name: str = ""
    window_id: int | None = None
    pid: int | None = None
    # The plain title (voice_os.dictation.plain_title): the unsaved mark that comes and goes is not in it.
    title: str = ""
    geometry: tuple[int, int, int, int] | None = None
    app_kind: str = ""
    # As voice_os.pagecontrol.source_link keeps an address: no user name or password, no private query values.
    url: str = ""
    tab_id: int | None = None

    def __post_init__(self) -> None:
        if self.kind not in {"window", "tab"} or not isinstance(self.name, str) or not isinstance(self.title, str):
            raise ValueError("an observed target is a window or a tab, with its name and title in words")
        if any(value is not None and not _whole(value) for value in (self.window_id, self.pid, self.tab_id)):
            raise ValueError("a window id, pid or tab id is a number")
        if self.geometry is not None and (not isinstance(self.geometry, tuple) or len(self.geometry) != 4
                                          or not all(_whole(value) for value in self.geometry)):
            raise ValueError("geometry is four whole numbers")


@dataclass(frozen=True)
class DesktopContext:
    """The window in use, its browser tab and the work in hand at one moment, with where each field came from:
    "window_manager", "bridge", "title", "atspi", "store", or "none" for a field that was not read (REQ-P8-001.3).
    Observation only: it authorizes nothing (voice_os.targets binds and checks what a step acts on)."""

    captured_at: float
    window: ObservedTarget
    tab: ObservedTarget | None = None
    focused: str | None = None
    selection: str | None = None
    project: str = ""
    task_id: str = ""
    sources: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))

    def fresh(self, now: float, max_age: float) -> bool:
        return now - self.captured_at <= max_age


@dataclass(frozen=True)
class ActionRequest:
    operation_id: str
    capability: str
    arguments: Mapping[str, str]
    tier: int
    idempotent: bool


# The capability contract (Phase 8 roadmap task 2, REQ-P8-006.2): what every capability states, with no default.
# How well its check can see that the step worked: the effect itself; only that it was delivered (keys pressed, a
# click landed, a job handed over); or only its own reply.
VERIFY_LEVELS = frozenset({"effect", "delivered", "self_reported"})
# How it acts: keys or pointer clicks into a window, the accessibility tree, the Firefox add-on, a program it starts
# (a launcher, a window-manager request, tests, a command, an agent), files it writes, a language model, only Voice
# OS's own words and windows, or only reading.
METHODS = frozenset({"keys", "click", "atspi", "bridge", "subprocess", "file", "model", "speech", "read"})
# What it acts on. The first five exist before the step starts and can change while it waits (BOUND_KINDS: they are
# bound and checked again just before the step runs, voice_os.targets); then a folder it makes something in, an app it
# opens or stops, a site it opens, or nothing.
BOUND_KINDS = frozenset({"window", "tab", "file", "project", "job"})
TARGET_KINDS = BOUND_KINDS | {"folder", "app", "site", "none"}
_PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")
# A capability's name, as a rollback names it (the conformance test checks that it is registered).
_NAME = re.compile(r"[a-z][a-z0-9_]*")


def contract_problem(tier: int, retry_limit: int, idempotent: object, verify_level: object, method: object,
                     expects: object, target_kind: object, arguments: frozenset[str], *, effects: object,
                     category: object, rollback: object, reversible: object) -> str:
    """Why a capability's contract cannot stand, or "": a value outside its closed set, no expected outcome, an
    outcome naming an argument the capability does not take, a tier 3 step marked idempotent (it submits, sends,
    deletes, publishes or installs: never repeated), retries for a step that is not idempotent or above tier 1,
    effects that are not a frozenset of voice_os.authz's kinds (the empty set states it only reads or computes), a
    category or reversibility outside voice_os.authz's sets, a rollback that is not a capability's name or "", an
    irreversible action that names a rollback, or a read that is not reversible."""
    if not isinstance(effects, frozenset):
        return "effects must be a frozenset of effect kinds (frozenset() for an action that only reads or computes)"
    unknown_effects = sorted(str(kind) for kind in effects - EFFECT_KINDS)
    if unknown_effects:
        return f"effect {unknown_effects[0]!r} is not one of {sorted(EFFECT_KINDS)}"
    if category not in CATEGORIES:
        return f"category {category!r} is not one of {sorted(CATEGORIES)}"
    if reversible not in REVERSIBLE:
        return f"reversible {reversible!r} is not one of {sorted(REVERSIBLE)}"
    if not isinstance(rollback, str) or (rollback and not _NAME.fullmatch(rollback)):
        return "rollback must name the capability that undoes it, or be \"\" for none"
    if reversible == "no" and rollback:
        return "an irreversible action names no rollback"
    if not effects and reversible != "yes":
        return "an action that only reads or computes is reversible"
    if not isinstance(idempotent, bool):
        return "idempotent must be true or false"
    if verify_level not in VERIFY_LEVELS:
        return f"verify_level {verify_level!r} is not one of {sorted(VERIFY_LEVELS)}"
    if method not in METHODS:
        return f"method {method!r} is not one of {sorted(METHODS)}"
    if target_kind not in TARGET_KINDS:
        return f"target_kind {target_kind!r} is not one of {sorted(TARGET_KINDS)}"
    if not isinstance(expects, str) or not expects.strip():
        return "expects must say what is true afterwards"
    unknown = sorted(set(_PLACEHOLDER.findall(expects)) - set(arguments))
    if unknown:
        return f"expects names {unknown[0]}, which is not an argument"
    if tier >= 3 and idempotent:
        return "a tier 3 step is never idempotent"
    if retry_limit > 0 and (not idempotent or tier > 1):
        return "only an idempotent step of tier 0 or 1 may be retried"
    return ""


@dataclass(frozen=True)
class Capability:
    name: str
    tier: int
    timeout_s: float
    retry_limit: int
    idempotent: bool
    arguments: frozenset[str]
    run: Callable[[dict[str, str], Any], str]
    verify: Callable[[dict[str, str], Any, str], tuple[bool, str]]
    # What the step will do, shown before its approval is asked (Phase 7: a preview before writing a file):
    # (sentence, ready). Not ready: nothing would be done, so the approval is not asked and the sentence is said.
    preview: Callable[[dict[str, str], Any], tuple[str, bool]] | None = None
    # The rest of the contract (Phase 8 roadmap task 2, REQ-P8-006.2), stated by every entry with no default, as
    # ``idempotent`` is: the best level ``verify`` can reach, how the step acts, what is true afterwards ("{argument}"
    # is filled in from the step) and what it acts on (voice_os.contracts: the closed sets; voice_os.targets binds
    # the kinds that can change while a step waits).
    verify_level: str = field(kw_only=True)
    method: str = field(kw_only=True)
    expects: str = field(kw_only=True)
    target_kind: str = field(kw_only=True)
    # What it does to the world (voice_os.authz.EffectKind, C1.1), every kind it may use for any arguments; the empty
    # set states that it only reads or computes on this machine. ``memory``: it changes what Voice OS keeps about the
    # person, so read-only mode blocks it even at tier 0 (voice_os.policy.gate). Runtime._log writes them into each
    # record of its steps.
    effects: frozenset[EffectKind] = field(kw_only=True)
    # Which of the directive's categories it is in, whether what it does can be undone ("yes", "partial", "no"), and
    # the capability that undoes it ("" for none) (voice_os.authz, C1.2). Runtime._log writes them too.
    category: Category = field(kw_only=True)
    rollback: str = field(kw_only=True)
    reversible: Reversible = field(kw_only=True)

    valid: Callable[[dict[str, str]], bool] | None = None
    goal: Callable[[dict[str, str]], str] | None = None
    tier_of: Callable[[dict[str, str]], int] | None = None
    bind: Callable[[dict[str, str], Any], str] | None = None
    private: bool = False
    # Additional fields a binder may supply; the spoken/parser arguments remain unchanged.
    bound_arguments: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        problem = contract_problem(self.tier, self.retry_limit, self.idempotent, self.verify_level, self.method,
                                   self.expects, self.target_kind, self.arguments, effects=self.effects,
                                   category=self.category, rollback=self.rollback, reversible=self.reversible)
        if problem:
            raise ValueError(f"{self.name}: {problem}")

    def locate(self, arguments: Mapping[str, str], ctx: Any) -> TargetRef | str:
        """Bind this contract's target before approval, without performing the action."""
        from voice_os.targets import locate

        return locate(self.name, self.target_kind, arguments, ctx)


def contract_keys(capability: Capability, step_tier: int | None = None) -> dict[str, Any]:
    """The contract keys of each audit record of ``capability``'s step (C1 §9 Q2; voice_os.runtime.Runtime._log):
    contract data only, never the person's words or a page's text. ``step_tier``: the tier registry.tier_for computed
    for the step, which the gate decided with; left out of a record written before it was computed. Keys are only added
    to the audit record, never renamed (ADR-0009), so a reader of an older file finds every key it knew."""
    keys: dict[str, Any] = {"effects": sorted(capability.effects), "category": capability.category,
                            "reversible": capability.reversible, "rollback": capability.rollback,
                            "contract_schema": CONTRACT_SCHEMA}
    return keys if step_tier is None else {**keys, "step_tier": step_tier}


def expected(expects: str, arguments: Mapping[str, str]) -> str:
    """A capability's expected outcome with the step's arguments in it ("{query}" becomes the words searched)."""
    return _PLACEHOLDER.sub(lambda found: str(arguments.get(found.group(1), found.group(0))), expects)


# Format 3 adds the required method/verification level and the observed target identity to the digest; format 4
# adds the words, which a pack's claim is read from when the step runs (voice_os.runtime.Runtime.run_spec).
# Older action specs cannot silently inherit a new execution contract; the task must be planned again.
SPEC_FORMAT = 4
OLDER = "it was stored by an older Voice OS"
# What the person says before a step of each tier runs (voice_os.policy.gate, voice_os.approvals.PHRASES).
APPROVALS = {0: "none", 1: "none", 2: "approve", 3: "approve submit"}
# The arguments that name what a step acts on, in the order they are looked for, and the kind of target each is.
_TARGET_KEYS = (("window", "window"), ("app", "app"), ("site", "site"), ("page", "site"), ("project", "project"),
                ("path", "file"), ("file", "file"), ("folder", "folder"), ("agent", "job"))


@dataclass(frozen=True)
class TargetRef:
    """What a step acts on, by identity: the window, app, site, project, file, folder or coding agent its arguments
    name ("none" when they name nothing). A window found when the step starts ("this window") carries its id once
    the step is bound to it (voice_os.windows.BOUND); before that ``window_id`` is None."""

    kind: str
    name: str = ""
    window_id: int | None = None
    identity: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.kind, str) or not self.kind or not isinstance(self.name, str):
            raise ValueError("a target has a kind and a name in words")
        if self.kind not in TARGET_KINDS:
            raise ValueError(f"a target's kind is one of {sorted(TARGET_KINDS)}, not {self.kind!r}")
        if self.window_id is not None and (isinstance(self.window_id, bool) or not isinstance(self.window_id, int)):
            raise ValueError("a window id is a number")
        if not isinstance(self.identity, str):
            raise ValueError("a target identity is text")

    def fingerprint(self) -> str:
        """A short fingerprint of the identity (SHA-256 over kind, name and window id)."""
        raw = json.dumps([self.kind, self.name, self.window_id, self.identity])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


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


def target_for(kind: str, arguments: Mapping[str, str]) -> TargetRef:
    """The target of a step of a capability whose target_kind is ``kind``: named as its arguments name it
    (target_of), of the capability's own kind."""
    named = target_of(arguments)
    return TargetRef(kind, named.name, named.window_id)


@dataclass(frozen=True)
class ActionSpec:
    """One step of a task, typed and planned once (REQ-P8-006.1; the fields of docs/PHASE8_REQUIREMENTS.md §8.1).

    Made when the step's words are planned (voice_os.runtime.Runtime.spec_for), kept with the task (the task store,
    a plan's step) and run from these fields (Runtime.run_spec): the words are never planned again. The tier and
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
    # How the step is verified: the capability's own check of the observed state, by module and name, and the best
    # level that check can reach (VERIFY_LEVELS); how it acts (METHODS). Both from the capability's contract.
    verification: str
    verify_level: str
    method: str
    # The goal line the plan, "Say approve to …" and the audit log use, and what should be true afterwards.
    goal: str
    expects: str
    # The words the step came from: said in the plan, and what a pack's claim is read from when a spec with no bound
    # target or preview runs (voice_os.runtime.Runtime.run_spec); never planned again.
    phrase: str
    # SHA-256 of the exact preview, without persisting its potentially private words.
    preview_digest: str = ""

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
        for name in ("action_id", "verification", "goal", "expects", "phrase", "preview_digest"):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be text")
        if self.verify_level not in VERIFY_LEVELS:
            raise ValueError(f"verify_level {self.verify_level!r} is not one of {sorted(VERIFY_LEVELS)}")
        if self.method not in METHODS:
            raise ValueError(f"method {self.method!r} is not one of {sorted(METHODS)}")
        if self.tier >= 3 and self.idempotent:
            raise ValueError("a tier 3 step is never idempotent")
        if self.retry_limit > 0 and (not self.idempotent or self.tier > 1):
            raise ValueError("only an idempotent step of tier 0 or 1 may be retried")

    def digest(self) -> str:
        """SHA-256 over what the step does and how it runs: every field but the action id (given when the task is
        stored). A stored row whose time limit, retries, idempotence, expected outcome, check or words were changed
        after it was written no longer matches, as one whose capability or arguments were."""
        raw = json.dumps([self.capability, dict(sorted(self.arguments.items())), self.target.fingerprint(),
                          self.tier, self.goal, self.timeout_s, self.idempotent, self.retry_limit, self.expects,
                          self.verification, self.verify_level, self.method, self.preview_digest, self.phrase])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def to_json(self) -> dict[str, Any]:
        return {"action_id": self.action_id, "capability": self.capability, "arguments": dict(self.arguments),
                "target": {"kind": self.target.kind, "name": self.target.name, "window_id": self.target.window_id,
                           "identity": self.target.identity},
                "tier": self.tier, "approval": self.approval, "idempotent": self.idempotent,
                "retry_limit": self.retry_limit, "timeout_s": self.timeout_s, "verification": self.verification,
                "verify_level": self.verify_level, "method": self.method, "goal": self.goal, "expects": self.expects,
                "phrase": self.phrase, "preview_digest": self.preview_digest, "digest": self.digest(), "format": SPEC_FORMAT}

    @staticmethod
    def from_json(raw: Any) -> ActionSpec | str:
        """A stored spec, or why it is refused: written by an older Voice OS (no SPEC_FORMAT), a field missing or of
        the wrong kind, a tier no step can have, or a digest that does not match the fields (the row changed after
        it was written)."""
        if not isinstance(raw, Mapping):
            return "the stored step is not a record"
        if raw.get("format") != SPEC_FORMAT:
            return OLDER
        try:
            target = raw["target"]
            if not isinstance(target, Mapping):
                return "its target is not a record"
            arguments = raw["arguments"]
            if not isinstance(arguments, Mapping):
                return "its arguments are not a record"
            spec = ActionSpec(
                action_id=raw["action_id"], capability=raw["capability"], arguments=arguments,
                target=TargetRef(target["kind"], target["name"], target["window_id"], target.get("identity", "")), tier=raw["tier"],
                approval=raw["approval"], idempotent=raw["idempotent"], retry_limit=raw["retry_limit"],
                timeout_s=raw["timeout_s"], verification=raw["verification"], verify_level=raw["verify_level"],
                method=raw["method"], goal=raw["goal"],
                expects=raw["expects"], phrase=raw["phrase"], preview_digest=raw["preview_digest"],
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


def observe(desktop: Any, clock: Callable[[], float] = time.time) -> Observation:
    """The window under Voice OS, or the active one when Voice OS is not in front."""
    from voice_os.dictation import window_in_use

    target = window_in_use(desktop)
    if target is None:
        return Observation(clock(), None, "", "", "")
    return Observation(clock(), target.wid, target.kind, target.label, target.title)


def _read(read: Callable[[], Any]) -> Any:
    """What one reader of the desktop or the add-on gives, or None when it fails: an observation never raises."""
    try:
        return read()
    except Exception:
        return None


def observe_context(desktop: Any, *, bridge: Any = None, project: str = "", task_id: str = "",
                    clock: Callable[[], float] = time.monotonic) -> DesktopContext:
    """The window in use (voice_os.dictation.window_in_use: its id, pid, plain title, geometry and kind), the tab a
    Firefox window shows, and the project and task given, each with its source (REQ-P8-001.1).

    ``bridge`` reports a Firefox window's page as the runtime's screen does with the Bridge add-on
    (``page_snapshot(wid)``, voice_os.bridge.BridgedScreen); without a report the tab is known by the window title
    only (source "title"). Only a browser window has a tab. A field not read has no value and the source "none"
    (REQ-P8-001.3): the focused element and the selected text are never read here. Phase 8 port of Codex's observe()
    (887215c); observe() itself still gives the Observation its callers read."""
    from voice_os.dictation import plain_title, window_in_use
    from voice_os.pagecontrol import source_link

    now = clock()
    sources = {"window": "none", "tab": "none", "focused": "none", "selection": "none",
               "project": "store" if project else "none", "task_id": "store" if task_id else "none"}
    target = _read(lambda: window_in_use(desktop))
    if target is None:
        return DesktopContext(now, ObservedTarget("window"), project=project, task_id=task_id, sources=sources)
    pid = _read(lambda: desktop.pid(target.wid))
    shape = _read(lambda: tuple(desktop.geometry(target.wid)))
    geometry = shape if isinstance(shape, tuple) and len(shape) == 4 and all(map(_whole, shape)) else None
    window = ObservedTarget("window", target.label, target.wid, pid if _whole(pid) and pid > 0 else None,
                            plain_title(target.title), geometry, target.kind)
    sources["window"] = "window_manager"
    tab = None
    if target.kind == "browser":
        page = _read(lambda: bridge.page_snapshot(target.wid)) if bridge is not None else None
        if page is not None:
            title = str(getattr(page, "title", "") or "")
            number = getattr(getattr(page, "tab", None), "id", None)
            tab = ObservedTarget("tab", title, target.wid, window.pid, title, geometry, target.kind,
                                 source_link(str(getattr(page, "url", "") or "")), number if _whole(number) else None)
            sources["tab"] = "bridge"
        else:
            tab = ObservedTarget("tab", window.title, target.wid, window.pid, window.title, geometry, target.kind)
            sources["tab"] = "title"
    return DesktopContext(now, window, tab, project=project, task_id=task_id, sources=sources)


def request_for(capability: str, arguments: Mapping[str, str], capabilities: Mapping[str, Any], operation_id: str = "") -> ActionRequest | None:
    """The typed request for a registered capability; None for a name the registry does not have."""
    spec = capabilities.get(capability)
    if spec is None:
        return None
    return ActionRequest(operation_id, capability, dict(arguments), int(spec.tier), bool(spec.idempotent))


def classify(record: Mapping[str, Any]) -> Outcome:
    """One audit record's outcome."""
    approval = str(record.get("approval") or "")
    # A step whose run returned after its time limit is classed by its own check, the words before OVERDUE.
    evidence = str(record.get("evidence") or "").removesuffix(OVERDUE)
    if approval == "pending":
        return Outcome.WAITING
    if evidence == STOPPED_PART_WAY:
        # A Stop row for a step whose run had begun: it may have acted, so it is not a plain cancel (N-tasks-1).
        return Outcome.UNKNOWN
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

    A step that wrote nothing could not be checked, so it is UNKNOWN. A row a worker wrote late for an earlier,
    timed-out step ("late", voice_os.runtime.Runtime._late) is not this step's and is left out.
    """
    items = [item for item in records if not item.get("late")]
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
