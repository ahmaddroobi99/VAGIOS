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
from pathlib import Path
from typing import Any

from voice_os.apps import resolve_app
from voice_os.cancel import CancelToken
from voice_os.controls import CAPABILITIES as CONTROL_CAPABILITIES
from voice_os.controls import control_command
from voice_os.desktop import Window
from voice_os.research import BY_KEY as RESEARCH_KEYS
from voice_os.research import SOURCES
from voice_os.text import apply_punctuation, normalize
from voice_os.webcatalog import BY_KEY as WEB_KEYS
from voice_os.webcatalog import CATALOG as WEB_SITES
from voice_os.webcatalog import hosts as web_hosts
from voice_os.phrases import Phrases, phrase
from voice_os.writing import WriteResult
from voice_os.authgate import require

_QUERY = re.compile(r"[A-Za-z0-9]+(?: [A-Za-z0-9]+)*")
_WEB = re.compile(r"^(?:please\s+)?search\s+the\s+web(?:\s+for\s+(?P<query>.+))?$")
_PAGE_SEARCH = re.compile(r"^(?:please\s+)?search\s+(?P<rest>.+)$")
_MAPS = re.compile(
    r"^(?:please\s+)?search\s+(?:google\s+maps|maps)(?P<tail>\s+for(?:\s+(?P<query>.+))?)?$"
)
_GITHUB = re.compile(
    r"^(?:please\s+)?search\s+(?:git\s+hub|github)"
    r"(?:\s+(?P<kind>code|issues|issue|users|user|people|repositories|repos|repository))?"
    r"(?:\s+for(?:\s+(?P<query>.+))?)?$"
)
# A kind word with no "for" still opens the home page. "search you tube for" asks for the topic.
_YOUTUBE = re.compile(
    r"^(?:please\s+)?search\s+(?:you\s+tube|youtube)"
    r"(?:\s+(?P<kind>videos|video|channels|channel|playlists|playlist))?"
    r"(?P<tail>\s+for(?:\s+(?P<query>.+))?)?$"
)
_WIKI = re.compile(
    r"^(?:please\s+)?search\s+(?:wikipedia|wiki)(?P<tail>\s+for(?:\s+(?P<query>.+))?)?$"
)
_DRIVE = re.compile(
    r"^(?:please\s+)?search\s+(?:google\s+drive|drive)(?P<tail>\s+for(?:\s+(?P<query>.+))?)?$"
)
_CALENDAR = re.compile(
    r"^(?:please\s+)?search\s+(?:google\s+calendar|calendar)(?P<tail>\s+for(?:\s+(?P<query>.+))?)?$"
)
_GMAIL = re.compile(
    r"^(?:please\s+)?search\s+(?:gmail|mail)(?P<tail>\s+for(?:\s+(?P<query>.+))?)?$"
)
_LIBRARY = re.compile(
    r"^(?:please\s+)?(?:open\s+|go to\s+|show\s+)?"
    r"(?P<page>watch later|my subscriptions|my playlists|my playlist)$"
)
# Spoken kind words become one of four GitHub result lists. The address is not spoken.
_KINDS = {
    "code": "code",
    "issue": "issues",
    "issues": "issues",
    "people": "users",
    "repository": "repositories",
    "repositories": "repositories",
    "repos": "repositories",
    "user": "users",
    "users": "users",
}
# GitHub's window title names the list. It does not include the query.
_GITHUB_TITLE = {
    "repositories": ("repositories", "Repository search results"),
    "code": ("code", "Code search results"),
    "issues": ("issues", "Issue search results"),
    "users": ("people", "User search results"),
}
# Where the writing surface sits inside the Firefox window.
# Chat points stay in the left of the bottom composer, away from Send.
# Docs is the page body. Colab is the cell editor, right of the run button.
# x is a fraction of the width. "bottom" is pixels above the bottom edge.
_FIELDS: dict[str, tuple[float, str, float]] = {
    "grok": (0.30, "bottom", 120),
    "chatgpt": (0.30, "bottom", 120),
    "claude": (0.30, "bottom", 130),
    "docs": (0.50, "ratio", 0.46),
    "colab": (0.56, "ratio", 0.40),
}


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
        # "you to" and "you too": the small model's reading of "you tube" in the 2026-10-30 voice evaluation.
        ("youtube", "you tube", "you to", "you too"),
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

# AI labs, university research groups and paper sites (voice_os.research): opened the same way, by a fixed address.
SITES.update({source.key: Site(source.key, source.label, source.url, source.title_token, source.aliases)
              for source in SOURCES})
# Popular sites by name (voice_os.webcatalog), after the older ones so a title still names those first.
SITES.update({site.key: Site(site.key, site.label, site.url, site.title_token, site.aliases) for site in WEB_SITES})
_BY_ALIAS = {alias: site.key for site in SITES.values() for alias in site.aliases}
_HOSTS = frozenset(
    {urllib.parse.urlparse(source.url).hostname or "" for source in SOURCES}
    | web_hosts()
    | {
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
    "search git hub",
    "search git hub for",
    "search github",
    "search github for",
    "search git hub code",
    "search git hub code for",
    "search git hub issues",
    "search git hub issues for",
    "search git hub users",
    "search git hub users for",
    "search git hub people",
    "search git hub people for",
    "search rock",
    "search claude",
    "search chat",
    "search google docs",
    "search co lab",
    "search google maps",
    "search google maps for",
    "search maps for",
    "search you tube",
    "search you tube for",
    "search you tube videos for",
    "search you tube channels for",
    "search you tube playlists for",
    "search gmail",
    "search gmail for",
    "search wikipedia",
    "search wikipedia for",
    "search wiki for",
    "search calendar",
    "search calendar for",
    "search google drive",
    "search google drive for",
    "search drive for",
    "watch later",
    "my playlists",
    "my playlist",
    "my subscriptions",
    "you tube history",
    "you tube shorts",
    "you tube home",
    "gmail inbox",
    "gmail trash",
    "git hub notifications",
    "pull requests",
    "wikipedia contents",
    "calendar week",
    "my drive",
    "drive trash",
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
    "list every command",
    *(f"help with {topic}" for topic in ("sites", "video", "writing", "windows", "code", "files", "everyday")),
    "download the you block origin extension",
    "download the you block origin extension and open git",
    "download the app and open git",
    "download the app and open git hub",
    "open git",
    "new email",
    "write an email",
    "gmail compose",
    "start a brainstorm",
    "gather requirements",
    "apply the notes",
    "sound cloud voice",
    "amy voice",
    # Research sites by their first spoken name only: every extra grammar phrase pulls short commands toward its
    # words, so the other names are heard by the free pass.
    *(f"open {source.aliases[0]}" for source in SOURCES),
    *(f"search {source.aliases[0]} for" for source in SOURCES),
)

# Shown in the window. The spoken help uses the same list.
GUIDE = (
    ("open firefox", "A simple command needs no name; others start with “Layla”. Starts Firefox if it is closed"),
    ("stop Layla", "Stops whatever is running"),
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
    ("search git hub for voice os", "GitHub repositories"),
    ("search git hub code for voice os", "GitHub code"),
    ("search git hub issues for voice os", "GitHub issues"),
    ("search git hub users for voice os", "GitHub people"),
    ("search claude", "Claude"),
    ("search google maps", "Google Maps"),
    ("search google maps for beach", "A place on Google Maps"),
    ("search you tube for cats", "YouTube videos"),
    ("play the second video", "Plays that result. Read with OCR, checked by the title"),
    ("read the results", "The video titles I can see"),
    ("pause    play    next video", "The video playing in Firefox"),
    ("skip ahead two minutes", "Also go back thirty seconds"),
    ("volume to thirty percent", "Also volume up, mute everything, sound on"),
    ("scroll down    go back", "The page in Firefox. Also new tab, close this tab"),
    ("what is using my memory", "Top programs. Also how much disk space do I have"),
    ("channels", "YouTube channels for the last topic"),
    ("playlists", "YouTube playlists for the last topic"),
    ("watch later", "The Watch later list"),
    ("my playlists", "The playlist list. One is not picked"),
    ("search wikipedia for voice os", "A Wikipedia article"),
    ("search gmail for invoices", "Gmail search. Mail is not sent"),
    ("you tube history", "YouTube History"),
    ("gmail inbox", "Gmail inbox"),
    ("left panel", "The sections on this page. Nothing is clicked"),
    ("footer", "Footer links that stay on this site"),
    ("menu", "Refused. A menu is not clicked"),
    ("download the app and open git", "An add-on, after approve, then GitHub"),
    ("open git", "GitHub"),
    ("new email", "Gmail compose. The next words are the message. Mail is not sent"),
    ("start a brainstorm", "Ideas, then requirements, then apply"),
    ("apply the notes", "Paste the notes. Enter is not pressed"),
    ("sound cloud voice", "Ryan, the male voice already on this computer"),
    ("amy voice", "Amy"),
    ("start writing", "I click the text field. Do not press Enter"),
    ("start dictation", "Types into the field you were using, checking every phrase"),
    ("paste it", "While dictating: pastes the clipboard and reads it back"),
    ("send it", "While dictating in a chat: waits for approve submit"),
    ("copy that", "Copies the selection in the window you were using"),
    ("click save", "Clicks the words you name, read with OCR. Also click the second next"),
    ("click send", "Sends, pays, deletes or installs: waits for approve submit"),
    ("maximize it    minimize it", "The window you were using. Also restore the window"),
    ("close this window", "Waits for approve"),
    ("what is on my screen", "Reads the front window. Also what windows are open"),
    ("describe my screen", "The local model describes the front window"),
    ("read this page", "Reads the page aloud. Also find install on this page"),
    ("open my repositories", "Your GitHub repositories"),
    ("open my classroom os repository", "Then open its read me"),
    ("open classroom os in vs code", "An approved project opens in VS Code"),
    ("explain the project architecture", "The project in VS Code or on GitHub, with the local model"),
    ("ask claude to explain the architecture", "Sends the files to Claude after approve"),
    ("what was i doing", "The last finished actions, even after a restart"),
    ("pause listening", "Closes the microphone. Say resume listening"),
    ("what did you hear", "Repeat the last transcript"),
    ("what can I say", "Hear this list"),
)


def guide_markup() -> str:
    return "\n".join(f"<b>{phrase}</b>    {meaning}" for phrase, meaning in GUIDE)


# Help by topic: "what can i say" names the topics in a few seconds of speech; "help with <topic>" reads one;
# "list every command" reads all of them (the whole list took about four minutes to hear).
HELP_TOPICS: dict[str, tuple[tuple[str, ...], str]] = {
    "sites": (("sites", "websites", "the web", "browsing", "the browser", "firefox", "pages", "searching"), (
        "Say open rock for Grok, open claude, open chat gee pee tee, "
        "open google docs, open co lab, open git hub, open you tube, open gmail, "
        "open wikipedia, or open maps. "
        "Say search the web for, then the words. "
        "Say search git hub for, then the words. "
        "Say search git hub code for, issues for, or users for, to choose the list. "
        "Say search claude or search google maps to open that page. "
        "Then say a place, such as home, downtown, or beach. "
        "Or say search google maps for, then the place. "
        "Say scroll down, scroll up, go back, new tab, or close this tab. "
        "Say read this page, summarize this page, or find a word on the page. "
        "After Wikipedia, Drive, Calendar, or Gmail is open, say what to search for. "
        "After GitHub is open, say the words, or say code, issues, or users. "
        "Say open my classroom os repository, then open its read me, or summarize its read me. "
        "After a page is open, say a section such as history, inbox, or day. "
        "Say left panel or footer to hear the names. "
        "I will not click a menu. A link that leaves the site stays closed. "
        "Say download the app and open git to install a Firefox add-on, then open GitHub. "
        "Say the add-on name. I cannot install a desktop program. "
        "It waits for approve and can take a minute or two. ")),
    "video": (("video", "videos", "youtube", "you tube", "music", "sound", "volume", "media"), (
        "After YouTube is open, say the topic. "
        "Say channels or playlists for that topic. "
        "Say watch later, my subscriptions, or my playlists to open those lists. "
        "Say play the first video, up to the fifth, or read the results. "
        "Say pause, play, next video, skip ahead two minutes, or go back thirty seconds. "
        "Say volume to thirty percent, volume up, volume down, mute everything, or sound on. "
        "I cannot see Subscribe, Save, or your playlists, so I will not click them. "
        "I will not download a video. ")),
    "writing": (("writing", "dictation", "typing", "email", "mail", "text"), (
        "Say start dictation to type into the field you were using. Say paste it to paste there. "
        "Say new email to open a message and dictate it. I click the message box. "
        "I will not send mail. "
        "Say start a brainstorm, then the ideas. Say gather requirements, then the requirements. "
        "Say apply the notes to paste them into chat, docs, colab, or the new email. "
        "After Grok, Claude, ChatGPT, Docs, or Colab is open, the next words are typed. "
        "I click the text field. I will not press Enter. "
        "Say sound cloud voice for Ryan. Say amy voice for Amy. ")),
    "windows": (("windows", "the screen", "screen", "the desktop", "desktop", "clicking", "apps", "programs", "menus"), (
        "Say copy that to copy the selection. Say click, then the words on a button. "
        "Buttons that send, pay or delete wait for approve submit. "
        "Say maximize it, minimize it, or close this window. "
        "Say what is on my screen, what windows are open, or what can i click. "
        "Say open the file menu, next menu, or close the menu. Say open files, or open task manager. "
        "Say what is using my memory, or how much disk space do I have. "
        "Say what was i doing to hear the last actions. ")),
    "code": (("code", "coding", "programming", "projects", "the project", "vs code", "tests"), (
        "Say open classroom os in vs code, then explain the project architecture. "
        "For code: run the tests, why did the tests fail, fix the failing tests, propose tests for a function, "
        "open the file app dot py at line ten, explain this file, and what changed in the project. "
        "Changes wait for approve and can be undone. "
        "Say write a summary of my current project to get it written into the text editor. ")),
    "files": (("files", "folders", "downloads"), (
        "Say open my downloads folder, or my documents folder. "
        "Say what did i download, or where is the file resume dot pdf, then open that folder. "
        "Say move my newest download to my documents folder; it waits for approve, and move it back undoes it. ")),
    "everyday": (("everyday", "time", "timers", "reminders", "questions"), (
        "Say what time is it, set a timer for ten minutes, or remind me in an hour to call home. "
        "Ask a question, such as how does a kalman filter work, and the local model answers in words. "
        "Say model status to hear which local model can answer. "
        "Say long task, then the steps, for a task with a budget of steps and minutes; "
        "say how far along are you to hear how far it got. ")),
}
_HELP_OPENING = ("I'm Layla. Simple commands such as open firefox need no name; for anything else say my name "
                 "first, as in Layla, search for robotics. Say stop to stop me. ")


def help_topic(words: str) -> str | None:
    """The topic a spoken name means: "help with you tube" → "video"; None when it names none."""
    wanted = words.strip()
    for topic, (names, _text) in HELP_TOPICS.items():
        if wanted == topic or wanted in names:
            return topic
    return None


def help_speech(topic: str = "") -> str:
    """Short by default: the topics. A topic's commands, or "all" for every command."""
    if topic == "all":
        return (_HELP_OPENING + "".join(text for _names, text in HELP_TOPICS.values()) + "The window lists every phrase.")
    if topic in HELP_TOPICS:
        return HELP_TOPICS[topic][1].strip()
    return (
        _HELP_OPENING
        + "I can open sites and search, play video, write where you type, work with windows, help with code, "
        "find your files, and tell the time or set timers. "
        "Say help with, then a topic: sites, video, writing, windows, code, files, or everyday. "
        "Say list every command to hear them all. The window lists every phrase."
    )


def maps_match(norm: str) -> str | None:
    """Return the place words after ``search google maps for``.

    ``None`` means this is not a place search. ``search google maps`` with no
    ``for`` still opens the map. An empty string means the place was left out.
    """
    match = _MAPS.match(norm)
    if match is None or match.group("tail") is None:
        return None
    return (match.group("query") or "").strip()


def maps_target(query: str) -> tuple[str, str, str] | None:
    """Return the Maps address, the spoken label, and the title token.

    The host is always maps.google.com. The place is not taken as an address.
    """
    cleaned = web_query(query)
    if cleaned is None:
        return None
    quoted = urllib.parse.quote_plus(cleaned)
    url = f"https://maps.google.com/maps?q={quoted}"
    return url, f"Google Maps for {cleaned}", f"{cleaned} - Google Maps"


def maps_followup(norm: str) -> str | None:
    """Turn a place spoken after Maps is open into a Maps search.

    A command such as open, find, or search the web is left alone.
    """
    if maps_match(norm) is not None:
        return None
    if _fixed_search(norm):
        return None
    if norm.startswith(("search the web", "search git hub", "search github", "search files")):
        return None
    if named_page_search(norm) is not None:
        return None
    if norm.startswith(
        (
            "open ",
            "focus ",
            "show ",
            "go to ",
            "switch to ",
            "explain ",
            "read ",
            "plan ",
            "edit ",
            "find ",
            "pause",
            "resume",
            "stop",
            "cancel",
            "approve",
            "reject",
            "what ",
            "why ",
            "help",
            "start ",
            "undo ",
            "download ",
            "install ",
            "submit ",
            "review ",
            "repeat ",
        )
    ):
        return None
    cleaned = _bare_words(norm)
    if cleaned is None:
        return None
    return f"search google maps for {cleaned}"


# YouTube's public results filters. Videos is the default and has no sp value.
# Channels and playlists are the documented sp values for those two result tabs.
_YOUTUBE_KIND = {
    "video": "videos",
    "videos": "videos",
    "channel": "channels",
    "channels": "channels",
    "playlist": "playlists",
    "playlists": "playlists",
}
_YOUTUBE_FILTER = {
    "videos": "",
    "channels": "&sp=EgIQAg%3D%3D",
    "playlists": "&sp=EgIQAw%3D%3D",
}
_LIBRARY_KEY = {
    "watch later": "watch_later",
    "my subscriptions": "subscriptions",
    "my playlists": "playlists",
    "my playlist": "playlists",
}
_SEARCH_NAME = {
    "youtube": "YouTube",
    "wikipedia": "Wikipedia",
    "drive": "Google Drive",
    "calendar": "Google Calendar",
    "gmail": "Gmail",
}
_ENTER_WORDS = {"new line", "newline", "enter", "send", "send it", "submit", "submit it"}
_PICK = re.compile(
    r"^(?:please\s+)?(?:choose|pick|select|play|open|go to)?\s*"
    r"(?:the\s+)?(?:first|second|third|fourth|fifth|next|number|suggestion|suggestions)\b"
)
# Sounds the recognizer puts before a topic. They are never part of it.
_LEAD_IN = frozenset({"oh", "uh", "um", "hmm", "hey", "okay", "ok", "please", "well"})
# A topic made only of these is a clipped command, such as "on" for "open".
_SMALL_WORDS = frozenset(
    {"on", "of", "in", "at", "it", "is", "and", "or", "that", "this", "a", "an", "the", "to", "for"}
)
_LEAVE = (
    "open ",
    "focus ",
    "show ",
    "go to ",
    "switch to ",
    "explain ",
    "read ",
    "plan ",
    "edit ",
    "find ",
    "pause",
    "resume",
    "stop",
    "cancel",
    "approve",
    "reject",
    "what ",
    "why ",
    "help",
    "start ",
    "undo ",
    "install ",
    "submit ",
    "review ",
    "repeat ",
    "search the web",
    "search git hub",
    "search github",
    "search files",
)


def _for_query(match: re.Match[str] | None) -> str | None:
    if match is None or match.group("tail") is None:
        return None
    return (match.group("query") or "").strip()


def youtube_match(norm: str) -> tuple[str, str] | None:
    """Return (kind, query). No ``for`` and no kind means the YouTube home page."""
    match = _YOUTUBE.match(norm)
    if match is None:
        return None
    kind = _YOUTUBE_KIND.get(match.group("kind") or "", "videos")
    if match.group("tail") is None and match.group("kind") is None:
        return None
    return kind, (match.group("query") or "").strip()


def wiki_match(norm: str) -> str | None:
    return _for_query(_WIKI.match(norm))


def drive_match(norm: str) -> str | None:
    return _for_query(_DRIVE.match(norm))


def calendar_match(norm: str) -> str | None:
    return _for_query(_CALENDAR.match(norm))


def gmail_match(norm: str) -> str | None:
    return _for_query(_GMAIL.match(norm))


def library_match(norm: str) -> str | None:
    """Return a fixed YouTube list key, or None. The address is not spoken."""
    match = _LIBRARY.match(norm)
    if match is None:
        return None
    return _LIBRARY_KEY.get(match.group("page"))


def _fixed_search(norm: str) -> bool:
    return (
        youtube_match(norm) is not None
        or wiki_match(norm) is not None
        or drive_match(norm) is not None
        or calendar_match(norm) is not None
        or gmail_match(norm) is not None
        or library_match(norm) is not None
    )


def reserved_search(norm: str) -> bool:
    """True when the phrase opens or searches a fixed page, not the project files."""
    if norm.startswith(("search the web", "search git hub", "search github")):
        return True
    return maps_match(norm) is not None or named_page_search(norm) is not None or _fixed_search(norm)


def site_search_target(site: str, kind: str, query: str) -> tuple[str, str, str] | None:
    """Return the address, the spoken label, and the title token for one site search.

    The host is one of the allowlisted pages. The query is not taken as an address.
    """
    cleaned = web_query(query)
    if cleaned is None:
        return None
    quoted = urllib.parse.quote_plus(cleaned)
    if site == "youtube" and kind in _YOUTUBE_FILTER:
        url = f"https://www.youtube.com/results?search_query={quoted}{_YOUTUBE_FILTER[kind]}"
        return url, f"YouTube {kind} for {cleaned}", f"{cleaned} - YouTube"
    if site == "wikipedia" and kind == "search":
        url = f"https://www.wikipedia.org/w/index.php?search={quoted}"
        return url, f"Wikipedia for {cleaned}", f"{cleaned} - Wikipedia"
    if site == "drive" and kind == "search":
        url = f"https://drive.google.com/drive/search?q={quoted}"
        return url, f"Google Drive for {cleaned}", "Google Drive"
    if site == "calendar" and kind == "search":
        url = f"https://calendar.google.com/calendar/u/0/r/search?q={quoted}"
        return url, f"Google Calendar for {cleaned}", "Google Calendar"
    if site == "gmail" and kind == "search":
        url = f"https://mail.google.com/mail/u/0/#search/{quoted}"
        return url, f"Gmail for {cleaned}", "Gmail"
    return None


def library_target(page: str) -> tuple[str, str, str] | None:
    """Return the address, the spoken label, and the title token for one YouTube list."""
    table = {
        "watch_later": ("https://www.youtube.com/playlist?list=WL", "Watch later", "Watch later"),
        "subscriptions": (
            "https://www.youtube.com/feed/subscriptions",
            "Subscriptions",
            "Subscriptions",
        ),
        "playlists": ("https://www.youtube.com/feed/playlists", "Your playlists", "Playlists"),
    }
    return table.get(page)


@dataclass(frozen=True)
class Section:
    """One same-host part of a page. The address is fixed in code."""

    site: str
    key: str
    url: str
    label: str
    token: str
    phrase: str
    follow: tuple[str, ...]
    spoken: tuple[str, ...]
    note: str = ""


# Left panels and footers that have a stable address on the same host.
# A menu that is only a button is not listed, and it is not clicked.
# Maps has no home section: "home" stays a place search.
SECTIONS: tuple[Section, ...] = (
    Section(
        "youtube",
        "home",
        "https://www.youtube.com/",
        "YouTube home",
        "YouTube",
        "you tube home",
        ("home", "you tube home", "youtube home"),
        ("you tube home", "youtube home"),
    ),
    Section(
        "youtube",
        "shorts",
        "https://www.youtube.com/shorts",
        "YouTube Shorts",
        "YouTube",
        "you tube shorts",
        ("shorts", "you tube shorts", "youtube shorts"),
        ("you tube shorts", "youtube shorts"),
    ),
    Section(
        "youtube",
        "history",
        "https://www.youtube.com/feed/history",
        "YouTube History",
        "YouTube",
        "you tube history",
        ("history", "you tube history", "youtube history"),
        ("you tube history", "youtube history"),
    ),
    Section(
        "youtube",
        "trending",
        "https://www.youtube.com/feed/trending",
        "Trending",
        "YouTube",
        "you tube trending",
        ("trending", "you tube trending", "youtube trending"),
        ("you tube trending", "youtube trending"),
    ),
    Section(
        "youtube",
        "liked",
        "https://www.youtube.com/playlist?list=LL",
        "Liked videos",
        "YouTube",
        "you tube liked",
        ("liked", "liked videos", "you tube liked", "youtube liked"),
        ("you tube liked", "youtube liked"),
    ),
    Section(
        "youtube",
        "about",
        "https://www.youtube.com/about/",
        "YouTube about",
        "YouTube",
        "you tube about",
        ("about", "you tube about", "youtube about"),
        ("you tube about", "youtube about"),
    ),
    Section(
        "youtube",
        "terms",
        "https://www.youtube.com/t/terms",
        "YouTube terms",
        "YouTube",
        "you tube terms",
        ("terms", "you tube terms", "youtube terms"),
        ("you tube terms", "youtube terms"),
    ),
    Section(
        "youtube",
        "privacy",
        "https://www.youtube.com/t/privacy",
        "YouTube privacy",
        "YouTube",
        "you tube privacy",
        ("privacy", "you tube privacy", "youtube privacy"),
        ("you tube privacy", "youtube privacy"),
    ),
    Section(
        "gmail",
        "inbox",
        "https://mail.google.com/mail/u/0/#inbox",
        "Gmail inbox",
        "Gmail",
        "gmail inbox",
        ("inbox", "gmail inbox", "mail inbox"),
        ("gmail inbox", "mail inbox"),
    ),
    Section(
        "gmail",
        "starred",
        "https://mail.google.com/mail/u/0/#starred",
        "Gmail starred",
        "Gmail",
        "gmail starred",
        ("starred", "gmail starred", "mail starred"),
        ("gmail starred", "mail starred"),
    ),
    Section(
        "gmail",
        "sent",
        "https://mail.google.com/mail/u/0/#sent",
        "Gmail sent",
        "Gmail",
        "gmail sent",
        ("sent", "gmail sent", "mail sent"),
        ("gmail sent", "mail sent"),
    ),
    Section(
        "gmail",
        "drafts",
        "https://mail.google.com/mail/u/0/#drafts",
        "Gmail drafts",
        "Gmail",
        "gmail drafts",
        ("drafts", "gmail drafts", "mail drafts"),
        ("gmail drafts", "mail drafts"),
    ),
    Section(
        "gmail",
        "spam",
        "https://mail.google.com/mail/u/0/#spam",
        "Gmail spam",
        "Gmail",
        "gmail spam",
        ("spam", "gmail spam", "mail spam"),
        ("gmail spam", "mail spam"),
    ),
    Section(
        "gmail",
        "compose",
        "https://mail.google.com/mail/?view=cm&fs=1",
        "New email",
        "Gmail",
        "new email",
        ("new email", "compose", "write an email", "new mail", "gmail compose"),
        ("new email", "write an email", "gmail compose"),
        "Say the message. I will not send it.",
    ),
    Section(
        "gmail",
        "trash",
        "https://mail.google.com/mail/u/0/#trash",
        "Gmail trash",
        "Gmail",
        "gmail trash",
        ("trash", "gmail trash", "mail trash"),
        ("gmail trash", "mail trash"),
        "I will not delete mail.",
    ),
    Section(
        "drive",
        "home",
        "https://drive.google.com/drive/home",
        "Drive home",
        "Google Drive",
        "drive home",
        ("home", "drive home", "google drive home"),
        ("drive home", "google drive home"),
    ),
    Section(
        "drive",
        "my_drive",
        "https://drive.google.com/drive/my-drive",
        "My Drive",
        "Google Drive",
        "my drive",
        ("my drive",),
        ("my drive",),
    ),
    Section(
        "drive",
        "shared",
        "https://drive.google.com/drive/shared-with-me",
        "Shared with me",
        "Google Drive",
        "drive shared",
        ("shared", "shared with me", "drive shared"),
        ("drive shared", "shared with me", "google drive shared"),
    ),
    Section(
        "drive",
        "recent",
        "https://drive.google.com/drive/recent",
        "Drive recent",
        "Google Drive",
        "drive recent",
        ("recent", "drive recent", "google drive recent"),
        ("drive recent", "google drive recent"),
    ),
    Section(
        "drive",
        "starred",
        "https://drive.google.com/drive/starred",
        "Drive starred",
        "Google Drive",
        "drive starred",
        ("starred", "drive starred", "google drive starred"),
        ("drive starred", "google drive starred"),
    ),
    Section(
        "drive",
        "trash",
        "https://drive.google.com/drive/trash",
        "Drive trash",
        "Google Drive",
        "drive trash",
        ("trash", "drive trash", "google drive trash"),
        ("drive trash", "google drive trash"),
        "I will not delete files.",
    ),
    Section(
        "calendar",
        "day",
        "https://calendar.google.com/calendar/u/0/r/day",
        "Calendar day",
        "Google Calendar",
        "calendar day",
        ("day", "calendar day", "google calendar day"),
        ("calendar day", "google calendar day"),
    ),
    Section(
        "calendar",
        "week",
        "https://calendar.google.com/calendar/u/0/r/week",
        "Calendar week",
        "Google Calendar",
        "calendar week",
        ("week", "calendar week", "google calendar week"),
        ("calendar week", "google calendar week"),
    ),
    Section(
        "calendar",
        "month",
        "https://calendar.google.com/calendar/u/0/r/month",
        "Calendar month",
        "Google Calendar",
        "calendar month",
        ("month", "calendar month", "google calendar month"),
        ("calendar month", "google calendar month"),
    ),
    Section(
        "calendar",
        "year",
        "https://calendar.google.com/calendar/u/0/r/year",
        "Calendar year",
        "Google Calendar",
        "calendar year",
        ("year", "calendar year", "google calendar year"),
        ("calendar year", "google calendar year"),
    ),
    Section(
        "calendar",
        "schedule",
        "https://calendar.google.com/calendar/u/0/r/agenda",
        "Calendar schedule",
        "Google Calendar",
        "calendar schedule",
        ("schedule", "calendar schedule", "google calendar schedule"),
        ("calendar schedule", "google calendar schedule"),
    ),
    Section(
        "github",
        "home",
        "https://github.com/",
        "GitHub home",
        "GitHub",
        "git hub home",
        ("home", "git hub home", "github home"),
        ("git hub home", "github home"),
    ),
    Section(
        "github",
        "notifications",
        "https://github.com/notifications",
        "GitHub notifications",
        "GitHub",
        "git hub notifications",
        ("notifications", "git hub notifications", "github notifications"),
        ("git hub notifications", "github notifications"),
    ),
    Section(
        "github",
        "explore",
        "https://github.com/explore",
        "GitHub explore",
        "GitHub",
        "git hub explore",
        ("explore", "git hub explore", "github explore"),
        ("git hub explore", "github explore"),
    ),
    Section(
        "github",
        "pulls",
        "https://github.com/pulls",
        "Pull requests",
        "GitHub",
        "pull requests",
        ("pulls", "pull requests", "git hub pulls", "git hub pull requests"),
        ("pull requests", "git hub pulls", "git hub pull requests"),
    ),
    Section(
        "github",
        "settings",
        "https://github.com/settings/profile",
        "GitHub settings",
        "GitHub",
        "git hub settings",
        ("settings", "git hub settings", "github settings"),
        ("git hub settings", "github settings"),
        "I will not change them.",
    ),
    Section(
        "wikipedia",
        "contents",
        "https://www.wikipedia.org/wiki/Wikipedia:Contents",
        "Wikipedia contents",
        "Wikipedia",
        "wikipedia contents",
        ("contents", "wikipedia contents", "wiki contents"),
        ("wikipedia contents", "wiki contents"),
    ),
    Section(
        "wikipedia",
        "current",
        "https://www.wikipedia.org/wiki/Portal:Current_events",
        "Current events",
        "Wikipedia",
        "wikipedia current events",
        ("current events", "wikipedia current events", "wiki current events"),
        ("wikipedia current events", "wiki current events"),
    ),
    Section(
        "wikipedia",
        "random",
        "https://www.wikipedia.org/wiki/Special:Random",
        "Random article",
        "Wikipedia",
        "wikipedia random",
        ("random", "random article", "wikipedia random", "wiki random"),
        ("wikipedia random", "wiki random"),
    ),
    Section(
        "wikipedia",
        "about",
        "https://www.wikipedia.org/wiki/Wikipedia:About",
        "Wikipedia about",
        "Wikipedia",
        "wikipedia about",
        ("about", "wikipedia about", "wiki about"),
        ("wikipedia about", "wiki about"),
    ),
    Section(
        "wikipedia",
        "home",
        "https://www.wikipedia.org/wiki/Main_Page",
        "Wikipedia home",
        "Wikipedia",
        "wikipedia home",
        ("home", "main page", "wikipedia home", "wiki home", "wikipedia main page"),
        ("wikipedia home", "wiki home", "wikipedia main page", "wiki main page"),
    ),
    Section(
        "docs",
        "home",
        "https://docs.google.com/document/u/0/",
        "Docs home",
        "Docs",
        "docs home",
        ("home", "docs home", "google docs home"),
        ("docs home", "google docs home"),
    ),
    Section(
        "docs",
        "recent",
        "https://docs.google.com/document/u/0/",
        "Docs recent",
        "Docs",
        "docs recent",
        ("recent", "docs recent", "google docs recent"),
        ("docs recent", "google docs recent"),
    ),
    Section(
        "colab",
        "home",
        "https://colab.research.google.com/",
        "Colab home",
        "Colab",
        "co lab home",
        ("home", "co lab home", "colab home"),
        ("co lab home", "colab home"),
    ),
    Section(
        "colab",
        "recent",
        "https://colab.research.google.com/",
        "Colab recent",
        "Colab",
        "co lab recent",
        ("recent", "co lab recent", "colab recent"),
        ("co lab recent", "colab recent"),
    ),
    Section(
        "chatgpt",
        "new",
        "https://chatgpt.com/",
        "New chat",
        "ChatGPT",
        "chat gee pee tee new chat",
        ("new chat", "chat gee pee tee new chat"),
        ("chat gee pee tee new chat",),
    ),
    Section(
        "claude",
        "new",
        "https://claude.ai/new",
        "New chat",
        "Claude",
        "claude new chat",
        ("new chat", "claude new chat"),
        ("claude new chat",),
    ),
)

_BY_SECTION = {(row.site, row.key): row for row in SECTIONS}
_FOLLOW: dict[tuple[str, str], Section] = {}
_GLOBAL: dict[str, Section] = {}
for _row in SECTIONS:
    _host = urllib.parse.urlparse(_row.url).hostname or ""
    if urllib.parse.urlparse(_row.url).scheme != "https" or _host not in _HOSTS:
        raise RuntimeError(_row.url)
    for _phrase in _row.follow:
        if (_row.site, _phrase) in _FOLLOW:
            raise RuntimeError(_phrase)
        _FOLLOW[(_row.site, _phrase)] = _row
    for _phrase in _row.spoken:
        if _phrase in _GLOBAL:
            raise RuntimeError(_phrase)
        _GLOBAL[_phrase] = _row
    if _GLOBAL.get(_row.phrase) is not _row:
        raise RuntimeError(_row.phrase)


def section_target(site: str, section: str) -> tuple[str, str, str, str] | None:
    """Return the address, label, title token, and honesty note for one section."""
    found = _BY_SECTION.get((site, section))
    if found is None:
        return None
    return found.url, found.label, found.token, found.note


def section_opened_line(label: str, note: str) -> str:
    line = f"{label} is open."
    return f"{line} {note}" if note else line


def section_would_line(label: str, note: str) -> str:
    line = f"{label} would be opened."
    return f"{line} {note}" if note else line


def section_blocked_line(label: str) -> str:
    return f"Read only mode will not open {label}."


def section_match(norm: str) -> tuple[str, str] | None:
    """Return (site, section) when the phrase names that part of a page.

    A bare word such as home or inbox is not enough. The site name has to be
    in the phrase. site_followup matches the bare word only while that page
    is already open.
    """
    for candidate in (norm, _strip_nav(norm)):
        found = _GLOBAL.get(candidate)
        if found is not None:
            return found.site, found.key
    return None


def search_body(site: str, kind: str, query: str) -> str:
    if site == "youtube":
        return f"YouTube {kind} for {query}"
    if site == "wikipedia":
        return f"Wikipedia for {query}"
    if site == "drive":
        return f"Google Drive for {query}"
    if site == "calendar":
        return f"Google Calendar for {query}"
    if site == "gmail":
        return f"Gmail for {query}"
    return "that page"


def searching_line(site: str, kind: str, query: str) -> str:
    line = f"Searching {search_body(site, kind, query)}."
    if site == "gmail":
        return line + " I will not send mail."
    return line


def would_search_line(site: str, kind: str, query: str) -> str:
    line = f"I would search {search_body(site, kind, query)}."
    if site == "gmail":
        return line + " I will not send mail."
    return line


def blocked_search_line(site: str) -> str:
    name = _SEARCH_NAME.get(site, "that page")
    line = f"Read only mode will not search {name}."
    if site == "gmail":
        return line + " I will not send mail."
    return line


def ask_search_line(site: str) -> str:
    name = _SEARCH_NAME.get(site, "that page")
    return f"Say what to search for on {name}."


def _bare_words(norm: str, verbs: tuple[str, ...] = ("search for", "search")) -> str | None:
    """Return the topic words, without the lead-in the recognizer adds.

    Heard on 2026-10-29: "oh stephen wolfram", "a search the a beautiful mind".
    A lone small word such as "on" is a clipped command, not a topic.
    """
    from voice_os.parse import _FILLER

    words = norm.split()
    lead = 0
    while lead < len(words) and words[lead] in _LEAD_IN:
        lead += 1
    rest = " ".join(words[lead:])
    polite = lead
    while polite < len(words) and words[polite] in _FILLER:
        polite += 1
    tail = " ".join(words[polite:])
    for verb in verbs:
        if tail.startswith(verb + " "):
            rest = tail[len(verb) :].strip()
            break
    cleaned = web_query(rest)
    if cleaned is None or len(cleaned.split()) > 6:
        return None
    if all(word in _LEAD_IN or word in _SMALL_WORDS for word in cleaned.split()):
        return None
    return cleaned


def _phrase_kind(norm: str) -> str:
    from voice_os.parse import parse as parse_phrase

    return parse_phrase(norm).kind


def _hands_off(norm: str) -> bool:
    """True when the phrase is a real command and must not become a site follow-up."""
    if reserved_search(norm) or norm.startswith(_LEAVE):
        return True
    if "extension" in norm and norm.startswith("download"):
        return True
    # "oh been mozilla firefox" is an open. The verb is not the first word.
    from voice_os.parse import parse as parse_phrase

    command = parse_phrase(norm)
    return (
        command.name in {"open_app", "open_site", "open_section", "download_extension"}
        or command.name in CONTROL_CAPABILITIES
        or command.kind in {"control", "refuse"}
    )


def _youtube_refusal(norm: str) -> str | None:
    if "extension" in norm:
        return None
    if norm.startswith(("download the app", "download app", "install the app", "install app")):
        return None
    if norm in {"subscribe", "unsubscribe"} or norm.startswith(("subscribe ", "unsubscribe ")):
        return "I cannot see the Subscribe button, so I will not click it."
    if norm == "save" or norm.startswith("save "):
        return "I cannot see Save, so I will not click it. Say watch later to open that list."
    if norm == "add" or norm.startswith("add "):
        return "I cannot see your playlists, so I will not pick one. Say my playlists to open the list."
    if norm == "download" or norm.startswith("download "):
        return "I will not download from YouTube."
    return None


def _youtube_special(norm: str, query: str) -> str | None:
    refusal = _youtube_refusal(norm)
    if refusal is not None:
        return "say:" + refusal
    if control_command(norm) is not None:
        # "play the second video", "pause", "scroll down": the runtime does these.
        return None
    if _PICK.search(norm):
        return "say:Say play the first video, or another number up to the fifth."
    if norm == "subscriptions":
        return "open my subscriptions"
    kind = _YOUTUBE_KIND.get(norm)
    if kind is None:
        return None
    if web_query(query) is None:
        return "say:Say what to search for on YouTube."
    if kind == "videos":
        return f"search you tube for {query}"
    return f"search you tube {kind} for {query}"


def _github_switch(norm: str, query: str) -> str | None:
    single = {
        "code": "code",
        "issues": "issues",
        "issue": "issues",
        "users": "users",
        "user": "users",
        "people": "people",
        "repositories": "",
        "repos": "",
    }
    if norm in single:
        if web_query(query) is None:
            return "say:Say what to search for on GitHub."
        slot = single[norm]
        extra = f" {slot}" if slot else ""
        return f"search git hub{extra} for {query}"
    match = re.match(r"^(code|issues|issue|users|user|people)\s+(.+)$", norm)
    if match is None:
        return None
    cleaned = web_query(match.group(2))
    if cleaned is None:
        return None
    slot = {"code": "code", "issues": "issues", "issue": "issues", "users": "users", "user": "users", "people": "people"}[
        match.group(1)
    ]
    return f"search git hub {slot} for {cleaned}"


_NAV_LEAD = (
    "please ",
    "open the ",
    "go to the ",
    "show the ",
    "open ",
    "go to ",
    "show ",
    "the ",
)
_MENU_WORDS = {
    "menu",
    "drop down",
    "dropdown",
    "drop down menu",
    "dropdown menu",
    "account menu",
    "more",
}
_PANEL_WORDS = {"left panel", "side panel"}
_FOOTER_WORDS = {"footer"}


def _strip_nav(norm: str) -> str:
    """Drop a leading open, go to, show, please, or the. Leave the rest."""
    rest = norm.strip()
    changed = True
    while changed and rest:
        changed = False
        for prefix in _NAV_LEAD:
            if rest.startswith(prefix):
                rest = rest[len(prefix) :].strip()
                changed = True
                break
    return rest


def _menu_line(mode: str) -> str:
    lines = {
        "youtube": "I cannot see that menu, so I will not click it. Say history, shorts, or footer.",
        "gmail": (
            "I cannot see that menu, so I will not click it. "
            "Say new email to dictate, or say inbox, sent, or trash. I will not send mail."
        ),
        "drive": (
            "I cannot see that menu, so I will not click it. "
            "Say my drive, recent, or trash. I will not delete files."
        ),
        "calendar": (
            "I cannot see that menu, so I will not click it. "
            "Say day, week, or month. I will not create an event."
        ),
        "github": (
            "I cannot see that menu, so I will not click it. "
            "Say notifications, pulls, or settings. I will not change settings."
        ),
        "wikipedia": "I cannot see that menu, so I will not click it. Say contents, random, or about.",
        "docs": (
            "I cannot see that menu, so I will not click it. "
            "Say home or recent. I will not open a spreadsheet."
        ),
        "colab": "I cannot see that menu, so I will not click it. Say home.",
        "maps": (
            "I cannot see that menu, so I will not click it. "
            "Say a place, such as home, downtown, or beach."
        ),
        "web": "I cannot see that menu, so I will not click it. Say what to search for.",
        "grok": "I cannot see that menu, so I will not click it. I will not click the side panel.",
        "chatgpt": "I cannot see that menu, so I will not click it. Say new chat. I will not press Enter.",
        "claude": "I cannot see that menu, so I will not click it. Say new chat. I will not press Enter.",
    }
    return lines.get(mode, "I cannot see that menu, so I will not click it.")


def _panel_line(mode: str) -> str:
    lines = {
        "youtube": (
            "The left panel opens home, shorts, history, trending, and liked videos. "
            "Say watch later or my playlists for those lists."
        ),
        "gmail": (
            "The left panel opens inbox, starred, sent, drafts, spam, and trash. "
            "Say new email to dictate a message. I will not send mail."
        ),
        "drive": (
            "The left panel opens my drive, shared, recent, starred, and trash. "
            "I will not delete files."
        ),
        "calendar": "Say day, week, month, year, or schedule. I will not create an event.",
        "github": "The left panel opens home, notifications, explore, and pull requests.",
        "wikipedia": "Say contents, random, about, or main page.",
        "docs": "Say home or recent to open the document list. I will not open a spreadsheet.",
        "colab": "Say home to open Colab. I cannot see the side panel, so I will not click it.",
        "maps": (
            "I cannot see the side panel, so I will not click it. "
            "Say a place, such as home, downtown, or beach."
        ),
        "web": "I cannot see the side panel, so I will not click it. Say what to search for.",
        "grok": "I cannot see the side panel, so I will not click it.",
        "chatgpt": "I cannot see the side panel, so I will not click it. Say new chat.",
        "claude": "I cannot see the side panel, so I will not click it. Say new chat.",
    }
    return lines.get(mode, "I cannot see the side panel, so I will not click it.")


def _footer_line(mode: str) -> str:
    lines = {
        "youtube": (
            "The footer opens about, terms, and privacy. "
            "A link that leaves YouTube will not be opened."
        ),
        "gmail": "A link that leaves Gmail will not be opened. Say inbox, sent, drafts, or trash.",
        "drive": "A link that leaves Google Drive will not be opened. Say my drive, recent, or trash.",
        "calendar": "A link that leaves Google Calendar will not be opened. Say day, week, or month.",
        "github": (
            "Say settings to open that page. I will not change them. "
            "A link that leaves GitHub will not be opened."
        ),
        "wikipedia": "The footer opens about. A link that leaves Wikipedia will not be opened.",
        "docs": "A link that leaves Google Docs will not be opened. Say home or recent.",
        "colab": "A link that leaves Colab will not be opened.",
        "maps": (
            "A link that leaves Google Maps will not be opened. "
            "Say a place, such as home, downtown, or beach."
        ),
        "web": "A link that leaves the search page will not be opened. Say what to search for.",
        "grok": "A link that leaves Grok will not be opened. I will not click a menu.",
        "chatgpt": "A link that leaves ChatGPT will not be opened. I will not click a menu.",
        "claude": "A link that leaves Claude will not be opened. I will not click a menu.",
    }
    return lines.get(mode, "A link that leaves this site will not be opened.")


def _chrome_follow(mode: str, norm: str) -> str | None:
    """Open a known section, or say why a menu will not be clicked.

    Exact section names win over a search or a paste of that same word.
    """
    if mode in {"mousepad", "terminal", "vscode", "firefox"}:
        return None
    stripped = _strip_nav(norm)
    if mode == "grok" and stripped == "new chat":
        return "say:I cannot see the side panel, so I will not click it."
    if stripped in _MENU_WORDS:
        return "say:" + _menu_line(mode)
    if stripped in _PANEL_WORDS:
        return "say:" + _panel_line(mode)
    if stripped in _FOOTER_WORDS:
        return "say:" + _footer_line(mode)
    found = _FOLLOW.get((mode, stripped))
    if found is None:
        return None
    return found.phrase


def site_followup(mode: str, norm: str, query: str = "", kind: str = "") -> str | None:
    """Turn the next words into that page's next step.

    ``None`` means the original phrase stands. ``say:`` is spoken and is not a task.
    ``write:`` is pasted into the remembered page. Anything else is a command phrase.
    """
    if not mode:
        return None
    if mode == "youtube":
        special = _youtube_special(norm, query)
        if special is not None:
            return special
    if mode == "gmail" and (norm in {"send", "send it", "reply", "reply all"} or norm.startswith(("send ", "reply "))):
        return "say:I will not send mail."
    if mode == "calendar" and (norm in {"new event", "create event", "add event"} or norm.startswith(("new event", "create event"))):
        return "say:I will not create an event. Say what to search for on Google Calendar."
    if mode == "drive" and (norm.startswith(("delete", "share ", "move ")) or norm in {"share", "delete"}):
        return "say:I will not change files on Google Drive. Say what to search for."
    if mode == "docs" and (norm == "share" or norm.startswith("share ")):
        return "say:I will not share this document."
    if mode == "colab" and norm in {"run", "run it", "run the cell", "run cell"}:
        return "say:I will not press Enter on this page."
    if mode in _FIELDS and norm in _ENTER_WORDS:
        return "say:I will not press Enter on this page."
    if mode == "github":
        switched = _github_switch(norm, query)
        if switched is not None:
            return switched
    chrome = _chrome_follow(mode, norm)
    if chrome is not None:
        return chrome
    if _hands_off(norm):
        return None
    if mode == "gmail" and kind == "compose":
        if not norm or len(norm) > 240 or _phrase_kind(norm) != "dictation":
            return None
        return "write:" + norm
    if mode == "maps":
        return maps_followup(norm)
    if mode in RESEARCH_KEYS:
        # After "open deep mind", "robot learning" searches that site.
        cleaned = _bare_words(norm)
        return None if cleaned is None else f"search {SITES[mode].aliases[0]} for {cleaned}"
    phrases = {
        "youtube": "search you tube for",
        "github": "search git hub for",
        "wikipedia": "search wikipedia for",
        "drive": "search google drive for",
        "calendar": "search calendar for",
        "gmail": "search gmail for",
        "web": "search the web for",
    }
    if mode in phrases:
        verbs = ("search for", "search", "play", "watch") if mode == "youtube" else ("search for", "search")
        cleaned = _bare_words(norm, verbs)
        if cleaned is None:
            return None
        return f"{phrases[mode]} {cleaned}"
    if mode in _FIELDS or mode == "mousepad":
        if not norm or len(norm) > 240:
            return None
        return "write:" + norm
    if mode == "terminal":
        return "say:I will not type into the terminal."
    if mode == "vscode":
        return "say:I will not type into Visual Studio Code."
    if mode == "firefox":
        site = resolve_site(norm)
        # A popular site's name alone is not an open (voice_os.parse): it gets the hint with the verb.
        if (site is not None and site.key not in WEB_KEYS) or resolve_app(norm) is not None:
            return None
        return "say:Say which page to open, such as you tube, maps, or git hub."
    return None


def named_page_search(norm: str) -> Site | None:
    """Return a page when the phrase is exactly ``search <that page>``.

    ``search the web`` and ``search git hub`` are handled before this.
    A file search keeps any other ``search`` phrase, a popular site's name (voice_os.webcatalog) among them:
    "search pandas" or "search numpy" searches the project in view, as before the catalog; "open pandas" opens it.
    """
    match = _PAGE_SEARCH.match(norm)
    if match is None:
        return None
    site = resolve_site(match.group("rest"))
    return None if site is None or site.key in WEB_KEYS else site


def resolve_site(phrase: str) -> Site | None:
    spoken = normalize(phrase).strip(" ?.!")
    # A site's own key also names it: plans and commands carry the key ("nvidia_blog").
    key = _BY_ALIAS.get(spoken) or (spoken if spoken in SITES else None)
    if key is None:
        return None
    return SITES[key]


# What sites put between a page's own words and their name: "Kalman filter - Wikipedia", "Issues · owner/name ·
# GitHub", "Home / X", "Notion – The all-in-one workspace", and Firefox's " — Mozilla Firefox".
_TITLE_PARTS = re.compile(r"\s+[-—–|·/]\s+")


def site_from_title(title: str) -> Site | None:
    """The known site a Firefox window title shows, or None.

    Sites give their own name a part of the title of its own, last ("Kalman filter - Wikipedia") or first ("Reddit -
    Dive into anything"), so the last part that is a site's name (its title token or label) is the site: "YouTube -
    Wikipedia" is Wikipedia's article about YouTube, as voice_os.context reads it. A name inside a part is the page's
    own words, and the popular sites (voice_os.webcatalog) are found only by a part of their own: their names are
    everyday words too, and "How to cook a medium steak" is not on Medium. The older and research sites, whose
    title words were chosen as their own ("Berkeley Artificial Intelligence"), are still found anywhere in the title
    when no part names a site.
    """
    parts = _TITLE_PARTS.split(" ".join(title.split()).casefold())
    for part in reversed(parts):
        for site in SITES.values():
            if part in (site.title_token.casefold(), site.label.casefold()):
                return site
    folded = title.casefold()
    for site in SITES.values():
        if site.key not in WEB_KEYS and site.title_token.casefold() in folded:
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


def github_match(norm: str) -> tuple[str, str] | None:
    """Return (kind, query) for a GitHub search phrase. An empty query asks for the words."""
    match = _GITHUB.match(norm)
    if match is None:
        return None
    kind = _KINDS.get(match.group("kind") or "", "repositories")
    return kind, (match.group("query") or "").strip()


def github_target(query: str, kind: str) -> tuple[str, str, str] | None:
    """Return the GitHub search address, the spoken label, and the title token.

    The host is always github.com. The kind is one of four lists chosen here.
    A spoken address cannot replace either one.
    """
    cleaned = web_query(query)
    named = _GITHUB_TITLE.get(kind)
    if cleaned is None or named is None:
        return None
    spoken, token = named
    quoted = urllib.parse.quote_plus(cleaned)
    url = f"https://github.com/search?q={quoted}&type={kind}"
    return url, f"GitHub {spoken} for {cleaned}", token


def bare_web_search(text: str) -> bool:
    heard = " ".join(normalize(text).replace("[unk]", " ").split())
    return heard in {"search the web", "search the web for", "search for"}


def bare_github_search(text: str) -> bool:
    heard = " ".join(normalize(text).replace("[unk]", " ").split())
    parsed = github_match(heard)
    if parsed is None:
        return False
    _kind, query = parsed
    return query == ""


def bare_maps_search(text: str) -> bool:
    heard = " ".join(normalize(text).replace("[unk]", " ").split())
    return maps_match(heard) == ""


def bare_youtube_search(text: str) -> bool:
    heard = " ".join(normalize(text).replace("[unk]", " ").split())
    parsed = youtube_match(heard)
    return parsed is not None and parsed[1] == ""


def bare_fixed_search(text: str) -> str | None:
    """Return the phrase to rebuild when the grammar kept ``search … for`` and dropped the words."""
    heard = " ".join(normalize(text).replace("[unk]", " ").split())
    options = (
        ("search wikipedia for", wiki_match, "search wikipedia for"),
        ("search wiki for", wiki_match, "search wiki for"),
        ("search google drive for", drive_match, "search google drive for"),
        ("search drive for", drive_match, "search drive for"),
        ("search google calendar for", calendar_match, "search google calendar for"),
        ("search calendar for", calendar_match, "search calendar for"),
        ("search gmail for", gmail_match, "search gmail for"),
        ("search mail for", gmail_match, "search gmail for"),
    )
    for exact, matcher, rewrite in options:
        if heard == exact and matcher(heard) == "":
            return rewrite
    return None


def drop_grammar_query(text: str) -> str:
    """Keep ``search … for`` from a command-grammar reading and drop the words after it.

    Topic words are not in the command grammar, so the decoder fills that slot
    with grammar words: on 2026-10-30 "search you tube for cats" came back as
    "search you tube for cancel". The free pass supplies the real words.
    """
    heard = " ".join(normalize(text).split())
    tube = youtube_match(heard)
    if tube is not None and tube[1]:
        kind = tube[0]
        return "search you tube for" if kind == "videos" else f"search you tube {kind} for"
    if maps_match(heard):
        return "search google maps for"
    web = web_match(heard)
    if web is not None and web[1]:
        return "search the web for"
    hub = github_match(heard)
    if hub is not None and hub[1]:
        slot = {"repositories": "", "code": " code", "issues": " issues", "users": " users", "people": " people"}
        return f"search git hub{slot.get(hub[0], '')} for"
    for prefix in (
        "search wikipedia for",
        "search wiki for",
        "search google drive for",
        "search drive for",
        "search google calendar for",
        "search calendar for",
        "search gmail for",
        "search mail for",
    ):
        if heard.startswith(prefix + " "):
            return prefix
    return text


def needs_query_pass(text: str) -> bool:
    """True when the command grammar kept the verb and dropped the query."""
    return (
        bare_web_search(text)
        or bare_github_search(text)
        or bare_maps_search(text)
        or bare_youtube_search(text)
        or bare_fixed_search(text) is not None
    )


def _youtube_phrase(kind: str, query: str) -> str:
    if kind == "videos":
        return f"search you tube for {query}"
    return f"search you tube {kind} for {query}"


def _words_after_for(free: str) -> str | None:
    """The topic in a free reading such as "search you to for cats", whose site name was misheard."""
    if not free.startswith("search ") or " for " not in free:
        return None
    return web_query(free.split(" for ", 1)[1])


def salvage_search(grammar_heard: str, free_heard: str) -> str:
    """Keep a command-grammar hit unless it ate the words after 'search for'."""
    if bare_maps_search(grammar_heard):
        free = " ".join(normalize(free_heard).split())
        for prefix in ("search google maps for ", "search maps for ", "search for "):
            if free.startswith(prefix):
                cleaned = web_query(free[len(prefix) :])
                if cleaned is not None:
                    return f"search google maps for {cleaned}"
        cleaned = web_query(free)
        if cleaned is not None and not free.startswith("search "):
            return f"search google maps for {cleaned}"
        after = _words_after_for(free)
        return f"search google maps for {after}" if after else grammar_heard
    if bare_youtube_search(grammar_heard):
        free = " ".join(normalize(free_heard).split())
        parsed = youtube_match(free)
        if parsed is not None and web_query(parsed[1]) is not None:
            return _youtube_phrase(parsed[0], web_query(parsed[1]) or "")
        for prefix in ("search you tube for ", "search youtube for ", "search for "):
            if free.startswith(prefix):
                cleaned = web_query(free[len(prefix) :])
                if cleaned is not None:
                    return f"search you tube for {cleaned}"
        cleaned = web_query(free)
        if cleaned is not None and not free.startswith("search "):
            return f"search you tube for {cleaned}"
        after = _words_after_for(free)
        if after:
            kind = (youtube_match(" ".join(normalize(grammar_heard).replace("[unk]", " ").split())) or ("videos", ""))[0]
            return _youtube_phrase(kind, after)
        return grammar_heard
    fixed = bare_fixed_search(grammar_heard)
    if fixed is not None:
        free = " ".join(normalize(free_heard).split())
        prefix = fixed + " "
        if free.startswith(prefix) and web_query(free[len(prefix) :]) is not None:
            return f"{fixed} {web_query(free[len(prefix) :])}"
        cleaned = web_query(free)
        if cleaned is not None and not free.startswith("search "):
            return f"{fixed} {cleaned}"
        return grammar_heard
    if bare_web_search(grammar_heard):
        free = " ".join(normalize(free_heard).split())
        for prefix in ("search the web for ", "search for ", "look up "):
            if free.startswith(prefix) and web_query(free[len(prefix) :]) is not None:
                return f"search the web for {web_query(free[len(prefix) :])}"
        return grammar_heard
    if not bare_github_search(grammar_heard):
        return grammar_heard
    free = " ".join(normalize(free_heard).split())
    parsed = github_match(free)
    if parsed is None:
        return grammar_heard
    kind, query = parsed
    cleaned = web_query(query)
    if cleaned is None:
        return grammar_heard
    slot = {"repositories": "", "code": " code", "issues": " issues", "users": " users"}[kind]
    return f"search git hub{slot} for {cleaned}"


def has_text_field(key: str) -> bool:
    return key in _FIELDS


def compose_point(width: int, height: int) -> tuple[int, int] | None:
    """A point in the full-screen Gmail message box.

    To and Subject sit in the top band. Send sits along the bottom.
    The point stays in the middle of the message and never returns a key.
    """
    if width < 480 or height < 360:
        return None
    x = int(width * 0.38)
    y = int(height * 0.52)
    x = min(max(x, 96), width - 160)
    y = min(max(y, 200), height - 120)
    return x, y


def field_point(key: str, width: int, height: int) -> tuple[int, int] | None:
    """A window-relative point on the writing surface, or None when it is unknown.

    The point stays inside the page and off the right edge, where chat pages
    put Send. A click is not Enter, and this function never returns a key.
    """
    spec = _FIELDS.get(key)
    if spec is None or width < 480 or height < 360:
        return None
    x_frac, mode, y_value = spec
    x = int(width * x_frac)
    y = height - int(y_value) if mode == "bottom" else int(height * y_value)
    x = min(max(x, 96), width - 160)
    y = min(max(y, 160), height - 48)
    return x, y


def open_https(
    url: str,
    label: str,
    title_token: str,
    desktop: Any,
    cancel: CancelToken,
    *,
    dry_run: bool = False,
    spawn: Any = None,
    reuse: bool = True,
    proc: Path | None = None,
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
    if not _firefox_ids(desktop):
        # Starting Firefox, not adding a tab: refused while memory and swap are both nearly used up.
        from voice_os.memwatch import launch_headroom

        tight = launch_headroom("firefox", proc or Path("/proc"))
        if tight:
            return f"I did not open {label}: Firefox would have to start, and {tight}."
    argv = ("firefox", "--new-tab", url)
    # Not on the cancel token: when Firefox was closed this starts Firefox itself, with the windows and tabs it
    # restores, and Stop, a timeout or quitting Voice OS never ends it (voice_os.cancel).
    (spawn or _spawn)(argv)
    # A cold snap Firefox can take longer than a few seconds to show the title.
    # Focus only after the title matches, so a half-started window is not activated.
    deadline = time.monotonic() + 18
    while True:
        cancel.check()
        match_id = _matching_id(desktop, title_token)
        if match_id is not None:
            try:
                desktop.activate(match_id)
            except Exception:
                match_id = None
            if match_id is not None:
                active = desktop.active_window()
                title = "" if active is None else (active.title or "")
                focused = (
                    isinstance(active, Window)
                    and active.id == match_id
                    and _firefox_window(desktop, active)
                )
                if focused and title_token.casefold() in title.casefold():
                    return f"{label} is open."
        if time.monotonic() >= deadline:
            break
        time.sleep(0.2)
    return f"{label} did not open."


def _spawn(argv: tuple[str, ...]) -> subprocess.Popen[bytes]:
    require("spawn", "sites._spawn")
    return subprocess.Popen(
        list(argv),
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _focus_matching(desktop: Any, title_token: str, cancel: CancelToken) -> bool:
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


def _matching_id(desktop: Any, title_token: str) -> int | None:
    token = title_token.casefold()
    found = [wid for wid in _firefox_ids(desktop) if token in _window_title(desktop, wid).casefold()]
    if not found:
        return None
    try:
        return max(found, key=desktop.area)
    except Exception:
        return found[0]


def _window_title(desktop: Any, wid: int) -> str:
    try:
        return str(desktop.title(wid) or "")
    except Exception:
        return ""


def _firefox_ids(desktop: Any) -> list[int]:
    try:
        return [int(wid) for wid in desktop.windows_by_class("firefox")]
    except Exception:
        return []


def _firefox_window(desktop: Any, active: Window) -> bool:
    if "firefox" in (active.cls or "").casefold() or "firefox" in (active.title or "").casefold():
        return True
    return active.id in _firefox_ids(desktop)


# What a page's text field is, as the bridge add-on names roles (voice_os.bridge.ROLES).
_FIELD_ROLES = frozenset({"textbox", "searchbox"})


def site_at(address: str, hint: Site | None = None) -> Site | None:
    """The known site whose fixed address has the same host as ``address``, or None. ``hint`` (the site the title
    suggests) is kept when its host is this one, since a host can serve more than one known site."""
    try:
        host = (urllib.parse.urlsplit(address).hostname or "").casefold()
    except ValueError:
        return None
    if not host or not address.startswith("https://"):
        return None

    def own(site: Site) -> str:
        return (urllib.parse.urlsplit(site.url).hostname or "").casefold()

    if hint is not None and own(hint) == host:
        return hint
    return next((site for site in SITES.values() if own(site) == host), None)


def _field_box(page: Any, near: tuple[int, int]) -> tuple[int, int, int, int] | None:
    """The screen box (left, top, width, height) of the enabled text field the add-on reported nearest ``near``
    (a screen point): one whose box holds it first. None when the page reports no text field."""
    boxes = []
    for item in getattr(page, "elements", ()):
        if item.role not in _FIELD_ROLES or item.disabled:
            continue
        scale = page.ratio
        left, top = round((page.screen_x + item.x) * scale), round((page.screen_y + item.y) * scale)
        width, height = max(1, round(item.width * scale)), max(1, round(item.height * scale))
        boxes.append((left, top, width, height))

    def distance(box: tuple[int, int, int, int]) -> tuple[bool, float]:
        left, top, width, height = box
        inside = left <= near[0] < left + width and top <= near[1] < top + height
        return not inside, ((left + width / 2 - near[0]) ** 2 + (top + height / 2 - near[1]) ** 2) ** 0.5

    return min(boxes, key=distance) if boxes else None


def _aimed(sentence: str, aimed: str, evidence: str, goal: str) -> WriteResult:
    """A page draft's start, recorded for what its aim did (GATE-2 fix round 2, the C2 re-check's N1): a click that
    landed is delivered (verified at "delivered"); one that did not is a failure (verification_failed); "manual", the
    add-on reporting no field so nothing was clicked, claims no proof (no verify: the phrase reads completed). Drafting
    starts in each, as before, and the words are unchanged."""
    if aimed == "clicked":
        return WriteResult(sentence, True, evidence, "start_writing", goal=goal, level="delivered")
    if aimed == "manual":
        return WriteResult(sentence, True, evidence, "start_writing", goal=goal, level="")
    return WriteResult(sentence, False, f"{evidence}: the click did not land", "start_writing", goal=goal,
                       level="delivered")


class PageDraft:
    """Type into a focused allowlisted page. Enter is never pressed.

    A text field is clicked only where the bridge add-on (``screen.page_snapshot``) reports one, on a page whose
    address is the site's own host; the site then comes from that address, not the window title. Without the add-on
    nothing is clicked: the words are pasted where the cursor is, and the person is told to click the field
    (s2-pagedraft-blind-fraction-click). A page the add-on reports at another host is never written into.
    """

    def __init__(self, desktop: Any, screen: Any = None, *, gateway: Any, read_only: bool = False,
                 dry_run: bool = False, cancel: Any = None) -> None:
        self.desktop = desktop
        self.screen = screen
        # The actor's cancel token (Actor.use_cancel): Stop ends the page's phrase and its helpers (the C2 review's L6).
        self.cancel = cancel
        # The actor's gateway (GATE-2's A7+): one decision per phrase, ("page", "aim_field") or ("page", "type_text").
        self.gateway = gateway
        self.read_only, self.dry_run = read_only, dry_run
        self.phrases = Phrases(gateway, "page", self)
        self.drafting = False
        self.paused = False
        self.composing = False
        self.window_id: int | None = None
        self.site: Site | None = None
        self.chunks: list[str] = []

    def abandon(self) -> None:
        self.drafting = False
        self.paused = False
        self.composing = False
        self.window_id = None
        self.site = None
        self.chunks.clear()

    def focused_site(self) -> Site | None:
        """The known site in front: from the page's address when the add-on reports it, else named by the title
        (then nothing is clicked, see ``_aim``)."""
        active = self.desktop.active_window()
        if not isinstance(active, Window) or not _firefox_window(self.desktop, active):
            return None
        named = site_from_title(active.title or "")
        page = self._page(active.id)
        return named if page is None else site_at(page.url, named)

    def _foreign(self) -> bool:
        """True when the add-on reports the page in the drafting window at a host that is not the site's."""
        page = None if self.window_id is None else self._page(self.window_id)
        return page is not None and site_at(page.url, self.site) is not self.site

    def _page(self, wid: int) -> Any:
        """The add-on's report of the page in ``wid``, or None when it does not report it."""
        reader = getattr(self.screen, "page_snapshot", None)
        if not callable(reader):
            return None
        try:
            page = reader(wid)
        except Exception:
            return None
        return page if page is not None and getattr(page, "reader", "page") == "page" else None

    @phrase("aim_field")
    def start(self) -> WriteResult | None:
        site = self.focused_site()
        active = self.desktop.active_window()
        if site is None or not isinstance(active, Window):
            return None
        if site.key == "gmail":
            return WriteResult(
                "Say new email. I will not click the inbox. I will not send mail.",
                False,
                "gmail inbox is not a compose field",
                "start_writing",
                log=False,
            )
        self.site = site
        self.window_id = active.id
        self.drafting = True
        self.paused = False
        self.composing = False
        sentence, aimed = self._started(site)
        return _aimed(sentence, aimed, active.title or site.label, f"Write in {site.label}.")

    @phrase("aim_field")
    def start_on(self, key: str, compose: bool = False) -> WriteResult:
        """Aim a remembered page. The Voice OS window is usually the one in front."""
        site = SITES.get(key)
        if site is None:
            return WriteResult("I could not find that page.", False, "unknown site", "start_writing", log=False)
        if key == "gmail" and not compose:
            return WriteResult(
                "Say new email. I will not click the inbox. I will not send mail.",
                False,
                "gmail inbox is not a compose field",
                "start_writing",
                log=False,
            )
        match_id = _matching_id(self.desktop, site.title_token)
        if match_id is None:
            return WriteResult(f"I could not find {site.label}.", False, "no window", "start_writing")
        self.site = site
        self.window_id = match_id
        self.drafting = True
        self.paused = False
        self.composing = bool(compose and key == "gmail")
        if self.composing:
            aimed = self._aim(escape=False)
            sentence = {
                "clicked": "Writing in Gmail. I clicked the message box. I will not send it.",
                "manual": "Writing in Gmail. Click the message box if the cursor is not there. I will not send it.",
            }.get(aimed, "Writing in Gmail. I could not click the message box. I will not send it.")
            return _aimed(sentence, aimed, site.label, "Write in Gmail.")
        sentence, aimed = self._started(site)
        return _aimed(sentence, aimed, site.label, f"Write in {site.label}.")

    def _started(self, site: Site) -> tuple[str, str]:
        """What the start says, and what the aim did ("clicked", "manual", "refused")."""
        aimed = self._aim() if has_text_field(site.key) else "manual"
        if aimed == "clicked":
            return f"Writing in {site.label}. I clicked the text field. I will not press Enter.", aimed
        if aimed == "manual":
            return (f"Writing in {site.label}. Click the text field if the cursor is not there. I will not press "
                    "Enter.", aimed)
        return f"Writing in {site.label}. I could not click the text field. I will not press Enter.", aimed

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

    @phrase("type_text")
    def insert(self, spoken: str, *, literal: bool = False) -> WriteResult:
        """Paste into the page. ``literal`` text (a paste) keeps its own punctuation; lines still become spaces."""
        site = self.site
        if not self.drafting or site is None:
            return WriteResult("Writing is not started.", False, "not drafting", "insert_text", log=False)
        if self.paused:
            return WriteResult("Writing is paused.", False, "paused", "insert_text", log=False)
        text = (spoken if literal else apply_punctuation(spoken)).replace("\n", " ").strip()
        if not text:
            return WriteResult("I did not catch that.", False, "empty", "insert_text", log=False)
        aimed = ""
        if site.key == "gmail":
            aimed = self._aim(escape=False) if self.composing else "refused"
            if aimed == "refused":
                return WriteResult(
                    "I could not aim the message box in Gmail. I will not send it.",
                    False,
                    "aim refused",
                    "insert_text",
                    goal="Write in Gmail.",
                )
            evidence = "aimed the message box and pasted into Gmail"
        elif has_text_field(site.key):
            aimed = self._aim()
            if aimed == "refused":
                return WriteResult(
                    f"I could not aim the text field in {site.label}.",
                    False,
                    "aim refused",
                    "insert_text",
                    goal=f"Write in {site.label}.",
                )
            evidence = f"aimed the text field and pasted into {site.title_token}"
        if aimed == "manual":
            # No field was reported, so none was clicked: the words go where the cursor is.
            evidence = f"pasted where the cursor was in {site.title_token}, no field clicked"
        elif not aimed:
            if not self._still() or self._foreign():
                return WriteResult(
                    f"{site.label} is not in focus.", False, "focus refused", "insert_text", goal=f"Write in {site.label}."
                )
            evidence = f"pasted into {site.title_token}"
        self.phrases.acting()
        try:
            pasted = self.desktop.paste_text(text)
        except Exception:
            pasted = False
        if not pasted or not self._still():
            return WriteResult(
                f"That did not land in {site.label}.", False, "paste failed", "insert_text", goal=f"Write in {site.label}."
            )
        self.chunks.append(text)
        # With no field clicked the person hears so: the words went wherever the cursor was.
        into = f"where the cursor was in {site.label}" if aimed == "manual" else f"into {site.label}"
        said = f"Typed {into}. I cannot read the page back."
        if site.key == "gmail":
            said = f"Typed {into}. I cannot read the page back. I will not send it."
        return WriteResult(
            said,
            True,
            evidence,
            "insert_text",
            chars=len(text),
            goal=f"Type into {site.label}.",
            outcome=f"Typed into {site.label}.",
            level="delivered",  # pasted and still in front; the page cannot be read back
        )

    def _aim(self, *, escape: bool = True) -> str:
        """Click the writing surface the add-on reports. Never press Enter, Return, or a send key.

        "clicked" when a reported text field was clicked; "manual" when the add-on reports no field here (it is off,
        or the page shows none, as Google Docs' canvas), so nothing is pressed and the words go where the cursor
        is; "refused" when the window is not the site's, or the add-on reports a page at another host. The field
        nearest the site's usual spot (``field_point``, ``compose_point``) is chosen; the pointer goes there, the
        page is read again, and the press comes only while a field still covers the spot. Gmail compose does not
        get Escape. Escape closes that message.
        """
        if self.site is None or self.window_id is None:
            return "refused"
        gmail_message = self.site.key == "gmail" and self.composing
        if not gmail_message and not has_text_field(self.site.key):
            return "refused"
        if not self._still():
            return "refused"
        try:
            left, top, width, height = self.desktop.geometry(self.window_id)
        except Exception:
            return "refused"
        point = compose_point(width, height) if gmail_message else field_point(self.site.key, width, height)
        if point is None:
            return "refused"
        near = (left + point[0], top + point[1])
        page = self._page(self.window_id)
        if page is not None and site_at(page.url, self.site) is not self.site:
            return "refused"
        box = None if page is None else _field_box(page, near)
        if box is None:
            return "manual"
        if gmail_message:
            escape = False
        if escape and not self._safe_key("Escape"):
            return "refused"
        if not self._still():
            return "refused"
        spot = (box[0] + box[2] // 2, box[1] + box[3] // 2)
        self.phrases.acting()
        try:
            self.desktop.point(*spot)
            again = self._page(self.window_id)
            held = None if again is None or site_at(again.url, self.site) is not self.site else _field_box(again,
                                                                                                         spot)
            if held is None or not (held[0] <= spot[0] < held[0] + held[2] and held[1] <= spot[1] < held[1] + held[3]):
                return "refused"
            if not self._still():
                return "refused"
            self.desktop.click(*spot)
        except Exception:
            return "refused"
        return "clicked" if self._still() else "refused"

    def _safe_key(self, combo: str) -> bool:
        folded = combo.casefold()
        if "return" in folded or "enter" in folded:
            return False
        self.phrases.acting()
        try:
            self.desktop.key(combo)
        except Exception:
            return False
        return True

    def _still(self) -> bool:
        if self.window_id is None or self.site is None:
            return False
        self.phrases.acting()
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
