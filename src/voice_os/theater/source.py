"""Read-only access to a project's folders and files at one version, for the file manager and editor scenes.

Order of sources: git when the root is a git repository holding the version's commit (``git ls-tree``, ``git show
<commit>:<path>``, with ``-c core.fsmonitor=false`` and ``GIT_OPTIONAL_LOCKS=0`` so reading never writes the index);
the working tree when it is not (bounded walk, hidden and heavy folders skipped, symlinks not followed, paths kept
inside the root); else lines synthesised from the design's own module records. Every path comes from the snapshot
and is untrusted: it must be relative, without ``..``, NUL or a backslash. Sizes are capped; binary files are
replaced by a one-line note. The excerpt is shown as text only (the player never parses it as HTML).
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from voice_os import readgit
from voice_os.theater.design import Design, Module

HEX = re.compile(r"^[0-9a-f]{7,40}$")
MAX_READ = 256 * 1024
MAX_LINES = 140
MAX_LINE = 160
LISTING_LIMIT = 6000
GIT_TIMEOUT = 10.0
SKIP = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", "state", "models",
                  ".mypy_cache", ".ruff_cache", ".pytest_cache", ".tox", ".idea", ".claude"})
LANGUAGES = {".py": "python", ".md": "markdown", ".js": "javascript", ".ts": "typescript", ".json": "json",
             ".toml": "toml", ".sh": "shell", ".html": "html", ".css": "css", ".txt": "text", ".yml": "yaml",
             ".yaml": "yaml", ".c": "c", ".h": "c", ".rs": "rust", ".go": "go"}


@dataclass(frozen=True)
class Excerpt:
    path: str
    lines: tuple[str, ...]
    total: int
    source: str  # git, worktree or synthesised
    language: str


def safe_path(path: str) -> bool:
    """A relative POSIX path with no '.', '..' or empty part, no NUL and no backslash."""
    if not path or len(path) > 300 or "\0" in path or "\\" in path or path.startswith("/"):
        return False
    return all(part not in ("..", ".", "") for part in path.split("/"))  # the raw parts: ./a and a//b are refused


def language_of(path: str) -> str:
    return LANGUAGES.get(PurePosixPath(path).suffix.lower(), "text")


def _clip(text: str) -> tuple[tuple[str, ...], int]:
    lines = text.splitlines()
    clipped = tuple(line.expandtabs(4)[:MAX_LINE] for line in lines[:MAX_LINES])
    return clipped, len(lines)


def _decode(data: bytes) -> str | None:
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", "replace")


class ProjectSource:
    """The files of one design version. All reads are bounded and read-only."""

    def __init__(self, design: Design) -> None:
        self.design = design
        # The root comes from a Studio snapshot in the private state folder; the Studio analyses only folders (and
        # git folders) inside the home folder (voice_os.studio.web.checked_folder).
        self.root = Path(design.root) if design.root and Path(design.root).is_absolute() else None
        self.commit = design.version.commit
        self.mode = self._mode()

    def _git(self, *args: str) -> bytes | None:
        """git through voice_os.readgit.prepare: nothing the project's configuration names runs, no transport, no
        lazy fetch (review of fb898c3: a partial clone's fetch ran the repository's core.sshCommand)."""
        assert self.root is not None
        prepared = readgit.prepare(self.root, args, os.environ)
        if isinstance(prepared, str):
            return None
        try:
            done = subprocess.run(prepared.argv, capture_output=True, timeout=GIT_TIMEOUT, env=prepared.env,
                                  stdin=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout if done.returncode == 0 else None

    def _mode(self) -> str:
        if self.root is None or not self.root.is_dir():
            return "synthesised"
        if HEX.match(self.commit) and self._git("cat-file", "-e", f"{self.commit}^{{commit}}") is not None:
            return "git"
        return "worktree"

    # ------------------------------------------------------------------------------------------- listing

    def listing(self) -> list[str]:
        """File paths of the version (relative, POSIX), sorted, at most LISTING_LIMIT."""
        if self.mode == "git":
            raw = self._git("ls-tree", "-r", "-z", "--name-only", self.commit)
            if raw is not None:
                names = [name.decode("utf-8", "replace") for name in raw.split(b"\0") if name]
                return sorted(name for name in names[:LISTING_LIMIT] if safe_path(name))
        if self.mode == "worktree":
            return self._walk()
        return self._from_design()

    def _walk(self) -> list[str]:
        assert self.root is not None
        found: list[str] = []
        for folder, folders, files in os.walk(self.root, followlinks=False):
            relative = Path(folder).relative_to(self.root)
            if len(relative.parts) >= 8:
                folders[:] = []
            folders[:] = sorted(name for name in folders if name not in SKIP and not name.startswith("."))
            for name in sorted(files):
                if name.startswith(".") or (Path(folder) / name).is_symlink():
                    continue
                found.append((relative / name).as_posix())
                if len(found) >= LISTING_LIMIT:
                    return sorted(found)
        return sorted(found)

    def _from_design(self) -> list[str]:
        paths = {module.path for module in self.design.modules if safe_path(module.path)}
        for component in self.design.components:
            path = component.path.rstrip("/")
            if not safe_path(path):
                continue
            if "." in PurePosixPath(path).name:
                paths.add(path)
            else:
                stem = component.name.replace("/", "_") or "index"
                paths.add(f"{path}/{'README.md' if component.kind == 'docs' else f'test_{stem}.py'}"
                          if component.kind in ("tests", "docs") else f"{path}/__init__.py")
        return sorted(paths)

    # ------------------------------------------------------------------------------------------- excerpts

    def excerpt(self, path: str) -> Excerpt:
        """The first MAX_LINES lines of ``path`` at this version, each at most MAX_LINE characters."""
        language = language_of(path)
        if not safe_path(path):
            return Excerpt(path, ("# (this path is not shown: it is not a plain relative path)",), 1, "synthesised",
                           language)
        text: str | None = None
        source = self.mode
        if self.mode == "git":
            data = self._git("show", f"{self.commit}:./{path}")
            if data is not None:
                text = _decode(data[:MAX_READ])
                if text is None:
                    text = "(a binary file: not shown)"
        elif self.mode == "worktree":
            text = self._read_worktree(path)
        if text is None:
            source = "synthesised"
            text = "\n".join(synthesise(self.design, path))
        lines, total = _clip(text)
        return Excerpt(path, lines or ("",), max(total, 1), source, language)

    def _read_worktree(self, path: str) -> str | None:
        assert self.root is not None
        base = self.root.resolve()
        target = (self.root / path)
        try:
            resolved = target.resolve()
            if not resolved.is_relative_to(base) or target.is_symlink() or not resolved.is_file():
                return None
            with resolved.open("rb") as handle:
                data = handle.read(MAX_READ)
        except OSError:
            return None
        decoded = _decode(data)
        return decoded if decoded is not None else "(a binary file: not shown)"


def _module_for(design: Design, path: str) -> Module | None:
    return next((module for module in design.modules if module.path == path), None)


def synthesise(design: Design, path: str) -> list[str]:
    """Plausible lines for ``path`` from the design's module record: its docstring, imports, classes and functions.
    Used when the project's files cannot be read; the editor scene says so in its caption."""
    module = _module_for(design, path)
    language = language_of(path)
    if language == "markdown":
        title = PurePosixPath(path).stem.replace("_", " ").replace("-", " ").title()
        return [f"# {title}", "", f"Notes for {design.name} at {design.version.short}.", "",
                "## Components", "", *[f"- {c.name}: {c.summary or c.kind}" for c in design.components[:12]]]
    if module is None:
        name = PurePosixPath(path).stem
        return [f'"""{name}: tests and helpers for {design.name}."""', "", "from __future__ import annotations", "",
                "", f"def test_{name.removeprefix('test_')}_loads() -> None:",
                f'    """The {name} module imports and answers."""', "    assert True"]
    lines = [f'"""{module.doc or module.id}"""', "", "from __future__ import annotations", ""]
    lines += [f"import {name}" for name in module.imports[:8]]
    lines.append("")
    for class_name in module.classes[:4]:
        info = next((item for item in design.classes if item.name == class_name and item.module == module.id), None)
        lines += ["", f"class {class_name}:", f'    """{class_name} of {module.id.rsplit(".", 1)[-1]}."""', ""]
        for method in (info.methods if info else ())[:4]:
            arguments = "self" if method != "__init__" else "self, *args: object"
            lines += [f"    def {method}({arguments}) -> None:", "        ...", ""]
    for function in module.functions[:8]:
        lines += ["", f"def {function}(*args: object) -> object:", f'    """{function.strip("_").replace("_", " ")}."""',
                  "    ...", ""]
    return lines
