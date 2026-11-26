"""Open or focus an allowlisted application. Nothing else is launched."""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from typing import Any

from voice_os.cancel import CancelToken
from voice_os.desktop import Window
from voice_os.text import normalize
from voice_os.authgate import require


@dataclass(frozen=True)
class App:
    key: str
    label: str
    classes: tuple[str, ...]
    # Empty means focus a window that is already open and never start the program.
    launch: tuple[str, ...]
    # When set, only a window whose title contains this token is ours.
    # That keeps a new terminal away from the user's own terminal.
    title_token: str = ""
    # Seconds to wait for the first window after a launch.
    start_seconds: float = 8.0


APPS: dict[str, App] = {
    "mousepad": App(
        key="mousepad",
        label="Mousepad",
        classes=("mousepad",),
        launch=("mousepad", "--disable-server", "-o", "window"),
    ),
    "terminal": App(
        key="terminal",
        label="Terminal",
        classes=("xfce4-terminal",),
        # --disable-server does not attach to the terminal the user already has open.
        launch=(
            "xfce4-terminal",
            "--disable-server",
            "--dynamic-title-mode=none",
            "--title=Voice OS terminal",
        ),
        title_token="Voice OS terminal",
    ),
    # The AIOS brief (2026-10-30) asks "open Firefox" to start it when it is closed.
    # This is the daily profile; extension installs still use the throwaway one.
    # A cold snap start on this i3 can take several seconds.
    "firefox": App(
        key="firefox",
        label="Firefox",
        classes=("firefox",),
        launch=("firefox",),
        start_seconds=30.0,
    ),
    "vscode": App(
        key="vscode",
        label="Visual Studio Code",
        classes=("code",),
        launch=("code",),
        title_token="Visual Studio Code",
    ),
    # Xubuntu's own file manager and task manager (checked installed 2026-10-31). Other installed programs,
    # a calculator among them, open from their desktop entries (voice_os.appcatalog), with its never list.
    "files": App(key="files", label="Files", classes=("thunar",), launch=("thunar",)),
    "task_manager": App(key="task_manager", label="Task Manager", classes=("xfce4-taskmanager",),
                        launch=("xfce4-taskmanager",)),
}

_ALIASES = {
    "mousepad": "mousepad",
    "text editor": "mousepad",
    "terminal": "terminal",
    "firefox": "firefox",
    "browser": "firefox",
    "mozilla": "firefox",
    "mozilla firefox": "firefox",
    "mozilla browser": "firefox",
    # The small model heard "open firefox" as "open fire folks" on 2026-10-28.
    "fire fox": "firefox",
    "fire folks": "firefox",
    "vscode": "vscode",
    "vs code": "vscode",
    "visual studio": "vscode",
    "visual studio code": "vscode",
    "files": "files",
    "file manager": "files",
    "task manager": "task_manager",
}
# Words that can sit around an app name without naming a different program.
_EDGE = frozenset({"please", "now", "just", "up", "my", "the", "a", "an", "me", "to", "for"})


def resolve_app(phrase: str) -> App | None:
    """Match an allowlisted name. Extra polite words around that name still match."""
    words = normalize(phrase).strip(" ?.!").split()
    while words and words[0] in _EDGE:
        words.pop(0)
    while words and words[-1] in _EDGE:
        words.pop()
    key = _ALIASES.get(" ".join(words))
    if key is None:
        return None
    return APPS[key]


def focus_or_launch(
    app: App,
    desktop: Any,
    cancel: CancelToken,
    *,
    dry_run: bool = False,
    spawn: Any = None,
) -> str:
    """Focus the app, or launch it when the allowlist says to. Stop means no further step."""
    cancel.check()
    if dry_run:
        return f"{app.label} would be opened."
    found = _candidates(desktop, app)
    if not found and app.launch:
        cancel.check()
        # Not on the cancel token: the program is yours once started, and Stop, a timeout or quitting Voice OS
        # never ends it (voice_os.cancel). Stop still keeps its window from being brought forward.
        if not _spawn(app, spawn):
            return f"{app.label} could not be started."
        deadline = time.monotonic() + app.start_seconds
        while time.monotonic() < deadline:
            cancel.check()
            found = _candidates(desktop, app)
            if found:
                break
            time.sleep(0.1)
    if not found:
        if not app.launch:
            return f"{app.label} is not open."
        return f"{app.label} did not open."
    return _focus(desktop, app, found, cancel)


def _spawn(app: App, spawn: Any) -> bool:
    """Start the app's program. False when it could not be started (not installed, not executable: an OSError), so
    the person hears "Firefox could not be started." instead of a step that did not finish (spec-milestones T14.5)."""
    launcher = spawn or _default_spawn
    try:
        launcher(app.launch)
    except OSError:
        return False
    return True


def _default_spawn(argv: tuple[str, ...]) -> subprocess.Popen[bytes]:
    require("spawn", "apps._default_spawn")
    return subprocess.Popen(
        list(argv),
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _candidates(desktop: Any, app: App) -> list[int]:
    if app.title_token:
        ids = desktop.windows_by_name(app.title_token)
    else:
        ids = []
        for cls in app.classes:
            ids.extend(desktop.windows_by_class(cls))
    found = []
    seen = set()
    for wid in ids:
        if wid in seen:
            continue
        seen.add(wid)
        _x, _y, width, height = desktop.geometry(wid)
        # Mousepad also maps a tiny placeholder. Skip it.
        if width <= 100 or height <= 100:
            continue
        if app.title_token and app.title_token not in desktop.title(wid):
            continue
        found.append(wid)
    return found


def _front(desktop: Any, found: list[int]) -> int:
    """The one used last: highest in the stacking order. The largest when the order is unknown."""
    try:
        order = list(desktop.stacking())
    except Exception:
        order = []
    listed = [wid for wid in order if wid in found]
    return listed[-1] if listed else max(found, key=desktop.area)


def _focus(desktop: Any, app: App, found: list[int], cancel: CancelToken) -> str:
    cancel.check()
    wid = _front(desktop, found)
    desktop.activate(wid)
    cancel.check()
    active = desktop.active_window()
    # This xdotool has no getwindowclassname. The active id is the check.
    if not isinstance(active, Window) or active.id != wid:
        return f"{app.label} did not take focus."
    return f"{app.label} is open."
