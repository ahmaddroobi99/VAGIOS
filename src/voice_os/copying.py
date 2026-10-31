"""Copy the selection in the window in use; paste only into a proven field.

"copy that" presses Ctrl+Insert in the window under Voice OS and keeps what
it copied; the words are counted, never spoken or logged. A placeholder is put
on the clipboard first, so an unchanged placeholder means nothing was
selected, and the old clipboard is then put back. Ctrl+Insert copies in
Firefox, GTK editors and VS Code without the terminal meaning of Ctrl+C, and
terminals are refused anyway.

"paste it" happens only while dictation is on, through the dictation insert,
so a field paste is read back like a spoken phrase. Outside dictation Ctrl+V
is never pressed: in a file manager it would paste files.
"""

from __future__ import annotations

import time
from typing import Any

from voice_os.dictation import window_in_use

PLACEHOLDER = "⁣voice-os-nothing-copied⁣"
# The paste is read back by selecting it character by character.
PASTE_LIMIT = 2000
WAIT_STEPS = 8


def run_copy_selection(_arguments: dict[str, str], ctx: Any) -> str:
    desktop = ctx.desktop
    ctx.notes.pop("copied", None)
    target = window_in_use(desktop)
    if target is None:
        return "I cannot see a window to copy from."
    if target.kind == "terminal":
        return "I will not press keys in the terminal. Select the text and use its Copy menu."
    desktop.activate(target.wid)
    active = desktop.active_window()
    if active is None or active.id != target.wid:
        return f"{target.label} did not take focus, so I did not copy."
    ctx.cancel.check()
    previous = desktop.save_clipboard()
    if previous is None:
        return "I could not read the clipboard, so I did not change it."
    copied = ""
    try:
        desktop.set_clipboard_text(PLACEHOLDER)
        desktop.key("ctrl+Insert")
        copied = desktop.clipboard_text()
        for _ in range(WAIT_STEPS):
            if copied != PLACEHOLDER:
                break
            time.sleep(0.05)
            copied = desktop.clipboard_text()
    finally:
        if copied in {"", PLACEHOLDER}:
            desktop.restore_clipboard(previous)
    if copied in {"", PLACEHOLDER}:
        return f"Nothing is selected in {target.label}, so nothing was copied."
    ctx.notes["copied"] = len(copied)
    noun = "character" if len(copied) == 1 else "characters"
    return f"Copied {len(copied)} {noun} from {target.label}."


def verify_copy_selection(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    count = ctx.notes.get("copied")
    if not isinstance(count, int):
        return False, said
    held = ctx.desktop.clipboard_text()
    return len(held) == count and held != PLACEHOLDER, f"clipboard holds {count} characters"


def paste_text(desktop: Any) -> tuple[str, str]:
    """The clipboard text to paste, or "" and why not."""
    text = str(desktop.clipboard_text() or "")
    if not text.strip() or text == PLACEHOLDER:
        return "", "The clipboard has no text to paste."
    if len(text) > PASTE_LIMIT:
        return "", f"The clipboard holds {len(text)} characters. I paste up to {PASTE_LIMIT}, so I can read them back."
    return text, ""
