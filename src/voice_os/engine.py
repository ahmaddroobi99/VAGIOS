"""Connect a transcript to writing or to an action."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.a11y import A11y
from voice_os.amo import choose
from voice_os.audit import redact
from voice_os.approvals import Broker
from voice_os.authgate import EffectLog, Gateway
from voice_os.appcatalog import REMOTE, SESSION, SHARING, SYSTEM
from voice_os.desktop import Desktop
from voice_os.dictate import Dictator
from voice_os.extension import ExtensionInstaller
from voice_os.parse import Command, parse, strip_wake
from voice_os.runtime import Runtime
from voice_os.screen import Screen
from voice_os.session import Session
from voice_os.text import normalize

# Opens of a program or a place by name: push-to-talk commands, and words of the text while writing.
_OPENS = frozenset({"open_app", "open_web_place", "open_installed_app"})
# What such an open of a never-started program says instead (voice_os.webplace.place_command): text while writing too.
_NEVER_OPENED = frozenset({REMOTE, SHARING, SYSTEM, SESSION})


@dataclass
class Outcome:
    say: str = ""
    follow: bool = False
    ignore: bool = False


class DryInstaller:
    """Resolve the extension and say the three clicks, without touching the desktop."""

    def __init__(self, speaker: Callable[[str], Any]) -> None:
        self.speaker = speaker

    def install_addon(self, addon: Any) -> str:
        self.speaker("Opening the browser to extensions.")
        self.speaker(f"Searching for {addon.name}.")
        self.speaker(f"Downloading {addon.name}.")
        self.speaker(f"Finishing setup for {addon.name}.")
        return f"{addon.name} would be installed."

    def finish(self, pending: dict[str, Any] | None) -> str:
        if not pending:
            return "There is no extension waiting to finish."
        return f"{pending.get('name', 'The extension')} would be finished."


class Engine:
    def __init__(
        self,
        speaker: Callable[[str], Any],
        *,
        dry_run: bool = False,
        read_only: bool = False,
        audit: Any = None,
        profile: str | None = None,
        desktop: Desktop | None = None,
        session: Session | None = None,
        installer: Any = None,
        a11y: Any = None,
        screen: Screen | None = None,
        effects: EffectLog,
        approvals_log: Path | None = None,
    ) -> None:
        self.speaker = speaker
        # The listen path's effect log (C2-2): state/effects.jsonl from ``voice-os listen``, always given (A10).
        self.effects = effects
        # One gateway for the listen path (RFC-01 Q2, BC-5): every runtime it makes and its dictator ask it, its
        # questions wait in one broker whose trail is ``approvals_log`` (state/approvals.jsonl from ``voice-os
        # listen``), and its Stop goes through it. A registered capability's tier is the browser table's.
        # What the effect guard may do here is the person's setting (config/agent.txt effect_guard; "off" by default).
        from voice_os import authgate
        from voice_os.report import guard_setting

        authgate.limit(guard_setting())
        self.gateway = Gateway(Broker(trail=approvals_log), registry_tier=self._registered_tier, redact=redact,
                               effects=self.effects)
        self.session = session or Session.load()
        from voice_os.policy import persists

        # A read-only or dry-run session keeps its writing targets in memory only (the auth review's Info 5).
        self.session.persist = persists(read_only=read_only, dry_run=dry_run)
        self.desktop = desktop or Desktop()
        self.a11y = a11y if a11y is not None else A11y()
        self.screen = screen
        if self.screen is None and desktop is None:
            self.screen = Screen(self.desktop)
        self.dry_run = dry_run
        self.read_only = read_only
        self.audit = audit
        self.profile = profile
        self._action_runtime: Runtime | None = None
        self.dictator = Dictator(self.desktop, self.a11y, self.screen, self.session, gateway=self.gateway,
                                 read_only=read_only, dry_run=dry_run)
        from voice_os.cancel import CancelToken

        # The dictator's token (the C2 review's L6): a phrase's helpers are tracked by it; "stop" cancels it, and the
        # next phrase gets a fresh one.
        self.dictator.cancel = CancelToken()
        if installer is not None:
            self.installer = installer
        elif dry_run:
            self.installer = DryInstaller(speaker)
        else:
            self.installer = ExtensionInstaller(
                self.desktop,
                self.screen or Screen(self.desktop),
                speaker,
                profile=profile,
            )

    def handle(self, heard: str, follow: bool = False) -> Outcome:
        stripped, woke = strip_wake(heard)
        writing = self.session.mode == "writing"
        if writing:
            candidate = stripped if woke else normalize(heard)
            if not candidate:
                return Outcome(say="Yes?", follow=True)
            command = parse(candidate)
            # Opening an app is a push-to-talk command. While writing, those
            # words stay text, so a sentence does not launch a program.
            if (command.kind in {"dictation", "write_text"} or command.name in _OPENS
                    or (command.kind == "refuse" and command.text in _NEVER_OPENED)):
                # "" once typed; otherwise why nothing was (a terminal, or a line break, which would be Enter).
                return Outcome(say=self.dictator.write(candidate))
        else:
            if not woke and not follow:
                return Outcome(ignore=True)
            if not stripped:
                return Outcome(say="Yes?", follow=True)
            command = parse(stripped)
        return self._dispatch(command)

    def _dispatch(self, command: Command) -> Outcome:
        # "approve submit" is the word for any tier-3 step; a reminder names the word the waiting step needs.
        if command.kind == "dictation" and command.text in {"approve", "approve step", "approve submit"}:
            return Outcome(say=self._actions().approve(command.text))
        if command.kind == "dictation" and command.text in {"reject", "reject step"}:
            return Outcome(say=self._actions().reject())
        if self._action_runtime is not None and self._action_runtime.pending is not None:
            if command.name == "stop":
                # Safety first, records after (GATE-1's order): the step's token, then the gateway's Stop in memory
                # (no question or grant survives it), then its records, each write bounded (authgate.LOCK_WAIT).
                self._action_runtime.pending = None
                self._action_runtime.cancel.cancel()
                self.gateway.stop_now("stopped")
                self.gateway.write_stopped()
                return Outcome(say="Stopped.")
            echo = self._action_runtime.pending_mode == "echo"
            return Outcome(say="Say approve submit or reject." if echo else "Say approve or reject.")
        if command.kind == "empty":
            return Outcome(say="Yes?", follow=True)
        if command.kind == "start_writing":
            return Outcome(say=self.dictator.start())
        if command.kind == "write_text":
            message = ""
            if self.session.mode != "writing":
                message = self.dictator.start(fresh=True)
            return Outcome(say=self.dictator.write(command.text) or message)
        if command.kind == "dictation":
            return Outcome(say="I can write, move between fields and sheets, or download an extension.")
        if command.kind == "refuse":
            return Outcome(say=command.text)
        if command.kind == "control":
            return Outcome(say=self._control(command))
        if command.name in _OPENS:
            return Outcome(say=self._open_app(command))
        if command.kind == "action":
            return Outcome(say=self._action(command))
        return Outcome(say="I did not catch that.")

    def _control(self, command: Command) -> str:
        name = command.name
        if name == "open_app":
            return self._open_app(command)
        if name == "stop":
            from voice_os.cancel import CancelToken

            self.dictator.cancel.cancel()
            self.dictator.cancel = CancelToken()
            return self.dictator.stop()
        if name == "newline":
            return self.dictator.newline()
        if name == "paragraph":
            return self.dictator.paragraph()
        if name == "scratch":
            return self.dictator.scratch()
        if name == "next_field":
            return self.dictator.next_field(1)
        if name == "previous_field":
            return self.dictator.next_field(-1)
        if name == "next_sheet":
            return self.dictator.next_sheet(1)
        if name == "previous_sheet":
            return self.dictator.next_sheet(-1)
        if name == "goto_field" and command.field_number is not None:
            return self.dictator.goto_field(command.field_number)
        if name == "goto_sheet":
            return self.dictator.next_sheet(name=command.sheet)
        if name == "resume":
            return self.dictator.resume(field=command.field_number, sheet=command.sheet)
        return "I did not catch that."

    def _open_app(self, command: Command) -> str:
        from voice_os.audit import AuditLog
        from voice_os.cancel import CancelToken
        from voice_os.runtime import Runtime

        word = "focus" if command.extra.get("mode") == "focus" else "open"
        runtime = Runtime(
            self.desktop,
            CancelToken(),
            audit=self.audit if self.audit is not None else AuditLog(),
            dry_run=self.dry_run,
            read_only=self.read_only,
            gateway=self.gateway,
        )
        if command.name != "open_app":
            return runtime.command(command.text)
        return runtime.command(f"{word} {command.target}")

    def _action(self, command: Command) -> str:
        runtime = self._actions()
        if command.name == "finish_install":
            if runtime.pending is not None:
                return "Say approve submit or reject." if runtime.pending_mode == "echo" else "Say approve or reject."
            return "There is no extension waiting to finish."
        if command.name in {
            "explain_project",
            "search_approved_files",
            "read_document",
            "plan_change",
            "refuse_edit",
        }:
            return runtime.command(command.text)
        if command.name != "download_extension":
            return "I can download a browser extension."
        return runtime.command(f"download extension {command.query}")

    def _registered_tier(self, name: str) -> int | None:
        """A registered capability's base tier in the table of the runtime that asks (the add-on runtime's, else the
        browser table: the registry's and the add-on installer), None for a name it does not have: the gateway's
        registry_tier."""
        from voice_os.installcap import browser_capabilities

        runtime = self._action_runtime
        capability = (runtime.capabilities if runtime is not None else browser_capabilities()).get(name)
        return None if capability is None else int(capability.tier)

    def _actions(self) -> Runtime:
        if self._action_runtime is not None:
            return self._action_runtime
        from voice_os.audit import AuditLog
        from voice_os.cancel import CancelToken
        from voice_os.installcap import browser_capabilities, browser_planner
        from voice_os.runtime import Runtime

        planner = browser_planner(profile=self.profile, chooser=_choose)
        runtime = Runtime(
            self.desktop,
            CancelToken(),
            audit=self.audit if self.audit is not None else AuditLog(),
            dry_run=self.dry_run,
            read_only=self.read_only,
            capabilities=browser_capabilities(),
            planner=planner,
            gateway=self.gateway,
        )
        runtime.installer = self.installer
        runtime.speaker = self.speaker
        runtime.screen = self.screen or Screen(self.desktop)
        runtime.addon_stash = planner.stash
        self._action_runtime = runtime
        return runtime


def _choose(query: str) -> Any:
    return choose(query)

