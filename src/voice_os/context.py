"""Where am I: the app in front, its parts, and what they show.

"where am i", "what is this" and "describe this window" say which app is in front and what its title names: the
file and workspace in VS Code, the site and kind of page in Firefox (a YouTube video or search, a GitHub repository
and its issues, DuckDuckGo results, a research site, an arXiv paper), the folder in the file manager, the file in
Mousepad. In VS Code and Firefox the window's words, read by OCR (voice_os.screen), also name its parts: VS Code's
activity bar, side bar and the view it shows, editor tabs, the panel and its tabs, the secondary side bar on the
right and the status bar; Firefox's tab strip, address bar and the page's first headings. "read the explorer",
"read the status bar" and "read the tabs" read one part of VS Code aloud (the tabs of Firefox too). Nothing in
front changes: no click, focus or key, and each screenshot is deleted as soon as it is read. context_line gives a
short line from the title alone, for a small window that follows the one in use (desktop_line: for the window in
front).

Measured read only on this laptop (2026-11-01, VS Code 1.143 at 1920x1032, light theme; the words of three reads
are in tests/fixtures/vscode-window.tsv): the side bar is headed "Explorer" in title case (older versions say
EXPLORER, so names match in any case) and "Chat", "Claude Code" and "Codex" head the secondary side bar, on the
same row as the editor tabs. The words leave empty columns at the edges of those parts. Read whole, the window
gave dim explorer names badly (".venv" as "venv", ".mypy_cache" as "amypy_cache") and glued status bar icons to
their words ("Jemain*" for the branch, "@WOAO0" for 0 errors and 0 warnings, "PlainText"), so the side bar and
the status bar are read again alone, larger (Screen.region_words): 25 of 26 explorer names came right. The
activity bar's icons read as a few stray marks or none, so it is known by the room left of the side bar. Snap
Firefox shows its tabs in the first 45 px, each with an "x", and the address below them without "https://".

Privacy: what is read is said and kept nowhere. The audit log gets the reply's length (these capabilities are
private, voice_os.packs) and evidence naming the app and the parts found, never their words. A line that looks
like a key or a password is left out (voice_os.files._withhold). A terminal window is never read, only its title,
and what VS Code's panel (its terminal) or a side bar view other than the explorer shows is never said.
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from voice_os.contracts import observe
from voice_os.dictation import plain_title
from voice_os.packs import Match, Pack, PackCapability
from voice_os.research import SOURCES
from voice_os.screen import Word

# Names said for one part before "and N more"; first headings of a page said by "where am i".
MAX_NAMES = 12
HEADINGS = 2
# Text height at this laptop's scale (VS Code's menu and explorer words read 11 to 12 px high).
TEXT_HEIGHT = 12

ACTIVITY = "activity bar"
SIDE = "side bar"
TABS = "editor tabs"
EDITOR = "editor"
PANEL = "panel"
SECONDARY = "secondary side bar"
STATUS = "status bar"
TAB_STRIP = "tab strip"
ADDRESS = "address bar"
PAGE = "page"
TITLES = "headings"


@dataclass(frozen=True)
class Title:
    """What a window title names.

    ``view`` is the kind of thing shown: in VS Code "file", "agent", "tool output", "welcome", "settings",
    "shortcuts", "extension", "diff", "untitled", "terminal", or "" for no editor; in Firefox "new tab", "home",
    "watch", "search", "channel", "short", "playlist", "repository", "issues", "issue", "pull requests",
    "pull request", "file", "section", "results", "paper", "pdf", "research", "page"; "folder" in a file manager,
    "file" or "untitled" in a text editor, "terminal", "window" for anything else.
    """

    view: str = ""
    # The file, page, folder, agent or extension.
    name: str = ""
    # VS Code: the folder open in the window.
    workspace: str = ""
    unsaved: bool = False
    # Firefox: the site's name.
    site: str = ""
    # The words searched for, "owner/name" on GitHub, a paper's number, the app a title names.
    detail: str = ""


@dataclass(frozen=True)
class Region:
    """One part of a window: where it is in the window picture (left, top, width, height) and what it names."""

    name: str
    box: tuple[int, int, int, int]
    # Names read there: tab names, view titles, panel tabs, headings, the site's address.
    items: tuple[str, ...] = ()
    # The side bar: the view it shows ("Explorer").
    label: str = ""


@dataclass(frozen=True)
class StatusBar:
    """What VS Code's status bar says, as far as OCR read it."""

    branch: str = ""
    # "main*": the branch has changes not committed.
    changed: bool = False
    errors: int | None = None
    warnings: int | None = None
    line: int | None = None
    column: int | None = None
    language: str = ""
    # Other words there, such as "16 files and 0 cells to analyze".
    other: tuple[str, ...] = ()

    def empty(self) -> bool:
        return not (self.branch or self.errors is not None or self.line is not None or self.language or self.other)


@dataclass(frozen=True)
class Entry:
    """One line of VS Code's side bar: a folder (it has an arrow), a file, or a section header."""

    name: str
    folder: bool = False
    section: bool = False


@dataclass(frozen=True)
class Place:
    """The window in front: the app, what its title names, and the parts OCR found in it."""

    kind: str = ""
    label: str = ""
    window_id: int | None = None
    geometry: tuple[int, int, int, int] = (0, 0, 0, 0)
    title: str = ""
    parts: Title = field(default_factory=Title)
    regions: tuple[Region, ...] = ()
    status: StatusBar | None = None
    dialog: bool = False
    # OCR read words on the window (VS Code and Firefox only).
    read: bool = False

    def region(self, name: str) -> Region | None:
        return next((region for region in self.regions if region.name == name), None)


# ---------------------------------------------------------------------------------------------------------------
# Titles


_CODE_APPS = (" - Visual Studio Code - Insiders", " - Visual Studio Code", " - VSCodium", " - Code - OSS")
_CODE_PAGES = {
    "Welcome": "welcome", "Get Started": "welcome", "Settings": "settings", "User Settings": "settings",
    "Workspace Settings": "settings", "Keyboard Shortcuts": "shortcuts",
}
# Coding agents in an editor tab: voice_os.agents opens Claude Code there, and the window title then names it.
_CODE_AGENTS = frozenset({"Claude Code", "Codex", "Chat", "Copilot Chat", "GitHub Copilot Chat"})
_SHELL_TAB = re.compile(r"^(?:bash|zsh|fish|sh|pwsh|Terminal(?: \d+)?)$")
_NAMED = (
    (re.compile(r"^Extension: (?P<name>.+)$"), "extension"),
    # Claude Code shows each command it runs in a tab of its own: "Bash tool output (7bbrg8)" (2026-11-01).
    (re.compile(r"^(?P<name>\w+ tool output) \(\w+\)$"), "tool output"),
    (re.compile(r"^(?P<name>.+?) \((?:Working Tree|Index|HEAD|Staged|Deleted|Untracked)\)"), "diff"),
    (re.compile(r"^(?P<name>Untitled-\d+)$"), "untitled"),
)


def _names_editor(part: str) -> bool:
    """A lone VS Code title part that names an editor, not a folder (as voice_os.projects._editor_only)."""
    return (part in _CODE_PAGES or part in _CODE_AGENTS or ": " in part
            or any(pattern.match(part) for pattern, _view in _NAMED)
            or re.search(r"\.\w{1,8}$", part) is not None or _SHELL_TAB.match(part) is not None)


def code_title(title: str) -> Title:
    """What a VS Code title names: "● parse.py - OS - Visual Studio Code" is parse.py, not saved, in OS.

    The default title is the editor, the folder, a profile when one is used, and the app's name. A folder with no
    editor open shows only the folder; an editor with no folder only the editor.
    """
    text = " ".join(title.split())
    for suffix in _CODE_APPS:
        if text.endswith(suffix):
            text = text[: -len(suffix)]
            break
    else:
        if text in {"", "Visual Studio Code", "Visual Studio Code - Insiders", "VSCodium", "Code - OSS"}:
            return Title()
    unsaved = re.match(r"^[●•]", text) is not None
    text = re.sub(r"^\[[^\]]*\]\s*", "", plain_title(text))
    parts = [part.strip() for part in text.split(" - ") if part.strip()]
    if not parts:
        return Title(unsaved=unsaved)
    editor, workspace = parts[0], (parts[1] if len(parts) > 1 else "")
    if len(parts) == 1 and not _names_editor(editor):
        editor, workspace = "", editor
    workspace = re.sub(r"\s*\[[^\]]*\]$", "", re.sub(r"\s+\(Workspace\)$", "", workspace))
    view, name = _code_view(editor)
    return Title(view=view, name=name, workspace=workspace, unsaved=unsaved)


def _code_view(editor: str) -> tuple[str, str]:
    if not editor:
        return "", ""
    if editor in _CODE_PAGES:
        return _CODE_PAGES[editor], editor
    if editor in _CODE_AGENTS:
        return "agent", editor
    for pattern, view in _NAMED:
        found = pattern.match(editor)
        if found:
            return view, found.group("name")
    if "↔" in editor:
        return "diff", editor.split("↔")[0].strip()
    if _SHELL_TAB.match(editor):
        return "terminal", editor
    return "file", editor


# A private window ends its title with "Mozilla Firefox Private Browsing" (Firefox's own strings; not seen here).
_BROWSER = re.compile(r"\s+[—-]\s+Mozilla Firefox(?:\s+\(?Private Browsing\)?)?$")
_NEW_TABS = frozenset({"", "Mozilla Firefox", "Mozilla Firefox Private Browsing", "New Tab", "New Private Tab"})
_PROFILE = re.compile(r"\s+—\s+[^—]{1,40}\bprofile$", re.IGNORECASE)
_SEPARATOR = re.compile(r"\s+[-—–|·]\s+")
_REPO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}$")
_HOST = re.compile(r"^(?:https?://)?(?:www\.)?(?P<host>(?:[a-z0-9-]+\.)+[a-z]{2,24})(?=[/:?#]|$)")


def _tab_title(title: str) -> str:
    """The page's own title, as pagecontrol.page_name gives it but keeping " - YouTube", which tells a YouTube page,
    and taking off a private window's ending too."""
    text = _PROFILE.sub("", _BROWSER.sub("", " ".join(title.split())))
    return re.sub(r"^\(\d+\)\s+", "", text).strip()


def site_host(address: str) -> str:
    """The site in an address as Firefox shows it ("deepmind.google/models/…" is deepmind.google); "" for none."""
    found = _HOST.match(address.strip().casefold())
    return found.group("host") if found else ""


def firefox_title(title: str, address: str = "", searched: str = "") -> Title:
    """What a Firefox title names, with the address bar (when OCR read it) and the last YouTube search spoken.

    A YouTube search and a video both have the title "<words> - YouTube"; the address tells them apart
    ("/results" or "/watch"), else the words searched last by voice.
    """
    text = _tab_title(title)
    if text in _NEW_TABS:
        return Title(view="new tab")
    if text == "YouTube" or text.endswith(" - YouTube"):
        return _youtube(text, address.casefold(), searched)
    home = _GITHUB_HOME.match(text)
    if text == "GitHub" or text.endswith(" · GitHub") or (home is not None and _REPO.match(home.group("repo"))):
        return _github(text)
    if text == "DuckDuckGo" or text.endswith(" at DuckDuckGo"):
        return _duckduckgo(text)
    paper = _arxiv(text)
    if paper is not None:
        return paper
    return _site_page(text, address)


def _youtube(text: str, address: str, searched: str) -> Title:
    if text == "YouTube":
        return Title(view="home", site="YouTube")
    name = text[: -len(" - YouTube")].strip()
    view = "watch"
    if "/results" in address or "search_query" in address:
        view = "search"
    elif "/shorts/" in address:
        view = "short"
    elif "/playlist" in address:
        view = "playlist"
    elif "/@" in address or "/channel/" in address or "/c/" in address:
        view = "channel"
    elif "/watch" not in address and searched and searched.casefold() == name.casefold():
        view = "search"
    return Title(view=view, name=name, site="YouTube", detail=name if view == "search" else "")


# A repository's own page: "GitHub - owner/name: about". "GitHub - Wikipedia" is Wikipedia's article.
_GITHUB_HOME = re.compile(r"^GitHub\s+-\s+(?P<repo>[^\s:]+)(?::\s.*)?$")


def _github(text: str) -> Title:
    """GitHub's titles: "GitHub - owner/name: about", "Issues · owner/name · GitHub", "Fix · Issue #4 · owner/name
    · GitHub", "name/README.md at main · owner/name · GitHub", "Repository search results · GitHub"."""
    if text == "GitHub":
        return Title(view="home", site="GitHub")
    found = _GITHUB_HOME.match(text)
    if found:
        repo = re.sub(r"\s*·\s*GitHub$", "", found.group("repo"))
        if _REPO.match(repo):
            return Title(view="repository", site="GitHub", detail=repo)
    parts = [part.strip() for part in text.split(" · ")]
    if parts[-1] == "GitHub":
        parts.pop()
    if not parts:
        return Title(view="home", site="GitHub")
    if re.match(r"^\w+(?: \w+)? search results$", parts[0]):
        return Title(view="search", site="GitHub", name=parts[0])
    index = next((at for at, part in enumerate(parts) if _REPO.match(part)), None)
    if index is None:
        return Title(view="page", site="GitHub", name=parts[0])
    repo, before = parts[index], parts[:index]
    if not before:
        return Title(view="repository", site="GitHub", detail=repo)
    section = before[-1]
    numbered = re.match(r"^(?P<kind>Issue|Pull Request|Discussion) #(?P<number>\d+)$", section)
    if numbered:
        kind = numbered.group("kind").casefold()
        what = f"{kind} #{numbered.group('number')}" + (f": {before[0]}" if len(before) > 1 else "")
        return Title(view=kind, site="GitHub", detail=repo, name=what)
    in_file = re.match(r"^(?P<path>.+?) at (?P<ref>\S+)$", section)
    if in_file:
        path = in_file.group("path")
        folder = repo.split("/", 1)[1] + "/"
        return Title(view="file", site="GitHub", detail=repo, name=path[len(folder):] if path.startswith(folder) else path)
    view = {"issues": "issues", "pull requests": "pull requests"}.get(section.casefold(), "section")
    return Title(view=view, site="GitHub", detail=repo, name=section)


def _duckduckgo(text: str) -> Title:
    if text == "DuckDuckGo":
        return Title(view="home", site="DuckDuckGo")
    query = text[: -len(" at DuckDuckGo")].strip()
    # A research site's search (voice_os.research) is limited to its domain: "site:nvidia.com isaac sim".
    limited = re.match(r"^site:(?P<domain>\S+)\s+(?P<words>.+)$", query)
    if limited:
        return Title(view="results", site="DuckDuckGo", detail=limited.group("words"), name=limited.group("domain"))
    return Title(view="results", site="DuckDuckGo", detail=query)


def _arxiv(text: str) -> Title | None:
    found = re.match(r"^\[(?P<id>\d{4}\.\d{4,5})(?:v\d+)?\]\s+(?P<title>.+)$", text)
    if found:
        return Title(view="paper", site="arXiv", detail=found.group("id"), name=found.group("title"))
    found = re.match(r"^(?:arXiv:)?(?P<id>\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?$", text)
    if found:
        return Title(view="pdf", site="arXiv", detail=found.group("id"))
    return None


_RESEARCH = frozenset(source.label for source in SOURCES)


def _site_page(text: str, address: str) -> Title:
    """Any other page: a known site (voice_os.sites.site_from_title) when its name is a whole part of the title
    ("Kalman filter - Wikipedia", "MIT News | Massachusetts Institute of Technology"), else the site in the address
    bar, else the title's last part when it is short, as most sites end their titles with their own name.

    A name inside a part is the page's own words: "Claude Code tutorial - Medium" is on Medium, not claude.ai. When
    several parts name sites, the last one is the site: "YouTube - Wikipedia" is Wikipedia's article on YouTube.
    """
    from voice_os.sites import SITES, Site, site_from_title

    segments = _SEPARATOR.split(text)
    known = site_from_title(text)
    by_name: dict[str, Site] = {}
    for site in ([known] if known is not None else []) + list(SITES.values()):
        for name in (site.title_token.casefold(), site.label.casefold()):
            by_name.setdefault(name, site)
    for segment in reversed(segments):
        found = by_name.get(segment.casefold())
        if found is not None:
            return Title(view="research" if found.label in _RESEARCH else "page", site=found.label,
                         name=_without_part(text, segment))
    host = site_host(address)
    if host:
        return Title(view="page", site=host, name=text)
    last = segments[-1] if len(segments) > 1 else ""
    if last and len(last) <= 30 and len(last.split()) <= 4:
        return Title(view="page", site=last, name=_without_part(text, last))
    return Title(view="page", name=text)


def _without_part(text: str, part: str) -> str:
    """The title without one of its parts and the separator next to it."""
    found = re.search(rf"(?:^|\s+[-—–|·]\s+){re.escape(part)}(?=\s+[-—–|·]\s+|$)", text)
    if found is None:
        return text
    rest = text[: found.start()] + text[found.end():]
    return re.sub(r"^\s*[-—–|·]\s+", "", rest).strip()


# File managers by WM_CLASS; Thunar is this laptop's (voice_os.apps "files").
_FILE_MANAGERS = ("thunar", "nautilus", "nemo", "caja", "pcmanfm", "dolphin")


def folder_title(title: str) -> Title:
    """Thunar's title: "Lab Projects - Thunar" (or "- File Manager"); a full path names its last folder."""
    name = plain_title(title).split(" - ")[0].strip()
    if "/" in name and name != "/":
        name = Path(name).name or name
    return Title(view="folder", name=name)


def editor_title(title: str) -> Title:
    """A text editor's title: "*notes.txt - Mousepad" is notes.txt, not saved."""
    unsaved = re.match(r"^\s*[*●•]", title) is not None
    name = re.sub(r"\s+-\s+[^-]+$", "", plain_title(title)).strip()
    return Title(view="untitled" if name.startswith("Untitled") else "file", name=name, unsaved=unsaved)


def other_title(title: str) -> Title:
    """Any other window: most end their title with the app's name ("Untitled 1 - LibreOffice Writer")."""
    text = " ".join(title.split())
    parts = text.rsplit(" - ", 1)
    if len(parts) == 2 and 0 < len(parts[1]) <= 30:
        return Title(view="window", name=parts[0], detail=parts[1])
    return Title(view="window", name=text)


def parse_title(kind: str, title: str) -> Title:
    """What the title of a window of this kind names (title only, no OCR)."""
    if kind == "code":
        return code_title(title)
    if kind == "browser":
        return firefox_title(title)
    if kind == "files":
        return folder_title(title)
    if kind == "editor":
        return editor_title(title)
    if kind == "terminal":
        return Title(view="terminal", name=" ".join(title.split()))
    return other_title(title)


# ---------------------------------------------------------------------------------------------------------------
# Words read on a window


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.casefold())


def _texty(word: Word, conf: float = 40) -> bool:
    """A word that is text, not an icon read as letters: two letters or more, read with some confidence."""
    return word.conf >= conf and len(re.findall(r"[A-Za-z]", word.text)) >= 2


def _text_height(words: Sequence[Word]) -> int:
    heights = [word.height for word in words if word.conf >= 60 and re.search(r"[A-Za-z]{3}", word.text)]
    return max(8, round(statistics.median(heights))) if heights else TEXT_HEIGHT


def _rows(words: Sequence[Word]) -> list[list[Word]]:
    """Words by OCR line, each left to right, the lines top to bottom."""
    lines: dict[tuple[int, int, int], list[Word]] = {}
    for word in words:
        if word.text.strip():
            lines.setdefault(word.line, []).append(word)
    rows = [sorted(line, key=lambda word: word.left) for line in lines.values()]
    return sorted(rows, key=lambda row: (min(word.top for word in row), row[0].left))


def _runs(row: Sequence[Word], gap: float) -> list[list[Word]]:
    """A line cut where the space between two words is wider than ``gap``: the columns of a window share lines."""
    runs: list[list[Word]] = []
    for word in sorted(row, key=lambda item: item.left):
        if runs and word.left - (runs[-1][-1].left + runs[-1][-1].width) <= gap:
            runs[-1].append(word)
        else:
            runs.append([word])
    return runs


def _center(word: Word) -> float:
    return word.top + word.height / 2


def _named(words: Sequence[Word], names: dict[str, str], size: int, longest: int = 3) -> list[tuple[str, Word, Word]]:
    """Known names in a row of words, left to right: (the name as said, its first word, its last word).

    A name may be read as several words ("Claude Code") or as one ("Claudecode"); case and punctuation do not count.
    A tab's close button is never part of a name: "Code" and the "X" after it are not "Codex".
    """
    ordered = sorted(words, key=lambda word: word.left)
    found: list[tuple[str, Word, Word]] = []
    index = 0
    while index < len(ordered):
        for count in range(min(longest, len(ordered) - index), 0, -1):
            chunk = ordered[index : index + count]
            close = all(after.left - (before.left + before.width) <= 1.5 * size
                        for before, after in zip(chunk, chunk[1:], strict=False))
            key = _squash("".join(word.text for word in chunk))
            if close and key in names and not any(_close_mark(word.text.strip()) for word in chunk):
                found.append((names[key], chunk[0], chunk[-1]))
                index += count
                break
        else:
            index += 1
    return found


def _titles(words: Sequence[Word], names: dict[str, str], size: int, longest: int = 3) -> list[tuple[str, Word, Word]]:
    """Known names that stand as titles, left to right: in each run of close words they make up at least half of
    the words, so a line that mentions them ("Ask Codex or use the Chat view") is not a part's title row."""
    kept: list[tuple[str, Word, Word]] = []
    for run in _runs(words, 2 * size):
        found = _named(run, names, size, longest)
        texty = [word for word in run if _texty(word, 0)]
        named = [word for word in texty if any(first.left <= word.left <= last.left for _name, first, last in found)]
        if found and 2 * len(named) >= len(texty):
            kept.extend(found)
    return kept


def _gutters(words: Sequence[Word], width: int, least: int) -> list[tuple[int, int]]:
    """Columns of the window that no word covers, at least ``least`` pixels wide, left to right."""
    covered = bytearray(max(0, width))
    for word in words:
        start, end = max(0, word.left), min(width, word.left + word.width)
        if end > start:
            covered[start:end] = b"\x01" * (end - start)
    gaps: list[tuple[int, int]] = []
    x = 0
    while x < width:
        if covered[x]:
            x += 1
            continue
        start = x
        while x < width and not covered[x]:
            x += 1
        if x - start >= least:
            gaps.append((start, x))
    return gaps


def _clean(text: str) -> str:
    """OCR text without the stray marks icons leave at its ends ("[Remember Where You": a favicon's edge)."""
    text = re.sub(r"^[^\w.(\[]+|[^\w.)\]]+$", "", " ".join(text.split()))
    for opening, closing in (("(", ")"), ("[", "]")):
        if text.startswith(opening) and closing not in text:
            text = text[1:].lstrip()
    return text


def _close_mark(text: str) -> bool:
    """A tab's close button or unsaved dot as OCR reads it: "x", "×", "x}", "XM" (the next tab's icon glued on)."""
    return (len(text) <= 2 and text[:1] in {"x", "X", "×", "✕"}) or text in {"●", "•"}


def _without_icon(words: Sequence[Word], size: int) -> list[Word]:
    """The words after an icon read as letters: a short first word ("&", "@&", "BR", "Wi", "fl", "M") set apart
    from the next word by more than a space between words (side bar icons sat 8 to 9 px before names whose words
    were 4 to 5 px apart, 2026-11-01)."""
    items = list(words)
    if len(items) >= 2:
        first, second = items[0], items[1]
        apart = second.left - (first.left + first.width)
        if len(first.text) <= 3 and (not first.text.isalnum() or apart >= 0.55 * size or first.conf < 30):
            return items[1:]
    return items


def _name_like(text: str) -> bool:
    return re.search(r"[A-Za-z]{3}", text) is not None or re.search(r"\w\.\w", text) is not None


def tab_names(words: Sequence[Word], size: int) -> list[str]:
    """Tab titles in a row of words, left to right: cut at close buttons and wide gaps, icons dropped.

    The words after the "+" that opens a new tab are the window's own buttons.
    """
    groups: list[list[Word]] = [[]]
    for word in sorted(words, key=lambda item: item.left):
        text = word.text.strip()
        if text == "+":
            break
        if _close_mark(text):
            groups.append([])
            continue
        current = groups[-1]
        if current and word.left - (current[-1].left + current[-1].width) > 1.8 * size:
            groups.append([word])
        else:
            current.append(word)
    names = []
    for group in groups:
        kept = _without_icon(group, size)
        text = _clean(" ".join(word.text for word in kept))
        if text and _name_like(text):
            names.append(text)
    return names


# ---------------------------------------------------------------------------------------------------------------
# VS Code's parts


_MENU = frozenset({"File", "Edit", "Selection", "View", "Go", "Run", "Terminal", "Help"})
_SIDE_VIEWS = {_squash(name): name for name in (
    "Explorer", "Search", "Source Control", "Run and Debug", "Extensions", "Testing", "Remote Explorer",
    "GitHub Actions", "GitLens", "GitLens Inspect", "Docker", "Containers", "Kubernetes", "Jupyter", "Bookmarks",
    "Todo Tree", "SQLTools", "Database", "Python", "Timeline", "Outline", "NPM Scripts",
)}
_SECONDARY_VIEWS = {_squash(name): name for name in (
    "Chat", "Claude Code", "Codex", "Copilot", "Copilot Chat", "GitHub Copilot Chat", "Outline", "Timeline",
)}
_PANEL_TABS = {_squash(name): name for name in (
    "Problems", "Output", "Debug Console", "Terminal", "Ports", "Comments", "GitLens", "Test Results", "SQL Console",
    "Query Results", "Jupyter", "Spell Checker", "Serial Monitor", "Playwright", "Azure",
)}
# Explorer sections that are not files or folders.
_SECTIONS = frozenset(_squash(name) for name in (
    "Open Editors", "Outline", "Timeline", "NPM Scripts", "Folders", "Java Projects", "Maven", "Gradle",
    "No Folder Opened",
))
# Sections whose own lines are not the folder's files: open editors, a file's symbols, its commits, scripts.
_NOT_FILES = frozenset(_squash(name) for name in (
    "Open Editors", "Outline", "Timeline", "NPM Scripts", "Java Projects", "Maven", "Gradle",
))
_CHEVRONS = frozenset({">", "v", "V", "›", "⌄", "∨", "»"})


def code_regions(words: Sequence[Word], width: int, height: int, editor: str = "") -> tuple[Region, ...]:
    """VS Code's parts from the words of one window picture, top to bottom and left to right.

    The side bar's view name, the active editor's tab (``editor``, from the title) and the secondary side bar's
    titles share one row below the title bar; that row gives the tab row. Column edges come from the empty columns
    in the words under it. A part is named only when words show it: nothing is said about a part not read.
    """
    if not words or width <= 0 or height <= 0:
        return ()
    size = _text_height(words)
    rows = _rows(words)
    menu_lines = {row[0].line for row in rows if sum(word.text in _MENU for word in row) >= 3}
    top_rows = [row for row in rows if row[0].line not in menu_lines and min(word.top for word in row) < 0.22 * height]
    active = [word for row in top_rows for word in row if editor and _squash(word.text) == _squash(editor)]

    def on_row(word: Word, anchor: Word | None) -> bool:
        return anchor is None or abs(_center(word) - _center(anchor)) <= 1.2 * size

    def leads(found: tuple[str, Word, Word]) -> bool:
        """No name before it on its row but the activity bar's icons: the side bar's header opens the tab row, while
        a tab that names a view ("Extension: Python", the side bar closed) has its own words or other tabs first."""
        first = found[1]
        return not any(word.left + word.width <= first.left and word.left + word.width > 4.5 * size
                       and on_row(word, first) and _name_like(word.text) for word in words)

    def a_tab(found: tuple[str, Word, Word]) -> bool:
        """An editor's tab, not a title of the secondary side bar: the editor the title names ("Claude Code", which
        voice_os.agents opens in an editor tab), or a name with a tab's close button or unsaved dot right after it."""
        name, _first, last = found
        end = last.left + last.width
        return (bool(editor) and _squash(name) == _squash(editor)) or any(
            _close_mark(word.text.strip()) and end <= word.left <= end + 2 * size and on_row(word, last)
            for word in words)

    def titles_from(found: list[tuple[str, Word, Word]]) -> list[tuple[str, Word, Word]]:
        """The secondary side bar's titles in one row: from the first name that is not an editor's tab."""
        start = next((at for at, item in enumerate(found) if not a_tab(item)), len(found))
        return found[start:]

    # The topmost row that names a view, on the active tab's row when that tab was read: a folder called "search"
    # further down the explorer, or a line of the editor that says "Python", is not the header; nor is a tab.
    header = next((found for row in top_rows
                   for found in _titles([word for word in row if word.left < 0.4 * width], _SIDE_VIEWS, size)
                   if on_row(found[1], active[0] if active else None) and leads(found)), None)
    level = header[1] if header else (active[0] if active else None)
    secondary = next((found for found in (
        titles_from([item for item in _titles([word for word in row if word.left > 0.45 * width], _SECONDARY_VIEWS,
                                              size) if on_row(item[1], level)]) for row in top_rows) if found), [])
    anchors = [found[1] for found in ([header] if header else [])] + active + [found[1] for found in secondary]
    status_top = height - round(2.6 * size)
    regions: list[Region] = []
    if anchors:
        row_y = _center(anchors[0])
        band = [word for word in words if word.line not in menu_lines and abs(_center(word) - row_y) <= 1.2 * size]
        band_top = min(word.top for word in band)
        band_bottom = max(word.top + word.height for word in band)
    else:
        band, band_top, band_bottom = [], 0, round(0.1 * height)
    body = [word for word in words if band_bottom < word.top < status_top and _texty(word)]
    gutters = _gutters(body, width, size)
    activity = [word for word in words if word.left + word.width <= 4.5 * size and band_top <= word.top < status_top]
    side_left = header[1].left - size if header else 0
    side_right = side_left
    if header:
        edge = next((gap for gap in gutters if gap[0] >= header[1].left + 6 * size), None)
        if edge is not None:
            side_right = edge[0] + size
        else:
            later = [word for word in band if word.left > header[2].left + header[2].width + 3 * size]
            side_right = min(word.left for word in later) - size // 2 if later else round(0.3 * width)
        # The side bar reaches at least past the words beside its header, such as Run and Debug's configuration:
        # under a view of short lines the first empty column is left of its edge.
        own = next((run for run in _runs([word for word in band if word.line == header[1].line], 2 * size)
                    if header[1] in run), [])
        if own:
            side_right = max(side_right, own[-1].left + own[-1].width + size)
    elif len(activity) >= 3:
        side_right = max(word.left + word.width for word in activity) + size // 2
    secondary_left = min(found[1].left for found in secondary) - size if secondary else width
    # The activity bar is the strip left of the side bar (48 px here; the header starts at the edge when it is
    # hidden), or, with the side bar closed, a column of icons read as three marks or more.
    if header and side_left >= 3 * size:
        regions.append(Region(ACTIVITY, (0, band_top, side_left, status_top - band_top)))
    elif not header and len(activity) >= 3:
        right = max(word.left + word.width for word in activity) + 2
        regions.append(Region(ACTIVITY, (0, band_top, right, status_top - band_top)))
    if header:
        regions.append(Region(SIDE, (side_left, band_top, side_right - side_left, status_top - band_top),
                              (header[0],), label=header[0]))
    tabs = tab_names([word for word in band if side_right <= word.left < secondary_left], size)
    if tabs:
        regions.append(Region(TABS, (side_right, band_top, secondary_left - side_right, band_bottom - band_top),
                              tuple(tabs)))
    panel = _panel(words, size, side_right, secondary_left, band_bottom, status_top)
    editor_bottom = panel.box[1] if panel is not None else status_top
    if tabs or editor:
        regions.append(Region(EDITOR, (side_right, band_bottom, secondary_left - side_right, editor_bottom - band_bottom)))
    if panel is not None:
        regions.append(panel)
    if secondary:
        regions.append(Region(SECONDARY, (secondary_left, band_top, width - secondary_left, status_top - band_top),
                              tuple(found[0] for found in secondary)))
    # A word is in the status bar by its middle: OCR boxes of its icons reach above it ("$e" 32 px high).
    if any(_center(word) >= status_top and _texty(word, 0) for word in words):
        regions.append(Region(STATUS, (0, status_top, width, height - status_top)))
    return tuple(regions)


def _panel(words: Sequence[Word], size: int, left: int, right: int, top: int, bottom: int) -> Region | None:
    """The panel under the editor, found by the row of its tab names: two or more of them, or one in capitals
    (Problems, Output, Debug Console, Terminal, Ports), standing as titles (_titles), so a line of the editor that
    mentions them ("the output and the problems") is not the panel. Its contents, a terminal's included, are never
    read."""
    lower = top + 0.3 * (bottom - top)
    inside = [word for word in words if left <= word.left < right and lower <= word.top < bottom]
    for row in _rows(inside):
        found = _titles(row, _PANEL_TABS, size, longest=2)
        if len(found) >= 2 or (len(found) == 1 and found[0][1].text.isupper() and len(found[0][1].text) >= 5):
            panel_top = min(item[1].top for item in found) - size
            return Region(PANEL, (left, panel_top, right - left, bottom - panel_top), tuple(item[0] for item in found))
    return None


def side_entries(words: Sequence[Word], box: tuple[int, int, int, int], workspace: str = "") -> list[Entry]:
    """The lines of VS Code's side bar inside ``box``, top to bottom.

    Read on 2026-11-01, an explorer line is an arrow (folders only), an icon read as one to three marks ("&", "BR",
    "Wi"), then the name; git and problem marks sit at the right edge. Sections such as Outline and Timeline, and
    the workspace's own folder, are headers, not entries, and the lines of an open Outline (a file's symbols),
    Timeline (its commits) or Open Editors are left out: they are not the folder's files.
    """
    left, top, width, height = box
    inside = [word for word in words
              if left <= word.left < left + width and top <= word.top < top + height and word.text.strip()]
    size = _text_height(inside)
    entries: list[Entry] = []
    other = False
    for row in _rows(inside):
        runs = _runs(row, 2 * size)
        line = runs[0]
        # A short mark far right of the name is a git or problem mark ("M", "2", a dot), not part of it.
        line += [word for run in runs[1:] for word in run if len(word.text) > 2]
        folder = line[0].text in _CHEVRONS and len(line) > 1
        if folder:
            line = line[1:]
        name = _clean(" ".join(word.text for word in _without_icon(line, size)))
        if not name or not re.search(r"[A-Za-z0-9]", name):
            continue
        section = _squash(name) in _SECTIONS or bool(workspace and _squash(name) == _squash(workspace))
        if section:
            other = _squash(name) in _NOT_FILES
        elif other:
            continue
        entries.append(Entry(name, folder=folder and not section, section=section))
    return entries


# The problems item: an error icon read as one or two marks, the count, a warning sign read as "A", the count
# ("@WOAO0", "WOAO", "@oAo" for none, 2026-11-01).
_PROBLEMS = re.compile(r"(?:^|\s)\S{0,2}\s?(?P<errors>[0-9Oo]{1,4})\s?[A⚠Δ△]\s?(?P<warnings>[0-9Oo]{1,4})(?=\s|$)")
_POSITION = re.compile(r"\bLn\s?(?P<line>\d+),?\s?Col\s?(?P<column>\d+)")
_EOL = re.compile(r"\b(?:CRLF|LF)\b")
# The indentation and the encoding with its line ending: items of the status bar that a line of text rarely holds.
_SETTINGS = re.compile(r"\bSpaces:\s?\d|\bTab Size:\s?\d|\bUTF-?(?:8|16)\b.*\b(?:CRLF|LF)\b")
_LANGUAGES = (
    "Plain Text", "Python", "Markdown", "JSON with Comments", "JSON Lines", "JSON", "TypeScript JSX", "TypeScript",
    "JavaScript JSX", "JavaScript", "HTML", "CSS", "SCSS", "Less", "YAML", "TOML", "XML", "Shell Script",
    "Dockerfile", "Makefile", "CMake", "C++", "C#", "Go", "Rust", "Java", "Kotlin", "Swift", "Dart", "Ruby", "PHP",
    "SQL", "LaTeX", "BibTeX", "Lua", "Julia", "Perl", "Haskell", "Scala", "Batch", "PowerShell", "Log", "Ignore",
    "Properties", "Ini", "Diff", "Git Commit Message", "Jupyter", "Vue", "Svelte", "GraphQL", "Terraform", "C", "R",
)
# Branch names said only when the status bar shows them: the branch icon reads as one or two letters glued to the
# name ("Jemain*", "fgmain*"), so other names need the repository's own HEAD to be told from the icon.
_BRANCHES = ("main", "master", "develop", "dev", "trunk")


def status_bar(words: Sequence[Word], width: int, head: str = "") -> StatusBar:
    """VS Code's status bar from its words: the branch, the error and warning counts, the cursor's line and column,
    the language, and the other words there. ``head`` is the branch the workspace's repository has checked out.

    The words count as the status bar only when they show one of its own items: the problems item (always there),
    the cursor's position, the indentation, or the encoding and line ending. With the status bar hidden (or in Zen
    mode) the bottom of the window is the editor or the panel's terminal, whose lines are never said: an empty
    StatusBar comes back.
    """
    ordered = sorted((word for word in words if word.text.strip()), key=lambda word: word.left)
    if not ordered:
        return StatusBar()
    size = _text_height(ordered)
    left = [word for word in ordered if word.left < width / 2]
    left_text = " ".join(word.text for word in left)
    right_text = " ".join(word.text for word in ordered if word.left >= width / 2)
    whole = " ".join(word.text for word in ordered)
    problems = _PROBLEMS.search(left_text)
    position = _POSITION.search(whole)
    if problems is None and position is None and _SETTINGS.search(whole) is None:
        return StatusBar()
    branch, changed = _branch(left[:4], head)
    errors = warnings = None
    if problems:
        errors = int(re.sub("[Oo]", "0", problems.group("errors")))
        warnings = int(re.sub("[Oo]", "0", problems.group("warnings")))
    language = _language(right_text)
    used = re.compile(r"\bLn\s?\d|\bCol\s?\d|Spaces|Tab Size|UTF|\bLF\b|CRLF")
    other = []
    for run in _runs(ordered, 1.5 * size):
        # An icon read as a mark or a digit sits apart before its words ("1 12 files" for "{} 12 files").
        text = _clean(" ".join(word.text for word in _without_icon(run, size)))
        words_in = re.findall(r"[A-Za-z]{3,}", text)
        texty = len(words_in) >= 2 or (len(words_in) == 1 and len(words_in[0]) >= 5 and run[0].conf >= 60)
        if (not texty or used.search(text) or (branch and branch in text)
                or (language and _squash(language) in _squash(text))):
            continue
        other.append(text)
    return StatusBar(branch=branch, changed=changed, errors=errors, warnings=warnings,
                     line=int(position.group("line")) if position else None,
                     column=int(position.group("column")) if position else None,
                     language=language, other=tuple(other))


def _branch(words: Sequence[Word], head: str) -> tuple[str, bool]:
    for word in words:
        token = word.text.strip()
        bare = token.rstrip("*")
        if head and (bare == head or (bare.endswith(head) and len(bare) - len(head) <= 3)):
            return head, token.endswith("*")
    for word in words:
        token = word.text.strip()
        bare = token.rstrip("*")
        for name in _BRANCHES:
            if bare == name or (bare.endswith(name) and len(bare) - len(name) <= 2 and not bare[0].islower()):
                return name, token.endswith("*")
    return "", False


def _spaced(name: str) -> str:
    """A pattern for a name whose words OCR may glue together ("PlainText")."""
    return r"\s?".join(re.escape(part) for part in name.split())


def _language(text: str) -> str:
    """The language mode: the words after the line ending (LF or CRLF), or a known name of three letters or more
    anywhere (the line ending is not always shown)."""
    after = _EOL.search(text)
    tail = text[after.end():] if after else ""
    tail = re.sub(r"^\s*[{}()\[\]<>/\\]+\s*", " ", tail).strip()
    for name in _LANGUAGES:
        if re.match(_spaced(name) + r"(?![\w+#])", tail, re.IGNORECASE):
            return name
    for name in _LANGUAGES:
        if len(name) > 2 and re.search(rf"(?<![\w+#]){_spaced(name)}(?![\w+#])", text):
            return name
    return ""


def _first_bytes(path: Path, limit: int = 512) -> str:
    """The start of a regular file (never a pipe or a device, which could block)."""
    if not path.is_file():
        raise OSError(f"not a file: {path.name}")
    with path.open(encoding="utf-8", errors="replace") as handle:
        return handle.read(limit).strip()


def head_branch(files: Any, workspace: str) -> str:
    """The branch checked out in the approved project VS Code has open; "" when unknown.

    Only a folder in config/approved-roots.txt counts (voice_os.files), and only its git HEAD is read, a few hundred
    bytes: .git/HEAD, or for a git worktree, whose .git is a file naming its folder in the main repository, the HEAD
    there.
    """
    if files is None or not workspace:
        return ""
    try:
        root = files.by_folder(workspace)
    except Exception:
        return ""
    if root is None:
        return ""
    git = Path(root.path) / ".git"
    try:
        if git.is_file():
            pointer = _first_bytes(git)
            if not pointer.startswith("gitdir:"):
                return ""
            folder = Path(pointer[len("gitdir:"):].strip())
            git = folder if folder.is_absolute() else Path(root.path) / folder
        head = _first_bytes(git / "HEAD")
    except OSError:
        return ""
    found = re.match(r"^ref: refs/heads/(\S+)$", head)
    return found.group(1) if found else ""


# ---------------------------------------------------------------------------------------------------------------
# Firefox's parts

# Firefox's tab strip and toolbar, in lines of text: 45 px of tabs, then the address, about 90 px in all here.
_CHROME_LINES = 7.5


def firefox_regions(words: Sequence[Word], width: int, height: int) -> tuple[tuple[Region, ...], str]:
    """Firefox's tab strip, address bar, page and first headings from one window picture, and the address read.

    The address bar is the lowest address in the browser's own rows, the tab strip and the toolbar (a tab's title
    may hold an address too), never further down, where a page's "README.md" or "parse.py" reads like an address;
    the tabs are the rows above it. Headings are the page's lines set larger than its body text.
    """
    if not words or width <= 0 or height <= 0:
        return (), ""
    size = _text_height(words)
    chrome = round(_CHROME_LINES * size)
    near_top = [word for word in words if word.top < min(height / 4, chrome) and site_host(word.text)]
    address = max(near_top, key=lambda word: word.top) if near_top else None
    regions: list[Region] = []
    if address is not None:
        chrome = address.top + address.height + round(1.5 * size)
        on_line = [word for word in words if word.line == address.line and word.left >= address.left]
        typed = " ".join(word.text for word in _runs(on_line, 2 * size)[0])
        tab_words = [word for word in words if word.top + word.height <= address.top - 1]
        regions.append(Region(ADDRESS, (0, address.top - size, width, address.height + 2 * size),
                              (site_host(address.text),)))
    else:
        typed = ""
        tab_words = [word for word in words if word.top + word.height <= round(3.8 * size)]
    tabs = tab_names(tab_words, size)
    if tabs:
        regions.insert(0, Region(TAB_STRIP, (0, 0, width, max(word.top + word.height for word in tab_words)), tuple(tabs)))
    regions.append(Region(PAGE, (0, chrome, width, height - chrome)))
    headings = page_headings([word for word in words if word.top >= chrome], size)
    if headings:
        regions.append(Region(TITLES, (0, chrome, width, height - chrome), tuple(headings)))
    return tuple(regions), typed


def page_headings(words: Sequence[Word], size: int, count: int = 3) -> list[str]:
    """The first lines on a page set larger than its body text: runs of words at least 1.3 times as tall as the
    lower third of the page's run heights (body text, menus and links)."""
    runs = []
    for row in _rows(words):
        for run in _runs(row, 2 * size):
            texty = [word for word in run if _texty(word, 50)]
            if texty:
                runs.append((statistics.median(word.height for word in texty), run))
    if not runs:
        return []
    heights = sorted(height for height, _run in runs)
    body = heights[len(heights) // 3]
    found = []
    for height, run in runs:
        text = _clean(" ".join(word.text for word in run))
        if height >= 1.3 * body and len(text) <= 120 and re.search(r"[A-Za-z]{3}", text) and text not in found:
            found.append(text)
        if len(found) >= count:
            break
    return found


# ---------------------------------------------------------------------------------------------------------------
# Reading the window in front


def _app(kind: str, label: str) -> tuple[str, str]:
    if kind == "other" and any(name in label.casefold() for name in _FILE_MANAGERS):
        return "files", "Files"
    return kind, label


def _read(screen: Any, wid: int) -> list[Word]:
    """Words on the window from a screenshot deleted as soon as it is read; [] when it cannot be read."""
    try:
        return list(screen.words_private(wid))
    except Exception:
        return []


def words_in(screen: Any, wid: int, box: tuple[int, int, int, int], *, scale: int, psm: int) -> list[Word]:
    """Words of one part of the window read alone and larger (Screen.region_words); [] when it cannot be read."""
    try:
        return list(screen.region_words(wid, box, scale=scale, psm=psm))
    except Exception:
        return []


def read_context(desktop: Any, screen: Any = None, *, ocr: bool = True, files: Any = None, searched: str = "",
                 status: bool = True, cancel: Any = None) -> Place:
    """The window in front (under Voice OS's own window) and what it shows.

    Without ``ocr`` or a screen only its title is read, which is quick enough for context_line every few seconds.
    OCR reads VS Code and Firefox only, never a dialog. VS Code's status bar is read again alone when ``status``;
    ``files`` (the approved roots) lets the branch be checked against the repository's HEAD. ``searched`` is the
    last YouTube search spoken.
    """
    seen = observe(desktop)
    if seen.window_id is None:
        return Place()
    wid = seen.window_id
    kind, label = _app(seen.app_kind, seen.app_label)
    try:
        geometry = tuple(int(value) for value in desktop.geometry(wid))
    except Exception:
        geometry = ()
    box = (geometry[0], geometry[1], geometry[2], geometry[3]) if len(geometry) == 4 else (0, 0, 0, 0)
    try:
        dialog = str(desktop.window_kind(wid)) == "dialog"
    except Exception:
        dialog = False
    parts = firefox_title(seen.title, searched=searched) if kind == "browser" else parse_title(kind, seen.title)
    place = Place(kind, label, wid, box, seen.title, parts, dialog=dialog)
    if not ocr or screen is None or dialog or kind not in {"code", "browser"}:
        return place
    if cancel is not None:
        cancel.check()
    words = _read(screen, wid)
    if not words:
        return place
    # The picture's size: the window's, or as far as words reach when its geometry is not known.
    width = box[2] or max(word.left + word.width for word in words)
    height = max(box[3], max(word.top + word.height for word in words))
    if kind == "browser":
        regions, typed = firefox_regions(words, width, height)
        parts = firefox_title(seen.title, address=typed, searched=searched)
        return Place(kind, label, wid, box, seen.title, parts, regions, read=True)
    regions = code_regions(words, width, height, editor=parts.name)
    bar: StatusBar | None = None
    found = next((region for region in regions if region.name == STATUS), None)
    if found is not None:
        if cancel is not None:
            cancel.check()
        strip = words_in(screen, wid, found.box, scale=3, psm=7) if status else []
        shown = strip or [word for word in words if _center(word) >= found.box[1]]
        bar = status_bar(shown, width, head_branch(files, parts.workspace))
        if bar.empty():
            # No status bar item there: the words at the bottom are the editor's or the terminal's, not a part.
            regions = tuple(region for region in regions if region.name != STATUS)
            bar = None
    return Place(kind, label, wid, box, seen.title, parts, regions, bar, read=True)


# ---------------------------------------------------------------------------------------------------------------
# What is said


def _safe(text: str) -> str:
    """The text, or "" when a line of it looks like a key or a password (voice_os.files._withhold)."""
    from voice_os.files import _withhold

    _kept, withheld = _withhold(text)
    return "" if withheld else text


def _and(items: Sequence[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _listed(names: Sequence[str], limit: int = MAX_NAMES) -> str:
    shown = ", ".join(names[:limit])
    return shown + (f", and {len(names) - limit} more" if len(names) > limit else "")


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _tidy(text: str) -> str:
    """No second stop after a name that ends with its own: "Save changes?." is "Save changes?", "Laye...." is
    "Laye..."."""
    return re.sub(r"([?!…]|\.\.\.)\.(?=\s|$)", r"\1", text)


def _app_name(place: Place) -> str:
    """The app's name as a line starts with it: the terminal is "Terminal"."""
    return "Terminal" if place.kind == "terminal" else place.label


_CODE_SAID = {
    "welcome": "on the Welcome page",
    "settings": "in Settings",
    "shortcuts": "in Keyboard Shortcuts",
    "extension": "on the page of the {name} extension",
    "agent": "in the {name} tab",
    "tool output": "reading a coding agent's {name}",
    "diff": "comparing changes to {name}",
    "untitled": "in {name}, a new file",
    "terminal": "in a terminal tab",
    "file": "editing {name}",
}
_VIEWS_SAID = {"Explorer": "the explorer", "Extensions": "the extensions view", "Outline": "the outline",
               "Timeline": "the timeline"}


def _code_sentence(parts: Title) -> str:
    said = ["You are in VS Code"]
    if parts.workspace:
        said.append(f"in the {parts.workspace} workspace")
    if parts.view:
        said.append(_CODE_SAID.get(parts.view, "editing {name}").format(name=parts.name))
        if parts.unsaved:
            said.append("not saved")
    else:
        said.append("with no file open" if parts.workspace else "with no folder or file open")
    return ", ".join(said) + "."


def _code_layout(place: Place) -> str:
    said = []
    side = place.region(SIDE)
    if side is not None:
        said.append(f"{_VIEWS_SAID.get(side.label, side.label)} is open on the left")
    tabs = place.region(TABS)
    if tabs is not None and len(tabs.items) > 1:
        said.append(f"{len(tabs.items)} editor tabs are open")
    panel = place.region(PANEL)
    if panel is not None:
        said.append(f"the panel at the bottom has {_and(panel.items)}")
    secondary = place.region(SECONDARY)
    if secondary is not None:
        said.append(f"{_and(secondary.items)} {'is' if len(secondary.items) == 1 else 'are'} on the right")
    if not said:
        return ""
    text = "; ".join(said)
    return text[:1].upper() + text[1:] + "."


def status_said(bar: StatusBar) -> str:
    """"branch main with changes not committed, no errors or warnings, line 12, column 4, Python"."""
    said = []
    if bar.branch:
        said.append(f"branch {bar.branch}" + (" with changes not committed" if bar.changed else ""))
    if bar.errors is not None and bar.warnings is not None:
        if bar.errors == bar.warnings == 0:
            said.append("no errors or warnings")
        else:
            errors = _count(bar.errors, "error") if bar.errors else "no errors"
            warnings = _count(bar.warnings, "warning") if bar.warnings else "no warnings"
            said.append(f"{errors} and {warnings}")
    if bar.line is not None and bar.column is not None:
        said.append(f"line {bar.line}, column {bar.column}")
    if bar.language:
        said.append(bar.language)
    return ", ".join(said)


_FIREFOX_SAID = {
    "home": "on the home page",
    "watch": "watching {name}",
    "search": "on the results for {name}",
    "channel": "on the channel {name}",
    "short": "watching the short {name}",
    "playlist": "on the playlist {name}",
}


def _firefox_sentence(parts: Title) -> str:
    if parts.view == "new tab":
        return "You are in Firefox, on a new tab."
    if parts.site == "YouTube":
        return f"You are in Firefox on YouTube, {_FIREFOX_SAID[parts.view].format(name=parts.name)}."
    if parts.site == "GitHub":
        if parts.view in {"home", "search", "page"} or not parts.detail:
            return "You are in Firefox on GitHub" + (f", on {parts.name}." if parts.name else ", on the home page.")
        named = f"the file {parts.name}" if parts.view == "file" else parts.name
        return f"You are in Firefox on GitHub: {parts.detail}" + (f", {named}." if named else ".")
    if parts.site == "DuckDuckGo":
        if parts.view == "home":
            return "You are in Firefox on DuckDuckGo."
        return f"You are in Firefox on DuckDuckGo, on the results for {parts.detail}" + (
            f" on {parts.name}." if parts.name else ".")
    if parts.view == "paper":
        return f"You are in Firefox on arXiv, on paper {parts.detail}: {parts.name}."
    if parts.view == "pdf":
        return f"You are in Firefox on arXiv, reading the PDF of paper {parts.detail}."
    if parts.site:
        return f"You are in Firefox on {parts.site}" + (f": {parts.name}." if parts.name else ".")
    return f"You are in Firefox: {parts.name}."


def _first_sentence(place: Place) -> str:
    parts = place.parts
    if place.dialog:
        app = _app_name(place)
        article = "an" if app[:1].casefold() in {"a", "e", "i", "o", "u"} else "a"
        return f"You are in {article} {app} dialog: {' '.join(place.title.split())}."
    if place.kind == "code":
        return _code_sentence(parts)
    if place.kind == "browser":
        return _firefox_sentence(parts)
    if place.kind == "files":
        return f"You are in Files, in the folder {parts.name}."
    if place.kind == "editor":
        what = f"in {parts.name}, a new file" if parts.view == "untitled" else f"editing {parts.name}"
        return f"You are in {place.label}, {what}" + (", not saved." if parts.unsaved else ".")
    if place.kind == "terminal":
        return f"You are in the terminal: {parts.name}." if parts.name else "You are in the terminal."
    app = parts.detail or place.label
    return f"You are in {app}: {parts.name}." if parts.name and parts.name != app else f"You are in {app}."


def describe_place(place: Place) -> str:
    """One to three sentences: the app and what its title names, its open parts, and the status bar or headings."""
    if place.window_id is None:
        return "I cannot see a window in front."
    first = _safe(_first_sentence(place))
    said = [first or f"You are in {place.label}; I left out its title because it may hold a secret."]
    if place.kind == "code" and not place.dialog:
        layout = _safe(_code_layout(place))
        if layout:
            said.append(layout)
        status = _safe(status_said(place.status)) if place.status is not None else ""
        if status:
            said.append(f"Status bar: {status}.")
    elif place.kind == "browser" and place.parts.view in {"research", "page", "paper", "pdf"}:
        headings = place.region(TITLES)
        shown = [text for text in (_safe(item) for item in headings.items[:HEADINGS]) if text] if headings else []
        if shown:
            said.append("First headings: " + "; ".join(shown) + ".")
    if place.kind in {"code", "browser"} and place.window_id is not None and not place.read and not place.dialog:
        said.append("I read only its title.")
    return _tidy(" ".join(said))


def _short(text: str, limit: int = 40) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def context_line(place: Place) -> str:
    """A short line for a small window that follows you: "VS Code · OS · parse.py ●", "Firefox · YouTube · search:
    cats", "Files · Lab Projects". Titles only, so it is cheap to make every few seconds."""
    if place.window_id is None:
        return "Nothing in front"
    parts = place.parts
    if place.dialog:
        pieces = [_app_name(place), "dialog", place.title]
    elif place.kind == "code":
        editor = (parts.name or parts.view.capitalize()) + (" ●" if parts.unsaved else "")
        pieces = ["VS Code", parts.workspace, editor.strip()]
    elif place.kind == "browser":
        pieces = ["Firefox", parts.site, _page_short(parts)]
    elif place.kind == "files":
        pieces = ["Files", parts.name]
    elif place.kind == "editor":
        pieces = [place.label, parts.name + (" ●" if parts.unsaved else "")]
    elif place.kind == "terminal":
        pieces = ["Terminal", parts.name]
    else:
        pieces = [parts.detail or place.label, parts.name]
    shown = [_short(piece) for piece in (_safe(piece) for piece in pieces if piece) if piece]
    return " · ".join(shown) or place.label


def _page_short(parts: Title) -> str:
    if parts.view == "new tab":
        return "New tab"
    if parts.view in {"search", "results"}:
        return f"search: {parts.detail}"
    if parts.site == "GitHub" and parts.detail:
        return f"{parts.detail} · {parts.name}" if parts.name else parts.detail
    if parts.view in {"paper", "pdf"}:
        return parts.detail
    return parts.name or ("Home" if parts.view == "home" else "")


def desktop_line(desktop: Any) -> str:
    """context_line for the window in front, from its title alone: a line function of the desktop, as the small
    window's (voice_os.awareness.screen_line is one)."""
    return context_line(read_context(desktop, ocr=False))


def evidence(place: Place) -> str:
    """What was read, for the audit log: the app and the parts found, never their words."""
    if place.window_id is None:
        return "no window in front"
    found = []
    for region in place.regions:
        if region.name == SIDE:
            found.append(f"{SIDE} ({region.label})")
        elif region.items and region.name not in {ADDRESS}:
            found.append(f"{region.name} ({len(region.items)})")
        else:
            found.append(region.name)
    how = ("read by OCR: " + ", ".join(found)) if found else ("OCR found no parts" if place.read else "title only")
    return f"{place.label} in front; {how}"


# ---------------------------------------------------------------------------------------------------------------
# Capabilities (tier 0: they read, nothing changes)


def _searched(ctx: Any) -> str:
    last = ctx.notes.get("last_search")
    if isinstance(last, tuple) and len(last) == 2 and last[0] == "youtube":
        return str(last[1])
    return ""


def _files(ctx: Any) -> Any:
    try:
        return getattr(ctx, "files", None)
    except Exception:
        return None


def _place(ctx: Any, *, status: bool = True) -> Place:
    ctx.notes.pop("context.place", None)
    place = read_context(ctx.desktop, getattr(ctx, "screen", None), files=_files(ctx), searched=_searched(ctx),
                         status=status, cancel=ctx.cancel)
    if place.window_id is not None:
        ctx.notes["context.place"] = place
    return place


def _changed(ctx: Any) -> tuple[Place | None, str]:
    """The place last read, and why it no longer matches the window in front ("" when it still does)."""
    place = ctx.notes.get("context.place")
    if not isinstance(place, Place):
        return None, "no window was read"
    now = observe(ctx.desktop)
    if now.window_id != place.window_id:
        return place, "the window in front changed"
    if now.title != place.title:
        return place, f"{place.label}'s title changed while it was read"
    return place, ""


def run_where_am_i(_arguments: dict[str, str], ctx: Any) -> str:
    return describe_place(_place(ctx))


def verify_where_am_i(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    place, problem = _changed(ctx)
    if place is None or problem:
        return False, problem
    return said.startswith("You are in"), evidence(place)


def explorer_said(entries: Sequence[Entry], workspace: str = "") -> str:
    """The folders and files VS Code's explorer shows, and the sections below them."""
    named = [entry for entry in entries if _safe(entry.name)]
    items = [entry for entry in named if not entry.section]
    if not items:
        return "The explorer is open, but I could not read names in it."
    folders = [entry.name for entry in items if entry.folder]
    files = [entry.name for entry in items if not entry.folder]
    said = []
    if folders:
        said.append(f"{_count(len(folders), 'folder')}: {_listed(folders)}")
    if files:
        said.append(f"{_count(len(files), 'file')}: {_listed(files)}")
    shown = workspace if workspace and _safe(workspace) else "the folder"
    text = f"The explorer shows {shown}: " + "; ".join(said) + "."
    sections = [entry.name for entry in named if entry.section and _squash(entry.name) != _squash(workspace)]
    return _tidy(text + (f" Below them: {_and(sections)}." if sections else ""))


def run_read_explorer(_arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("context.explorer", None)
    place = _place(ctx, status=False)
    if place.window_id is None:
        return "I cannot see a window in front."
    if place.kind != "code":
        return f"The explorer is part of VS Code, and {place.label} is in front."
    side = place.region(SIDE)
    if side is None:
        return "I could not find VS Code's side bar." if place.read else "I could not read VS Code's window."
    ctx.notes["context.explorer"] = (side.label, 0)
    if side.label != "Explorer":
        # Another view (search results, source control) shows file contents and messages: it is not read.
        return f"The side bar shows {side.label}, not the explorer, so I did not read it."
    if not place.parts.workspace:
        return "VS Code has no folder open, so the explorer lists no files."
    ctx.cancel.check()
    words = words_in(ctx.screen, place.window_id, side.box, scale=2, psm=4)
    # The header ("Explorer") is the box's first line: it names the view and is not an entry.
    entries = [entry for entry in side_entries(words, side.box, place.parts.workspace)
               if _squash(entry.name) != _squash(side.label)]
    ctx.notes["context.explorer"] = (side.label, len(entries))
    return explorer_said(entries, place.parts.workspace)


def verify_read_explorer(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    place, problem = _changed(ctx)
    read = ctx.notes.get("context.explorer")
    if place is None or problem or not isinstance(read, tuple):
        return False, problem or "the side bar was not read"
    view, count = read
    if view != "Explorer":
        return said.startswith("The side bar shows"), f"VS Code {SIDE} ({view}), not read"
    if said.startswith("VS Code has no folder open"):
        return True, f"VS Code {SIDE} ({view}); the title names no folder"
    return said.startswith("The explorer shows") and count > 0, f"VS Code {SIDE} ({view}) read: {count} lines"


def run_read_status_bar(_arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("context.status", None)
    place = _place(ctx)
    if place.window_id is None:
        return "I cannot see a window in front."
    if place.kind != "code":
        return f"I read only VS Code's status bar, and {place.label} is in front."
    bar = place.status
    if bar is None or bar.empty():
        return "I could not read VS Code's status bar." if place.read else "I could not read VS Code's window."
    said = _safe(status_said(bar))
    other = [text for text in (_safe(item) for item in bar.other) if text]
    if not said and not other:
        return "I left out VS Code's status bar: it may hold a secret."
    found = (bar.branch, bar.errors is not None, bar.line is not None, bar.language)
    ctx.notes["context.status"] = sum(1 for item in found if item) + len(other)
    return _tidy("Status bar: " + "; ".join(part for part in (said, ", ".join(other)) if part) + ".")


def verify_read_status_bar(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    place, problem = _changed(ctx)
    count = ctx.notes.get("context.status")
    if place is None or problem or not isinstance(count, int):
        return False, problem or "no status bar was read"
    return said.startswith("Status bar:") and count > 0, f"VS Code {STATUS} read: {count} items"


def tabs_said(place: Place) -> str:
    """The tabs of VS Code's editor (and the secondary side bar's titles) or of Firefox's tab strip."""
    if place.kind == "code":
        tabs = place.region(TABS)
        names = [text for text in (_safe(item) for item in (tabs.items if tabs else ())) if text]
        said = f"{_count(len(names), 'editor tab')}: {_listed(names)}." if names else ""
        front = place.parts.name if place.parts.view and len(names) > 1 else ""
        if front and _safe(front):
            said += f" In front: {front}."
        secondary = place.region(SECONDARY)
        if secondary is not None:
            said += f" On the right: {_and(secondary.items)}."
        return _tidy(said.strip())
    tabs = place.region(TAB_STRIP)
    names = [text for text in (_safe(item) for item in (tabs.items if tabs else ())) if text]
    if not names:
        return ""
    front = _safe(_tab_title(place.title))
    return _tidy(f"{_count(len(names), 'tab')}: " + "; ".join(names[:MAX_NAMES]) + (
        f"; and {len(names) - MAX_NAMES} more" if len(names) > MAX_NAMES else "") + "." + (
        f" In front: {front}." if front else ""))


def run_read_tabs(_arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop("context.tabs", None)
    place = _place(ctx, status=False)
    if place.window_id is None:
        return "I cannot see a window in front."
    if place.kind == "terminal":
        return "I do not read terminal windows."
    if place.kind not in {"code", "browser"}:
        return f"I read only the tabs of VS Code and Firefox, and {place.label} is in front."
    said = tabs_said(place)
    if not said:
        return f"I could not read the tabs of {place.label}."
    count = sum(len(region.items) for region in place.regions if region.name in {TABS, TAB_STRIP, SECONDARY})
    ctx.notes["context.tabs"] = count
    return said


def verify_read_tabs(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    place, problem = _changed(ctx)
    count = ctx.notes.get("context.tabs")
    if place is None or problem or not isinstance(count, int):
        return False, problem or "no tabs were read"
    return count > 0 and not said.startswith("I "), f"{place.label} tabs read: {count} names"


# ---------------------------------------------------------------------------------------------------------------
# Phrases: whole sentences only, so none takes another command's words


_WHERE = frozenset({
    "where am i", "where am i standing", "where am i at", "tell me where i am", "describe where i am",
    "what is this", "what's this", "what is this window", "what's this window", "describe this window",
    "describe the window", "describe the current window", "what app is this", "which app is this",
    "what app am i in", "which app am i in", "what program is this", "which program is this", "what program am i in",
    "what page am i on", "which page am i on", "what page is this", "what file am i in", "which file am i in",
    "what file is this",
})
# Not "read the file explorer": it already reads a file of an approved project (voice_os.files). Not "list the files
# in the explorer": "list the files in <project>" lists a project's folder (voice_os.clispeak).
_EXPLORER = frozenset({
    "read the explorer", "read me the explorer", "what is in the explorer",
    "what's in the explorer", "what files are in the explorer", "which files are in the explorer",
    "read the side bar", "read the sidebar", "what is in the side bar", "what's in the side bar",
    "what is in the sidebar",
})
_STATUS_BAR = frozenset({
    "read the status bar", "read me the status bar", "what does the status bar say", "what is in the status bar",
    "what's in the status bar", "what is on the status bar", "what's on the status bar",
})
_TABS = frozenset({
    "read the tabs", "read me the tabs", "read the open tabs", "read the editor tabs", "what tabs are open",
    "which tabs are open", "list the tabs", "list the open tabs", "list my tabs", "what files are open",
    "which files are open",
})


def match(phrase: str) -> Match:
    if phrase in _WHERE:
        return "where_am_i", {}
    if phrase in _EXPLORER:
        return "read_explorer", {}
    if phrase in _STATUS_BAR:
        return "read_status_bar", {}
    if phrase in _TABS:
        return "read_window_tabs", {}
    return None


def _no_arguments(arguments: dict[str, str]) -> bool:
    return arguments == {}


PACK = Pack(
    name="where am i",
    capabilities=(
        PackCapability(
            name="where_am_i",
            tier=0,
            arguments=frozenset(),
            run=run_where_am_i,
            verify=verify_where_am_i,
            valid=_no_arguments,
            goal=lambda _arguments: "Say which app is in front, which of its parts are open, and what it shows.",
            timeout_s=30.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="window",
            expects="The app, file or page in use is said.",
            retry_limit=0,
            effects=frozenset(),
            category="search-information", rollback="", reversible="yes",
        ),
        PackCapability(
            name="read_explorer",
            tier=0,
            arguments=frozenset(),
            run=run_read_explorer,
            verify=verify_read_explorer,
            valid=_no_arguments,
            goal=lambda _arguments: "Read the names in VS Code's explorer.",
            timeout_s=30.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="window",
            expects="The lines of VS Code's side bar are said.",
            retry_limit=0,
            effects=frozenset(),
            category="search-information", rollback="", reversible="yes",
        ),
        PackCapability(
            name="read_status_bar",
            tier=0,
            arguments=frozenset(),
            run=run_read_status_bar,
            verify=verify_read_status_bar,
            valid=_no_arguments,
            goal=lambda _arguments: "Read VS Code's status bar.",
            timeout_s=30.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="window",
            expects="The items of VS Code's status bar are said.",
            retry_limit=0,
            effects=frozenset(),
            category="search-information", rollback="", reversible="yes",
        ),
        PackCapability(
            name="read_window_tabs",
            tier=0,
            arguments=frozenset(),
            run=run_read_tabs,
            verify=verify_read_tabs,
            valid=_no_arguments,
            goal=lambda _arguments: "Read the tabs of VS Code or Firefox.",
            timeout_s=30.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="window",
            expects="The names of the tabs of the window in use are said.",
            retry_limit=0,
            effects=frozenset(),
            category="search-information", rollback="", reversible="yes",
        ),
    ),
    match=match,
    # Five phrases: each grammar phrase pulls short commands toward its words (voice_os.controls, _GRAMMAR).
    phrases=lambda: ("where am i", "describe this window", "read the explorer", "read the status bar", "read the tabs"),
)
