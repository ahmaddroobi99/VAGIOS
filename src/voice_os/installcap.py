"""Install one named extension after a spoken approve. This module may use the network.

The browser planner resolves the listing before any browser opens, and also answers (batch addon-store-choices,
2026-11-22):

- A tie (SPEC-1.6): listings named exactly as asked are offered as a choice, each with its publisher. The next words
  pick one by its place ("the second one", as voice_os.choose reads options), its name, or "by <publisher>", and the
  pick is planned as any install is: install_extension, tier 3, "approve submit". Only the next words the planner is
  given answer it, within CHOICE_SECONDS; the listings the lookup found are used, nothing is looked up again. A
  publisher's name alone picks nothing, and a decline ("no thanks", "never mind") drops the offer: a publisher's name is
  the store's free text, so a look-alike could be named with words people say next (SEC-2, security review 2026-11-25).
- "Which add-on is the official one for <name>" (SPEC-2.2.2): amo.official through the lookup an install makes (the
  runtime's gateway decision, tier 1, the network only). Nothing opens and nothing is kept for an install.

The install question says what the store says about the listing first (SPEC-1.5, preview_install).
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import uuid
from pathlib import Path

from voice_os.amo import SAID_MOST, Addon, AddonLookupError, AddonTie, choose, details, spoken
from voice_os.amo import official as store_official
from voice_os.authgate import stops
from voice_os.cancel import Cancelled
from voice_os.choose import ordinal
from voice_os.extension import (
    ActionError,
    ExtensionInstaller,
    _extension_active,
    allowed_page,
    profile_refusal,
    safe_profile,
)
from voice_os.parse import parse
from voice_os.registry import CAPABILITIES, Capability
from voice_os.runtime import plan
from voice_os.screen import Screen
from voice_os.task import Step, Task
from voice_os.text import normalize

_ARGUMENTS = frozenset({"query", "name", "slug", "guid", "publisher", "profile"})
# How long listings offered as a choice wait for the words that pick one.
CHOICE_SECONDS = 120.0
_PLACES = ("first", "second", "third", "fourth", "fifth")
_COUNTS = {2: "two", 3: "three", 4: "four", 5: "five"}
# "which add-on is the official one for <name>", "which <name> extension is the official one", "what is the official
# <name> add-on" (the words as normalize leaves them: "add-on" is "add on"). Each names an add-on or an extension, so
# "what is the official website of …" stays another question.
_KIND = r"(?:add on|addon|extension)s?"
_OFFICIAL = (
    re.compile(rf"^(?:which|what) (?:{_KIND}|listing) is (?:the )?official(?: one)?(?: for| of)? (?P<name>.+)$"),
    re.compile(rf"^(?:which|what) (?P<name>.+?) {_KIND} is (?:the )?official(?: one)?$"),
    re.compile(rf"^(?:which|what) is the official (?P<name>.+?) {_KIND}$"),
)
_NAME = re.compile(r"^[a-z0-9][a-z0-9 .+'-]{0,59}$")
_BY = re.compile(r"^(?:the one |the extension |the add on )?(?:by|from) (?P<who>.+)$")
# Words that decline a choice offered: the offer is dropped and DECLINED is said. They are read before the listings are,
# so a listing or a publisher named with one of them is not picked by saying it (SEC-2). In the window "cancel" is
# Stop's word and never reaches the planner.
_DECLINES = frozenset({
    "no", "nope", "no thanks", "no thank you", "never mind", "nevermind", "neither", "neither one", "neither of them",
    "none", "none of them", "nothing", "not now", "forget it", "cancel",
})
DECLINED = "I installed nothing."


@dataclass
class _Offer:
    """Listings tied for the words ``query``, offered as a choice until ``until`` (the planner's clock) or the next
    Stop: ``stops`` is authgate.stops() when it was made (R12: Stop never reaches the planner, which keeps the offer)."""

    listings: list[Addon]
    query: str
    open_after: str
    until: float
    stops: int


class _Answer(str):
    """The official listing's answer, as against what the runtime says instead of a lookup it did not let run."""


def browser_capabilities() -> dict[str, Capability]:
    return {**CAPABILITIES, "install_extension": INSTALL_EXTENSION}


def browser_planner(profile: str | None = None, chooser: Any = None, here: Callable[[], str] | None = None,
                    clock: Callable[[], float] = time.monotonic) -> "_Planner":
    """Resolve the listing first. The browser stays closed until approve.

    ``here`` names the approved project in view, for file requests that name none. ``clock`` times a choice offered.
    """
    pick = chooser or choose
    stash: dict[str, Any] = {}

    def lookup(query: str, find: Callable[[str], Any]) -> Any:
        # E1 (BC-8): the lookup leaves the machine, so it is the gateway's decision first, through the runtime that
        # plans with this planner (Runtime._addon_lookup); a planner no runtime holds looks up as before.
        return holder.lookup(query, find) if holder.lookup is not None else find(query)

    def ready(addon: Addon, safe: str, query: str, open_after: str) -> Task | str:
        """The install of ``addon`` as a step to ask about, or why it will not be: the same checks for a listing
        resolved at once and for one picked from a choice."""
        if not (addon.publisher or "").strip():
            return f"I will not install {addon.name} without a publisher."
        if not (addon.guid or "").strip():
            return f"I will not install {addon.name} without an id."
        if not allowed_page(addon.page_url):
            return "I will not open that page."
        if _extension_active(Path(safe), addon.guid):
            return f"{addon.name} is already installed."
        stash["addon"] = addon
        return install_task(addon, safe, query, open_after)

    def answered(words: str, offer: _Offer) -> Task | str | None:
        """The pick from ``offer`` the words name, planned; what to ask again; that nothing was installed when they
        decline (the offer is dropped); or None when they choose nothing."""
        if " ".join(re.sub(r"[^a-z]+", " ", words).split()) in _DECLINES:  # typed with a comma too: "no, thanks"
            return DECLINED
        chosen = _chosen(words, offer)
        if isinstance(chosen, str):
            stash["choice"] = offer  # asked again: the same choice waits for the next words
            return chosen
        if chosen is None:
            return None
        safe = safe_profile(profile)
        if safe is None:
            return profile_refusal(profile)
        return ready(chosen, safe, offer.query, offer.open_after)

    def official(name: str) -> str:
        try:
            found = lookup(name, lambda query: _Answer(store_official(query)))
        except AddonLookupError as exc:
            return str(exc)
        if isinstance(found, _Answer):
            return str(found)
        # What the runtime said instead of looking up (Runtime._addon_lookup), in words for this question.
        refused = str(found)
        if refused.startswith("Read only mode will not install "):
            return f"Read only mode will not look up {name} in the add-on store."
        if refused.startswith("I would look up "):
            return f"I would look up {name} in the add-on store and say which listing is the official one."
        return refused

    def planner(text: str) -> Task | str | None:
        words = normalize(text).strip(" ?.!")
        offer = stash.pop("choice", None)
        if isinstance(offer, _Offer) and clock() <= offer.until and offer.stops == stops():
            picked = answered(words, offer)
            if picked is not None:
                return picked
        asked = _official_name(words)
        if asked:
            return official(asked)
        base = plan(text, here=here)
        if base is not None:
            return base
        command = parse(normalize(text).strip(" ?.!"))
        if command.name != "download_extension":
            return None
        if not (command.query or "").strip():
            return "Say which add-on to download. I cannot install a desktop program."
        safe = safe_profile(profile)
        if safe is None:
            return profile_refusal(profile)
        open_after = "github" if command.extra.get("open_git") == "github" else ""
        try:
            addon = lookup(command.query, pick)
        except AddonTie as tie:
            listings = tie.listings[:SAID_MOST]
            stash["choice"] = _Offer(listings, command.query.strip(), open_after, clock() + CHOICE_SECONDS, stops())
            offered = "; ".join(f"the {_PLACES[index]} is {spoken(item, users=True, query=command.query)}"
                                for index, item in enumerate(listings))
            return (f"More than one extension matched {command.query.strip()}: {offered}. Which one do you mean? "
                    f"{_say_choice(len(listings))}")
        except AddonLookupError as exc:
            return str(exc)
        if isinstance(addon, str):
            return addon  # the gateway did not let it look (read-only, a dry run's preview, no record)
        if not isinstance(addon, Addon):
            return "No extension matched that name."
        return ready(addon, safe, command.query, open_after)

    # Read back by the window and the command line: which add-on the planner resolved.
    holder = _Planner(planner, stash)
    return holder


def _official_name(words: str) -> str:
    """The add-on name in "which add-on is the official one for <name>" and its other forms, else ""."""
    for pattern in _OFFICIAL:
        found = pattern.match(words)
        if found:
            name = re.sub(rf" {_KIND}$", "", found.group("name")).strip()
            return name if _NAME.match(name) else ""
    return ""


def _say_choice(count: int) -> str:
    places = [f"the {place} one" for place in _PLACES[:count]]
    listed = places[0] if len(places) == 1 else ", ".join(places[:-1]) + " or " + places[-1]
    return f"Say {listed}, or say by and the publisher's name."


def _chosen(words: str, offer: _Offer) -> Addon | str | None:
    """The listing of ``offer`` the words pick: by place (voice_os.choose.ordinal), by name, by publisher said with
    "by" or "from" ("the one by raymond hill") or by both; what to ask again when they name a place not offered or more
    than one listing; None when they are not an answer at all. A publisher's name alone is not an answer (SEC-2)."""
    count = len(offer.listings)
    place = ordinal(words)
    if place is not None:
        if 1 <= place <= count:
            return offer.listings[place - 1]
        return f"I offered {_COUNTS.get(count, str(count))}. {_say_choice(count)}"
    by = _BY.match(words)
    who = by.group("who") if by else ""
    full = [item for item in offer.listings if normalize(f"{item.name} by {item.publisher}") == words]
    named = [item for item in offer.listings if normalize(item.name) == words]
    published = [item for item in offer.listings if who and item.publisher.strip() and normalize(item.publisher) == who]
    found = full or named or published
    if words == normalize(offer.query) or len(found) > 1:
        both = "Both" if count == 2 else f"All {_COUNTS.get(count, str(count))}"
        return f"{both} match {words}. {_say_choice(count)}"
    return found[0] if found else None


class _Planner:
    """The browser planner and the add-on it last resolved (``stash``)."""

    def __init__(self, plan_text: Callable[[str], Task | str | None], stash: dict[str, Any]) -> None:
        self._plan = plan_text
        self.stash = stash
        # The add-on store lookup through the gateway (GATE-2's E1), set by the runtime that plans with it: (the words,
        # the lookup) -> the add-on, or what to say instead.
        self.lookup: Callable[[str, Callable[[str], Any]], Any] | None = None

    def __call__(self, text: str) -> Task | str | None:
        return self._plan(text)


def install_task(addon: Addon, profile: str, query: str, open_after: str = "") -> Task:
    arguments = {
        "query": query.strip() or addon.name,
        "name": addon.name,
        "slug": addon.slug.strip() or "extension",
        "guid": addon.guid,
        "publisher": addon.publisher,
        "profile": profile,
    }
    # The question asked before the install names the listing as the answers and a tie's offer do (amo.spoken): a name
    # or publisher that would say the store's mark or a count of users is withheld at the moment of consent too (R1 of
    # the re-check of 2026-11-28). The arguments keep them as the store gave them, for the install's binding checks. A
    # withheld name is said as the person's words matched it, and the store's own count follows the listing, also when it
    # counts none, so a figure forged in a name or a publisher is never the last one heard before consent (N1, N2 of
    # round 3).
    goal = f"install {spoken(addon, users=True, query=query)}"
    steps = [
        Step(
            id="install_extension-1",
            capability="install_extension",
            arguments=arguments,
            expects="The extension is enabled in the throwaway profile.",
            timeout_s=INSTALL_EXTENSION.timeout_s,
            retry_limit=INSTALL_EXTENSION.retry_limit,
            idempotent=False,
            recovery="Stop and say what failed. Do not remove an extension that is already installed.",
            on_cancel="Kill the throwaway Firefox process group and do not click another window.",
        )
    ]
    if open_after == "github":
        opened = CAPABILITIES["open_site"]
        goal = f"{goal}. This can take a minute or two, then open GitHub"
        steps.append(
            Step(
                id="open_site-2",
                capability="open_site",
                arguments={"site": "github"},
                expects="GitHub is the active page.",
                timeout_s=opened.timeout_s,
                retry_limit=opened.retry_limit,
                idempotent=opened.idempotent,
                recovery="Stop and say what failed.",
                on_cancel="Do not open another page.",
            )
        )
    return Task(
        id=uuid.uuid4().hex[:12],
        goal=goal,
        risk=INSTALL_EXTENSION.tier,
        steps=steps,
    )


def run_install(arguments: dict[str, str], ctx: Any) -> str:
    try:
        return _install(arguments, ctx)
    except Cancelled:
        raise
    except Exception as exc:
        text = str(exc).strip()
        return text or "That did not finish."


def preview_install(arguments: dict[str, str], ctx: Any) -> tuple[str, bool]:
    """Said before "Say approve submit to install …" (SPEC-1.5): what the store says about the listing resolved for
    this step (amo.details: its rating, users and summary); nothing for a listing the store said none of, or one that
    is no longer the listing resolved (its install refuses then, _install)."""
    stash = getattr(ctx, "addon_stash", None) or {}
    addon = stash.get("addon")
    if not isinstance(addon, Addon) or (addon.guid, addon.name, addon.publisher) != (
            arguments.get("guid"), arguments.get("name"), arguments.get("publisher")):
        return "", True
    return details(addon), True


def verify_install(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    name = str(arguments.get("name") or "")
    guid = str(arguments.get("guid") or "")
    profile = Path(str(arguments.get("profile") or ""))
    if said == f"{name} is already installed.":
        if guid and _extension_active(profile, guid):
            return True, "already installed"
        return False, "not in extensions.json"
    if said != f"{name} is installed.":
        return False, said or "not installed"
    if guid and _extension_active(profile, guid):
        return True, f"extensions.json {guid}"
    installer = getattr(ctx, "installer", None)
    if installer is not None and not isinstance(installer, ExtensionInstaller):
        return True, "installer reported installed"
    return False, "extensions.json did not show the extension enabled"


def _install(arguments: dict[str, str], ctx: Any) -> str:
    profile = safe_profile(str(arguments.get("profile") or ""))
    if profile is None:
        return profile_refusal(str(arguments.get("profile") or ""))
    stash = getattr(ctx, "addon_stash", None) or {}
    addon = stash.get("addon")
    if not isinstance(addon, Addon):
        return "I will not install that extension."
    if addon.guid != arguments.get("guid") or addon.name != arguments.get("name"):
        return "I will not install that extension."
    if addon.publisher != arguments.get("publisher"):
        return "I will not install that extension."
    if not allowed_page(addon.page_url):
        return "I will not open that page."
    if _extension_active(Path(profile), addon.guid):
        return f"{addon.name} is already installed."
    installer = getattr(ctx, "installer", None)
    if installer is not None and not isinstance(installer, ExtensionInstaller):
        return str(installer.install_addon(addon))
    screen = getattr(ctx, "screen", None) or Screen(ctx.desktop)
    speaker = getattr(ctx, "speaker", None) or (lambda _text: None)
    real = ExtensionInstaller(ctx.desktop, screen, speaker, profile=profile)
    real.cancel = getattr(ctx, "cancel", None)
    try:
        return real.install_addon(addon)
    except ActionError as exc:
        return str(exc)


# Tier 3 ("approve submit"), as choose.install_option is: an add-on is third-party code downloaded from
# addons.mozilla.org and run in Firefox (docs/DECISIONS.md 2026-11-11, sec-s2-addon-install-hardening).
INSTALL_EXTENSION = Capability(
    name="install_extension",
    tier=3,
    timeout_s=180.0,
    retry_limit=0,
    idempotent=False,
    arguments=_ARGUMENTS,
    run=run_install,
    verify=verify_install,
    preview=preview_install,
    verify_level="effect",
    method="click",
    expects="Firefox's extensions.json lists the add-on as installed and enabled.",
    target_kind="app",
    effects=frozenset({"clipboard", "file_write", "keys", "network", "pointer", "spawn", "type"}),
    category="system-configuration", rollback="", reversible="partial",
)
