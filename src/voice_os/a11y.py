"""Focus fields and sheet tabs when the app exposes them."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

_MAX_NODES = 500
_MAX_DEPTH = 14


class A11y:
    def focus_field(self, index: int) -> bool:
        fields = self._editables()
        if index < 0 or index >= len(fields):
            return False
        return _focus(fields[index])

    def focus_sheet(self, name: str) -> bool:
        wanted = name.lower()
        for tab in self._sheet_tabs():
            if _name(tab).lower() == wanted:
                return _focus(tab)
        return False

    def editable_count(self) -> int:
        return len(self._editables())

    def _editables(self) -> list[Any]:
        pyatspi = _pyatspi()
        if pyatspi is None:
            return []
        found: list[Any] = []
        for node in _walk(self._active_frame(pyatspi)):
            try:
                role = node.getRole()
                state = node.getState()
                showing = state.contains(pyatspi.STATE_SHOWING)
                editable = state.contains(pyatspi.STATE_EDITABLE)
                entry = role in (pyatspi.ROLE_ENTRY, pyatspi.ROLE_PASSWORD_TEXT)
            except Exception:
                continue
            if showing and (editable or entry):
                found.append(node)
        return found

    def _sheet_tabs(self) -> list[Any]:
        pyatspi = _pyatspi()
        if pyatspi is None:
            return []
        found: list[Any] = []
        for node in _walk(self._active_frame(pyatspi)):
            try:
                if node.getRole() == pyatspi.ROLE_PAGE_TAB and node.getState().contains(pyatspi.STATE_SHOWING):
                    found.append(node)
            except Exception:
                continue
        return found

    def _active_frame(self, pyatspi: Any) -> Any:
        try:
            desktop = pyatspi.Registry.getDesktop(0)
        except Exception:
            return None
        for app in desktop:
            try:
                count = app.childCount
            except Exception:
                continue
            for index in range(count):
                try:
                    frame = app.getChildAtIndex(index)
                except Exception:
                    continue
                try:
                    if frame.getState().contains(pyatspi.STATE_ACTIVE):
                        return frame
                except Exception:
                    continue
        return None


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
# Top-level windows of a program that hold its open menus and lists.
_POPUP_ROLES = frozenset({"window", "popup menu", "menu"})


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

    The window is the program's frame with that title (or its active frame),
    plus the program's open menus and lists, which are separate top-level
    windows. Icon buttons count by their accessible name, which a screenshot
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
        roots += [top for top in tops if top not in roots and _is_open_popup(top, pyatspi)]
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
        return (top.name or "") == title or (not title and state.contains(pyatspi.STATE_ACTIVE))
    except Exception:
        return False


def _is_open_popup(top: Any, pyatspi: Any) -> bool:
    try:
        return top.getRoleName() in _POPUP_ROLES and top.getState().contains(pyatspi.STATE_SHOWING) and (top.name or "") == ""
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
        component.grabFocus()
        return True
    except Exception:
        pass
    try:
        action = node.queryAction()
        for index in range(action.nActions):
            label = (action.getName(index) or "").lower()
            if label in {"click", "press", "activate"}:
                action.doAction(index)
                return True
        if action.nActions:
            action.doAction(0)
            return True
    except Exception:
        return False
    return False
