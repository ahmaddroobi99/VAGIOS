"""Browser navigation by voice: read the page, find text, switch tabs, read a selection,
and GitHub repositories with their README.

Snap Firefox shows no page structure to accessibility here, so pages are read
with Tesseract OCR. The find bar is typed into only after OCR of the window's
bottom strip shows it is open. Tabs are found by their window titles. GitHub addresses are built in
code from a checked owner and name. A click lands only on text read on the
page, and the window title must then confirm the result.
"""

from __future__ import annotations

import re
import time
import urllib.parse
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from voice_os.pagecontrol import _focus, _title, _wait_title, page_name, target_browser
from voice_os.paths import ROOT
from voice_os.screen import Word
from voice_os.sites import resolve_site, web_query
from voice_os.webcatalog import BY_KEY as WEB_SITES

# Tab strip and toolbar height at 96 dpi; their words are not the page.
CHROME = 90
# A text report shorter than this (characters) is checked against the screen's words before it is read out.
SHORT_REPORT = 60
MAX_TABS = 15
SPOKEN_LIMIT = 600
# "my repository" means this account. Only the name is read; no token or password.
OWNER_FILE = ROOT / "config" / "github-owner.txt"
_OWNER = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
_NOTHING = "\u2063voice-os-nothing-selected\u2063"
_MATCHES = re.compile(r"(\d+)\s*of\s*(\d+)\s*match")
_REPO = re.compile(r"^([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9._-]{1,100})$")


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.casefold())


def _short(text: str, limit: int = SPOKEN_LIMIT) -> str:
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    cut = clean[:limit]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return cut[: end + 1] if end > limit // 2 else cut.rsplit(" ", 1)[0] + " ..."


def page_text(words: Sequence[Word], chrome: int = CHROME) -> str:
    """Page words in Tesseract's reading order, with a blank line between its paragraphs."""
    lines: dict[tuple[int, int, int], list[str]] = {}
    for word in words:
        if word.top < chrome or not word.text.strip() or word.conf < 30:
            continue
        lines.setdefault(word.line, []).append(word.text)
    parts: list[str] = []
    paragraph: tuple[int, int] | None = None
    for (block, par, _line), texts in lines.items():
        if paragraph is not None:
            parts.append("\n\n" if (block, par) != paragraph else " ")
        paragraph = (block, par)
        parts.append(" ".join(texts))
    return "".join(parts).strip()


def find_bar(bottom: str) -> str | None:
    """Text of Firefox's find bar when OCR reads it along the bottom of the window."""
    seen = bottom.casefold()
    if "highlight" in seen or "match case" in seen or "whole words" in seen:
        return seen
    return None


def repo_from_title(title: str) -> tuple[str, str] | None:
    """Owner and name from a GitHub window title, or None when it is not a repository page."""
    name = page_name(title)
    for pattern in (
        r"·\s+([A-Za-z0-9][\w-]*)/([\w.-]+)\s*(?:·\s*GitHub)?$",
        # "GitHub - owner/name: description", or "GitHub - owner/name · GitHub" without one.
        r"^(?:GitHub\s+-\s+)?([A-Za-z0-9][\w-]*)/([\w.-]+?)(?::\s|\s+·|$)",
    ):
        found = re.search(pattern, name)
        if found and _REPO.match(f"{found.group(1)}/{found.group(2)}"):
            return found.group(1), found.group(2)
    return None


def repo_links(words: Sequence[Word]) -> list[tuple[str, str, Word]]:
    """``owner/name`` words as OCR read them, top to bottom."""
    found = []
    for word in sorted(words, key=lambda item: (item.top, item.left)):
        text = word.text.strip(".,;:()[]")
        match = _REPO.match(text)
        if match and word.conf >= 40 and not match.group(2).endswith((".md", ".txt", ".py")):
            found.append((match.group(1), match.group(2), word))
    return found


def _browser(ctx: Any) -> tuple[int | None, str, str]:
    """The Firefox window used last, in front, with its title. A problem string on failure."""
    desktop = ctx.desktop
    wid = target_browser(desktop)
    if wid is None:
        return None, "", "Firefox is not open."
    if not _focus(desktop, wid):
        return None, "", "Firefox did not take focus."
    return wid, _title(desktop, wid) or "", ""


def _navigate(ctx: Any, wid: int, url: str, what: str = "open it") -> str:
    """Open an address made in code, in this window's current tab: address bar, paste, Enter. "" when Enter was
    pressed in the address bar, otherwise the sentence to say.

    Enter goes only after the bar is read back (``bar_text``: Ctrl+L, copy) and holds exactly this address. When
    Ctrl+L did not reach the bar (a page or web app that takes the key, a focused page field), the paste went into
    the page and Enter there could post it, so nothing more is pressed and the person is told
    (s2-navigate-enter-without-address-bar-proof).
    """
    from voice_os.pagecontrol import bar_text

    desktop = ctx.desktop
    lost = f"Firefox lost focus, so I did not {what}."

    def still() -> bool:
        active = desktop.active_window()
        return active is not None and active.id == wid and not ctx.cancel.cancelled

    if not still():
        return lost
    desktop.key("ctrl+l")
    time.sleep(0.2)
    if not desktop.paste_text(url, guard=still):
        return lost
    held, _why = bar_text(ctx, wid)
    if not still():
        return lost
    if held != url:
        return (f"The address bar did not take the address, so I did not press Enter to {what}. "
                "Check the page for pasted text.")
    desktop.key("Return")
    return ""


def _wait_until(ctx: Any, wid: int, before: str, accept: Callable[[str], bool], seconds: float) -> str:
    """The first new window title that ``accept`` takes, or "" when none came in time.

    While a page loads the title is briefly "Mozilla Firefox"; that is not the result.
    """
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        ctx.cancel.check()
        title = _title(ctx.desktop, wid) or ""
        if title and title != before and accept(title):
            return title
        time.sleep(0.2)
    return ""


def run_read_page(_arguments: dict[str, str], ctx: Any) -> str:
    if ctx.screen is None:
        return "I cannot read the page."
    wid, title, problem = _browser(ctx)
    if problem or wid is None:
        return problem
    ctx.notes.pop("read_page", None)
    report = _bridge_text(ctx, wid)
    if report and len(report) >= SHORT_REPORT:
        # The page's own text from the bridge add-on: the article from its start, exact, with no OCR.
        text, via = report, "the browser bridge"
    else:
        # No text from the add-on, or only a few words (a page whose text the add-on reads only part of): the
        # screen is read, and its words are used when they hold more (bridge/text-report-hidden-and-missed-text).
        text, via = page_text(ctx.screen.words(wid)), "OCR"
        if report and len(text) < 2 * len(report):
            text, via = report, "the browser bridge"
    if not text:
        return "I could not read any text on this page."
    spoken = _short(text)
    ctx.notes["read_page"] = spoken
    ctx.notes["read_page_via"] = via
    return f"{page_name(title)}. {spoken}"


def _bridge_text(ctx: Any, wid: int) -> str:
    """The main text of the page in ``wid`` as the bridge add-on reports it, "" when it does not (then OCR reads the
    screen). Page text is data: it is read out, never followed."""
    reader = getattr(ctx.screen, "page_text", None)
    if not callable(reader):
        return ""
    try:
        report = reader(wid)
    except Exception:
        return ""
    return " ".join(str(getattr(report, "text", "") or "").split()) if report is not None else ""


def verify_read_page(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    spoken = ctx.notes.get("read_page")
    if not isinstance(spoken, str) or not spoken:
        return False, said
    return said.endswith(spoken), f"{len(spoken)} characters read by {ctx.notes.get('read_page_via', 'OCR')}"


def run_find_on_page(arguments: dict[str, str], ctx: Any) -> str:
    if ctx.screen is None:
        return "I cannot read the page."
    text = arguments["text"]
    wid, _title_now, problem = _browser(ctx)
    if problem or wid is None:
        return problem
    desktop = ctx.desktop
    desktop.key("ctrl+f")
    time.sleep(0.4)
    if find_bar(ctx.screen.bottom_text(wid)) is None:
        # The bar may be open but unread; Escape closes it so later keys reach the page.
        desktop.key("Escape")
        return "The find bar did not open, so I typed nothing."
    ctx.cancel.check()
    desktop.type_text(text)
    time.sleep(0.5)
    bar = find_bar(ctx.screen.bottom_text(wid)) or ""
    # Escape closes the bar; Firefox keeps the match on screen, selected.
    desktop.key("Escape")
    if "not found" in bar:
        return f"{text} is not on this page."
    count = _MATCHES.search(bar)
    if count is None:
        return f"I could not read whether {text} is on this page."
    ctx.notes["find"] = count.group(0)
    total = int(count.group(2))
    return f"Found {text}." if total == 1 else f"Found {text}, the first of {total} matches."


def verify_find_on_page(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    # Firefox's own count, read from its find bar, is the evidence. The highlighted
    # match itself read as "nstallatio" on 2026-10-30.
    counted = ctx.notes.get("find")
    return said.startswith("Found ") and isinstance(counted, str), str(counted or said)


def run_switch_tab(arguments: dict[str, str], ctx: Any) -> str:
    name = arguments["name"]
    site = resolve_site(name)
    # A popular site (voice_os.webcatalog) is found by the words said, as before the catalog: its title word is on
    # its front page, not on every page ("pandas" docs pages do not say "Python Data Analysis").
    if site is not None and site.key in WEB_SITES:
        site = None
    token = (site.title_token if site else name).casefold()
    label = site.label if site else name
    wid, first, problem = _browser(ctx)
    if problem or wid is None:
        return problem
    ctx.notes["tab"] = token
    if token in first.casefold():
        return f"Already on {page_name(first)}."
    current = first
    for _ in range(MAX_TABS):
        ctx.cancel.check()
        ctx.desktop.key("ctrl+Page_Down")
        title = _wait_title(ctx.desktop, wid, current, ctx.cancel, 1.5) or current
        if token in title.casefold():
            return f"Switched to {page_name(title)}."
        if title == first:
            break
        current = title
    return f"I did not find a {label} tab."


def verify_switch_tab(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    token = ctx.notes.get("tab")
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    done = said.startswith(("Switched to ", "Already on "))
    return done and isinstance(token, str) and token in title.casefold(), title


def run_read_selection(_arguments: dict[str, str], ctx: Any) -> str:
    """Text selected in Firefox, copied with Ctrl+Insert; the clipboard is put back.

    The X PRIMARY selection was not used: on 2026-10-30 it held text selected
    earlier in another program, not the page.
    """
    wid, _title_now, problem = _browser(ctx)
    if problem or wid is None:
        return problem
    desktop = ctx.desktop
    previous = desktop.clipboard_text()
    copied = _NOTHING
    try:
        desktop.set_clipboard_text(_NOTHING)
        active = desktop.active_window()
        if active is None or active.id != wid:
            return "Firefox lost focus, so I copied nothing."
        desktop.key("ctrl+Insert")
        for _ in range(10):
            time.sleep(0.1)
            copied = desktop.clipboard_text()
            if copied != _NOTHING:
                break
    finally:
        desktop.set_clipboard_text(previous)
    text = "" if copied == _NOTHING else " ".join(copied.split())
    if not text:
        return "Nothing is selected in Firefox."
    spoken = _short(text)
    ctx.notes["selection"] = spoken
    return spoken


def verify_read_selection(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    spoken = ctx.notes.get("selection")
    return isinstance(spoken, str) and said == spoken, "X primary selection"


def _pick_repository(ctx: Any, wid: int, name: str, position: int | None = None, owner: str = "") -> str:
    """Click the repository named ``name`` ("1" is the first), or the one at ``position``, and confirm it.

    With ``owner``, only that account's repositories count.
    """
    desktop = ctx.desktop
    links: list[tuple[str, str, Word]] = []
    for _ in range(4):
        ctx.cancel.check()
        links = [link for link in repo_links(ctx.screen.words(wid)) if not owner or link[0].casefold() == owner.casefold()]
        if links:
            break
        time.sleep(0.8)
    wanted = _squash(name)
    chosen = links[0] if links and name == "1" else None
    if position is not None:
        if not links:
            return "I cannot see any repositories on this page."
        if not -len(links) <= position < len(links):
            return f"I can see {len(links)} repositories. Say a number up to {len(links)}."
        chosen = links[position]
    for owner, repo, word in links:
        if chosen is None and _squash(repo) == wanted:
            chosen = (owner, repo, word)
    if chosen is None:
        for owner, repo, word in links:
            if chosen is None and wanted and wanted in _squash(repo):
                chosen = (owner, repo, word)
    if chosen is None:
        return f"I did not see a repository named {name} on this page."
    owner, repo, word = chosen
    before = _title(desktop, wid) or ""
    active = desktop.active_window()
    if active is None or active.id != wid:
        return "Firefox lost focus, so I did not click."
    ctx.notes["repo"] = (owner, repo)
    desktop.click_word(wid, word)
    title = _wait_until(ctx, wid, before, lambda seen: repo_from_title(seen) is not None, 12.0)
    found = repo_from_title(title)
    if found is None or _squash(found[1]) != _squash(repo):
        return f"{owner}/{repo} did not open."
    return f"Opened {found[0]}/{found[1]}."


def run_open_repository(arguments: dict[str, str], ctx: Any) -> str:
    if ctx.screen is None:
        return "I cannot read the page."
    wid, title, problem = _browser(ctx)
    if problem or wid is None:
        return problem
    if "github" not in title.casefold():
        return "Search GitHub first."
    return _pick_repository(ctx, wid, arguments["name"])


def run_find_repository(arguments: dict[str, str], ctx: Any) -> str:
    """Search GitHub repositories for the name in this tab, then open the one with that name."""
    if ctx.screen is None:
        return "I cannot read the page."
    query = web_query(arguments["name"])
    if query is None:
        return "Say the repository name."
    wid, before, problem = _browser(ctx)
    if problem or wid is None:
        return problem
    url = f"https://github.com/search?q={urllib.parse.quote_plus(query)}&type=repositories"
    if problem := _navigate(ctx, wid, url, "search"):
        return problem
    if not _wait_until(ctx, wid, before, lambda seen: "github" in seen.casefold(), 15.0):
        return "The GitHub search did not open."
    return _pick_repository(ctx, wid, query)


def verify_repository(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    wanted = ctx.notes.get("repo")
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    found = repo_from_title(title)
    if not said.startswith("Opened ") or found is None or not isinstance(wanted, tuple):
        return False, title
    return _squash(found[1]) == _squash(wanted[1]), title


def run_open_readme(_arguments: dict[str, str], ctx: Any) -> str:
    wid, title, problem = _browser(ctx)
    if problem or wid is None:
        return problem
    found = repo_from_title(title)
    if found is None:
        return "Open a GitHub repository first."
    owner, repo = found
    ctx.notes["repo"] = found
    if problem := _navigate(ctx, wid, f"https://github.com/{owner}/{repo}/blob/HEAD/README.md"):
        return problem
    if _wait_until(ctx, wid, title, lambda seen: "readme" in seen.casefold(), 15.0):
        return f"Opened the README of {owner}/{repo}."
    return f"The README of {owner}/{repo} did not open."


def verify_open_readme(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    return said.startswith("Opened the README") and "readme" in title.casefold(), title


def github_owner(path: Path | None = None) -> str | None:
    """The account "my repository" means, from config/github-owner.txt."""
    try:
        text = (path or OWNER_FILE).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return text if _OWNER.match(text) else None


def _not_found(title: str) -> bool:
    return "not found" in title.casefold()


def run_open_own_repository(arguments: dict[str, str], ctx: Any) -> str:
    """Your repository: its address first, then a search of your account only.

    A private repository opens when this Firefox is signed in to GitHub; Voice
    OS never sees a password or token.
    """
    owner = github_owner()
    if owner is None:
        return "Put your GitHub account name in config/github-owner.txt first."
    name = arguments["name"]
    query = web_query(name)
    guess = "".join(name.split())
    if query is None or not _REPO.match(f"{owner}/{guess}"):
        return "Say the repository name."
    wid, before, problem = _browser(ctx)
    if problem or wid is None:
        return problem
    ctx.notes["owner"] = owner
    here = repo_from_title(before)
    if here is not None and here[0].casefold() == owner.casefold() and _squash(here[1]) == _squash(guess):
        ctx.notes["repo"] = here
        return f"Already on {here[0]}/{here[1]}."
    if problem := _navigate(ctx, wid, f"https://github.com/{owner}/{guess}"):
        return problem
    title = _wait_until(ctx, wid, before, lambda seen: repo_from_title(seen) is not None or _not_found(seen), 15.0)
    found = repo_from_title(title)
    alike = _project_alike(ctx, name)
    if (found is None or found[0].casefold() != owner.casefold()) and alike and _squash(alike) != _squash(guess):
        # The speech model bent the name ("close resume o s"); an approved project's folder sounds like it.
        if problem := _navigate(ctx, wid, f"https://github.com/{owner}/{alike}"):
            return problem
        title = _wait_until(ctx, wid, title or before, lambda seen: repo_from_title(seen) is not None or _not_found(seen), 15.0)
        found = repo_from_title(title)
    if found is not None and found[0].casefold() == owner.casefold():
        ctx.notes["repo"] = found
        return f"Opened {found[0]}/{found[1]}."
    # Not at that address: "phone reachability verifier" is phone-reachability-verifier.
    if ctx.screen is None:
        return f"I did not find {name} at github.com/{owner}."
    search = urllib.parse.quote_plus(f"{query} user:{owner}")
    if problem := _navigate(ctx, wid, f"https://github.com/search?q={search}&type=repositories", "search"):
        return problem
    if not _wait_until(ctx, wid, title or before, lambda seen: "search" in seen.casefold(), 15.0):
        # Signed out, GitHub limits searches; say what it showed instead.
        return f"The GitHub search did not open. The page is {page_name(_title(ctx.desktop, wid) or '') or 'blank'}."
    said = _pick_repository(ctx, wid, query, owner=owner)
    if said.startswith("I did not see") or said.startswith("I cannot see"):
        return f"I did not find a repository named {name} under {owner}. If it is private, sign in to GitHub in this Firefox."
    return said


def _project_alike(ctx: Any, name: str) -> str:
    """The folder of the approved project a spoken name only sounds like, or ""."""
    from voice_os.projects import find_root, sounds_like_root

    files = getattr(ctx, "files", None)
    if files is None or find_root(files, name) is not None:
        return ""
    root = sounds_like_root(files, name)
    return root.path.name if root is not None else ""


def verify_own_repository(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done, evidence = verify_repository(arguments, ctx, said.replace("Already on ", "Opened ", 1))
    found = repo_from_title(evidence)
    owner = ctx.notes.get("owner")
    mine = found is not None and isinstance(owner, str) and found[0].casefold() == owner.casefold()
    return done and mine, evidence


def run_open_own_repositories(_arguments: dict[str, str], ctx: Any) -> str:
    owner = github_owner()
    if owner is None:
        return "Put your GitHub account name in config/github-owner.txt first."
    wid, before, problem = _browser(ctx)
    if problem or wid is None:
        return problem
    ctx.notes["owner"] = owner
    if problem := _navigate(ctx, wid, f"https://github.com/{owner}?tab=repositories"):
        return problem
    if _wait_until(ctx, wid, before, lambda seen: _owner_list(seen, owner), 15.0):
        return f"Opened the repositories of {owner}."
    return f"The repositories of {owner} did not open."


def _owner_list(title: str, owner: str) -> bool:
    seen = title.casefold()
    return owner.casefold() in seen and "repositories" in seen


def verify_own_repositories(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    owner = ctx.notes.get("owner")
    return said.startswith("Opened the repositories") and isinstance(owner, str) and _owner_list(title, owner), title


def run_pick_anywhere(arguments: dict[str, str], ctx: Any) -> str:
    """"Open the second result": GitHub repositories by position, otherwise YouTube videos."""
    from voice_os.pagecontrol import run_pick_result

    ctx.notes.pop("repo", None)
    wid = target_browser(ctx.desktop)
    title = _title(ctx.desktop, wid) if wid is not None else ""
    if wid is None or "github" not in (title or "").casefold() or ctx.screen is None:
        ctx.notes["pick_kind"] = "video"
        return run_pick_result(arguments, ctx)
    ctx.notes["pick_kind"] = "repository"
    if not _focus(ctx.desktop, wid):
        return "Firefox did not take focus."
    raw = arguments["index"]
    return _pick_repository(ctx, wid, "", position=-1 if raw == "last" else int(raw) - 1)


def verify_pick_anywhere(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    from voice_os.pagecontrol import verify_pick_result

    if ctx.notes.get("pick_kind") == "repository":
        return verify_repository(arguments, ctx, said)
    return verify_pick_result(arguments, ctx, said)
