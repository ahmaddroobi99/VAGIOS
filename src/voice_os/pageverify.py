"""Did a browser action reach the page it meant to? Several observations, compared; never one alone.

A click that returns is not a page that opened. After an action, what Firefox shows is observed (the title; and,
when they can be had, the exact address, the tab's recent places, which tab it is, whether it is still loading,
and the page's text) and compared with what was expected (the result's title, where its link leads or where its
address line said, the tab it was clicked in, words the page should hold). Each comparison is a signal that agrees,
disagrees, or cannot tell; the judgement is SUCCESS, FAILURE or UNCERTAIN, with its evidence. Disagreeing signals
never add up to a success: uncertainty is reported as uncertainty, and nothing is retried on a guess.

The method is a plain evidence-combination rule (strong signal: the address, which a disagreeing title keeps from
deciding alone; supporting: title, content; vetoes: a robot check, an error page, nothing changed, another tab in
front), in the spirit of GUI test oracles (Memon, Pollack and Soffa,
"Automated test oracles for GUIs", FSE 2000), which compare the expected and the actual state after each action:
here more than one property of that state is read, so that one misleading property cannot pass a wrong page.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from enum import Enum


class Verdict(Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class Expected:
    """What the action should have led to. ``address`` is the link's exact destination when ``exact`` (from the
    bridge add-on: scheme, host and path), otherwise the address line a results page showed ("site.org › docs").
    ``before_history`` is the tab's recent places as the add-on listed them just before the click; None when they
    were not read, and then no place in the tab's history can confirm a redirect."""

    title: str = ""
    address: str = ""
    exact: bool = False
    before_title: str = ""
    before_url: str = ""
    tab_id: int | None = None
    words: tuple[str, ...] = ()
    before_history: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Observed:
    """What Firefox showed after the action. ``url_source`` says where the address came from ("browser bridge",
    "address bar"); "" when it was not read."""

    title: str = ""
    url: str = ""
    history: tuple[str, ...] = ()
    tab_id: int | None = None
    loading: bool = False
    text: str = ""
    url_source: str = ""


@dataclass(frozen=True)
class Signal:
    name: str
    agrees: bool | None
    detail: str


@dataclass(frozen=True)
class Judgement:
    verdict: Verdict
    confidence: float
    signals: tuple[Signal, ...]
    reason: str

    def signal(self, name: str) -> Signal | None:
        return next((item for item in self.signals if item.name == name), None)

    def evidence(self) -> str:
        """The signals in a line, for the audit log."""
        marks = {True: "agrees", False: "disagrees", None: "cannot tell"}
        found = "; ".join(f"{item.name} {marks[item.agrees]} ({item.detail})" for item in self.signals)
        return f"{self.verdict.value} ({self.confidence:.2f}): {self.reason}" + (f" — {found}" if found else "")


_DOCUMENT = re.compile(r"\.(?:pdf|dvi|ps|djvu)\b|\bPDF\b", re.IGNORECASE)


def normalized(address: str) -> tuple[str, str] | None:
    """An address as host and path for comparison: no scheme, no "www.", no query or fragment, no trailing slash,
    case-folded host; None when it is not a web address. "https://www.Example.org/a/" → ("example.org", "/a")."""
    try:
        parts = urllib.parse.urlsplit(address.strip())
    except ValueError:
        return None
    if parts.scheme.casefold() not in {"http", "https"} or not parts.hostname:
        return None
    host = parts.hostname.casefold().removeprefix("www.")
    path = urllib.parse.unquote(parts.path).rstrip("/") or ""
    return host, path


def same_destination(expected: str, actual: str) -> bool:
    """Two exact addresses lead to the same page: the same host (ignoring "www." and http/https) and path."""
    want, got = normalized(expected), normalized(actual)
    return want is not None and want == got


def _shown(address: str) -> str:
    """The page's address as the evidence says it (the audit log keeps the evidence): through
    voice_os.pagecontrol.source_link, so no user name, password or private query or fragment value is written; an
    address it refuses (a file, a key in the address) by its scheme only. The whole address is compared, never kept."""
    from voice_os.pagecontrol import source_link

    link = source_link(address)
    if link:
        return link
    scheme = address.split(":", 1)[0].strip().casefold() if ":" in address else ""
    return f"an address withheld ({scheme})" if scheme.isalpha() and len(scheme) <= 10 else "an address withheld"


def since_click(before: tuple[str, ...] | None, after: tuple[str, ...]) -> tuple[str, ...]:
    """The places a tab reached after the click: ``after`` (the add-on's list of its recent places now) without the
    part it shares with ``before`` (the list just before the click); () when ``before`` is unknown. The add-on keeps
    a tab's last places for the tab's whole life, dropping the oldest, so ``after`` starts with an end of ``before``:
    the longest such overlap is taken, so a place counts as new only when it must."""
    if before is None:
        return ()
    for size in range(min(len(before), len(after)), 0, -1):
        if after[:size] == before[-size:]:
            return after[size:]
    return after


def _address_signal(expected: Expected, observed: Observed) -> Signal:
    from voice_os.pagecontrol import same_place

    if not expected.address:
        return Signal("address", None, "no expected address")
    if not observed.url:
        return Signal("address", None, "the address was not read")
    match = same_destination if expected.exact else same_place
    shown = _shown(observed.url)
    if match(expected.address, observed.url):
        return Signal("address", True, f"{shown} by {observed.url_source or 'unknown source'}")
    # A redirect: after the click the tab went through the expected place, and that chain of places ends here. A
    # visit before the click (the result opened earlier in this tab) is no redirect to the page shown now.
    chain = since_click(expected.before_history, observed.history)
    if (chain and same_destination(chain[-1], observed.url)
            and any(match(expected.address, place) for place in chain)):
        return Signal("address", True, f"redirected from {expected.address} to {shown}")
    return Signal("address", False, f"expected {expected.address}, Firefox shows {shown}")


def _title_signal(expected: Expected, observed: Observed) -> Signal:
    from voice_os.pagecontrol import opened_result

    if not expected.title or not observed.title:
        return Signal("title", None, "no title to compare")
    if opened_result(expected.title, observed.title):
        return Signal("title", True, observed.title)
    if _DOCUMENT.search(observed.title) or _DOCUMENT.search(observed.url):
        # A document names itself (its file name or metadata), seldom the result: its title cannot decide.
        return Signal("title", None, f"a document titled {observed.title}")
    return Signal("title", False, f"expected {expected.title}, the window says {observed.title}")


def _content_signal(expected: Expected, observed: Observed) -> Signal | None:
    if not expected.words:
        return None
    if not observed.text:
        return Signal("content", None, "the page text was not read")
    text = observed.text.casefold()
    found = [word for word in expected.words if word.casefold() in text]
    share = len(found) / len(expected.words)
    return Signal("content", share >= 0.5, f"{len(found)} of {len(expected.words)} expected words on the page")


def judge(expected: Expected, observed: Observed) -> Judgement:
    """The verdict on one browser action, with every signal that went into it."""
    from voice_os.pagecontrol import error_page, robot_check

    signals: list[Signal] = []
    if robot_check(observed.title, observed.text):
        return Judgement(Verdict.FAILURE, 0.95, (Signal("robot check", False, observed.title),),
                         "the page asks for a robot check")
    if error_page(observed.title) and not error_page(expected.title):
        # Firefox keeps the address it tried on its own error pages, and a site's "not found" page sits at the link's
        # own address: there the address cannot speak for the page; its title says it did not load. (A result about
        # such an error, "404 Not Found - HTTP | MDN", is judged as any page.)
        return Judgement(Verdict.FAILURE, 0.9, (Signal("error page", False, observed.title),),
                         "the page did not load")
    unchanged = (observed.title == expected.before_title and bool(expected.before_title)
                 and (not observed.url or not expected.before_url or observed.url == expected.before_url))
    if unchanged:
        return Judgement(Verdict.FAILURE, 0.9, (Signal("change", False, "the title and address stayed the same"),),
                         "nothing opened")
    address = _address_signal(expected, observed)
    title = _title_signal(expected, observed)
    signals += [address, title]
    content = _content_signal(expected, observed)
    if content is not None:
        signals.append(content)
    if expected.tab_id is not None and observed.tab_id is not None:
        signals.append(Signal("tab", expected.tab_id == observed.tab_id,
                              f"tab {observed.tab_id}" + ("" if expected.tab_id == observed.tab_id
                                                          else f", not tab {expected.tab_id}")))
    if observed.loading:
        signals.append(Signal("loading", None, "the page is still loading"))
    tab = next((item for item in signals if item.name == "tab"), None)
    vetoes = [item for item in signals if item.agrees is False and item.name in {"tab", "content"}]
    if address.agrees:
        if vetoes:
            return Judgement(Verdict.UNCERTAIN, 0.5, tuple(signals),
                             "the address is right, but " + "; ".join(item.detail for item in vetoes))
        if title.agrees is False:
            # Another page's title at the right address (an error page whose title is not known here, a page that
            # changed): the address does not outvote it. A document's own title cannot tell, and does not count.
            return Judgement(Verdict.UNCERTAIN, 0.5, tuple(signals),
                             "the address is right, but the title is another page's")
        confidence = (0.95 if expected.exact else 0.85) + (0.04 if title.agrees else 0.0)
        return Judgement(Verdict.SUCCESS, min(confidence, 0.99), tuple(signals), "the address is where the link led")
    if address.agrees is False:
        if title.agrees:
            return Judgement(Verdict.UNCERTAIN, 0.4, tuple(signals),
                             "the title matches, but the address is somewhere else")
        return Judgement(Verdict.FAILURE, 0.9, tuple(signals), "the page is somewhere else")
    # The address could not decide.
    if title.agrees and not vetoes and not (tab is not None and tab.agrees is False):
        return Judgement(Verdict.SUCCESS, 0.7, tuple(signals), "the title matches (the address was not read)")
    if title.agrees is False:
        return Judgement(Verdict.FAILURE, 0.8, tuple(signals), "the title is another page's")
    return Judgement(Verdict.UNCERTAIN, 0.3, tuple(signals), "neither the title nor the address confirms it")
