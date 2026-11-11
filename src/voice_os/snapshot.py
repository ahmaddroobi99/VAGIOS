"""What Voice OS saw of the desktop at one moment, and whether that still holds (Phase 8 M8.2, REQ-P8-001.4).

A ContextSnapshot is the application and window in use (its id, pid and plain title), the focused element, the
browser tab and its address, the selected text, the project and task in hand, when it was taken, and where each field
came from (voice_os.contracts.observe_context gives the window and the tab). It is observation only: it is never part
of an approval, a grant or a target's identity. What a step acts on is bound and checked by voice_os.targets.

Freshness. A cached snapshot is reused only while it is young enough for the step's tier (REUSE_SECONDS: 3 s at tier
0, 1.5 s at tier 1); a step at tier 2 or 3 never reuses one. Before such a step is asked about (or run, when it needs
no question), the runtime takes a snapshot of what the person sees; inside the step's worker, after targets.changed
and immediately before the capability runs, it observes again and compares (drift). A difference refuses the step
with STALE_LINE: freshness only ever adds a refusal, it never lets through a step that the target check, the policy
gate or the approval would stop.

What drift compares: the window in use by its id, pid and kind (read before and not readable now is a change, not
"nothing changed"); with ``page``, also what it shows, by the plain title (the unsaved mark that comes and goes does not
count, REQ-P8-001.5) and, when the Firefox add-on reported the tab both times, by the tab id and address
(REQ-P8-001.6).

Which steps (voice_os.runtime): every tier 2 or 3 step except one that acts on a window or tab (WINDOW_KINDS). Such a
step's window is bound when it is asked and checked again by targets.changed, whose identity already holds the plain
title and the add-on's tab, and by the capability's own check of the window in use; both refuse naming the window
("... is no longer the window in use, so I pressed nothing"), which says more than STALE_LINE. Every other step
(a project, file, folder, app or job) is refused when the window in use changed, but not when only that window's title
did: pages finish loading and terminals retitle themselves while an approval waits, and that window is not what the
step acts on.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from voice_os.contracts import STALE_CONTEXT, DesktopContext, observe_context

# The audit evidence and the spoken line of a step refused because what Voice OS saw is out of date.
STALE = STALE_CONTEXT
STALE_LINE = "What I saw is out of date; say it again."
# How old a cached snapshot may be for a step of each tier to use it (REQ-P8-001.4); no tier 2 or 3 step uses one.
REUSE_SECONDS = {0: 3.0, 1: 1.5}
# The target kinds whose freshness is their bound target's (targets.changed), not the snapshot's.
WINDOW_KINDS = frozenset({"window", "tab"})
# The longest a checkpoint's evidence or a produced value is kept (REQ-P8-003.8).
KEEP_CHARS = 300


@dataclass(frozen=True)
class ContextSnapshot:
    """The desktop as observed at ``captured_at`` (the runtime's clock), with the source of every field:
    "window_manager", "bridge", "title", "atspi", "request" (read because the person asked), "store", or "none" for a
    field not read, whose value is then None or ""."""

    captured_at: float
    # The window in use: its kind (voice_os.dictation.classify, "browser", "editor", "terminal", ...) and name.
    application: str = ""
    app_label: str = ""
    window_id: int | None = None
    pid: int | None = None
    title: str = ""
    focused: str | None = None
    # The tab a browser window shows: the add-on's tab id and the address as voice_os.pagecontrol.source_link keeps it.
    tab_id: int | None = None
    url: str = ""
    selection: str | None = None
    project: str = ""
    task_id: str = ""
    sources: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))

    @staticmethod
    def of(context: DesktopContext, *, focused: str | None = None, focused_source: str = "none",
           selection: str | None = None, selection_source: str = "none") -> ContextSnapshot:
        """The snapshot of one observe_context, with the focused element and selection when they were read."""
        sources = {**context.sources, "focused": focused_source, "selection": selection_source}
        tab = context.tab
        return ContextSnapshot(
            captured_at=context.captured_at, application=context.window.app_kind, app_label=context.window.name,
            window_id=context.window.window_id, pid=context.window.pid, title=context.window.title, focused=focused,
            tab_id=tab.tab_id if tab is not None else None, url=tab.url if tab is not None else "",
            selection=selection, project=context.project, task_id=context.task_id, sources=sources)

    def fresh(self, now: float, max_age: float) -> bool:
        return now - self.captured_at <= max_age

    def read(self) -> bool:
        """Whether the window in use could be read at all."""
        return self.sources.get("window", "none") != "none"

    def produced(self) -> dict[str, str]:
        """What a checkpoint keeps of the state a step left: the window's kind and plain title, its id and the
        address, each at most KEEP_CHARS characters; nothing for a window that was not read."""
        if not self.read():
            return {}
        values = {"app": self.application, "title": self.title, "url": self.url,
                  "window_id": "" if self.window_id is None else str(self.window_id)}
        return {key: value[:KEEP_CHARS] for key, value in values.items() if value}


def _optional(read: Callable[[], str | None] | None, source: str) -> tuple[str | None, str]:
    if read is None:
        return None, "none"
    try:
        value = read()
    except Exception:
        return None, "none"
    return (value, source) if isinstance(value, str) else (None, "none")


def take(desktop: Any, *, bridge: Any = None, project: str = "", task_id: str = "",
         clock: Callable[[], float] = time.monotonic, focus: Callable[[], str | None] | None = None,
         selection: Callable[[], str | None] | None = None) -> ContextSnapshot:
    """A snapshot now: the window and tab (observe_context, with the add-on when ``bridge`` is given), and the
    focused element and selection only through the readers given (AT-SPI, and the person's own request): neither is
    read otherwise (REQ-P8-001.3, PHASE8_ARCHITECTURE R8). A reader that fails leaves its field unread."""
    context = observe_context(desktop, bridge=bridge, project=project, task_id=task_id, clock=clock)
    focused, focused_source = _optional(focus, "atspi")
    selected, selection_source = _optional(selection, "request")
    return ContextSnapshot.of(context, focused=focused, focused_source=focused_source, selection=selected,
                              selection_source=selection_source)


def usable(snapshot: ContextSnapshot | None, tier: int, now: float) -> bool:
    """Whether a cached snapshot may stand for the desktop now, for a step of ``tier`` (REQ-P8-001.4)."""
    limit = REUSE_SECONDS.get(tier)
    return snapshot is not None and limit is not None and snapshot.fresh(now, limit)


def drift(seen: ContextSnapshot, now: ContextSnapshot, *, page: bool = True) -> str:
    """What changed between what was seen and what is seen now: "window" (another window, process or kind, or no
    window readable now), "page" (with ``page``: the same window shows another document, tab or address), or "" for
    no change. Two snapshots that could read no window both times are no change: nothing was seen to go out of date;
    a window read now that was not before is a change."""
    if not seen.read():
        return "window" if now.read() else ""
    if not now.read() or (seen.window_id, seen.pid, seen.application) != (now.window_id, now.pid, now.application):
        return "window"
    if not page:
        return ""
    if seen.title != now.title:
        return "page"
    bridged = seen.sources.get("tab") == "bridge" and now.sources.get("tab") == "bridge"
    if bridged and (seen.tab_id, seen.url) != (now.tab_id, now.url):
        return "page"
    return ""
