"""Plan a command, check it, run one step, verify it, and log the evidence."""

from __future__ import annotations

import threading
import time
import uuid
import hashlib
import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from voice_os import controls, packs
from voice_os.apps import resolve_app
from voice_os.approvals import EXPIRED, GONE, PHRASE, Request
from voice_os.audit import AuditLog
from voice_os.authgate import ASKS, PART_WAY, UNRECORDED, Gateway, Refused, Stopped, Unrecorded
from voice_os.authz import AuthorisationRequest, Decision, Grant, Refusal, Verdict, owner_tier
from voice_os.commands import RUN_COMMAND, parse_line, spoken_line
from voice_os.contextstore import ContextStore
from voice_os.contracts import (APPROVALS, OVERDUE, STALE_SPEC, STOPPED_PART_WAY, ActionSpec, contract_keys, expected,
                                 target_for)
from voice_os.dictation import words_digest
from voice_os.report import PHRASES as REPORT_PHRASES
from voice_os.cancel import CancelToken, Cancelled, tracking
from voice_os.files import CONFIG, FileIntent, FileLibrary, interpret, load_library
from voice_os.parse import heard_slips, parse
from voice_os.cloudsend import SENDS
from voice_os.registry import CAPABILITIES, ROUTED, validate, tier_for
from voice_os.snapshot import STALE, STALE_LINE, WINDOW_KINDS, ContextSnapshot, drift, take, usable
from voice_os.sites import (
    ask_search_line,
    blocked_search_line,
    github_target,
    library_target,
    maps_target,
    resolve_site,
    section_blocked_line,
    section_target,
    section_would_line,
    site_search_target,
    web_query,
    would_search_line,
)
from voice_os.task import Step, Task, describe
from voice_os.text import normalize

_APPROVAL_SECONDS = 15.0
_RETRYABLE = ("did not take focus.", "did not open.")


# A tier 0-1 step past its time limit is refused again for at most this many times its own limit while its worker
# runs; a tier 2-3 one until its worker ends.
OVERDUE_FACTOR = 10.0


class NotesRevoked(Cancelled):
    """A timed-out or stopped step's worker tried to write the runtime's notes (StepNotes). Unlike its token check
    before acting, this comes after the step did its work, so what it did may have happened (Runtime._late); the
    gateway records its end as unknown, never as cancelled (``may_have_acted``, the C2 review's C2-5)."""

    may_have_acted = True


class StoppedDuring(Cancelled):
    """Stop came after ``step``'s run had begun (its grant's effect block was entered): it may have acted before it saw
    Stop, so Runtime._stopped records it on that step as may-have-acted (N-tasks-1), never as a plain cancel."""

    def __init__(self, step: Step, *said: str) -> None:
        super().__init__(*said)
        self.step = step


class StepNotes(dict[str, Any]):
    """The runtime's notes. A step's worker whose own token was cancelled (its time limit ran out, or Stop) can no
    longer change them: it keeps running until it next checks its token, and what it would write then belongs to no
    step whose write-through still comes (ContextStore.after), so a later step could carry it into another project's
    memory. Such a write raises Cancelled instead, as the worker's next token check would."""

    def __init__(self, revoked: Callable[[], bool]) -> None:
        super().__init__()
        self._revoked = revoked

    def _check(self) -> None:
        if self._revoked():
            raise NotesRevoked()

    def __setitem__(self, key: str, value: Any) -> None:
        self._check()
        super().__setitem__(key, value)

    def __delitem__(self, key: str) -> None:
        self._check()
        super().__delitem__(key)

    def __ior__(self, other: Any) -> StepNotes:  # type: ignore[override,misc]
        self._check()
        super().update(other)
        return self

    def pop(self, key: str, *default: Any) -> Any:
        self._check()
        return super().pop(key, *default)

    def popitem(self) -> tuple[str, Any]:
        self._check()
        return super().popitem()

    def setdefault(self, key: str, default: Any = None) -> Any:
        self._check()
        return super().setdefault(key, default)

    def update(self, *args: Any, **kwargs: Any) -> None:
        self._check()
        super().update(*args, **kwargs)

    def clear(self) -> None:
        self._check()
        super().clear()


@dataclass
class Unattended:
    """A schedule's run (voice_os.actorschedules._fire): nobody asked for it now, so the one step it begins must be the
    capability at the tier its preview named when it was approved, and it never spends a lease (_begin_step). ``task``:
    the task that step belongs to, once begun; ``refused``: what was said when it was not that step."""

    capability: str
    tier: int
    task: Task | None = None
    refused: str = ""


class Runtime:
    def __init__(
        self,
        desktop: Any,
        cancel: CancelToken,
        *,
        audit: AuditLog | None = None,
        dry_run: bool = False,
        read_only: bool = False,
        spawn: Any = None,
        capabilities: dict[str, Any] | None = None,
        clock: Callable[[], float] = time.monotonic,
        on_plan: Any = None,
        planner: Any = None,
        files: FileLibrary | None = None,
        media: Any = None,
        volume: Any = None,
        screen: Any = None,
        system: Any = None,
        memory: ContextStore | None = None,
        gateway: Gateway,
    ) -> None:
        # Real players, volume, screen reading and system figures are passed in by
        # the window and the command line only, so tests never touch this machine.
        self.media = media
        self.volume = volume
        self.screen = screen
        self.system = system
        # What a capability's run leaves for its own verify, such as a page picture.
        # A timed-out or stopped step's worker cannot change them any more (StepNotes).
        self.notes: dict[str, Any] = StepNotes(self._step_revoked)
        # The notes that still mean something after a restart, written through after every step
        # (voice_os.contextstore): on disk for the window, in memory otherwise.
        self.memory = memory if memory is not None else ContextStore(None)
        # The task whose step is running, and the utterance it came from when one sentence held
        # several commands (set by the actor), so a step can tell what the same command did before.
        self.task_id = ""
        self.utterance = ""
        # The field dictation session, for the approved send step. Set by the actor.
        self.dictation: Any = None
        # The Claude API client for read-only explanations. Set by the actor; None in tests unless faked.
        self.assistant: Any = None
        # The window's model chain (llm.files_model): the local model alone with cloud_files no, else the cloud
        # providers of config/agent.txt first. Screen words and drafts go to its local models only (llm.local_only)
        # unless cloud_screen_text allows; project files go to a cloud route after "approve" (registry.ROUTED).
        self.local_model: Any = None
        # The model for autopilot plans and summaries: free cloud providers, then the local model (voice_os.llm).
        self.agent_model: Any = None
        # Reads a search's results from the searched site (voice_os.webresults.fetch_text); None on a fake desktop.
        self.fetch: Any = None
        # Set by the window and the command line for add-on installs: the installer, a speaker for
        # progress lines, and what the browser planner resolved (the add-on install step reads all three).
        self.installer: Any = None
        self.speaker: Callable[[str], Any] | None = None
        # How the app says something nobody asked for just now (a timed-out step that finished later): the actor's
        # notify, which the window shows and speaks. None: the speaker above, when there is one.
        self.notify: Callable[[str], Any] | None = None
        self.addon_stash: dict[str, Any] = {}
        # Set by the window: its details window ("show the details", voice_os.orb.DetailsHook) and the numbers drawn
        # over the window in use ("show numbers", voice_os.orb.OverlayHook). None in the command line and the tests.
        self.ui: Any = None
        self.overlay: Any = None
        self.desktop = desktop
        # Each step's worker thread sees its own child of the utterance's token as ``cancel`` (_once).
        self._step = threading.local()
        # The capabilities whose step ran past its time limit and whose worker still runs, with when that refusal
        # ends: not started again until the worker ends or OVERDUE_FACTOR times its limit passed (_once), so a
        # command said again cannot do the same thing twice, and one hung worker does not block it for good.
        self._overdue: dict[str, float] = {}
        self._overdue_lock = threading.Lock()
        self.cancel = cancel
        self.audit = audit or AuditLog()
        self.dry_run = dry_run
        self.read_only = read_only
        self.spawn = spawn
        self.capabilities = capabilities if capabilities is not None else CAPABILITIES
        self.clock = clock
        self.on_plan = on_plan
        # The computer's shutdown, restart and log out (voice_os.power): only the window sets it (lifecycle.start_power).
        self.power_start: Callable[[str], str] | None = None
        # Given libraries (tests, field checks) stay fixed; the configured one follows its file.
        self._given_files = files
        self._config_files: FileLibrary | None = None
        self._config_stamp: float | None = None
        self.planner = planner or (lambda text: plan(text, self.files, here=self.project_here))
        if hasattr(self.planner, "lookup"):
            self.planner.lookup = self._addon_lookup  # E1: its add-on lookup is this runtime's gateway's decision
        self.plan_text = ""
        self.pending: Task | None = None
        self.pending_index = 0
        self.pending_mode = ""
        self.pending_echo = ""
        # Every approval goes through one gateway (voice_os.authgate) and its broker (voice_os.approvals); the actor
        # shares its own. One made here takes this runtime's registered tiers, the audit log's secret predicate and
        # ``effects``, the effect log its maker gives (the listen path's); with none, the tests' memory log.
        self.gateway = gateway
        if not gateway.registry_given:
            # A gateway made with no registry table (the tests' own, tests/gateways.py) takes this runtime's.
            gateway.registry_tier, gateway.registry_given = self.registry_tier, True
        self.approvals = self.gateway.broker
        self.ticket: Request | None = None
        # The gateway's decision for the step whose question waits (its request is ``ticket``).
        self.decision: Decision | None = None
        # The stored spec of the task step about to run (hold): command() runs it, never plans its words again.
        self.held: ActionSpec | None = None
        # Set by a schedule's run for the next step that begins (Unattended), None otherwise.
        self.unattended: Unattended | None = None
        self.on_prepared: Callable[[ActionSpec], None] | None = None
        # The last snapshot of the desktop (voice_os.snapshot), reused only while young enough for the tier asking.
        self.seen: ContextSnapshot | None = None

    def _addon_lookup(self, query: str, pick: Callable[[str], Any]) -> Any:
        """The add-on store lookup a plan needs (GATE-2's E1, BC-8, approved by Ahmad on 2026-11-18): a gateway
        decision, ``("runtime", "addon_lookup")`` at tier 1 from the code with the network effect, before any request
        leaves the machine. Read-only mode refuses before it with the install step's own words, a dry run previews
        and sends nothing, and in ordinary mode the lookup runs inside its grant, its replies unchanged."""
        decision = self.gateway.authorise(AuthorisationRequest(
            owner="runtime", capability="addon_lookup", tier=owner_tier("runtime", "addon_lookup"),
            tier_source="code", arguments={"query": query}, summary="look up the add-on", seconds=15.0,
            read_only=self.read_only, dry_run=self.dry_run))
        words = query.strip() or "that add-on"
        if decision.verdict is Verdict.PREVIEW:
            return f"I would look up {words} in the add-on store, then ask before installing it."
        if decision.grant is None:
            if decision.reason == "read_only":
                return f"Read only mode will not install {words}."
            return UNRECORDED if decision.reason == "unrecorded" else "I cannot do that."
        try:
            with self.gateway.executing(decision.grant, stopped=lambda: self.cancel.cancelled):
                return pick(query)
        except Refused as refused:
            if refused.part_way:
                raise
            return UNRECORDED if isinstance(refused, Unrecorded) else "Stopped."

    def registry_tier(self, name: str) -> int | None:
        """The base tier of ``name`` in this runtime's table, None when it has no such capability (the gateway's
        registry_tier, voice_os.authgate)."""
        capability = self.capabilities.get(name)
        return None if capability is None else int(capability.tier)

    def _step_revoked(self) -> bool:
        """On a step's worker thread, whether that step's own token was cancelled; never elsewhere."""
        token = getattr(getattr(self, "_step", None), "cancel", None)
        return isinstance(token, CancelToken) and token.cancelled

    @property
    def cancel(self) -> CancelToken:
        """The token to check and to track helpers on: on a step's worker thread that step's own (_once), so its time
        limit ends only what it started; anywhere else the utterance's, which Stop cancels with every step's."""
        token = getattr(self._step, "cancel", None)
        return token if isinstance(token, CancelToken) else self._cancel

    @cancel.setter
    def cancel(self, token: CancelToken) -> None:
        self._cancel = token

    @property
    def pending_until(self) -> float:
        """When the waiting step's approval runs out: its request's deadline, which the window moves to 15 s after
        the question has been said (approvals.Broker.heard); 0.0 when nothing waits."""
        return self.ticket.deadline if self.ticket is not None else 0.0

    @property
    def files(self) -> FileLibrary:
        """The approved roots: config/approved-roots.txt, read again whenever the file changes, so no restart is needed."""
        if self._given_files is not None:
            return self._given_files
        try:
            stamp: float | None = CONFIG.stat().st_mtime
        except OSError:
            stamp = None
        if self._config_files is None or stamp != self._config_stamp:
            self._config_files = load_library()
            self._config_stamp = stamp
        return self._config_files

    @property
    def command_key(self) -> str:
        """The spoken command the running step belongs to: the utterance of several steps, else its task."""
        return self.utterance or self.task_id

    def project_here(self) -> str:
        """The approved project in view, for file requests that name none."""
        from voice_os.projects import current_project

        return current_project(self.desktop, self.files, str(self.notes.get("project", ""))).root

    def spec_for(self, phrase: str) -> ActionSpec | str | None:
        """``phrase`` planned once, as the ActionSpec a task keeps and runs (voice_os.contracts); or why it cannot run
        (a whole sentence, which refuses the whole task); or None for the actor's own phrases (dictation, follow-ups,
        add-on lookups), which have no capability yet and are checked when they run (REQ-P8-002.2 is to end that).

        The fixed planner, which has no side effects, is the one parse of the words; the step runs from the spec
        (run_spec). A capability tied to the window in use is bound when the step starts (_bind), not here."""
        planned = plan(phrase, self.files, here=self.project_here)
        if planned is None or isinstance(planned, str):
            return planned
        if len(planned.steps) != 1:
            return "That is more than one command. Say each one as a step of its own."
        step = planned.steps[0]
        capability = self.capabilities.get(step.capability)
        if capability is not None and capability.bind is not None and (step.capability in ROUTED
                                                                       or step.capability in SENDS):
            # Where its files, screen words, words or page text would go: bound now, so the spec's tier (and a
            # schedule's preview) says whether it will ask; _bind binds it again when the step starts.
            try:
                capability.bind(step.arguments, self)
            except Exception:
                return "I could not check that, so I did nothing."
        tier = tier_for(step.capability, step.arguments, self.capabilities)
        if capability is None or tier is None or validate(capability, step.arguments) is not None:
            return "That is not a command I can run."
        if tier >= 4:
            return "That is never allowed."
        if self.read_only and (tier >= 1 or "memory" in capability.effects):
            # Refused while the plan is made, so no earlier step of it runs first (policy.gate would block this one);
            # the gateway decides and records it (the auth review's M-3).
            decision = self.gateway.authorise(AuthorisationRequest(
                owner="runtime", capability=step.capability, tier=tier, tier_source="registry",
                arguments=step.arguments, summary=phrase, seconds=_APPROVAL_SECONDS, read_only=True,
                dry_run=self.dry_run, effects=frozenset(capability.effects),
                category=str(getattr(capability, "category", "")), reversible=str(getattr(capability, "reversible", "")),
                rollback=str(getattr(capability, "rollback", "")), ask_now=False))
            self.gateway.release(decision.grant)
            return "I am in read-only mode, so I can only look and read."
        return spec_from(planned, phrase, tier, capability)

    def spec_problem(self, spec: ActionSpec) -> str:
        """Why a stored spec may not run now, as a sentence, or "": the registry no longer has its capability, its
        arguments no longer pass the registry's check, or the registry gives it another tier now."""
        capability = self.capabilities.get(spec.capability)
        if capability is None:
            return "That step's command is no longer one I have, so I will not run it."
        if validate(capability, dict(spec.arguments)) is not None:
            return "That step's details no longer pass my checks, so I will not run it."
        tier = tier_for(spec.capability, dict(spec.arguments), self.capabilities)
        if tier != spec.tier:
            return f"That step was planned at tier {spec.tier} and is tier {tier} now, so I will not run it as planned."
        if ((spec.idempotent, spec.retry_limit, spec.timeout_s, spec.verify_level, spec.method, spec.target.kind)
                != (capability.idempotent, capability.retry_limit, capability.timeout_s, capability.verify_level,
                    capability.method, capability.target_kind)):
            return "That step's execution contract changed, so I will not run it as planned."
        return ""

    def snapshot(self, tier: int, task_id: str = "") -> ContextSnapshot:
        """The desktop now for a step of ``tier``: the cached snapshot while it is young enough for that tier
        (voice_os.snapshot.usable; never at tier 2 or 3), else a new one, with the add-on's report of a Firefox
        tab when the screen has the add-on. Observation only."""
        now = self.clock()
        if usable(self.seen, tier, now) and self.seen is not None:
            return self.seen
        bridge = self.screen if callable(getattr(self.screen, "page_snapshot", None)) else None
        self.seen = take(self.desktop, bridge=bridge, project=str(self.notes.get("project", "") or ""),
                         task_id=task_id or self.task_id, clock=self.clock)
        return self.seen

    def observed(self) -> ContextSnapshot | None:
        """What the last step left on the desktop, for its checkpoint (voice_os.orchestrator); None when it could not
        be read. A step's run drops the cached snapshot, so this is read after it."""
        try:
            return self.snapshot(0)
        except Exception:
            return None

    def hold(self, spec: ActionSpec | None) -> None:
        """The stored spec of the task step about to run (voice_os.orchestrator.Hooks.hand), or None once it ran."""
        self.held = spec

    def command(self, text: str) -> str:
        # The notes hold the remembered items of the project in use, and of no other (ContextStore.enter).
        self.memory.enter(self.notes)
        held, self.held = self.held, None
        if held is not None and _words_of(held.phrase) == _words_of(text):
            return self.run_spec(held, text)
        planned = self.planner(text)
        if planned is None or isinstance(planned, str):
            # Words with no task, or a task refused for a reason of its own ("Name the project."), may still be a
            # pack's while what it shows says so: "search themes" with VS Code's extensions list showing
            # (voice_os.choose). A pack that claims nothing leaves the reply as it was.
            claimed = self._claimed_alone(text)
            if claimed is not None:
                planned = claimed
        if isinstance(planned, str):
            return planned
        task = planned
        if task is None:
            opened = parse(normalize(text))
            if opened.name == "open_app":
                return "I cannot open that."
            return "I did not catch that."
        task = self._claimed(task, text)
        unbound = self._bind(task)
        if unbound:
            return unbound
        return self.execute(task)

    def run_spec(self, spec: ActionSpec, words: str = "") -> str:
        """Run a stored spec as it was planned, without planning its words again. It is checked against the registry
        first: a spec whose capability, arguments or tier the registry no longer gives is refused, not run (BLOCKED,
        voice_os.contracts.STALE_SPEC). Then, as any step: a pack that what the screen shows now says the words are
        meant for takes them (_claimed: earlier steps change the screen, so this is asked only now), the target is
        bound (_bind), and the permission check, approval, run, verification and audit follow (execute)."""
        self.memory.enter(self.notes)
        task = Task(id=uuid.uuid4().hex[:12], goal=spec.goal, risk=spec.tier, action_id=spec.action_id, steps=[
            Step(id=f"{spec.capability}-1", capability=spec.capability, arguments=dict(spec.arguments),
                 expects=spec.expects, timeout_s=spec.timeout_s, retry_limit=spec.retry_limit,
                 idempotent=spec.idempotent, recovery="Stop and say what failed.",
                 on_cancel="Kill the worker process group and do not start the next step.",
                 target=spec.target if spec.target.identity else None,
                 prepared=spec)])
        problem = self.spec_problem(spec)
        if problem:
            task.status = "blocked"
            self._log(task, task.steps[0], approval="rejected", outcome=problem, verified=False, evidence=STALE_SPEC)
            return problem
        claimed = self._claimed(task, words or spec.phrase)
        if claimed is not task and (spec.target.identity or spec.preview_digest):
            said = "That target's command changed since it was prepared, so I did nothing. Say it again."
            task.status = "blocked"
            self._log(task, task.steps[0], approval="rejected", outcome=said, verified=False, evidence="target changed")
            return said
        task = claimed
        if task.steps[0].prepared is None:
            task.steps[0].prepared = replace(spec, target=target_for(
                self.capabilities[task.steps[0].capability].target_kind, task.steps[0].arguments))
        # A pack's claim makes a new task; it is still this stored step, so its records name the same action.
        task.action_id = spec.action_id
        unbound = self._bind(task)
        if unbound:
            return unbound
        return self.execute(task)

    def _claimed(self, task: Task, text: str) -> Task:
        """The task a capability pack takes this phrase for, over the meaning the parse gave it (Pack.claim), or the
        task as planned. A pack claims a phrase only while its own state on the screen says the phrase is meant for
        it: "click number five" with numbers showing is number five (voice_os.hints), not the fifth search result.
        Asked before anything is bound, tiered or approved. The pack reads the phrase as the parse and the pack
        matchers do, without the polite and wake words around it (controls._strip): "please click number five" is
        "click number five" to both, or the parse would pick the fifth result while number five shows."""
        if len(task.steps) != 1:
            return task
        found = packs.claim(controls._strip(heard_slips(normalize(text))), self)
        if found is None or found[0] not in self.capabilities or found[0] == task.steps[0].capability:
            return task
        return self._claim_task(found)

    def _claimed_alone(self, text: str) -> Task | None:
        """The task a pack takes words for that planned to no task (voice_os.packs.Pack.claim); None for none."""
        found = packs.claim(controls._strip(heard_slips(normalize(text))), self)
        if found is None or found[0] not in self.capabilities:
            return None
        return self._claim_task(found)

    def _claim_task(self, found: tuple[str, dict[str, str]]) -> Task:
        name, arguments = found
        return _task(controls.goal_line(name, arguments),
                     tier_for(name, arguments, self.capabilities) or self.capabilities[name].tier,
                     name, dict(arguments), "The observed state matches the request.")

    def _bind(self, task: Task) -> str:
        """Names that a step only describes ("my newest download") become the exact file before anything is asked,
        so an approval covers that file and nothing that appears later; "" when bound, else what to say. A pack
        capability binds its own (PackCapability.bind): "click twelve" becomes the control number twelve showed.
        "close this window" and "close vs code" name the window they mean now (voice_os.windows.BOUND), so
        "approve" closes that window or nothing."""
        from voice_os.organize import newest_download
        from voice_os.windows import bind_close_window

        for step in task.steps:
            if step.capability == controls.MOVE_DOWNLOAD and step.arguments.get("file") == "newest":
                name = newest_download(Path(getattr(self, "home", None) or Path.home()))
                if not name:
                    return "There is no finished download to move."
                step.arguments["file"] = name
                task.goal = controls.goal_line(step.capability, step.arguments)
            if step.capability == controls.CLOSE_WINDOW:
                try:
                    closing = bind_close_window(step.arguments, self)
                except Exception:
                    return "I could not check that, so I did nothing."
                if closing:
                    return closing
                task.goal = controls.goal_line(step.capability, step.arguments)
            packed = self.capabilities.get(step.capability)
            if packed is not None and packed.bind is not None:
                try:
                    problem = packed.bind(step.arguments, self)
                except Exception:
                    # Nothing is asked or run on arguments that could not be made exact.
                    return "I could not check that, so I did nothing."
                if problem:
                    return problem
                task.goal = controls.goal_line(step.capability, step.arguments)
        return ""

    def execute(self, task: Task) -> str:
        try:
            return self._execute(task)
        except Cancelled as stop:
            return self._stopped(task, stop)

    def _stopped(self, task: Task, stop: Cancelled) -> str:
        """What is said and logged when you said stop: "Stopped.", or what a step that was part way through said it
        left done (a file batch: voice_os.fileops). A step whose run had begun says it may have acted (round 1, C2)."""
        said = str(stop) or ("Stopped. It may have taken effect." if isinstance(stop, StoppedDuring) else "Stopped.")
        task.status = "cancelled"
        self.plan_text = describe(task)
        if isinstance(stop, StoppedDuring):
            # Its run had begun: the row names that step and says it may have acted (contracts: UNKNOWN).
            self._log(task, stop.step, approval="cancelled", outcome=said, verified=False, evidence=STOPPED_PART_WAY)
            return said
        self._log(task, None, approval="cancelled", outcome=said, verified=False, evidence="cancelled")
        return said

    def approve(self, text: str) -> str:
        if self.pending is None:
            return "There is nothing to approve."
        task = self.pending
        index = self.pending_index
        waiting = task.steps[index] if index < len(task.steps) else None
        grant: Grant | None = None
        if waiting is None:
            problem = GONE
        else:
            # The tier is computed again now: a grant for tier 2 cannot run a step that has become tier 3.
            tier = tier_for(waiting.capability, waiting.arguments, self.capabilities)
            shown, ready = self._preview(waiting)
            current = self._prepared_spec(task, waiting, tier, shown) if tier in APPROVALS and ready else None
            granted = self.gateway.confirm(self.ticket, normalize(text), {
                "spec_digest": current.digest() if current is not None else "changed"}, tier, waiting.capability)
            problem = granted.why if isinstance(granted, Refusal) else ""
            grant = granted if isinstance(granted, Grant) else None
        if problem == EXPIRED:
            self._clear_pending()
            task.status = "expired"
            self.plan_text = describe(task)
            self._log(task, None, approval="expired", outcome="That approval expired.", verified=False, evidence="15s")
            return "That approval expired."
        if problem == PHRASE:
            return f"Say {self.pending_echo}." if self.pending_mode == "echo" else "Say approve or reject."
        if problem == "stopped":
            # Stop came while the words were granted: nothing of it runs (RFC-01 §4.5), as for Stop itself.
            self._clear_pending()
            return self._stopped(task, Cancelled())
        if problem:
            self._clear_pending()
            task.status = "blocked"
            self.plan_text = describe(task)
            said = "That approval is no longer valid, so I did not run it."
            self._log(task, waiting, approval="rejected", outcome=said, verified=False, evidence=f"approval {problem}")
            return said
        self._clear_pending()
        try:
            said = self._run(task, task.steps[index], "spoken", grant)
            parts = [said]
            if task.status == "verified":
                for cursor in range(index + 1, len(task.steps)):
                    self.cancel.check()
                    said = self._begin_step(task, cursor, task.steps[cursor])
                    parts.append(said)
                    if task.status != "verified":
                        break
            self.plan_text = describe(task)
            if len(parts) == 1:
                return parts[0]
            return " ".join(part.strip() for part in parts if part.strip())
        except Cancelled as stop:
            return self._stopped(task, stop)

    def reject(self) -> str:
        if self.pending is None:
            return "There is nothing to reject."
        task, ticket = self.pending, self.ticket
        # Forgotten first, then its question ended, whose record may wait for the effect log (at most
        # authgate.LOCK_WAIT; the C2 re-check's N1).
        self._clear_pending()
        if ticket is not None:
            self.gateway.reject(ticket)
        task.status = "rejected"
        self.plan_text = describe(task)
        self._log(task, None, approval="rejected", outcome="Rejected.", verified=False, evidence="rejected")
        return "Rejected."

    def _execute(self, task: Task) -> str:
        self.cancel.check()
        self.plan_text = describe(task)
        if self.on_plan is not None:
            self.on_plan(self.plan_text)
        said = "I did not catch that."
        for index, step in enumerate(task.steps):
            self.cancel.check()
            said = self._begin_step(task, index, step)
            if task.status != "verified":
                break
        self.plan_text = describe(task)
        return said

    def _begin_step(self, task: Task, index: int, step: Step) -> str:
        capability = self.capabilities.get(step.capability)
        tier = tier_for(step.capability, step.arguments, self.capabilities)
        if capability is None or tier is None:
            task.status = "blocked"
            self._log(task, step, approval="rejected", outcome="I cannot do that.", verified=False, evidence="unknown capability")
            return "I cannot do that."
        # The task's tier is at least its step's, so the log and "why approval" say the tier that applied.
        task.risk = max(task.risk, tier)
        step.computed_tier = tier
        problem = validate(capability, step.arguments)
        if problem is not None or tier >= 4:
            task.status = "blocked"
            said = "I cannot do that." if tier >= 4 else f"I cannot do that: {problem}."
            self._log(task, step, approval="rejected", outcome=said, verified=False, evidence=problem or "blocked")
            return said
        scheduled, self.unattended = self.unattended, None
        if scheduled is not None:
            scheduled.task = task
            if len(task.steps) != 1 or (step.capability, tier) != (scheduled.capability, scheduled.tier):
                # Its words mean something else now (another screen, file or pack): what was approved is not this.
                said = "Its words now mean another command than the one you scheduled, so I did not run it."
                if len(task.steps) == 1 and step.capability == scheduled.capability and "route" in step.arguments:
                    # The same command, but what it sends would go elsewhere (registry.ROUTED, cloudsend.SENDS).
                    route = step.arguments["route"]
                    core = {**step.arguments, "sends": "page" if step.arguments.get("sends") == "page" else "words"}
                    what = "its files" if "sends" not in step.arguments else controls.sent_phrase(step.capability, core)
                    said = (f"Where it would send {what} changed since you scheduled it (now: "
                            f"{'the local model' if route == 'local' else route}), so I did not run it. Schedule it again.")
                task.status = "blocked"
                scheduled.refused = said
                self._log(task, step, approval="rejected", outcome=said, verified=False,
                          evidence=f"scheduled {scheduled.capability} tier {scheduled.tier}, now {step.capability} "
                                   f"tier {tier}")
                return said
        # The gateway decides as policy.gate did (voice_os.authgate, RFC-01 A3), and records the decision (C2).
        decision = self.gateway.authorise(self._authorisation(task, step, tier, capability, scheduled is not None))
        if decision.verdict is Verdict.PREVIEW:
            task.status = "preview"
            said = _preview(task, step)
            self._log(task, step, approval="not_required", outcome=said, verified=False, evidence="dry run")
            return said
        if decision.verdict is Verdict.BLOCK:
            return self._refused(task, step, decision)
        try:
            early, shown = self._prepare_step(task, step, tier, capability, decision)
        except BaseException as error:
            # An exception before the question or the run (Stop while the target is found, a snapshot that failed):
            # the decision ends here too, never left waiting (F1).
            self._give_up(decision, "stopped" if isinstance(error, Cancelled) else "error")
            raise
        if early is not None:
            return early
        if decision.verdict in ASKS:
            # A job you approved as a whole (voice_os.autofix) may hold a lease for this tier-2 step in this project;
            # a schedule's step never spends it: the schedule's preview said it would ask (the gateway's ``ask``).
            # Otherwise it is asked: a request that waited before is superseded and its owner forgets it.
            project = self._step_project(step) if decision.verdict is Verdict.ASK and scheduled is None else ""
            decision = self.gateway.ask(decision, arguments=_approval_arguments(step), summary=task.goal,
                                        on_drop=self._dropped, project=project)
            if decision.grant is not None:
                return self._run(task, step, f"lease {decision.lease}", decision.grant)
            if decision.request is None:
                return self._refused(task, step, decision)
            task.status = "awaiting_confirmation"
            self.pending = task
            self.pending_index = index
            self.ticket = decision.request
            self.decision = decision
            self.pending_mode = "echo" if decision.verdict is Verdict.ASK_NAMED else "approve"
            self.pending_echo = "approve submit"
            goal = task.goal.rstrip(".")
            said = f"Say {self.pending_echo} to {goal}." if decision.verdict is Verdict.ASK_NAMED else f"Say approve to {goal}."
            # The log keeps the request, not the preview: it says words that may be private (a message, a file).
            asked = f"{said} A preview of {len(shown)} characters was said first." if shown else said
            if shown:
                # The preview before the request: what will be written, then the words that approve it.
                said = f"{shown} {said}"
            self.plan_text = describe(task)
            self._log(task, step, approval="pending", outcome=asked, verified=False, evidence="waiting")
            return said
        return self._run(task, step, "not_required", decision.grant)

    def _prepare_step(self, task: Task, step: Step, tier: int, capability: Any,
                      decision: Decision) -> tuple[str | None, str]:
        """What a decided step needs before it is asked or run: its bound target, the snapshot, the preview and the
        prepared spec. The words to say when it ends here (its decision given up), else None; and the preview shown."""
        if tier >= 1 and capability.target_kind in {"window", "tab", "file", "project", "job", "app", "folder"}:
            target = step.target or capability.locate(step.arguments, self)
            if isinstance(target, str):
                task.status = "blocked"
                self._give_up(decision)
                self._log(task, step, approval="rejected", outcome=target, verified=False, evidence="target unavailable")
                return target, ""
            step.target = target
        # What the person sees as a tier 2 or 3 step is asked about (or run, with no question), compared again in its
        # worker. A step acting on a window or tab is checked by its bound target instead (targets.changed and its own
        # check of the window in use, which name the window); voice_os.snapshot says why.
        step.seen = (self.snapshot(tier, task.id) if tier >= 2 and capability.target_kind not in WINDOW_KINDS
                     else None)
        shown, ready = self._preview(step) if decision.verdict in ASKS else ("", True)
        if not ready:
            task.status = "failed"
            self._give_up(decision)
            self._log(task, step, approval="not_required", outcome=shown, verified=False, evidence="nothing to do")
            return shown, shown
        prepared = self._prepared_spec(task, step, tier, shown)
        if (step.prepared is not None and (step.prepared.target.identity or step.prepared.preview_digest)
                and prepared.digest() != step.prepared.digest()):
            said = "That prepared action or preview changed, so I did nothing. Say the command again."
            task.status = "blocked"
            self._give_up(decision, "changed")
            self._log(task, step, approval="rejected", outcome=said, verified=False, evidence="target changed")
            return said, shown
        step.prepared = prepared
        if self.on_prepared is not None:
            self.on_prepared(prepared)
        return None, shown

    def _give_up(self, decision: Decision, reason: str = "released") -> None:
        """A step that returns before it acts or asks: its grant is released, or its decision, never asked, is withdrawn
        (the e2e findings' F1), each ending with ``denied`` and ``reason``."""
        self.gateway.release(decision.grant, reason)
        self.gateway.withdraw(decision, reason)

    def _authorisation(self, task: Task, step: Step, tier: int, capability: Any, unattended: bool) -> AuthorisationRequest:
        """What the gateway is asked for a step: its tier from tier_for, its contract, and how many times and how long
        it may run (its tries; RFC-01 §4.4). The question is put later (``ask_now`` False), once the step is prepared."""
        tries = _tries(step, capability, tier)
        return AuthorisationRequest(
            owner="runtime", capability=step.capability, tier=tier, tier_source="registry", arguments=step.arguments,
            summary=task.goal, seconds=_APPROVAL_SECONDS, read_only=self.read_only, dry_run=self.dry_run,
            effects=frozenset(capability.effects), category=str(getattr(capability, "category", "")),
            reversible=str(getattr(capability, "reversible", "")), rollback=str(getattr(capability, "rollback", "")),
            task_id=task.id, step_id=step.id, action_id=task.action_id,
            target=step.target.fingerprint() if step.target is not None else "", unattended=unattended,
            ask_now=False, uses=tries, lifetime=tries * (float(capability.timeout_s) + 0.4), clock=self.clock)

    def _refused(self, task: Task, step: Step, decision: Decision) -> str:
        """A step the gateway refused: read-only mode's words for its block, as before; the effect log's sentence when
        no record of it could be kept (C2); a Stop that came while it was decided is Stop's; else the runtime's words for
        what it cannot do."""
        if decision.reason == "stopped":
            raise Cancelled()
        task.status = "blocked"
        if decision.reason == "read_only":
            said, evidence = _blocked(task, step), "read only" if self.read_only else "blocked"
        elif decision.reason == "unrecorded":
            said, evidence = UNRECORDED, Unrecorded.evidence
        else:
            said, evidence = "I cannot do that.", f"gateway {decision.reason}"
        self._log(task, step, approval="rejected", outcome=said, verified=False, evidence=evidence)
        return said

    def _preview(self, step: Step) -> tuple[str, bool]:
        """The capability's preview of this step, said before its approval; ("", True) when it has none."""
        capability = self.capabilities.get(step.capability)
        preview = getattr(capability, "preview", None)
        if preview is None:
            return "", True
        try:
            shown, ready = preview(step.arguments, self)
        except Exception:
            return "I could not prepare that preview, so I did nothing.", False
        return str(shown), bool(ready)

    def _prepared_spec(self, task: Task, step: Step, tier: int, shown: str) -> ActionSpec:
        capability = self.capabilities[step.capability]
        spec = spec_from(replace(task, steps=[step]), "", tier, capability)
        return replace(spec, action_id=task.action_id,
                       phrase=step.prepared.phrase if step.prepared is not None else "",
                       preview_digest=hashlib.sha256(shown.encode()).hexdigest() if shown else "")

    def _run(self, task: Task, step: Step, approval: str, grant: Grant | None) -> str:
        before = self.memory.before(self.notes)
        said = ""
        try:
            said = self._attempts(task, step, approval, grant)
            return said
        finally:
            # What the step left in the notes is remembered, stopped or not (voice_os.contextstore).
            self.memory.after(step.capability, task.status == "verified", said, self.notes, before,
                              audit_task_id=task.id, action_id=task.action_id)

    def _attempts(self, task: Task, step: Step, approval: str, grant: Grant | None) -> str:
        capability = self.capabilities[step.capability]
        self.task_id = task.id
        attempts = _tries(step, capability, tier_for(step.capability, step.arguments, self.capabilities))
        said = "That did not finish."
        evidence = "not run"
        verified = False
        for attempt in range(attempts):
            self.cancel.check()
            said, verified, evidence = self._once(capability, step, self._late(task, step, approval), grant)
            task.evidence.append(evidence)
            if verified:
                task.status = "verified"
                if step.capability in _REPOSITORY_STEPS:
                    # When, and in which command, a repository was last seen on GitHub; "switch to vs code" uses both.
                    self.notes["repo_at"] = time.monotonic()
                    self.notes["repo_command"] = self.command_key
                # A result that is the capability's own reply is recorded as reported, not proved (N-tasks-2).
                reported = getattr(capability, "verify_level", "") == "self_reported"
                self._log(task, step, approval=approval, outcome=said, verified=True, evidence=evidence,
                          proof="reported" if reported else "")
                return said
            if not _can_retry(said) or attempt + 1 >= attempts:
                break
        task.status = "blocked" if evidence in {"target changed", STALE} else "failed"
        self._log(task, step, approval=approval, outcome=said, verified=False, evidence=evidence)
        return said

    def _late(self, task: Task, step: Step, approval: str) -> Callable[[dict[str, Any]], None]:
        """What is recorded, and said, when a step's worker ends after the step was reported timed out. Its row is
        marked late, so it is never read as a later request's record (AuditLog.since), and never verified: its
        notes could no longer be written (StepNotes). A worker refused its notes write, or failing, after its limit
        may have done its work, so that outcome is unknown and said; one that stopped at its own token check did
        not act after its limit. The notice names the step, not the request, for a private capability."""
        capability = self.capabilities.get(step.capability)
        private = capability is not None and capability.private
        label = f"the {step.capability.replace('_', ' ')} step" if private else task.goal.strip()
        label = label if label.endswith((".", "?", "!")) else f"{label}."

        def ended(box: dict[str, Any]) -> None:
            if "said" in box:
                said = str(box.get("said") or "")
                outcome, evidence = f"Finished after its time limit: {said}", "finished after its time limit; not verified"
                notice = f"A step that timed out finished after all: {label}"
            elif box.get("revoked") or box.get("error"):
                outcome = "It may have done its work after its time limit; its outcome is unknown."
                evidence, notice = "outcome unknown after its time limit", (
                    f"A step that timed out may have finished after all: {label} Check it before you ask for it again.")
            else:
                outcome, evidence, notice = "It stopped at its own check after its time limit.", "ended after its time limit", ""
            self._log(task, step, approval=approval, outcome=outcome, verified=False, evidence=evidence, late=True)
            tell = self.notify or self.speaker
            if notice and tell is not None:
                tell(notice)

        return ended

    def _once(self, capability: Any, step: Step, late: Callable[[dict[str, Any]], None] | None = None,
              grant: Grant | None = None) -> tuple[str, bool, str]:
        with self._overdue_lock:
            until = self._overdue.get(step.capability, 0.0)
            wait = until - time.monotonic()
            if wait > 0:
                named = f"The last {step.capability.replace('_', ' ')} step is still running past its time limit, so I"
                if wait == math.inf:
                    return f"{named} did not start it again; check it before you ask again.", False, "still running"
                seconds = max(1, math.ceil(wait))
                return (f"{named} did not start it again. If it does not finish, say it again in {seconds} "
                        f"second{'s' if seconds != 1 else ''}."), False, "still running"
        box: dict[str, Any] = {}
        # The step's own token: Stop cancels it with the utterance's; its time limit cancels it alone (voice_os.cancel).
        utterance = self.cancel
        token = utterance.child()
        # Whether the worker ended, and whether the step was reported timed out first, decided under one lock.
        ending = threading.Lock()

        def work() -> None:
            self._step.cancel = token
            try:
                body()
            finally:
                with ending:
                    box["done"] = True
                    overdue = bool(box.get("overdue"))
                if overdue:
                    with self._overdue_lock:
                        if self._overdue.get(step.capability) == box.get("until"):
                            self._overdue.pop(step.capability, None)
                    if late is not None:
                        late(box)

        def body() -> None:
            try:
                if step.prepared is not None and (self.spec_problem(step.prepared)
                                                  or dict(step.prepared.arguments) != step.arguments):
                    box["target_changed"] = "That action's contract changed, so I did nothing. Say it again."
                    self.gateway.release(grant, "changed")
                    return
                if step.target is not None:
                    from voice_os.targets import changed

                    problem = changed(step.target, step.capability, step.arguments, self)
                    if problem:
                        box["target_changed"] = problem
                        self.gateway.release(grant, "changed")
                        return
                # After the target check, never instead of it: a tier 2 or 3 step runs only on the desktop it was
                # asked about (voice_os.snapshot.drift).
                if step.seen is not None and drift(step.seen, self.snapshot(3, step.seen.task_id), page=False):
                    box["stale"] = True
                    self.gateway.release(grant, "changed")
                    return
                token.check()
                # The only place a capability acts, holding its grant (RFC-01 I-A3): the gateway records
                # attempted (synced first: no record, no effect), then completed, failed or cancelled (C2). Its
                # token is looked at again after that record, the last moment before the run: a Stop that came while
                # it was written means the step does not run (Stopped), and so does its own time limit, recorded as such.
                # The desktop and clipboard helpers the run starts are tracked by its own token, so Stop and its time
                # limit end them (GATE-3 step 0, entry 85: the runtime's steps were time-limited but untracked).
                with self.gateway.executing(grant, frozenset(capability.effects), stopped=lambda: token.cancelled and (
                        "stopped" if utterance.cancelled else "timed_out")), tracking(token):
                    box["began"] = True  # past the gateway's last look at Stop: from here it may act
                    box["said"] = capability.run(step.arguments, self)
            except Stopped:
                box["cancelled"] = True
            except Refused as refused:
                # Refused at the effect before it began, or part way by the effect guard (A9) after it began.
                box["interrupted" if refused.part_way else "refused"] = refused
            except Cancelled as stop:
                box["cancelled"] = str(stop) or True
                box["revoked"] = isinstance(stop, NotesRevoked)
            except Exception:
                box["error"] = True

        worker = threading.Thread(target=work, daemon=True)
        started = time.monotonic()
        worker.start()
        worker.join(capability.timeout_s)
        # The step may have changed the desktop: what was seen before it is not reused after it.
        self.seen = None
        overdue = ""
        if worker.is_alive():
            # Ends this step's helpers only: the utterance's token, its spoken reply and an app a step opened stay.
            token.cancel()
            worker.join(0.4)
            with ending:
                if not box.get("done"):
                    # Still working in-process: what it does later is recorded then (_late), and it is not started
                    # again meanwhile.
                    box["overdue"] = True
                    # A consequential step (tier 2 or 3) stays refused until its worker ends; a read or an
                    # undoable step for at most OVERDUE_FACTOR times its limit, so one hung worker cannot block it.
                    tier = tier_for(step.capability, step.arguments, self.capabilities)
                    box["until"] = (math.inf if tier is None or tier >= 2 else
                                    started + max(OVERDUE_FACTOR * capability.timeout_s, capability.timeout_s + 0.4))
                    with self._overdue_lock:
                        self._overdue[step.capability] = box["until"]
                    return "That timed out.", False, "timeout"
            if box.get("revoked") and not self.cancel.cancelled:
                # Its notes write came after its work: that work may have happened.
                return ("That timed out, and it may have finished just after; check it before you ask for it again.",
                        False, "outcome unknown after its time limit")
            if "said" not in box and not self.cancel.cancelled:
                return "That timed out.", False, "timeout"
            # It finished in the time given after its limit: what it did is said and verified as usual.
            overdue = OVERDUE
        if box.get("cancelled") or self.cancel.cancelled:
            stopped = box.get("cancelled")
            left = [stopped] if isinstance(stopped, str) else []
            raise StoppedDuring(step, *left) if box.get("began") else Cancelled(*left)
        if box.get("interrupted"):
            # Its permission ended while it ran: some of it may have been done, so it is never called not run.
            return PART_WAY, False, PART_WAY_EVIDENCE
        refused = box.get("refused")
        if isinstance(refused, Refused):
            # Refused at the effect: its grant was not live, or its attempt could not be recorded; nothing ran.
            said = str(refused) if isinstance(refused, Unrecorded) else "That approval is no longer valid, so I did not run it."
            return said, False, refused.evidence
        if box.get("error"):
            return "That did not finish.", False, "error"
        if box.get("target_changed"):
            return str(box["target_changed"]), False, "target changed"
        if box.get("stale"):
            return STALE_LINE, False, STALE
        said = str(box.get("said") or "")
        verified, evidence = capability.verify(step.arguments, self, said)
        # Only the capability's own check proves it (C2: verified or verification_failed, with its level).
        self.gateway.verified(grant, ok=verified is True, level=str(getattr(capability, "verify_level", "")))
        return said, verified, evidence + overdue

    def _log(self, task: Task, step: Step | None, *, approval: str, outcome: str, verified: bool, evidence: str,
             late: bool = False, proof: str = "") -> None:
        capability = self.capabilities.get(step.capability) if step is not None else None
        if capability is not None and capability.private:
            from voice_os.contracts import private_evidence

            # A failed read can contain the same private words as a successful one.
            outcome = (f"Read {len(outcome)} characters aloud." if step is not None and step.capability in _SPOKEN_ONLY
                       else f"Said {len(outcome)} characters; the words are not kept.")
            evidence = private_evidence(evidence)
        self.audit.append(
            {
                **({"action_id": task.action_id} if task.action_id else {}),
                "task_id": task.id,
                "goal": task.goal,
                "step_id": "" if step is None else step.id,
                "capability": "" if step is None else step.capability,
                "arguments": {} if step is None else step.arguments,
                **({"target_identity": step.target.fingerprint()} if step is not None and step.target is not None else {}),
                "tier": task.risk,
                "approval": approval,
                "outcome": outcome,
                "verified": verified,
                "evidence": evidence,
                "dry_run": self.dry_run,
                "read_only": self.read_only,
                # Written by a worker that ended after its step was reported timed out (_late).
                **({"late": True} if late else {}),
                # "reported": verified only by the capability's own reply (verify_level self_reported), no check.
                **({"proof": proof} if proof else {}),
                # A registered capability's contract (C1 §9 Q2): never the person's words.
                **(contract_keys(capability, step.computed_tier)
                   if capability is not None and step is not None else {}),
            }
        )

    def _step_project(self, step: Step) -> str:
        """The approved project a step acts on, by its root name; "" when it names none or none is approved."""
        if step.capability in {controls.APPLY_CHANGE, controls.UNDO_CHANGE}:
            return str(getattr(self.notes.get("patch"), "project", "") or "")
        if "project" not in step.arguments:
            return ""
        from voice_os.projects import resolve

        try:
            root, _problem = resolve({"project": step.arguments["project"]}, self)
        except Exception:
            return ""
        return root.name if root is not None else ""

    def _clear_pending(self) -> None:
        self.pending = None
        self.pending_mode = ""
        self.pending_echo = ""
        self.ticket = None
        self.decision = None

    def _dropped(self) -> None:
        """The broker dropped this step's request (Stop, or a newer request): none of it will run."""
        task = self.pending
        self._clear_pending()
        if task is not None:
            task.status = "cancelled"
            self.plan_text = describe(task)


_REPOSITORY_STEPS = frozenset({controls.OWN_REPO, controls.FIND_REPO, controls.OPEN_REPO, controls.OPEN_README})


# The evidence of a step the effect guard refused part way (contracts._UNCONFIRMED: it may have happened).
PART_WAY_EVIDENCE = "permission ended part way"


def _tries(step: Step, capability: Any, tier: int | None) -> int:
    """How many times a step may run: once, or for an idempotent step of tier 0 or 1, its retry limit and once more."""
    repeatable = step.idempotent and capability.idempotent and tier is not None and tier <= 1
    return min(step.retry_limit, capability.retry_limit) + 1 if repeatable else 1


def _approval_arguments(step: Step) -> dict[str, str]:
    """Bind the grant to its observed identity without exposing observation data as capability arguments."""
    assert step.prepared is not None
    return {"spec_digest": step.prepared.digest()}


_SPOKEN_ONLY = frozenset(
    {"read_page", "read_selection", "explain_architecture", "explain_with_claude", "screen_report", "describe_screen", "list_windows",
     "test_results", "show_change", "list_controls", "project_changes", "explain_failures", "summarize_page",
     "explain_file", "answer_question", "recent_downloads", "find_home_file"}
)


def plan(text: str, library: FileLibrary | None = None, here: Callable[[], str] | None = None) -> Task | str | None:
    line = spoken_line(" ".join(text.split()).strip(" ?!"))
    if line is not None:
        return command_task(line)
    lib = library if library is not None else load_library()
    norm = heard_slips(normalize(text).strip(" ?.!"))
    intent = interpret(norm, lib, here)
    if intent is not None:
        return _intent_task(intent)
    if norm in REPORT_PHRASES:
        name = REPORT_PHRASES[norm]
        return _task(f"{norm.capitalize()}.", CAPABILITIES[name].tier, name, {}, "The summary or report is spoken.")
    if norm in {"read the screen", "what is open", "what window is this"}:
        return _task("Read the active window.", 0, "inspect_active_window", {}, "The active window title is read.")
    command = parse(norm)
    if command.kind == "refuse":
        return command.text
    if command.name in controls.CAPABILITIES:
        arguments = {key: str(value) for key, value in command.extra.items()}
        return _task(
            controls.goal_line(command.name, arguments),
            tier_for(command.name, arguments, CAPABILITIES) or CAPABILITIES[command.name].tier,
            command.name,
            arguments,
            "The observed state matches the request.",
        )
    if command.name == "open_site":
        site = resolve_site(command.target)
        if site is None:
            return "I cannot open that page."
        return _task(
            f"Open {site.label}.",
            1,
            "open_site",
            {"site": site.key},
            f"{site.label} is the active page.",
        )
    if command.name == "search_web":
        if web_query(command.query) is None:
            return "Say what to search for."
        return _task(
            f"Search the web for {command.query}.",
            1,
            "search_web",
            {"query": command.query},
            "The search page is visible.",
        )
    if command.name == "search_maps":
        if maps_target(command.query) is None:
            return "Say what to search for on Google Maps."
        return _task(
            f"Search Google Maps for {command.query}.",
            1,
            "search_maps",
            {"query": command.query},
            "The Google Maps search is visible.",
        )
    if command.name == "search_github":
        kind = str(command.extra.get("kind") or "")
        if github_target(command.query, kind) is None:
            return "Say what to search for on GitHub."
        return _task(
            f"Search GitHub for {command.query}.",
            1,
            "search_github",
            {"query": command.query, "kind": kind},
            "The GitHub search page is visible.",
        )
    if command.name == "search_site":
        kind = str(command.extra.get("kind") or "")
        if site_search_target(command.target, kind, command.query) is None:
            return ask_search_line(command.target)
        return _task(
            f"Search {command.target} for {command.query}.",
            1,
            "search_site",
            {"site": command.target, "kind": kind, "query": command.query},
            "The search page is visible.",
        )
    if command.name == "open_library":
        listed = library_target(command.target)
        if listed is None:
            return "I cannot open that page."
        return _task(
            f"Open {listed[1]}.",
            1,
            "open_library",
            {"page": command.target},
            f"{listed[1]} is the active page.",
        )
    if command.name == "open_section":
        section = section_target(command.target, str(command.extra.get("section") or ""))
        if section is None:
            return "I cannot open that page."
        return _task(
            f"Open {section[1]}.",
            1,
            "open_section",
            {"site": command.target, "section": str(command.extra.get("section") or "")},
            f"{section[1]} is the active page.",
        )
    if command.name != "open_app":
        return None
    app = resolve_app(command.target)
    if app is None:
        return None
    mode = "focus" if command.extra.get("mode") == "focus" else "launch"
    if mode == "focus":
        return _task(
            f"Focus {app.label}.",
            1,
            "focus_application",
            {"app": app.key},
            f"{app.label} is the active window.",
        )
    return _task(
        f"Open {app.label}.",
        1,
        "launch_application",
        {"app": app.key},
        f"{app.label} is the active window.",
    )


def command_task(line: str, project: str = "this") -> Task | str:
    """An allowlisted developer command in the approved project; a refusal says why."""
    checked = parse_line(line)
    if isinstance(checked, str):
        return checked
    return _task(
        checked.goal(),
        checked.tier,
        RUN_COMMAND,
        {"project": project, "line": checked.shown()},
        "The command ran in the approved project and its exit code is known.",
    )


def send_task(label: str, written: str) -> Task:
    """Pressing Enter in a dictated message box. Tier 3, so it waits for "approve submit", bound to a digest of the
    words ``written`` (never the words: they stay out of the audit log and the approval history)."""
    return _task(
        f"send the message in {label}",
        CAPABILITIES["send_message"].tier,
        "send_message",
        {"message": words_digest(written)},
        "The message box no longer ends with the dictated text.",
    )


def submit_task(label: str, written: str) -> Task:
    """Pressing Enter in a proven page field. Tier 3, so it waits for "approve submit", bound as send_task is."""
    return _task(
        f"submit the form in {label}",
        CAPABILITIES["submit_form"].tier,
        "submit_form",
        {"message": words_digest(written)},
        "The page title changes after Enter.",
    )


def _intent_task(intent: FileIntent) -> Task | str:
    if intent.kind == "message":
        return intent.message
    if intent.kind == "explain_project":
        return _task(
            "Explain the approved project.",
            0,
            "explain_project",
            {"project": intent.root},
            "The explanation cites files inside the approved root.",
        )
    if intent.kind == "search_approved_files":
        return _task(
            "Search approved files.",
            0,
            "search_approved_files",
            {"project": intent.root, "query": intent.query},
            "The results are paths inside the approved root.",
        )
    if intent.kind == "read_document":
        return _task(
            "Read one approved document.",
            0,
            "read_document",
            {"project": intent.root, "path": intent.path},
            "The summary cites that file and does not change it.",
        )
    if intent.kind == "plan_change":
        return _task(
            "Plan a change without editing.",
            0,
            "plan_change",
            {"project": intent.root, "topic": intent.query or "unspecified"},
            "No file is edited.",
        )
    return "I did not catch that."


def spec_from(task: Task, phrase: str, tier: int, capability: Any) -> ActionSpec:
    """The ActionSpec of a planned one-step task: its capability, checked arguments and the target they name, and the
    tier the registry gave (``tier``); everything else from the registered ``capability``'s contract (REQ-P8-006.2):
    idempotence, retries, time limit, how it acts, what is true afterwards, what it acts on and the check that
    verifies it, with the best level that check can reach."""
    step = task.steps[0]
    verify = capability.verify
    return ActionSpec(
        action_id="", capability=step.capability, arguments=dict(step.arguments),
        target=step.target or target_for(capability.target_kind, step.arguments), tier=tier, approval=APPROVALS[tier],
        idempotent=capability.idempotent, retry_limit=capability.retry_limit, timeout_s=float(capability.timeout_s),
        verification=f"{getattr(verify, '__module__', '')}.{getattr(verify, '__qualname__', '')}",
        verify_level=capability.verify_level, method=capability.method, goal=task.goal,
        expects=expected(capability.expects, step.arguments), phrase=phrase,
    )


def _words_of(text: str) -> str:
    """Words as a step's are compared: spoken case, hyphens and closing marks do not count."""
    return normalize(text).strip(" ?.!")


def _task(goal: str, risk: int, capability: str, arguments: dict[str, str], expects: str) -> Task:
    spec = CAPABILITIES.get(capability)
    timeout_s = 8.0 if spec is None else spec.timeout_s
    retry_limit = 0 if spec is None else spec.retry_limit
    idempotent = True if spec is None else spec.idempotent
    return Task(
        id=uuid.uuid4().hex[:12],
        goal=goal,
        risk=risk,
        steps=[
            Step(
                id=f"{capability}-1",
                capability=capability,
                arguments=arguments,
                expects=expects,
                timeout_s=timeout_s,
                retry_limit=retry_limit,
                idempotent=idempotent,
                recovery="Stop and say what failed.",
                on_cancel="Kill the worker process group and do not start the next step.",
            )
        ],
    )


def _preview(task: Task, step: Step) -> str:
    if step.capability in controls.CAPABILITIES:
        return controls.preview_line(step.capability, step.arguments)
    if step.capability == "inspect_active_window":
        return "I would read the active window."
    if step.capability == "explain_project":
        return f"I would explain {step.arguments.get('project', 'the project')} and I would not change a file."
    if step.capability == "search_approved_files":
        return f"I would search {step.arguments.get('project', 'the project')} and I would not change a file."
    if step.capability == "read_document":
        return f"I would read {step.arguments.get('path', 'that file')} and I would not change a file."
    if step.capability == "plan_change":
        return f"I would plan a change in {step.arguments.get('project', 'the project')} and I would not edit a file."
    if step.capability == "open_site":
        site = resolve_site(str(step.arguments.get("site", "")))
        label = site.label if site is not None else "That page"
        return f"{label} would be opened."
    if step.capability == "search_web":
        return f"I would search the web for {step.arguments.get('query', 'that')}."
    if step.capability == "search_maps":
        return f"I would search Google Maps for {step.arguments.get('query', 'that')}."
    if step.capability == "search_github":
        target = github_target(str(step.arguments.get("query", "")), str(step.arguments.get("kind", "")))
        if target is None:
            return "I would search GitHub."
        return f"I would search {target[1]}."
    if step.capability == "search_site":
        return would_search_line(
            str(step.arguments.get("site", "")),
            str(step.arguments.get("kind", "")),
            str(step.arguments.get("query", "")),
        )
    if step.capability == "open_library":
        listed = library_target(str(step.arguments.get("page", "")))
        label = listed[1] if listed is not None else "That page"
        return f"{label} would be opened."
    if step.capability == "open_section":
        section = section_target(
            str(step.arguments.get("site", "")), str(step.arguments.get("section", ""))
        )
        if section is None:
            return "That page would be opened."
        return section_would_line(section[1], section[3])
    if step.capability == "install_extension":
        name = str(step.arguments.get("name") or "the extension")
        publisher = str(step.arguments.get("publisher") or "").strip()
        who = f"{name} by {publisher}" if publisher else name
        line = f"I would install {who}. The browser would not open."
        if any(
            item.capability == "open_site" and item.arguments.get("site") == "github" for item in task.steps
        ):
            return line + " Then GitHub would be opened."
        return line
    app = resolve_app(str(step.arguments.get("app", "")))
    if app is None:
        return f"I would run {task.goal}."
    return f"{app.label} would be opened."


def _blocked(task: Task, step: Step) -> str:
    if step.capability in controls.CAPABILITIES:
        return controls.blocked_line(step.capability, step.arguments)
    if step.capability == "open_site":
        site = resolve_site(str(step.arguments.get("site", "")))
        label = site.label if site is not None else "that page"
        return f"Read only mode will not open {label}."
    if step.capability == "search_web":
        return "Read only mode will not search the web."
    if step.capability == "search_maps":
        return "Read only mode will not search Google Maps."
    if step.capability == "search_github":
        return "Read only mode will not search GitHub."
    if step.capability == "search_site":
        return blocked_search_line(str(step.arguments.get("site", "")))
    if step.capability == "open_library":
        listed = library_target(str(step.arguments.get("page", "")))
        label = listed[1] if listed is not None else "that page"
        return f"Read only mode will not open {label}."
    if step.capability == "open_section":
        section = section_target(
            str(step.arguments.get("site", "")), str(step.arguments.get("section", ""))
        )
        label = section[1] if section is not None else "that page"
        return section_blocked_line(label)
    if step.capability == "install_extension":
        name = str(step.arguments.get("name") or "an extension")
        return f"Read only mode will not install {name}."
    app = resolve_app(str(step.arguments.get("app", "")))
    if app is not None:
        return f"Read only mode will not open {app.label}."
    return f"Read only mode will not do that. {task.goal}"


def _can_retry(said: str) -> bool:
    return said.endswith(_RETRYABLE)
