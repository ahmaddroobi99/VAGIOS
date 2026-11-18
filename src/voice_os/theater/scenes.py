"""The director: turns the plot (:mod:`voice_os.theater.story`) into timed events on the movie OS's screen.

Each scene gets a time budget and fills it with beats: the pointer travels to what it clicks (travel time from the
distance, a Fitts-like 0.3 s + distance/1500 px·s⁻¹), windows open from the dock and come to the front, text is typed
at a person's pace (code about 7 characters a second, prose about 9), output scrolls, and reading pauses fill the
rest. The director keeps a mirror of what is on the screen (open windows, the folder tree, browser tabs, editor
buffers) so each pointer target and line number is the one the player will draw. All choices come from one seeded
``random.Random``: the same seed gives the same events.
"""

from __future__ import annotations

import hashlib
import math
import random
from collections.abc import Callable
from pathlib import PurePosixPath
from typing import Any

from voice_os.theater import story
from voice_os.theater.screen import METRICS, TITLE, WINDOWS, at, dock_icon, title_bar
from voice_os.theater.source import Excerpt, ProjectSource, language_of
from voice_os.theater.story import Plot

LABELS = {"files": "Files", "browser": "Browser", "editor": "Code", "terminal": "Terminal", "chat": "Crew chat",
          "settings": "Settings", "dashboard": "Lifecycle"}
CODE_RATE, PROSE_RATE, COMMAND_RATE = 7.0, 9.0, 8.0
ACTIVITY = ("explorer", "search", "changes", "extensions")


def _definition(line: str) -> str:
    """The name defined on ``line`` (def, class, function), or ""."""
    for prefix in ("async def ", "def ", "class ", "function ", "export function "):
        stripped = line.lstrip()
        if stripped.startswith(prefix):
            return stripped[len(prefix):].split("(")[0].split(":")[0].strip()
    return ""


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def _folders(listing: list[str]) -> dict[str, tuple[list[str], list[str]]]:
    """folder → (sub-folder names, file names), both sorted; "" is the root."""
    found: dict[str, tuple[set[str], set[str]]] = {"": (set(), set())}
    for path in listing:
        parts = path.split("/")
        for depth in range(len(parts) - 1):
            parent = "/".join(parts[:depth])
            found.setdefault(parent, (set(), set()))[0].add(parts[depth])
            found.setdefault("/".join(parts[:depth + 1]), (set(), set()))
        found.setdefault("/".join(parts[:-1]), (set(), set()))[1].add(parts[-1])
    return {folder: (sorted(dirs), sorted(files)) for folder, (dirs, files) in found.items()}


class Director:
    """Builds the event list scene by scene. ``run`` takes the plan as (kind, budget seconds) pairs."""

    def __init__(self, plot: Plot, source: ProjectSource, rng: random.Random) -> None:
        self.plot, self.source, self.rng = plot, source, rng
        self.events: list[dict[str, Any]] = []
        self.scenes: list[dict[str, Any]] = []
        self.t = 0.0
        self.scene_id, self.scene_end = "", 0.0
        self.windows: dict[str, list[int]] = {}
        self.order: list[str] = []
        self.pointer = (640.0, 420.0)
        self.folders = _folders(plot.listing)
        self.tree: list[tuple[str, int]] = []
        self.expanded: set[str] = set()
        self.folder = ""
        self.visible: list[dict[str, Any]] = []
        self.tabs: list[str] = []
        self.active_page = ""
        self.pages = {page["id"]: page for page in story.pages(plot)}
        self.editor_tabs: list[str] = []
        self.active_tab = ""
        self.buffers: dict[str, list[str]] = {}
        self.originals: dict[str, int] = {}
        self.excerpts: dict[str, Excerpt] = {}
        self.panel = "explorer"
        self.counts: dict[str, int] = {}
        self.channel_open = False
        self.committed = ""
        self.last_thought = ""
        self.thoughts = 0
        self.previewed: set[str] = set()
        self.read_blocks: dict[str, set[int]] = {}
        self.visited: dict[str, set[int]] = {}
        self.ran: set[str] = set()
        self.neighbours = 0
        self.ambient = 0
        self.milestone = 0
        self.ext_read = 0
        self.module_paths = {module.id: module.path for module in plot.design.modules}

    # ---------------------------------------------------------------------------------------- primitives

    def left(self) -> float:
        return self.scene_end - self.t

    def emit(self, app: str, action: str, caption: str, target: str = "", d: float = 0.0,
             gap: float | None = None, **fields: Any) -> dict[str, Any]:
        self.t += self.rng.uniform(0.4, 1.2) if gap is None else gap
        event = {"t": round(self.t, 2), "d": round(max(0.0, d), 2), "scene": self.scene_id, "app": app,
                 "action": action, "target": target, "caption": caption}
        event.update(fields)
        self.events.append(event)
        self.t += max(0.0, d)
        return event

    def travel(self, x: float, y: float) -> float:
        distance = math.hypot(x - self.pointer[0], y - self.pointer[1])
        return 0.3 + distance / 1500 + self.rng.uniform(0.0, 0.25)

    def click(self, x: float, y: float, caption: str, target: str) -> None:
        self.emit("os", "click", caption, target=target, d=self.travel(x, y), x=round(x), y=round(y))
        self.pointer = (x, y)

    def point(self, x: float, y: float, caption: str, target: str = "") -> None:
        self.emit("os", "pointer", caption, target=target, d=self.travel(x, y), x=round(x), y=round(y))
        self.pointer = (x, y)

    def read(self, app: str, caption: str, low: float = 6.0, high: float = 22.0, target: str = "") -> None:
        span = min(self.rng.uniform(low, high), max(2.0, self.left() - 1.0))
        self.emit(app, "read", caption, target=target, d=span)

    def rect(self, app: str) -> tuple[int, int, int, int]:
        x, y, w, h = self.windows[app]
        return x, y, w, h

    def ensure(self, app: str) -> None:
        """``app``'s window open and in front: from the dock when it is closed, by its title bar when it is behind."""
        if app not in self.windows:
            x, y = dock_icon(app)
            self.click(x, y, f"Reaches for {LABELS[app]} in the dock", f"dock:{app}")
            bx, by, bw, bh = WINDOWS[app]
            rect = [bx + self.rng.randint(-12, 12), by + self.rng.randint(-8, 8), bw, bh]
            self.windows[app] = rect
            self.order.append(app)
            self.emit("os", "open", f"{LABELS[app]} opens", target=app, gap=0.08, d=0.35, rect=rect)
        elif self.order[-1] != app:
            x, y = title_bar(self.rect(app))
            self.click(x, y, f"Brings {LABELS[app]} to the front", f"window:{app}")
            self.order.remove(app)
            self.order.append(app)
            self.emit("os", "focus", f"{LABELS[app]} comes to the front", target=app, gap=0.05)

    def close(self, app: str, caption: str) -> None:
        if app not in self.windows:
            return
        self.ensure(app)
        x, y, w, _ = self.rect(app)
        self.click(x + w - 18, y + TITLE / 2, caption, f"close:{app}")
        self.emit("os", "close", f"{LABELS[app]} closes", target=app, gap=0.05, d=0.3)
        del self.windows[app]
        self.order.remove(app)

    def move(self, app: str, dx: int, dy: int, caption: str) -> None:
        self.ensure(app)
        x, y = title_bar(self.rect(app))
        self.point(x, y, f"Takes hold of the {LABELS[app]} title bar")
        rect = self.windows[app]
        rect[0] = max(0, min(1280 - rect[2], rect[0] + dx))
        rect[1] = max(METRICS["top_bar"], min(700 - rect[3] // 2, rect[1] + dy))
        self.emit("os", "move", caption, target=app, d=0.6, rect=list(rect))
        self.pointer = title_bar(self.rect(app))

    def typed(self, app: str, action: str, text: str, rate: float, caption: str, **fields: Any) -> None:
        self.emit(app, action, caption, text=text, d=max(0.6, len(text) / rate * self.rng.uniform(0.9, 1.15)),
                  **fields)

    # ---------------------------------------------------------------------------------------- run

    def run(self, plan: list[tuple[str, float]], titles: dict[str, str]) -> None:
        builders: dict[str, Callable[[], None]] = {
            "arrival": self.arrival, "files": self.files, "browser": self.browser, "editor": self.editor,
            "extensions": self.extensions, "editor_settings": self.editor_settings, "terminal": self.terminal,
            "chat": self.chat, "system_settings": self.system_settings, "commit": self.commit,
            "dashboard": self.dashboard, "wrapup": self.wrapup}
        start = 0.0
        for number, (kind, budget) in enumerate(plan, 1):
            self.scene_id = f"s{number:02d}"
            begins = max(self.t, start)
            self.t = begins
            self.scene_end = start + budget
            self.scenes.append({"id": self.scene_id, "kind": kind, "title": titles.get(kind, kind), "t": begins})
            self.thoughts = 0
            builders[kind]()
            self.counts[kind] = self.counts.get(kind, 0) + 1
            while kind != "wrapup" and self.left() > 25:
                self.filler(kind)
            start += budget
            self.t = max(self.t, self.scene_end)
            self.scenes[-1]["end"] = self.t

    def filler(self, kind: str) -> None:
        """One more beat of the scene's own kind, each a new thing to look at; a pause when nothing new is left."""
        front = self.order[-1] if self.order else "os"
        handlers: dict[str, Callable[[], bool]] = {
            "files": self.files_peek, "browser": self.browser_more, "editor": self.editor_glance,
            "commit": self.editor_glance, "extensions": self.extensions_more, "editor_settings": self.editor_glance,
            "terminal": self.terminal_more, "chat": self.chat_more, "dashboard": self.dashboard_more}
        app = {"files": "files", "browser": "browser", "terminal": "terminal", "chat": "chat",
               "dashboard": "dashboard"}.get(kind, "editor")
        handler = handlers.get(kind)
        if handler is not None and app in self.windows and front == app and handler():
            return
        if self.thoughts < 2 or kind in ("arrival", "wrapup"):
            self.thoughts += 1
            self.think(front)
            return
        # Nothing new in this scene's app: glance at other work, as people do, before pausing again; with no other
        # work open yet, the browser (the issue and the design) is the first thing a person reads.
        for other, more in (("editor", self.editor_glance), ("browser", self.browser_more),
                            ("files", self.files_peek)):
            if other != app and (other in self.windows or (other == "browser" and len(self.windows) <= 1)):
                self.ensure(other)
                if more():
                    return
        self.think(self.order[-1] if self.order else "os")

    def think(self, app: str) -> None:
        plot = self.plot
        office = plot.company.office
        options = [f"Leans back and thinks about {plot.issue_key}", f"Sips from the {office.mug} mug",
                   f"Looks out of the window at {office.city} for a moment",
                   f"Writes a note on paper: {plot.helper}", "Stretches, then goes back to the screen",
                   f"Thinks through how {plot.function} is called"]
        fresh = [option for option in options if option != self.last_thought]
        self.last_thought = self.rng.choice(fresh)
        self.read(app, self.last_thought, 10, 26)

    # ---------------------------------------------------------------------------------------- arrival

    def arrival(self) -> None:
        plot = self.plot
        company, persona = plot.company, plot.persona
        self.emit("os", "wake", f"The screen wakes: {company.os_name} on {persona.name}'s desk at {company.name}, "
                  f"{company.office.city}", d=3.0, gap=0.5)
        self.emit("os", "notify", f"A note from the day plan: {plot.quarter['label']}, {plot.issue_key}",
                  text=f"Today: {plot.issue_key} {plot.issue_title}", target="day plan", gap=1.5)
        self.point(640, 380, "Moves the pointer to the middle of the screen")
        self.read("os", f"Looks at the day ahead: {plot.quarter['label']}, software in "
                  f"{plot.quarter['tracks']['software']['phase']}", 4, 10)

    # ---------------------------------------------------------------------------------------- files

    def _tree_point(self, path: str) -> tuple[float, float]:
        index = next((number for number, (item, _) in enumerate(self.tree) if item == path), 0)
        depth = self.tree[index][1] if self.tree else 0
        dy = TITLE + METRICS["files_path"] + 8 + index * METRICS["files_row"] + METRICS["files_row"] / 2
        return at(self.rect("files"), 22 + depth * METRICS["files_indent"] + 30, dy)

    def _list_point(self, index: int) -> tuple[float, float]:
        dy = TITLE + METRICS["files_path"] + 8 + METRICS["files_list_row"] * (index + 1.5)
        return at(self.rect("files"), METRICS["files_tree"] + 80, dy)

    def _entries(self, folder: str, keep: str = "") -> list[dict[str, Any]]:
        """The folder's entries as the list shows them: folders first, at most 17 and a "more" row; ``keep`` (a
        name the walk is heading for) is always among them."""
        dirs, files = self.folders.get(folder, ([], []))
        items: list[dict[str, Any]] = [{"name": name, "kind": "dir"} for name in dirs]
        items += [{"name": name, "kind": "file"} for name in files]
        if len(items) > 18:
            wanted = next((item for item in items if item["name"] == keep), None)
            shown = items[:17]
            if wanted is not None and wanted not in shown:
                shown[-1] = wanted
            items = shown + [{"name": f"{len(items) - 17} more", "kind": "more"}]
        return items

    def _row(self, name: str) -> int:
        names = [item["name"] for item in self.visible]
        return names.index(name) if name in names else min(3, max(0, len(names) - 1))

    def go(self, folder: str, caption: str, keep: str = "") -> None:
        parent = next((number for number, (item, _) in enumerate(self.tree) if item == folder), None)
        if folder not in self.expanded and (parent is not None or folder == ""):
            children = self.folders.get(folder, ([], []))[0][:14]
            depth = 0 if parent is None else self.tree[parent][1] + 1
            rows = [(f"{folder}/{name}" if folder else name, depth) for name in children]
            insert = 0 if parent is None else parent + 1
            self.tree[insert:insert] = rows
            self.expanded.add(folder)
            self.emit("files", "expand", f"The tree opens {folder or 'the project'}: {_plural(len(children), 'folder')}",
                      target=folder, items=children, gap=0.1)
        self.folder = folder
        self.visible = self._entries(folder, keep)
        self.emit("files", "go", caption, target=folder, items=self.visible, gap=0.15)

    def walk_to(self, path: str, why: str) -> None:
        parts = PurePosixPath(path).parts
        for depth in range(1, len(parts)):
            folder = "/".join(parts[:depth])
            if folder == self.folder:
                continue
            if any(item == folder for item, _ in self.tree):
                x, y = self._tree_point(folder)
            else:
                x, y = self._list_point(self._row(parts[depth - 1]))
            dirs, files = self.folders.get(folder, ([], []))
            self.click(x, y, f"Opens the {parts[depth - 1]} folder", f"folder:{folder}")
            self.go(folder, f"Inside {folder}: {_plural(len(dirs), 'folder')} and {_plural(len(files), 'file')}",
                    keep=parts[depth])
        name = parts[-1]
        x, y = self._list_point(self._row(name))
        self.click(x, y, f"Selects {name}: {why}", f"file:{path}")
        self.emit("files", "select", f"{name} is selected", target=path, gap=0.1)

    def files(self) -> None:
        plot = self.plot
        self.ensure("files")
        if not self.tree:
            self.go("", f"The project {plot.design.name}: {_plural(len(self.folders.get('', ([], []))[0]), 'folder')} "
                    "at the top")
            self.read("files", f"Scans the top folders of {plot.design.name}", 4, 9)
        number = self.counts.get("files", 0)
        targets = [(plot.focus.path, f"the module {plot.issue_key} is about"),
                   (plot.test_path, "its tests"), (plot.doc_path, "the document behind it")]
        if number:
            targets = targets[1:] + targets[:1]
        for path, why in targets[:2 if self.left() < 160 else 3]:
            if path not in self.plot.listing and "/" in path:
                continue
            self.walk_to(path, why)
            excerpt = self.excerpt(path)
            self.emit("files", "preview", f"A quick look at the first lines of {PurePosixPath(path).name}",
                      target=path, lines=list(excerpt.lines[:14]), gap=0.3)
            self.previewed.add(path)
            self.read("files", f"Reads the top of {PurePosixPath(path).name} in the preview", 5, 12)

    def files_peek(self) -> bool:
        """Walks into another real folder (sub-folders too) and previews a file there not seen yet."""
        folders = sorted(folder for folder, (_, names) in self.folders.items()
                         if names and any(self._join(folder, name) not in self.previewed for name in names))
        if not folders:
            return False
        folder = self.rng.choice(folders[:80])
        names = [name for name in self.folders[folder][1] if self._join(folder, name) not in self.previewed]
        path = self._join(folder, self.rng.choice(names[:30]))
        self.walk_to(path, "to see what is there")
        self.emit("files", "preview", f"Previews {PurePosixPath(path).name}", target=path,
                  lines=list(self.excerpt(path).lines[:14]), gap=0.3)
        self.previewed.add(path)
        self.read("files", f"Reads {PurePosixPath(path).name} in {folder or 'the project'} for context", 7, 16)
        return True

    @staticmethod
    def _join(folder: str, name: str) -> str:
        return f"{folder}/{name}" if folder else name

    def excerpt(self, path: str) -> Excerpt:
        if path not in self.excerpts:
            self.excerpts[path] = self.source.excerpt(path)
        return self.excerpts[path]

    # ---------------------------------------------------------------------------------------- browser

    def _tab_point(self, index: int) -> tuple[float, float]:
        return at(self.rect("browser"), 8 + index * (METRICS["tab_w"] + 4) + METRICS["tab_w"] / 2,
                  TITLE + METRICS["tab_h"] / 2)

    def open_tab(self, page_id: str, caption: str) -> None:
        self.ensure("browser")
        if page_id in self.tabs:
            if self.active_page != page_id:
                x, y = self._tab_point(self.tabs.index(page_id))
                self.click(x, y, f"Switches to the {self.pages[page_id]['title']} tab", f"tab:{page_id}")
                self.emit("browser", "tab_switch", caption, target=page_id, gap=0.1)
                self.active_page = page_id
            return
        x, y = at(self.rect("browser"), 8 + len(self.tabs) * (METRICS["tab_w"] + 4) + 18,
                  TITLE + METRICS["tab_h"] / 2)
        self.click(x, y, "Opens a new tab", "tab:new")
        page = self.pages[page_id]
        self.typed("browser", "address", page["address"], COMMAND_RATE, f"Types the address {page['address']}",
                   target=page_id)
        self.tabs.append(page_id)
        self.active_page = page_id
        self.emit("browser", "tab_open", caption, target=page_id, page=page, gap=0.4)

    def browser_more(self) -> bool:
        """Opens a page not opened yet, else reads a block of an open page not read yet."""
        unopened = [page_id for page_id in self.pages if page_id not in self.tabs]
        if unopened and (not self.tabs or self.rng.random() < 0.45):
            page = self.pages[unopened[0]]
            self.open_tab(page["id"], f"{page['title']} loads")
            self.read("browser", f"Reads the heading: {page['blocks'][0]['s'][:80]}", 5, 10)
            return True
        choices = [(page_id, index) for page_id in self.tabs for index in range(len(self.pages[page_id]["blocks"]))
                   if index not in self.read_blocks.setdefault(page_id, set())]
        if not choices:
            return False
        page_id, index = self.rng.choice(choices)
        self.open_tab(page_id, f"Back on {self.pages[page_id]['title']}")
        self.read_blocks[page_id].add(index)
        block = self.pages[page_id]["blocks"][index]
        self.emit("browser", "scroll", f"Scrolls {self.pages[page_id]['title']}", target=page_id,
                  value=index, d=0.8)
        self.emit("browser", "highlight", f"Reads: {block['s'][:90]}", target=page_id, value=index,
                  d=self.rng.uniform(8, 20))
        return True

    def browser(self) -> None:
        number = self.counts.get("browser", 0)
        plot = self.plot
        order = {"coding": (("issue", "design"), ("reference", "builds"), ("handbook",)),
                 "general": (("design", "handbook", "reference"), ("issue", "builds"), ("handbook",))}
        rounds = order.get(plot.persona.kind, (("issue", "builds"), ("reference", "handbook"), ("design",)))
        wanted = rounds[number % len(rounds)]
        for page_id in wanted:
            page = self.pages[page_id]
            self.open_tab(page_id, f"{page['title']} loads")
            first = page["blocks"][0]["s"]
            self.read("browser", f"Reads the heading: {first[:80]}", 4, 10)
            for index in sorted(self.rng.sample(range(1, len(page["blocks"])), min(2, len(page["blocks"]) - 1))):
                self.read_blocks.setdefault(page_id, set()).add(index)
                self.emit("browser", "highlight", f"Reads: {page['blocks'][index]['s'][:90]}", target=page_id,
                          value=index, d=self.rng.uniform(4, 11))
        others = [tab for tab in self.tabs if tab != self.active_page]
        if others:
            self.open_tab(others[-1], f"{self.pages[others[-1]]['title']} again, to compare")

    # ---------------------------------------------------------------------------------------- editor

    def _activity_point(self, name: str) -> tuple[float, float]:
        rect = self.rect("editor")
        if name == "settings":
            return at(rect, METRICS["activity"] / 2, rect[3] - METRICS["status"] - 26)
        return at(rect, METRICS["activity"] / 2, TITLE + 22 + ACTIVITY.index(name) * 44)

    def _line_point(self, path: str, line: int) -> tuple[float, float]:
        top = max(0, line - 9)
        dy = TITLE + METRICS["editor_tab_h"] + 8 + (line - 1 - top) * METRICS["line"] + METRICS["line"] / 2
        return at(self.rect("editor"), METRICS["activity"] + METRICS["side"] + METRICS["gutter"] + 120, dy)

    def _editor_tab_point(self, tab: str) -> tuple[float, float]:
        index = self.editor_tabs.index(tab)
        return at(self.rect("editor"), METRICS["activity"] + METRICS["side"] + index * METRICS["editor_tab_w"] + 70,
                  TITLE + METRICS["editor_tab_h"] / 2)

    def show_panel(self, name: str, caption: str) -> None:
        if self.panel == name:
            return
        x, y = self._activity_point(name)
        self.click(x, y, caption, f"activity:{name}")
        self.panel = name
        self.emit("editor", "panel", f"The {name} panel opens", target=name, value=name, gap=0.1)

    def open_file(self, path: str, caption: str, new: bool = False) -> None:
        self.ensure("editor")
        if path in self.editor_tabs:
            if self.active_tab != path:
                x, y = self._editor_tab_point(path)
                self.click(x, y, f"Switches to the {PurePosixPath(path).name} tab", f"etab:{path}")
                self.emit("editor", "tab_switch", caption, target=path, gap=0.1)
                self.active_tab = path
            return
        self.show_panel("explorer", "Opens the explorer")
        x, y = at(self.rect("editor"), METRICS["activity"] + 90, TITLE + 40 + self.rng.randint(2, 14) * 24)
        self.click(x, y, f"Finds {PurePosixPath(path).name} in the explorer", f"explorer:{path}")
        excerpt = self.excerpt(path) if not new else Excerpt(path, ("",), 1, "new", language_of(path))
        lines = list(excerpt.lines)
        self.buffers[path] = list(lines)
        self.originals[path] = len(lines)
        self.editor_tabs.append(path)
        self.active_tab = path
        self.emit("editor", "open_file", caption, target=path, lines=lines, total=excerpt.total,
                  source=excerpt.source, language=excerpt.language, gap=0.25)

    def goto(self, path: str, line: int, caption: str) -> None:
        line = max(1, min(line, len(self.buffers.get(path, [""]))))
        x, y = self._line_point(path, line)
        self.emit("editor", "goto", caption, target=path, line=line, d=0.5)
        self.click(x, y, f"Puts the caret on line {line}", f"line:{path}:{line}")

    def type_block(self, path: str, after: int, lines: list[str], caption: str, rate: float = CODE_RATE) -> int:
        """Types ``lines`` after line ``after`` of ``path``; returns the last line typed."""
        text = "\n".join(lines)
        self.typed("editor", "type", text, rate, caption, target=path, line=after)
        self.buffers[path][after:after] = lines
        return after + len(lines)

    def save(self, path: str) -> None:
        self.emit("editor", "save", f"Saves {PurePosixPath(path).name}", target=path, gap=0.5)

    def _def_line(self, path: str) -> int:
        lines = self.buffers.get(path, [])
        found = [number + 1 for number, line in enumerate(lines)
                 if line.startswith(("def ", "class ", "async def ", "function ", "export "))]
        if self.plot.function:
            named = [number + 1 for number, line in enumerate(lines) if f"def {self.plot.function}(" in line]
            if named:
                return named[0]
        return found[len(found) // 2] if found else min(12, len(lines))

    def insertion_after(self, path: str) -> int:
        """Where a new top-level function goes: after the block before the excerpt's last top-level definition, so it
        lands between two definitions and not inside one."""
        lines = self.buffers[path]
        tops = [number for number, line in enumerate(lines) if line.startswith(("def ", "class ", "@", "async def "))]
        if len(tops) < 2:
            return len(lines)
        index = tops[-1]
        while index > 0 and (not lines[index - 1].strip() or lines[index - 1].startswith("@")):
            index -= 1
        return index

    def stop_line(self, path: str, after: int, last: int) -> int:
        """The typed line with the draft's stray full stop (the one the first test run fails on)."""
        lines = self.buffers[path]
        return next((number + 1 for number in range(after, min(last, len(lines)))
                     if "nothing to report." in lines[number]), last)

    def editor_glance(self) -> bool:
        """Reads a definition not read yet in an open file; then opens a module the focus module imports."""
        files = [tab for tab in self.editor_tabs if not tab.startswith("@")]
        choices = []
        for tab in files:
            seen = self.visited.setdefault(tab, set())
            for number, line in enumerate(self.buffers[tab]):
                name = _definition(line)
                if name and number not in seen:
                    choices.append((tab, number, name))
        if choices:
            tab, number, name = self.rng.choice(choices)
            self.visited[tab].add(number)
            self.open_file(tab, f"Back to {PurePosixPath(tab).name}")
            self.emit("editor", "goto", f"Scrolls to {name} in {PurePosixPath(tab).name}", target=tab,
                      line=number + 1, d=0.6)
            self.read("editor", f"Reads {name}: {self.buffers[tab][number].strip()[:70]}", 12, 32, target=tab)
            return True
        neighbours = [self.module_paths[name] for name in self.plot.focus.imports
                      if self.module_paths.get(name) and self.module_paths[name] not in self.buffers]
        if neighbours:
            path = neighbours[0]
            self.open_file(path, f"Opens {PurePosixPath(path).name}, which {self.plot.stem} imports")
            self.read("editor", f"Reads how {PurePosixPath(path).stem} is used from {self.plot.stem}", 10, 24)
            return True
        return False

    def editor(self) -> None:
        number = self.counts.get("editor", 0)
        kind = self.plot.persona.kind
        modes = {"coding": ("read", "change", "fix"), "general": ("note", "read"), "staff": ("review", "fix")}
        mode = modes.get(kind, ("read",))[min(number, len(modes.get(kind, ("read",))) - 1)]
        getattr(self, f"editor_{mode}")()

    def editor_read(self) -> None:
        plot = self.plot
        path = plot.focus.path
        self.open_file(path, f"Opens {PurePosixPath(path).name} ({plot.focus.lines} lines) at version "
                       f"{plot.design.version.short}" + (" from git" if self.excerpt(path).source == "git" else ""))
        self.read("editor", f"Reads the module docstring: {(plot.focus.doc or plot.focus.id)[:80]}", 5, 12)
        line = self._def_line(path)
        self.goto(path, line, f"Jumps to {plot.function}, the function the issue is about")
        self.read("editor", f"Reads {plot.function} line by line", 20, 45)
        if plot.focus.classes:
            self.read("editor", f"Notes the classes nearby: {', '.join(plot.focus.classes[:3])}", 5, 10)

    def editor_change(self) -> None:
        plot = self.plot
        path = plot.focus.path
        self.open_file(path, f"Back in {PurePosixPath(path).name}")
        after = self.insertion_after(path)
        self.goto(path, after, "Finds a quiet place between two functions for the new one")
        lines = story.change_lines(plot, draft=True)
        head, body = lines[:3], lines[3:]
        last = self.type_block(path, after, head, f"Types the signature of {plot.helper}")
        last = self.type_block(path, last, body[:1], "Writes the docstring in one plain sentence", PROSE_RATE)
        last = self.type_block(path, last, body[1:], "Writes the body: nothing to report, or the result")
        plot.notes["stop_line"] = self.stop_line(path, after, last)
        self.save(path)
        test = plot.test_path
        self.open_file(test, f"Opens the tests in {PurePosixPath(test).name}", new=test not in plot.listing)
        end = len(self.buffers[test])
        self.goto(test, end, "Goes to the end of the test file")
        added = story.added_test_lines(plot)
        plot.notes["test_line"] = end + len(added) - 1
        self.type_block(test, end, added, f"Types a test for {plot.helper}")
        self.save(test)

    def editor_fix(self) -> None:
        plot = self.plot
        path = plot.focus.path
        if path not in self.buffers:
            self.editor_review()
        self.open_file(path, f"Back to {PurePosixPath(path).name} to fix what the test found")
        line = plot.notes.get("stop_line", self._def_line(path))
        self.goto(path, line, "Goes to the line the failure points at")
        old = self.buffers[path][line - 1]
        new = old.replace("nothing to report.", "nothing to report")
        self.emit("editor", "replace", "Removes the stray full stop at the end of the message", target=path,
                  line=line, text=new, old=old, d=2.2)
        self.buffers[path][line - 1] = new
        self.save(path)
        plot.notes["fixed"] = True
        self.read("editor", "Reads the function once more, top to bottom", 5, 12)

    def editor_review(self) -> None:
        """A staff agent reviews the coding agent's change (the draft already on the branch) and adds a test."""
        plot = self.plot
        path = plot.focus.path
        self.open_file(path, f"Opens {PurePosixPath(path).name} on the coding agent's branch")
        after = self.insertion_after(path)
        lines = story.change_lines(plot, draft=True)
        self.buffers[path][after:after] = lines
        self.emit("editor", "insert", f"The branch's change: {plot.helper}, {len(lines)} new lines", target=path,
                  line=after, lines=lines, gap=0.2)
        plot.notes["stop_line"] = self.stop_line(path, after, after + len(lines))
        self.goto(path, after + 3, f"Reads the new function {plot.helper}")
        self.read("editor", f"Checks {plot.helper} against the issue: one plain line", 8, 18)
        test = plot.test_path
        self.open_file(test, f"Opens {PurePosixPath(test).name} to add a test", new=test not in plot.listing)
        end = len(self.buffers[test])
        self.goto(test, end, "Goes to the end of the test file")
        added = story.added_test_lines(plot)
        plot.notes["test_line"] = end + len(added) - 1
        self.type_block(test, end, added, f"Types a test for {plot.helper}, as a {plot.persona.title.lower()} would")
        self.save(test)

    def editor_note(self) -> None:
        plot = self.plot
        stem = plot.component.name if plot.component else plot.stem
        path = f"docs/notes/{stem.replace('/', '-')}-design-note.md"
        plot.notes["note_path"] = path
        self.open_file(path, f"Starts a new file: {path}", new=True)
        lines = story.note_lines(plot)
        last = 0
        for start in range(0, len(lines), 4):
            chunk = lines[start:start + 4]
            words = next((line for line in chunk if line.strip()), "")
            last = self.type_block(path, last, chunk, f"Writes: {words[:70]}" if words else "Leaves a blank line",
                                   PROSE_RATE)
        self.save(path)

    # ---------------------------------------------------------------------------------------- tools

    def extensions(self) -> None:
        plot = self.plot
        self.ensure("editor")
        self.show_panel("extensions", "Opens the extensions panel")
        rows = story.extension_list(plot)
        self.emit("editor", "ext_list", f"{len(rows)} extensions installed, {sum(r['enabled'] for r in rows)} enabled",
                  items=rows, gap=0.3)
        self.read("editor", "Scans the list of extensions", 4, 9)
        detail = story.extension_detail(plot)
        index = next(number for number, row in enumerate(rows) if row["id"] == detail["id"])
        x, y = at(self.rect("editor"), METRICS["activity"] + 110, TITLE + 40 + index * 44 + 22)
        self.click(x, y, f"Opens {detail['name']} by {detail['publisher']}", f"ext:{detail['id']}")
        tab = f"@ext:{detail['id']}"
        if tab not in self.editor_tabs:
            self.editor_tabs.append(tab)
        self.emit("editor", "ext_open", f"{detail['name']} {detail['version']}: {detail['description']}",
                  target=detail["id"], detail=detail, gap=0.3)
        self.read("editor", f"Reads its properties: activates on {', '.join(detail['activation'])}", 6, 12)
        self.read("editor", f"{detail['commands']} commands, {detail['keybindings']} key bindings, "
                  f"{len(detail['settings'])} settings", 4, 9)
        for number, setting in enumerate(detail["settings"]):
            if setting["new"] == setting["value"]:
                continue
            x, y = at(self.rect("editor"), self.rect("editor")[2] - 160, TITLE + 250 + number * 62)
            self.click(x, y, f"Changes {setting['key']}: {setting['desc']}", f"extset:{setting['key']}")
            self.emit("editor", "ext_setting", f"{setting['key']} is now {setting['new']}", target=detail["id"],
                      key=setting["key"], value=setting["new"], gap=0.15)
            if self.left() < 40:
                break
        self.show_panel("explorer", "Back to the explorer")

    def editor_settings(self) -> None:
        self.ensure("editor")
        x, y = self._activity_point("settings")
        self.click(x, y, "Opens the editor settings", "activity:settings")
        items = story.editor_settings(self.plot)
        if "@settings" not in self.editor_tabs:
            self.editor_tabs.append("@settings")
        self.emit("editor", "settings_open", f"Settings: {len(items)} options for the code editor", items=items,
                  gap=0.3)
        self.read("editor", "Reads the settings page", 4, 9)
        for number, item in enumerate(items):
            if item["new"] == item["value"]:
                continue
            x, y = at(self.rect("editor"), self.rect("editor")[2] - 170, TITLE + 110 + number * 56)
            self.click(x, y, f"{item['label']}: {item['desc']}", f"eset:{item['key']}")
            self.emit("editor", "setting", f"{item['label']} is now {item['new']}", key=item["key"], value=item["new"],
                      gap=0.15)
            self.read("editor", f"Checks how {item['label'].lower()} looks", 2, 5)

    def terminal(self) -> None:
        plot = self.plot
        self.ensure("terminal")
        if plot.persona.kind == "general":
            self.terminal_report()
            return
        failing = "stop_line" in plot.notes and not plot.notes.get("fixed") and not plot.notes.get("failed")
        command = story.runner_command(plot)
        self.typed("terminal", "run", command, COMMAND_RATE, f"Runs the tests: {command}")
        count = self.rng.randint(9, 34)
        seconds = self.rng.uniform(0.6, 3.5)
        output = story.runner_output(plot, failing, count, seconds)
        self.emit("terminal", "output", "One test fails" if failing else f"{count} passed", lines=output,
                  d=min(12.0, 1.0 + seconds * 2), gap=0.3)
        if failing:
            plot.notes["failed"] = True
            self.read("terminal", "Reads the failure: a stray full stop at the end of the message", 6, 14)
        else:
            self.read("terminal", "Reads the summary line: all green", 3, 7)
            if plot.notes.get("fixed") and self.left() > 60:
                command = story.suite_command(plot)
                self.typed("terminal", "run", command, COMMAND_RATE, "Runs the wider set before committing")
                self.emit("terminal", "output", "The wider run passes", lines=story.suite_output(plot, self.rng),
                          d=self.rng.uniform(6, 14), gap=0.3)
        self.move("terminal", self.rng.randint(-40, 20), self.rng.randint(-20, 10),
                  "Nudges the terminal out of the way of the code")

    def terminal_report(self) -> None:
        plot = self.plot
        path = plot.notes.get("note_path", plot.doc_path)
        command = f"wc -w {path}"
        self.typed("terminal", "run", command, COMMAND_RATE, f"Counts the words in {PurePosixPath(path).name}")
        words = sum(len(line.split()) for line in self.buffers.get(path, ["x"] * 40))
        self.emit("terminal", "output", f"{words} words", lines=[f"{words} {path}"], d=0.4, gap=0.2)
        command = "git log --oneline -3"
        self.typed("terminal", "run", command, COMMAND_RATE, "Checks the last commits on the branch")
        self.emit("terminal", "output", "The last three commits", lines=self.log_lines(), d=0.4, gap=0.2)

    def log_lines(self) -> list[str]:
        version = self.plot.design.version
        lines = [f"{self.committed} {story.commit_message(self.plot)}"] if self.committed else []
        return [*lines, f"{version.short} {version.subject}"]

    def terminal_more(self) -> bool:
        """Another command, each once: the status, the diff summary, the history, a folder listing, a nearby test."""
        plot = self.plot
        changed = [path for path, lines in self.buffers.items() if len(lines) != self.originals.get(path)]
        folder = str(PurePosixPath(plot.focus.path).parent)
        tests = [path for path in plot.listing if PurePosixPath(path).name.startswith("test_")
                 and path != plot.test_path]
        commands: list[tuple[str, str, list[str]]] = [
            ("git status --short", "Checks what has changed",
             [f" M {path}" if path in plot.listing else f"?? {path}" for path in changed] or ["(clean)"]),
            ("git diff --stat", "Sizes up the change",
             [f" {path} | {len(self.buffers[path]) - self.originals[path]} +" for path in changed] or ["(no diff)"]),
            ("git log --oneline -3", "Looks at the last commits", self.log_lines()),
            (f"ls {folder}", f"Lists {folder}", [name for name in self.folders.get(folder, ([], []))[1][:24]])]
        if tests and self.neighbours < 2:
            other = tests[self.rng.randrange(len(tests))]
            count = self.rng.randint(5, 30)
            commands.append((f"python -m pytest -q {other}", f"Runs a neighbouring test file, {PurePosixPath(other).name}",
                             [f"{'.' * count:<64}[100%]", f"{count} passed in {self.rng.uniform(0.4, 4):.2f}s"]))
        fresh = [command for command in commands if command[0] not in self.ran]
        if not fresh:
            return False
        command, caption, output = fresh[0]
        self.ran.add(command)
        self.neighbours += command.startswith("python -m pytest")
        self.typed("terminal", "run", command, COMMAND_RATE, caption)
        self.emit("terminal", "output", f"{_plural(len(output), 'line')} of output", lines=output, d=0.4, gap=0.2)
        self.read("terminal", "Reads the output", 5, 12)
        return True

    # ---------------------------------------------------------------------------------------- chat

    def chat(self) -> None:
        plot = self.plot
        number = self.counts.get("chat", 0)
        self.ensure("chat")
        company = plot.company
        self.ambient = 0
        if not self.channel_open:
            members = [person.id for person in company.roster]
            self.emit("chat", "channel", f"The #{plot.stem}-build channel in {company.chat}",
                      target=f"{plot.stem}-build", items=members, gap=0.3)
            self.channel_open = True
        for person_id, text in story.chat_lines(plot, number):
            if self.left() < 15:
                break
            if person_id == plot.persona.id:
                rect = self.rect("chat")
                x, y = at(rect, rect[2] / 2, rect[3] - METRICS["chat_input"] / 2)
                self.click(x, y, "Clicks into the message box", "chat:input")
                self.typed("chat", "compose", text, PROSE_RATE, "Types a reply")
                self.emit("chat", "send", f"Sends: {text[:80]}", text=text, source=person_id, gap=0.4)
            else:
                person = company.person(person_id)
                self.emit("chat", "typing", f"{person.name} is typing", source=person_id, d=self.rng.uniform(2, 5))
                self.emit("chat", "message", f"{person.name}, {person.title.lower()}: {text[:80]}", text=text,
                          source=person_id, gap=0.1)
                self.read("chat", f"Reads {person.name.split()[0]}'s message", 3, 7)

    def chat_more(self) -> bool:
        """At most two passing messages per chat scene from the rest of the office."""
        if self.ambient >= 2:
            return False
        self.ambient += 1
        company = self.plot.company
        others = [person for person in company.roster if person.id != self.plot.persona.id]
        person = self.rng.choice(others)
        text = self.rng.choice((
            "Lunch on the terrace at 12:30, anyone?", "The build queue is clear again.",
            f"Reminder: {company.office.city} office demo on Friday.", "The coffee machine on 4 is fixed.",
            "I moved the review to 15:30.", f"New photos from the {company.hardware} pilot are in the handbook."))
        self.emit("chat", "typing", f"{person.name} is typing", source=person.id, d=self.rng.uniform(2, 4))
        self.emit("chat", "message", f"{person.name}: {text}", text=text, source=person.id, gap=0.1)
        self.read("chat", "Glances at the message and goes on", 3, 8)
        return True

    # ---------------------------------------------------------------------------------------- system settings

    def system_settings(self) -> None:
        self.ensure("settings")
        panes = story.system_panes()
        rect = self.rect("settings")
        changes: dict[str, list[tuple[str, int | bool]]] = {
            "display": [("brightness", 64)], "night_light": [("night_light", True), ("warmth", 58)],
            "notifications": [("focus", True)]}
        for index, pane in enumerate(panes):
            if pane["id"] not in changes and self.left() < 120:
                continue
            x, y = at(rect, METRICS["settings_side"] / 2, TITLE + 20 + index * METRICS["settings_row"])
            self.click(x, y, f"Opens {pane['title']}", f"pane:{pane['id']}")
            self.emit("settings", "pane", f"{pane['title']} settings", target=pane["id"], items=pane["controls"],
                      gap=0.2)
            for key, value in changes.get(pane["id"], []):
                row = next(number for number, control in enumerate(pane["controls"]) if control["key"] == key)
                x, y = at(rect, rect[2] - 90, TITLE + 70 + row * METRICS["control_row"])
                label = next(control["label"] for control in pane["controls"] if control["key"] == key)
                self.click(x, y, f"Reaches for {label}", f"control:{key}")
                why = {"brightness": "the afternoon light is softer", "night_light": "evening is coming",
                       "warmth": "warmer for the evening", "focus": "an hour of quiet work"}.get(key, "")
                self.emit("settings", "set", f"{label}: {value}" + (f", {why}" if why else ""), target=pane["id"],
                          key=key, value=value, d=1.0 if isinstance(value, int) and not isinstance(value, bool)
                          else 0.2, gap=0.1)
            self.read("settings", f"Looks over the {pane['title'].lower()} settings", 2, 6)
        self.close("settings", "Closes Settings")

    # ---------------------------------------------------------------------------------------- commit

    def commit(self) -> None:
        plot = self.plot
        self.ensure("editor")
        self.show_panel("changes", "Opens the changes panel: the version control built into the editor")
        changed = [{"path": path, "added": len(lines) - self.originals.get(path, len(lines)),
                    "new": path not in plot.listing}
                   for path, lines in self.buffers.items() if len(lines) != self.originals.get(path, len(lines))
                   or path not in plot.listing]
        if not changed:
            changed = [{"path": plot.focus.path, "added": 1, "new": False}]
        self.emit("editor", "changes", f"{len(changed)} changed files", items=changed, gap=0.2)
        self.read("editor", "Reviews the diff once more before committing", 6, 14)
        x, y = at(self.rect("editor"), METRICS["activity"] + 200, TITLE + 40 + 12)
        self.click(x, y, "Stages every change", "changes:stage")
        self.emit("editor", "stage", f"Stages {len(changed)} files", items=[item["path"] for item in changed], gap=0.1)
        x, y = at(self.rect("editor"), METRICS["activity"] + 120, TITLE + 70)
        self.click(x, y, "Clicks into the commit message box", "changes:message")
        message = story.commit_message(plot)
        self.typed("editor", "commit_message", message, PROSE_RATE, "Writes the commit message in the project's style")
        digest = hashlib.sha1(f"{plot.design.version.commit}|{message}|{plot.persona.id}".encode()).hexdigest()[:7]
        x, y = at(self.rect("editor"), METRICS["activity"] + 120, TITLE + 132)
        self.click(x, y, "Commits", "changes:commit")
        self.committed = digest
        self.emit("editor", "commit", f"Committed {digest}: {message}", value=digest, text=message,
                  parent=plot.design.version.short, gap=0.3)
        self.emit("os", "notify", f"A banner: commit {digest} is on the branch", text=f"{digest} {message}",
                  target="version control", gap=0.5)
        if "terminal" in self.windows and self.left() > 40:
            self.ensure("terminal")
            self.typed("terminal", "run", "git log --oneline -2", COMMAND_RATE, "Looks at the history: the new commit "
                       "on top of the version")
            self.emit("terminal", "output", "The new commit sits on the version", lines=self.log_lines(), d=0.3,
                      gap=0.2)
        self.show_panel("explorer", "Back to the explorer")

    # ---------------------------------------------------------------------------------------- dashboard

    def dashboard(self) -> None:
        plot = self.plot
        number = self.counts.get("dashboard", 0)
        self.ensure("dashboard")
        quarter = plot.quarter
        views = (("plan", f"The five-year plan: 20 quarters, three tracks, {quarter['label']} marked (a projection)"),
                 ("growth", f"Projected size of {plot.design.name}: from {quarter['size']['lines']:,} lines"),
                 ("staff", "Projected staffing per track and quarter"))
        first, second = views[number % 3], views[(number + 1) % 3]
        for view, caption in (first, second):
            self.emit("dashboard", "view", caption, target=view, value=view, gap=0.6)
            self.read("dashboard", f"Reads the {view} view", 5, 12)
        self.emit("dashboard", "highlight", f"{quarter['label']}: software {quarter['tracks']['software']['phase']}, "
                  f"hardware {quarter['tracks']['hardware']['phase']}, operations "
                  f"{quarter['tracks']['operations']['phase']}", target=f"q{quarter['n']}", value=quarter["n"])
        self.read("dashboard", "Thinks about where today's change sits in the five years", 6, 14)
        if number == 0:
            for track in ("software", "hardware", "operations"):
                staff = quarter["staff"][track]
                self.emit("dashboard", "highlight", f"The {track} track now: {quarter['tracks'][track]['phase']}, "
                          f"{staff} people (projected)", target=f"q{quarter['n']}", value=quarter["n"], track=track)
                self.read("dashboard", f"Reads the {track} row across the five years", 5, 12)

    def dashboard_more(self) -> bool:
        """Points at the next milestones of the plan, one at a time."""
        milestones = self.plot.notes.get("milestones", [])
        if self.milestone >= len(milestones):
            return False
        item = milestones[self.milestone]
        self.milestone += 1
        label = f"Y{(item['quarter'] - 1) // 4 + 1} Q{(item['quarter'] - 1) % 4 + 1}"
        self.emit("dashboard", "highlight", f"{label}: {item['track']} milestone {item['name']} (projected)",
                  target=f"q{item['quarter']}", value=item["quarter"], track=item["track"])
        self.read("dashboard", f"Thinks about what {item['name']} needs from today's work", 8, 18)
        return True

    def extensions_more(self) -> bool:
        detail = story.extension_detail(self.plot)
        if self.ext_read >= len(detail["settings"]):
            return False
        setting = detail["settings"][self.ext_read]
        self.ext_read += 1
        self.read("editor", f"Reads the setting {setting['key']} ({setting['type']}, default {setting['default']}): "
                  f"{setting['desc']}", 6, 14)
        return True

    # ---------------------------------------------------------------------------------------- wrap-up

    def wrapup(self) -> None:
        plot = self.plot
        for app in list(reversed(self.order)):
            if self.left() < 20:
                break
            self.close(app, f"Closes {LABELS[app]}")
        self.emit("os", "notify", "The evening summary", target="summary", text=(
            f"{plot.issue_key}: {'committed ' + self.committed if self.committed else 'in progress'} · tests green"),
            gap=0.8)
        self.emit("os", "end", f"{plot.persona.name} locks the screen; the city lights are on in "
                  f"{plot.company.office.city}", d=max(3.0, min(8.0, self.left() - 1.0)), gap=1.0)
