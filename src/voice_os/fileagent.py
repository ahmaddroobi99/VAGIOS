"""Your files by what they are: "show me the python files in it", "find the main python file", "find the latest version
of my thesis", "which project contains my lidar processing code", "open it", "explain it".

The reasoning layer's filesystem slice (Phase 6, Workstream D). Everything here reads names, sizes and times, and,
for "which project contains", the text of small code and note files; nothing is created, moved or deleted, and no
file text leaves this computer (the answers are counted and matched here). Only visible files inside the home folder
are read or opened: never hidden folders, links, or tool folders (caches, virtual environments, node_modules).

What was last found is kept as the place in use (voice_os.options.remember_place): "it", "that folder" and "there"
mean it, so "find my robotics simulation project", then "show me its python files", then "find the main python
file", then "explain it" and "ask claude to improve it" follow one thread. It is remembered across a restart
(voice_os.contextstore); "forget the context" clears it there too.

Capabilities, all tier 0 except opening:

- list_files: files of a kind under the folder in use (or a folder named as heard), numbered, nearest first.
- main_file: a project's entry point: pyproject's [project.scripts], else __main__.py, main.py, app.py … nearest.
- latest_file: the newest file whose name has the words said, on the desktop, in Documents, Downloads, and the
  home folder's other visible folders, at most DEPTH deep.
- find_in_files: the project whose code and notes mention the words most (file names count too), with examples.
- open_file_here (1): a text or code file opened in VS Code, checked by its window title. Nothing else is opened by
  voice: a launcher, a script or a document could run or install something.
"""

from __future__ import annotations

import re
import time
import tomllib
from pathlib import Path
from typing import Any

from voice_os.contextstore import (
    FORGET_BOUND,
    FORGET_CHANGED,
    OPENED_FILE,
    bind_forget_all,
    forget_all_changed,
    forget_arguments_ok,
    preview_forget_all,
)
from voice_os.options import (
    KIND_HOMEFILE, Option, OptionSet, forget_place, place, plain_want, remember_place,
)
from voice_os.packs import Match, Pack, PackCapability

DEPTH = 5
SCAN_SECONDS = 4.0
SCAN_ENTRIES = 30000
CONTENT_SECONDS = 6.0
CONTENT_FILES = 4000
CONTENT_BYTES = 512_000
SAID_FILES = 8
DONE_NOTE = "file_done"
NOTE = "options"
CHOICE = "choice"
OPEN_SECONDS = 12.0

_SKIP = frozenset({"node_modules", "__pycache__", "venv", ".venv", "site-packages", "dist", "build", "snap", "target",
                   "lost+found", ".git", "install", "log"})
KINDS: dict[str, tuple[str, ...]] = {
    "python": (".py",), "c plus plus": (".cpp", ".cc", ".cxx", ".hpp", ".hh", ".h"), "c": (".c", ".h"),
    "javascript": (".js", ".mjs", ".jsx"), "typescript": (".ts", ".tsx"), "markdown": (".md",),
    "text": (".txt", ".md"), "pdf": (".pdf",), "image": (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"),
    "launch": (".launch.py", ".launch", ".launch.xml"), "yaml": (".yaml", ".yml"), "json": (".json",),
    "notebook": (".ipynb",), "shell": (".sh",), "rust": (".rs",), "go": (".go",), "java": (".java",),
    "html": (".html", ".htm"), "config": (".yaml", ".yml", ".toml", ".ini", ".cfg", ".json"), "all": (),
}
_SAID_KIND = {"py": "python", "c++": "c plus plus", "cpp": "c plus plus", "c plus": "c plus plus", "js": "javascript",
              "p d f": "pdf", "images": "image", "picture": "image", "pictures": "image", "photo": "image",
              "photos": "image", "jason": "json", "notebooks": "notebook", "jupyter": "notebook", "bash": "shell",
              "shell script": "shell", "script": "shell", "scripts": "shell", "the": "all", "my": "all", "": "all",
              "code": "all", "source": "all"}
# Text the content search reads: code, launch and config files, and notes.
_TEXT = frozenset({".py", ".cpp", ".cc", ".cxx", ".c", ".h", ".hpp", ".hh", ".launch", ".xml", ".yaml", ".yml",
                   ".md", ".txt", ".json", ".toml", ".cmake", ".rs", ".go", ".js", ".ts", ".sh", ".ipynb", ".cfg",
                   ".ini", ".urdf", ".xacro", ".sdf", ".msg", ".srv", ".java", ".html", ".css"})
# Code counts fully in "which project contains my … code"; notes and settings that only mention the words count less
# (live on 2026-11-03, a project whose README mentioned lidar outranked the one with the lidar code).
_CODE = frozenset({".py", ".cpp", ".cc", ".cxx", ".c", ".h", ".hpp", ".hh", ".launch", ".xml", ".rs", ".go", ".js",
                   ".ts", ".sh", ".java", ".urdf", ".xacro", ".sdf", ".msg", ".srv", ".cmake", ".ipynb"})
NOTE_WEIGHT = 0.3
# What "the latest version of my resume" means first: a document, not a program named resume.py (live, 2026-11-03).
_DOCUMENTS = frozenset({".pdf", ".docx", ".doc", ".odt", ".md", ".txt", ".tex", ".rtf", ".pptx", ".ppt", ".xlsx",
                        ".xls", ".ods", ".odp", ".epub"})
_ENTRY_NAMES = {"python": ("__main__.py", "main.py", "app.py", "run.py", "cli.py", "manage.py"),
                "c plus plus": ("main.cpp", "main.cc"), "javascript": ("index.js", "main.js", "app.js"),
                "typescript": ("index.ts", "main.ts"), "rust": ("main.rs",), "go": ("main.go",)}
_CODE_WORDS = frozenset({"code", "script", "program", "module", "source", "py", "python"})
_FILLER = frozenset("my the a an of for to and in on with code files file version copy latest newest project "
                    "folder some that which this".split())

_WHERE = r"(?P<where>it|that|that folder|this folder|there|here|that project|this project|the project|[a-z0-9 ._'-]{1,60}?)"
_KIND = r"(?P<kind>[a-z+ ]{0,24}?)"
_LIST = (
    re.compile(rf"^(?:show|list|read|tell)(?: me)? (?:the |all the |all )?{_KIND} ?files (?:in|inside|of|under) {_WHERE}$"),
    re.compile(rf"^(?:show|list|read)(?: me)? (?:its|their|the project's|the folder's) {_KIND} ?files$"),
    re.compile(rf"^what {_KIND} ?files are (?:in|inside|there in) {_WHERE}$"),
    re.compile(rf"^(?:show|list)(?: me)? the {_KIND} ?files (?:here|there)$"),
)
_MAIN = re.compile(r"^(?:find|show me|where is|what is|which is) (?:the )?main (?P<kind>[a-z+ ]{0,24}?) ?file(?: in (?:it|there|"
                   r"that folder|that project|the project))?$")
_LATEST = re.compile(r"^(?:find|where is|show me|open|which is) (?:the |my )?(?:latest|newest|most recent|last) "
                     r"(?:version |copy |draft )?(?:of )?(?:my |the )?(?P<words>[a-z0-9][a-z0-9 ._'-]{1,60}?)(?: file)?$")
_CONTENT = re.compile(r"^(?:which|what) (?:project|repository|repo|folder) (?:contains|has|holds|includes|keeps) "
                      r"(?:my |the |all my )?(?P<words>[a-z0-9][a-z0-9 ._'-]{1,80}?) (?:code|files|scripts|notes)$")
_CONTENT_PROJECT = re.compile(r"^(?:which|what) (?:project|repository|repo) (?:contains|has|holds|includes) "
                              r"(?:my |the |all my )?(?P<words>[a-z0-9][a-z0-9 ._'-]{1,80}?)$")
_OPEN_FILE = re.compile(r"^open (?:it|that file|the file) in (?:vs code|the editor|code)$")
_TECH = frozenset({"what technologies does it use", "what does it use", "inspect its structure", "inspect it",
                   "inspect the project structure", "what is it built with", "what kind of project is it",
                   "what technologies does the project use", "inspect the project"})
_DOCS = frozenset({"search the web for its documentation", "search for its documentation", "find its documentation",
                   "search the web for relevant documentation", "search for relevant documentation"})
_FORGET = frozenset({"forget the context", "clear the context", "forget what we were doing", "forget this context",
                     "clear my context"})
_EXPLAIN = frozenset({"explain it", "explain what it does", "what does it do", "explain that file",
                      "explain this file for me"})


def _kind(raw: str) -> str | None:
    said = " ".join(raw.split())
    said = _SAID_KIND.get(said, said)
    return said if said in KINDS else None


def match(phrase: str) -> Match:
    if phrase in _FORGET:
        return "forget_context", {}
    if phrase in _TECH:
        return "project_tech", {}
    if phrase in _DOCS:
        return "search_docs", {}
    for pattern in _LIST:
        found = pattern.match(phrase)
        if found:
            kind = _kind(found.group("kind") or "")
            if kind is None:
                return None
            where = " ".join((found.groupdict().get("where") or "it").split())
            return "list_files", {"kind": kind, "where": "here" if where in _HERE_WORDS else where}
    found = _MAIN.match(phrase)
    if found:
        kind = _kind(found.group("kind") or "python")
        return ("main_file", {"kind": kind}) if kind in _ENTRY_NAMES else None
    found = _LATEST.match(phrase)
    if found:
        words = plain_want(found.group("words"))
        return ("latest_file", {"words": words}) if words else None
    for pattern in (_CONTENT, _CONTENT_PROJECT):
        found = pattern.match(phrase)
        if found:
            words = plain_want(found.group("words"))
            return ("find_in_files", {"words": words}) if words else None
    if _OPEN_FILE.match(phrase):
        return "open_file_here", {}
    return None


_HERE_WORDS = frozenset({"it", "that", "that folder", "this folder", "there", "here", "that project", "this project",
                         "the project"})


def _home(ctx: Any) -> Path:
    return Path(getattr(ctx, "home", None) or Path.home())


def visible(path: Path, home: Path) -> bool:
    """Inside home, with no hidden or tool folder on the way, and no link."""
    try:
        real = path.resolve()
        inside = real.relative_to(home.resolve())
    except (OSError, ValueError):
        return False
    return not path.is_symlink() and not any(part.startswith(".") or part in _SKIP for part in inside.parts)


def walk(base: Path, depth: int = DEPTH, seconds: float = SCAN_SECONDS, most: int = SCAN_ENTRIES) -> list[Path]:
    """Visible files under ``base``, breadth first (nearest first), within a time and entry budget."""
    end = time.monotonic() + seconds
    found: list[Path] = []
    level = [base]
    seen = 0
    for _depth in range(depth + 1):
        following: list[Path] = []
        for folder in level:
            try:
                entries = sorted(folder.iterdir(), key=lambda entry: entry.name.casefold())
            except OSError:
                continue
            for entry in entries:
                seen += 1
                if seen > most or time.monotonic() > end:
                    return found
                if entry.name.startswith(".") or entry.name in _SKIP or entry.is_symlink():
                    continue
                if entry.is_dir():
                    following.append(entry)
                elif entry.is_file():
                    found.append(entry)
        level = following
        if not level:
            break
    return found


def _ago(seconds: float) -> str:
    if seconds < 3600:
        return f"{max(1, int(seconds // 60))} minutes ago"
    if seconds < 86400:
        return f"{int(seconds // 3600)} hours ago"
    days = int(seconds // 86400)
    return "yesterday" if days == 1 else f"{days} days ago"


def _relative(path: Path, base: Path) -> str:
    try:
        return str(path.relative_to(base))
    except ValueError:
        return path.name


def _folder_named(ctx: Any, where: str) -> Path | str:
    """The folder ``where`` names: the place in use for "it", else a folder of the desktop or home by its name."""
    home = _home(ctx)
    if where == "here":
        folder, _file = place(ctx.notes)
        if folder is None:
            return "I do not know which folder you mean. Say which folder has, and what it holds, first."
        return folder
    from voice_os.folderpick import _spoken_form, folder_options

    heard = _spoken_form(where)
    named = [Path(option.raw) for option in folder_options(home) if _spoken_form(option.name) == heard
             or _spoken_form(option.name).replace(" ", "") == heard.replace(" ", "")]
    if len(set(named)) == 1:
        return named[0]
    if named:
        return f"Several folders are called {where}. Say which folder has, and what it holds."
    return f"I see no folder called {where} on your desktop or in your home folder."


def _file_options(files: list[Path], base: Path, where: str) -> OptionSet:
    options = tuple(Option(number, _relative(path, base), "", str(path), "file")
                    for number, path in enumerate(files, start=1))
    return OptionSet(0, "", where, KIND_HOMEFILE, "files", str(base), options)


def run_list_files(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    folder = _folder_named(ctx, arguments["where"])
    if isinstance(folder, str):
        return folder
    if not visible(folder, _home(ctx)) or not folder.is_dir():
        return f"{folder.name} is not one of your visible folders."
    kind = arguments["kind"]
    endings = KINDS[kind]
    files = [path for path in walk(folder) if not endings or path.name.casefold().endswith(endings)]
    remember_place(ctx.notes, folder=folder)
    noun = "files" if kind == "all" else f"{kind} files"
    if not files:
        return f"I found no {noun} in {folder.name}."
    found = _file_options(files, folder, folder.name)
    ctx.notes[NOTE] = found
    ctx.notes[DONE_NOTE] = f"{len(files)} {noun} found under {folder.name}"
    shown = "; ".join(f"{option.number}, {option.name}" for option in found.options[:SAID_FILES])
    more = f"; and {len(files) - SAID_FILES} more" if len(files) > SAID_FILES else ""
    return f"{len(files)} {noun} in {folder.name}, nearest first: {shown}{more}. Say open number one to see one."


def _scripts_entry(folder: Path) -> Path | None:
    """The module of pyproject's first [project.scripts] entry, when that file exists."""
    try:
        data = tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    scripts = data.get("project", {}).get("scripts", {})
    if not isinstance(scripts, dict):
        return None
    for target in scripts.values():
        module = str(target).split(":")[0].strip()
        if not re.fullmatch(r"[A-Za-z_][\w.]*", module):
            continue
        parts = module.split(".")
        for base in (folder / "src", folder):
            for candidate in (base.joinpath(*parts).with_suffix(".py"), base.joinpath(*parts, "__main__.py")):
                if candidate.is_file():
                    return candidate
    return None


def run_main_file(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    folder, _file = place(ctx.notes)
    if folder is None:
        return "Say which project first, for example: find my robotics simulation project."
    kind = arguments["kind"]
    chosen = _scripts_entry(folder) if kind == "python" else None
    how = "pyproject's script entry"
    others: list[Path] = []
    if chosen is None:
        names = _ENTRY_NAMES[kind]
        files = sorted((path for path in walk(folder) if path.name in names),
                       key=lambda path: (len(path.relative_to(folder).parts), names.index(path.name)))
        if files:
            chosen, others = files[0], files[1:3]
            how = "its name, nearest the top"
    if chosen is None:
        return f"I found no main {kind} file in {folder.name}."
    # A folder of several projects has several entry points: the others are said too.
    also = f" Others: {', '.join(_relative(path, folder) for path in others)}." if others else ""
    return _found_file(ctx, chosen, folder, f"The main {kind} file of {folder.name} is {_relative(chosen, folder)}, "
                                             f"by {how}.{also}")


def _found_file(ctx: Any, path: Path, base: Path, said: str) -> str:
    remember_place(ctx.notes, folder=base, file=path)
    found = _file_options([path], base, base.name)
    ctx.notes[NOTE] = found
    ctx.notes[CHOICE] = (found, found.options[0])
    ctx.notes[DONE_NOTE] = f"found {path}"
    return f"{said} Say open it, or explain it."


def _words(text: str) -> list[str]:
    return [word for word in re.findall(r"[a-z0-9]+", text.casefold()) if word not in _FILLER and len(word) > 1]


def run_latest_file(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    words = _words(arguments["words"])
    if not words:
        return "Say the words in the file's name."
    home = _home(ctx)
    files = walk(home, depth=DEPTH)
    named = [path for path in files if all(word in path.name.casefold() for word in words)]
    if not named:
        return f"I found no file with {' '.join(words)} in its name in your folders."
    documents = [path for path in named if path.suffix.casefold() in _DOCUMENTS]
    if documents and not any(word in _CODE_WORDS for word in words):
        named = documents
    times: dict[Path, float] = {}
    for path in named:
        try:
            times[path] = path.stat().st_mtime
        except OSError:
            continue
    if not times:
        return "I could not read those files' times."
    newest = max(times, key=lambda path: times[path])
    where = _relative(newest.parent, home) if newest.parent != home else "your home folder"
    others = f" There are {len(times) - 1} other files with those words." if len(times) > 1 else ""
    return _found_file(ctx, newest, newest.parent,
                       f"The newest is {newest.name}, in {where}, changed {_ago(time.time() - times[newest])}.{others}")


def _project_roots(ctx: Any) -> list[Path]:
    """Folders that hold projects: those inside Desktop/Projects and ~/Projects, the desktop's own folders, and the
    approved projects (config/approved-roots.txt)."""
    home = _home(ctx)
    roots: list[Path] = []
    for base in (home / "Desktop" / "Projects", home / "Projects", home / "Desktop"):
        try:
            roots += [entry for entry in sorted(base.iterdir()) if entry.is_dir() and not entry.name.startswith(".")
                      and entry.name not in _SKIP and not entry.is_symlink() and entry.name != "Projects"]
        except OSError:
            continue
    library = getattr(ctx, "files", None)
    for root in getattr(library, "roots", ()) or ():
        path = Path(getattr(root, "path", ""))
        if path.is_dir():
            roots.append(path)
    unique: dict[str, Path] = {}
    for root in roots:
        if visible(root, home):
            unique.setdefault(str(root.resolve()), root)
    return list(unique.values())


def run_find_in_files(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    words = _words(arguments["words"])
    if not words:
        return "Say what the code is about."
    roots = _project_roots(ctx)
    if not roots:
        return "I found no project folders to look in."
    end = time.monotonic() + CONTENT_SECONDS
    read = 0
    scores: dict[Path, tuple[float, list[str]]] = {}
    for root in roots:
        total = 0.0
        examples: list[str] = []
        for path in walk(root, depth=DEPTH, seconds=1.5, most=6000):
            if time.monotonic() > end or read >= CONTENT_FILES:
                break
            name = path.name.casefold()
            if path.suffix.casefold() not in _TEXT and not name.endswith(".launch.py"):
                continue
            weight = 1.0 if path.suffix.casefold() in _CODE or name.endswith(".launch.py") else NOTE_WEIGHT
            # A file named for the words ("lidar_filter.py") says more than a word inside a long file.
            hits = sum(word in name for word in words) * 5.0
            try:
                if path.stat().st_size <= CONTENT_BYTES:
                    read += 1
                    text = path.read_text(encoding="utf-8", errors="ignore").casefold()
                    present = [word for word in words if word in text]
                    hits += len(present) + (1.0 if len(present) == len(words) else 0.0)
            except OSError:
                continue
            if hits:
                total += hits * weight
                if weight == 1.0 and len(examples) < 3:
                    examples.append(_relative(path, root))
        if total:
            scores[root] = (total, examples)
    if not scores:
        return f"No project's code or notes mention {' '.join(words)}."
    best = max(scores, key=lambda root: scores[root][0])
    total, examples = scores[best]
    if not examples:
        return (f"No project's code mentions {' '.join(words)}; only notes do, most in {best.name}. "
                "Say which folder has, and the words, to look by names.")
    remember_place(ctx.notes, folder=best)
    ctx.notes[DONE_NOTE] = f"{best.name} scored {total:.0f} for {' '.join(words)} over {read} files read"
    where = _relative(best.parent, _home(ctx))
    other = sorted((root for root in scores if root != best), key=lambda root: -scores[root][0])[:2]
    also = f" Also: {', '.join(root.name for root in other)}." if other else ""
    return (f"Probably {best.name}, in {where}: its files mention {' and '.join(words)}, such as "
            f"{', '.join(examples)}.{also} Say show me its python files, or find the main python file.")


# What a project is built with, from its marker files (names and the first lines of a few small ones).
_LIBRARIES = (("rclpy", "ROS 2"), ("torch", "PyTorch"), ("tensorflow", "TensorFlow"), ("opencv", "OpenCV"),
              ("cv2", "OpenCV"), ("mujoco", "MuJoCo"), ("pybullet", "PyBullet"), ("gymnasium", "Gymnasium"),
              ("open3d", "Open3D"), ("isaac", "Isaac Sim"), ("numpy", "NumPy"), ("scipy", "SciPy"),
              ("fastapi", "FastAPI"), ("flask", "Flask"), ("django", "Django"), ("react", "React"),
              ("next", "Next.js"), ("vue", "Vue"), ("transformers", "Hugging Face Transformers"))
TECH_MOST = 6


def detect_tech(folder: Path) -> tuple[list[str], list[str]]:
    """What the project in ``folder`` is built with, most telling first, and the files that showed it."""
    found: list[str] = []
    evidence: list[str] = []

    def add(name: str, why: str) -> None:
        if name not in found:
            found.append(name)
        if why not in evidence and len(evidence) < 4:
            evidence.append(why)

    files = walk(folder, depth=4, seconds=2.0, most=8000)
    names = {path.name.casefold() for path in files}
    suffixes = {path.suffix.casefold() for path in files}
    for path in files:
        name = path.name.casefold()
        if name == "package.xml" or name in {"requirements.txt", "pyproject.toml", "setup.py", "package.json",
                                             "cargo.toml", "go.mod"}:
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")[:20000].casefold()
            except OSError:
                continue
            if name == "package.xml":
                add("ROS 2" if "ament" in text else "ROS" if "catkin" in text else "ROS", "package.xml")
            if name in {"requirements.txt", "pyproject.toml", "setup.py"}:
                add("Python", name)
            if name == "package.json":
                add("Node.js", name)
            if name == "cargo.toml":
                add("Rust", name)
            if name == "go.mod":
                add("Go", name)
            for word, library in _LIBRARIES:
                if re.search(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", text):
                    add(library, name)
    if any(name.endswith(".launch.py") for name in names):
        add("ROS 2", "launch files")
    if ".urdf" in suffixes or ".xacro" in suffixes:
        add("URDF robot models", "URDF files")
    if ".sdf" in suffixes or ".world" in suffixes:
        add("Gazebo", "world files")
    if "cmakelists.txt" in names:
        add("C++" if suffixes & {".cpp", ".cc", ".hpp"} else "CMake", "CMakeLists.txt")
    if ".ipynb" in suffixes:
        add("Jupyter", "notebooks")
    if "dockerfile" in names:
        add("Docker", "Dockerfile")
    if ".py" in suffixes:
        add("Python", "Python files")
    return found[:TECH_MOST], evidence


def run_project_tech(_arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    folder, _file = place(ctx.notes)
    if folder is None:
        return "Say which project first, for example: find my robotics simulation project."
    techs, evidence = detect_tech(folder)
    try:
        tops = [entry.name for entry in sorted(folder.iterdir()) if entry.is_dir() and not entry.name.startswith(".")
                and entry.name not in _SKIP][:6]
    except OSError:
        tops = []
    ctx.notes["project_tech"] = techs
    if not techs:
        ctx.notes[DONE_NOTE] = f"no technology markers under {folder.name}"
        return f"I see no marker files in {folder.name} that say what it is built with."
    ctx.notes[DONE_NOTE] = f"{', '.join(techs)} from {', '.join(evidence)}"
    listed = techs[0] if len(techs) == 1 else ", ".join(techs[:-1]) + " and " + techs[-1]
    inside = f" Its folders: {', '.join(tops)}." if tops else ""
    return f"{folder.name} uses {listed}, by its {', '.join(evidence)}.{inside}"


def run_search_docs(_arguments: dict[str, str], ctx: Any) -> str:
    """A web search for the documentation of what the project in use is built with ("ROS 2 Gazebo documentation")."""
    from voice_os.registry import run_search_web

    ctx.notes.pop(DONE_NOTE, None)
    techs = ctx.notes.get("project_tech")
    if not isinstance(techs, list) or not techs:
        folder, _file = place(ctx.notes)
        if folder is None:
            return "Say which project first, for example: find my robotics simulation project."
        techs, _evidence = detect_tech(folder)
        ctx.notes["project_tech"] = techs
    # The two most telling, without the general language when something more specific is there.
    specific = [tech for tech in techs if tech not in {"Python", "C++", "CMake", "Docker", "Jupyter"}] or techs
    if not specific:
        return "I do not know what the project is built with, so I did not search."
    query = f"{' '.join(specific[:2])} documentation"
    ctx.notes["docs_query"] = query
    said = run_search_web({"query": query}, ctx)
    ctx.notes[DONE_NOTE] = f"searched the web for {query}"
    return said


def verify_search_docs(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    from voice_os.registry import verify_search_web

    query = ctx.notes.get("docs_query")
    if not isinstance(query, str):
        return False, said
    return verify_search_web({"query": query}, ctx, said)


_TEXT_OPEN = _TEXT | {".rst", ".csv", ".tex", ".bib", ".log"}
# Documents and pictures open in their own viewer (xdg-open); a viewer runs nothing from them.
# Not .svg: opened by a browser, a picture in that format can run script.
_VIEWED = frozenset({".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".docx", ".odt", ".pptx", ".xlsx", ".ods",
                     ".odp", ".epub"})


def open_in_editor(ctx: Any, path: Path) -> str:
    """Open a visible file inside home: text and code in VS Code, documents and pictures in their viewer. "" when a
    window then names the file, else why not. Anything else (a script, a launcher, an installer) is never opened."""
    from voice_os.folders import _spawn

    home = _home(ctx)
    if not path.is_file() or not visible(path, home):
        return f"{path.name} is not one of your visible files, so I did not open it."
    suffix = path.suffix.casefold()
    if suffix in _VIEWED:
        argv: tuple[str, ...] = ("xdg-open", str(path))
        classes: tuple[str, ...] = ()
    elif suffix in _TEXT_OPEN or path.name in {"Makefile", "CMakeLists.txt", "Dockerfile"}:
        argv, classes = ("code", "--reuse-window", str(path)), ("code",)
    else:
        return (f"I open only text, code, documents and pictures by voice; {path.name} could run or install "
                "something. Say open that folder instead.")
    ctx.cancel.check()
    # Not on the cancel token: Stop never ends the viewer or the editor (voice_os.cancel).
    (ctx.spawn or _spawn)(argv)
    end = time.monotonic() + OPEN_SECONDS
    while time.monotonic() < end:
        ctx.cancel.check()
        try:
            windows = ([wid for cls in classes for wid in ctx.desktop.windows_by_class(cls)] if classes
                       else list(ctx.desktop.windows_by_name(path.name)))
        except Exception:
            windows = []
        for wid in windows:
            try:
                if path.name in str(ctx.desktop.title(wid) or ""):
                    ctx.notes[DONE_NOTE] = f"a window's title names {path.name}"
                    # The file last opened, for "open it again" (voice_os.contextstore).
                    ctx.notes[OPENED_FILE] = str(path)
                    return ""
            except Exception:
                continue
        time.sleep(0.25)
    return f"I asked to open {path.name}, but no window shows it."


def run_open_file_here(_arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    _folder, file = place(ctx.notes)
    if file is None:
        return "I have not found a file yet. Say find the main python file, or find the latest version of, and a name."
    problem = open_in_editor(ctx, file)
    return problem or f"{file.name} is open."


def run_forget_context(arguments: dict[str, str], ctx: Any) -> str:
    """Everything kept about the work in hand: the session's options and likes, and every remembered item, in the
    session and in state/context.sqlite3 (voice_os.contextstore). The audit log of past actions is kept."""
    if forget_all_changed(arguments, ctx):
        # I-8: the approval covers the items as they were previewed (its bound ``items``), and nothing else.
        ctx.notes.pop(DONE_NOTE, None)
        return FORGET_CHANGED
    forget_place(ctx.notes)
    for key in (NOTE, CHOICE, "likes", "choice_why", "results", "options_said"):
        ctx.notes.pop(key, None)
    memory = getattr(ctx, "memory", None)
    what = ("the folder, file, options and likes I was keeping for this task, and the pages, summaries and files I "
            "remembered")
    if memory is not None:
        memory.forget_all(ctx.notes)
        if getattr(memory, "copies_removed", 0):
            what += ", and the damaged copies of the memory file I had set aside"
        refused = memory.not_removed(one=False)
        if refused:
            # Not verified (no DONE_NOTE): the file still holds them until a write-through succeeds.
            return f"I forgot {what} {refused} The log of past actions is kept."
        left = [copy.name for copy in memory.set_aside_left()] if hasattr(memory, "set_aside_left") else []
        if left:
            # Not verified (no DONE_NOTE): a copy that could not be deleted still holds what was remembered.
            return (f"I forgot {what} in the memory file, but I could not delete {' and '.join(left)}: delete it "
                    "yourself to forget what it holds. The log of past actions is kept.")
        if memory.run_only():
            ctx.notes[DONE_NOTE] = "context cleared for this run"
            return (f"Forgotten for this run only: {what}. The memory file is not changed. The log of past actions "
                    "is kept.")
    ctx.notes[DONE_NOTE] = "context cleared"
    return f"Forgotten: {what}. The log of past actions is kept."


def verify_forget_context(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """Done, and the memory file holds no row (read from the file, ContextStore.holds_nothing)."""
    done, evidence = verify_done(arguments, ctx, said)
    memory = getattr(ctx, "memory", None)
    if not done or memory is None:
        return done, evidence
    if not memory.holds_nothing():
        return False, said
    return True, "nothing remembered in the session or the file"


def claim(phrase: str, ctx: Any) -> tuple[str, dict[str, str]] | None:
    """Words about "it" while a file is in use: "open it in vs code" opens that file (not the project), and
    "explain it", for a file in an approved project, explains that file as "explain this file" does."""
    if _OPEN_FILE.match(phrase):
        return ("open_file_here", {}) if place(ctx.notes)[1] is not None else None
    if phrase not in _EXPLAIN:
        return None
    _folder, file = place(ctx.notes)
    library = getattr(ctx, "files", None)
    if file is None or library is None:
        return None
    for root in getattr(library, "roots", ()) or ():
        base = Path(getattr(root, "path", ""))
        try:
            relative = file.resolve().relative_to(base.resolve())
        except (OSError, ValueError):
            continue
        return "explain_file", {"project": str(root.name), "file": str(relative)}
    return None


def verify_done(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE_NOTE)
    return (True, done) if isinstance(done, str) else (False, said)


def _valid_words(arguments: dict[str, str]) -> bool:
    words = arguments.get("words", "")
    return set(arguments) == {"words"} and bool(words) and plain_want(words) == words


def _valid_list(arguments: dict[str, str]) -> bool:
    return (set(arguments) == {"kind", "where"} and arguments["kind"] in KINDS
            and re.fullmatch(r"[a-z0-9 ._'-]{1,60}", arguments["where"]) is not None)


PACK = Pack(
    name="files by meaning",
    capabilities=(
        PackCapability(
            name="list_files",
            tier=0,
            arguments=frozenset({"kind", "where"}),
            run=run_list_files,
            verify=verify_done,
            valid=_valid_list,
            goal=lambda arguments: f"List the {arguments.get('kind', '')} files in {arguments.get('where', '')}.",
            timeout_s=15.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="project",
            expects="The {kind} files of the project are said.",
            retry_limit=0,
            effects=frozenset(),
            category="filesystem", rollback="", reversible="yes",
        ),
        PackCapability(
            name="main_file",
            tier=0,
            arguments=frozenset({"kind"}),
            run=run_main_file,
            verify=verify_done,
            valid=lambda arguments: set(arguments) == {"kind"} and arguments.get("kind") in _ENTRY_NAMES,
            goal=lambda arguments: f"Find the main {arguments.get('kind', '')} file.",
            timeout_s=15.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="project",
            expects="The project's main {kind} file is said.",
            retry_limit=0,
            effects=frozenset(),
            category="filesystem", rollback="", reversible="yes",
        ),
        PackCapability(
            name="latest_file",
            tier=0,
            arguments=frozenset({"words"}),
            run=run_latest_file,
            verify=verify_done,
            valid=_valid_words,
            goal=lambda arguments: f"Find the newest file named {arguments.get('words', '')}.",
            timeout_s=20.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="project",
            expects="The newest file that fits is said.",
            retry_limit=0,
            effects=frozenset(),
            category="filesystem", rollback="", reversible="yes",
        ),
        PackCapability(
            name="find_in_files",
            tier=0,
            arguments=frozenset({"words"}),
            run=run_find_in_files,
            verify=verify_done,
            valid=_valid_words,
            goal=lambda arguments: f"Find the project whose code mentions {arguments.get('words', '')}.",
            timeout_s=30.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="project",
            expects="The files that hold the words are said.",
            retry_limit=0,
            effects=frozenset(),
            category="filesystem", rollback="", reversible="yes",
        ),
        PackCapability(
            name="open_file_here",
            tier=1,
            arguments=frozenset(),
            run=run_open_file_here,
            verify=verify_done,
            valid=lambda arguments: not arguments,
            goal=lambda _arguments: "Open the file in use in VS Code.",
            timeout_s=20.0,
            idempotent=True,
            verify_level="self_reported",
            method="subprocess",
            target_kind="project",
            expects="The file found last is open in VS Code, in front.",
            retry_limit=0,
            effects=frozenset({"pointer", "spawn"}),
            category="desktop-app-control", rollback="", reversible="yes",
        ),
        PackCapability(
            name="project_tech",
            tier=0,
            arguments=frozenset(),
            run=run_project_tech,
            verify=verify_done,
            valid=lambda arguments: not arguments,
            goal=lambda _arguments: "Say what the project in use is built with.",
            timeout_s=15.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="project",
            expects="What the project is made with is said.",
            retry_limit=0,
            effects=frozenset(),
            category="search-information", rollback="", reversible="yes",
        ),
        PackCapability(
            name="search_docs",
            tier=1,
            arguments=frozenset(),
            run=run_search_docs,
            verify=verify_search_docs,
            valid=lambda arguments: not arguments,
            goal=lambda _arguments: "Search the web for the documentation of what the project uses.",
            timeout_s=30.0,
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="site",
            expects="A web search for the documentation of the project's tools is in front.",
            retry_limit=0,
            effects=frozenset({"network", "pointer", "spawn"}),
            category="search-information", rollback="", reversible="partial",
        ),
        PackCapability(
            name="forget_context",
            # Tier 2 since I-8 (C1 §5.3; Ahmad, 2026-11-16): it says how much it will forget (a count, no names),
            # waits for "approve", and is bound to the items previewed (voice_os.contextstore: its ``items``).
            tier=2,
            arguments=frozenset(),
            run=run_forget_context,
            verify=verify_forget_context,
            valid=forget_arguments_ok,
            preview=preview_forget_all,
            bind=bind_forget_all,
            bound_arguments=frozenset({FORGET_BOUND}),
            goal=lambda _arguments: "Forget the task's context.",
            timeout_s=5.0,
            idempotent=True,
            # verify_forget_context reads the store itself: no row in the file, nothing held or waiting.
            verify_level="effect",
            method="file",
            target_kind="none",
            expects="The files and folders found earlier are forgotten.",
            retry_limit=0,
            effects=frozenset({"memory"}),
            category="persistent-memory", rollback="", reversible="no",
        ),
    ),
    match=match,
    phrases=lambda: ("show me the python files in it", "show me its python files", "find the main python file",
                     "find the latest version of my thesis", "which project contains my lidar code",
                     "forget the context", "open it in vs code", "what technologies does it use",
                     "search the web for its documentation"),
    commands=("show me the <python|markdown|launch|…> files in it | find the main python file | "
              "find the latest version of my <name> | which project contains my <words> code | open it in vs code | "
              "explain it | what technologies does it use | search the web for its documentation | forget the context"),
    claim=claim,
)
