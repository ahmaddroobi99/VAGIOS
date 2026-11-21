"""The pages other packages plug into the console (docs/aios/GENERAL_OS_DESIGN.md §3, "Apps").

An app is a module named in APPS that defines:

- ``NAME: str`` — its URL segment: lower-case letters, digits and ``-``, starting with a letter, at most 32 characters,
  not one of the console's own segments (RESERVED);
- ``TITLE: str`` — the name shown in the console's navigation;
- ``STATIC: Path`` — a folder with its ``index.html`` and the CSS and JavaScript it loads; served at ``/apps/<NAME>/``;
- ``ROUTES: Mapping[str, Handler]`` — each served at ``/api/<NAME>/<route>``; a route is one or more segments of
  letters, digits, ``_`` and ``-`` separated by ``/``. A Handler takes the query arguments (the last value of each)
  and returns ``(status, content type, body)``;
- optionally ``routes_for(state: Path) -> Mapping[str, Handler]`` — the same routes over another state folder. The
  console calls it with the folder it was started on (``voice-os console --state DIR``), so an app reads and writes
  the same state as the console; without it, ``ROUTES`` is used as it is.

A module that cannot be imported, or whose names are missing or of the wrong kind, is listed as unavailable with the
reason, and the console runs without it. Loading only imports the module: an app does its work when a route is asked.
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType, ModuleType

Handler = Callable[[Mapping[str, str]], tuple[int, str, bytes]]

APPS: tuple[str, ...] = ("voice_os.studio.web", "voice_os.theater.web")
# The console's own segments under /api/ and /, which no app may take.
RESERVED = frozenset({"apps", "live", "dashboard", "capabilities", "health", "info", "static", "api"})
NAME = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
ROUTE = re.compile(r"^[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*$")
_NO_ROUTES: Mapping[str, Handler] = MappingProxyType({})


@dataclass(frozen=True)
class App:
    """One app as loaded: what it serves, or why it is unavailable (``error``)."""

    module: str
    name: str
    title: str
    static: Path | None = None
    routes: Mapping[str, Handler] = field(default=_NO_ROUTES)
    error: str = ""

    @property
    def available(self) -> bool:
        return not self.error

    def describe(self) -> dict[str, object]:
        """What the page lists: name, title, whether it is available and why not, its routes."""
        return {"module": self.module, "name": self.name, "title": self.title, "available": self.available,
                "error": self.error, "routes": sorted(self.routes), "has_page": self.static is not None}


def _fallback_name(module: str) -> str:
    """The name shown for an app that did not load: "studio" for voice_os.studio.web."""
    parts = [part for part in module.split(".") if part not in {"voice_os", "web"}]
    return (parts[-1] if parts else module).lower()


def _unavailable(module: str, problem: str) -> App:
    name = _fallback_name(module)
    return App(module=module, name=name, title=name.capitalize(), error=problem[:400])


def check(module: str, loaded: ModuleType, taken: set[str], state: Path | None = None) -> App:
    """The app the imported module defines, or an unavailable one naming the first thing wrong with it. With
    ``state`` and a callable ``routes_for``, the routes are the ones it builds over that state folder."""
    name = getattr(loaded, "NAME", None)
    title = getattr(loaded, "TITLE", None)
    static = getattr(loaded, "STATIC", None)
    routes = getattr(loaded, "ROUTES", None)
    factory = getattr(loaded, "routes_for", None)
    if state is not None and callable(factory):
        try:
            routes = factory(state)
        except Exception as exc:  # noqa: BLE001 - an app that cannot build its routes is unavailable, never raised
            return _unavailable(module, f"routes_for failed: {type(exc).__name__}: {exc}")
    if not isinstance(name, str) or not NAME.match(name):
        return _unavailable(module, "NAME must be lower-case letters, digits and '-', starting with a letter")
    if name in RESERVED or name in taken:
        return _unavailable(module, f"the name {name!r} is taken")
    if not isinstance(title, str) or not title.strip():
        return _unavailable(module, "TITLE must be a non-empty string")
    if static is not None and not (isinstance(static, Path) and static.is_dir()):
        return _unavailable(module, "STATIC must be an existing folder")
    if not isinstance(routes, Mapping):
        return _unavailable(module, "ROUTES must be a mapping of route to handler")
    for route, handler in routes.items():
        if not isinstance(route, str) or not ROUTE.match(route):
            return _unavailable(module, f"the route {route!r} is not a path of letters, digits, '_' and '-'")
        if not callable(handler):
            return _unavailable(module, f"the handler of {route!r} cannot be called")
    return App(module=module, name=name, title=title.strip()[:60], static=static.resolve() if static else None,
               routes=MappingProxyType(dict(routes)))


def load_apps(modules: Sequence[str] = APPS, state: Path | None = None) -> tuple[App, ...]:
    """Each module in ``modules`` imported and checked, in order, its routes over ``state`` when it can build them
    (``routes_for``); a failure is an unavailable app, never raised."""
    apps: list[App] = []
    taken: set[str] = set()
    for module in modules:
        try:
            loaded = importlib.import_module(module)
        except (Exception, SystemExit) as exc:  # noqa: BLE001 - any failure of an app leaves the console running
            apps.append(_unavailable(module, f"{type(exc).__name__}: {exc}"))
            continue
        app = check(module, loaded, taken, state)
        if app.available:
            taken.add(app.name)
        apps.append(app)
    return tuple(apps)


def find(apps: Sequence[App], name: str) -> App | None:
    """The available app named ``name``."""
    return next((app for app in apps if app.available and app.name == name), None)
