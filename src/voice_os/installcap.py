"""Install one named extension after a spoken approve. This module may use the network."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import uuid
from pathlib import Path

from voice_os.amo import Addon, AddonLookupError, choose
from voice_os.cancel import Cancelled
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


def browser_capabilities() -> dict[str, Capability]:
    return {**CAPABILITIES, "install_extension": INSTALL_EXTENSION}


def browser_planner(profile: str | None = None, chooser: Any = None, here: Callable[[], str] | None = None) -> "_Planner":
    """Resolve the listing first. The browser stays closed until approve.

    ``here`` names the approved project in view, for file requests that name none.
    """
    pick = chooser or choose
    stash: dict[str, Any] = {}

    def planner(text: str) -> Task | str | None:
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
        try:
            # E1 (BC-8): the lookup leaves the machine, so it is the gateway's decision first, through the runtime
            # that plans with this planner (Runtime._addon_lookup); a planner no runtime holds looks up as before.
            addon = holder.lookup(command.query, pick) if holder.lookup is not None else pick(command.query)
        except AddonLookupError as exc:
            return str(exc)
        if isinstance(addon, str):
            return addon  # the gateway did not let it look (read-only, a dry run's preview, no record)
        if not isinstance(addon, Addon):
            return "No extension matched that name."
        if not (addon.publisher or "").strip():
            return f"I will not install {addon.name} without a publisher."
        if not (addon.guid or "").strip():
            return f"I will not install {addon.name} without an id."
        if not allowed_page(addon.page_url):
            return "I will not open that page."
        if _extension_active(Path(safe), addon.guid):
            return f"{addon.name} is already installed."
        stash["addon"] = addon
        open_after = "github" if command.extra.get("open_git") == "github" else ""
        return install_task(addon, safe, command.query, open_after)

    # Read back by the window and the command line: which add-on the planner resolved.
    holder = _Planner(planner, stash)
    return holder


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
    goal = f"install {addon.name} by {addon.publisher}"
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
    verify_level="effect",
    method="click",
    expects="Firefox's extensions.json lists the add-on as installed and enabled.",
    target_kind="app",
    effects=frozenset({"file_write", "network", "pointer", "spawn"}),
    category="system-configuration", rollback="", reversible="partial",
)
