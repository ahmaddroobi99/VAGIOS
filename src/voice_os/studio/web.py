"""The studio as a console app (docs/aios/GENERAL_OS_DESIGN.md §3): the console serves ``STATIC`` at
``/apps/studio/`` and each route of ``ROUTES`` at ``/api/studio/<route>``; a handler takes the query arguments and
returns (status, content type, body).

Routes:

- ``projects``: known projects (the approved roots of voice_os.files) and every project analysed before;
- ``analyze?path=&history=``: analyse a folder and keep its snapshots. The path must name an existing directory
  strictly inside the home folder after resolving every symlink (a link that leads out is refused); the walk never
  follows a symlink, reads files of at most 1 MiB and at most 20,000 files; history is 1 to 20 versions; one analysis
  runs at a time (409 while one is running);
- ``versions?project=``: the index; ``design?project=&version=``: one snapshot (``version`` may be ``latest``);
- ``diff?project=&a=&b=``: the diff of two versions;
- ``svg?project=&version=&kind=architecture|dependencies|classes|sequence|diff`` (with ``component=``, ``module=``,
  ``sequence=``, ``a=`` / ``b=``, ``reduce=0``): a drawing; ``mermaid?…`` the same as Mermaid text.

Errors are JSON ``{"error": …}`` with 400 (a bad argument), 403 (a path outside the home folder), 404 (no such
project, version, component or sequence), 409 (busy) or 500. The studio writes only its own snapshot files.
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from voice_os.paths import STATE
from voice_os.studio import diagrams, gitcmd, scan, store
from voice_os.studio.analyze import ProjectRef
from voice_os.studio.history import analyse

Handler = Callable[[Mapping[str, str]], tuple[int, str, bytes]]
Response = tuple[int, str, bytes]

NAME = "studio"
TITLE = "System Design Studio"
STATIC = Path(__file__).resolve().parent / "static"
JSON = "application/json; charset=utf-8"
SVG = "image/svg+xml; charset=utf-8"
TEXT = "text/plain; charset=utf-8"
MAX_HISTORY = 20


class Refused(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _json(value: Any, status: int = 200) -> Response:
    return status, JSON, json.dumps(value, ensure_ascii=False).encode("utf-8")


def _error(status: int, message: str) -> Response:
    return _json({"error": message}, status)


def known_projects() -> list[tuple[str, Path]]:
    """The approved project roots (config/approved-roots.txt), as Voice OS's file commands know them."""
    try:
        from voice_os.files import load_library

        return [(root.name, root.path) for root in load_library().roots]
    except Exception:  # a broken allowlist must not break the page
        return []


def checked_folder(raw: str, home: Path) -> Path:
    """The analysed folder for the ``path`` argument: an existing directory strictly inside ``home``, symlinks
    resolved (and refused when they lead out)."""
    if not raw or len(raw) > 4096 or "\0" in raw:
        raise Refused(400, "give the path of a folder")
    path = Path(os.path.expanduser(raw))
    if not path.is_absolute():
        raise Refused(400, "give an absolute path (or one starting with ~)")
    try:
        resolved = path.resolve(strict=True)
        base = home.resolve(strict=True)
    except (OSError, RuntimeError):
        raise Refused(404, "no such folder") from None
    if resolved == base or not resolved.is_relative_to(base):
        raise Refused(403, "only a folder inside the home folder can be analysed")
    if not resolved.is_dir():
        raise Refused(400, "not a folder")
    from voice_os.studio import gitcmd

    if gitcmd.git_outside(resolved, base):
        raise Refused(403, "its git repository lives outside the home folder")
    return resolved


class Studio:
    """The route handlers over one state folder and one home folder."""

    def __init__(self, state: Path, home: Path, *, limits: scan.Limits = scan.DEFAULT_LIMITS,
                 known: Callable[[], list[tuple[str, Path]]] = known_projects) -> None:
        self.state = state
        self.home = home
        self.limits = limits
        self.known = known
        self._busy = threading.Lock()

    def routes(self) -> dict[str, Handler]:
        table: dict[str, Callable[[Mapping[str, str]], Response]] = {
            "projects": self.projects, "analyze": self.analyze, "versions": self.versions, "design": self.design,
            "diff": self.diff, "svg": self.svg, "mermaid": self.mermaid,
        }
        return {name: self._guarded(handler) for name, handler in table.items()}

    @staticmethod
    def _guarded(handler: Callable[[Mapping[str, str]], Response]) -> Handler:
        def run(query: Mapping[str, str]) -> Response:
            try:
                return handler(query)
            except Refused as refused:
                return _error(refused.status, str(refused))
            except (KeyError, ValueError) as error:
                return _error(404 if isinstance(error, KeyError) else 400, f"not found: {error}"
                              if isinstance(error, KeyError) else str(error))
            except gitcmd.GitError as error:
                return _error(500, str(error))
            except Exception as error:  # the console shows the error; it never crashes on one request
                return _error(500, f"{type(error).__name__}: {error}")
        return run

    # ----------------------------------------------------------------------------------------------- handlers

    def projects(self, _query: Mapping[str, str]) -> Response:
        analysed = {item["root"]: item for item in store.projects(self.state)}
        found: list[dict[str, Any]] = []
        for name, path in self.known():
            root = str(path)
            item = analysed.pop(root, None)
            found.append({"name": name, "root": root, "slug": item["slug"] if item else store.slug(path),
                          "known": True, "analysed": item is not None,
                          "versions": item["versions"] if item else 0, "newest": item["newest"] if item else ""})
        for item in analysed.values():
            found.append({**item, "known": False, "analysed": True})
        return _json({"projects": found, "home": str(self.home)})

    def analyze(self, query: Mapping[str, str]) -> Response:
        folder = checked_folder(query.get("path", ""), self.home)
        raw = query.get("history", "8") or "8"
        if not raw.isdigit() or not 1 <= int(raw) <= MAX_HISTORY:
            raise Refused(400, f"history is a number from 1 to {MAX_HISTORY}")
        if not self._busy.acquire(blocking=False):
            raise Refused(409, "an analysis is running; try again when it ends")
        try:
            project = ProjectRef(folder.name, store.slug(folder), str(folder))
            done = analyse(folder, project, int(raw), limits=self.limits)
            index = store.save(self.state, done.snapshots)
        finally:
            self._busy.release()
        return _json({**index, "seconds": done.seconds, "notes": done.notes, "git": done.git})

    def _slug(self, query: Mapping[str, str]) -> str:
        name = query.get("project", "")
        if not store.SLUG.fullmatch(name):
            raise Refused(400, "give a project (its slug, from projects)")
        if store.load_index(self.state, name) is None:
            raise Refused(404, "that project has not been analysed")
        return name

    def _snapshot(self, name: str, version: str) -> dict[str, Any]:
        version = version or "latest"
        if version != "latest" and not store.COMMIT.fullmatch(version):
            raise Refused(400, "give a version: a commit id from versions, WORKTREE or latest")
        found = store.load_snapshot(self.state, name, version)
        if found is None:
            raise Refused(404, "no such version")
        return found

    def versions(self, query: Mapping[str, str]) -> Response:
        name = self._slug(query)
        return _json(store.load_index(self.state, name))

    def design(self, query: Mapping[str, str]) -> Response:
        name = self._slug(query)
        return _json(self._snapshot(name, query.get("version", "latest")))

    def diff(self, query: Mapping[str, str]) -> Response:
        name = self._slug(query)
        return _json(store.diff(self._snapshot(name, query.get("a", "")), self._snapshot(name, query.get("b", ""))))

    def _drawing(self, query: Mapping[str, str]) -> tuple[str, dict[str, Any], dict[str, Any] | None]:
        name = self._slug(query)
        kind = query.get("kind", "architecture")
        if kind not in diagrams.kinds():
            raise Refused(400, "kind is architecture, dependencies, classes, sequence or diff")
        if kind == "diff":
            return kind, self._snapshot(name, query.get("b", "")), self._snapshot(name, query.get("a", ""))
        return kind, self._snapshot(name, query.get("version", "latest")), None

    def svg(self, query: Mapping[str, str]) -> Response:
        kind, snapshot, older = self._drawing(query)
        if kind == "architecture":
            body = diagrams.architecture_svg(snapshot, reduce=query.get("reduce", "1") != "0")
        elif kind == "dependencies":
            body = diagrams.dependencies_svg(snapshot, query.get("component", ""))
        elif kind == "classes":
            body = diagrams.classes_svg(snapshot, query.get("component", ""), query.get("module", ""))
        elif kind == "sequence":
            body = diagrams.sequence_svg(snapshot, query.get("sequence", ""))
        else:
            assert older is not None
            body = diagrams.diff_svg(older, snapshot)
        return 200, SVG, body.encode("utf-8")

    def mermaid(self, query: Mapping[str, str]) -> Response:
        kind, snapshot, _ = self._drawing(query)
        if kind == "diff":
            raise Refused(400, "the diff has no Mermaid form")
        text = diagrams.mermaid(snapshot, kind, component=query.get("component", ""),
                                sequence=query.get("sequence", ""))
        return 200, TEXT, text.encode("utf-8")


def routes_for(state: Path) -> Mapping[str, Handler]:
    """The studio's routes over ``state`` (the console's state folder; voice_os.console.apps)."""
    return Studio(state, Path.home()).routes()


ROUTES: Mapping[str, Handler] = routes_for(STATE)
