"""Type speech into the focused field, and move across fields and sheets (the listen subcommand).

This path has no tier, approval or field proof. So it never presses Enter, which sends a message, submits a form or
runs what was typed in a terminal (AGENTS.md section 6), and it never writes into a terminal, classified as the
window's dictation does (voice_os.dictation.classify). New lines are for the window's dictation: it proves the field
first, and sending there waits for approve submit.
"""

from __future__ import annotations

from typing import Any

from voice_os.a11y import A11y
from voice_os.desktop import Desktop
from voice_os.dictation import classify
from voice_os.phrases import Phrases, phrase
from voice_os.screen import Screen, find_phrase
from voice_os.session import Session, Target
from voice_os.text import apply_punctuation

TERMINAL = "I will not write into a terminal. Click in a text field, then say start writing."
NO_ENTER = ("Listen mode never presses Enter, because Enter can send or submit. For a new line, use dictation in the "
            "Voice OS window: it checks the field first, and sending waits for approve submit.")
READ_ONLY = "Read only mode will not type."


class Dictator:
    def __init__(self, desktop: Desktop, a11y: A11y, screen: Screen | None, session: Session, *, gateway: Any,
                 read_only: bool = False, dry_run: bool = False):
        self.desktop = desktop
        self.a11y = a11y
        self.screen = screen
        self.session = session
        # --read-only: nothing is typed, pressed or clicked.
        self.read_only = read_only
        # A dry run types nothing either (GATE-2's F-3: the listen path did not hand it its dry run before).
        self.dry_run = dry_run
        # The listen path's one gateway (RFC-01 Q2): each phrase is ("engine", "dictate_text") at tier 1, and typed only
        # under its grant (voice_os.phrases).
        self.gateway = gateway
        self.phrases = Phrases(gateway, "engine", self)
        # The listen path's cancel token (Engine.cancel): it tracks the phrase's helpers, which it ends when cancelled
        # (the C2 review's L6 and M2).
        self.cancel: Any = None

    @staticmethod
    def phrase_refused(said: str) -> str:
        """What a phrase the gateway did not let act says (voice_os.phrases): its words, as every reply here."""
        return said

    def start(self, fresh: bool = False) -> str:
        return self._begin(fresh) or "Writing."

    def _begin(self, fresh: bool) -> str:
        """Writing starts in the active window; "" then, or why not."""
        window = self.desktop.active_window()
        refused = self._refusal(window.cls if window is not None else "")
        if refused:
            return refused
        if window is None:
            self.session.begin_writing(None, "", "", fresh=fresh)
        else:
            self.session.begin_writing(window.id, window.title, window.cls, fresh=fresh)
        return ""

    @phrase("dictate_text")
    def write(self, spoken: str) -> str:
        refused = self._ensure()
        if refused:
            return refused
        text = apply_punctuation(spoken)
        if not text:
            return "Writing."
        if "\n" in text or "\r" in text:
            # Desktop.type_text would press Enter between the lines when its paste fails.
            return NO_ENTER
        target = self.session.target
        if target is None:
            return "Nothing has focus to write into."
        if target.typed and not target.typed[-1].isspace() and text[0] not in ".,!?;:\n":
            text = " " + text
        self._focus(target)
        self.phrases.acting()
        self.desktop.type_text(text)
        self.session.append_text(text)
        return ""

    def newline(self) -> str:
        return NO_ENTER

    def paragraph(self) -> str:
        return NO_ENTER

    @phrase("dictate_text")
    def scratch(self) -> str:
        refused = self._refusal(self.session.target.app if self.session.target is not None else "")
        if refused:
            return refused
        if self.session.pop_chunk() is None:
            return "Nothing to scratch."
        self._focus(self.session.target)
        self.phrases.acting()
        self.desktop.key("ctrl+z")
        return "Scratched that."

    @phrase("dictate_text")
    def next_field(self, delta: int = 1) -> str:
        refused = self._ensure()
        if refused:
            return refused
        current = self.session.target
        index = (current.field_index if current and current.kind == "field" else 0) + delta
        index = max(0, index)
        if current and current.kind == "field" and index == current.field_index:
            return f"Field {index + 1}."
        self.phrases.acting()
        if self.a11y.focus_field(index):
            self.session.move_field(index)
            return f"Field {index + 1}."
        key = "Tab" if delta > 0 else "shift+Tab"
        for _ in range(abs(delta)):
            self.desktop.key(key)
        self.session.move_field(index)
        return f"Field {index + 1}."

    @phrase("dictate_text")
    def next_sheet(self, delta: int = 1, name: str = "") -> str:
        refused = self._ensure()
        if refused:
            return refused
        self.phrases.acting()
        if name:
            if self.a11y.focus_sheet(name) or self._click_label(name):
                self.session.move_sheet(name=name)
                return f"Sheet {name}."
            self.session.move_sheet(name=name)
            return f"Sheet {name}. I could not see that tab, the name is saved."
        target = self.session.target
        title = target.window_title if target else ""
        app = target.app if target else ""
        self.desktop.key(_sheet_key(title, app, delta))
        moved = self.session.move_sheet(delta=delta)
        label = moved.sheet_name or str(moved.sheet_index + 1)
        return f"Sheet {label}."

    @phrase("dictate_text")
    def goto_field(self, spoken_number: int) -> str:
        refused = self._ensure()
        if refused:
            return refused
        index = max(0, spoken_number - 1)
        current = self.session.target
        current_index = current.field_index if current and current.kind == "field" else 0
        delta = index - current_index
        if delta == 0:
            self.session.move_field(index)
            return f"Field {index + 1}."
        return self.next_field(delta)

    @phrase("dictate_text")
    def resume(self, field: int | None = None, sheet: str = "") -> str:
        # Field numbers spoken by a person start at 1. Stored indexes start at 0.
        stored_field = None if field is None else max(0, field - 1)
        target = self.session.select(field=stored_field, sheet=sheet)
        if target is None:
            return "Nothing to resume."
        refused = self._refusal(target.app)
        if refused:
            return refused
        self._focus(target)
        self.phrases.acting()
        if target.kind == "sheet" and target.sheet_name:
            if not (self.a11y.focus_sheet(target.sheet_name) or self._click_label(target.sheet_name)):
                return f"Resumed. I could not see the {target.sheet_name} tab."
            return f"Resumed {target.sheet_name}."
        if target.kind == "field" and target.field_index:
            if not self.a11y.focus_field(target.field_index):
                return f"Resumed field {target.field_index + 1} in the same window."
        where = target.sheet_name or f"field {target.field_index + 1}"
        return f"Resumed {where}."

    def stop(self) -> str:
        self.session.mode = "idle"
        if not self.read_only:
            # Read-only mode changes no file (voice_os.policy.persists): the mode is idle for this session only.
            self.session.save()
        return "Stopped."

    def _ensure(self) -> str:
        """Start writing in the active window unless already writing; "" then, or why not. A terminal can be the
        target only in a session file kept from before terminals were refused. Writing that began with no active
        window types into whatever has the keyboard now, so that window is checked."""
        if self.session.mode != "writing" or self.session.target is None:
            return self._begin(fresh=True)
        if self.session.target.window_id is None:
            window = self.desktop.active_window()
            return self._refusal(window.cls if window is not None else "")
        return self._refusal(self.session.target.app)

    def _refusal(self, classes: str) -> str:
        """Why nothing is done in a window with these WM_CLASS words: read-only mode, or a terminal; "" otherwise."""
        if self.read_only:
            return READ_ONLY
        return TERMINAL if _terminal(classes) else ""

    def _focus(self, target: Target | None) -> None:
        if target is None or target.window_id is None:
            return
        self.phrases.acting(content=False)
        self.desktop.activate(target.window_id)

    def _click_label(self, name: str) -> bool:
        target = self.session.target
        if self.screen is None or target is None or target.window_id is None:
            return False
        try:
            words = self.screen.words(target.window_id)
        except Exception:
            return False
        hit = find_phrase(words, name)
        if hit is None:
            return False
        self.phrases.acting()
        self.desktop.click_word(target.window_id, hit)
        return True


def _terminal(classes: str) -> bool:
    """Whether a window's WM_CLASS words name a terminal, as the window's dictation decides it."""
    return classify(classes)[0] == "terminal"


def _sheet_key(title: str, app: str, delta: int) -> str:
    blob = f"{title} {app}".lower()
    if "google sheets" in blob or "excel" in blob:
        return "ctrl+shift+Page_Down" if delta > 0 else "ctrl+shift+Page_Up"
    return "ctrl+Page_Down" if delta > 0 else "ctrl+Page_Up"
