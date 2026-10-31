"""Read and search only the roots listed in config.

Search is a conjunctive token scan: every whitespace-separated token must occur
in the relative path or in the file's UTF-8 text. It is not a ranked retriever.
File text is quoted data. It cannot add a capability, change a tier, or approve
an action. A path is kept only when it has no ``..`` segment and its resolved
path stays inside one configured root.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from voice_os.paths import ROOT
from voice_os.controls import control_command
from voice_os.sites import reserved_search

CONFIG = ROOT / "config" / "approved-roots.txt"
SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        ".grok",
        "__pycache__",
        "models",
        "state",
        "node_modules",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
    }
)
_BANNED = frozenset({"/", "/home", "/tmp", "/etc", "/usr", "/var", "/proc", "/sys", "/dev", "/root"})
_THIS = frozenset(
    {
        "explain this project",
        "explain the project",
        "describe this project",
        "describe the project",
        "what is this project",
    }
)
_NAMED = re.compile(r"^(?:explain|describe)\s+(?:the\s+)?(.+?)\s+project$")
_REFUSE = re.compile(
    r"^(?:edit|change|modify|delete|remove|move|rename)\b.*\b(?:files|file|code|project)\b"
)
_FIND = re.compile(r"^(?:find|search)(?:\s+files)?(?:\s+for)?\s+(.+)$")
_READ = re.compile(r"^(?:read|summarize)\s+(?:the\s+)?(?:file|document)\s+(.+)$")
_PLAN = re.compile(r"^plan\s+(?:a\s+)?change(?:\s+to\s+(.+))?$")
_IN_ROOT = re.compile(r"^(?P<body>.+?)\s+in\s+(?:the\s+)?(?P<root>.+)$")
_SECRET_NAME = re.compile(r"password|secret|credential", re.IGNORECASE)
_SECRET_TEXT = re.compile(
    r"(api[_-]?key|password|secret|token|authorization)\s*[:=]",
    re.IGNORECASE,
)
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,40}")
_SCAN_LIMIT = 4000
_TEXT_LIMIT = 64 * 1024
_QUOTE_LIMIT = 160


@dataclass(frozen=True)
class ApprovedRoot:
    name: str
    path: Path


@dataclass(frozen=True)
class FileLibrary:
    roots: tuple[ApprovedRoot, ...]

    def named(self, name: str) -> ApprovedRoot | None:
        key = _key(name)
        if not key:
            return None
        for root in self.roots:
            if _key(root.name) == key:
                return root
        return None

    def by_folder(self, folder: str) -> ApprovedRoot | None:
        """The root whose folder has this name, as VS Code titles and GitHub show it."""
        key = _key(folder)
        if not key:
            return None
        for root in self.roots:
            if _key(root.path.name) == key:
                return root
        return None


@dataclass(frozen=True)
class FileIntent:
    kind: str
    root: str = ""
    query: str = ""
    path: str = ""
    message: str = ""


def load_library(path: Path | None = None, base: Path | None = None) -> FileLibrary:
    """Load the allowlist. A missing default file means this repository only."""
    source = CONFIG if path is None else path
    root_base = ROOT if base is None else base
    if not source.is_file():
        if path is None:
            return FileLibrary((ApprovedRoot("voice-os", ROOT.resolve()),))
        return FileLibrary(())
    found: list[ApprovedRoot] = []
    seen: set[str] = set()
    for line in source.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split(None, 1)
        if len(parts) != 2 or not _NAME.fullmatch(parts[0]):
            continue
        if _key(parts[0]) in seen:
            continue
        resolved = _allow_root(root_base, parts[1])
        if resolved is None:
            continue
        seen.add(_key(parts[0]))
        found.append(ApprovedRoot(parts[0], resolved))
    return FileLibrary(tuple(found))


def file_command(text: str) -> tuple[str, str]:
    """Return a file-command kind and its remainder, or ('', '')."""
    norm = re.sub(r"^please\s+", "", text.strip(" ?.!"))
    # These open a page or act on one. They are not a scan of approved files.
    if reserved_search(norm) or control_command(norm) is not None:
        return "", ""
    if norm in _THIS:
        return "explain_project", ""
    named = _NAMED.match(norm)
    if named:
        return "explain_project", named.group(1).strip()
    if _REFUSE.match(norm):
        return "refuse_edit", ""
    found = _FIND.match(norm)
    if found:
        return "search_approved_files", found.group(1).strip()
    reading = _READ.match(norm)
    if reading:
        return "read_document", reading.group(1).strip()
    planning = _PLAN.match(norm)
    if planning:
        return "plan_change", (planning.group(1) or "").strip()
    return "", ""


def interpret(text: str, library: FileLibrary, here: Callable[[], str] | None = None) -> FileIntent | None:
    """A file request, or None. ``here`` names the project in view when none is spoken."""
    kind, rest = file_command(text)
    if not kind:
        return None
    if kind == "refuse_edit":
        return FileIntent("message", message="I can read this project. I do not edit files.")
    if kind == "explain_project":
        return _rooted(library, "explain_project", rest, here)
    if kind == "plan_change":
        intent = _rooted(library, "plan_change", "", here)
        if intent.kind == "message":
            return intent
        return FileIntent("plan_change", root=intent.root, query=rest or "unspecified")
    if kind == "search_approved_files":
        query, spoken = _split_root(library, rest)
        intent = _rooted(library, "search_approved_files", spoken, here)
        if intent.kind == "message":
            return intent
        return FileIntent("search_approved_files", root=intent.root, query=query)
    path_text, spoken = _split_root(library, spoken_path(rest))
    intent = _rooted(library, "read_document", spoken, here)
    if intent.kind == "message":
        return intent
    return FileIntent("read_document", root=intent.root, path=path_text)


def explain_report(library: FileLibrary, root_name: str) -> tuple[str, str]:
    root = library.named(root_name)
    if root is None:
        return "I do not have an approved project by that name.", "unknown root"
    base = root.path
    evidence: list[str] = []
    title = root.name
    readme = _safe_text(base, "README.md")
    if readme is not None:
        evidence.append("README.md")
        heading = _heading(readme)
        if heading:
            title = heading
    entry = _entry(base)
    if entry != "no entry point I can see":
        evidence.append(entry)
    tests = "no test directory I can see"
    if _inside_dir(base, "tests"):
        tests = "tests"
        evidence.append("tests")
    deps, dep_file = _dependencies(base)
    if dep_file:
        evidence.append(dep_file)
    kind = "a Python" if _looks_python(base) else "an unspecified"
    shown = ", ".join(evidence) if evidence else "no project files I could read"
    speech = (
        f"{title} is {kind} project. "
        f"Entry point {entry}. "
        f"Tests are in {tests}. "
        f"Dependencies: {_format_deps(deps)}. "
        f"Evidence: {shown}."
    )
    return speech, shown


def search_report(library: FileLibrary, root_name: str, query: str) -> tuple[str, str]:
    root = library.named(root_name)
    if root is None:
        return "I do not have an approved project by that name.", "unknown root"
    if len(query) > 80:
        return "That query is too long.", "refused"
    tokens = [part for part in query.lower().split() if part]
    if not tokens:
        return "Say what to find.", "refused"
    hits = _scan(root.path, tokens)
    if not hits:
        return f"I found no files in {root.name} for {query}.", "0 files"
    shown = hits[:5]
    listed = ", ".join(shown)
    evidence = f"{len(hits)} files: {listed}"
    if len(hits) > 5:
        return f"I found {len(hits)} files in {root.name}. First five: {listed}.", evidence
    noun = "file" if len(hits) == 1 else "files"
    return f"I found {len(hits)} {noun} in {root.name}. {listed}.", evidence


def read_report(library: FileLibrary, root_name: str, relative: str) -> tuple[str, str]:
    root = library.named(root_name)
    if root is None:
        return "I do not have an approved project by that name.", "unknown root"
    if _blocked(relative) or len(relative) > 200:
        return f"I cannot read that path in {root.name}.", "refused"
    located = _locate(root.path, relative)
    if located is None:
        return f"I cannot find {relative} in {root.name}.", "refused"
    if isinstance(located, str):
        return f"More than one file matches {relative} in {root.name}.", "refused"
    path = located
    display = path.resolve().relative_to(root.path.resolve()).as_posix()
    if is_secret(path) or _blocked(display):
        return f"I will not read {display}.", "refused"
    if path.is_dir():
        return f"{display} is a directory in {root.name}.", "refused"
    if not path.is_file():
        return f"I cannot find {relative} in {root.name}.", "refused"
    try:
        data = path.read_bytes()[:_TEXT_LIMIT]
    except OSError:
        return f"I could not read {display}.", "refused"
    if b"\0" in data:
        return f"{display} is not a text file. I did not read it.", display
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        return f"{display} is not a text file. I did not read it.", display
    count = len(text.splitlines())
    quote = _excerpt(display, text)
    if quote and _SECRET_TEXT.search(quote):
        return f"{display}, {count} lines. It contains a secret-looking line, which I will not read.", display
    if not quote:
        return f"{display}, {count} lines. It has no text.", display
    if len(quote) > _QUOTE_LIMIT:
        quote = quote[: _QUOTE_LIMIT - 3] + "..."
    return f"{display}, {count} lines. It says: {quote}", display


def plan_report(library: FileLibrary, root_name: str, topic: str) -> tuple[str, str]:
    """Speak a plan. This does not read file text and does not write."""
    root = library.named(root_name)
    if root is None:
        return "I do not have an approved project by that name.", "unknown root"
    about = topic.strip() or "unspecified"
    if len(about) > 80:
        return "That request is too long.", "refused"
    return (
        f"I would plan a change about {about} in {root.name}. I have not edited a file.",
        "not edited",
    )


def spoken_path(text: str) -> str:
    """Turn 'docs slash status dot md' into docs/status.md."""
    out: list[str] = []
    for part in text.split():
        if part == "slash":
            out.append("/")
        elif part == "dot":
            out.append(".")
        else:
            if out and out[-1] not in {"/", "."}:
                out.append(" ")
            out.append(part)
    return "".join(out).strip()


# What "explain the architecture" may send: whole guide files, then the first
# lines of each source file. Sizes are stated in the request, never cut silently.
_GUIDES = ("README.md", "docs/architecture/system-overview.md", "pyproject.toml", "package.json", "requirements.txt")
_SOURCE = frozenset({".py", ".ts", ".js", ".go", ".rs", ".java", ".sh"})
_HEAD_LINES = 40
_TREE_LIMIT = 400
BUNDLE_LIMIT = 90_000
# Key shapes that need no "key =" in front of them.
_KEY_SHAPE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})")
WITHHELD = "[a line that may hold a secret was withheld]"


def _withhold(text: str) -> tuple[str, int]:
    """The text with every line that may hold a secret replaced, and how many were."""
    lines = text.splitlines()
    count = 0
    for index, line in enumerate(lines):
        if _SECRET_TEXT.search(line) or _KEY_SHAPE.search(line):
            lines[index] = WITHHELD
            count += 1
    return "\n".join(lines), count


@dataclass(frozen=True)
class Bundle:
    root: str
    tree: tuple[str, ...]
    files: tuple[tuple[str, str], ...]
    heads: tuple[tuple[str, str], ...]
    skipped: int
    left_out: int
    head_lines: int = _HEAD_LINES

    @property
    def chars(self) -> int:
        return sum(len(text) for _name, text in self.files + self.heads) + sum(len(name) + 1 for name in self.tree)

    def summary(self) -> str:
        parts = [", ".join(name for name, _text in self.files) or "no guide files", "the file list"]
        if self.heads:
            parts.append(f"the first {self.head_lines} lines of {len(self.heads)} source files")
        return " and ".join(parts)


def project_bundle(
    library: FileLibrary,
    root_name: str,
    limit: int = BUNDLE_LIMIT,
    head_lines: int = _HEAD_LINES,
    guides: tuple[str, ...] = _GUIDES,
    tree_limit: int = _TREE_LIMIT,
) -> Bundle | None:
    """Files from one approved root for a read-only explanation; None for an unknown root.

    Secret-looking files are never listed; every line that may hold a key or
    password is replaced and counted. A guide file too long for what is left of
    the limit is cut, and its name then says how much was kept.
    """
    root = library.named(root_name)
    if root is None:
        return None
    base = root.path.resolve()
    tree: list[str] = []
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        dirnames[:] = sorted(name for name in dirnames if name not in SKIP_DIRS and not name.startswith("."))
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if filename.startswith(".") or is_secret(path) or _confined_file(base, path) is None:
                continue
            tree.append(path.relative_to(base).as_posix())
            if len(tree) >= tree_limit:
                break
        if len(tree) >= tree_limit:
            break
    files: list[tuple[str, str]] = []
    heads: list[tuple[str, str]] = []
    skipped = left_out = 0
    used = sum(len(name) + 1 for name in tree)
    for relative in guides:
        raw = _safe_text(base, relative)
        if raw is None:
            continue
        text, withheld = _withhold(raw)
        skipped += withheld
        room = limit - used
        if len(text) <= room:
            files.append((relative, text))
            used += len(text)
        elif room >= 1500:
            kept = text[: room // 2]
            files.append((f"{relative} (first {len(kept)} of {len(text)} characters)", kept))
            used += len(kept)
        else:
            left_out += 1
    for relative in tree:
        if Path(relative).suffix not in _SOURCE or relative in guides:
            continue
        source = _safe_text(base, relative)
        if source is None:
            continue
        head, withheld = _withhold("\n".join(source.splitlines()[:head_lines]))
        skipped += withheld
        if used + len(head) > limit:
            left_out += 1
        else:
            heads.append((relative, head))
            used += len(head)
    return Bundle(root.name, tuple(tree), tuple(files), tuple(heads), skipped, left_out, head_lines)


def is_secret(path: Path) -> bool:
    name = path.name.lower()
    if name.startswith(".env") or name in {".netrc", "id_rsa", "id_dsa"}:
        return True
    if name in {"cookies.sqlite", "logins.json", "logins.db", "key4.db", "cert9.db"}:
        return True
    if path.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}:
        return True
    return _SECRET_NAME.search(name) is not None


def _allow_root(base: Path, raw: str) -> Path | None:
    text = raw.strip()
    if not text or text.startswith("~") or ".." in Path(text).parts:
        return None
    path = Path(text)
    if not path.is_absolute():
        path = base / path
    try:
        resolved = path.resolve()
    except OSError:
        return None
    if not resolved.is_dir():
        return None
    if resolved.as_posix() in _BANNED or resolved == Path.home().resolve():
        return None
    return resolved


def _rooted(library: FileLibrary, kind: str, spoken: str, here: Callable[[], str] | None = None) -> FileIntent:
    if not library.roots:
        return FileIntent("message", message="No approved project is configured.")
    if spoken:
        root = library.named(spoken)
        if root is None:
            if _label(spoken):
                return FileIntent(kind, root=spoken)
            return FileIntent("message", message="I do not have an approved project by that name.")
        return FileIntent(kind, root=root.name)
    if len(library.roots) == 1:
        return FileIntent(kind, root=library.roots[0].name)
    shown = here() if here is not None else ""
    if shown and library.named(shown) is not None:
        return FileIntent(kind, root=shown)
    names = ", ".join(root.name for root in library.roots)
    return FileIntent("message", message=f"Name the project. Approved roots are {names}.")


def _split_root(library: FileLibrary, phrase: str) -> tuple[str, str]:
    match = _IN_ROOT.match(phrase)
    if match and library.named(match.group("root")) is not None:
        return match.group("body").strip(), match.group("root").strip()
    return phrase, ""


def _label(name: str) -> bool:
    if not name or len(name) > 40:
        return False
    return not any(mark in name for mark in ("\n", ";", "|", "&", "$", "`"))


def _key(name: str) -> str:
    return "".join(char for char in name.lower() if char.isalnum())


def _looks_python(base: Path) -> bool:
    for name in ("pyproject.toml", "requirements.txt", "setup.py"):
        if _inside_file(base, name) is not None:
            return True
    return _inside_dir(base, "src") is not None


def _entry(base: Path) -> str:
    src = _inside_dir(base, "src")
    if src is not None:
        try:
            children = sorted(src.iterdir(), key=lambda item: item.name)
        except OSError:
            children = []
        for child in children:
            if not child.is_dir() or child.is_symlink() or child.name.startswith(".") or child.name in SKIP_DIRS:
                continue
            relative = f"src/{child.name}/__main__.py"
            if _inside_file(base, relative) is not None:
                return relative
    for name in ("main.py", "__main__.py"):
        if _inside_file(base, name) is not None:
            return name
    return "no entry point I can see"


def _dependencies(base: Path) -> tuple[list[str], str]:
    path = _inside_file(base, "requirements.txt")
    if path is None:
        if _inside_file(base, "pyproject.toml") is not None:
            return [], "pyproject.toml"
        return [], ""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return [], ""
    names: list[str] = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        name = re.split(r"[<>=~!;\[]", line, maxsplit=1)[0].strip()
        if name and name not in names:
            names.append(name)
    return names, "requirements.txt"


def _format_deps(names: list[str]) -> str:
    if not names:
        return "none listed"
    if len(names) <= 6:
        return ", ".join(names)
    return ", ".join(names[:6]) + f", and {len(names) - 6} more"


def _heading(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return ""


def _scan(root: Path, tokens: list[str]) -> list[str]:
    hits: list[str] = []
    root_real = root.resolve()
    seen = 0
    for dirpath, dirnames, filenames in os.walk(root_real, followlinks=False):
        dirnames[:] = sorted(
            name for name in dirnames if name not in SKIP_DIRS and not name.startswith(".")
        )
        for filename in sorted(filenames):
            if filename.startswith("."):
                continue
            seen += 1
            if seen > _SCAN_LIMIT:
                return hits
            path = Path(dirpath) / filename
            resolved = _confined_file(root_real, path)
            if resolved is None or is_secret(resolved):
                continue
            relative = resolved.relative_to(root_real).as_posix()
            if _matches(resolved, relative, tokens):
                hits.append(relative)
    return sorted(hits, key=lambda relative: _rank(root_real / relative, relative, tokens))


def _rank(path: Path, relative: str, tokens: list[str]) -> tuple[int, str]:
    """Where a spoken search lists a file: its definition, then source, tests, the rest.

    Only the first five are spoken, so a plain alphabetical list put docs and
    scripts ahead of the file that defines the word.
    """
    text = (_safe_text_from_file(path) or "").lower() if path.stat().st_size <= 256 * 1024 else ""
    if any(f"class {token}" in text or f"def {token}" in text for token in tokens):
        return 0, relative
    if relative.startswith("src/"):
        return 1, relative
    if relative.startswith("tests/"):
        return 2, relative
    return 3, relative


def _matches(path: Path, relative: str, tokens: list[str]) -> bool:
    hay = relative.lower()
    if all(token in hay for token in tokens):
        return True
    try:
        size = path.stat().st_size
    except OSError:
        return False
    if size > 256 * 1024:
        return False
    text = _safe_text_from_file(path)
    if text is None:
        return False
    hay = hay + "\n" + text.lower()
    return all(token in hay for token in tokens)


def _locate(root: Path, relative: str) -> Path | str | None:
    direct = resolve_inside(root, relative)
    if direct is not None and direct.exists():
        return direct
    target = relative.lower()
    found: list[Path] = []
    root_real = root.resolve()
    seen = 0
    for dirpath, dirnames, filenames in os.walk(root_real, followlinks=False):
        dirnames[:] = sorted(
            name for name in dirnames if name not in SKIP_DIRS and not name.startswith(".")
        )
        for filename in sorted(filenames):
            if filename.startswith("."):
                continue
            seen += 1
            if seen > _SCAN_LIMIT:
                break
            path = Path(dirpath) / filename
            resolved = _confined_file(root_real, path)
            if resolved is None:
                continue
            if resolved.relative_to(root_real).as_posix().lower() == target:
                found.append(resolved)
                if len(found) > 1:
                    return "ambiguous"
    if len(found) == 1:
        return found[0]
    return None


def resolve_inside(root: Path, relative: str) -> Path | None:
    if not relative or len(relative) > 200 or "\x00" in relative:
        return None
    raw = Path(relative)
    if raw.is_absolute() or ".." in raw.parts:
        return None
    try:
        root_real = root.resolve()
        candidate = (root_real / raw).resolve()
    except OSError:
        return None
    if not candidate.is_relative_to(root_real):
        return None
    return candidate


def _blocked(relative: str) -> bool:
    raw = Path(relative)
    if raw.is_absolute() or ".." in raw.parts:
        return True
    return any(part in SKIP_DIRS or part.startswith(".") for part in raw.parts)


def _inside_file(base: Path, relative: str) -> Path | None:
    path = resolve_inside(base, relative)
    if path is None or not path.is_file() or is_secret(path):
        return None
    return path


def _inside_dir(base: Path, relative: str) -> Path | None:
    path = resolve_inside(base, relative)
    if path is None or not path.is_dir():
        return None
    return path


def _confined_file(root_real: Path, path: Path) -> Path | None:
    try:
        if not path.is_file():
            return None
        resolved = path.resolve()
    except OSError:
        return None
    if not resolved.is_relative_to(root_real) or not resolved.is_file():
        return None
    return resolved


def _safe_text(base: Path, relative: str) -> str | None:
    path = _inside_file(base, relative)
    if path is None:
        return None
    return _safe_text_from_file(path)


def _safe_text_from_file(path: Path) -> str | None:
    try:
        data = path.read_bytes()[:_TEXT_LIMIT]
    except OSError:
        return None
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeError:
        return None


def _excerpt(relative: str, text: str) -> str:
    if relative.endswith(".py"):
        doc = _docstring(text)
        if doc:
            return doc
    if relative.endswith(".md"):
        return _markdown_excerpt(text)
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _markdown_excerpt(text: str) -> str:
    heading = ""
    paragraph = ""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            if paragraph:
                break
            continue
        if stripped.startswith("#") and not heading:
            heading = stripped.lstrip("#").strip()
            continue
        if stripped.startswith("#"):
            break
        paragraph = stripped
        break
    if heading and paragraph:
        return f"{heading}. {paragraph}"
    return heading or paragraph


def _docstring(text: str) -> str:
    stripped = text.lstrip()
    if stripped.startswith('"""'):
        quote = '"""'
    elif stripped.startswith("'''"):
        quote = "'''"
    else:
        return ""
    rest = stripped[3:]
    end = rest.find(quote)
    body = rest if end < 0 else rest[:end]
    body = body.strip()
    if not body:
        return ""
    return body.splitlines()[0].strip()
