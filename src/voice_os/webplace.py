"""Any other place by name: "open lichess", "go to gimp", a site that did not exist when the catalog was made.

"open <name>", "go to <name>" and "navigate to <name>" reach open_web_place (voice_os.parse) only when the name
is not an allowlisted app (voice_os.apps) or a known site (voice_os.sites, voice_os.webcatalog), and only when it
is one to four plain words that make no sentence (place_command): "open your mind to new ideas" and "open the
door for me please" keep their old meaning. The name then means, in this order: a program that is never started
(refused with its reason, voice_os.appcatalog), a known site (when a plan names one), an installed app of that
name (voice_os.appcatalog), and last the site a web search finds. "open the <name>" and "open <name> app" look for
an installed app only (open_installed_app), never on the web.

The web search: a DuckDuckGo search for the name opens in Firefox, and the results are read from the page Firefox
shows (voice_os.pagecontrol: no request of Voice OS's own reaches DuckDuckGo). The result whose own address names
the place as the site's own name is clicked ("lichess" is named by "lichess.org", "chess com" by "chess.com");
advertisements never count. A title never chooses the site, and neither does a host that only contains the name
("lichess.org.example.net", "lichess.fandom.com", "lichessfree.com"): then the first three titles are said with
their hosts and nothing is opened ("Say open the first result to open one."), so the person decides
(s2-open-web-place-lookalike). The page that opens is checked by its address (pagecontrol.read_address: the bridge
add-on, else the address bar read back), never by its title, and the reply says the host. A robot check is never
answered (AGENTS.md). Page text is only compared and said, never followed.
"""

from __future__ import annotations

import re
import time
import urllib.parse
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from voice_os.appcatalog import OPEN_INSTALLED_APP, _home, choose, installed, launch, never_reason, verify_launch
from voice_os.apps import resolve_app
from voice_os.packs import Match, Pack, PackCapability
from voice_os.pagecontrol import (
    _URL_LINE,
    Result,
    _clean_title,
    _download_said,
    _focus,
    _lines,
    _settled,
    _short,
    _title,
    _wait_page,
    downloads_now,
    opened_result,
    page_name,
    pick_tier,
    read_address,
    saved_since,
    target_browser,
)
from voice_os.screen import Word
from voice_os.webcatalog import _active_title, _robot

# Words that make "open <words>" a sentence or a part of a window, not the name of a place: pronouns, articles,
# prepositions and joiners, helper verbs, polite words, question words, counting and order words, the parts of
# windows and pages other commands name ("go to tab three", "go to line forty two" belong to key commands, "go to
# the comments" and "go to the left pane" are places on the page or in the window), the places in code an editor
# goes to ("go to definition", "go to references"), and everyday places one goes to ("go to sleep").
_SENTENCE = frozenset("""
i me my mine myself you your yours yourself he him his she her hers it its itself we us our ours they them their
theirs this that these those here there something anything everything nothing someone anyone everyone somebody
anybody one ones a an the to for of in on at by with without from into onto up down out off over under about
around through after before between and or but nor then so if as than because while until is are was were be been
being am do does did doing done can could will would should shall may might must have has had having not no never
get got make let please now again just also too very really maybe quickly already still back away what which who
whom whose where when why how all every each some any more most other another next previous last first second
third fourth fifth sixth seventh eighth ninth tenth window windows tab tabs file files folder folders page pages
link links result results video videos menu menus button buttons box field fields line lines column row cell sheet
slide section chapter step part item top bottom end start beginning left right middle pane panes comment comments
description recent screen desktop workspace home downloads
documents pictures music readme read explorer sidebar panel palette command commands extensions problems output
console source control debug outline timeline editor editors keyboard shortcuts history bookmarks inbox
notifications bar definition definitions declaration declarations implementation implementations reference references
symbol symbols bracket brackets sleep bed work school lunch dinner breakfast class church hell jail war town
zero two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen
eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand
""".split())
_PLAIN = re.compile(r"[a-z0-9]+")
# Words after "dot" that end a file's name, not a site's address: "open parse dot py" names a file (voice_os.parse
# opens one with "open the file parse dot py"), never a web search for "parse py". Endings that are also used as web
# addresses ("docs dot rs", "bun dot sh") are not among them.
_FILE_ENDINGS = frozenset("""
py pyc ipynb js jsx ts tsx json txt md html htm css scss csv tsv pdf doc docx odt xls xlsx ods ppt pptx odp yaml yml
toml ini cfg conf log xml png jpg jpeg gif svg webp mp3 mp4 wav zip tar gz deb exe
""".split())


# Parts of a browser or an editor that no key command names (voice_os.keyactions has its own, keyactions.PARTS):
# Firefox's developer tools and reader view, VS Code's minimap, breadcrumbs, replace box, zen mode and markdown
# preview, and the bare "search" and "find" (the search view or the find bar, nothing to look for on the web).
_PARTS = frozenset({"developer tools", "web developer tools", "dev tools", "devtools", "inspector", "reader view",
                    "minimap", "mini map", "breadcrumbs", "replace", "search", "find", "zen mode", "markdown preview",
                    "preview"})


def _window_part(name: str) -> bool:
    """A part of a window: a web search for "quick open" or "new terminal" would open some page about it."""
    from voice_os.keyactions import PARTS

    return name in _PARTS or (name in PARTS and resolve_app(name) is None)


def _place_like(words: list[str]) -> bool:
    if not 1 <= len(words) <= 4 or not all(_PLAIN.fullmatch(word) for word in words):
        return False
    if any(word in _SENTENCE or word.isdigit() for word in words):
        return False
    return len("".join(words)) >= 2 and not _window_part(" ".join(words))


def place_command(rest: str) -> Match:
    """What "open <rest>" means when <rest> names no allowlisted app and no known site (voice_os.parse).

    (open_web_place, {"name"}) for one to four plain words; (open_installed_app, {"name"}) when "the" comes first
    or "app" last, which never searches the web; a refusal for a program that is never started; None when the
    words make a sentence, so the older meaning stands. "website" or "site" at the end asks for the web.
    """
    words = rest.split()
    article = bool(words) and words[0] in {"the", "a", "an"}
    if article:
        words = words[1:]
    web = app = False
    if words[-2:] == ["web", "site"]:
        words, web = words[:-2], True
    elif words[-1:] in (["website"], ["site"]):
        words, web = words[:-1], True
    elif words[-1:] in (["app"], ["application"], ["program"]):
        words, app = words[:-1], True
    if any(word == "dot" and after in _FILE_ENDINGS for word, after in zip(words, words[1:], strict=False)):
        return None
    # "lichess dot org": the address's words are the name's words.
    words = [word for word in words if word != "dot"]
    if not _place_like(words):
        return None
    name = " ".join(words)
    reason = never_reason(name)
    if reason:
        return reason
    if app or (article and not web):
        return OPEN_INSTALLED_APP, {"name": name}
    return OPEN_WEB_PLACE, {"name": name}


@dataclass(frozen=True)
class Listed(Result):
    """A web result with the address line above its title, as OCR read it."""

    address: str = ""


def listed_results(words: Sequence[Word]) -> list[Result]:
    """Web results with their address lines, in order: the layout of pagecontrol.find_web_results (an address
    line, its title line just below it), keeping the address so a result can be chosen by its site."""
    lines = _lines(words)
    results: list[Result] = []
    for line in lines:
        if not _URL_LINE.search(line.text):
            continue
        below = [other for other in lines
                 if other is not line and 0 <= other.top - line.bottom <= 45 and abs(other.left - line.left) <= 70
                 and not _URL_LINE.search(other.text) and len(other.text.split()) >= 2]
        if not below:
            continue
        title_line = min(below, key=lambda other: other.top)
        title = _clean_title(title_line.text.rstrip(".…"))
        if title and all(title != result.title for result in results):
            results.append(Listed(title, title_line.words[len(title_line.words) // 2], line.text))
    return results


def _host(address: str) -> str:
    """The host of an address or of a results page's address line ("https://lichess.org › training"): what
    urlsplit takes as the host, so a user part ("lichess.org@evil.example") is never read as the site."""
    found = re.search(r"https?://\S+", address.casefold())
    if not found:
        return ""
    try:
        host = urllib.parse.urlsplit(found.group(0)).hostname or ""
    except ValueError:
        return ""
    return host if re.fullmatch(r"[a-z0-9.-]+", host) else ""


def _known_hosts(name: str) -> frozenset[str]:
    """The hosts of known sites (voice_os.sites, voice_os.webcatalog) whose own name is ``name`` run together: when
    there are any, only they are that place's own site ("grok" is grok.com, not grok.xyz)."""
    from voice_os.sites import SITES

    joined = "".join(re.findall(r"[a-z0-9]+", name.casefold()))
    found = set()
    for site in SITES.values():
        host = (urllib.parse.urlsplit(site.url).hostname or "").casefold()
        labels = [label.replace("-", "") for label in host.split(".") if label]
        if labels and labels[_own(labels)] == joined:
            found.add(host.removeprefix("www."))
    return frozenset(found)


# Second parts of a country's two-part endings ("bbc.co.uk", "abc.net.au"): the site's own name is left of them.
_SECOND_LEVEL = frozenset({"co", "com", "org", "net", "ac", "gov", "edu", "or", "ne", "go"})


def _own(labels: list[str]) -> int:
    """The index of the site's own name among the host's parts: the one before its ending ("lichess" in
    lichess.org, "fandom" in lichess.fandom.com, "bbc" in www.bbc.co.uk)."""
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return len(labels) - 3
    return max(len(labels) - 2, 0)


def site_rank(name: str, address: str) -> int | None:
    """How well a result's address names the place: 0 when it is the site's own name ("lichess.org",
    "stackoverflow.com", "chess.com" for "chess com"), 1 when the site's own name starts with it ("wolframalpha.com"
    for "wolfram"), 2 when only another part of the host is the name, a page on another site ("lichess.fandom.com",
    or a lookalike "lichess.org.example.net"), None otherwise ("lichess.org" does not name "chess")."""
    wanted = re.findall(r"[a-z0-9]+", name.casefold())
    labels = [label.replace("-", "") for label in _host(address).split(".") if label]
    joined = "".join(wanted)
    if not wanted or not labels:
        return None
    own = _own(labels)
    if joined == labels[own] or (len(wanted) >= len(labels) - own and labels[-len(wanted):] == wanted):
        return 0
    if len(joined) >= 4 and labels[own].startswith(joined):
        return 1
    if joined in labels or all(word in labels for word in wanted):
        return 2
    return None


# DuckDuckGo marks an advertisement next to its address. An ad is never the place: its link goes through the ad
# network to whoever paid, whatever its title says. (How OCR reads the mark is not checked live yet.)
_AD = re.compile(r"(?:^|\s)(?:Ad|Ads|Sponsored)(?:\s|$)")


def _choose_result(name: str, found: list[Result]) -> Result | None:
    """The first result whose address is the place's own site (site_rank 0); advertisements are skipped. A host
    that only contains the name, or a title that names it, is never enough: both are the page's to choose."""
    listed = [result for result in found if isinstance(result, Listed) and not _AD.search(result.address)]
    known = _known_hosts(name)

    def own(result: Listed) -> bool:
        host = _host(result.address).removeprefix("www.")
        return not known or any(host == item or host.endswith("." + item) for item in known)

    return next((result for result in listed if site_rank(name, result.address) == 0 and own(result)), None)


def _at(result: Result) -> str:
    host = _host(result.address) if isinstance(result, Listed) else ""
    return f", at {host}" if host else ""


# Screens scrolled down when no result on the first one names the place.
MORE_SCREENS = 1


def _find_on_web(name: str, ctx: Any) -> str:
    from voice_os.sites import open_https
    from voice_os.sites import search_target as web_search

    if len(name.replace(" ", "")) < 3:
        return f"Say more of the name than {name}."
    target = web_search(name)
    if target is None:
        return f"I cannot search the web for {name}."
    if ctx.screen is None:
        return f"I cannot read the screen here, so I did not search the web for {name}."
    url, label, token = target
    said = open_https(url, label, token, ctx.desktop, ctx.cancel, dry_run=ctx.dry_run, spawn=ctx.spawn, reuse=False,
                      proc=getattr(ctx, "proc", None))
    if said == f"{label} would be opened.":
        return f"I would search the web for {name} and open the result that names it."
    if said != f"{label} is open.":
        if _robot(_active_title(ctx)):
            return "DuckDuckGo shows a robot check, which I do not answer. Nothing was opened."
        return said
    # "open the second result" now reads this search (voice_os.pagecontrol), as after "search the web for".
    ctx.notes["last_search"] = ("web", name)
    desktop = ctx.desktop
    wid = target_browser(desktop)
    if wid is None or not _focus(desktop, wid):
        return "Firefox did not take focus."
    before = _title(desktop, wid) or ""
    found = _settled(ctx.screen, wid, listed_results, ctx.cancel)
    chosen = _choose_result(name, found)
    scrolled = 0
    for _ in range(MORE_SCREENS):
        if chosen is not None:
            break
        ctx.cancel.check()
        desktop.scroll(wid, 10, down=True)
        scrolled += 10
        time.sleep(0.4)
        latest = _settled(ctx.screen, wid, listed_results, ctx.cancel)
        chosen = _choose_result(name, latest)
        known = {result.title for result in found}
        found += [result for result in latest if result.title not in known]
    if chosen is None:
        if scrolled:
            desktop.scroll(wid, scrolled, down=False)
        if not found:
            return f"I searched the web for {name}, but I cannot read any results. Say list the results."
        listed = " ".join(f"{number}: {_short(result.title)}{_at(result)}." for number, result in
                          enumerate(found[:3], start=1))
        return (f"No result is the site of {name} itself. The first results are: {listed} Say open the first "
                "result to open one.")
    if pick_tier({"destination": chosen.address}) >= 3:
        # An installer or archive is approve-submit (pagecontrol.pick_tier), never a tier-1 "open <name>".
        return f"{_short(chosen.title)} downloads a file, so I did not click it."
    active = desktop.active_window()
    if active is None or active.id != wid:
        return "Firefox lost focus, so I did not click."
    ctx.cancel.check()
    ctx.notes["pick"] = chosen.title
    held = downloads_now(ctx)
    desktop.click_word(wid, chosen.target)
    title = _wait_page(desktop, wid, before, chosen.title, ctx.cancel, opened_result)
    if not title:
        saved = saved_since(ctx, held)
        if saved:
            ctx.notes["pick_download"] = saved
            return _download_said(chosen.title, saved)
        return f"{_short(chosen.title)} did not open."
    if _robot(title):
        # Back to the results from here, so "open the second result" can try another (voice_os.pagecontrol).
        ctx.notes["web_pick"] = (wid, page_name(title), scrolled)
        return f"{_short(chosen.title)} asks for a robot check, which I do not answer."
    ctx.notes["web_pick"] = (wid, chosen.title, scrolled)
    shown = _short(page_name(title))
    # The title is the page's own; only the address says which site opened.
    address, _why = read_address(ctx, wid)
    host = _host(address)
    if not host:
        return f"Opened {shown}, but I could not check its address."
    if site_rank(name, address) != 0:
        return f"Opened {shown}, but it is at {host}, which is not the site of {name}."
    ctx.notes["web_place"] = ("web", name, host)
    return f"Opened {shown} at {host}."


def run_open_web_place(arguments: dict[str, str], ctx: Any) -> str:
    """A never-started program is refused; a known site opens; else an installed app of that name; else the site a
    web search finds (module docstring)."""
    from voice_os.sites import open_https, resolve_site

    name = arguments["name"]
    ctx.notes.pop("web_place", None)
    reason = never_reason(name)
    if reason:
        return reason
    site = resolve_site(name)
    if site is not None:
        ctx.notes["web_place"] = ("site", site.key)
        return open_https(site.url, site.label, site.title_token, ctx.desktop, ctx.cancel, dry_run=ctx.dry_run,
                          spawn=ctx.spawn, proc=getattr(ctx, "proc", None))
    choice = choose(name, installed(ctx), _home(ctx))
    if choice.entry is not None:
        ctx.notes["web_place"] = ("app", choice.entry.desktop_id)
        return launch(choice.entry, ctx)
    if choice.said:
        return choice.said
    return _find_on_web(name, ctx)


def verify_open_web_place(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """What run did, checked on the window in front: the app's window, the site's title, or a page named so."""
    from voice_os.sites import SITES

    noted = ctx.notes.get("web_place")
    if not isinstance(noted, tuple):
        return False, said
    if noted[0] == "app":
        return verify_launch(arguments, ctx, said)
    title = _active_title(ctx)
    if noted[0] == "site":
        site = SITES[noted[1]]
        if said != f"{site.label} is open.":
            return False, said
        return site.title_token.casefold() in title.casefold() and not _robot(title), title
    active = ctx.desktop.active_window()
    firefox = active is not None and active.id in list(ctx.desktop.windows_by_class("firefox"))
    if not said.startswith("Opened ") or not firefox or len(noted) != 3:
        return False, said
    # The host run read from the address after the page opened; the title is never the proof.
    host = str(noted[2])
    return noted[1] == arguments["name"] and site_rank(arguments["name"], f"https://{host}") == 0, host


_NAME = re.compile(r"[a-z0-9]+(?: [a-z0-9]+){0,3}")


def _name_ok(arguments: dict[str, str]) -> bool:
    """One to four plain spoken words, as place_command gives them: never an address, a path or an option."""
    return set(arguments) == {"name"} and _NAME.fullmatch(arguments.get("name", "")) is not None


def match(_phrase: str) -> Match:
    # Reached from voice_os.parse._open_command's last step through place_command, never by a phrase of its own:
    # every older "open" phrase is tried first and keeps its meaning.
    return None


OPEN_WEB_PLACE = "open_web_place"
PACK = Pack(
    name="places by name",
    capabilities=(
        PackCapability(
            name=OPEN_WEB_PLACE,
            tier=1,
            arguments=frozenset({"name"}),
            run=run_open_web_place,
            verify=verify_open_web_place,
            valid=_name_ok,
            goal=lambda arguments: f"Open {arguments.get('name', '')}: the installed app of that name, or the "
                       "website a web search finds for it.",
            timeout_s=75.0,
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="site",
            expects="A Firefox tab with {name} is in front.",
            retry_limit=0,
            effects=frozenset({"clipboard", "keys", "network", "pointer", "spawn"}),
            category="browser-navigation", rollback="page_control", reversible="partial",
        ),
    ),
    match=match,
    commands="open <any other app or website by name> (an installed app first, else the site a web search finds)",
)
