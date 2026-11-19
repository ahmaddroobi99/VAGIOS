"""One gateway decision per spoken phrase of a typing part (RFC-01 A7 and "A7+", GATE-2 of Phase 3).

The parts that type outside the runtime ask the gateway (voice_os.authgate.Gateway) once for each phrase they answer,
each with its owner pair at tier 1 from the code (voice_os.authz.OWNER_TIERS): field dictation
(``("field", "dictate_text")``, RFC-01 A7), the writer's Mousepad typing and its Ctrl+Z (``("writer", "type_text")``,
``("writer", "undo_typing")``), and the page draft's aim and typing (``("page", "aim_field")``,
``("page", "type_text")``). What else types does so through one of them: the window's insert button, the brainstorm
notes and compose through the writer or the page, "write … here" through the field.

A part marks each method that answers one phrase with ``@phrase("<action>")`` and calls ``self.phrases.acting()``
before each of its desktop effects. The decision is made as the phrase begins, so it is recorded in every mode (C2,
state/effects.jsonl), a restricted mode's refusal included. The phrase's effects run inside that decision's grant
(``Gateway.executing``), entered at the first of them, with the part's cancel token as Stop; a phrase that acts on
nothing gives its grant back unused (``Gateway.release``: ``denied released``); a phrase inside another of the same
part shares its decision. Read-only and dry-run mode keep each part's own words, which its mode checks say before any
typing, or a desktop effect (``acting()``: bringing the part's window forward, a key, a paste, the clipboard, a click)
reached without a grant is refused (Unauthorised) and never runs; its words come from ``refusal``, today's sentences
(fix round 1, the auth review's M-1 and the C2 review's L2: a refused phrase no longer brings its window forward, in a
restricted mode, for a revoked owner, with no record possible, or after Stop).
"""

from __future__ import annotations

import contextlib
import functools
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

from voice_os.authgate import UNRECORDED, Refused, Stopped, Unauthorised, Unrecorded
from voice_os.authz import AuthorisationRequest, Decision, Owner, owner_tier
from voice_os.desktop import HelperFailed
from voice_os.cancel import Cancelled, Ended, tracking
from voice_os.policy import UNLISTED

Method = TypeVar("Method", bound=Callable[..., Any])
# Said when a phrase reaches its typing in a restricted mode before its part's own check said why not: field
# dictation's own lines (its read-only words, and "I would write in <place>." for a dry run). Only the page draft,
# which has no mode check of its own, reaches them (GATE-2's F-2: it clicked and typed there before), and only on a
# desktop that reports no stacking order (Actor._start_dictation's older path) or a page follow-up.
READ_ONLY = "Read only mode will not type."
DRY_RUN = "I would write in {place}."


@dataclass
class _Phrase:
    decision: Decision
    stack: contextlib.ExitStack = field(default_factory=contextlib.ExitStack)
    entered: bool = False


class Phrases:
    """The phrase decisions of one typing part: its owner, the gateway it was given, and how to read its mode and its
    cancel token (the part's own attributes, read as each phrase begins)."""

    def __init__(self, gateway: Any, owner: Owner, part: Any) -> None:
        self.gateway = gateway
        self.owner = owner
        self.part = part
        self._now = threading.local()

    def run(self, action: str, method: str, work: Callable[[], Any]) -> Any:
        """``work``, one phrase of ``action`` (``method`` answers it), under its decision; a refusal before it acted is
        said (``refusal``) as the part's result."""
        if getattr(self._now, "phrase", None) is not None:
            return work()  # a phrase inside another of this part: the outer decision covers it
        part = self.part
        decision = self.gateway.authorise(AuthorisationRequest(
            owner=self.owner, capability=action, tier=owner_tier(self.owner, action), tier_source="code",
            arguments={"phrase": method}, summary=f"{self.owner} {action}", seconds=15.0,
            read_only=part.read_only, dry_run=part.dry_run))
        now = _Phrase(decision)
        self._now.phrase = now
        try:
            # The desktop helpers the phrase starts are tracked by its part's cancel token (the C2 review's M2).
            with now.stack, tracking(getattr(part, "cancel", None)):
                result = work()
                cancel = getattr(part, "cancel", None)
                if now.entered and cancel is not None and getattr(cancel, "cancelled", False) is True:
                    raise Ended(result)  # Stop ended the phrase while it acted: recorded cancelled (the C2 review's M1)
        except Ended as ended:
            return ended.result
        except (Cancelled, HelperFailed) as error:
            # A helper Stop ended, or one that did not finish (voice_os.desktop): its block recorded cancelled or
            # failed; said with Stop's words, or that nothing landed (the field's own sentence).
            said = "Stopped." if isinstance(error, Cancelled) else f"That did not land in {_place(part)}."
            plain = getattr(part, "phrase_refused", None)
            if callable(plain):
                return plain(said)
            from voice_os.writing import WriteResult

            return WriteResult(said, False, "cancelled" if isinstance(error, Cancelled) else "helper failed", action)
        except Refused as error:
            if error.part_way:
                raise
            said = refusal(error, decision, _place(part))
            plain = getattr(part, "phrase_refused", None)
            if callable(plain):
                return plain(said)  # a part that answers in words alone (the listen path's dictator)
            from voice_os.writing import WriteResult  # the parts' result; writing imports this module

            return WriteResult(said, False, error.evidence, action, log=False)
        finally:
            self._now.phrase = None
            if not now.entered:
                self.gateway.release(decision.grant)
        proved = getattr(result, "verified", None)
        level = str(getattr(result, "level", "effect"))  # "" claims no proof (the C2 re-check's N1)
        if now.entered and isinstance(proved, bool) and level:
            # What the part proved after its effects (a read-back, a check of where the text landed) goes to the
            # gateway: verified or verification_failed, never a bare "completed" (the C2 review's M1).
            self.gateway.verified(decision.grant, ok=proved, level=level)
        return result

    def acting(self) -> None:
        """Before a desktop effect of the phrase, bringing its window forward included: the first one enters the
        decision's grant (``attempted`` is written first); without a grant, it is refused here and never runs. Outside
        a phrase (a runtime step calling the part, under that step's own grant) nothing is done."""
        now: _Phrase | None = getattr(self._now, "phrase", None)
        if now is None or now.entered:
            return
        grant = now.decision.grant
        if grant is None:
            raise Unauthorised(f"{self.owner}: no grant for this phrase ({now.decision.reason})")
        now.entered = True
        cancel = getattr(self.part, "cancel", None)
        now.stack.enter_context(self.gateway.executing(
            grant, stopped=lambda: bool(cancel is not None and cancel.cancelled)))


def refusal(error: Refused, decision: Decision, place: str = "the field") -> str:
    """What a phrase the gateway did not let act says: C2's words when no record can be kept, Stop's when Stop came
    first, the restricted mode's (READ_ONLY, DRY_RUN), else UNLISTED ("I cannot do that.")."""
    if isinstance(error, Unrecorded) or decision.reason == "unrecorded":
        return UNRECORDED
    if isinstance(error, Stopped) or decision.reason == "stopped":
        return "Stopped."
    if decision.reason == "read_only":
        return READ_ONLY
    return DRY_RUN.format(place=place) if decision.reason == "dry_run" else UNLISTED


def _place(part: Any) -> str:
    """Where a part types, as its own lines name it: the page's site, the field's window, else "the field"."""
    for where in (getattr(part, "site", None), getattr(part, "target", None)):
        label = getattr(where, "label", "")
        if isinstance(label, str) and label:
            return label
    return "the field"


def phrase(action: str) -> Callable[[Method], Method]:
    """Mark a typing part's method as one phrase of ``action`` (its pair is ``(part.phrases.owner, action)``)."""

    def mark(method: Method) -> Method:
        @functools.wraps(method)
        def run(self: Any, *args: Any, **kwargs: Any) -> Any:
            return self.phrases.run(action, method.__name__, lambda: method(self, *args, **kwargs))

        return run  # type: ignore[return-value]

    return mark
