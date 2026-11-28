"""Find a Firefox extension on addons.mozilla.org."""

from __future__ import annotations

from typing import Any

import json
import re
import unicodedata
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from voice_os.text import normalize
from voice_os.authgate import require

_API = "https://addons.mozilla.org/api/v5/addons/search/"
_FIXES = (
    ("you block origin", "ublock origin"),
    ("u block origin", "ublock origin"),
    ("unblock origin", "ublock origin"),
    ("micro block", "ublock"),
    ("ad block", "adblock"),
    ("add block", "adblock"),
)


# The most of a listing's own summary said (SPEC-1.5): its first words, on one line.
SUMMARY_MOST = 160
# The most of a listing's name, and of one author's name, kept (SEC-5 of the security review of 2026-11-25): they are the
# store's free text and go into what is said, the tier-3 question, the step's arguments and the audit record. The
# publisher made of several authors is bounded as a whole.
NAME_MOST = 60
PUBLISHER_MOST = 120
# The most listings said in one answer (a tie offered as a choice, the listings tied in "which is the official one").
SAID_MOST = 5
# The other listings said by "which is the official one" (the rest are counted), and the closest when none matches.
OTHERS_MOST = 3
# The store's own marks that are said, each in the store's terms: the search result's ``promoted`` category "line" (its
# "By Firefox" badge) and "recommended" (its Recommended Extensions programme). No other category is a badge on a listing.
_MARKS = {"line": "lists as by Firefox", "recommended": "recommends"}
# The words the answers about listings put around a listing's name and publisher themselves ("…, with N users, which
# the store recommends", "the second is …"), and their separators. A listing's name or publisher (the store's free text)
# that holds one is not read out, so it cannot say the store's mark or a count of users for itself (S1 of the review of
# 2026-11-27), nor the words of the store's other mark ("lists as by Firefox") or of a count ("people"; R2 of the re-check
# of 2026-11-28), nor the template words of the answers and the question ("rated N out of 5", "named exactly", "no users
# the store counts", "Its listing says", "approve submit") or another count's ("installs", "millions"; N2 of round 3).
_OWN_WORDS = frozenset({"with", "which", "user", "users", "store", "recommend", "recommends", "recommended", "official",
                        "listing", "listings", "first", "second", "third", "fourth", "fifth", "lists", "listed",
                        "firefox", "mozilla", "people", "rated", "rating", "ratings", "named", "exactly", "counts",
                        "says", "approve", "submit", "installs", "installed", "downloads", "reviews", "million",
                        "millions", "thousand", "thousands"})
# The words of the store's "line" mark: no tell on a listing whose search result carries that mark, since the store
# says it for that listing itself (N1 of round 3).
_LINE_WORDS = frozenset({"firefox", "mozilla", "lists", "listed"})
_OWN_MARKS = (";", ":")
# "out of" (a rating's words), and a number of four or more digits with or without separators (a count): N2.
_OUT_OF = re.compile(r"\bout\s+of\b", re.IGNORECASE)
_FIGURE = re.compile(r"\d(?:[,.' ]?\d){3,}")
# A word after a comma, or after ".", "!" or "?" and a space, starts a clause or a sentence of the listing's own, which
# could read as the answer's (R2): such a name or author is not read out, unless the word is a company's suffix.
_CLAUSE = re.compile(r"(?:,\s*|[.!?]\s+)([A-Za-z]+)")
# In an author's name only (a listing's name keeps its "X - Y" titles), a bracket, a bar, a slash, a spaced dash or a
# period followed directly by a letter starts a clause too (N2).
_AUTHOR_CLAUSE = re.compile(r"[(\[|/]|\s[-\u2013\u2014]\s|\.[A-Za-z]")
_SUFFIXES = frozenset({"inc", "ltd", "llc", "gmbh", "co", "corp", "limited", "plc", "sa", "ag", "bv"})


@dataclass
class Addon:
    name: str
    slug: str
    guid: str
    page_url: str
    download_url: str
    publisher: str = ""
    # What the store says about the listing (SPEC-1.5), said before its install is asked about: its summary (the
    # listing's own words, kept to one line of at most SUMMARY_MOST characters), its average rating out of 5 and its
    # users (average_daily_users). Empty or 0 when the store gave none.
    summary: str = ""
    rating: float = 0.0
    users: int = 0
    # The store's own mark for the listing (a key of _MARKS), "" when its search result carries none. The one thing said
    # for the store about which listing to trust: a name, a publisher and a number of users are the listing's own.
    marked: str = ""
    # The authors' names the publisher was made of (each cleaned like it), read one by one when it is said (_plain's
    # clause rule); empty for a listing not read from the store. Not compared: two listings compare as before.
    authors: tuple[str, ...] = field(default=(), compare=False)
    # True for a listing read from the store's search (``_addon``): its users are then the store's own count, said after
    # it even when 0 ("no users the store counts"; N2 of round 3). A listing made by hand has no store count to say.
    from_store: bool = field(default=False, compare=False)


class AddonLookupError(RuntimeError):
    pass


class AddonTie(AddonLookupError):
    """More than one listing is named exactly as asked (SPEC-1.6): the person chooses one (voice_os.installcap)."""

    def __init__(self, message: str, listings: list[Addon]) -> None:
        super().__init__(message)
        self.listings = listings


def search(query: str, limit: int = 8) -> list[Addon]:
    require("network", "amo.search")
    params = urllib.parse.urlencode({
        "q": query,
        "type": "extension",
        "page_size": str(limit),
        "lang": "en-US",
    })
    request = urllib.request.Request(
        _API + "?" + params,
        headers={"User-Agent": "voice-os/1.0", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            payload = json.load(response)
    except (OSError, json.JSONDecodeError) as exc:
        raise AddonLookupError(f"Could not search the extension store ({exc}).") from exc
    addons = []
    for item in payload.get("results") or []:
        addon = _addon(item)
        if addon is not None:
            addons.append(addon)
    return addons


def choose(query: str) -> Addon:
    """Pick one listing. A prefix of a longer name is not a match."""
    variants = _variants(query)
    best: Addon | None = None
    best_score = -1
    leaders: list[Addon] = []
    for variant in variants:
        bonus = 5 if variant != variants[0] else 0
        for addon in search(variant):
            score = _score(variant, addon) + bonus
            # 100 is an exact name or slug. 70 is only a longer name that starts the same way.
            if score < 100 or not addon.guid:
                continue
            if score > best_score:
                best = addon
                best_score = score
                leaders = [addon]
            elif score == best_score and all(item.guid != addon.guid for item in leaders):
                leaders.append(addon)
    if best is None or best_score < 100:
        raise AddonLookupError(f"No extension matched {query}.")
    if len(leaders) > 1:
        names = " and ".join(item.name for item in leaders[:3])
        raise AddonTie(f"More than one extension matched {query}: {names}.", leaders[:SAID_MOST])
    return best


def official(query: str) -> str:
    """The answer to "which add-on is the official one for ``query``" (SPEC-2.2.2), from one search of the store: what
    the store says and no more (``verdict``). Nothing is opened."""
    listings: list[Addon] = []
    for variant in _variants(query):
        for addon in search(variant):
            if all(addon.guid != item.guid or addon.page_url != item.page_url for item in listings):
                listings.append(addon)
    return verdict(query, listings)


def verdict(query: str, listings: list[Addon]) -> str:
    """The answer to "which add-on is the official one for ``query``" from the listings the store found.

    A listing is never called official because of its name (SPEC §1: "never install from an untrusted source merely
    because the name matches"; SEC-1 of the security review of 2026-11-25): a look-alike can take the short name while
    the real add-on carries a longer one. The answer says which listing is named exactly so (amo.choose's rule: its name
    or its slug), its publisher and its users, and the other listings with theirs, those the store marks first, then the
    most used. Only the store's own mark (``Addon.marked``) is said for the store; with none, that the store does not
    tell which one is official. Several named exactly so are said in the store's order, not guessed."""
    wanted = " ".join(query.split())
    if not listings:
        return f"The add-on store found nothing for {wanted}. I opened nothing."
    variants = _variants(query)
    exact = [addon for addon in listings if any(_score(variant, addon) == 100 for variant in variants)]
    if not exact:
        closest = sorted(listings, key=lambda addon: -max(_score(variant, addon) for variant in variants))[:OTHERS_MOST]
        return _answer(f"No listing in the add-on store is named exactly {wanted}. The closest: {_listed(closest)}.",
                       closest)
    if len(exact) > 1:
        # The other listings are said here too (C3 of the review of 2026-11-27): two look-alikes that both take the
        # short name never hide the one most used.
        tied = exact[:SAID_MOST]
        rest, said = _others(listings, exact)
        return _answer(f"More than one listing is named exactly {wanted}: {_listed(tied, query)}.{rest}",
                       [*tied, *said])
    chosen = exact[0]
    rest, said = _others(listings, [chosen])
    if not _named(chosen):
        # A withheld name is not said in the "how" either: the person's words that matched it are (N1 of round 3).
        return _answer(f"The only listing {matched(query, chosen)} is one {_known(chosen, by_only=True)}.{rest}",
                       [chosen, *said])
    by_name = any(normalize(chosen.name) == variant for variant in variants)
    how = f"named exactly {chosen.name}" if by_name else f"whose store address is exactly {wanted}"
    return _answer(f"The only listing {how} is {_known(chosen)}.{rest}", [chosen, *said])


def matched(query: str, addon: Addon) -> str:
    """How ``addon`` matched ``query`` by amo.choose's rule, in the person's own words: "named exactly <words>" or
    "whose store address is exactly <words>"; "" when it matched neither. What a listing whose name is withheld is said
    as (N1 of the re-check of 2026-11-28): the person hears what an approve would install."""
    variants = _variants(query)
    for variant in variants:
        if normalize(addon.name) == variant:
            return f"named exactly {variant}"
    for variant in variants:
        if normalize(addon.slug) == variant:
            return f"whose store address is exactly {variant}"
    return ""


def _others(listings: list[Addon], named: list[Addon]) -> tuple[str, list[Addon]]:
    """" The other listings: …; N more." for the listings not in ``named``, those the store marks first, then the most
    used (at most OTHERS_MOST said, the rest counted), and the listings said; "" and none when there are none."""
    others = sorted((addon for addon in listings if all(addon is not item for item in named)),
                    key=lambda addon: (addon.marked not in _MARKS, -addon.users))
    said = others[:OTHERS_MOST]
    if not said:
        return "", []
    more = f"; {len(others) - len(said)} more" if len(others) > len(said) else ""
    return f" The other listings: {_listed(said)}{more}.", said


def _answer(body: str, said: list[Addon]) -> str:
    """``body`` closed: that the store does not tell which listing is official, unless a listing said carries the
    store's own mark (the store did say something, and it was said in the store's terms)."""
    told = any(addon.marked in _MARKS for addon in said)
    return f"{body}{'' if told else ' The store alone does not tell which one is official.'} I opened nothing."


def _known(addon: Addon, query: str = "", *, by_only: bool = False) -> str:
    """What the store says of a listing: "<name> by <publisher>" (``spoken``; only "by <publisher>" with ``by_only``),
    the store's count of its users, and the store's own mark."""
    mark = f", which the store {_MARKS[addon.marked]}" if addon.marked in _MARKS else ""
    said = _by(addon, users=True) if by_only else spoken(addon, users=True, query=query)
    return f"{said}{mark}"


def _listed(listings: list[Addon], query: str = "") -> str:
    return "; ".join(_known(addon, query) for addon in listings)


def spoken(addon: Addon, *, users: bool = False, query: str = "") -> str:
    """"<name> by <publisher>", as a listing is named aloud; with the store's count of its users when asked (_users).
    A name or publisher that holds the answers' own words or separators (_plain) is said not to be read out; with
    ``query``, a withheld name of a listing that matched it is said as it matched ("a listing named exactly open with";
    N1 of the re-check of 2026-11-28), so a question never names nothing."""
    if _named(addon):
        name = addon.name
    else:
        how = matched(query, addon) if query else ""
        name = f"a listing {how}" if how else "a listing whose name I will not read out"
    return f"{name} {_by(addon, users=users)}"


def _named(addon: Addon) -> bool:
    """The listing's name can be read out (_plain); the "line" mark's words are no tell on a listing the store marks so."""
    return _plain(addon.name, line=addon.marked == "line")


def _by(addon: Addon, *, users: bool = False) -> str:
    """"by <publisher>", the publisher withheld as ``spoken`` says, and with ``users`` the store's count (_users)."""
    who = addon.publisher.strip()
    if who:
        line = addon.marked == "line"
        authors = addon.authors or (who,)
        read = _plain(who, clauses=False, line=line) and all(_plain(author, line=line, author=True)
                                                             for author in authors)
        who = who if read else "a publisher whose name I will not read out"
    else:
        who = "a publisher it does not name"
    return f"by {who}{_users(addon) if users else ''}"


def _users(addon: Addon) -> str:
    """The store's own count after a listing (N2 of the re-check of 2026-11-28): ", with N users"; for a listing read
    from the store that it counts none, ", with no users the store counts", so a count or a rating forged in a name or
    a publisher is always followed by the store's figure; "" for a listing made by hand with none."""
    if addon.users > 0:
        return f", with {addon.users:,} users"
    return ", with no users the store counts" if addon.from_store else ""


def _plain(text: str, *, clauses: bool = True, line: bool = False, author: bool = False) -> bool:
    """``text`` (a listing's name, an author's or the publisher's) can be read out without sounding like the store's
    mark or a count of users: every letter is a to z once accents are dropped (a look-alike letter can spell the
    answers' words where the word check cannot see them; R2 of the re-check of 2026-11-28), it holds none of the words
    or separators the answers about listings use themselves (with ``line``, a listing the store marks "line", the words
    of that mark aside), no "out of" and no number of four or more digits (N2 of round 3), and (``clauses``) it adds no
    clause or sentence of its own after a comma or a period, a company's suffix aside, nor (``author``) after a
    bracket, a bar, a slash, a spaced dash or a period followed directly by a letter."""
    folded = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    if any(ch.isalpha() and not ch.isascii() for ch in folded):
        return False
    own = _OWN_WORDS - _LINE_WORDS if line else _OWN_WORDS
    if any(mark in folded for mark in _OWN_MARKS) or set(re.findall(r"[a-z]+", folded.lower())) & own:
        return False
    if _OUT_OF.search(folded) or _FIGURE.search(folded) or (author and _AUTHOR_CLAUSE.search(folded)):
        return False
    return not clauses or all(word.lower() in _SUFFIXES for word in _CLAUSE.findall(folded))


def details(addon: Addon) -> str:
    """What the store says about ``addon`` (SPEC-1.5), said before its install is asked about: its rating, its users
    and its summary in quotes, the listing's own words; "" when the store gave none of them."""
    parts = []
    if addon.rating > 0:
        parts.append(f"rated {addon.rating:.1f} out of 5")
    if addon.users > 0:
        parts.append(f"{addon.users:,} users")
    name = addon.name if _named(addon) else "This listing"
    line = f"{name}: {', '.join(parts)}." if parts else ""
    if addon.summary:
        line = f'{line} Its listing says: "{addon.summary}"'.strip()
    return line


def _variants(query: str) -> list[str]:
    base = normalize(query)
    found = [base]
    for source, target in _FIXES:
        if source in base:
            found.append(base.replace(source, target))
    # Keep order, drop duplicates.
    unique = []
    for item in found:
        if item and item not in unique:
            unique.append(item)
    return unique


def _score(query: str, addon: Addon) -> int:
    wanted = normalize(query)
    name = normalize(addon.name)
    slug = normalize(addon.slug)
    if name == wanted or slug == wanted:
        return 100
    if name.startswith(wanted + " ") or wanted.startswith(name + " "):
        return 70
    overlap = len(set(wanted.split()) & set(name.split()))
    return overlap * 15


def _addon(item: dict[str, Any]) -> Addon | None:
    name = item.get("name")
    if isinstance(name, dict):
        name = name.get("en-US") or next(iter(name.values()), "")
    slug = item.get("slug") or ""
    guid = item.get("guid") or ""
    page = item.get("url") or (f"https://addons.mozilla.org/en-US/firefox/addon/{slug}/" if slug else "")
    download = ((item.get("current_version") or {}).get("file") or {}).get("url") or ""
    name = _line(str(name), NAME_MOST) if name else ""
    if not name or not page:
        return None
    return Addon(
        name=name,
        slug=str(slug),
        guid=str(guid),
        page_url=str(page),
        download_url=str(download),
        publisher=_publisher(item),
        authors=tuple(_authors(item)),
        summary=_summary(item.get("summary")),
        rating=_rating(item.get("ratings")),
        users=_count(item.get("average_daily_users")),
        marked=_marked(item.get("promoted")),
        from_store=True,
    )


def _summary(value: Any) -> str:
    """The listing's summary (localized like its name) on one line, printable characters only, its double quotes made
    single, cut at a word to at most SUMMARY_MOST characters (with "…")."""
    if isinstance(value, dict):
        value = value.get("en-US") or next(iter(value.values()), "")
    if not isinstance(value, str):
        return ""
    text = _printable(value).replace('"', "'")
    if len(text) <= SUMMARY_MOST:
        return text
    cut = text[:SUMMARY_MOST].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return cut + "…"


def _printable(value: str) -> str:
    """``value`` on one line, printable characters only: a line break, a control character, a bidi override or a
    zero-width character becomes a space, and runs of spaces become one."""
    return " ".join("".join(ch if ch.isprintable() else " " for ch in value).split())


def _line(value: str, most: int) -> str:
    """A listing's name or a publisher as it is kept: ``_printable``, and at most ``most`` characters (then "…")."""
    text = _printable(value)
    return text if len(text) <= most else text[:most].rstrip() + "…"


def _rating(value: Any) -> float:
    average = value.get("average") if isinstance(value, dict) else None
    if isinstance(average, bool) or not isinstance(average, (int, float)) or not 0 < average <= 5:
        return 0.0
    return float(average)


def _count(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return int(value)


def _marked(value: Any) -> str:
    """The store's own mark for a listing, from its search result's ``promoted``: a key of _MARKS, else "".

    The add-ons server's API gives one object with ``category`` and ``apps``, or a list of them (unverified against the
    live store: no network in tests). Anything else, a category that is no badge, or a mark whose apps do not name
    firefox reads as no mark, which only brings back the sentence that the store does not tell."""
    found: set[str] = set()
    for entry in value if isinstance(value, list) else [value]:
        if not isinstance(entry, dict):
            continue
        category, apps = entry.get("category"), entry.get("apps")
        if not isinstance(category, str) or category not in _MARKS:
            continue
        if apps is None or (isinstance(apps, list) and "firefox" in apps):
            found.add(category)
    return next((category for category in _MARKS if category in found), "")


def _publisher(item: dict[str, Any]) -> str:
    names = _authors(item)
    if len(names) == 2:
        return _line(f"{names[0]} and {names[1]}", PUBLISHER_MOST)
    if len(names) > 2:
        return _line(", ".join(names[:-1]) + ", and " + names[-1], PUBLISHER_MOST)
    return names[0] if names else ""


def _authors(item: dict[str, Any]) -> list[str]:
    """The listing's authors' names, each cleaned (``_line``), without repeats, in the store's order."""
    names: list[str] = []
    for author in item.get("authors") or []:
        if not isinstance(author, dict):
            continue
        author_name = author.get("name")
        if not isinstance(author_name, str):
            continue
        author_name = _line(author_name, NAME_MOST)
        if author_name and author_name not in names:
            names.append(author_name)
    return names
