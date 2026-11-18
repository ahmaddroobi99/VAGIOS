"""Inspect a form, preview a fill, and stop before submit. This module does not use the network.

A form is read, filled and submitted only in the window in front, never in another window of the same program
(_front_window).

A submit runs only after "approve submit", and presses the form's submit button once (REQ-P7-002). Pressed is not
sent: the form is then read again, as it was read before the press, a moment apart for a few seconds at most (Stop
ends the wait), until a read shows what the press did. The form gone from its window, whose title changed, is
"Submitted", said with the new page's name; a field of the form still shown that the page now marks invalid is "not
submitted", a failure; anything else may or may not have sent it, and is said ("I cannot confirm the form was sent")
and recorded so: voice_os.contracts classes that evidence unconfirmed, so a task stops there, and nothing presses the
button again.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from voice_os import authz
from voice_os.approvals import EXPIRED, Broker, Request
from voice_os.authgate import PART_WAY, UNRECORDED, EffectLog, Gateway, Refused, Stopped, Unrecorded
from voice_os.authz import AuthorisationRequest, Decision, Grant, Refusal
from voice_os.policy import UNLISTED
from voice_os.cancel import CancelToken
from voice_os.pagecontrol import page_name
from voice_os.paths import append_private
from voice_os.text import apply_punctuation, normalize

_BLOCKED_PIDS = {301690, 275136}
_DAILY_MARK = "stage-desk/index.html"
_APPROVAL_SECONDS = 15.0
# What a fill and a submit do (the gateway holds them while they act; voice_os.authz.OWNER_CONTRACTS).
_FILL_EFFECTS = frozenset({"type"})
_SUBMIT_EFFECTS = frozenset({"network", "pointer"})
# The evidence of a fill or submit the effect guard refused part way (contracts._UNCONFIRMED: it may have happened).
_PART_WAY_EVIDENCE = "permission ended part way"
_SUBMIT_NAMES = {"submit", "apply", "send", "purchase"}
# After the press the form is read again every _LOOK_SECONDS, until it shows what the press did: for
# _SUBMIT_SECONDS at most by the session's clock, and _LOOKS reads at most.
_LOOK_SECONDS = 0.25
_SUBMIT_SECONDS = 4.0
_LOOKS = 16
# What a press the form did not show the outcome of says (REQ-P7-002.4), with what was seen; never "Submitted".
_UNSURE = ("Pressed the submit button, but I cannot confirm the form was sent. {} Check the page before "
           "submitting again.")
_ALIASES = {
    "first name": "First name",
    "last name": "Last name",
    "email": "Email",
    "e mail": "Email",
    "summary": "Summary",
    "phone": "Phone",
    "password": "Password",
}
_PROFILE_KEYS = {
    "first_name": "First name",
    "last_name": "Last name",
    "email": "Email",
    "summary": "Summary",
}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_FILL = re.compile(r"^(?:please\s+)?fill(?:\s+in)?\s+(?:this|the)\s+form(?:\s+(.+))?$")
_CHANGE = re.compile(r"^(?:please\s+)?change\s+(.+?)\s+to\s+(.+)$")
_REVIEW = {
    "review the form",
    "review all fields",
    "show the fields",
    "show me the fields",
}
_MISSING = {
    "show me the fields that still need information",
    "what is missing",
    "which fields are blank",
}
_SUBMIT = {"submit", "submit the form", "submit this form", "send the form"}


@dataclass
class Field:
    label: str
    kind: str
    required: bool
    value: str
    set_text: object = None
    # The page marks it invalid (AT-SPI's invalid-entry state).
    invalid: bool = False


@dataclass
class Button:
    label: str
    # True when the toolkit took the press; False when it refused it or offers none; None when the call failed
    # with no answer, so the press may have reached the page (_press).
    press: object = None


@dataclass
class Snapshot:
    title: str
    pid: int
    fields: list[Field] = field(default_factory=list)
    buttons: list[Button] = field(default_factory=list)
    unlabeled: int = 0
    # Window manager identity, when available; title above names the accessibility application.
    window: str = ""
    window_id: str = ""


@dataclass(frozen=True)
class _FormTarget:
    """Copied approval identity of a fill or a submit: no live Field references or retained field values (Task 5.7)."""

    pid: int
    title: str
    window: str
    window_id: str
    fields_digest: str
    submit_label: str
    # Every submit-like button the form shows, sorted: one more, even labelled as the first, is another form.
    submit_labels: tuple[str, ...]
    process_start: int | None
    command_digest: str


@dataclass(frozen=True)
class _Seen:
    """What one read of the form showed, copied, since the next read may hand back the same objects changed: the
    window (its id and title), the labels of the fields, of those required and of those marked invalid, the submit
    buttons' labels, and the label of the button a submit presses."""

    pid: int
    window_id: str
    window: str
    labels: frozenset[str]
    required: frozenset[str]
    invalid: frozenset[str]
    buttons: frozenset[str]
    pressed: str

    @staticmethod
    def of(current: Snapshot) -> _Seen:
        labeled = [item for item in current.fields if item.label]
        button = _submit_button(current)
        submits = (item.label for item in current.buttons if normalize(item.label) in _SUBMIT_NAMES)
        return _Seen(current.pid, current.window_id, current.window, frozenset(item.label for item in labeled),
                     frozenset(item.label for item in labeled if item.required),
                     frozenset(item.label for item in labeled if item.invalid), frozenset(submits),
                     "" if button is None else button.label)

    def same_window(self, current: Snapshot) -> bool:
        """``current`` was read from the window this form was in: the same process, and the same window when the
        window manager gave its id. Another window of the same program (a second Firefox window brought forward)
        says nothing of this form, so its title is never taken for the page the form went to."""
        return current.pid == self.pid and (not self.window_id or current.window_id == self.window_id)

    def still_there(self, after: _Seen) -> bool:
        """This form shows in ``after``: the button pressed, or a field it requires. Its other fields do not
        count: one that stays from page to page (a browser's address bar or a site's search box, read with the
        page) would keep a form that went "there"."""
        return self.pressed in after.buttons or bool(self.required & after.labels)


@dataclass(frozen=True)
class _Verdict:
    """What a press did, as said and recorded: verified only for the form seen gone from a page that changed."""

    said: str
    verified: bool
    evidence: str
    labels: tuple[str, ...] = ()


@dataclass
class Proposal:
    pid: int
    title: str
    changes: dict[str, str]
    speech: str
    until: float
    # The previewed form; the approve fills that form or nothing.
    target: _FormTarget


# Said when the form re-read before a fill is no longer the previewed one.
_FILL_CHANGED = "The form changed. Ask to fill it again so I can check the new form. I have not filled it."


def pid_allowed(pid: int, command_line: Any) -> bool:
    if pid in _BLOCKED_PIDS or pid <= 0:
        return False
    try:
        text = command_line(pid)
    except Exception:
        text = ""
    return _DAILY_MARK not in text


def parse_facts(spoken: str) -> dict[str, str]:
    """Pull 'my label is value' pairs out of one spoken sentence."""
    text = normalize(spoken)
    keys = sorted(_ALIASES, key=len, reverse=True)
    pattern = "|".join(re.escape(key) for key in keys)
    finder = re.compile(rf"(?:my\s+)?({pattern})\s+is\s+")
    found = list(finder.finditer(text))
    facts: dict[str, str] = {}
    for index, match in enumerate(found):
        start = match.end()
        end = found[index + 1].start() if index + 1 < len(found) else len(text)
        raw = text[start:end].strip(" .,")
        if not raw:
            continue
        label = _ALIASES[match.group(1)]
        facts[label] = _present(label, raw)
    return facts


def load_profile(path: Path | None) -> dict[str, str] | None:
    if path is None or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    facts: dict[str, str] = {}
    for key, label in _PROFILE_KEYS.items():
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            facts[label] = _present(label, value.strip())
    return facts


class FormSession:
    def __init__(
        self,
        audit: Any,
        *,
        clock: Callable[[], float] = time.monotonic,
        dry_run: bool = False,
        read_only: bool = False,
        command_line: Any = None,
        inspect: Callable[[], Snapshot] | None = None,
        drafts: Path | None = None,
        profile: Path | None = None,
        desktop: Any = None,
        approvals: Broker | None = None,
        cancel: CancelToken | None = None,
        sleep: Callable[[float], None] = time.sleep,
        gateway: Gateway | None = None,
    ) -> None:
        self.audit = audit
        self.clock = clock
        # The actor's token (voice_os.ptt.Actor.use_cancel): Stop before a submit's press keeps it from happening,
        # and Stop after it ends the wait for what it did.
        self.cancel = cancel
        self.sleep = sleep
        # Fill (tier 2) and submit (tier 3) are decided by the actor's gateway (voice_os.authgate) and wait in its
        # broker (voice_os.approvals).
        # Built alone (the tests), with the tests' memory log and the audit log's secret predicate (imported here:
        # voice_os.audit's own imports reach this module).
        if gateway is None:
            from voice_os.audit import redact

            gateway = Gateway(approvals if approvals is not None else Broker(), redact=redact,
                              effects=EffectLog.memory(redact=redact))
        self.gateway = gateway
        self.approvals = self.gateway.broker
        self.fill_ticket: Request | None = None
        self.submit_ticket: Request | None = None
        self.dry_run = dry_run
        self.read_only = read_only
        self.command_line = command_line or _proc_cmdline
        self.desktop = desktop
        self.inspect = inspect or (lambda: inspect_active(self.command_line, self.desktop))
        self.drafts = drafts
        self.profile = profile
        self.pending: Proposal | None = None
        self.submit_pid = 0
        self.submit_until = 0.0
        self.submit_target: _FormTarget | None = None
        self._version = 0
        if self.drafts is not None and self.drafts.exists():
            # Metadata only: recover monotonic version numbers, never field values.
            for line in self.drafts.read_text(encoding="utf-8").splitlines():
                try:
                    version = json.loads(line).get("version", 0)
                    if type(version) is int and version > self._version:
                        self._version = version
                except (ValueError, AttributeError):
                    continue

    def clear(self) -> None:
        """Nothing of the form waits any more: forgotten first, then each question it asked ended, whose record may
        wait for the effect log (at most authgate.LOCK_WAIT; the C2 re-check's N1)."""
        tickets = (self.fill_ticket, self.submit_ticket)
        self._dropped()
        for ticket in tickets:
            if ticket is not None:
                self.gateway.reject(ticket)

    def _dropped(self) -> None:
        """Rejected, stopped, or superseded by another request: nothing of the form waits any more."""
        self.pending = None
        self.submit_pid = 0
        self.submit_until = 0.0
        self.submit_target = None
        self.fill_ticket = None
        self.submit_ticket = None

    def _ask_fill(self, target: _FormTarget, changes: dict[str, str]) -> Decision:
        """The gateway's decision on this fill (RFC-01 A4): blocked in read-only mode, a preview in a dry run, refused
        for a pair the owner table does not list, else asked; recorded either way (BC-4, C2)."""
        decision = self.gateway.authorise(AuthorisationRequest(
            owner="forms", capability="fill_form", tier=authz.owner_tier("forms", "fill_form"), tier_source="code",
            arguments=_fill_arguments(target, changes), summary=f"fill the form in {target.window or target.title}",
            seconds=_APPROVAL_SECONDS, read_only=self.read_only, dry_run=self.dry_run, clock=self.clock,
            on_drop=self._dropped))
        self.fill_ticket = decision.request
        return decision

    def fill_waiting(self) -> bool:
        return self.pending is not None and self.clock() <= self.pending.until

    def submit_waiting(self) -> bool:
        return self.submit_pid != 0 and self.clock() <= self.submit_until

    def approve_fill(self) -> str:
        if self.pending is None:
            return "There is nothing to approve."
        if self.clock() > self.pending.until:
            self.pending = None
            return "That approval expired."
        proposal = self.pending
        self.pending = None
        ticket, self.fill_ticket = self.fill_ticket, None
        granted = self.gateway.confirm(ticket, "approve", _fill_arguments(proposal.target, proposal.changes),
                                       authz.owner_tier("forms", "fill_form"), "fill_form")
        problem, grant = _granted(granted)
        if problem == EXPIRED:
            return "That approval expired."
        if problem == "stopped":
            return "Stopped."  # Stop came while the words were granted: nothing is filled (RFC-01 §4.5)
        if problem:
            self._log("fill_form", 2, "The form was not changed.", False, f"approval {problem}", 0, "", "rejected")
            return "That approval is no longer valid. The form was not changed."
        if self.dry_run or self.read_only:
            self.gateway.release(grant)
            self._log("fill_form", 2, "The form was not changed.", False, "not applied", 0, "", "rejected")
            return "Read only mode will not fill the form." if self.read_only else "The form would not change."
        try:
            current = self.inspect()
        except FormNote as exc:
            self.gateway.release(grant)
            return exc.message
        if current.pid != proposal.pid or not pid_allowed(current.pid, self.command_line):
            self.gateway.release(grant, "changed")
            self._log("fill_form", 2, "The form is not in focus.", False, "focus refused", 0, "", "rejected")
            return "The form is not in focus."
        if self._form_target(current) != proposal.target:
            self.gateway.release(grant, "changed")
            self._log("fill_form", 2, "The form changed. I have not filled it.", False, "form target changed", 0, "",
                      "rejected")
            return _FILL_CHANGED
        filled: list[str] = []
        failed: list[str] = []
        try:
            # The fill's key presses, holding its grant (RFC-01 A4; attempted recorded first, C2); a Stop that came
            # while that record was written means nothing is typed.
            with self.gateway.executing(grant, _FILL_EFFECTS, stopped=self._stopped):
                for label, value in proposal.changes.items():
                    match = _find(current, label)
                    if match is None or match.kind == "password" or not callable(match.set_text):
                        failed.append(label)
                        continue
                    if match.value == value:
                        filled.append(label)
                        continue
                    if not match.set_text(value):
                        failed.append(label)
                        continue
                    filled.append(label)
        except Stopped:
            self._log("fill_form", 2, "Stopped.", False, "cancelled", 0, "", "spoken")
            return "Stopped."
        except Refused as refused:
            if refused.part_way:
                self._log("fill_form", 2, PART_WAY, False, _PART_WAY_EVIDENCE, len(filled), ",".join(filled), "spoken")
                return PART_WAY
            self._log("fill_form", 2, "The form was not changed.", False, refused.evidence, 0, "", "rejected")
            return UNRECORDED if isinstance(refused, Unrecorded) else "That approval is no longer valid. The form was not changed."
        verified = not failed and bool(filled)
        self.gateway.verified(grant, ok=verified, level="effect")
        evidence = "values matched" if verified else "value differed"
        self._log("fill_form", 2, f"Filled {len(filled)} fields.", verified, evidence, len(filled), ",".join(filled), "spoken")
        self._save("fill", proposal.title, proposal.changes, [])
        if failed:
            names = ", ".join(failed)
            return f"{names} did not keep the value. I did not submit."
        names = _join(filled) if filled else "nothing"
        return f"Filled {names}. I did not submit."

    def confirm_submit(self) -> str:
        if not self.submit_waiting() or self.submit_target is None:
            if self.submit_ticket is not None:
                self.gateway.reject(self.submit_ticket)
            self.submit_pid = 0
            self.submit_until = 0.0
            self.submit_target = None
            self.submit_ticket = None
            return "There is nothing to submit."
        pid = self.submit_pid
        target, self.submit_target = self.submit_target, None
        self.submit_pid = 0
        self.submit_until = 0.0
        ticket, self.submit_ticket = self.submit_ticket, None
        granted = self.gateway.confirm(ticket, "approve submit", asdict(target),
                                       authz.owner_tier("forms", "submit_form"), "submit_form")
        problem, grant = _granted(granted)
        if problem == "stopped":
            self._log("submit_form", 3, "Stopped. I have not submitted the form.", False, "cancelled", 0, "", "spoken")
            return "Stopped. I have not submitted the form."
        if problem:
            self._log("submit_form", 3, "The form was not submitted.", False, f"approval {problem}", 0, "", "rejected")
            return "That approval is no longer valid. I have not submitted the form."
        if self.dry_run or self.read_only:
            self.gateway.release(grant)
            self._log("submit_form", 3, "The form was not submitted.", False, "not clicked", 0, "", "rejected")
            return "Read only mode will not submit the form." if self.read_only else "The form would not be submitted."
        try:
            current = self.inspect()
        except FormNote as exc:
            self.gateway.release(grant)
            return exc.message
        if current.pid != pid or not pid_allowed(current.pid, self.command_line):
            self.gateway.release(grant, "changed")
            self._log("submit_form", 3, "The form is not in focus.", False, "focus refused", 0, "", "rejected")
            return "The form is not in focus."
        if self._form_target(current) != target:
            self.gateway.release(grant, "changed")
            self._log("submit_form", 3, "The form changed. I have not submitted it.", False,
                      "form target changed", 0, "", "rejected")
            return "The form changed. Ask to submit again so I can check the new form. I have not submitted it."
        button = _submit_button(current)
        if button is None or not callable(button.press):
            self.gateway.release(grant, "changed")
            self._log("submit_form", 3, "There is no submit button.", False, "not clicked", 0, "", "rejected")
            return "There is no submit button."
        before = _Seen.of(current)
        if self._stopped():
            # Stop came while the form was read for the press: nothing is pressed, as dictation's Enter is not.
            self.gateway.release(grant, "stopped")
            self._log("submit_form", 3, "Stopped. I have not submitted the form.", False, "cancelled", 0, "", "spoken")
            return "Stopped. I have not submitted the form."
        # Pressed once, holding its grant; whatever is seen afterwards, never again for this approval. Stop is looked
        # at once more after the attempt is recorded, the last moment before the press (RFC-01 §4.5).
        try:
            with self.gateway.executing(grant, _SUBMIT_EFFECTS, stopped=self._stopped):
                pressed = button.press()
        except Stopped:
            self._log("submit_form", 3, "Stopped. I have not submitted the form.", False, "cancelled", 0, "", "spoken")
            return "Stopped. I have not submitted the form."
        except Refused as refused:
            if refused.part_way:
                self._log("submit_form", 3, PART_WAY, False, _PART_WAY_EVIDENCE, 0, "", "spoken")
                return PART_WAY
            self._log("submit_form", 3, "The form was not submitted.", False, refused.evidence, 0, "", "rejected")
            return UNRECORDED if isinstance(refused, Unrecorded) else (
                "That approval is no longer valid. I have not submitted the form.")
        if pressed is not None and not pressed:
            said = "The submit button did not run."
            self.gateway.verified(grant, ok=False, level="effect")
            self._log("submit_form", 3, said, False, "not clicked", 0, "", "spoken")
            return said
        # Taken, or asked with no answer (None): either may have sent the form, so what it did is looked at.
        verdict = self._after_press(before)
        self.gateway.verified(grant, ok=verdict.verified, level="effect")
        self._log("submit_form", 3, verdict.said, verdict.verified, verdict.evidence, len(verdict.labels),
                  ",".join(verdict.labels), "spoken")
        return verdict.said

    def _after_press(self, before: _Seen) -> _Verdict:
        """What the press did, from the form read again (REQ-P7-002.2, 002.6, 002.7).

        It is read every _LOOK_SECONDS until a read shows the press decided (_decided). After _SUBMIT_SECONDS,
        _LOOKS reads or a Stop, the press is unconfirmed, with what the last read showed as the evidence, which
        voice_os.contracts classes UNKNOWN: a page may still be sending it, so it is never called failed and never
        pressed again."""
        deadline = self.clock() + _SUBMIT_SECONDS
        after: _Seen | None = None
        stopped = False
        for _ in range(_LOOKS):
            stopped = self._stopped()
            if stopped:
                break
            self.sleep(_LOOK_SECONDS)
            stopped = self._stopped()
            if stopped:
                break
            after = self._read_again(before)
            verdict = None if after is None else _decided(before, after)
            if verdict is not None:
                return verdict
            if self.clock() >= deadline:
                break
        return _unconfirmed(before, after, stopped)

    def _read_again(self, before: _Seen) -> _Seen | None:
        """The form read again; None when it cannot be read, or the window in front is not the one it was in.

        Whatever the read raises, the press has happened, so it ends as "not read" and the press is still recorded
        (REQ-P7-002.6), never lost to an error."""
        try:
            current = self.inspect()
        except Exception:
            return None
        return _Seen.of(current) if before.same_window(current) else None

    def _stopped(self) -> bool:
        return self.cancel is not None and self.cancel.cancelled

    def handle(self, text: str) -> str | None:
        self._drop_expired()
        if text in _REVIEW:
            return self._review(only_missing=False)
        if text in _MISSING:
            return self._review(only_missing=True)
        if text in _SUBMIT:
            return self._arm_submit()
        changed = _CHANGE.match(text)
        if changed and self.pending is not None:
            return self._change(changed.group(1), changed.group(2))
        filled = _FILL.match(text)
        if filled:
            return self._propose(filled.group(1) or "")
        if self.pending is not None or self.submit_pid:
            return "Say approve or reject."
        return None

    def _propose(self, rest: str) -> str:
        if "from my profile" in rest or rest.strip() in {"from my approved profile", "from my profile"}:
            facts = load_profile(self.profile)
            if facts is None:
                return "There is no approved profile."
        else:
            facts = parse_facts(rest)
        try:
            current = self.inspect()
        except FormNote as exc:
            return exc.message
        problem = self._guard(current)
        if problem:
            return problem
        # Decided by the gateway before anything is asked (read-only blocks, a dry run previews: recorded, BC-4); the
        # words stay the mode's first, then the owner table's (C1.3), as before.
        speech, changes = _plan(current, facts)
        target = self._form_target(current)
        decision = self._ask_fill(target, changes)
        if self.read_only:
            self._log("fill_form", 2, "Read only mode will not fill the form.", False, "read-only", 0, "", "rejected")
            return "Read only mode will not fill the form."
        if self.dry_run:
            self._log("fill_form", 2, "Preview ready.", False, "dry-run", len(changes), ",".join(changes), "not_required")
            return f"{speech} The form would not change."
        if decision.request is None:
            return _refusal(decision)  # not in the owner table (C1.3), or no record possible: nothing asked or filled
        self.pending = Proposal(
            pid=current.pid,
            title=current.title,
            changes=changes,
            speech=speech,
            until=self.clock() + _APPROVAL_SECONDS,
            target=target,
        )
        self.submit_pid = 0
        self._save("preview", current.title, changes, [item.label for item in current.fields if item.label not in changes])
        self._log("fill_form", 2, "Preview ready.", False, "not submitted", len(changes), ",".join(changes), "pending")
        return speech

    def _change(self, label: str, value: str) -> str:
        if self.pending is None:
            return "There is no form waiting."
        facts = parse_facts(f"my {label} is {value}")
        if not facts:
            return "I do not know that field."
        try:
            current = self.inspect()
        except FormNote as exc:
            return exc.message
        if current.pid != self.pending.pid:
            self.pending = None
            return "The form is not in focus."
        target = self._form_target(current)
        if target != self.pending.target:
            # The changes were previewed for another form; they are not carried over to this one.
            self.clear()
            return _FILL_CHANGED
        merged = dict(self.pending.changes)
        notes: list[str] = []
        for key, item in facts.items():
            found = _find(current, key)
            if found is None:
                notes.append(f"I have no {key} field.")
                continue
            if key == "Password" or found.kind == "password":
                notes.append("Password stays blank.")
                merged.pop(key, None)
                continue
            if key == "Email" and not _EMAIL.match(item):
                merged.pop(key, None)
                notes.append("Email is not valid. It stays blank.")
                continue
            merged[key] = item
        speech, changes = _plan_changes(current, merged, notes)
        decision = self._ask_fill(target, changes)
        if decision.request is None:
            return _refusal(decision)  # not in the owner table (C1.3), or no record possible: nothing asked or filled
        self.pending = Proposal(
            pid=current.pid,
            title=current.title,
            changes=changes,
            speech=speech,
            until=self.clock() + _APPROVAL_SECONDS,
            target=target,
        )
        self._save("preview", current.title, changes, [])
        return speech

    def _arm_submit(self) -> str:
        if self.pending is not None:
            return "Approve the fill before submitting."
        try:
            current = self.inspect()
        except FormNote as exc:
            return exc.message
        problem = self._guard(current)
        if problem:
            return problem
        several = _submit_buttons(current)
        if len(several) > 1:
            return _several(several)
        button = _submit_button(current)
        if button is None:
            return "There is no submit button."
        # The gateway decides (RFC-01 A4; recorded, BC-4); the words stay the mode's first, then the owner table's.
        target = self._form_target(current)
        decision = self.gateway.authorise(AuthorisationRequest(
            owner="forms", capability="submit_form", tier=authz.owner_tier("forms", "submit_form"), tier_source="code",
            arguments=asdict(target), summary=f"press {button.label} in the form in {current.window or current.title}",
            seconds=_APPROVAL_SECONDS, read_only=self.read_only, dry_run=self.dry_run, clock=self.clock,
            on_drop=self._dropped))
        if self.read_only:
            return "Read only mode will not submit the form."
        if self.dry_run:
            return "The form would not be submitted."
        if decision.request is None:
            return _refusal(decision)  # not in the owner table (C1.3), or no record possible: nothing asked or pressed
        self.submit_ticket = decision.request
        self.submit_pid = current.pid
        self.submit_target = target
        self.submit_until = self.clock() + _APPROVAL_SECONDS
        self._log("submit_form", 3, "Waiting for approve submit.", False, "not clicked", 0, "", "pending")
        return "Say approve submit to submit the form. I have not submitted it."

    def _form_target(self, current: Snapshot) -> _FormTarget:
        """The identity a fill or submit approval is bound to: exact labels/values and process lifetime; SHA-256
        keeps field values out of approval storage.

        Required/type metadata and the selected button are included: the same displayed values must not approve
        a different operation. Sorting preserves duplicate fields while ignoring accessibility traversal order.
        Process start is Linux proc_pid_stat(5), field 22; loss of previously readable identity also changes the
        target, so a recycled or vanished process cannot spend its predecessor's approval.
        """
        fields = sorted((item.label, item.kind, item.required, item.value) for item in current.fields)
        payload = json.dumps((fields, current.unlabeled), ensure_ascii=True, separators=(",", ":"))
        button = _submit_button(current)
        try:
            command = str(self.command_line(current.pid))
        except Exception:
            command = ""
        return _FormTarget(
            current.pid, current.title, current.window, current.window_id,
            hashlib.sha256(payload.encode("utf-8")).hexdigest(),
            "" if button is None else button.label, tuple(sorted(item.label for item in _submit_buttons(current))),
            _proc_start(current.pid),
            hashlib.sha256(command.encode("utf-8")).hexdigest(),
        )

    def _review(self, *, only_missing: bool) -> str:
        try:
            current = self.inspect()
        except FormNote as exc:
            return exc.message
        problem = self._guard(current)
        if problem:
            return problem
        if not _is_form(current):
            return "There is no form in focus."
        lines = []
        for item in current.fields:
            if item.kind == "password":
                if not only_missing:
                    lines.append("Password stays blank.")
                continue
            if item.value.strip():
                if not only_missing:
                    shown = item.value if item.kind != "password" else ""
                    lines.append(f"{item.label} is {shown}.")
                continue
            if item.required or not only_missing:
                if only_missing and not item.required:
                    continue
                tail = ", required" if item.required and not only_missing else ""
                if only_missing:
                    lines.append(item.label)
                else:
                    lines.append(f"{item.label} is empty{tail}.")
        if current.unlabeled and not only_missing:
            lines.append("One field has no label. I will not fill it." if current.unlabeled == 1 else f"{current.unlabeled} fields have no label. I will not fill them.")
        if only_missing:
            if not lines:
                said = "No required field is blank."
            else:
                said = f"{_join(lines)} still need information."
        else:
            said = " ".join(lines) if lines else "There is no form in focus."
        self._log("inspect_form", 0, "Reviewed the form.", True, "labels", len(current.fields), "", "not_required")
        return said

    def _guard(self, current: Snapshot) -> str:
        if not pid_allowed(current.pid, self.command_line):
            return "The form is not in focus."
        if not _is_form(current):
            return "There is no form in focus."
        return ""

    def _drop_expired(self) -> None:
        now = self.clock()
        if self.pending is not None and now > self.pending.until:
            self.pending = None
        if self.submit_pid and now > self.submit_until:
            if self.submit_ticket is not None:
                self.gateway.reject(self.submit_ticket)
            self.submit_pid = 0
            self.submit_until = 0.0
            self.submit_target = None
            self.submit_ticket = None

    def _save(self, action: str, title: str, changes: dict[str, str], blank: list[str]) -> None:
        if self.drafts is None:
            return
        self._version += 1
        record = {
            "version": self._version,
            "action": action,
            "title": title,
            "fields": {label: len(value) for label, value in changes.items()},
            "blank": blank,
            "submitted": False,
        }
        append_private(self.drafts, json.dumps(record, ensure_ascii=True) + "\n")

    def _log(
        self,
        capability: str,
        tier: int,
        outcome: str,
        verified: bool,
        evidence: str,
        count: int,
        labels: str,
        approval: str,
    ) -> None:
        if self.audit is None:
            return
        self.audit.append(
            {
                "task_id": "",
                "goal": "Fill the form." if capability != "inspect_form" else "Review the form.",
                "step_id": f"{capability}-1",
                "capability": capability,
                "arguments": {"target": "form", "count": str(count), "labels": labels},
                "tier": tier,
                "approval": approval,
                "outcome": outcome,
                "verified": verified,
                "evidence": evidence,
                "dry_run": self.dry_run,
                "read_only": self.read_only,
            }
        )


class FormNote(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def inspect_active(command_line: Any, desktop: Any = None) -> Snapshot:
    try:
        import pyatspi
    except Exception as exc:
        raise FormNote("The form is not available.") from exc
    focused = _focused(desktop)
    if focused is None or not pid_allowed(focused[0], command_line):
        raise FormNote("The form is not in focus.")
    pid, window_id, window = focused
    try:
        bus = pyatspi.Registry.getDesktop(0)
    except Exception as exc:
        raise FormNote("The form is not available.") from exc
    app = None
    for candidate in bus:
        try:
            if int(candidate.get_process_id()) == pid:
                app = candidate
                break
        except Exception:
            continue
    if app is None:
        raise FormNote("There is no form in focus.")
    try:
        title = app.name or ""
    except Exception:
        title = ""
    fields: list[Field] = []
    buttons: list[Button] = []
    unlabeled_box = [0]
    stack = [_front_window(app, window, title, pyatspi)]
    seen = 0
    while stack and seen < 500:
        node = stack.pop()
        seen += 1
        try:
            count = node.childCount
        except Exception:
            continue
        _collect(node, pyatspi, fields, buttons, unlabeled_box)
        if _hidden_page(node, pyatspi):
            continue
        for index in range(min(count, 40)):
            try:
                stack.append(node.getChildAtIndex(index))
            except Exception:
                continue
    return Snapshot(title=title, pid=pid, fields=fields, buttons=buttons, unlabeled=unlabeled_box[0],
                    window=window, window_id=window_id)


def _front_window(app: Any, title: str, program: str, pyatspi: Any) -> Any:
    """The program's top-level window that is the one in front: the only part of it a form is read from, filled in
    or submitted in. Walking the whole program let another of its windows, read first, receive the fill or the
    press that was approved for the form in front.

    It is the one showing frame, dialog or window of the program titled as the window manager titles the active
    window (``title``). A page can give its window another's title, so when several are titled so, it is the one of
    them AT-SPI marks active (the window with the focus), and a window titled so is not taken while AT-SPI marks
    another of the program's windows active. Anything else cannot be told and raises FormNote; so does a window
    that cannot be read, since it could be the one in front or one titled as it."""
    wanted = title.strip()
    named: list[Any] = []
    active: list[Any] = []
    try:
        for index in range(int(app.childCount)):
            top = app.getChildAtIndex(index)
            if top.getRole() not in {pyatspi.ROLE_FRAME, pyatspi.ROLE_DIALOG, pyatspi.ROLE_WINDOW}:
                continue
            state = top.getState()
            if not state.contains(pyatspi.STATE_SHOWING):
                continue
            if (top.name or "").strip() == wanted:
                named.append(top)
            if state.contains(pyatspi.STATE_ACTIVE):
                active.append(top)
    except Exception:
        named, active = [], []
    focused = [top for top in named if any(top is other for other in active)]
    if active and len(focused) == 1:
        return focused[0]
    if not active and len(named) == 1:
        return named[0]
    if len(named) > 1:
        windows = f"{program} windows" if program else "windows of this program"
        raise FormNote(f"Several {windows} have the same title, so I cannot tell which form is meant. I have not "
                       "touched it. Close the others and ask again.")
    window = f"{program} window" if program else "window of this program"
    raise FormNote(f"I cannot tell which {window} is in front, so I have not touched its form.")


def _hidden_page(node: Any, pyatspi: Any) -> bool:
    """``node`` is a page not showing, a browser's tab behind the one in front: nothing in it is read, filled or
    pressed, whatever its own fields and buttons say of themselves. A page that cannot be read counts as hidden."""
    pages = {getattr(pyatspi, name) for name in ("ROLE_DOCUMENT_WEB", "ROLE_DOCUMENT_FRAME") if hasattr(pyatspi, name)}
    try:
        return node.getRole() in pages and not node.getState().contains(pyatspi.STATE_SHOWING)
    except Exception:
        return True


def _focused(desktop: Any) -> tuple[int, str, str] | None:
    """Read PID, window id and title from the same active-window observation."""
    if desktop is None:
        return None
    try:
        active = desktop.active_window()
    except Exception:
        return None
    if active is None:
        return None
    try:
        return int(desktop.pid(active.id)), str(active.id), str(getattr(active, "title", "") or "")
    except Exception:
        return None


def _collect(node: Any, pyatspi: Any, fields: list[Field], buttons: list[Button], unlabeled_box: list[int]) -> None:
    try:
        role = node.getRole()
        state = node.getState()
        name = (node.name or "").strip()
        showing = state.contains(pyatspi.STATE_SHOWING)
    except Exception:
        return
    if not showing:
        return
    if role == pyatspi.ROLE_PUSH_BUTTON and normalize(name) in _SUBMIT_NAMES:
        buttons.append(Button(label=name, press=_press(node)))
        return
    editable = state.contains(pyatspi.STATE_EDITABLE)
    textual = role in {pyatspi.ROLE_TEXT, pyatspi.ROLE_ENTRY, pyatspi.ROLE_PASSWORD_TEXT}
    if not (editable and textual):
        return
    if not name:
        unlabeled_box[0] += 1
        return
    kind = "password" if role == pyatspi.ROLE_PASSWORD_TEXT or normalize(name) in {"password", "passcode"} else "text"
    required = False
    try:
        required = state.contains(pyatspi.STATE_REQUIRED) or (node.description or "").strip().lower() == "required"
    except Exception:
        required = False
    # The ARIA mapping (Core-AAM) gives aria-invalid="true" this state. Whether Firefox also gives it to a value the
    # field's own HTML constraints refuse (:invalid, so a required field left blank from the start) is unverified
    # live; a mark the field had before the press is no evidence either way (_decided).
    invalid = False
    try:
        invalid = bool(state.contains(pyatspi.STATE_INVALID_ENTRY))
    except Exception:
        invalid = False
    value = ""
    try:
        value = node.queryText().getText(0, 2000)
    except Exception:
        value = ""
    fields.append(Field(label=name, kind=kind, required=required, value=value, set_text=_setter(node),
                        invalid=invalid))


def _setter(node: Any) -> Callable[..., bool]:
    def set_text(value: str, node: Any = node) -> bool:
        try:
            edited = node.queryEditableText()
            if not edited.setTextContents(value):
                return False
            seen = node.queryText().getText(0, len(value) + 8)
        except Exception:
            return False
        return bool(seen.replace("\r\n", "\n").rstrip("\n") == value)

    return set_text


def _press(node: Any) -> Callable[..., bool | None]:
    """The button's press (Button.press): its click, press or activate action, else its first.

    True says the toolkit took the press, not that the page acted on it. A button with no action, or a False
    answer, was not pressed. A doAction that fails with no answer (an AT-SPI call over D-Bus that times out or
    errs) may still have reached the page: None, which confirm_submit looks at as a press, never as "not run"."""

    def press(node: Any = node) -> bool | None:
        try:
            action = node.queryAction()
            names = [(action.getName(index) or "").lower() for index in range(action.nActions)]
        except Exception:
            return False
        if not names:
            return False
        chosen = next((index for index, name in enumerate(names) if name in {"click", "press", "activate"}), 0)
        try:
            return bool(action.doAction(chosen))
        except Exception:
            return None

    return press


def _plan(current: Snapshot, facts: dict[str, str]) -> tuple[str, dict[str, str]]:
    changes: dict[str, str] = {}
    notes: list[str] = []
    known = {normalize(item.label): item for item in current.fields}
    for label, value in facts.items():
        match = known.get(normalize(label))
        if match is None:
            notes.append(f"I have no {label} field.")
            continue
        if match.kind == "password":
            continue
        if label == "Email" and not _EMAIL.match(value):
            notes.append("Email is not valid. It stays blank.")
            continue
        changes[match.label] = value
    return _plan_changes(current, changes, notes)


def _plan_changes(current: Snapshot, changes: dict[str, str], notes: list[str] | None = None) -> tuple[str, dict[str, str]]:
    notes = list(notes or [])
    clean = {
        label: value
        for label, value in changes.items()
        if (found := _find(current, label)) is not None and found.kind != "password"
    }
    lines: list[str] = []
    for item in current.fields:
        if item.kind == "password":
            lines.append("Password stays blank.")
            continue
        if item.label in clean:
            lines.append(f"{item.label} {clean[item.label]}.")
            continue
        lines.append(f"{item.label} stays blank." if not item.value.strip() else f"{item.label} stays {item.value}.")
    if current.unlabeled:
        lines.append("One field has no label. I will not fill it." if current.unlabeled == 1 else f"{current.unlabeled} fields have no label. I will not fill them.")
    lines.extend(notes)
    lines.append("Say approve to fill.")
    lines.append("I will not submit.")
    return " ".join(lines), clean


def _find(current: Snapshot, label: str) -> Field | None:
    wanted = normalize(label)
    for item in current.fields:
        if normalize(item.label) == wanted:
            return item
    return None


def _decided(before: _Seen, after: _Seen) -> _Verdict | None:
    """What one read after the press shows the press did; None while it shows neither outcome.

    The form gone from a window whose title changed is submitted, and that is said with the new title. A field of
    the form still shown that the page now marks invalid, and did not before the press, was refused: not
    submitted. A mark the field had before says nothing about the press."""
    if not before.still_there(after):
        if not (before.window and after.window and after.window != before.window):
            return None
        page = page_name(after.window) or after.window
        return _Verdict(f"Submitted the form: the form is gone and the page is now {page}.", True,
                        "form gone and window title changed after submit")
    refused = tuple(sorted((after.invalid & before.labels) - before.invalid))
    if not refused:
        return None
    return _Verdict(f"The form was not submitted: the page marks {_join(list(refused))} as invalid.", False,
                    "field marked invalid after submit", refused)


def _unconfirmed(before: _Seen, after: _Seen | None, stopped: bool) -> _Verdict:
    """A press no read showed the outcome of (REQ-P7-002.4, 002.7): said as unconfirmed with what the last read
    showed, and recorded unverified with evidence voice_os.contracts classes UNKNOWN, so it is never retried.

    Fields of the form marked invalid before the press as well are said too, as what was seen: the page may have
    refused the press for them, or sent the form and kept them (a form the page sends itself), so they are no
    failure. The form gone with no new window title may have been sent, or only hidden by its page."""
    marked: tuple[str, ...] = ()
    if after is None:
        seen, evidence = "I could not read the form again.", "form not read after submit"
    elif before.still_there(after):
        marked = tuple(sorted(after.invalid & before.labels))
        seen = "The form is still there."
        if marked:
            seen = f"The form is still there, and the page marks {_join(list(marked))} as invalid."
        evidence = "form still there after submit"
    else:
        seen = "The form is gone, but I did not see the page title change."
        evidence = "form gone, no new title after submit"
    if stopped:
        seen = "You stopped me before I could see what it did."
    return _Verdict(_UNSURE.format(seen), False, evidence, marked)


def _submit_buttons(current: Snapshot) -> list[Button]:
    return [button for button in current.buttons if normalize(button.label) in _SUBMIT_NAMES]


def _submit_button(current: Snapshot) -> Button | None:
    """The form's one submit button. With several, None: a page labels its controls as it likes, so which of them
    is the form's own cannot be told, and the first one read is not chosen (_several)."""
    buttons = _submit_buttons(current)
    return buttons[0] if len(buttons) == 1 else None


def _several(buttons: list[Button]) -> str:
    names = _join(sorted(button.label for button in buttons))
    return (f"The form has {len(buttons)} submit buttons, {names}, so I will not choose one. Press the one you mean "
            "yourself. I have not submitted it.")


def _granted(granted: Grant | Refusal) -> tuple[str, Grant | None]:
    """A confirm's answer as (why not, or ""; the grant, when there is one)."""
    return (granted.why, None) if isinstance(granted, Refusal) else ("", granted)


def _refusal(decision: Decision) -> str:
    """What is said when the gateway refused a form's question in ordinary mode: the effect log's sentence when no
    record could be kept (C2), Stop's when Stop came while it was decided, else the runtime's words for what it
    cannot do (C1.3's UNLISTED)."""
    if decision.reason == "stopped":
        return "Stopped."
    return UNRECORDED if decision.reason == "unrecorded" else UNLISTED


def _fill_arguments(target: _FormTarget, changes: dict[str, str]) -> dict[str, Any]:
    """What a fill approval covers: the previewed form's identity and the exact values to write. The broker keeps
    only a digest of these (voice_os.approvals.digest), so no value reaches its trail."""
    return {"form": asdict(target), "changes": dict(changes)}


def _is_form(current: Snapshot) -> bool:
    labeled = [item for item in current.fields if item.label and item.kind == "text"]
    return len(labeled) >= 2 or bool(current.buttons)


def _present(label: str, value: str) -> str:
    if label == "Email":
        shaped = f" {value.lower()} ".replace(" at ", "@").replace(" dot ", ".")
        return shaped.replace(" ", "")
    if label in {"First name", "Last name"}:
        return " ".join(part.capitalize() for part in value.split())
    if label == "Password":
        return value
    return apply_punctuation(value)


def _join(names: list[str]) -> str:
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return f"{', '.join(names[:-1])}, and {names[-1]}"


def _proc_cmdline(pid: int) -> str:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return ""
    return raw.replace(b"\x00", b" ").decode("utf-8", errors="replace")


def _proc_start(pid: int) -> int | None:
    """Linux proc_pid_stat(5) field 22 identifies the process lifetime, or None if unavailable."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
        _name, closed, rest = stat.rpartition(")")
        start = int(rest.split()[19]) if closed else 0
        return start if start > 0 else None
    except (OSError, ValueError, IndexError):
        return None
