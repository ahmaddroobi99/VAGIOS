"""Focus fields and sheet tabs when the app exposes them."""

from __future__ import annotations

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

    def _editables(self) -> list:
        pyatspi = _pyatspi()
        if pyatspi is None:
            return []
        found = []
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

    def _sheet_tabs(self) -> list:
        pyatspi = _pyatspi()
        if pyatspi is None:
            return []
        found = []
        for node in _walk(self._active_frame(pyatspi)):
            try:
                if node.getRole() == pyatspi.ROLE_PAGE_TAB and node.getState().contains(pyatspi.STATE_SHOWING):
                    found.append(node)
            except Exception:
                continue
        return found

    def _active_frame(self, pyatspi):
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
