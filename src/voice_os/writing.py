"""Insert text into Mousepad and read it back. This module does not use the network."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from voice_os import authz
from voice_os.approvals import EXPIRED, Request
from voice_os.authgate import ASKS, PART_WAY, UNRECORDED, Gateway, Refused, Stopped, Unrecorded
from voice_os.authz import AuthorisationRequest, Refusal, Verdict
from voice_os.cancel import Cancelled, tracking
from voice_os.policy import UNLISTED
from voice_os.text import apply_punctuation
from voice_os.revision import Revision, cleanup, replace_words
from voice_os.desktop import Desktop
from voice_os.phrases import Phrases, phrase

# These processes are never typed into. The check is local on purpose:
# this module must not import the browser installer.
_BLOCKED_PIDS = {301690, 275136}
_DAILY_MARK = "stage-desk/index.html"
_SENTINEL = "\u2063voice-os\u2063"
# What replacing the draft does (the gateway holds it while it acts; voice_os.authz.OWNER_CONTRACTS).
_REPLACE_EFFECTS = frozenset({"clipboard", "keys", "pointer", "type"})
# BC-9 said again once the clipboard no longer holds the original it named (GATE-2 fix round 2, the C2 re-check's N3;
# new words, for Ahmad to confirm).
CLIPBOARD_CHANGED = ("The undo did not finish, so the draft may be partly changed. I put the original draft on the "
                     "clipboard, but it holds something else now. Check Mousepad before retrying.")


# The words that resume paused writing (voice_os.ptt), "continue writing" too (review re-check of 0139db7: hands-free
# admitted it while paused, and the actor did not know it).
RESUME_WRITING = frozenset({"resume writing", "resume dictation", "resume dictating", "continue writing",
                            "continue dictation"})

@dataclass(frozen=True)
class WriteResult:
    said: str
    verified: bool
    evidence: str
    capability: str
    chars: int = 0
    log: bool = True
    outcome: str = ""
    goal: str = "Write in Mousepad."
    tier: int = 1
    # How well ``verified`` was checked (contracts.VERIFY_LEVELS): the text read back ("effect"), or only that the
    # paste or click was delivered ("delivered", a page that cannot be read back). A phrase reports it to the gateway
    # after its block (voice_os.phrases; GATE-2 fix round 1, the C2 review's M1); "" claims no proof, so none is
    # reported (a page aim that clicked nothing, fix round 2).
    level: str = "effect"

    @property
    def logged_outcome(self) -> str:
        return self.outcome or self.said


class Writer:
    """Type only when the active window id is a real Mousepad window."""

    def __init__(self, desktop: Any, *, dry_run: bool = False, read_only: bool = False, command_line: Any = None,
                 reader: Any = None, clock: Any = None, cancel: Any = None, gateway: Gateway):
        self.clock = clock or time.monotonic
        self.cancel = cancel
        # Replacing the draft (tier 2) is decided by the actor's gateway (voice_os.authgate) and waits in its broker;
        # the composition root's, always (RFC-01 A10: no private broker, no memory log of its own).
        self.gateway = gateway
        self.approvals = self.gateway.broker
        # Its Mousepad typing and Ctrl+Z ask the same gateway once per phrase (GATE-2's A7+, voice_os.phrases).
        self.phrases = Phrases(gateway, "writer", self)
        self.ticket: Request | None = None
        self.revision: Revision | None = None
        # The revision an undo would restore, with the approved replace_text decision it came from (its decision_id,
        # set wherever it is set: the undo names it and its grant is derived from it, E7); and the BC-9 reply of an
        # undo that began changing the draft and did not finish, said again when the undo is asked again (L-4).
        self.recovery: Revision | None = None
        self.unfinished: WriteResult | None = None
        self.desktop = desktop
        self.dry_run = dry_run
        self.read_only = read_only
        self.command_line = command_line or _proc_cmdline
        self.reader = reader if reader is not None else _atspi_text
        self.drafting = False
        self.paused = False
        self.window_id: int | None = None
        self.chunks: list[str] = []

    def start(self, window: int | None = None) -> WriteResult:
        """Write in ``window`` when it is a real Mousepad window, else in the active one.

        The Voice OS window is in front while the person speaks, so the caller
        passes the Mousepad window that was under it.
        """
        wid = window if window is not None and window in self._candidates() else self._active_candidate()
        if wid is None:
            return WriteResult("The editor is not in focus.", False, "focus refused", "start_writing")
        self.window_id = wid
        self.drafting = True
        self.paused = False
        return WriteResult("Writing in Mousepad.", True, "active mousepad", "start_writing")

    def stop(self) -> WriteResult:
        self.abandon()
        return WriteResult("Stopped writing.", True, "drafting ended", "stop_writing", goal="Stop writing.")

    def pause(self) -> str:
        if not self.drafting:
            return "Writing is not started."
        self.paused = True
        return "Writing paused."

    def resume(self) -> str:
        if not self.drafting:
            return "Writing is not started."
        self.paused = False
        return "Writing resumed."

    def abandon(self) -> None:
        self.revision = None
        self.recovery = None
        self.unfinished = None
        self.drafting = False
        self.paused = False
        self.window_id = None
        self.chunks.clear()

    @phrase("type_text")
    def insert(self, spoken: str, *, literal: bool = False) -> WriteResult:
        if self.drafting and self.paused:
            return WriteResult("Writing is paused.", False, "paused", "insert_text", log=False)
        text = spoken if literal else self._shape(spoken)
        if not text.strip(" \t"):
            return WriteResult("I did not catch that.", False, "empty", "insert_text", log=False)
        if self.dry_run:
            if not self._preview_ok():
                return WriteResult("The editor is not in focus.", False, "focus refused", "insert_text")
            return WriteResult(
                "I would write that in Mousepad.",
                False,
                "dry-run",
                "insert_text",
                chars=len(text),
            )
        wid, error = self._lock()
        if error or wid is None:
            return self._refused(error or "The editor is not in focus.")
        if self.read_only:
            return WriteResult("Read only mode will not type.", False, "read-only", "insert_text", chars=len(text))
        if not self._deliver(wid, text):
            return WriteResult("The editor is not in focus.", False, "focus refused", "insert_text", chars=len(text))
        time.sleep(0.1)
        copied, source = self._read_editor(wid)
        if copied is None:
            return WriteResult("I could not read Mousepad.", False, source, "insert_text", chars=len(text))
        if not _contains(copied, text):
            return WriteResult("That did not land in Mousepad.", False, "editor read-back differed", "insert_text", chars=len(text))
        if self.drafting:
            self.chunks.append(text)
        evidence = "accessibility text matched" if source == "accessibility" else "editor read-back matched"
        return WriteResult("Wrote that.", True, evidence, "insert_text", chars=len(text))

    def read_back(self) -> WriteResult:
        if self.dry_run:
            return WriteResult(
                "I would read Mousepad.",
                False,
                "dry-run",
                "read_editor",
                goal="Read Mousepad.",
                tier=0,
                outcome="I would read Mousepad.",
            )
        wid, error = self._lock()
        if error or wid is None:
            result = self._refused(error or "The editor is not in focus.")
            return WriteResult(result.said, False, result.evidence, "read_editor", goal="Read Mousepad.", tier=0)
        copied, source = self._read_editor(wid)
        if copied is None:
            return WriteResult(
                "I could not read Mousepad.",
                False,
                source,
                "read_editor",
                goal="Read Mousepad.",
                tier=0,
            )
        shown = copied.replace("\r\n", "\n").rstrip("\n")
        if shown == "":
            said = "Mousepad is empty."
        elif len(shown) > 500:
            said = shown[:500].rstrip() + " and more."
        else:
            said = shown
        return WriteResult(
            said,
            True,
            source,
            "read_editor",
            chars=len(shown),
            goal="Read Mousepad.",
            tier=0,
            outcome="Read Mousepad." if shown else "Mousepad is empty.",
        )

    @phrase("undo_typing")
    def scratch(self) -> WriteResult:
        if not self.chunks:
            return WriteResult("Nothing to scratch.", False, "empty", "scratch_text", log=False)
        if self.dry_run:
            return WriteResult("I would scratch that.", False, "dry-run", "scratch_text", goal="Scratch the last phrase.")
        if self.read_only:
            return WriteResult("Read only mode will not type.", False, "read-only", "scratch_text", goal="Scratch the last phrase.")
        wid, error = self._lock()
        if error or wid is None:
            result = self._refused(error or "The editor is not in focus.")
            return WriteResult(result.said, False, result.evidence, "scratch_text", goal="Scratch the last phrase.")
        if not self._key(wid, "ctrl+z"):
            return WriteResult("The editor is not in focus.", False, "focus refused", "scratch_text", goal="Scratch the last phrase.")
        self.chunks.pop()
        return WriteResult("Scratched that.", True, "ctrl+z", "scratch_text", goal="Scratch the last phrase.")

    def propose_revision(self, old: str = "", new: str = "", rewrite: Any = None) -> WriteResult:
        self.revision = None
        # The gateway decides before Mousepad is touched (RFC-01 A5; read-only blocks, a dry run previews, recorded,
        # BC-4); the question is put once the revision is known (Gateway.ask). The words stay the mode's first.
        decision = self.gateway.authorise(AuthorisationRequest(
            owner="writer", capability="replace_text", tier=authz.owner_tier("writer", "replace_text"),
            tier_source="code", arguments={}, summary="replace the draft in Mousepad", seconds=15.0,
            read_only=self.read_only, dry_run=self.dry_run, ask_now=False, clock=self.clock,
            rollback="restore_text"))  # its undo (E7) is granted only as derived from this decision
        if self.dry_run or self.read_only:
            return WriteResult("Revision preview is disabled in dry-run or read-only mode.", False,
                               "read-only preview", "preview_revision", log=False)
        if decision.verdict not in ASKS:
            # Not in the owner table (C1.3), or no record possible: Mousepad is not touched and nothing is asked.
            if decision.reason == "stopped":
                return WriteResult("Stopped.", False, "cancelled", "preview_revision", log=False)
            if decision.reason == "unrecorded":
                return WriteResult(UNRECORDED, False, Unrecorded.evidence, "preview_revision", log=False)
            return WriteResult(UNLISTED, False, "unlisted owner action", "preview_revision", log=False)
        try:
            prepared = self._revision_text(old, new, rewrite)
        except BaseException as error:
            # Stop during a model's rewrite (it takes seconds), or a failure reading the draft: ended, then raised (F1).
            self.gateway.withdraw(decision, "stopped" if isinstance(error, (Cancelled, Stopped)) else "error")
            raise
        if isinstance(prepared, WriteResult):
            # Nothing to ask about (no change, no draft, a limit): the decision ends here, never left waiting (F1).
            self.gateway.withdraw(decision)
            return prepared
        wid, original, proposed = prepared
        decision = self.gateway.ask(decision, arguments=_revision_arguments(wid, original, proposed),
                                    summary="replace the draft in Mousepad", on_drop=self._dropped)
        if decision.request is None and decision.reason == "stopped":
            # Stop came while the revision was prepared (a model's rewrite takes seconds): said as Stop, as before it.
            return WriteResult("Stopped.", False, "cancelled", "preview_revision", log=False)
        if decision.request is None:
            return WriteResult(UNRECORDED if decision.reason == "unrecorded" else UNLISTED, False,
                               f"gateway {decision.reason}", "preview_revision")
        self.ticket = decision.request
        self.revision = Revision(wid, original, proposed, self.clock() + 15.0)
        self.paused = self.drafting
        preview = proposed
        return WriteResult("Revision preview: " + preview + " Say approve within 15 seconds, or reject.",
                           True, "proposal only", "preview_revision", chars=len(proposed), tier=0,
                           outcome="Revision preview ready; editor unchanged.")

    def approve_revision(self) -> WriteResult:
        revision = self.revision
        self.revision = None
        ticket, self.ticket = self.ticket, None
        if revision is None:
            return WriteResult("There is no revision to approve.", False, "no proposal", "replace_text", log=False)
        granted = self.gateway.confirm(
            ticket, "approve", _revision_arguments(revision.window_id, revision.original, revision.proposed),
            authz.owner_tier("writer", "replace_text"), "replace_text",
        )
        problem = granted.why if isinstance(granted, Refusal) else ""
        if problem == EXPIRED:
            return WriteResult("Revision approval expired. Ask for a new preview.", False, "expired", "replace_text")
        if problem == "stopped":
            return WriteResult("Stopped.", False, "cancelled", "replace_text", tier=2)
        if problem or isinstance(granted, Refusal):
            return WriteResult("That approval is no longer valid. The draft is unchanged.", False, f"approval {problem}",
                               "replace_text")
        try:
            # The replacement, holding its grant (RFC-01 A5; attempted recorded first, C2); a Stop that came while
            # that record was written means the draft is not touched.
            with self.gateway.executing(granted, _REPLACE_EFFECTS,
                                        stopped=lambda: self.cancel is not None and self.cancel.cancelled), \
                    tracking(self.cancel):
                result = self._replace_revision(revision, undo=False, decision_id=granted.decision_id)
        except Stopped:
            return WriteResult("Stopped.", False, "cancelled", "replace_text", tier=2)
        except Refused as refused:
            if refused.part_way:
                # The effect guard refused part way (A9): the draft may be partly replaced; recovery kept, with the
                # decision it came from.
                self.recovery = replace(revision, decision_id=granted.decision_id)
                self.unfinished = None
                return WriteResult(PART_WAY, False, "permission ended part way", "replace_text", tier=2)
            return WriteResult(UNRECORDED if isinstance(refused, Unrecorded) else
                               "That approval is no longer valid. The draft is unchanged.", False, refused.evidence,
                               "replace_text")
        self.gateway.verified(granted, ok=result.verified, level="effect")
        if result.verified:
            self.chunks.clear()
        return result

    def reject_revision(self) -> None:
        """Forgotten first, then its question ended, whose record may wait for the effect log (at most
        authgate.LOCK_WAIT; the C2 re-check's N1)."""
        ticket = self.ticket
        self._dropped()
        if ticket is not None:
            self.gateway.reject(ticket)

    def _dropped(self) -> None:
        self.revision = None
        self.ticket = None

    def undo_revision(self) -> WriteResult:
        """"undo that" after an approved revision (GATE-2's E7, BC-9): no question only when all four hold: the
        approved replace_text decision is named (the undo's ``recovers``); the same editor still holds exactly the
        revision; the exact original is held, put back and read back exactly; and the undo holds a single-use grant
        the gateway derives from that decision (authz.DERIVED_PAIRS), inside ``executing``. Otherwise nothing is
        replaced and today's words say so. A replacement that fails part way keeps the original and puts it on the
        clipboard, and the undo is recorded ``rollback_failed``."""
        revision = self.recovery
        if revision is None:
            return WriteResult("There is no revision to undo.", False, "no recovery", "restore_text", log=False)
        decision = self.gateway.authorise(AuthorisationRequest(
            owner="writer", capability="restore_text", tier=authz.owner_tier("writer", "restore_text"),
            tier_source="code", arguments=_revision_arguments(revision.window_id, revision.proposed, revision.original),
            summary="restore the draft in Mousepad", seconds=15.0, read_only=self.read_only, dry_run=self.dry_run,
            undoes_action=revision.decision_id, clock=self.clock))
        grant = decision.grant
        if grant is None:
            if decision.verdict is Verdict.PREVIEW or decision.reason == "read_only":
                return self._replace_revision(revision, undo=True)  # its own words, before any effect
            if decision.reason in {"stopped", "unrecorded"}:
                return WriteResult("Stopped." if decision.reason == "stopped" else UNRECORDED, False,
                                   f"undo {decision.reason}", "restore_text", tier=2)
            if decision.reason == "used" and self.unfinished is not None:
                return self._unfinished_again()  # the undo began and did not finish: BC-9's words again (L-4, N3)
            return WriteResult("That approval is no longer valid. The draft is unchanged.", False,
                               f"undo {decision.reason}", "restore_text", tier=2)
        changed: list[bool] = []

        def changing() -> None:
            # The draft is about to change: the derivation is spent now, not when it was granted (the C2 review's M3).
            changed.append(True)
            self.gateway.spend(grant)

        try:
            with self.gateway.executing(grant, _REPLACE_EFFECTS,
                                        stopped=lambda: self.cancel is not None and self.cancel.cancelled), \
                    tracking(self.cancel):
                result = self._replace_revision(revision, undo=True, before_change=changing)
                if not result.verified and changed:
                    result = self._original_kept(revision, result)
        except Stopped:
            return WriteResult("Stopped.", False, "cancelled", "restore_text", tier=2)
        except Refused as refused:
            if refused.part_way:
                return WriteResult(PART_WAY, False, "permission ended part way", "restore_text", tier=2)
            return WriteResult(UNRECORDED if isinstance(refused, Unrecorded) else
                               "That approval is no longer valid. The draft is unchanged.", False, refused.evidence,
                               "restore_text", tier=2)
        finally:
            if not changed:
                self.gateway.give_back(grant)  # nothing changed: the revision may be undone again (M3)
        self.gateway.verified(grant, ok=result.verified, level="effect")
        if result.verified:
            self.recovery = None
            self.unfinished = None
        elif changed:
            self.unfinished = result
        return result

    def _unfinished_again(self) -> WriteResult:
        """The undo that began and did not finish, said again: BC-9's sentence only while the clipboard still holds the
        original it names; otherwise that it was put there and the clipboard holds something else now (the C2
        re-check's N3; new words, for Ahmad). The clipboard is only read, and the original stays in ``recovery``."""
        said, revision = self.unfinished, self.recovery
        if said is None or revision is None or not said.evidence.endswith("original on the clipboard"):
            return said if said is not None else WriteResult("There is no revision to undo.", False, "no recovery",
                                                             "restore_text", log=False)
        try:
            held = self.desktop.clipboard_text()
        except Exception:
            held = None
        if held == revision.original:
            return said
        return WriteResult(CLIPBOARD_CHANGED, False, f"{said.evidence}; the clipboard holds other text now",
                           "restore_text", tier=2)

    def _original_kept(self, revision: Revision, failed: WriteResult) -> WriteResult:
        """An undo that failed part way (BC-9): the original stays in ``recovery`` and goes on the clipboard, under the
        undo's own grant, so the person can paste it back; said so."""
        try:
            self.desktop.set_clipboard_text(revision.original)
        except Exception:
            return WriteResult("The undo did not finish, so the draft may be partly changed, and I could not put the "
                               "original on the clipboard. Check Mousepad before retrying.", False,
                               f"{failed.evidence}; original kept, clipboard failed", "restore_text", tier=2)
        return WriteResult("The undo did not finish, so the draft may be partly changed. The original draft is on the "
                           "clipboard: paste it into Mousepad.", False, f"{failed.evidence}; original on the clipboard",
                           "restore_text", tier=2)

    def _replace_revision(self, revision: Revision, *, undo: bool, decision_id: str = "",
                          before_change: Callable[[], None] | None = None) -> WriteResult:
        """The replacement (``undo`` False: the approved ``decision_id``'s) or the undo, in the exact editor; just
        before the draft starts to change, ``before_change`` (the undo spends its derivation there)."""
        capability = "restore_text" if undo else "replace_text"
        expected = revision.proposed if undo else revision.original
        replacement = revision.original if undo else revision.proposed
        def failure(message: str, evidence: str) -> WriteResult:
            return WriteResult(message, False, evidence, capability, tier=2)
        if self.dry_run or self.read_only:
            return failure("Read only or dry-run mode will not replace text.", "write disabled")
        if self.cancel is not None and self.cancel.cancelled:
            return failure("Stopped.", "cancelled")
        # Approval belongs to the exact editor used to create the proposal.
        if revision.window_id not in self._candidates():
            return failure("The editor is gone.", "window gone")
        try:
            self.desktop.activate(revision.window_id)
        except Exception:
            return failure("The editor is not in focus.", "focus refused")
        if not self._still(revision.window_id):
            return failure("The editor is not in focus.", "focus refused")
        current = self._copy(revision.window_id)
        if current != expected:
            return failure("The draft changed. Ask for a new preview; nothing was replaced.", "stale content")
        if not self._key(revision.window_id, "ctrl+a"):
            return failure("The editor is not in focus.", "focus refused")
        delivered = self._deliver(revision.window_id, replacement, before_change)
        # Keep recovery even on read-back failure, and when the paste reported a failure (a helper that hung after its
        # ctrl+v reports one though the text may have landed; the auth re-check's N-6): report uncertainty, never retry
        # blindly; the undo acts only on exactly the proposed text. A replacement's recovery carries the decision it
        # came from (the auth review's M-2, the C2 review's H1). A paste not attempted (the editor lost focus before
        # Ctrl+V), or one that reported a failure and left the editor holding exactly this revision's original, changed
        # nothing: an earlier revision's recovery stays (the auth re-checks 2 and 3, R2-1).
        if not undo and (delivered or (delivered is False and self._copy(revision.window_id) != revision.original)):
            self.recovery = replace(revision, decision_id=decision_id)
            self.unfinished = None
        if delivered is None and undo:
            # No Ctrl+V was pressed, so nothing of the draft changed: the undo's derivation was not spent and is given
            # back (GATE-3 step 0, the auth re-check 4's N4-2), and nothing is put on the clipboard.
            return failure("The editor is not in focus.", "focus refused")
        if not delivered:
            return failure("Replacement did not finish. Check the editor before retrying.", "paste failed")
        copied = self._copy(revision.window_id)
        if copied != replacement:
            return failure("I could not verify the replacement. Check the editor; do not retry blindly.", "read-back differed")
        return WriteResult("Restored the original draft." if undo else "Replaced the draft. Say undo last action to restore it.",
                           True, "exact editor read-back matched", capability,
                           chars=len(replacement), tier=2, outcome="Original restored." if undo else "Revision applied.")

    def _shape(self, spoken: str) -> str:
        text = apply_punctuation(spoken)
        if not text:
            return ""
        if self.chunks and not self.chunks[-1][-1].isspace() and text[0] not in ".,!?;:\n":
            return " " + text
        return text

    def _preview_ok(self) -> bool:
        if self.window_id is not None and self.window_id in self._candidates():
            return True
        return self._active_candidate() is not None

    def _revision_text(self, old: str, new: str, rewrite: Any) -> tuple[int, str, str] | WriteResult:
        """The editor's window, its draft and the revision proposed for it, or why there is nothing to propose."""
        wid, error = self._lock()
        if error or wid is None:
            return self._refused(error or "The editor is not in focus.")
        original = self._copy(wid)
        if original is None or not original.strip():
            return WriteResult("I could not read a draft to revise.", False, "empty or unreadable", "preview_revision")
        if len(original) > 600:
            return WriteResult("This draft is too long for a complete revision preview. Use a draft under 600 characters.", False, "size limit", "preview_revision")
        if rewrite is not None:
            # A model's rewrite (voice_os.rewrite): the same preview, approval and undo as a cleanup.
            proposed, problem = rewrite(original)
            if problem:
                return WriteResult(problem, False, "rewrite unavailable", "preview_revision")
        else:
            proposed = replace_words(original, old, new) if old else cleanup(original)
        if proposed == original:
            return WriteResult("No matching correction found. Offline cleanup only adjusts typography.", True,
                               "unchanged", "preview_revision", outcome="No correction needed.")
        if len(proposed) > 600:
            return WriteResult("The proposed draft is too long for a complete preview.", False, "preview limit", "preview_revision")
        return wid, original, proposed

    def _refused(self, error: str) -> WriteResult:
        evidence = "window gone" if error == "The editor is gone." else "focus refused"
        return WriteResult(error, False, evidence, "insert_text")

    def _lock(self) -> tuple[int | None, str]:
        if self.window_id is not None:
            if self.window_id not in self._candidates():
                self.abandon()
                return None, "The editor is gone."
            self.phrases.acting()
            try:
                self.desktop.activate(self.window_id)
            except Exception:
                return None, "The editor is not in focus."
            if not self._still(self.window_id):
                return None, "The editor is not in focus."
            return self.window_id, ""
        wid = self._active_candidate()
        if wid is None:
            return None, "The editor is not in focus."
        return wid, ""

    def _deliver(self, wid: int, text: str, before_change: Callable[[], None] | None = None) -> bool | None:
        """Paste ``text`` into the editor: True when it was delivered, False when the paste reported a failure (it may
        have landed), None when it was not attempted, so no Ctrl+V was pressed: the editor was no longer in front (the
        auth re-check 3's R2-1), also when it left inside the paste's own helper, or the clipboard could not be saved or
        written (Desktop.paste; GATE-3 step 0, the auth re-check 4's N4-1). ``before_change`` runs just before Ctrl+V,
        inside the paste's guard, so an undo spends its derivation only when its paste is attempted (N4-2)."""
        self.phrases.acting()
        if not self._still(wid):
            return None
        if isinstance(self.desktop, Desktop):
            def guard() -> bool:
                if not self._still(wid):
                    return False
                if before_change is not None:
                    before_change()
                return True

            try:
                pasted = self.desktop.paste(text, guard=guard)
            except Exception:
                return False
            return None if pasted == "not_attempted" else pasted == "pasted"
        if before_change is not None:
            before_change()
        try:
            delivered = self.desktop.paste_text(text)
        except Exception:
            return False
        return delivered is not False

    def _copy(self, wid: int) -> str | None:
        self.phrases.acting()
        try:
            previous = self.desktop.clipboard_text()
        except Exception:
            previous = ""
        try:
            if not self._key(wid, "ctrl+a"):
                return None
            try:
                self.desktop.set_clipboard_text(_SENTINEL)
            except Exception:
                return None
            if not self._key(wid, "ctrl+c"):
                return None
            copied = self.desktop.clipboard_text()
            for _ in range(5):
                if copied != _SENTINEL:
                    break
                time.sleep(0.05)
                copied = self.desktop.clipboard_text()
            if copied == _SENTINEL:
                self._key(wid, "End")
                return None
            self._key(wid, "End")
            return str(copied)
        finally:
            try:
                self.desktop.set_clipboard_text(previous)
            except Exception:
                pass

    def _key(self, wid: int, combo: str) -> bool:
        self.phrases.acting()
        if not self._still(wid):
            return False
        try:
            self.desktop.key(combo)
        except Exception:
            return False
        return True

    def _read_editor(self, wid: int) -> tuple[str | None, str]:
        found = self._editor_text(wid)
        if found is not None:
            return found, "accessibility"
        return self._copy(wid), "clipboard"

    def _editor_text(self, wid: int) -> str | None:
        try:
            pid = int(self.desktop.pid(wid))
        except Exception:
            return None
        if "mousepad" not in self.command_line(pid):
            return None
        try:
            return self.reader(pid)
        except Exception:
            return None

    def _still(self, wid: int) -> bool:
        if self.cancel is not None and self.cancel.cancelled:
            return False
        if wid not in self._candidates():
            return False
        try:
            active = self.desktop.active_window()
        except Exception:
            return False
        return active is not None and active.id == wid

    def _active_candidate(self) -> int | None:
        try:
            active = self.desktop.active_window()
        except Exception:
            return None
        if active is None:
            return None
        if active.id not in self._candidates():
            return None
        return int(active.id)

    def _candidates(self) -> list[int]:
        try:
            windows = self.desktop.windows_by_class("mousepad")
        except Exception:
            return []
        found = []
        for wid in windows:
            try:
                _x, _y, width, height = self.desktop.geometry(wid)
                pid = int(self.desktop.pid(wid))
            except Exception:
                continue
            if width <= 100 or height <= 100 or pid <= 0:
                continue
            if pid in _BLOCKED_PIDS or _DAILY_MARK in self.command_line(pid):
                continue
            found.append(wid)
        return found


def _revision_arguments(window: int, original: str, proposed: str) -> dict[str, str]:
    """What a revision approval is bound to: the window and both texts (only their digest is kept)."""
    return {"window": str(window), "original": original, "proposed": proposed}


def _atspi_text(pid: int) -> str | None:
    """Read Mousepad's own text buffer. None means the tree is not available."""
    try:
        import pyatspi
    except Exception:
        return None
    try:
        desktop = pyatspi.Registry.getDesktop(0)
    except Exception:
        return None
    app = None
    for candidate in desktop:
        try:
            if int(candidate.get_process_id()) == pid:
                app = candidate
                break
        except Exception:
            continue
    if app is None:
        return None
    chunks: list[str] = []
    stack = [app]
    seen = 0
    while stack and seen < 500:
        node = stack.pop()
        seen += 1
        try:
            count = node.childCount
        except Exception:
            continue
        if _is_editable(node, pyatspi):
            try:
                text = node.queryText()
                chunks.append(text.getText(0, text.characterCount))
            except Exception:
                pass
        for index in range(min(count, 40)):
            try:
                stack.append(node.getChildAtIndex(index))
            except Exception:
                continue
    if not chunks:
        return ""
    return max(chunks, key=len)


def _is_editable(node: Any, pyatspi: Any) -> bool:
    try:
        role = node.getRole()
        state = node.getState()
        if state.contains(pyatspi.STATE_EDITABLE):
            return True
        return bool(role == pyatspi.ROLE_TEXT)
    except Exception:
        return False


def _contains(copied: str, text: str) -> bool:
    raw = copied.replace("\r\n", "\n")
    return text in raw or text in raw.rstrip("\n")


def _proc_cmdline(pid: int) -> str:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return ""
    return raw.replace(b"\x00", b" ").decode("utf-8", errors="replace")
