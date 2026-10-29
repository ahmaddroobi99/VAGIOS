"""Plan a command, check it, run one step, verify it, and log the evidence."""

from __future__ import annotations

import threading
import time
import uuid

from voice_os.apps import resolve_app
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken, Cancelled
from voice_os.files import FileIntent, FileLibrary, interpret, load_library
from voice_os.parse import parse
from voice_os.policy import gate
from voice_os.registry import CAPABILITIES, validate, tier_for
from voice_os.sites import resolve_site, web_query
from voice_os.task import Step, Task, describe
from voice_os.text import normalize

_APPROVAL_SECONDS = 15.0
_RETRYABLE = ("did not take focus.", "did not open.")


class Runtime:
    def __init__(
        self,
        desktop,
        cancel: CancelToken,
        *,
        audit: AuditLog | None = None,
        dry_run: bool = False,
        read_only: bool = False,
        spawn=None,
        capabilities: dict | None = None,
        clock=time.monotonic,
        on_plan=None,
        planner=None,
        files: FileLibrary | None = None,
    ):
        self.desktop = desktop
        self.cancel = cancel
        self.audit = audit or AuditLog()
        self.dry_run = dry_run
        self.read_only = read_only
        self.spawn = spawn
        self.capabilities = capabilities if capabilities is not None else CAPABILITIES
        self.clock = clock
        self.on_plan = on_plan
        self.files = files if files is not None else load_library()
        self.planner = planner or (lambda text, library=self.files: plan(text, library))
        self.plan_text = ""
        self.pending: Task | None = None
        self.pending_index = 0
        self.pending_until = 0.0
        self.pending_mode = ""
        self.pending_echo = ""

    def command(self, text: str) -> str:
        planned = self.planner(text)
        if isinstance(planned, str):
            return planned
        task = planned
        if task is None:
            opened = parse(normalize(text))
            if opened.name == "open_app":
                return "I cannot open that."
            return "I did not catch that."
        return self.execute(task)

    def execute(self, task: Task) -> str:
        try:
            return self._execute(task)
        except Cancelled:
            task.status = "cancelled"
            self.plan_text = describe(task)
            self._log(task, None, approval="cancelled", outcome="Stopped.", verified=False, evidence="cancelled")
            return "Stopped."

    def approve(self, text: str) -> str:
        if self.pending is None:
            return "There is nothing to approve."
        if self.clock() > self.pending_until:
            task = self.pending
            self._clear_pending()
            task.status = "expired"
            self.plan_text = describe(task)
            self._log(task, None, approval="expired", outcome="That approval expired.", verified=False, evidence="15s")
            return "That approval expired."
        if self.pending_mode == "echo":
            if normalize(text) != self.pending_echo:
                return f"Say {self.pending_echo}."
        elif normalize(text) not in {"approve", "approve step"}:
            return "Say approve or reject."
        task = self.pending
        index = self.pending_index
        self._clear_pending()
        try:
            said = self._run(task, task.steps[index], "spoken")
            if task.status == "verified":
                for cursor in range(index + 1, len(task.steps)):
                    self.cancel.check()
                    said = self._begin_step(task, cursor, task.steps[cursor])
                    if task.status != "verified":
                        break
            self.plan_text = describe(task)
            return said
        except Cancelled:
            task.status = "cancelled"
            self.plan_text = describe(task)
            self._log(task, None, approval="cancelled", outcome="Stopped.", verified=False, evidence="cancelled")
            return "Stopped."

    def reject(self) -> str:
        if self.pending is None:
            return "There is nothing to reject."
        task = self.pending
        self._clear_pending()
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
        problem = validate(capability, step.arguments)
        if problem is not None or tier >= 4:
            task.status = "blocked"
            self._log(task, step, approval="rejected", outcome="I cannot do that.", verified=False, evidence=problem or "blocked")
            return "I cannot do that."
        decision = gate(tier, read_only=self.read_only, dry_run=self.dry_run)
        if decision == "preview":
            task.status = "preview"
            said = _preview(task, step)
            self._log(task, step, approval="not_required", outcome=said, verified=False, evidence="dry run")
            return said
        if decision == "block":
            task.status = "blocked"
            said = _blocked(task, step)
            self._log(task, step, approval="rejected", outcome=said, verified=False, evidence="read only" if self.read_only else "blocked")
            return said
        if decision in {"confirm", "confirm_echo"}:
            task.status = "awaiting_confirmation"
            self.pending = task
            self.pending_index = index
            self.pending_until = self.clock() + _APPROVAL_SECONDS
            self.pending_mode = "echo" if decision == "confirm_echo" else "approve"
            self.pending_echo = "approve submit"
            said = f"Say {self.pending_echo} to {task.goal}." if decision == "confirm_echo" else f"Say approve to {task.goal}."
            self.plan_text = describe(task)
            self._log(task, step, approval="pending", outcome=said, verified=False, evidence="waiting")
            return said
        return self._run(task, step, "not_required")

    def _run(self, task: Task, step: Step, approval: str) -> str:
        capability = self.capabilities[step.capability]
        attempts = step.retry_limit + 1 if step.idempotent else 1
        said = "That did not finish."
        evidence = "not run"
        verified = False
        for attempt in range(attempts):
            self.cancel.check()
            said, verified, evidence = self._once(capability, step)
            task.evidence.append(evidence)
            if verified:
                task.status = "verified"
                self._log(task, step, approval=approval, outcome=said, verified=True, evidence=evidence)
                return said
            if not _can_retry(said) or attempt + 1 >= attempts:
                break
        task.status = "failed"
        self._log(task, step, approval=approval, outcome=said, verified=False, evidence=evidence)
        return said

    def _once(self, capability, step: Step) -> tuple[str, bool, str]:
        box: dict = {}

        def work() -> None:
            try:
                box["said"] = capability.run(step.arguments, self)
            except Cancelled:
                box["cancelled"] = True
            except Exception:
                box["error"] = True

        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        worker.join(capability.timeout_s)
        if worker.is_alive():
            self.cancel.cancel()
            worker.join(0.4)
            return "That timed out.", False, "timeout"
        if box.get("cancelled") or self.cancel.cancelled:
            raise Cancelled()
        if box.get("error"):
            return "That did not finish.", False, "error"
        said = str(box.get("said") or "")
        verified, evidence = capability.verify(step.arguments, self, said)
        return said, verified, evidence

    def _log(self, task: Task, step: Step | None, *, approval: str, outcome: str, verified: bool, evidence: str) -> None:
        self.audit.append(
            {
                "task_id": task.id,
                "goal": task.goal,
                "step_id": "" if step is None else step.id,
                "capability": "" if step is None else step.capability,
                "arguments": {} if step is None else step.arguments,
                "tier": task.risk,
                "approval": approval,
                "outcome": outcome,
                "verified": verified,
                "evidence": evidence,
                "dry_run": self.dry_run,
                "read_only": self.read_only,
            }
        )

    def _clear_pending(self) -> None:
        self.pending = None
        self.pending_mode = ""
        self.pending_echo = ""


def plan(text: str, library: FileLibrary | None = None) -> Task | str | None:
    lib = library if library is not None else load_library()
    norm = normalize(text).strip(" ?.!")
    intent = interpret(norm, lib)
    if intent is not None:
        return _intent_task(intent)
    if norm in {"read the screen", "what is open", "what window is this"}:
        return _task("Read the active window.", 0, "inspect_active_window", {}, "The active window title is read.")
    command = parse(norm)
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


def _task(goal: str, risk: int, capability: str, arguments: dict, expects: str) -> Task:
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
    if step.capability == "install_extension":
        name = str(step.arguments.get("name") or "the extension")
        publisher = str(step.arguments.get("publisher") or "").strip()
        who = f"{name} by {publisher}" if publisher else name
        return f"I would install {who}. The browser would not open."
    app = resolve_app(str(step.arguments.get("app", "")))
    if app is None:
        return f"I would run {task.goal}."
    return f"{app.label} would be opened."


def _blocked(task: Task, step: Step) -> str:
    if step.capability == "open_site":
        site = resolve_site(str(step.arguments.get("site", "")))
        label = site.label if site is not None else "that page"
        return f"Read only mode will not open {label}."
    if step.capability == "search_web":
        return "Read only mode will not search the web."
    if step.capability == "install_extension":
        name = str(step.arguments.get("name") or "an extension")
        return f"Read only mode will not install {name}."
    app = resolve_app(str(step.arguments.get("app", "")))
    if app is not None:
        return f"Read only mode will not open {app.label}."
    return f"Read only mode will not do that. {task.goal}"


def _can_retry(said: str) -> bool:
    return said.endswith(_RETRYABLE)
