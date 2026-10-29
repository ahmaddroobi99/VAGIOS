"""Open an allowlisted page in Firefox. No other address is opened.

The small command model has no word for grok, chatgpt, gpt, or colab.
Spoken stand-ins that it does know are listed as aliases. The address
itself never comes from the transcript.
"""

from __future__ import annotations

import re
import subprocess
import time
import urllib.parse
from dataclasses import dataclass

from voice_os.cancel import CancelToken
from voice_os.desktop import Window
from voice_os.text import apply_punctuation, normalize
from voice_os.writing import WriteResult

_QUERY = re.compile(r"[A-Za-z0-9]+(?: [A-Za-z0-9]+)*")
_WEB = re.compile(r"^(?:please\s+)?search\s+the\s+web(?:\s+for\s+(?P<query>.+))?$")


@dataclass(frozen=True)
class Site:
    key: str
    label: str
    url: str
    title_token: str
    aliases: tuple[str, ...]


# Hosts are fixed. A spoken phrase cannot add one.
SITES: dict[str, Site] = {
    "grok": Site(
        "grok",
        "Grok",
        "https://grok.com/",
        "Grok",
        ("grok", "rock", "grow rock", "croak"),
    ),
    "chatgpt": Site(
        "chatgpt",
        "ChatGPT",
        "https://chatgpt.com/",
        "ChatGPT",
        ("chatgpt", "chat gpt", "chat gee pee tee", "chat"),
    ),
    "claude": Site(
        "claude",
        "Claude",
        "https://claude.ai/",
        "Claude",
        ("claude", "claude ai"),
    ),
    "docs": Site(
        "docs",
        "Google Docs",
        "https://docs.google.com/",
        "Docs",
        ("docs", "google docs", "google doc"),
    ),
    "colab": Site(
        "colab",
        "Colab",
        "https://colab.research.google.com/",
        "Colab",
        ("colab", "co lab", "coal lab", "college lab"),
    ),
    "github": Site(
        "github",
        "GitHub",
        "https://github.com/",
        "GitHub",
        ("github", "git hub"),
    ),
    "youtube": Site(
        "youtube",
        "YouTube",
        "https://www.youtube.com/",
        "YouTube",
        ("youtube", "you tube"),
    ),
    "gmail": Site(
        "gmail",
        "Gmail",
        "https://mail.google.com/",
        "Gmail",
        ("gmail", "mail"),
    ),
    "wikipedia": Site(
        "wikipedia",
        "Wikipedia",
        "https://www.wikipedia.org/",
        "Wikipedia",
        ("wikipedia", "wiki"),
    ),
    "maps": Site(
        "maps",
        "Google Maps",
        "https://maps.google.com/",
        "Google Maps",
        ("maps", "google maps"),
    ),
    "calendar": Site(
        "calendar",
        "Google Calendar",
        "https://calendar.google.com/",
        "Google Calendar",
        ("calendar", "google calendar"),
    ),
    "drive": Site(
        "drive",
        "Google Drive",
        "https://drive.google.com/",
        "Google Drive",
        ("google drive", "drive"),
    ),
}

_BY_ALIAS = {alias: site.key for site in SITES.values() for alias in site.aliases}
_HOSTS = frozenset(
    {
        "grok.com",
        "chatgpt.com",
        "claude.ai",
        "docs.google.com",
        "colab.research.google.com",
        "duckduckgo.com",
        "github.com",
        "www.youtube.com",
        "mail.google.com",
        "www.wikipedia.org",
        "maps.google.com",
        "calendar.google.com",
        "drive.google.com",
    }
)
# Phrases whose every word is in the small model. Out-of-vocabulary
# names are omitted so the grammar does not delete them and collapse to "open".
SPOKEN = (
    "open rock",
    "open grow rock",
    "open claude",
    "open claude ai",
    "open chat",
    "open chat gee pee tee",
    "open google docs",
    "open docs",
    "open google doc",
    "open co lab",
    "open coal lab",
    "open college lab",
    "search the web",
    "search the web for",
    "go to rock",
    "go to claude",
    "go to chat",
    "go to docs",
    "go to co lab",
    "open git hub",
    "open github",
    "open you tube",
    "open youtube",
    "open gmail",
    "open mail",
    "open wikipedia",
    "open wiki",
    "open maps",
    "open google maps",
    "open calendar",
    "open google calendar",
    "open google drive",
    "open drive",
    "what can i say",
    "help",
    "download the you block origin extension",
)

# Shown in the window. The spoken help uses the same list.
GUIDE = (
    ("open rock", "Grok"),
    ("open claude", "Claude"),
    ("open chat gee pee tee", "ChatGPT"),
    ("open google docs", "Google Docs"),
    ("open co lab", "Colab"),
    ("open git hub", "GitHub"),
    ("open you tube", "YouTube"),
    ("open gmail", "Gmail"),
    ("open wikipedia", "Wikipedia"),
    ("open maps", "Google Maps"),
    ("open calendar", "Google Calendar"),
    ("open google drive", "Google Drive"),
    ("search the web for cats", "DuckDuckGo"),
    ("start writing", "Type, and do not press Enter"),
    ("what did you hear", "Repeat the last transcript"),
    ("what can I say", "Hear this list"),
)


def guide_markup() -> str:
    return "\n".join(f"<b>{phrase}</b>    {meaning}" for phrase, meaning in GUIDE)


def help_speech() -> str:
    return (
        "Say open rock for Grok, open claude, open chat gee pee tee, "
        "open google docs, open co lab, open git hub, open you tube, open gmail, "
        "open wikipedia, or open maps. "
        "Say search the web for, then the words. "
        "Say start writing on a page. I will not press Enter. "
        "The window lists every phrase."
    )


def resolve_site(phrase: str) -> Site | None:
    key = _BY_ALIAS.get(normalize(phrase).strip(" ?.!"))
    if key is None:
        return None
    return SITES[key]


def site_from_title(title: str) -> Site | None:
    folded = title.casefold()
    for site in SITES.values():
        if site.title_token.casefold() in folded:
            return site
    return None


def web_query(text: str) -> str | None:
    query = " ".join(text.split())
    if not query or len(query) > 80 or _QUERY.fullmatch(query) is None:
        return None
    return query


def search_target(query: str) -> tuple[str, str, str] | None:
    """Return the DuckDuckGo address, the spoken label, and the title token."""
    cleaned = web_query(query)
    if cleaned is None:
        return None
    quoted = urllib.parse.quote_plus(cleaned)
    return f"https://duckduckgo.com/?q={quoted}", f"Search for {cleaned}", f"{cleaned} at DuckDuckGo"


def bare_web_search(text: str) -> bool:
    heard = " ".join(normalize(text).replace("[unk]", " ").split())
    return heard in {"search the web", "search the web for", "search for"}


def salvage_search(grammar_heard: str, free_heard: str) -> str:
    """Keep a command-grammar hit unless it ate the words after 'search for'."""
    if not bare_web_search(grammar_heard):
        return grammar_heard
    free = " ".join(normalize(free_heard).split())
    for prefix in ("search the web for ", "search for ", "look up "):
        if free.startswith(prefix) and web_query(free[len(prefix) :]) is not None:
            return f"search the web for {web_query(free[len(prefix) :])}"
    return grammar_heard


def open_https(
    url: str,
    label: str,
    title_token: str,
    desktop,
    cancel: CancelToken,
    *,
    dry_run: bool = False,
    spawn=None,
    reuse: bool = True,
) -> str:
    """Open one https address in Firefox. The address is not taken from speech."""
    host = urllib.parse.urlparse(url).hostname or ""
    if urllib.parse.urlparse(url).scheme != "https" or host not in _HOSTS:
        return "I will not open that page."
    if dry_run:
        return f"{label} would be opened."
    cancel.check()
    if reuse and _focus_matching(desktop, title_token, cancel):
        return f"{label} is open."
    argv = ("firefox", "--new-tab", url)
    process = (spawn or _spawn)(argv)
    if process is not None:
        cancel.track(process)
    deadline = time.monotonic() + 6
    while True:
        cancel.check()
        found = _firefox_ids(desktop)
        if found:
            wid = max(found, key=desktop.area)
            desktop.activate(wid)
            active = desktop.active_window()
            title = "" if active is None else (active.title or "")
            focused = isinstance(active, Window) and active.id == wid and _firefox_window(desktop, active)
            if focused and title_token.casefold() in title.casefold():
                return f"{label} is open."
        if time.monotonic() >= deadline:
            break
        time.sleep(0.1)
    return f"{label} did not open."


def _spawn(argv: tuple[str, ...]) -> subprocess.Popen:
    return subprocess.Popen(
        list(argv),
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _focus_matching(desktop, title_token: str, cancel: CancelToken) -> bool:
    """Focus a Firefox window that already shows this page. Do not open a second tab."""
    token = title_token.casefold()
    for wid in _firefox_ids(desktop):
        cancel.check()
        try:
            title = desktop.title(wid) or ""
        except Exception:
            continue
        if token not in title.casefold():
            continue
        desktop.activate(wid)
        active = desktop.active_window()
        if isinstance(active, Window) and active.id == wid and token in (active.title or "").casefold():
            return True
    return False


def _firefox_ids(desktop) -> list[int]:
    try:
        return list(desktop.windows_by_class("firefox"))
    except Exception:
        return []


def _firefox_window(desktop, active: Window) -> bool:
    if "firefox" in (active.cls or "").casefold() or "firefox" in (active.title or "").casefold():
        return True
    return active.id in _firefox_ids(desktop)


class PageDraft:
    """Type into a focused allowlisted page. Enter is never pressed."""

    def __init__(self, desktop):
        self.desktop = desktop
        self.drafting = False
        self.paused = False
        self.window_id: int | None = None
        self.site: Site | None = None
        self.chunks: list[str] = []

    def abandon(self) -> None:
        self.drafting = False
        self.paused = False
        self.window_id = None
        self.site = None
        self.chunks.clear()

    def focused_site(self) -> Site | None:
        active = self.desktop.active_window()
        if not isinstance(active, Window) or not _firefox_window(self.desktop, active):
            return None
        return site_from_title(active.title or "")

    def start(self) -> WriteResult | None:
        site = self.focused_site()
        active = self.desktop.active_window()
        if site is None or not isinstance(active, Window):
            return None
        self.site = site
        self.window_id = active.id
        self.drafting = True
        self.paused = False
        return WriteResult(
            f"Writing in {site.label}. Click the text field if the cursor is not there. I will not press Enter.",
            True,
            active.title or site.label,
            "start_writing",
            goal=f"Write in {site.label}.",
        )

    def pause(self) -> str:
        if not self.drafting:
            return "Writing is not started."
        self.paused = True
        return "Writing paused."

    def resume(self) -> str:
        if not self.drafting:
            return "Writing is not started."
        self.paused = False
        return "Writing resumed."

    def insert(self, spoken: str) -> WriteResult:
        site = self.site
        if not self.drafting or site is None:
            return WriteResult("Writing is not started.", False, "not drafting", "insert_text", log=False)
        if self.paused:
            return WriteResult("Writing is paused.", False, "paused", "insert_text", log=False)
        text = apply_punctuation(spoken).replace("\n", " ").strip()
        if not text:
            return WriteResult("I did not catch that.", False, "empty", "insert_text", log=False)
        if not self._still():
            return WriteResult(f"{site.label} is not in focus.", False, "focus refused", "insert_text")
        try:
            pasted = self.desktop.paste_text(text)
        except Exception:
            pasted = False
        if not pasted or not self._still():
            return WriteResult(f"That did not land in {site.label}.", False, "paste failed", "insert_text")
        self.chunks.append(text)
        return WriteResult(
            f"Typed into {site.label}. I cannot read the page back.",
            True,
            f"pasted into {site.title_token}",
            "insert_text",
            chars=len(text),
            goal=f"Type into {site.label}.",
            outcome=f"Typed into {site.label}.",
        )

    def _still(self) -> bool:
        if self.window_id is None or self.site is None:
            return False
        try:
            self.desktop.activate(self.window_id)
        except Exception:
            return False
        active = self.desktop.active_window()
        if not isinstance(active, Window) or active.id != self.window_id:
            return False
        if not _firefox_window(self.desktop, active):
            return False
        return self.site.title_token.casefold() in (active.title or "").casefold()


def web_match(norm: str) -> tuple[str, str] | None:
    """Return ('search_web', query) or None. An empty query asks for the words."""
    match = _WEB.match(norm)
    if match is None:
        return None
    return "search_web", (match.group("query") or "").strip()
