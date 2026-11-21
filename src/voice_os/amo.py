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


@dataclass
class Addon:
    name: str
    slug: str
    guid: str
    page_url: str
    download_url: str
    publisher: str = ""


class AddonLookupError(RuntimeError):
    pass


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
        raise AddonLookupError(f"More than one extension matched {query}: {names}.")
    return best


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
    )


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
