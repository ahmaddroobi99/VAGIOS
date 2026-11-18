"""Dictation into the field the person was using: Firefox pages, text editors, VS Code, and any program's text box.

Holding the Voice OS button puts its window in front, so the target is the
ordinary window directly under it. Terminals are never a target. Snap Firefox
and VS Code expose no text to accessibility here, so a field is proved by
keyboard: a visible marker is pasted, the characters before the cursor are
selected backwards and copied, and the copy must equal the marker before it is
deleted. Every dictated phrase is checked the same way, and every edit first
proves that the exact text it will change sits before the cursor. Select all,
clear and change the field, submit and send first read the dictated words back
before the cursor (or, with none, one character of text there): a dialog's
button or another field that took the keyboard reads back differently, and
dictation stops with nothing pressed.

Copying uses Ctrl+Insert. It copies in Firefox, GTK editors and VS Code, and,
unlike Ctrl+C, it never interrupts a program in a terminal. Enter is never
pressed: sending is a separate step that waits for "approve submit". That ask says
the words and where they go, and its approval is bound to a digest of the words
(runtime.send_task), so words changed while it waits void it. Enter sends only on
a chat site known by the page's address from the browser add-on, never by its title.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from voice_os import termagents
from voice_os.pagecontrol import page_name
from voice_os.phrases import Phrases, phrase
from voice_os.text import apply_punctuation
from voice_os.writing import WriteResult

MARKER = "[voice-os]"
# The orb's and the details window's title: the assistant's name (2026-11-10). Windows with either title are
# Voice OS's own and every window search skips them; "Voice OS" was the title before the rename.
PANEL_TITLE = "Layla"
OWN_TITLES = frozenset({PANEL_TITLE, "Voice OS"})
CONFIRM_SECONDS = 30.0
_SENTINEL = "⁣voice-os-copy⁣"
# WM_CLASS words seen on this machine: "navigator firefox_firefox", "com.microsoft.vscode".
_TERMINALS = (
    "terminal",
    "xterm",
    "konsole",
    "kitty",
    "alacritty",
    "tilix",
    "terminator",
    "urxvt",
    "rxvt",
    "foot",
    "wezterm",
    "guake",
    "tilda",
    "yakuake",
    "st-256color",
    "sakura",
    "terminology",
)
_EDITORS = {
    "mousepad": "Mousepad",
    "gedit": "Gedit",
    "gnome-text-editor": "Text Editor",
    "org.gnome.texteditor": "Text Editor",
    "xed": "Xed",
    "pluma": "Pluma",
    "kate": "Kate",
    "kwrite": "KWrite",
    "geany": "Geany",
    "featherpad": "FeatherPad",
    "l3afpad": "L3afpad",
    "leafpad": "Leafpad",
}
# Sites where Enter sends the message box, by the page's address (a site or a site under it). The title is the
# page's own text, so it never decides this. Anywhere else, sending is refused.
_SEND_HOSTS = ("chatgpt.com", "chat.openai.com", "claude.ai", "grok.com")
# How much of what was before the cursor the marker reads at the start of dictation: it binds the field (prefix).
_BEFORE = 24
# The key of words_digest, new each run: an approval is asked and given in one run, and a digest kept in the audit
# log cannot be looked up for short words ("yes") without it.
_DIGEST_KEY = secrets.token_bytes(32)
# How much of the words to send the ask says: longer ones by their start and end (the digest covers them all).
_SAID_WORDS = 300
# Why a read-back before the cursor gave no text (FieldDictation._read_before_cursor). With the first, the window kept
# the keyboard and the copy left the clipboard alone: an empty box, or a page too busy to take the keys yet. With the
# others the box was not read at all.
_NOTHING_COPIED = "nothing copied"
_FOCUS_MOVED = "focus moved"
_STOPPED = "stopped"
_UNREADABLE = "unreadable"
# After Enter, why the box could not be checked, as said to the person. Nothing copied, even with the marker pasted.
_UNREAD_AFTER_ENTER = {
    _NOTHING_COPIED: "the page showed me nothing in the box, not even my marker",
    _FOCUS_MOVED: "another window took the keyboard before I could read the box back",
    _STOPPED: "you said stop before I could read the box back",
    _UNREADABLE: "I could not read the box back",
}
# What the message box holds after Enter (FieldDictation._after_enter).
_SENT_BOX = "sent"
_KEPT_BOX = "kept"
_UNREAD_BOX = "unread"
# Unread, after the marker was pasted: it may be in the box.
_MARKED_BOX = "marked"


@dataclass(frozen=True)
class Target:
    wid: int
    title: str
    kind: str
    label: str


def classify(classes: str) -> tuple[str, str]:
    """Kind and spoken name for a window from its WM_CLASS words."""
    words = classes.casefold().split()
    if any(term in word for word in words for term in _TERMINALS):
        return "terminal", "the terminal"
    if any("vscode" in word or "codium" in word or "code-oss" in word or word == "code" for word in words):
        return "code", "VS Code"
    if any("firefox" in word for word in words):
        return "browser", "Firefox"
    # Newer editors use reverse-domain classes, such as "org.xfce.mousepad" here.
    for word in words:
        for name, label in _EDITORS.items():
            if word == name or word.endswith("." + name):
                return "editor", label
    return "other", words[-1] if words else "that window"


# Roles of an object that takes typed text, as GTK and Chromium name them; a password field is never one.
_TEXT_ROLES = frozenset({"entry", "text"})


def code_place(found: tuple[str, str] | None, title: str) -> str:
    """Where the cursor is: "editor", "terminal", "field" (any other text box), "other", or "" when accessibility
    shows nothing.

    Seen on 2026-10-30 with --force-renderer-accessibility: the editor is an
    entry named after the open file; the terminal is "Terminal 1, zsh ...".
    On 2026-11-03 every other box was an entry too: the search view's "Search: Type Search Term …", Claude Code's
    "Message input", and the extensions search box (an editor named "The editor is not accessible at this time …").
    GTK programs name theirs the same way, so the same answer serves them (start).
    """
    if found is None:
        return ""
    role, name = found
    if name.startswith("Terminal ") or role == "terminal":
        return "terminal"
    opened = plain_title(title).split(" - ")[0].strip()
    if role in _TEXT_ROLES and opened and name.strip() == opened:
        return "editor"
    if role in _TEXT_ROLES:
        return "field"
    return "other"


def field_label(name: str) -> str:
    """How a text box is said: "search box", "message box", its own short name, or "text box"."""
    plain = " ".join(name.split())
    if plain.casefold().startswith("search"):
        return "search box"
    if plain.casefold() in {"message input", "message"}:
        return "message box"
    if not plain or plain.startswith("The editor is not accessible") or len(plain) > 40:
        return "text box"
    return plain


def describe(desktop: Any, wid: int) -> Target:
    title = str(desktop.title(wid) or "")
    kind, label = classify(desktop.wm_class(wid))
    return Target(wid, title, kind, label)


def window_in_use(desktop: Any) -> Target | None:
    """The ordinary visible window directly under the Voice OS window, or the top one.

    Minimized windows, windows on another workspace and hidden ones stay in
    the stacking order; they are skipped.
    """
    try:
        order = list(desktop.stacking())
    except Exception:
        return None
    for wid in reversed(order):
        try:
            if str(desktop.title(wid) or "") in OWN_TITLES:
                continue
            if desktop.window_kind(wid) not in {"normal", "dialog", ""}:
                continue
            if not desktop.viewable(wid):
                continue
            return describe(desktop, wid)
        except Exception:
            continue
    return None


def plain_title(title: str) -> str:
    """A window title without the unsaved-change and notification marks that come and go."""
    text = re.sub(r"^\(\d+\)\s+", "", title.strip())
    return re.sub(r"^[●•*]\s*", "", text).strip()


def _flat(text: str) -> str:
    return " ".join(text.replace("\xa0", " ").split())


def lands(copied: str, text: str) -> bool:
    """True when the text before the cursor ends with what was written."""
    if not text.strip():
        return copied.replace("\r\n", "\n").endswith("\n")
    return _flat(copied).endswith(_flat(text))


def words_digest(text: str) -> str:
    """What a send or submit approval is bound to: a keyed digest of the exact words, never the words themselves."""
    return hmac.new(_DIGEST_KEY, text.encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def last_sentence(written: str) -> str:
    """The final sentence, with the space in front of it, so deleting it leaves no gap."""
    found = list(re.finditer(r"[.!?]+(?=\s)", written.rstrip()))
    if not found:
        return written
    return written[found[-1].end():]


class FieldDictation:
    """One dictation session in one window. Nothing is typed until the field is proved."""

    def __init__(
        self,
        desktop: Any,
        *,
        gateway: Any,
        dry_run: bool = False,
        read_only: bool = False,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        cancel: Any = None,
        code_focus: Callable[[int], tuple[str, str] | None] | None = None,
        terminal_text: Callable[[int], str | None] | None = None,
        page_address: Callable[[int], str | None] | None = None,
        proc: Path = Path("/proc"),
    ) -> None:
        self.desktop = desktop
        # The actor's gateway (RFC-01 A7, T4): one decision per phrase, ("field", "dictate_text") at tier 1.
        self.gateway = gateway
        self.phrases = Phrases(gateway, "field", self)
        # The focused accessible object of a process, when VS Code exposes one.
        self.code_focus = code_focus
        # A terminal window's screen text (voice_os.screen.Screen.terminal_text), and where processes are read.
        self.terminal_text = terminal_text
        # The address of a Firefox window's page as the browser add-on reports it (bridge.BridgeScreen.page_address).
        self.page_address = page_address
        self.proc = proc
        # The coding agent ("claude", "codex") whose box in a terminal takes this dictation (voice_os.termagents).
        self.terminal = ""
        self.dry_run = dry_run
        self.read_only = read_only
        self.clock = clock
        self.sleep = sleep
        self.cancel = cancel
        self.drafting = False
        self.paused = False
        self.target: Target | None = None
        self.last_target: Target | None = None
        # Each dictated phrase, in order. The first may have replaced a selection.
        self.pieces: list[str] = []
        self.replaced_selection = False
        # The character just before where dictation began, read with the marker: "" at the start.
        self.lead = ""
        self.waiting: Target | None = None
        self.waiting_until = 0.0
        # A coding agent's message box in VS Code (voice_os.agents) rather than a file: its name, or "".
        self.agent = ""
        self.waiting_agent = ""
        # The edges of a terminal agent's box on its screen, read with the marker (termagents.Frame).
        self.edges: termagents.Frame | None = None
        # What was before the cursor when dictation began here, read with the marker (up to _BEFORE characters;
        # ``whole`` when that reached the field's start), or None when no longer known (after the app's undo). The
        # field is bound by it: it must read back, with the dictated words after it, before a whole-field key or Enter.
        self.prefix: str | None = None
        self.whole = False

    @property
    def written(self) -> str:
        return "".join(self.pieces)

    @property
    def awaiting_confirmation(self) -> bool:
        return self.waiting is not None and self.clock() <= self.waiting_until

    def abandon(self) -> None:
        self.drafting = False
        self.paused = False
        self.target = None
        self.pieces = []
        self.replaced_selection = False
        self.lead = ""
        self.waiting = None
        self.agent = ""
        self.waiting_agent = ""
        self.terminal = ""
        self.edges = None
        self.prefix = None
        self.whole = False

    @phrase("dictate_text")
    def start_agent(self, target: Target | None, agent: str, *, vouched: bool) -> WriteResult:
        """Dictation into a coding agent's message box in VS Code, just opened by the agent's own entry point.

        ``vouched``: the window title shows the agent's tab, so its box has the cursor. Otherwise (a side panel)
        the person is asked first, as for the editor. Either way the marker read-back proves a text field
        before anything is typed.
        """
        self.abandon()
        if target is None or target.kind != "code":
            return self._result(f"VS Code is not in front, so I cannot write to {agent}.", False, "not VS Code",
                                "start_dictation")
        if self.read_only:
            return self._result("Read only mode will not type.", False, "read only", "start_dictation")
        if self.dry_run:
            return self._result(f"I would write to {agent}.", False, "dry run", "start_dictation")
        if not vouched:
            self.waiting = target
            self.waiting_until = self.clock() + CONFIRM_SECONDS
            self.waiting_agent = agent
            return WriteResult(
                f"Is the cursor in {agent}'s message box? Say yes or no.", False,
                f"waiting for yes: {agent}", "start_dictation", goal=f"Start dictation in {agent}.",
                outcome=f"Asked to confirm {agent}'s message box.",
            )
        return self._open_agent(target, agent)

    def _open_agent(self, target: Target, agent: str) -> WriteResult:
        opened = self._open(target)
        if opened.verified:
            self.agent = agent
            return WriteResult(
                f"Dictating to {agent}. Say your request. I will not press Enter; say send it when it is ready.",
                True, opened.evidence, "start_dictation", goal=f"Start dictation in {agent}.",
                outcome=f"Message box of {agent} proved by read-back.",
            )
        return opened

    def stop(self) -> WriteResult:
        label = self.target.label if self.target else "the field"
        self.abandon()
        return WriteResult("Dictation stopped.", True, f"stopped in {label}", "stop_dictation", goal="Stop dictation.")

    def pause(self) -> str:
        if not self.drafting:
            return "Dictation is not on."
        self.paused = True
        return "Dictation paused."

    def resume(self) -> WriteResult:
        if self.drafting and self.paused:
            self.paused = False
            return WriteResult("Dictation resumed.", True, "unpaused", "resume_dictation", log=False)
        if self.drafting:
            return WriteResult("Dictation is already on.", True, "already on", "resume_dictation", log=False)
        target = self.last_target
        if target is None:
            return WriteResult("Say start dictation first.", False, "no earlier field", "resume_dictation", log=False)
        now = window_in_use(self.desktop)
        if now is None or now.wid != target.wid:
            return WriteResult(
                f"{target.label} is not the window you were using. Say start dictation there.",
                False,
                "focus changed",
                "resume_dictation",
            )
        return self.start(now)

    @phrase("dictate_text")
    def start(self, target: Target | None) -> WriteResult:
        self.abandon()
        if target is None:
            return self._result("I cannot see a window to write in.", False, "no window", "start_dictation")
        if target.kind == "terminal":
            return self._start_terminal(target)
        if target.kind == "other":
            # Any other program: only a text box its accessibility shows with the keyboard, proved as every field is.
            place, name = self._code_place(target)
            if place not in {"field", "editor"}:
                return self._result(
                    f"I can dictate into Firefox, text editors and VS Code, not {target.label}, unless the cursor is "
                    "in a text box I can see. Click in one, then say start dictation.",
                    False,
                    f"not an allowed app: {target.label}; accessibility: {place or 'nothing'}",
                    "start_dictation",
                )
            if self.read_only:
                return self._result("Read only mode will not type.", False, "read only", "start_dictation")
            if self.dry_run:
                return self._result(f"I would write in {target.label}.", False, "dry run", "start_dictation")
            return self._open(replace(target, label=f"{target.label}'s {field_label(name)}"))
        if self.read_only:
            return self._result("Read only mode will not type.", False, "read only", "start_dictation")
        if self.dry_run:
            return self._result(f"I would write in {target.label}.", False, "dry run", "start_dictation")
        if target.kind == "code":
            place, name = self._code_place(target)
            if place == "editor":
                return self._open(target)
            if place == "terminal":
                return self._result(
                    "The cursor is in the VS Code terminal. I will not dictate into a terminal.",
                    False, "accessibility: terminal focused", "start_dictation",
                )
            if place == "field":
                # The search view, the extensions search box, an agent's message box: a text box, proved by the marker.
                return self._open(replace(target, label=f"VS Code's {field_label(name)}"))
            if place == "other":
                return self._result(
                    f"The cursor is in VS Code's {name or 'other panel'}, not the file. Click in the file, then say start dictation.",
                    False, f"accessibility: {name}", "start_dictation",
                )
            # VS Code shows nothing to accessibility unless started with --force-renderer-accessibility,
            # so the person vouches for the cursor.
            self.waiting = target
            self.waiting_until = self.clock() + CONFIRM_SECONDS
            return WriteResult(
                "Is your cursor inside the file editor, or a coding agent's message box, in VS Code? Say yes or no.",
                False,
                f"waiting for yes: {plain_title(target.title)}",
                "start_dictation",
                goal="Start dictation in VS Code.",
                outcome="Asked to confirm the editor.",
            )
        return self._open(target)

    # --- a coding agent in a terminal (voice_os.termagents) ---

    def _terminal_agent(self, target: Target) -> tuple[str, str]:
        """The agent whose message box this terminal shows now, or "" and why not."""
        try:
            xfce = "xfce4-terminal" in str(self.desktop.wm_class(target.wid))
            pid = int(self.desktop.pid(target.wid))
        except Exception:
            return "", "I cannot check that terminal, so I type nothing."
        if not xfce:
            return "", "I will not dictate into a terminal. Only Xfce Terminal running Claude Code or Codex takes words."
        agents = termagents.foreground_agents(pid, self.proc)
        if not agents:
            return "", ("I will not dictate into a terminal. Start Claude Code or Codex in it first; then its message "
                        "box takes dictation.")
        if len(agents) > 1:
            return "", "Several agents run in that terminal's tabs, so I cannot tell which box you see. I type nothing."
        agent = next(iter(agents))
        screen = self.terminal_text(target.wid) if self.terminal_text is not None else None
        if screen is None:
            return "", "I cannot read the terminal's screen, so I type nothing."
        seen = termagents.state(screen, agent)
        if seen != termagents.PROMPT:
            return "", termagents.said(seen, agent)
        return agent, ""

    def _terminal_paste(self, text: str) -> bool:
        """Paste with Xfce Terminal's own key (Ctrl+Shift+V: one bracketed paste); the clipboard is put back."""
        self.phrases.acting()
        if not self._still():
            return False
        try:
            previous = self.desktop.clipboard_text()
        except Exception:
            return False
        try:
            self.desktop.set_clipboard_text(text)
            self.sleep(0.05)
            if not self._still():
                return False
            self.desktop.key("ctrl+shift+v")
            self.sleep(0.4)
            return True
        except Exception:
            return False
        finally:
            try:
                self.desktop.set_clipboard_text(previous)
            except Exception:
                pass

    def _terminal_screen(self) -> str | None:
        target = self.target
        if target is None or self.terminal_text is None:
            return None
        try:
            return self.terminal_text(target.wid)
        except Exception:
            return None

    def _start_terminal(self, target: Target) -> WriteResult:
        agent, problem = self._terminal_agent(target)
        if problem:
            return self._result(problem, False, "terminal refused", "start_dictation")
        label = termagents.AGENTS[agent]
        if self.read_only:
            return self._result("Read only mode will not type.", False, "read only", "start_dictation")
        if self.dry_run:
            return self._result(f"I would write to {label}.", False, "dry run", "start_dictation")
        if not self._focus(target.wid):
            return self._result("The terminal did not take focus.", False, "focus refused", "start_dictation")
        self.target = target
        # The marker must show in the box, and go again with BackSpace, before any word of yours is typed.
        if not self._terminal_paste(MARKER):
            self.target = None
            return self._result(f"I could not paste into {label}.", False, "paste failed", "start_dictation")
        shown = self._terminal_screen()
        # The box must hold the marker and nothing else: words already in it would go with the message. Its edges,
        # the lines above and below it, are kept: the whole box is read between them from now on.
        edges = termagents.frame(shown, agent, MARKER) if shown is not None else None
        if edges is None:
            self.target = None
            return self._result(f"The marker {MARKER} did not show alone in {label}'s box, so dictation is off. "
                                "Delete it, and anything else in the box, then say start dictation.", False,
                                "marker not alone in the box", "start_dictation")
        for _ in MARKER:
            self._key("BackSpace")
        self.sleep(0.2)
        after = self._terminal_screen()
        left = termagents.box(after, agent, edges) if after is not None else None
        if left is None or termagents.squeezed(MARKER) in left:
            self.target = None
            return self._result(f"I could not take the marker back out of {label}'s box. Check it.", False,
                                "marker still on the screen", "start_dictation")
        self.lead = ""
        self.last_target = target
        self.drafting = True
        self.terminal = agent
        self.edges = edges
        self.agent = label
        return WriteResult(
            f"Dictating to {label} in the terminal. Say your request. I will not press Enter; say send it when it "
            "is ready.", True, "marker shown in the agent's box and removed", "start_dictation",
            goal=f"Start dictation in {label}.", outcome=f"{label}'s box proved on the terminal screen.",
        )

    def _insert_terminal(self, text: str) -> WriteResult:
        label = self.agent or "the agent"
        refusal = "" if self.written.strip() else termagents.refused_words(text)
        if refusal:
            return self._result(refusal, False, "command-like start refused", "insert_text")
        if not self._terminal_paste(text):
            return self._result(f"That did not land in {label}.", False, "paste failed", "insert_text")
        shown = self._terminal_screen()
        if shown is None or self.edges is None or not termagents.holds(shown, self.terminal, self.edges,
                                                                        self.written + text):
            return self._result(f"What {label}'s box shows is not what I wrote. Check it before going on.", False,
                                "not shown on the terminal screen", "insert_text")
        self.pieces.append(text)
        return WriteResult("Wrote that.", True, "shown in the agent's box on the terminal screen", "insert_text",
                           chars=len(text), goal=f"Write to {label}.")

    def _send_terminal(self) -> WriteResult:
        label = self.agent or "the agent"
        problem = self._check_target()
        if problem is not None:
            return problem
        before = self._terminal_screen()
        # The whole box must be my words: a hand edit, or a paste marker that hides what it holds, is not.
        if before is None or self.edges is None or not termagents.holds(before, self.terminal, self.edges,
                                                                          self.written):
            return self._result(f"{label}'s box does not show exactly my words, so I did not press Enter.", False,
                                "box differs from the words", "send_message")
        if not self._key("Return"):
            return self._result("The terminal did not take the key.", False, "focus refused", "send_message")
        read = False
        for _ in range(10):
            self.sleep(0.3)
            after = self._terminal_screen()
            read = read or after is not None
            if after is not None and after != before:
                working = termagents.state(after, self.terminal) == termagents.BUSY
                self.abandon()
                return WriteResult("Sent.", True, "the screen changed after Enter" + (" and the agent is working"
                                                                                       if working else ""),
                                   "send_message", tier=3, goal="Send the message.")
        # An agent that has not taken the key yet may still send the words later.
        why = "the screen did not change" if read else "I could not read the terminal back"
        return self._unconfirmed(
            f"I pressed Enter once, but {why}, so I cannot confirm {label} got the message. Check the terminal "
            "before sending again. Dictation is off.",
            "screen unchanged after Enter" if read else "no read-back after Enter",
        )

    def _terminal_only(self, capability: str) -> WriteResult | None:
        if not self.terminal:
            return None
        return self._result("In an agent's box in the terminal I only add words and send them. To change them, say "
                            "stop dictation and edit them yourself.", False, "terminal: edit refused", capability)

    @phrase("dictate_text")
    def confirm(self, yes: bool) -> WriteResult:
        target = self.waiting
        live = self.awaiting_confirmation
        agent, self.waiting_agent = self.waiting_agent, ""
        self.waiting = None
        if target is None or not live:
            return self._result("That question expired. Say start dictation again.", False, "expired", "start_dictation")
        if not yes:
            if agent:
                return self._result(f"Click in {agent}'s message box, then say start dictation.", False,
                                    "not confirmed", "start_dictation")
            return self._result(
                "Click inside the file in VS Code, then say start dictation.", False, "not confirmed", "start_dictation"
            )
        if agent:
            return self._open_agent(target, agent)
        return self._open(target)

    def _open(self, target: Target) -> WriteResult:
        if not self._focus(target.wid):
            return self._result(f"{target.label} did not take focus.", False, "focus refused", "start_dictation")
        if not self._paste(MARKER):
            return self._result(f"I could not paste into {target.label}.", False, "paste failed", "start_dictation")
        # More than the marker: what was already there decides the first space and capital, and binds the field.
        copied = self._before_cursor(len(MARKER) + _BEFORE)
        if copied is None:
            # Nothing was selected, so there is no text cursor. No further key is pressed.
            return self._result(
                f"I could not find a text cursor in {target.label}. Click the text field, then say start dictation.",
                False,
                "marker not found before the cursor",
                "start_dictation",
            )
        lead = copied[: -len(MARKER)] if copied.endswith(MARKER) else None
        if lead is None or len(lead) > _BEFORE:
            self._key("Right")
            hint = " If a terminal got the marker [voice-os], clear that line." if target.kind == "code" else ""
            return self._result(
                f"That did not behave like a text field, so dictation is off.{hint}",
                False,
                "marker read back differently",
                "start_dictation",
            )
        if lead:
            # The selection holds that character too; only the marker is removed.
            self._key("Right")
            for _ in MARKER:
                self._key("BackSpace")
        else:
            self._key("BackSpace")
        self.lead = lead[-1:]
        self.prefix = lead
        # Fewer characters than asked for: the selection reached the field's start.
        self.whole = len(lead) < _BEFORE
        self.target = target
        self.last_target = target
        self.drafting = True
        return WriteResult(
            f"Dictation on in {target.label}. I check every phrase and never press Enter.",
            True,
            "marker pasted, read back before the cursor and removed",
            "start_dictation",
            goal=f"Start dictation in {target.label}.",
        )

    @phrase("dictate_text")
    def insert(self, spoken: str, *, literal: bool = False) -> WriteResult:
        if not self.drafting or self.target is None:
            return self._result("Dictation is not on.", False, "not drafting", "insert_text", log=False)
        if self.paused:
            return self._result("Dictation is paused.", False, "paused", "insert_text", log=False)
        text = spoken if literal else self._shape(spoken)
        if not text.strip(" \t") and "\n" not in text:
            return self._result("I did not catch that.", False, "empty", "insert_text", log=False)
        problem = self._check_target()
        if problem is not None:
            return problem
        if self.terminal:
            return self._insert_terminal(text)
        label = self.target.label
        if not self._paste(text):
            return self._result(f"That did not land in {label}.", False, "paste failed", "insert_text")
        copied = self._before_cursor(len(text) + 2)
        if copied is None:
            return self._result(
                f"I could not read {label} back. Check the field before going on.", False, "no read-back", "insert_text"
            )
        self._key("Right")
        if not lands(copied, text):
            return self._result(
                f"What is before the cursor in {label} is not what I wrote. Check the field.",
                False,
                "read-back differed",
                "insert_text",
            )
        self.pieces.append(text)
        return WriteResult("Wrote that.", True, "read back before the cursor", "insert_text", chars=len(text), goal=f"Write in {label}.")

    @phrase("dictate_text")
    def delete_last_sentence(self) -> WriteResult:
        refused = self._terminal_only("delete_text")
        if refused is not None:
            return refused
        if not self.written.strip():
            return self._result("There is nothing of mine to delete.", False, "nothing written", "delete_text", log=False)
        return self._remove(last_sentence(self.written), "Deleted the last sentence.", "Delete the last sentence.")

    @phrase("dictate_text")
    def undo(self) -> WriteResult:
        refused = self._terminal_only("undo_text")
        if refused is not None:
            return refused
        if self.replaced_selection and len(self.pieces) == 1:
            # That phrase replaced a selection; only the app's own undo brings the old text back.
            return self._app_undo()
        if self.pieces:
            return self._remove(self.pieces[-1], "Removed the last phrase.", "Undo the last phrase.")
        if self.replaced_selection:
            # Its own select-all or clear was the last thing it did there: the app's undo brings that text back.
            return self._app_undo()
        # I-3: nothing of its own is left; the app's own undo (Ctrl+Z) is tier 2 asked for as keys ("undo", "press
        # control z"), so it is not pressed unasked here.
        return self._result("There is nothing of mine to undo here. Say stop dictation, then undo; I will ask first.",
                            False, "nothing of mine", "undo_text", log=False)

    @phrase("dictate_text")
    def replace_last_word(self, word: str) -> WriteResult:
        refused = self._terminal_only("replace_text")
        if refused is not None:
            return refused
        new = " ".join(word.split())
        if not new:
            return self._result("Say replace the last word with, then the word.", False, "no word", "replace_text", log=False)
        written = self.written
        found = re.search(r"(\S+?)([.,!?;:]*)$", written.rstrip())
        if found is None:
            return self._result("There is no word of mine to replace.", False, "nothing written", "replace_text", log=False)
        old, punctuation = found.group(1), found.group(2)
        if old[:1].isupper():
            new = new[:1].upper() + new[1:]
        # Any line breaks after the word stay where they are.
        after = written[len(written.rstrip()):]
        tail = written[found.start(1):]
        problem = self._check_target()
        if problem is not None:
            return problem
        copied = self._before_cursor(len(tail))
        if copied is None or _flat(copied) != _flat(tail):
            if copied is not None:
                self._key("Right")
            return self._result(
                "The text before the cursor changed, so I did not replace it.", False, "read-back differed", "replace_text"
            )
        replacement = new + punctuation + after
        if not self._paste(replacement):
            return self._result("The replacement did not land.", False, "paste failed", "replace_text")
        check = self._before_cursor(len(replacement))
        if check is not None:
            self._key("Right")
        if check is None or _flat(check) != _flat(replacement):
            return self._result("I could not confirm the replacement. Check the field.", False, "read-back differed", "replace_text")
        self.pieces = [written[: found.start(1)] + replacement]
        self.replaced_selection = False
        return WriteResult(f"Replaced {old} with {new}.", True, "old word read back, new word read back", "replace_text", goal="Replace the last word.")

    @phrase("dictate_text")
    def select_all(self) -> WriteResult:
        refused = self._terminal_only("select_all")
        if refused is not None:
            return refused
        problem = self._check_target() or self._unproved("select everything in it", "select_text")
        if problem is not None:
            return problem
        if not self._key("ctrl+a"):
            return self._result("The field did not take the keys.", False, "focus refused", "select_text")
        self.pieces = []
        self.replaced_selection = True
        self.lead = ""
        # The next phrase replaces the whole field, so nothing will be before it.
        self.prefix, self.whole = "", True
        return WriteResult(
            "Selected everything in the field. What you say next replaces it; say undo to bring it back.",
            True,
            "ctrl+a in the field",
            "select_text",
            goal="Select everything in the field.",
        )

    def _form_problem(self, capability: str) -> WriteResult | None:
        target = self.target
        if target is not None and target.kind != "browser":
            # Ctrl+A there selects the whole file, not one field.
            return self._result("Field commands work in Firefox page fields.", False, "not a page", capability, log=False)
        return self._check_target()

    def read_field(self) -> WriteResult:
        """The whole field read back. Its text is spoken; the log keeps only its length."""
        refused = self._terminal_only("read_field")
        if refused is not None:
            return refused
        problem = self._form_problem("read_field")
        if problem is not None:
            return problem
        value = self._field_value()
        if value is None:
            return self._result("I could not read the field.", False, "copy failed", "read_field")
        shown = " ".join(value.split())
        said = f"The field says: {shown[:600]}" if shown else "The field is empty."
        return WriteResult(
            said, True, "whole field copied with ctrl+a and ctrl+Insert", "read_field",
            goal="Read the field.", outcome=f"Read {len(value)} characters from the field.",
        )

    @phrase("dictate_text")
    def clear_field(self) -> WriteResult:
        refused = self._terminal_only("clear_field")
        if refused is not None:
            return refused
        problem = self._form_problem("clear_field") or self._unproved("clear it", "clear_field")
        if problem is not None:
            return problem
        if not self._key("ctrl+a") or not self._key("BackSpace"):
            return self._result("The field did not take the keys.", False, "focus refused", "clear_field")
        self.pieces = []
        self.lead = ""
        self.prefix, self.whole = "", True
        # Only the page's own undo brings the old text back.
        self.replaced_selection = True
        if self._field_value() != "":
            return self._result("The field did not clear. Check it, or say undo.", False, "text left after clearing", "clear_field")
        return WriteResult("Cleared the field. Say undo to bring it back.", True, "field read back empty", "clear_field", goal="Clear the field.")

    @phrase("dictate_text")
    def replace_field(self, spoken: str) -> WriteResult:
        refused = self._terminal_only("replace_field")
        if refused is not None:
            return refused
        problem = self._form_problem("replace_field")
        if problem is not None:
            return problem
        if self.prefix == "" and self.whole and not self.written:
            # The field was empty when dictation began here and nothing is written yet: there is nothing to select.
            # It must still read empty (text before the cursor is another field's); the words are then written and
            # read back as any phrase.
            if self._before_cursor(1) is not None:
                self._key("Right")
                target = self.target
                self.abandon()
                self.last_target = target
                return self._result("The field I began in was empty, and the cursor is now after text, so I changed "
                                    "nothing. Dictation stopped. Click in the field, then say start dictation.", False,
                                    "field not proved before the key", "replace_field")
        else:
            selected = self.select_all()
            if not selected.verified:
                return selected
        written = self.insert(spoken)
        if not written.verified:
            return written
        value = self._field_value()
        if value != self.written:
            return self._result("I could not confirm the whole field. Check it, or say undo.", False, "field read back differed", "replace_field")
        return WriteResult(
            f"The field now says: {' '.join(value.split())[:200]}", True, "whole field read back", "replace_field",
            chars=len(value), goal="Change the field.", outcome=f"Replaced the field with {len(value)} characters.",
        )

    def can_submit(self) -> str:
        """Empty when Enter may be pressed after "approve submit"; otherwise why not."""
        target = self.target
        if not self.drafting or target is None:
            return "Dictation is not on."
        if target.kind != "browser":
            return "I only submit forms on Firefox pages."
        return ""

    def submit(self, asked: str) -> WriteResult:
        """Press Enter once in the proven field. Only the approved task calls this, with the digest of the words the
        field held when approval was asked (``asked``)."""
        refused = self._terminal_only("submit_form")
        if refused is not None:
            return refused
        refusal = self.can_submit() or self.changed(asked)
        if refusal or self.target is None:
            return self._result(refusal or "Dictation is not on.", False, "submit refused", "submit_form")
        problem = self._check_target() or self._unproved("press Enter", "submit_form")
        if problem is not None:
            return problem
        wid = self.target.wid
        before = self.desktop.title(wid)
        if not self._key("Return"):
            return self._result("The page did not take the key.", False, "focus refused", "submit_form")
        for _ in range(30):
            title = self.desktop.title(wid)
            if title != before:
                self.abandon()
                return WriteResult(
                    f"Submitted. The page is now {page_name(title)}.", True, "page title changed after Enter",
                    "submit_form", tier=3, goal="Submit the form.",
                )
            self.sleep(0.2)
        # Same page. In a box that takes several lines, Enter only added a line.
        tail = self._before_cursor(1)
        if tail == "\n":
            self._key("BackSpace")
            return self._result(
                "This box takes several lines, so Enter added a line instead of submitting. I removed it. Use the page's own button.",
                False, "line break added", "submit_form",
            )
        if tail is not None:
            self._key("Right")
        return self._result(
            "I pressed Enter once. The page did not change, so I cannot confirm the form was sent. Check the page.",
            False, "title unchanged", "submit_form",
        )

    @phrase("dictate_text")
    def next_field(self, forward: bool = True) -> WriteResult:
        """Tab to the next field on a page, then prove the cursor is in text again."""
        refused = self._terminal_only("next_field")
        if refused is not None:
            return refused
        target = self.target
        if target is None or target.kind != "browser":
            return self._result("Moving between fields works on Firefox pages.", False, "not a page", "next_field", log=False)
        problem = self._check_target()
        if problem is not None:
            return problem
        self._key("Tab" if forward else "shift+Tab")
        # Tab selects the text of a filled input; the marker would replace it. Go to its end.
        self._key("ctrl+End")
        self.pieces = []
        self.replaced_selection = False
        opened = self._open(target)
        if not opened.verified:
            self.abandon()
            self.last_target = target
            return self._result("The next stop is not a text field. Dictation is off.", False, opened.evidence, "next_field")
        return WriteResult("Next field. Dictation is on.", True, opened.evidence, "next_field", goal="Move to the next field.")

    def can_send(self) -> str:
        """Empty when Enter may be pressed after approval; otherwise why not."""
        target = self.target
        if not self.drafting or target is None:
            return "Dictation is not on."
        if self.terminal:
            return "" if self.written.strip() else "There is nothing of mine to send."
        agent_box = target.kind == "code" and bool(self.agent)
        if not agent_box and target.kind != "browser":
            return ("I only send in ChatGPT, Claude or Grok, or to a coding agent in VS Code, where Enter sends. "
                    "Use the page's own button.")
        if not agent_box and not self.chat_site():
            return ("I only send in ChatGPT, Claude or Grok, or to a coding agent in VS Code, where Enter sends, and "
                    "I know a page by the address the browser add-on reports, not by its title. This page is not "
                    "one of them, or the add-on did not report it. Use the page's own button.")
        if not self.written.strip():
            return "There is nothing of mine to send."
        return ""

    def chat_site(self) -> str:
        """The chat site of the page being dictated into, by the address the browser add-on reports for its window;
        "" when it is not one of _SEND_HOSTS or no address is known. The title never counts: it is the page's text."""
        target = self.target
        if target is None or target.kind != "browser" or self.page_address is None:
            return ""
        try:
            address = self.page_address(target.wid)
        except Exception:
            return ""
        try:
            parts = urlsplit(address) if address else None
            host = (parts.hostname or "") if parts is not None and parts.scheme == "https" else ""
        except ValueError:
            return ""
        host = host.removeprefix("www.")
        return host if any(host == site or host.endswith("." + site) for site in _SEND_HOSTS) else ""

    def changed(self, asked: str) -> str:
        """"" when the words now are the ones approval was asked for (``asked``: their words_digest); else why not."""
        if asked == words_digest(self.written):
            return ""
        return "The words changed after I asked, so I did not press Enter. Say send it again to check them."

    def send_preview(self) -> str:
        """What the ask for "approve submit" says first: the words, and the box they go to."""
        target = self.target
        if self.terminal:
            where = f"{self.agent} in the terminal"
        elif target is not None and target.kind == "code":
            where = f"{self.agent} in VS Code"
        else:
            where = f"{self.chat_site() or 'the page'} in Firefox"
        return f"I will send {_quoted(self.written)} to {where}."

    def submit_preview(self) -> str:
        label = self.target.label if self.target else "the page"
        if not self.written.strip():
            return f"I will press Enter once in the field the cursor is in, in {label}."
        return f"The field in {label} ends with {_quoted(self.written)}; I will press Enter there once."

    def send(self, asked: str) -> WriteResult:
        """Press Enter once, then read the box back. Only the approved task calls this, with the digest of the words
        approval was asked for (``asked``): other words now are refused before any key.

        "Sent." needs the box read back without the words (REQ-P7-002). The words still there are a failure, and
        dictation stays on. A box that could not be read is unconfirmed: the message may have gone, so that is said and
        recorded unverified, and dictation ends, so these words never get a second Enter.
        """
        refusal = self.can_send() or self.changed(asked)
        if refusal:
            return self._result(refusal, False, "send refused", "send_message")
        if self.terminal:
            return self._send_terminal()
        problem = self._check_target() or self._unproved("press Enter", "send_message")
        if problem is not None:
            return problem
        written = self.written
        if not self._key("Return"):
            return self._result("The page did not take the key.", False, "focus refused", "send_message")
        self.sleep(0.6)
        held, detail = self._after_enter(written)
        if held == _KEPT_BOX:
            return self._result("That did not send. The words are still in the box.", False,
                                "text still before the cursor", "send_message")
        if held != _SENT_BOX:
            left = f" If {MARKER} shows in the box, delete it." if held == _MARKED_BOX else ""
            return self._unconfirmed(
                f"I pressed Enter once, but {detail}, so I cannot confirm the message was sent. Check it before "
                f"sending again.{left} Dictation is off.", "no read-back after Enter",
            )
        self.abandon()
        return WriteResult("Sent.", True, detail, "send_message", tier=3, goal="Send the message.")

    def _after_enter(self, written: str) -> tuple[str, str]:
        """What the message box holds after Enter: _SENT_BOX and the evidence, _KEPT_BOX when the words are still
        before the cursor, or _UNREAD_BOX (_MARKED_BOX when the marker may be left in it) and why it was not read.

        Nothing copied is how an empty box reads, and how a page too busy to take the keys yet reads too; keys and the
        clipboard cannot tell those apart, so nothing copied alone is never "Sent.". The marker tells them apart:
        pasted at the cursor, it reads back alone only from a box with nothing else in it, and is then removed.
        """
        copied, why = self._read_before_cursor(len(written) + 2)
        if copied is not None:
            self._key("Right")
            if lands(copied, written):
                return _KEPT_BOX, ""
            return _SENT_BOX, "the box no longer ends with the dictated text"
        if why != _NOTHING_COPIED:
            return _UNREAD_BOX, _UNREAD_AFTER_ENTER[why]
        # Right first: a selection that a busy page makes late is then not pasted over.
        self._key("Right")
        if not self._paste(MARKER):
            return _MARKED_BOX, _UNREAD_AFTER_ENTER[self._lost_focus() or _UNREADABLE]
        copied, why = self._read_before_cursor(len(written) + len(MARKER) + 2)
        if copied is None:
            return _MARKED_BOX, _UNREAD_AFTER_ENTER[why]
        rest = copied[: -len(MARKER)] if copied.endswith(MARKER) else None
        if rest is None:
            self._key("Right")
            return _MARKED_BOX, "the box did not read back as I expected"
        if rest:
            # The selection holds what was before the marker too; only the marker is removed.
            self._key("Right")
            removed = all(self._key("BackSpace") for _ in MARKER)
        else:
            removed = self._key("BackSpace")
        if not removed:
            return _MARKED_BOX, "I could not take my marker back out of the box"
        if not rest.strip():
            return _SENT_BOX, "the box read back empty after Enter: the marker alone, then removed"
        if lands(rest, written):
            return _KEPT_BOX, ""
        return _UNREAD_BOX, "the box now holds words I did not write"

    def _unconfirmed(self, said: str, evidence: str) -> WriteResult:
        """Enter was pressed and what it did was not seen. Dictation ends, so these words never get a second Enter;
        contracts class the evidence UNKNOWN, which is never retried."""
        self.abandon()
        return WriteResult(said, False, evidence, "send_message", tier=3, goal="Send the message.")

    def _remove(self, tail: str, said: str, goal: str) -> WriteResult:
        problem = self._check_target()
        if problem is not None:
            return problem
        copied = self._before_cursor(len(tail))
        if copied is None or _flat(copied) != _flat(tail):
            if copied is not None:
                self._key("Right")
            return self._result(
                "The text before the cursor changed, so I did not delete it.", False, "read-back differed", "delete_text"
            )
        if not self._key("BackSpace"):
            return self._result("The field did not take the keys.", False, "focus refused", "delete_text")
        if self.pieces and tail == self.pieces[-1]:
            self.pieces.pop()
        else:
            kept = self.written[: len(self.written) - len(tail)]
            self.pieces = [kept] if kept else []
            self.replaced_selection = False
        return WriteResult(said, True, "exact text read back, then deleted", "delete_text", goal=goal)

    def _app_undo(self) -> WriteResult:
        problem = self._check_target()
        if problem is not None:
            return problem
        if not self._key("ctrl+z"):
            return self._result("The field did not take the keys.", False, "focus refused", "undo_text")
        # What the field holds now is the app's doing, so it no longer binds the field.
        self.prefix = None
        self.pieces = []
        self.replaced_selection = False
        label = self.target.label if self.target else "the app"
        return WriteResult(
            f"Asked {label} to undo. Check the field.", False, "app undo cannot be read back", "undo_text", goal="Undo the last change."
        )

    def _check_target(self) -> WriteResult | None:
        """Stop when the person moved to another window, page or file."""
        target = self.target
        if target is None:
            return self._result("Dictation is not on.", False, "not drafting", "insert_text", log=False)
        now = window_in_use(self.desktop)
        if now is None or now.wid != target.wid:
            where = now.label if now is not None else "another window"
            self.abandon()
            self.last_target = target
            return self._result(
                f"Focus moved to {where}. Dictation stopped. Say start dictation to write there.",
                False,
                "focus changed",
                "insert_text",
            )
        if target.kind in {"browser", "code"} and plain_title(now.title) != plain_title(target.title):
            self.abandon()
            self.last_target = now
            return self._result(
                f"The page or file changed in {target.label}. Dictation stopped. Say start dictation to go on.",
                False,
                "title changed",
                "insert_text",
            )
        if not self._focus(target.wid):
            return self._result(f"{target.label} did not take focus.", False, "focus refused", "insert_text")
        if target.kind == "terminal":
            agent, problem = self._terminal_agent(target)
            if problem or agent != self.terminal:
                self.abandon()
                self.last_target = target
                return self._result(f"{problem or 'Another agent is in front.'} Dictation stopped.", False,
                                    "terminal: agent box gone", "insert_text")
            return None
        if target.kind == "other":
            place, _name = self._code_place(target)
            if place not in {"field", "editor"}:
                self.abandon()
                self.last_target = target
                return self._result(
                    f"The cursor left the text box in {target.label}. Dictation stopped. Click in it, then say start dictation.",
                    False, f"accessibility: {place or 'nothing'} focused", "insert_text",
                )
        if target.kind == "code":
            place, name = self._code_place(target)
            # An agent's message box is a panel, not the file: only the terminal stops that dictation.
            if place == "terminal" or (place == "other" and not self.agent):
                where = "terminal" if place == "terminal" else name or "another panel"
                self.abandon()
                self.last_target = target
                return self._result(
                    f"The cursor moved to VS Code's {where}. Dictation stopped. Click in the file, then say start dictation.",
                    False, f"accessibility: {place} focused", "insert_text",
                )
        return None

    def _unproved(self, doing: str, capability: str) -> WriteResult | None:
        """None when the cursor is proved to be in the dictated field now; otherwise why not is said.

        Read right before a key that acts on the whole field or sends it. What was before the cursor when dictation
        began here (prefix) and the dictated words after it must read back before the cursor, all of it; when the
        prefix reached the field's start, nothing may be before it. _check_target sees only the window and its title,
        so a dialog's button, another field or VS Code's terminal that took the keyboard is found only here. Two
        fields holding the very same text cannot be told apart by keys; one that only ends with the words can.

        Right is pressed after a copy that gave text, proved or not: that copy means Shift+Left made a text selection,
        which Right only collapses (left in another field, the person's next key would replace it). With no text
        copied (a button, a radio button, a slider) Right is not pressed.
        """
        target = self.target
        label = target.label if target else "the field"
        expected = None if self.prefix is None else self.prefix + self.written
        if expected is None or not _flat(expected):
            return self._result(f"There is nothing in this field I can check it by, so I did not {doing}. Say a "
                                "phrase first, or do it yourself.", False, "field not bound", capability)
        copied = self._before_cursor(len(expected) + 2)
        if copied is not None:
            self._key("Right")
            if _flat(copied) == _flat(expected) or (not self.whole and lands(copied, expected)):
                return None
        self.abandon()
        self.last_target = target
        return self._result(f"I could not find my words, as I left them, before the cursor in {label}, so I did "
                            f"not {doing}. Dictation stopped. Click in the field, then say start dictation.", False,
                            "field not proved before the key", capability)

    def _code_place(self, target: Target) -> tuple[str, str]:
        """VS Code's focused place and its accessible name; ("", "") when accessibility shows nothing."""
        if self.code_focus is None:
            return "", ""
        try:
            found = self.code_focus(self.desktop.pid(target.wid))
        except Exception:
            return "", ""
        return code_place(found, self.desktop.title(target.wid)), (found[1] if found else "")

    def _shape(self, spoken: str) -> str:
        text = apply_punctuation(spoken)
        if not text:
            return ""
        before = self.written or self.lead
        # Mid-sentence, the next phrase goes on in lower case: "Hello world" then "more words".
        ended = before.rstrip(" \t")[-1:] in {"", ".", "!", "?", "\n"}
        if not ended and text[0].isupper() and not re.match(r"I\b", text):
            text = text[0].lower() + text[1:]
        if before and not before[-1].isspace() and text[0] not in ".,!?;:\n":
            return " " + text
        return text

    def _focus(self, wid: int) -> bool:
        self.phrases.acting(content=False)
        try:
            self.desktop.activate(wid)
            active = self.desktop.active_window()
        except Exception:
            return False
        return active is not None and active.id == wid

    def _still(self) -> bool:
        return not self._lost_focus()

    def _lost_focus(self) -> str:
        """"" while keys may go to the target window; otherwise _STOPPED, _UNREADABLE or _FOCUS_MOVED."""
        if self.cancel is not None and self.cancel.cancelled:
            return _STOPPED
        target = self.target or self.waiting
        try:
            active = self.desktop.active_window()
        except Exception:
            return _UNREADABLE
        if active is not None and (target is None or active.id == target.wid):
            return ""
        return _FOCUS_MOVED

    def _paste(self, text: str) -> bool:
        self.phrases.acting()
        try:
            return self.desktop.paste_text(text, guard=self._still) is not False
        except Exception:
            return False

    def _key(self, combo: str) -> bool:
        self.phrases.acting()
        if not self._still():
            return False
        try:
            self.desktop.key(combo)
        except Exception:
            return False
        return True

    def _field_value(self) -> str | None:
        """The whole field: Ctrl+A, Ctrl+Insert, then Ctrl+End. The clipboard is put back.

        An empty field copies nothing, so nothing copied reads as empty.
        """
        self.phrases.acting()
        if not self._still():
            return None
        try:
            previous = self.desktop.clipboard_text()
        except Exception:
            previous = ""
        try:
            self.desktop.set_clipboard_text(_SENTINEL)
            self.desktop.key("ctrl+a")
            if not self._still():
                return None
            self.desktop.key("ctrl+Insert")
            copied = self.desktop.clipboard_text()
            for _ in range(6):
                if copied != _SENTINEL:
                    break
                self.sleep(0.05)
                copied = self.desktop.clipboard_text()
        except Exception:
            return None
        finally:
            try:
                self.desktop.set_clipboard_text(previous)
            except Exception:
                pass
        self._key("ctrl+End")
        return "" if copied == _SENTINEL else str(copied)

    def _before_cursor(self, count: int) -> str | None:
        """Select ``count`` characters back and copy them. None when no text was read (_read_before_cursor says why).

        The selection is left in place; the caller deletes it, replaces it, or
        presses Right to put the cursor back where it was.
        """
        return self._read_before_cursor(count)[0]

    def _read_before_cursor(self, count: int) -> tuple[str | None, str]:
        """The text before the cursor and "", or None and why none was read.

        _NOTHING_COPIED: the window kept the keyboard and the copy left the clipboard as it was, so nothing was
        selected, as in an empty box. A page too busy to take the keys yet looks the same; keys and the clipboard
        cannot tell those apart. _FOCUS_MOVED, _STOPPED and _UNREADABLE (the desktop failed, or the clipboard could
        not be read, which desktop.clipboard_text returns as ""): the box was not read at all.
        """
        self.phrases.acting()
        lost = self._lost_focus()
        if lost:
            return None, lost
        try:
            previous = self.desktop.clipboard_text()
        except Exception:
            previous = ""
        try:
            self.desktop.set_clipboard_text(_SENTINEL)
            self.desktop.key_repeat("shift+Left", count)
            lost = self._lost_focus()
            if lost:
                return None, lost
            self.desktop.key("ctrl+Insert")
            copied = self.desktop.clipboard_text()
            for _ in range(6):
                if copied != _SENTINEL:
                    break
                self.sleep(0.05)
                copied = self.desktop.clipboard_text()
        except Exception:
            return None, _UNREADABLE
        finally:
            try:
                self.desktop.set_clipboard_text(previous)
            except Exception:
                pass
        if copied == "":
            return None, _UNREADABLE
        if copied == _SENTINEL:
            return None, self._lost_focus() or _NOTHING_COPIED
        return str(copied), ""

    def _result(self, said: str, verified: bool, evidence: str, capability: str, *, log: bool = True) -> WriteResult:
        label = self.target.label if self.target else "the field"
        return WriteResult(said, verified, evidence, capability, log=log, goal=f"Dictate into {label}.")


def _quoted(written: str) -> str:
    """The words as the ask says them, in quotes; long ones by their start and end and their length."""
    words = " ".join(written.split())
    if len(words) <= _SAID_WORDS:
        return f'"{words}"'
    half = _SAID_WORDS // 2
    return f'{len(words)} characters, from "{words[:half]}" to "{words[-half:]}"'


def _previewed(arguments: dict[str, str], ctx: Any, refusal: Callable[[FieldDictation], str],
               shown: Callable[[FieldDictation], str]) -> tuple[str, bool]:
    field = getattr(ctx, "dictation", None)
    if not isinstance(field, FieldDictation):
        return "Dictation is not on.", False
    problem = refusal(field) or field.changed(arguments.get("message", ""))
    return (problem, False) if problem else (shown(field), True)


def preview_send_message(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    """Said before "approve submit" is asked, and made again when it is given: words changed meanwhile void it."""
    return _previewed(arguments, ctx, FieldDictation.can_send, FieldDictation.send_preview)


def preview_submit_form(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    return _previewed(arguments, ctx, FieldDictation.can_submit, FieldDictation.submit_preview)


def run_submit_form(arguments: dict[str, str], ctx: Any) -> str:
    field = getattr(ctx, "dictation", None)
    if not isinstance(field, FieldDictation):
        return "Dictation is not on."
    result = field.submit(arguments.get("message", ""))
    ctx.notes["submit"] = result.evidence
    return result.said


def verify_submit_form(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    return said.startswith("Submitted."), str(ctx.notes.get("submit", said))


def run_send_message(arguments: dict[str, str], ctx: Any) -> str:
    field = getattr(ctx, "dictation", None)
    if not isinstance(field, FieldDictation):
        return "Dictation is not on."
    result = field.send(arguments.get("message", ""))
    ctx.notes["send"] = result.evidence
    return result.said


def verify_send_message(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    return said == "Sent.", str(ctx.notes.get("send", said))
