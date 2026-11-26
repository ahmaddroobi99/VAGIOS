"""Find a Firefox extension on addons.mozilla.org."""

from __future__ import annotations

from typing import Any

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass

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
# The most listings said in one answer (a tie offered as a choice, the others named by "which is the official one").
SAID_MOST = 5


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
    """Which listing is the official one for ``query`` (SPEC-2.2.2), from one search of the store: the one named
    exactly so (amo.choose's rule: its name or its slug), with its publisher, and why each other listing found is not it.
    Several named exactly so are said, not guessed. Nothing is opened; what is said is ``verdict``'s."""
    listings: list[Addon] = []
    for variant in _variants(query):
        for addon in search(variant):
            if all(addon.guid != item.guid or addon.page_url != item.page_url for item in listings):
                listings.append(addon)
    return verdict(query, listings)


def verdict(query: str, listings: list[Addon]) -> str:
    """The answer to "which add-on is the official one for ``query``" from the listings the store found."""
    wanted = " ".join(query.split())
    exact = [addon for addon in listings if any(_score(variant, addon) == 100 for variant in _variants(query))]
    if not listings:
        return f"The add-on store found nothing for {wanted}. I opened nothing."
    if not exact:
        closest = sorted(listings, key=lambda addon: -max(_score(variant, addon) for variant in _variants(query)))
        named = "; ".join(spoken(addon) for addon in closest[:3])
        return f"No listing in the add-on store is named exactly {wanted}. The closest: {named}. I opened nothing."
    if len(exact) > 1:
        named = "; ".join(spoken(addon, users=True) for addon in exact[:SAID_MOST])
        return (f"More than one listing is named exactly {wanted}: {named}. The store alone does not tell which one is "
                f"official. I opened nothing.")
    chosen = exact[0]
    if not chosen.publisher.strip():
        head = (f"The only listing named exactly {chosen.name} names no publisher, so I cannot say it is the official "
                "one.")
    else:
        users = f", with {chosen.users:,} users" if chosen.users > 0 else ""
        head = f"The official one is {spoken(chosen)}: the only listing named exactly {chosen.name}{users}."
    others = [addon for addon in listings if addon is not chosen]
    reasons = [f"{spoken(addon)} ({_why_not(chosen, addon)})" for addon in others[:3]]
    if len(others) > 3:
        reasons.append(f"{len(others) - 3} more whose names are different")
    rest = f" Not it: {'; '.join(reasons)}." if reasons else ""
    return f"{head}{rest} I opened nothing."


def spoken(addon: Addon, *, users: bool = False) -> str:
    """"<name> by <publisher>", as a listing is named aloud; with its users when asked and known."""
    who = addon.publisher.strip() or "a publisher it does not name"
    count = f", with {addon.users:,} users" if users and addon.users > 0 else ""
    return f"{addon.name} by {who}{count}"


def details(addon: Addon) -> str:
    """What the store says about ``addon`` (SPEC-1.5), said before its install is asked about: its rating, its users
    and its summary in quotes, the listing's own words; "" when the store gave none of them."""
    parts = []
    if addon.rating > 0:
        parts.append(f"rated {addon.rating:.1f} out of 5")
    if addon.users > 0:
        parts.append(f"{addon.users:,} users")
    line = f"{addon.name}: {', '.join(parts)}." if parts else ""
    if addon.summary:
        line = f'{line} Its listing says: "{addon.summary}"'.strip()
    return line


def _why_not(chosen: Addon, other: Addon) -> str:
    mine, theirs = normalize(chosen.name), normalize(other.name)
    if theirs.startswith(mine + " "):
        return "its name only starts the same"
    return "its name is different"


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
    if not name or not page:
        return None
    return Addon(
        name=str(name),
        slug=str(slug),
        guid=str(guid),
        page_url=str(page),
        download_url=str(download),
        publisher=_publisher(item),
        summary=_summary(item.get("summary")),
        rating=_rating(item.get("ratings")),
        users=_count(item.get("average_daily_users")),
    )


def _summary(value: Any) -> str:
    """The listing's summary (localized like its name) on one line, printable characters only, its double quotes made
    single, cut at a word to at most SUMMARY_MOST characters (with "…")."""
    if isinstance(value, dict):
        value = value.get("en-US") or next(iter(value.values()), "")
    if not isinstance(value, str):
        return ""
    text = " ".join("".join(ch if ch.isprintable() else " " for ch in value).split()).replace('"', "'")
    if len(text) <= SUMMARY_MOST:
        return text
    cut = text[:SUMMARY_MOST].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return cut + "…"


def _rating(value: Any) -> float:
    average = value.get("average") if isinstance(value, dict) else None
    if isinstance(average, bool) or not isinstance(average, (int, float)) or not 0 < average <= 5:
        return 0.0
    return float(average)


def _count(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return int(value)


def _publisher(item: dict[str, Any]) -> str:
    names: list[str] = []
    for author in item.get("authors") or []:
        if not isinstance(author, dict):
            continue
        author_name = author.get("name")
        if not isinstance(author_name, str):
            continue
        author_name = author_name.strip()
        if author_name and author_name not in names:
            names.append(author_name)
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    if len(names) > 2:
        return ", ".join(names[:-1]) + ", and " + names[-1]
    return ""
