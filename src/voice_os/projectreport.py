"""A written summary of the project you are working on, opened in the text editor: "write a summary of my current project".

Only facts read from the approved project go into it, with no model: the
README's own key sentences (voice_os.extract) and its section names, the
kinds and count of files, the top folders, the test files, and read-only git
facts (branch, commits, last commit, uncommitted files). Lines that may hold
a secret are withheld before anything is read for the summary, and secret
files are not counted by name. The file is new, created with O_EXCL and mode
600 in Voice OS's own state/reports folder (never over an existing file,
never in the project), read back to check it, and opened in Mousepad; the
step is verified by the saved bytes and a Mousepad window in front whose
title names the file.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from voice_os.dictation import plain_title
from voice_os.extract import key_sentences
from voice_os.files import SKIP_DIRS, _withhold, is_secret
from voice_os.paths import private_dir
from voice_os.authgate import require

REPORTS = "reports"
OPEN_SECONDS = 10.0
MAX_FILES = 20_000
# Build output, not the project's own files.
_ARTEFACTS = frozenset({"build", "dist"})
README_NAMES = ("README.md", "README.rst", "README.txt", "README", "readme.md")
LANGUAGES = {
    ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".jsx": "JavaScript",
    ".sh": "shell", ".html": "HTML", ".css": "CSS", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++",
    ".hpp": "C++", ".rs": "Rust", ".go": "Go", ".java": "Java", ".kt": "Kotlin", ".rb": "Ruby", ".md": "Markdown",
    ".json": "JSON", ".toml": "TOML", ".yaml": "YAML", ".yml": "YAML", ".ipynb": "notebook", ".cmake": "CMake",
}


def readme_text(raw: str) -> str:
    """README prose without code blocks, markup, links' targets, images or HTML tags."""
    text = re.sub(r"```.*?```", "\n", raw, flags=re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("|") or set(stripped) <= set("-=*_ "):
            lines.append("")
            continue
        item = re.match(r"^(?:[-*+]|\d+[.)])\s+", stripped) is not None
        cleaned = re.sub(r"[`*]+", "", stripped.lstrip(">-*+ "))
        # A list item is its own paragraph, so items never run together into one "sentence".
        lines.extend(["", cleaned, ""] if item else [cleaned])
    return "\n".join(lines)


def lead(raw: str, keep: int = 2) -> list[str]:
    """The first sentences of the README's first prose paragraph: how a README says what the project is."""
    from voice_os.extract import sentences

    for paragraph in re.split(r"\n\s*\n", readme_text(raw)):
        flat = " ".join(paragraph.split())
        if len(flat.split()) >= 6:
            return sentences(flat)[:keep]
    return []


def headings(raw: str) -> list[str]:
    body = re.sub(r"```.*?```", "\n", raw, flags=re.DOTALL)
    return [match.group(1).strip() for match in re.finditer(r"^#{2,3}\s+(.+?)\s*#*$", body, flags=re.MULTILINE)]


def file_facts(root: Path) -> tuple[Counter[str], list[str], int, int, bool]:
    """Files by kind, top-level folders, test files, all files, and whether counting stopped at MAX_FILES."""
    kinds: Counter[str] = Counter()
    tests = 0
    total = 0
    folders = sorted(entry.name for entry in root.iterdir()
                     if entry.is_dir() and not entry.is_symlink() and not entry.name.startswith(".")
                     and entry.name not in SKIP_DIRS and entry.name not in _ARTEFACTS)
    for here, dirs, files in os.walk(root):
        dirs[:] = [name for name in dirs if not name.startswith(".") and name not in SKIP_DIRS
                   and not (here == str(root) and name in _ARTEFACTS) and not name.endswith(".egg-info")]
        for name in files:
            if name.startswith("."):
                continue
            total += 1
            if total > MAX_FILES:
                return kinds, folders, tests, total - 1, True
            kind = LANGUAGES.get(Path(name).suffix.lower())
            if kind:
                kinds[kind] += 1
            if (name.startswith("test_") or name.endswith(("_test.py", ".test.js", ".test.ts"))) and not is_secret(Path(name)):
                tests += 1
    return kinds, folders, tests, total, False


def _git(root: Path, *arguments: str) -> str:
    from voice_os.codehelp import _git as read_only_git

    code, out = read_only_git(root, *arguments)
    return out.strip() if code == 0 else ""


def git_facts(root: Path) -> list[str]:
    if not (root / ".git").exists():
        return ["Not a git repository."]
    lines = []
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    count = _git(root, "rev-list", "--count", "HEAD")
    last = _git(root, "log", "-1", "--format=%h on %cs: %s")
    if branch:
        lines.append(f"Branch {branch}" + (f", {count} commits." if count else "."))
    if last:
        lines.append(f"Last commit {last}")
    status = _git(root, "status", "--porcelain=v1", "--untracked-files=normal")
    changed = len([line for line in status.splitlines() if line.strip()])
    lines.append("No uncommitted changes." if not changed else
                 f"{changed} file{'s' if changed != 1 else ''} changed or new since the last commit.")
    return lines


def compose(name: str, root: Path, now: datetime) -> str:
    raw = ""
    for candidate in README_NAMES:
        path = root / candidate
        if path.is_file() and not path.is_symlink():
            raw = path.read_text(encoding="utf-8", errors="replace")[:200_000]
            break
    raw, _withheld = _withhold(raw)
    # The README's opening says what the project is; Luhn's key sentences stand in when it has no prose opening.
    about = (lead(raw) or key_sentences(readme_text(raw), keep=2, max_chars=500)) if raw else []
    kinds, folders, tests, total, cut = file_facts(root)
    lines = [f"# {name}: project summary", "",
             f"Written by Voice OS on {now:%Y-%m-%d at %H:%M} from the files of the approved project {name}. "
             "Every line comes from the project itself; no model wrote any of it.", ""]
    lines += ["## What it is", ""]
    lines += [f"{' '.join(about)}" if about else "The README has no sentences to quote." if raw else "There is no README.", ""]
    sections = [heading for heading in headings(raw) if heading][:8]
    if sections:
        lines += ["## README sections", "", *[f"- {heading}" for heading in sections], ""]
    shown = ", ".join(f"{count} {kind}" for kind, count in kinds.most_common(5))
    lines += ["## Contents", "",
              f"- {'More than ' if cut else ''}{total} files" + (f": {shown}." if shown else "."),
              f"- Top folders: {', '.join(folders[:10])}." if folders else "- No folders.",
              f"- {tests} test file{'s' if tests != 1 else ''}.", ""]
    lines += ["## Git", "", *[f"- {line}" for line in git_facts(root)], ""]
    return "\n".join(lines)


def save_new(directory: Path, stem: str, text: str) -> Path:
    """A new file of exactly this text: never over an existing one, never through a symbolic link."""
    require("file_write", "projectreport.save_new")
    if directory.is_symlink():
        raise OSError("The reports folder is a symbolic link.")
    private_dir(directory)
    data = text.encode("utf-8")
    for version in range(1, 100):
        path = directory / (f"{stem}.md" if version == 1 else f"{stem}-{version}.md")
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            continue
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        if path.read_bytes() != data:
            raise OSError("The saved summary did not read back the same.")
        return path
    raise OSError("Too many summaries with that name.")


def _editor_windows(desktop: Any, name: str) -> list[int]:
    found = []
    for wid in desktop.windows_by_class("mousepad"):
        try:
            if plain_title(str(desktop.title(wid) or "")).lstrip("*").strip().split(" - ")[0].strip() == name:
                found.append(wid)
        except Exception:
            continue
    return found


def _spawn(argv: tuple[str, ...]) -> Any:
    require("spawn", "projectreport._spawn")
    return subprocess.Popen(list(argv), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run_project_summary(arguments: dict[str, str], ctx: Any) -> str:
    from voice_os.paths import STATE
    from voice_os.projects import resolve

    ctx.notes.pop("project_summary", None)
    root, problem = resolve(arguments, ctx)
    if root is None:
        return problem
    ctx.cancel.check()
    now = datetime.now()
    text = compose(root.name, root.path, now)
    ctx.cancel.check()
    directory = Path(getattr(ctx, "reports_dir", None) or STATE / REPORTS)
    try:
        path = save_new(directory, f"{root.name}-summary-{now:%Y%m%d-%H%M%S}", text)
    except OSError as error:
        return f"I could not save the summary: {error}"
    ctx.notes["project"] = root.name
    ctx.notes["project_summary"] = (str(path), hashlib.sha256(text.encode("utf-8")).hexdigest())
    ctx.cancel.check()
    # Not on the cancel token: Stop never ends the editor (voice_os.cancel).
    (ctx.spawn or _spawn)(("mousepad", "--disable-server", "-o", "window", str(path)))
    shown = _editor_windows(ctx.desktop, path.name)
    end = time.monotonic() + OPEN_SECONDS
    while not shown and time.monotonic() < end:
        ctx.cancel.check()
        time.sleep(0.25)
        shown = _editor_windows(ctx.desktop, path.name)
    where = f"state/{REPORTS}/{path.name}"
    if not shown:
        return f"I saved a summary of {root.name} to {where}, but Mousepad did not open it."
    ctx.desktop.activate(shown[-1])
    return f"I wrote a summary of {root.name} to {where} and opened it in Mousepad."


def verify_project_summary(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    saved = ctx.notes.get("project_summary")
    if not isinstance(saved, tuple):
        return False, "no summary saved"
    path, digest = saved
    try:
        same = hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
    except OSError:
        same = False
    active = ctx.desktop.active_window()
    title = plain_title(str(getattr(active, "title", "") or "")).lstrip("*").strip()
    in_front = title.split(" - ")[0].strip() == Path(path).name
    return same and in_front and said.endswith("opened it in Mousepad."), (
        f"saved bytes {'match' if same else 'differ'}; editor {'in front' if in_front else 'not in front'}")
