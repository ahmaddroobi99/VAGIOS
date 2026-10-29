"""Type speech into the focused field, and move across fields and sheets."""

from __future__ import annotations

from voice_os.a11y import A11y
from voice_os.desktop import Desktop
from voice_os.screen import Screen, find_phrase
from voice_os.session import Session, Target
from voice_os.text import apply_punctuation


class Dictator:
    def __init__(self, desktop: Desktop, a11y: A11y, screen: Screen | None, session: Session):
        self.desktop = desktop
        self.a11y = a11y
        self.screen = screen
        self.session = session

    def start(self, fresh: bool = False) -> str:
        window = self.desktop.active_window()
        if window is None:
            self.session.begin_writing(None, "", "", fresh=fresh)
        else:
            self.session.begin_writing(window.id, window.title, window.cls, fresh=fresh)
        return "Writing."

    def write(self, spoken: str) -> str:
        if self.session.mode != "writing" or self.session.target is None:
            self.start(fresh=True)
        text = apply_punctuation(spoken)
        if not text:
            return "Writing."
        target = self.session.target
        if target is None:
            return "Nothing has focus to write into."
        if target.typed and not target.typed[-1].isspace() and text[0] not in ".,!?;:\n":
            text = " " + text
        self._focus(target)
        self.desktop.type_text(text)
        self.session.append_text(text)
        return ""

    def newline(self) -> str:
        self._ensure()
        self.desktop.key("Return")
        self.session.append_text("\n")
        return "New line."

    def paragraph(self) -> str:
        self._ensure()
        self.desktop.key("Return")
        self.desktop.key("Return")
        self.session.append_text("\n\n")
        return "New paragraph."

    def scratch(self) -> str:
        if self.session.pop_chunk() is None:
            return "Nothing to scratch."
        self._focus(self.session.target)
        self.desktop.key("ctrl+z")
        return "Scratched that."

    def next_field(self, delta: int = 1) -> str:
        self._ensure()
        current = self.session.target
        index = (current.field_index if current and current.kind == "field" else 0) + delta
        index = max(0, index)
        if current and current.kind == "field" and index == current.field_index:
            return f"Field {index + 1}."
        if self.a11y.focus_field(index):
            self.session.move_field(index)
            return f"Field {index + 1}."
        key = "Tab" if delta > 0 else "shift+Tab"
        for _ in range(abs(delta)):
            self.desktop.key(key)
        self.session.move_field(index)
        return f"Field {index + 1}."

    def next_sheet(self, delta: int = 1, name: str = "") -> str:
        self._ensure()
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

    def goto_field(self, spoken_number: int) -> str:
        self._ensure()
        index = max(0, spoken_number - 1)
        current = self.session.target
        current_index = current.field_index if current and current.kind == "field" else 0
        delta = index - current_index
        if delta == 0:
            self.session.move_field(index)
            return f"Field {index + 1}."
        return self.next_field(delta)

    def resume(self, field: int | None = None, sheet: str = "") -> str:
        # Field numbers spoken by a person start at 1. Stored indexes start at 0.
        stored_field = None if field is None else max(0, field - 1)
        target = self.session.select(field=stored_field, sheet=sheet)
        if target is None:
            return "Nothing to resume."
        self._focus(target)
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
        self.session.save()
        return "Stopped."

    def _ensure(self) -> None:
        if self.session.mode != "writing" or self.session.target is None:
            self.start(fresh=True)

    def _focus(self, target: Target | None) -> None:
        if target is None or target.window_id is None:
            return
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
        self.desktop.click_word(target.window_id, hit)
        return True


def _sheet_key(title: str, app: str, delta: int) -> str:
    blob = f"{title} {app}".lower()
    if "google sheets" in blob or "excel" in blob:
        return "ctrl+shift+Page_Down" if delta > 0 else "ctrl+shift+Page_Up"
    return "ctrl+Page_Down" if delta > 0 else "ctrl+Page_Up"
