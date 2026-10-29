"""Allowlisted capabilities. A name that is not here cannot run."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable

from voice_os.apps import _candidates, focus_or_launch, resolve_app
from voice_os.files import explain_report, plan_report, read_report, search_report
from voice_os.sites import open_https, resolve_site, search_target

_PRIVILEGED = {"sudo", "root", "shell", "command", "argv"}


@dataclass(frozen=True)
class Capability:
    name: str
    tier: int
    timeout_s: float
    retry_limit: int
    idempotent: bool
    arguments: frozenset[str]
    run: Callable
    verify: Callable


def validate(capability: Capability, arguments: dict) -> str | None:
    if set(arguments) != set(capability.arguments):
        return "arguments do not match"
    for key, value in arguments.items():
        if key in _PRIVILEGED:
            return "privileged argument"
        if not isinstance(value, str) or value.strip() == "":
            return "bad argument"
        if any(mark in value for mark in ("\n", ";", "|", "&", "$", "`")):
            return "bad argument"
    if "app" in arguments and resolve_app(arguments["app"]) is None:
        return "app is not allowlisted"
    if "site" in arguments and resolve_site(arguments["site"]) is None:
        return "site is not allowlisted"
    if capability.name == "search_web" and search_target(arguments.get("query", "")) is None:
        return "bad argument"
    return None


def tier_for(name: str, arguments: dict, capabilities: dict[str, Capability]) -> int | None:
    """Tier comes from the registry and the arguments, not from a task file or a model."""
    capability = capabilities.get(name)
    if capability is None:
        return None
    if any(key in _PRIVILEGED for key in arguments):
        return 4
    for value in arguments.values():
        if isinstance(value, str) and value.strip() in {"sudo", "su", "pkexec"}:
            return 4
    return capability.tier


def run_launch(arguments: dict, ctx) -> str:
    app = resolve_app(arguments["app"])
    if app is None:
        return "I cannot open that."
    return focus_or_launch(app, ctx.desktop, ctx.cancel, spawn=ctx.spawn)


def run_focus(arguments: dict, ctx) -> str:
    app = resolve_app(arguments["app"])
    if app is None:
        return "I cannot open that."
    # Drop the launch command so a focus request cannot start a process.
    return focus_or_launch(replace(app, launch=()), ctx.desktop, ctx.cancel, spawn=ctx.spawn)


def verify_window(arguments: dict, ctx, said: str) -> tuple[bool, str]:
    app = resolve_app(arguments["app"])
    if app is None:
        return False, "unknown app"
    if said != f"{app.label} is open.":
        return False, said
    active = ctx.desktop.active_window()
    found = _candidates(ctx.desktop, app)
    if active is not None and active.id in found:
        return True, f"active {active.title or active.id}"
    return False, "active window did not match"


def run_open_site(arguments: dict, ctx) -> str:
    site = resolve_site(arguments["site"])
    if site is None:
        return "I cannot open that page."
    return open_https(
        site.url,
        site.label,
        site.title_token,
        ctx.desktop,
        ctx.cancel,
        dry_run=ctx.dry_run,
        spawn=ctx.spawn,
    )


def verify_open_site(arguments: dict, ctx, said: str) -> tuple[bool, str]:
    site = resolve_site(arguments["site"])
    if site is None:
        return False, "unknown site"
    if said != f"{site.label} is open.":
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    if site.title_token.casefold() not in title.casefold():
        return False, "title did not match"
    return True, title


def run_search_web(arguments: dict, ctx) -> str:
    target = search_target(arguments["query"])
    if target is None:
        return "Say what to search for."
    url, label, token = target
    said = open_https(
        url,
        label,
        token,
        ctx.desktop,
        ctx.cancel,
        dry_run=ctx.dry_run,
        spawn=ctx.spawn,
        reuse=False,
    )
    if said == f"{label} is open.":
        return f"Searching the web for {arguments['query']}."
    if said == f"{label} would be opened.":
        return f"I would search the web for {arguments['query']}."
    return said


def verify_search_web(arguments: dict, ctx, said: str) -> tuple[bool, str]:
    query = arguments["query"]
    if said != f"Searching the web for {query}.":
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    if query.casefold() not in title.casefold() or "duckduckgo" not in title.casefold():
        return False, "title did not match"
    return True, title or "search"


def run_inspect(_arguments: dict, ctx) -> str:
    active = ctx.desktop.active_window()
    if active is None or not (active.title or "").strip():
        return "Nothing is in focus."
    return f"The window is {active.title}."


def verify_inspect(_arguments: dict, ctx, said: str) -> tuple[bool, str]:
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    if said == "Nothing is in focus.":
        return title.strip() == "", "no window"
    if title and said == f"The window is {title}.":
        return True, title
    return False, "title did not match"


def run_explain(arguments: dict, ctx) -> str:
    speech, _evidence = explain_report(ctx.files, arguments["project"])
    return speech


def verify_explain(arguments: dict, ctx, said: str) -> tuple[bool, str]:
    speech, evidence = explain_report(ctx.files, arguments["project"])
    if speech != said:
        return False, "did not match"
    return True, evidence


def run_search(arguments: dict, ctx) -> str:
    speech, _evidence = search_report(ctx.files, arguments["project"], arguments["query"])
    return speech


def verify_search(arguments: dict, ctx, said: str) -> tuple[bool, str]:
    speech, evidence = search_report(ctx.files, arguments["project"], arguments["query"])
    if speech != said:
        return False, "did not match"
    return True, evidence


def run_read(arguments: dict, ctx) -> str:
    speech, _evidence = read_report(ctx.files, arguments["project"], arguments["path"])
    return speech


def verify_read(arguments: dict, ctx, said: str) -> tuple[bool, str]:
    speech, evidence = read_report(ctx.files, arguments["project"], arguments["path"])
    if speech != said:
        return False, "did not match"
    return True, evidence


def run_plan(arguments: dict, ctx) -> str:
    speech, _evidence = plan_report(ctx.files, arguments["project"], arguments["topic"])
    return speech


def verify_plan(arguments: dict, ctx, said: str) -> tuple[bool, str]:
    speech, evidence = plan_report(ctx.files, arguments["project"], arguments["topic"])
    if speech != said:
        return False, "did not match"
    return True, evidence


def _spec(name: str, tier: int, arguments: frozenset[str], run, verify, timeout_s: float, retry_limit: int) -> Capability:
    return Capability(
        name=name,
        tier=tier,
        timeout_s=timeout_s,
        retry_limit=retry_limit,
        idempotent=True,
        arguments=arguments,
        run=run,
        verify=verify,
    )


CAPABILITIES: dict[str, Capability] = {
    "launch_application": _spec(
        "launch_application", 1, frozenset({"app"}), run_launch, verify_window, 8.0, 1
    ),
    "focus_application": _spec(
        "focus_application", 1, frozenset({"app"}), run_focus, verify_window, 8.0, 1
    ),
    "inspect_active_window": _spec(
        "inspect_active_window", 0, frozenset(), run_inspect, verify_inspect, 2.0, 0
    ),
    "explain_project": _spec(
        "explain_project", 0, frozenset({"project"}), run_explain, verify_explain, 5.0, 0
    ),
    "search_approved_files": _spec(
        "search_approved_files",
        0,
        frozenset({"project", "query"}),
        run_search,
        verify_search,
        5.0,
        0,
    ),
    "read_document": _spec(
        "read_document", 0, frozenset({"project", "path"}), run_read, verify_read, 5.0, 0
    ),
    "plan_change": _spec(
        "plan_change", 0, frozenset({"project", "topic"}), run_plan, verify_plan, 2.0, 0
    ),
    "open_site": _spec(
        "open_site", 1, frozenset({"site"}), run_open_site, verify_open_site, 10.0, 0
    ),
    "search_web": _spec(
        "search_web", 1, frozenset({"query"}), run_search_web, verify_search_web, 10.0, 0
    ),
}
