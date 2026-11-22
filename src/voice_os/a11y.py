"""Focus safe, accessible edit fields and uniquely identified sheet tabs.

An active AT-SPI frame is required. A stale frame, hidden/disabled control,
password field, or duplicate tab label is refused rather than guessed.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from voice_os.authgate import require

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
    # Words about the control besides its name, from the page (voice_os.bridge.controls_from): what it shows, where
    # its link leads, its dialog or form. They only ever raise the tier of clicking it (voice_os.clicks).
    context: str = ""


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


# Roles of a list and of the items a person picks in it, as GTK and Chromium (VS Code) name them.
LIST_ROLES = frozenset({"list", "list box", "tree", "tree table", "table"})
ITEM_ROLES = frozenset({"list item", "tree item"})
_BUTTON_ROLES = frozenset({"push button", "button", "toggle button"})
# Actions that press a control. Any other action, and action zero by default, is never invoked. Chromium names a
# list box option's default action "select": VS Code's quick pick items offer only select and showContextMenu, and
# select accepts the item as a click does (read on 2026-11-03).
_PRESS_ACTIONS = frozenset({"click", "press", "activate", "select"})
MAX_ITEMS = 60
_ITEM_NODES = 120
# What press_in did.
PRESSED, MISSING, SEVERAL, NO_ACTION, FAILED = "pressed", "missing", "several", "no action", "failed"


@dataclass(frozen=True)
class Item:
    """A showing item of a list, its box in screen pixels, and the names of the buttons inside it."""

    role: str
    name: str
    x: int
    y: int
    width: int
    height: int
    buttons: tuple[str, ...] = ()
    selected: bool = False


@dataclass(frozen=True)
class ItemList:
    """A showing list, tree or table of a window and its showing items, in the order they are drawn."""

    role: str
    name: str
    x: int
    y: int
    width: int
    height: int
    items: tuple[Item, ...]
    # The list, or something inside it, has the keyboard.
    focused: bool = False


@dataclass(frozen=True)
class Field:
    """The object that has the keyboard in a program: its role, name and box, and whether text can be typed."""

    role: str
    name: str
    x: int
    y: int
    width: int
    height: int
    editable: bool
    password: bool


def _window_root(pid: int, title: str, pyatspi: Any) -> Any:
    """The program's one frame titled ``title`` (its active frame when there is no title); None otherwise.

    A missing or duplicate title is not permission to read another document or a popup (as controls_in)."""
    try:
        desktop = pyatspi.Registry.getDesktop(0)
        apps = [desktop.getChildAtIndex(index) for index in range(desktop.childCount)]
    except Exception:
        return None
    for app in apps:
        try:
            if app is None or app.get_process_id() != pid:
                continue
            tops = [app.getChildAtIndex(index) for index in range(app.childCount)]
        except Exception:
            continue
        roots = [top for top in tops if _is_window_for(top, title, pyatspi)]
        return roots[0] if len(roots) == 1 else None
    return None


def _box(node: Any, pyatspi: Any) -> tuple[int, int, int, int]:
    box = node.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
    return int(box.x), int(box.y), int(box.width), int(box.height)


def _inside_item(item: Any, pyatspi: Any) -> tuple[tuple[str, ...], bool]:
    """Names of the showing buttons inside a list item, and whether something inside it has the keyboard."""
    names: list[str] = []
    focused = False
    stack = [item.getChildAtIndex(index) for index in range(min(item.childCount, 50) - 1, -1, -1)]
    seen = 0
    while stack and seen < _ITEM_NODES:
        node = stack.pop()
        seen += 1
        try:
            state = node.getState()
            if not state.contains(pyatspi.STATE_SHOWING):
                continue
            focused = focused or state.contains(pyatspi.STATE_FOCUSED)
            name = (node.name or "").strip()
            if node.getRoleName() in _BUTTON_ROLES and name and name not in names:
                names.append(name)
            count = node.childCount
        except Exception:
            continue
        for index in range(min(count, 50) - 1, -1, -1):
            try:
                stack.append(node.getChildAtIndex(index))
            except Exception:
                continue
    return tuple(names), focused


def lists_in(pid: int, title: str, budget: float = 1.5, limit: int = 6000) -> list[ItemList]:
    """Showing lists, trees and tables of the window titled ``title``, each with its showing items.

    An item's name is what a screen reader says for it: in VS Code's extensions list "Tokyo Night, 1.1.2,
    Publisher enkia, A clean, dark Visual Studio Code theme… , Rated 4.80 out of 5 stars by 120 users" (read on
    this laptop on 2026-11-03, VS Code 1.143 with --force-renderer-accessibility). An item inside another item
    belongs to the outer one. At most MAX_ITEMS items per list; [] when the window is not in the tree.
    """
    import time

    pyatspi = _pyatspi()
    if pyatspi is None:
        return []
    root = _window_root(pid, title, pyatspi)
    if root is None:
        return []
    end = time.monotonic() + budget
    found: list[dict[str, Any]] = []
    stack: list[tuple[Any, int]] = [(root, -1)]
    seen = 0
    while stack and seen < limit and time.monotonic() < end:
        node, owner = stack.pop()
        seen += 1
        try:
            state = node.getState()
            if not state.contains(pyatspi.STATE_SHOWING):
                continue
            role = node.getRoleName() or ""
            if role in LIST_ROLES:
                found.append({"role": role, "name": (node.name or "").strip(), "box": _box(node, pyatspi),
                              "items": [], "focused": state.contains(pyatspi.STATE_FOCUSED)})
                owner = len(found) - 1
            elif role in ITEM_ROLES and owner >= 0:
                name = " ".join((node.name or "").split())
                x, y, width, height = _box(node, pyatspi)
                buttons, inside = _inside_item(node, pyatspi)
                if state.contains(pyatspi.STATE_FOCUSED) or inside:
                    found[owner]["focused"] = True
                if name and width > 0 and height > 0 and len(found[owner]["items"]) < MAX_ITEMS:
                    found[owner]["items"].append(Item(role, name, x, y, width, height, buttons,
                                                      state.contains(pyatspi.STATE_SELECTED)))
                continue
            count = node.childCount
        except Exception:
            continue
        for index in range(min(count, 500) - 1, -1, -1):
            try:
                stack.append((node.getChildAtIndex(index), owner))
            except Exception:
                continue
    lists: list[ItemList] = []
    for entry in found:
        if entry["items"]:
            x, y, width, height = entry["box"]
            lists.append(ItemList(entry["role"], entry["name"], x, y, width, height, tuple(entry["items"]),
                                  bool(entry["focused"])))
    return lists


def press_in(pid: int, title: str, path: tuple[tuple[str, str], ...], budget: float = 1.5, limit: int = 6000) -> str:
    """Press the one showing control at ``path`` in the window titled ``title``.

    ``path`` is (role, name) pairs, each found inside the one before ((("list item", "Tokyo Night, 1.1.2, …"),
    ("button", "Install")) is that item's Install button). Every step must match exactly one showing node by its
    exact role and name, or nothing is pressed. Only an action named click, press, activate or select is invoked,
    never an arbitrary action zero (it could submit or delete).

    Returns PRESSED, or why nothing was pressed: MISSING (a step matched nothing), SEVERAL (a step matched more than
    one), NO_ACTION (no such action), or FAILED (the action said no; it may have done something).
    """
    import time

    pyatspi = _pyatspi()
    if pyatspi is None or not path:
        return MISSING
    scope = _window_root(pid, title, pyatspi)
    if scope is None:
        return MISSING
    end = time.monotonic() + budget
    for role, name in path:
        matches: list[Any] = []
        stack = [scope.getChildAtIndex(index) for index in range(min(scope.childCount, 500) - 1, -1, -1)]
        seen = 0
        while stack and seen < limit and time.monotonic() < end:
            node = stack.pop()
            seen += 1
            try:
                if not node.getState().contains(pyatspi.STATE_SHOWING):
                    continue
                if node.getRoleName() == role and " ".join((node.name or "").split()) == name:
                    matches.append(node)
                count = node.childCount
            except Exception:
                continue
            for index in range(min(count, 500) - 1, -1, -1):
                try:
                    stack.append(node.getChildAtIndex(index))
                except Exception:
                    continue
        if len(matches) != 1:
            return MISSING if not matches else SEVERAL
        scope = matches[0]
    try:
        action = scope.queryAction()
        for index in range(action.nActions):
            if (action.getName(index) or "").lower() in _PRESS_ACTIONS:
                return PRESSED if press_action(action, index) is True else FAILED
    except Exception:
        return NO_ACTION
    return NO_ACTION


# The AT-SPI calls that act (GATE-3, A8; the sink reconciliation's M4 and §3): a press, an activate, a text set and a
# focus grab go through these primitives, each checked by the effect guard first (voice_os.authgate.require).


def press_action(action: Any, index: int) -> Any:
    """``action.doAction(index)`` for a press or a click of a button or an item: a pointer effect."""
    require("pointer", "a11y.press_action")
    return action.doAction(index)


def activate_action(action: Any, index: int) -> Any:
    """``action.doAction(index)`` for an "activate" of a text box (as Enter is): a key effect."""
    require("keys", "a11y.activate_action")
    return action.doAction(index)


def set_text_contents(node: Any, text: str) -> Any:
    """``setTextContents`` of the node's editable text: typing."""
    require("type", "a11y.set_text_contents")
    return node.queryEditableText().setTextContents(text)


def grab_focus(component: Any) -> Any:
    """``grabFocus`` of a component: a pointer effect (it moves the focus, as a click does)."""
    require("pointer", "a11y.grab_focus")
    return component.grabFocus()


def focused_field_in(pid: int, budget: float = 1.5, limit: int = 6000) -> Field | None:
    """The object that has the keyboard in the program with this pid, with its box and whether it takes text.

    As focused_in, the focused object counts even when it is drawn zero pixels wide: VS Code's search boxes are
    editors whose text area is hidden under the box (read on 2026-11-03).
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
                    role = node.getRoleName() or ""
                    return Field(role, " ".join((node.name or "").split()), *_box(node, pyatspi),
                                 editable=state.contains(pyatspi.STATE_EDITABLE) or role == "entry",
                                 password=role == "password text")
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


def _texts(root: Any, pyatspi: Any, budget: float, limit: int) -> list[tuple[Any, str]]:
    """Showing editable text objects under ``root`` and the text each holds."""
    import time

    end = time.monotonic() + budget
    found: list[tuple[Any, str]] = []
    stack = [root]
    seen = 0
    while stack and seen < limit and time.monotonic() < end:
        node = stack.pop()
        seen += 1
        try:
            state = node.getState()
            if node is not root and not state.contains(pyatspi.STATE_SHOWING):
                continue
            if state.contains(pyatspi.STATE_EDITABLE) and node.getRoleName() in {"text", "entry"}:
                text = node.queryText()
                found.append((node, str(text.getText(0, text.characterCount))))
            count = node.childCount
        except Exception:
            continue
        for index in range(min(count, 200) - 1, -1, -1):
            try:
                stack.append(node.getChildAtIndex(index))
            except Exception:
                continue
    return found


def location_in(pid: int, title: str, budget: float = 1.5, limit: int = 2000) -> str | None:
    """The folder a file manager's location box shows ("/home/ahmad/Desktop/Projects/"), when one such box shows.

    Thunar shows its location as an editable text after Ctrl+L, holding the whole path (read on 2026-11-03)."""
    pyatspi = _pyatspi()
    if pyatspi is None:
        return None
    root = _window_root(pid, title, pyatspi)
    if root is None:
        return None
    paths = [text for _node, text in _texts(root, pyatspi, budget, limit) if text.startswith("/")]
    return paths[0] if len(paths) == 1 else None


def go_location_in(pid: int, title: str, old: str, new: str, budget: float = 1.5, limit: int = 2000) -> str:
    """Put ``new`` in the one location box that holds ``old`` and activate it, as Enter there would: PRESSED or why
    not. Only GTK's own "activate" action is used, and only when the box then holds exactly ``new``."""
    pyatspi = _pyatspi()
    if pyatspi is None:
        return MISSING
    root = _window_root(pid, title, pyatspi)
    if root is None:
        return MISSING
    boxes = [node for node, text in _texts(root, pyatspi, budget, limit) if text == old]
    if len(boxes) != 1:
        return MISSING if not boxes else SEVERAL
    box = boxes[0]
    try:
        set_text_contents(box, new)
        text = box.queryText()
        if text.getText(0, text.characterCount) != new:
            return FAILED
        action = box.queryAction()
        for index in range(action.nActions):
            if (action.getName(index) or "").lower() == "activate":
                return PRESSED if activate_action(action, index) is True else FAILED
    except Exception:
        return FAILED
    return NO_ACTION


def terminal_text_in(pid: int, title: str, budget: float = 1.5, limit: int = 3000) -> str | None:
    """The visible text of the one showing terminal widget in the window titled ``title``; None otherwise.

    Xfce Terminal's VTE widget is a "terminal" whose Text is the screen it shows, without the scrollback (read on
    2026-11-03: 101 characters for a two-line shell prompt). Several showing terminals (split views) give None.
    """
    import time

    pyatspi = _pyatspi()
    if pyatspi is None:
        return None
    root = _window_root(pid, title, pyatspi)
    if root is None:
        return None
    end = time.monotonic() + budget
    found: list[Any] = []
    stack = [root]
    seen = 0
    while stack and seen < limit and time.monotonic() < end:
        node = stack.pop()
        seen += 1
        try:
            if node is not root and not node.getState().contains(pyatspi.STATE_SHOWING):
                continue
            if node.getRoleName() == "terminal":
                found.append(node)
                continue
            count = node.childCount
        except Exception:
            continue
        for index in range(min(count, 200) - 1, -1, -1):
            try:
                stack.append(node.getChildAtIndex(index))
            except Exception:
                continue
    if len(found) != 1:
        return None
    try:
        text = found[0].queryText()
        return str(text.getText(0, text.characterCount))
    except Exception:
        return None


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
        import pyatspi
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
        return grab_focus(component) is True
    except Exception:
        pass
    try:
        action = node.queryAction()
        for index in range(action.nActions):
            label = (action.getName(index) or "").lower()
            if label in {"click", "press", "activate"}:
                return press_action(action, index) is True
        # Never invoke arbitrary action zero (possibly submit/delete).
    except Exception:
        pass
    return False
