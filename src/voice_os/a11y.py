"""Focus safe, accessible edit fields and uniquely identified sheet tabs.

An active AT-SPI frame is required. A stale frame, hidden/disabled control,
password field, or duplicate tab label is refused rather than guessed.
"""

from __future__ import annotations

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

    def _editables(self) -> list:
        pyatspi = _pyatspi()
        if pyatspi is None:
            return []
        return self._editables_in(self._active_frame(pyatspi), pyatspi)

    def _editables_in(self, frame, pyatspi) -> list:
        return [node for node in _walk(frame) if _safe_editable(node, pyatspi)]

    def _sheet_tabs(self) -> list:
        pyatspi = _pyatspi()
        if pyatspi is None:
            return []
        return self._sheet_tabs_in(self._active_frame(pyatspi), pyatspi)

    def _sheet_tabs_in(self, frame, pyatspi) -> list:
        return [node for node in _walk(frame) if _safe_tab(node, pyatspi)]

    def _active_frame(self, pyatspi):
        try:
            desktop = pyatspi.Registry.getDesktop(0)
        except Exception:
            return None
        # Multiple active frames mean target identity is ambiguous.
        active = []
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


def _frame_still_active(a11y: A11y, pyatspi, frame) -> bool:
    return frame is not None and frame == a11y._active_frame(pyatspi)


def _safe_editable(node, pyatspi) -> bool:
    try:
        role = node.getRole()
        state = node.getState()
        if role == pyatspi.ROLE_PASSWORD_TEXT:
            return False
        return (state.contains(pyatspi.STATE_SHOWING)
                and (state.contains(pyatspi.STATE_EDITABLE) or role == pyatspi.ROLE_ENTRY))
    except Exception:
        return False


def _safe_tab(node, pyatspi) -> bool:
    try:
        return (node.getRole() == pyatspi.ROLE_PAGE_TAB
                and node.getState().contains(pyatspi.STATE_SHOWING))
    except Exception:
        return False


def _pyatspi():
    try:
        import pyatspi
    except Exception:
        return None
    return pyatspi


def _walk(root):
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


def _name(node) -> str:
    try:
        return node.name or ""
    except Exception:
        return ""


def _focus(node) -> bool:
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
