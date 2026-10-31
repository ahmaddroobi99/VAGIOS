"""Focus safe, accessible edit fields and uniquely identified sheet tabs.

An active AT-SPI frame is required. A stale frame, hidden/disabled control,
password field, or duplicate tab label is refused rather than guessed.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

_MAX_NODES = 500
_MAX_DEPTH = 14


class A11y:
    def focus_field(self, index: int) -> bool:
        pyatspi = _pyatspi()
        if pyatspi is None or index < 0:
            return False
        frame = self._active_frame(pyatspi)
        fields = self._editables_in(frame, pyatspi)
        if index >= len(fields) or not _frame_still_active(self, pyatspi, frame):
            return False
        node = fields[index]
        if not _safe_editable(node, pyatspi):
            return False
        return _focus(node)

    def focus_sheet(self, name: str) -> bool:
        pyatspi = _pyatspi()
        wanted = name.strip().casefold()
        if pyatspi is None or not wanted:
            return False
        frame = self._active_frame(pyatspi)
        tabs = [tab for tab in self._sheet_tabs_in(frame, pyatspi)
                if _name(tab).strip().casefold() == wanted]
        if len(tabs) != 1 or not _frame_still_active(self, pyatspi, frame):
            return False
        if not _safe_tab(tabs[0], pyatspi):
            return False
        return _focus(tabs[0])

    def editable_count(self) -> int:
        return len(self._editables())

    def _editables(self) -> list[Any]:
        pyatspi = _pyatspi()
        if pyatspi is None:
            return []
        return self._editables_in(self._active_frame(pyatspi), pyatspi)

    def _editables_in(self, frame: Any, pyatspi: Any) -> list[Any]:
        return [node for node in _walk(frame) if _safe_editable(node, pyatspi)]

    def _sheet_tabs(self) -> list[Any]:
        pyatspi = _pyatspi()
        if pyatspi is None:
            return []
        return self._sheet_tabs_in(self._active_frame(pyatspi), pyatspi)

    def _sheet_tabs_in(self, frame: Any, pyatspi: Any) -> list[Any]:
        return [node for node in _walk(frame) if _safe_tab(node, pyatspi)]

    def _active_frame(self, pyatspi: Any) -> Any:
        try:
            desktop = pyatspi.Registry.getDesktop(0)
        except Exception:
            return None
        # Multiple active frames mean target identity is ambiguous.
        active: list[Any] = []
        for app in desktop:
            try:
                count = app.childCount
            except Exception:
                continue
            for index in range(count):
                try:
                    frame = app.getChildAtIndex(index)
                    if frame.getState().contains(pyatspi.STATE_ACTIVE):
                        active.append(frame)
                        if len(active) > 1:
                            return None
                except Exception:
                    continue
        return active[0] if active else None


def _frame_still_active(a11y: A11y, pyatspi: Any, frame: Any) -> bool:
    return frame is not None and frame == a11y._active_frame(pyatspi)


def _safe_editable(node: Any, pyatspi: Any) -> bool:
    try:
        role = node.getRole()
        state = node.getState()
        if role == pyatspi.ROLE_PASSWORD_TEXT:
            return False
        return bool(state.contains(pyatspi.STATE_SHOWING)
                    and (state.contains(pyatspi.STATE_EDITABLE) or role == pyatspi.ROLE_ENTRY))
    except Exception:
        return False


def _safe_tab(node: Any, pyatspi: Any) -> bool:
    try:
        return bool(node.getRole() == pyatspi.ROLE_PAGE_TAB
                    and node.getState().contains(pyatspi.STATE_SHOWING))
    except Exception:
        return False


def focused_in(pid: int, budget: float = 1.5, limit: int = 6000) -> tuple[str, str] | None:
    """Role and name of the focused object in the application with this pid.

    None when the application is not in the accessibility tree or nothing is
    focused within the time and node budget. VS Code is in the tree only when
    started with --force-renderer-accessibility (probe of 2026-10-30).
    Only showing parts of the tree are searched.
    """
    import time

    pyatspi = _pyatspi()
    if pyatspi is None:
        return None
    try:
        desktop = pyatspi.Registry.getDesktop(0)
        apps = [desktop.getChildAtIndex(index) for index in range(desktop.childCount)]
    except Exception:
        return None
    end = time.monotonic() + budget
    for app in apps:
        try:
            if app is None or app.get_process_id() != pid:
                continue
        except Exception:
            continue
        stack = [app]
        seen = 0
        while stack and seen < limit and time.monotonic() < end:
            node = stack.pop()
            seen += 1
            try:
                state = node.getState()
                if state.contains(pyatspi.STATE_FOCUSED):
                    return node.getRoleName() or "", node.name or ""
                if node is not app and not state.contains(pyatspi.STATE_SHOWING):
                    continue
                count = node.childCount
            except Exception:
                continue
            for index in range(min(count, 500) - 1, -1, -1):
                try:
                    stack.append(node.getChildAtIndex(index))
                except Exception:
                    continue
        return None
    return None


# Roles a person clicks. Text fields, labels and panels are not targets.
CLICKABLE = frozenset(
    {
        "push button", "toggle button", "check box", "radio button", "menu item", "check menu item",
        "radio menu item", "menu", "link", "page tab", "combo box", "list item", "tree item", "icon",
        "button",
    }
)


@dataclass(frozen=True)
class Control:
    """A clickable part of a window from the accessibility tree, with its box in screen pixels."""

    role: str
    name: str
    x: int
    y: int
    width: int
    height: int


def controls_in(pid: int, title: str, budget: float = 1.0, limit: int = 4000) -> list[Control]:
    """Clickable, showing, enabled controls of the window titled ``title`` in the program with this pid.

    The window must be the unique program frame with that title (or its
    active frame when no title is available). Unrelated top-level windows
    and menus are excluded; X11 popup matching handles open menus separately.
    Icon buttons count by their accessible name, which a screenshot
    cannot show. GTK programs are in the tree; snap Firefox is not, and VS
    Code only when started with --force-renderer-accessibility. An empty list
    means nothing usable was found within the time and node budget.
    """
    import time

    pyatspi = _pyatspi()
    if pyatspi is None:
        return []
    end = time.monotonic() + budget
    try:
        desktop = pyatspi.Registry.getDesktop(0)
        apps = [desktop.getChildAtIndex(index) for index in range(desktop.childCount)]
    except Exception:
        return []
    for app in apps:
        try:
            if app is None or app.get_process_id() != pid:
                continue
            tops = [app.getChildAtIndex(index) for index in range(app.childCount)]
        except Exception:
            continue
        roots = [top for top in tops if _is_window_for(top, title, pyatspi)]
        # A PID can own several documents. A missing or duplicate title is
        # not permission to inspect controls from another document or popup.
        if len(roots) != 1:
            return []
        found: list[Control] = []
        seen = 0
        stack = list(reversed(roots))
        while stack and seen < limit and time.monotonic() < end:
            node = stack.pop()
            seen += 1
            try:
                state = node.getState()
                if not state.contains(pyatspi.STATE_SHOWING):
                    continue
                role = node.getRoleName() or ""
                name = (node.name or "").strip()
                if role in CLICKABLE and name and state.contains(pyatspi.STATE_SENSITIVE):
                    box = node.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
                    if box.width > 0 and box.height > 0:
                        found.append(Control(role, name, box.x, box.y, box.width, box.height))
                count = node.childCount
            except Exception:
                continue
            for index in range(min(count, 500) - 1, -1, -1):
                try:
                    stack.append(node.getChildAtIndex(index))
                except Exception:
                    continue
        return found
    return []


def _is_window_for(top: Any, title: str, pyatspi: Any) -> bool:
    try:
        if top.getRoleName() not in {"frame", "dialog", "window"}:
            return False
        state = top.getState()
        if not state.contains(pyatspi.STATE_SHOWING):
            return False
        return (top.name or "") == title or (not title and state.contains(pyatspi.STATE_ACTIVE))
    except Exception:
        return False


def _pyatspi() -> Any:
    try:
        import pyatspi  # type: ignore[import-untyped]
    except Exception:
        return None
    return pyatspi


def _walk(root: Any) -> Iterator[Any]:
    if root is None:
        return
    stack = [(root, 0)]
    seen = 0
    while stack and seen < _MAX_NODES:
        node, depth = stack.pop()
        seen += 1
        yield node
        if depth >= _MAX_DEPTH:
            continue
        try:
            count = node.childCount
        except Exception:
            continue
        for index in range(count - 1, -1, -1):
            try:
                stack.append((node.getChildAtIndex(index), depth + 1))
            except Exception:
                continue


def _name(node: Any) -> str:
    try:
        return node.name or ""
    except Exception:
        return ""


def _focus(node: Any) -> bool:
    try:
        component = node.queryComponent()
        # AT-SPI returns a bool: a false result is not successful focus.
        return component.grabFocus() is True
    except Exception:
        pass
    try:
        action = node.queryAction()
        for index in range(action.nActions):
            label = (action.getName(index) or "").lower()
            if label in {"click", "press", "activate"}:
                return action.doAction(index) is True
        # Never invoke arbitrary action zero (possibly submit/delete).
    except Exception:
        pass
    return False
