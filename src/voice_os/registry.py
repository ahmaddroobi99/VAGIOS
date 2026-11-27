"""Allowlisted capabilities. A name that is not here cannot run."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable

from voice_os.commands import RUN_COMMAND, parse_line, run_command, verify_run_command
from voice_os.commands import tier_of as command_tier
from voice_os.report import (
    READ_REPORT,
    SAVE_REPORT,
    run_read_report,
    run_save_report,
    verify_read_report,
    verify_save_report,
)
from voice_os import controls
from voice_os.cloudsend import KINDS as SEND_KINDS
from voice_os.apps import App, _candidates, focus_or_launch, resolve_app
from voice_os.authz import Category, EffectKind, Reversible
from voice_os.contracts import Capability as Capability
from voice_os.memwatch import launch_headroom
from voice_os.files import explain_report, plan_report, read_report, search_report
from voice_os.media import (
    run_media_control,
    run_media_seek,
    run_media_status,
    run_set_volume,
    run_volume_status,
    verify_media_control,
    verify_media_seek,
    verify_media_status,
    verify_set_volume,
    verify_volume_status,
)
from voice_os.pagecontrol import (
    run_list_results,
    run_page_control,
    verify_list_results,
    verify_page_control,
)
from voice_os.sysinfo import run_system_status, verify_system_status
from voice_os.desktop import Window
from voice_os.awareness import (
    run_describe_screen,
    run_list_windows,
    run_screen_report,
    verify_describe_screen,
    verify_list_windows,
    verify_screen_report,
)
from voice_os.assistant import (
    bind_explain_with_claude,
    run_explain_architecture,
    run_explain_with_claude,
    verify_explain_architecture,
)
from voice_os.windows import BOUND as WINDOW_BOUND
from voice_os.windows import bound_ok, run_close_window, run_window_control, verify_close_window, verify_window_control
from voice_os.projects import (
    open_repo_of_this_command,
    run_open_project,
    verify_open_project,
    window_for_recent_repo,
)
from voice_os.clicks import bind_click_context, context_tier, run_click, tier_for_label, verify_click
from voice_os.perception import run_list_controls, verify_list_controls
from voice_os.devtools import run_test_results, run_tests, verify_run_tests, verify_test_results
from voice_os.codehelp import (
    run_explain_failures,
    run_explain_file,
    verify_explain_file,
    run_project_changes,
    run_summarize_page,
    verify_explain_failures,
    verify_project_changes,
    verify_summarize_page,
)
from voice_os.editor import run_open_file, verify_open_file
from voice_os.folders import FOLDERS, run_open_folder, verify_open_folder
from voice_os.agents import AGENTS, run_open_agent, verify_open_agent
from voice_os import packs
from voice_os.research import run_search_research, verify_search_research
from voice_os.research import search_target as research_target
from voice_os.makefiles import (preview_save_summary, run_create_file, run_create_folder, run_save_summary,
                                verify_made)
from voice_os.organize import DESTINATIONS, plain_name, run_move_back, run_move_download, verify_move, verify_move_back
from voice_os.projectreport import run_project_summary, verify_project_summary
from voice_os.homefiles import run_find_home_file, run_recent_downloads, verify_find_home_file, verify_recent_downloads
from voice_os.testgen import run_propose_tests, verify_propose_tests
from voice_os.fixes import run_propose_fix, verify_propose_fix
from voice_os.menus import ACTIONS as MENU_ACTIONS, MENU_NAMES, run_menu_key, verify_menu_key
from voice_os.patches import (
    DISCARD_BOUND,
    bind_discard_change,
    bind_undo_change,
    preview_discard_change,
    run_apply_change,
    run_discard_change,
    run_propose_change,
    run_show_change,
    run_undo_change,
    undo_tier,
    verify_apply_change,
    verify_discard_change,
    verify_propose_change,
    verify_show_change,
    verify_undo_change,
)
from voice_os.copying import run_copy_selection, verify_copy_selection
from voice_os.recall import run_recall, verify_recall
from voice_os.dictation import (
    OWN_TITLES,
    preview_send_message,
    preview_submit_form,
    run_send_message,
    run_submit_form,
    verify_send_message,
    verify_submit_form,
    window_in_use,
)
from voice_os.browse import (
    run_find_on_page,
    run_find_repository,
    run_open_own_repositories,
    run_open_own_repository,
    run_open_readme,
    run_open_repository,
    run_pick_anywhere,
    run_read_page,
    run_read_selection,
    run_switch_tab,
    verify_find_on_page,
    verify_open_readme,
    verify_own_repositories,
    verify_own_repository,
    verify_pick_anywhere,
    verify_read_page,
    verify_read_selection,
    verify_repository,
    verify_switch_tab,
)
from voice_os.sites import (
    ask_search_line,
    github_target,
    library_target,
    maps_target,
    open_https,
    resolve_site,
    search_target,
    searching_line,
    section_opened_line,
    section_target,
    section_would_line,
    site_search_target,
    would_search_line,
)

_PRIVILEGED = {"sudo", "root", "shell", "command", "argv"}
# Bound by the runtime, not said: where a step's words or files go and what it sends (registry.ROUTED, SENDS).
_ROUTE_BOUND = frozenset({"route", "sends"})
# YouTube result numbers that can be picked: the first ten results, or the last one seen.
PICK_INDEXES = frozenset({str(number) for number in range(1, 11)} | {"last"})


def validate(capability: Capability, arguments: dict[str, Any]) -> str | None:
    if not capability.arguments <= arguments.keys() or not arguments.keys() <= capability.arguments | capability.bound_arguments:
        missing = sorted(capability.arguments - arguments.keys())
        extra = sorted(arguments.keys() - capability.arguments - capability.bound_arguments)
        return f"missing argument {missing[0]}" if missing else f"unexpected argument {extra[0]}"
    for key, value in arguments.items():
        if key in _PRIVILEGED:
            return f"privileged argument {key}"
        if not isinstance(value, str) or value.strip() == "":
            return f"argument {key} must be nonempty text"
        if any(mark in value for mark in ("\n", ";", "|", "&", "$", "`")):
            return f"argument {key} contains a forbidden character"
    # The bound route and what a step sends (_route_binder, cloudsend.sends_binder) are checked above as text;
    # the spoken arguments are checked without them, by the capability's own check too.
    if "sends" in capability.bound_arguments and "sends" in arguments and arguments["sends"] not in SEND_KINDS:
        return "bad argument"
    arguments = {key: value for key, value in arguments.items()
                 if not (key in _ROUTE_BOUND and key in capability.bound_arguments)}
    if capability.valid is not None:
        return None if capability.valid(arguments) else f"invalid argument values: {', '.join(sorted(arguments)) or 'none'}"
    if "app" in arguments and resolve_app(arguments["app"]) is None:
        return "app is not allowlisted"
    if "site" in arguments and resolve_site(arguments["site"]) is None:
        return "site is not allowlisted"
    if capability.name == "search_web" and search_target(arguments.get("query", "")) is None:
        return "bad argument"
    if capability.name == "search_github" and github_target(
        arguments.get("query", ""), arguments.get("kind", "")
    ) is None:
        return "bad argument"
    if capability.name == "search_maps" and maps_target(arguments.get("query", "")) is None:
        return "bad argument"
    if capability.name == "search_site" and site_search_target(
        arguments.get("site", ""), arguments.get("kind", ""), arguments.get("query", "")
    ) is None:
        return "bad argument"
    if capability.name == "open_library" and library_target(arguments.get("page", "")) is None:
        return "bad argument"
    if capability.name == "open_section" and section_target(
        arguments.get("site", ""), arguments.get("section", "")
    ) is None:
        return "bad argument"
    if capability.name == RUN_COMMAND and (
        set(arguments) != {"project", "line"} or isinstance(parse_line(arguments.get("line", "")), str)
    ):
        return "bad argument"
    if capability.name in controls.CAPABILITIES and not _control_arguments_ok(capability.name, arguments):
        return "bad argument"
    return None


def _control_arguments_ok(name: str, arguments: dict[str, object]) -> bool:
    if name == controls.PAGE:
        return arguments.get("action") in controls.PAGE_ACTIONS
    if name == controls.MEDIA:
        return arguments.get("action") in controls.MEDIA_ACTIONS
    if name == controls.SEEK:
        raw = str(arguments.get("seconds", ""))
        if not re.fullmatch(r"-?\d{1,5}", raw):
            return False
        return 0 < abs(int(raw)) <= controls.MAX_SEEK_SECONDS
    if name == controls.VOLUME:
        change = str(arguments.get("change", ""))
        if change in controls.VOLUME_CHANGES:
            return True
        return change.isdigit() and int(change) <= controls.MAX_VOLUME
    if name == controls.PICK:
        from voice_os.pagecontrol import valid_pick

        return valid_pick(arguments)
    if name == controls.SYSTEM:
        return arguments.get("topic") in controls.SYSTEM_TOPICS
    if name == controls.CLICK:
        label = str(arguments.get("label", ""))
        return (
            {"label", "index"} <= set(arguments) <= {"label", "index", "context", "control"}
            and re.fullmatch(r"(?:dialog|window)(?: with [a-z0-9]+(?: [a-z0-9]+)*(?:, [a-z0-9]+(?: [a-z0-9]+)*){0,5})?",
                             str(arguments.get("context", "window"))) is not None
            # What the page says about the control found (voice_os.clicks.bind_click_context): its words only.
            and re.fullmatch(r"[a-z0-9]+(?: [a-z0-9]+)*(?:, [a-z0-9]+(?: [a-z0-9]+)*){0,11}",
                             str(arguments.get("control", "x"))) is not None
            and arguments.get("index") in {"only", "1", "2", "3", "4", "5", "last"}
            and re.fullmatch(r"[a-z0-9][a-z0-9 .'-]{0,39}", label) is not None
        )
    if name == controls.PROPOSE_CHANGE:
        file = str(arguments.get("file", ""))
        return (
            set(arguments) == {"project", "file", "instruction"}
            and arguments.get("project") == "this"
            and (file == "this" or re.fullmatch(r"[a-z0-9][a-z0-9 _./-]{0,60}", file) is not None)
            and ".." not in file
            and 3 <= len(str(arguments.get("instruction", ""))) <= 200
        )
    if name == controls.EXPLAIN_FILE:
        return arguments == {"project": "this", "file": "this"}
    if name == controls.SEARCH_RESEARCH:
        return (set(arguments) == {"site", "query"}
                and research_target(str(arguments.get("site", "")), str(arguments.get("query", ""))) is not None)
    if name == controls.OPEN_AGENT:
        return set(arguments) == {"agent"} and arguments.get("agent") in AGENTS
    if name == controls.OPEN_FOLDER:
        return set(arguments) == {"folder"} and (arguments.get("folder") in FOLDERS or arguments.get("folder") == "found")
    if name == controls.RECENT_DOWNLOADS:
        return arguments == {}
    if name == controls.MOVE_DOWNLOAD:
        return (set(arguments) == {"file", "to"} and arguments.get("to") in DESTINATIONS
                and plain_name(str(arguments.get("file", ""))))
    if name == controls.MOVE_BACK:
        return arguments == {}
    if name == controls.UNDO_CHANGE:
        # Only what voice_os.patches.bind_undo_change gives: the files undoing would delete.
        return set(arguments) <= {"removes"} and len(str(arguments.get("removes", ""))) <= 1000
    if name == controls.DISCARD_CHANGE:
        # Only what voice_os.patches.bind_discard_change gives: the id of the proposal that was asked about.
        return (set(arguments) <= {DISCARD_BOUND}
                and re.fullmatch(r"[0-9a-f]{8}", str(arguments.get(DISCARD_BOUND, "0" * 8))) is not None)
    if name == controls.SAVE_SUMMARY:
        return (set(arguments) == {"name", "where"} and arguments.get("where") in FOLDERS
                and 1 <= len(str(arguments.get("name", ""))) <= 60)
    if name == controls.CREATE_FOLDER:
        return (set(arguments) == {"name", "where"} and arguments.get("where") in FOLDERS
                and 1 <= len(str(arguments.get("name", ""))) <= 60)
    if name == controls.CREATE_FILE:
        return (set(arguments) == {"name", "where", "text"} and 1 <= len(str(arguments.get("name", ""))) <= 60
                and len(str(arguments.get("text", ""))) <= 300
                and (arguments.get("where") in FOLDERS or arguments.get("where") in {"it", "there", "that folder", "the new folder"}))
    if name == controls.PROJECT_SUMMARY:
        return set(arguments) == {"project"} and 1 <= len(str(arguments["project"])) <= 60
    if name == controls.FIND_HOME_FILE:
        file = str(arguments.get("file", ""))
        return set(arguments) == {"file"} and 3 <= len(file) <= 90 and "/" not in file and ".." not in file
    if name == controls.PROPOSE_TESTS:
        named, what = str(arguments.get("file", "")), str(arguments.get("what", ""))
        return (arguments.get("project") == "this" and ".." not in named
                and (named == "this" or re.fullmatch(r"[a-z0-9][a-z0-9 _./-]{0,80}", named) is not None)
                and 3 <= len(what) <= 150)
    if name == controls.OPEN_FILE:
        named, line, owner = (str(arguments.get(key, "")) for key in ("file", "line", "project"))
        return (re.fullmatch(r"[a-z0-9_./ -]{1,80}", named) is not None and ".." not in named
                and not named.startswith("/") and re.fullmatch(r"\d{1,6}", line) is not None
                and re.fullmatch(r"[a-z0-9][a-z0-9 .'-]{0,40}", owner) is not None)
    if name == controls.MENU:
        action, menu = arguments.get("action"), arguments.get("menu")
        return action in MENU_ACTIONS and (menu in MENU_NAMES if action == "open" else menu == "this")
    if name in {controls.EXPLAIN, controls.EXPLAIN_CLAUDE, controls.OPEN_PROJECT, controls.RUN_TESTS, controls.PROPOSE_FIX,
                controls.PROJECT_CHANGES}:
        project = arguments.get("project")
        return set(arguments) == {"project"} and isinstance(project, str) and re.fullmatch(r"[a-z0-9][a-z0-9 .'-]{0,40}", project) is not None
    if name == controls.WINDOW:
        return arguments.get("action") in controls.WINDOW_ACTIONS and _window_ok(arguments.get("window"))
    if name == controls.CLOSE_WINDOW:
        # The window it closes is named before it is asked (voice_os.windows.bind_close_window).
        return set(arguments) == {"window", *WINDOW_BOUND} and _window_ok(arguments.get("window")) and bound_ok(arguments)
    if name in {controls.FIND_TEXT, controls.SWITCH_TAB, controls.OPEN_REPO, controls.FIND_REPO, controls.OWN_REPO}:
        words = [str(value) for value in arguments.values()]
        return len(words) == 1 and re.fullmatch(r"[a-z0-9][a-z0-9 .'-]{0,59}", words[0]) is not None
    return not arguments


def _window_ok(window: object) -> bool:
    return window == "this" or (isinstance(window, str) and resolve_app(window) is not None)


def tier_for(name: str, arguments: dict[str, Any], capabilities: dict[str, Capability]) -> int | None:
    """Tier comes from the registry and the arguments, not from a task file or a model."""
    capability = capabilities.get(name)
    if capability is None:
        return None
    if any(key in _PRIVILEGED for key in arguments):
        return 4
    for value in arguments.values():
        if isinstance(value, str) and value.strip() in {"sudo", "su", "pkexec"}:
            return 4
    if name == controls.CLICK:
        label = str(arguments.get("label", ""))
        # The window observed around the label (bind_click_context) only raises the tier its words give.
        # So does what the page says about the control found (bind_click_context's "control").
        return max(capability.tier, tier_for_label(label), context_tier(label, str(arguments.get("context", ""))),
                   tier_for_label(str(arguments.get("control", ""))))
    if name == RUN_COMMAND:
        return command_tier(str(arguments.get("line", "")))
    if capability.tier_of is not None:
        return max(capability.tier, capability.tier_of({key: str(value) for key, value in arguments.items()}))
    return capability.tier


def run_launch(arguments: dict[str, str], ctx: Any) -> str:
    app = resolve_app(arguments["app"])
    if app is None:
        return "I cannot open that."
    recent = _recent_project_window(app, ctx, may_open=True)
    if recent:
        return recent
    if not _candidates(ctx.desktop, app):
        # A new start of a large program, while memory and swap are both nearly used up, is refused.
        tight = launch_headroom(app.key, getattr(ctx, "proc", None) or Path("/proc"))
        if tight:
            return f"I did not open {app.label}: {tight}."
    return focus_or_launch(app, ctx.desktop, ctx.cancel, spawn=ctx.spawn)


def run_focus(arguments: dict[str, str], ctx: Any) -> str:
    app = resolve_app(arguments["app"])
    if app is None:
        return "I cannot open that."
    recent = _recent_project_window(app, ctx)
    if recent:
        return recent
    # Drop the launch command so a focus request cannot start a process.
    return focus_or_launch(replace(app, launch=()), ctx.desktop, ctx.cancel, spawn=ctx.spawn)


def _recent_project_window(app: App, ctx: Any, may_open: bool = False) -> str:
    """VS Code's window for the repository just opened on GitHub, brought forward; "" when there is none.

    With ``may_open`` (open or switch to, never focus), a repository from an
    earlier step of the same command is opened in VS Code when no window shows it.
    """
    if app.key != "vscode":
        return ""
    wid = window_for_recent_repo(ctx)
    if wid is None:
        said = open_repo_of_this_command(ctx) if may_open else ""
        return f"{app.label} is open." if said.endswith(" is open in VS Code.") else said
    ctx.cancel.check()
    ctx.desktop.activate(wid)
    active = ctx.desktop.active_window()
    return f"{app.label} is open." if active is not None and active.id == wid else ""


def verify_window(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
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


def run_open_site(arguments: dict[str, str], ctx: Any) -> str:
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
        proc=getattr(ctx, "proc", None),
    )


def verify_open_site(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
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


def run_search_web(arguments: dict[str, str], ctx: Any) -> str:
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
        # The search "open the second result" means, for this session (voice_os.pagecontrol._fetched).
        ctx.notes["last_search"] = ("web", arguments["query"])
        return f"Searching the web for {arguments['query']}."
    if said == f"{label} would be opened.":
        return f"I would search the web for {arguments['query']}."
    return said


def verify_search_web(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    query = arguments["query"]
    if said != f"Searching the web for {query}.":
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    if query.casefold() not in title.casefold() or "duckduckgo" not in title.casefold():
        return False, "title did not match"
    return True, title or "search"


def run_search_github(arguments: dict[str, str], ctx: Any) -> str:
    target = github_target(arguments["query"], arguments["kind"])
    if target is None:
        return "Say what to search for on GitHub."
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
        return f"Searching {label}."
    if said == f"{label} would be opened.":
        return f"I would search {label}."
    return said


def run_search_maps(arguments: dict[str, str], ctx: Any) -> str:
    target = maps_target(arguments["query"])
    if target is None:
        return "Say what to search for on Google Maps."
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
        return f"Searching Google Maps for {arguments['query']}."
    if said == f"{label} would be opened.":
        return f"I would search Google Maps for {arguments['query']}."
    return said


def run_search_site(arguments: dict[str, str], ctx: Any) -> str:
    site = arguments["site"]
    kind = arguments["kind"]
    query = arguments["query"]
    target = site_search_target(site, kind, query)
    if target is None:
        return ask_search_line(site)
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
        if site == "youtube" and kind in {"", "videos"}:
            ctx.notes["last_search"] = ("youtube", query)
        return searching_line(site, kind, query)
    if said == f"{label} would be opened.":
        return would_search_line(site, kind, query)
    return said


def verify_search_site(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    site = arguments["site"]
    kind = arguments["kind"]
    query = arguments["query"]
    if said != searching_line(site, kind, query):
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    folded = title.casefold()
    if site == "youtube":
        if query.casefold() not in folded or "youtube" not in folded:
            return False, "title did not match"
    elif site == "wikipedia":
        if query.casefold() not in folded or "wikipedia" not in folded:
            return False, "title did not match"
    elif site == "drive" and "drive" not in folded:
        return False, "title did not match"
    elif site == "calendar" and "calendar" not in folded:
        return False, "title did not match"
    elif site == "gmail" and "gmail" not in folded:
        return False, "title did not match"
    return True, title or site


def run_open_library(arguments: dict[str, str], ctx: Any) -> str:
    target = library_target(arguments["page"])
    if target is None:
        return "I cannot open that page."
    url, label, token = target
    return open_https(
        url,
        label,
        token,
        ctx.desktop,
        ctx.cancel,
        dry_run=ctx.dry_run,
        spawn=ctx.spawn,
        reuse=False,
    )


def run_open_section(arguments: dict[str, str], ctx: Any) -> str:
    target = section_target(arguments["site"], arguments["section"])
    if target is None:
        return "I cannot open that page."
    url, label, token, note = target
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
        return section_opened_line(label, note)
    if said == f"{label} would be opened.":
        return section_would_line(label, note)
    return said


def verify_open_section(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    target = section_target(arguments["site"], arguments["section"])
    if target is None:
        return False, "unknown page"
    _url, label, token, note = target
    if said != section_opened_line(label, note):
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    if token.casefold() not in title.casefold():
        return False, "title did not match"
    return True, title or label


def verify_open_library(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    target = library_target(arguments["page"])
    if target is None:
        return False, "unknown page"
    _url, label, token = target
    if said != f"{label} is open.":
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    if token.casefold() not in title.casefold():
        return False, "title did not match"
    return True, title or label


def verify_search_maps(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    query = arguments["query"]
    if said != f"Searching Google Maps for {query}.":
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    folded = title.casefold()
    if query.casefold() not in folded or "google maps" not in folded:
        return False, "title did not match"
    return True, title or "maps"


def verify_search_github(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    target = github_target(arguments["query"], arguments["kind"])
    if target is None:
        return False, "bad argument"
    _url, label, token = target
    if said != f"Searching {label}.":
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    # The live title is "Repository search results · GitHub" and does not include the query.
    folded = title.casefold()
    if token.casefold() not in folded or "github" not in folded:
        return False, "title did not match"
    return True, title or "github search"


def _window_used(ctx: Any) -> Window | None:
    """The window the person was using: Voice OS is in front while they speak."""
    active = ctx.desktop.active_window()
    if active is not None and (active.title or "") in OWN_TITLES:
        under = window_in_use(ctx.desktop)
        if under is not None:
            return Window(under.wid, under.title, under.label)
    return active if isinstance(active, Window) else None


def run_inspect(_arguments: dict[str, str], ctx: Any) -> str:
    active = _window_used(ctx)
    if active is None or not (active.title or "").strip():
        return "Nothing is in focus."
    return f"The window is {active.title}."


def verify_inspect(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    active = _window_used(ctx)
    title = "" if active is None else (active.title or "")
    if said == "Nothing is in focus.":
        return title.strip() == "", "no window"
    if title and said == f"The window is {title}.":
        return True, title
    return False, "title did not match"


def run_explain(arguments: dict[str, str], ctx: Any) -> str:
    speech, _evidence = explain_report(ctx.files, arguments["project"])
    return speech


def verify_explain(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    speech, evidence = explain_report(ctx.files, arguments["project"])
    if speech != said:
        return False, "did not match"
    return True, evidence


def run_search(arguments: dict[str, str], ctx: Any) -> str:
    speech, _evidence = search_report(ctx.files, arguments["project"], arguments["query"])
    return speech


def verify_search(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    speech, evidence = search_report(ctx.files, arguments["project"], arguments["query"])
    if speech != said:
        return False, "did not match"
    return True, evidence


def run_read(arguments: dict[str, str], ctx: Any) -> str:
    speech, _evidence = read_report(ctx.files, arguments["project"], arguments["path"])
    return speech


def verify_read(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    speech, evidence = read_report(ctx.files, arguments["project"], arguments["path"])
    if speech != said:
        return False, "did not match"
    return True, evidence


def run_plan(arguments: dict[str, str], ctx: Any) -> str:
    speech, _evidence = plan_report(ctx.files, arguments["project"], arguments["topic"])
    return speech


def verify_plan(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    speech, evidence = plan_report(ctx.files, arguments["project"], arguments["topic"])
    if speech != said:
        return False, "did not match"
    return True, evidence


def _spec(
    name: str,
    tier: int,
    arguments: frozenset[str],
    run: Callable[[dict[str, str], Any], str],
    verify: Callable[[dict[str, str], Any, str], tuple[bool, str]],
    timeout_s: float,
    retry_limit: int,
    *,
    idempotent: bool,
    verify_level: str,
    method: str,
    expects: str,
    target_kind: str,
    effects: frozenset[EffectKind],
    category: Category,
    rollback: str,
    reversible: Reversible,
    private: bool = False,
) -> Capability:
    """One entry; every field of the contract is given, none has a default (idempotent-default-true)."""
    return Capability(
        name=name,
        tier=tier,
        timeout_s=timeout_s,
        retry_limit=retry_limit,
        idempotent=idempotent,
        arguments=arguments,
        run=run,
        verify=verify,
        verify_level=verify_level,
        method=method,
        expects=expects,
        target_kind=target_kind,
        effects=effects,
        category=category,
        rollback=rollback,
        reversible=reversible,
        private=private,
    )


# Each entry states its whole contract (voice_os.contracts). idempotent: running it twice leaves the same state as
# once; a step that opens a new tab, closes a window, sends, writes or starts a job is not, and neither is one that
# moves something further each time it runs ("go back", "next video", "turn it up").
CAPABILITIES: dict[str, Capability] = {
    # The ceiling covers Firefox's 30 second cold start; other apps answer within 8. Idempotent: it starts the app only
    # when no window of it is open (apps.focus_or_launch), so run again it brings the same window forward.
    "launch_application": _spec(
        "launch_application", 1, frozenset({"app"}), run_launch, verify_window, 40.0, 1, idempotent=True,
        verify_level="effect", method="subprocess", target_kind="app", expects="The app's window is in front.",
        effects=frozenset({"pointer", "spawn"}),
        category="desktop-app-control", rollback="close_window", reversible="yes"
    ),
    "focus_application": _spec(
        "focus_application", 1, frozenset({"app"}), run_focus, verify_window, 8.0, 1, idempotent=True,
        verify_level="effect", method="subprocess", target_kind="app", expects="The app's window is in front.",
        effects=frozenset({"pointer", "spawn"}),
        category="desktop-app-control", rollback="key_action", reversible="yes"
    ),
    "inspect_active_window": _spec(
        "inspect_active_window", 0, frozenset(), run_inspect, verify_inspect, 2.0, 0, idempotent=True,
        verify_level="effect", method="read", target_kind="window",
        expects="The title of the window in use is said.",
        effects=frozenset(),
        category="desktop-app-control", rollback="", reversible="yes"
    ),
    "explain_project": _spec(
        "explain_project", 0, frozenset({"project"}), run_explain, verify_explain, 5.0, 0, idempotent=True,
        verify_level="effect", method="read", target_kind="project",
        expects="The explanation cites files inside the approved project.",
        effects=frozenset(),
        category="filesystem", rollback="", reversible="yes"
    ),
    "search_approved_files": _spec(
        "search_approved_files",
        0,
        frozenset({"project", "query"}),
        run_search,
        verify_search,
        5.0,
        0,
        idempotent=True, verify_level="effect", method="read", target_kind="project",
        expects="The matches named are files inside the approved project.",
        effects=frozenset(),
        category="filesystem", rollback="", reversible="yes",
    ),
    "read_document": _spec(
        "read_document", 0, frozenset({"project", "path"}), run_read, verify_read, 5.0, 0, idempotent=True,
        verify_level="effect", method="read", target_kind="file",
        expects="The summary cites that file, and the file is not changed.",
        effects=frozenset(),
        category="filesystem", rollback="", reversible="yes"
    ),
    "plan_change": _spec(
        "plan_change", 0, frozenset({"project", "topic"}), run_plan, verify_plan, 2.0, 0, idempotent=True,
        verify_level="effect", method="read", target_kind="project", expects="A plan is said, and no file is edited.",
        effects=frozenset(),
        category="filesystem", rollback="", reversible="yes"
    ),
    # Idempotent: a tab that already shows the site is brought forward (sites.open_https reuse=True), not opened again.
    "open_site": _spec(
        "open_site", 1, frozenset({"site"}), run_open_site, verify_open_site, 22.0, 0, idempotent=True,
        verify_level="effect", method="subprocess", target_kind="site",
        expects="A Firefox tab with the site's page is in front.",
        effects=frozenset({"network", "pointer", "spawn"}),
        category="browser-navigation", rollback="page_control", reversible="yes"
    ),
    # Searches open a new tab each time (reuse=False): not idempotent.
    "search_web": _spec(
        "search_web", 1, frozenset({"query"}), run_search_web, verify_search_web, 22.0, 0, idempotent=False,
        verify_level="effect", method="subprocess", target_kind="site",
        expects="A DuckDuckGo results page for {query} is in front.",
        effects=frozenset({"network", "pointer", "spawn"}),
        category="search-information", rollback="page_control", reversible="yes"
    ),
    "search_github": _spec(
        "search_github",
        1,
        frozenset({"query", "kind"}),
        run_search_github,
        verify_search_github,
        22.0,
        0,
        idempotent=False, verify_level="effect", method="subprocess", target_kind="site",
        expects="A GitHub search page for {query} is in front.",
        effects=frozenset({"network", "pointer", "spawn"}),
        category="search-information", rollback="page_control", reversible="yes",
    ),
    "search_maps": _spec(
        "search_maps", 1, frozenset({"query"}), run_search_maps, verify_search_maps, 22.0, 0, idempotent=False,
        verify_level="effect", method="subprocess", target_kind="site",
        expects="A Google Maps search for {query} is in front.",
        effects=frozenset({"network", "pointer", "spawn"}),
        category="search-information", rollback="page_control", reversible="yes"
    ),
    "search_site": _spec(
        "search_site",
        1,
        frozenset({"site", "kind", "query"}),
        run_search_site,
        verify_search_site,
        22.0,
        0,
        idempotent=False, verify_level="effect", method="subprocess", target_kind="site",
        expects="The site's search page for {query} is in front.",
        effects=frozenset({"network", "pointer", "spawn"}),
        category="search-information", rollback="page_control", reversible="yes",
    ),
    "open_library": _spec(
        "open_library", 1, frozenset({"page"}), run_open_library, verify_open_library, 22.0, 0, idempotent=False,
        verify_level="effect", method="subprocess", target_kind="site",
        expects="A new tab with the library page is in front.",
        effects=frozenset({"network", "pointer", "spawn"}),
        category="browser-navigation", rollback="page_control", reversible="yes"
    ),
    "open_section": _spec(
        "open_section",
        1,
        frozenset({"site", "section"}),
        run_open_section,
        verify_open_section,
        22.0,
        0,
        idempotent=False, verify_level="effect", method="subprocess", target_kind="site",
        expects="A new tab with the site's {section} section is in front.",
        effects=frozenset({"network", "pointer", "spawn"}),
        category="browser-navigation", rollback="page_control", reversible="yes",
    ),
    # New tab, close tab, back, forward and scrolling each change something more every time they run.
    controls.PAGE: _spec(
        controls.PAGE, 1, frozenset({"action"}), run_page_control, verify_page_control, 10.0, 0, idempotent=False,
        verify_level="effect", method="keys", target_kind="tab",
        expects="Firefox's page or tabs changed as asked: {action}.",
        effects=frozenset({"keys", "network", "pointer"}),
        category="browser-navigation", rollback="page_control", reversible="partial"
    ),
    # Play and pause are the same twice; next and previous are not.
    controls.MEDIA: _spec(
        controls.MEDIA, 1, frozenset({"action"}), run_media_control, verify_media_control, 8.0, 0, idempotent=False,
        verify_level="effect", method="subprocess", target_kind="app",
        expects="The player in the browser did as asked: {action}.",
        effects=frozenset({"network", "spawn"}),
        category="desktop-app-control", rollback="media_control", reversible="partial"
    ),
    controls.SEEK: _spec(
        controls.SEEK, 1, frozenset({"seconds"}), run_media_seek, verify_media_seek, 6.0, 0, idempotent=False,
        verify_level="effect", method="subprocess", target_kind="app",
        expects="The player's position moved by {seconds} seconds.",
        effects=frozenset({"spawn"}),
        category="desktop-app-control", rollback="media_seek", reversible="yes"
    ),
    controls.PLAYING: _spec(
        controls.PLAYING, 0, frozenset(), run_media_status, verify_media_status, 4.0, 0, idempotent=True,
        verify_level="effect", method="read", target_kind="app", expects="What plays in the browser is said.",
        effects=frozenset(),
        category="desktop-app-control", rollback="", reversible="yes"
    ),
    # Louder and quieter change the level again each time they run.
    controls.VOLUME: _spec(
        controls.VOLUME, 1, frozenset({"change"}), run_set_volume, verify_set_volume, 4.0, 0, idempotent=False,
        verify_level="effect", method="subprocess", target_kind="none",
        expects="The output volume changed as asked: {change}.",
        effects=frozenset({"spawn"}),
        category="system-configuration", rollback="set_volume", reversible="yes"
    ),
    controls.LOUDNESS: _spec(
        controls.LOUDNESS, 0, frozenset(), run_volume_status, verify_volume_status, 3.0, 0, idempotent=True,
        verify_level="effect", method="read", target_kind="none", expects="The output volume is said.",
        effects=frozenset(),
        category="system-configuration", rollback="", reversible="yes"
    ),
    # Every pick opens a page (PHASE8_REQUIREMENTS §8.1, example 2).
    controls.PICK: _spec(
        controls.PICK, 1, frozenset({"index"}), run_pick_anywhere, verify_pick_anywhere, 30.0, 0, idempotent=False,
        verify_level="effect", method="click", target_kind="tab", expects="Result {index}'s page is open in front.",
        effects=frozenset({"keys", "network", "pointer", "spawn"}),
        category="browser-navigation", rollback="page_control", reversible="partial"
    ),
    controls.RESULTS: _spec(
        controls.RESULTS, 0, frozenset(), run_list_results, verify_list_results, 20.0, 0, idempotent=True,
        verify_level="self_reported", method="read", target_kind="tab", expects="The results' titles are said.",
        effects=frozenset({"keys", "network", "pointer"}),
        category="search-information", rollback="", reversible="yes"
    ),
    controls.SYSTEM: _spec(
        controls.SYSTEM, 0, frozenset({"topic"}), run_system_status, verify_system_status, 6.0, 0, idempotent=True,
        verify_level="effect", method="read", target_kind="none", expects="The {topic} figures are said.",
        effects=frozenset(),
        category="system-configuration", rollback="", reversible="yes"
    ),
    controls.READ_PAGE: _spec(controls.READ_PAGE, 0, frozenset(), run_read_page, verify_read_page, 20.0, 0,
                              idempotent=True, verify_level="self_reported", method="read", target_kind="tab",
                              expects="The page's text is read aloud.", private=True,
                              effects=frozenset({"pointer"}),
                              category="browser-interaction", rollback="", reversible="yes"),
    controls.READ_SELECTION: _spec(
        controls.READ_SELECTION, 0, frozenset(), run_read_selection, verify_read_selection, 4.0, 0, idempotent=True,
        verify_level="self_reported", method="read", target_kind="none", expects="The selected text is read aloud.", private=True,
        effects=frozenset({"clipboard", "keys", "pointer"}),
        category="browser-interaction", rollback="", reversible="yes"),
    # Each find moves to the next match.
    controls.FIND_TEXT: _spec(controls.FIND_TEXT, 1, frozenset({"text"}), run_find_on_page, verify_find_on_page, 20.0, 0,
                              idempotent=False, verify_level="self_reported", method="keys", target_kind="tab",
                              expects="Firefox's find bar shows {text} and how often it is on the page.",
                              effects=frozenset({"keys", "pointer", "type"}),
                              category="browser-interaction", rollback="", reversible="yes"),
    controls.SWITCH_TAB: _spec(controls.SWITCH_TAB, 1, frozenset({"name"}), run_switch_tab, verify_switch_tab, 40.0, 0,
                               idempotent=True, verify_level="effect", method="keys", target_kind="tab",
                               expects="The tab named {name} is in front.",
                               effects=frozenset({"keys", "pointer"}),
                               category="browser-navigation", rollback="page_control", reversible="yes"),
    # These navigate the tab in use to one address: run again they show the same page.
    controls.OPEN_REPO: _spec(controls.OPEN_REPO, 1, frozenset({"name"}), run_open_repository, verify_repository, 30.0, 0,
                              idempotent=True, verify_level="effect", method="keys", target_kind="tab",
                              expects="The GitHub page of the repository {name} is in front.",
                              effects=frozenset({"keys", "network", "pointer"}),
                              category="browser-navigation", rollback="page_control", reversible="yes"),
    controls.FIND_REPO: _spec(controls.FIND_REPO, 1, frozenset({"name"}), run_find_repository, verify_repository, 45.0, 0,
                              idempotent=True, verify_level="effect", method="keys", target_kind="tab",
                              expects="The GitHub page of the repository {name} is in front.",
                              effects=frozenset({"clipboard", "keys", "network", "pointer", "type"}),
                              category="browser-navigation", rollback="page_control", reversible="yes"),
    controls.OPEN_README: _spec(controls.OPEN_README, 1, frozenset(), run_open_readme, verify_open_readme, 30.0, 0,
                                idempotent=True, verify_level="effect", method="keys", target_kind="tab",
                                expects="The README of the repository in front is shown.",
                                effects=frozenset({"clipboard", "keys", "network", "pointer", "type"}),
                                category="browser-navigation", rollback="page_control", reversible="yes"),
    # Screen awareness reads the front window; what it reads is spoken, not logged.
    controls.SCREEN: _spec(controls.SCREEN, 0, frozenset(), run_screen_report, verify_screen_report, 40.0, 0,
                           idempotent=True, verify_level="self_reported", method="read", target_kind="window",
                           expects="The window in front and what it shows are said.", private=True,
                           effects=frozenset(),
                           category="desktop-app-control", rollback="", reversible="yes"),
    controls.WINDOWS: _spec(controls.WINDOWS, 0, frozenset(), run_list_windows, verify_list_windows, 10.0, 0,
                            idempotent=True, verify_level="self_reported", method="read", target_kind="none",
                            expects="The open windows are said.", private=True,
                            effects=frozenset(),
                            category="desktop-app-control", rollback="", reversible="yes"),
    controls.DESCRIBE_SCREEN: _spec(
        controls.DESCRIBE_SCREEN, 1, frozenset(), run_describe_screen, verify_describe_screen, 170.0, 0,
        idempotent=True, verify_level="self_reported", method="model", target_kind="window",
        expects="The local model's description of the window in front is said.", private=True,
        effects=frozenset({"cloud_send"}),
        category="desktop-app-control", rollback="", reversible="partial"),
    # The local model reads approved files on this computer and only speaks: tier 1.
    controls.EXPLAIN: _spec(
        controls.EXPLAIN, 1, frozenset({"project"}), run_explain_architecture, verify_explain_architecture, 170.0, 0,
        idempotent=True, verify_level="self_reported", method="model", target_kind="project",
        expects="The local model's explanation of the project's architecture is said.", private=True,
        effects=frozenset({"cloud_send"}),
        category="search-information", rollback="", reversible="partial"),
    # Project files leave this computer for the Claude API: it waits for approve. Each run sends them again.
    controls.EXPLAIN_CLAUDE: _spec(
        controls.EXPLAIN_CLAUDE, 2, frozenset({"project"}), run_explain_with_claude, verify_explain_architecture, 130.0,
        0, idempotent=False, verify_level="self_reported", method="model", target_kind="project",
        expects="Claude's explanation of the project's architecture is said.", private=True,
        effects=frozenset({"cloud_send"}),
        category="search-information", rollback="", reversible="no"),
    # Minimizing "this window" makes another window the one in use, so run again it would minimize that one.
    controls.WINDOW: _spec(controls.WINDOW, 1, frozenset({"action", "window"}), run_window_control, verify_window_control,
                           10.0, 0, idempotent=False, verify_level="effect", method="subprocess", target_kind="window",
                           expects="The window is {action}d as asked.",
                           effects=frozenset({"pointer"}),
                           category="desktop-app-control", rollback="window_control", reversible="yes"),
    # Closing may lose unsaved work in programs that do not ask: it waits for approve.
    controls.CLOSE_WINDOW: _spec(controls.CLOSE_WINDOW, 2, frozenset({"window", *WINDOW_BOUND}), run_close_window,
                                 verify_close_window, 12.0, 0, idempotent=False, verify_level="effect",
                                 method="subprocess", target_kind="window",
                                 expects="The window asked about is gone from the stacking order.",
                                 effects=frozenset({"pointer"}),
                                 category="desktop-app-control", rollback="", reversible="no"),
    # Tier 1, raised to 3 by tier_for when the label sends, pays, deletes or publishes. Never repeated.
    controls.RUN_TESTS: _spec(controls.RUN_TESTS, 2, frozenset({"project"}), run_tests, verify_run_tests, 620.0, 0,
                              idempotent=False, verify_level="effect", method="subprocess", target_kind="project",
                              expects="The project's declared tests ran, and their counts and exit code are said.",
                              effects=frozenset({"file_write", "spawn"}),
                              category="filesystem", rollback="", reversible="no"),
    controls.TEST_RESULTS: _spec(controls.TEST_RESULTS, 0, frozenset(), run_test_results, verify_test_results, 5.0, 0,
                                 idempotent=True, verify_level="self_reported", method="read", target_kind="none",
                                 expects="The last test run's results are said.", private=True,
                                 effects=frozenset(),
                                 category="search-information", rollback="", reversible="yes"),
    controls.PROPOSE_CHANGE: _spec(controls.PROPOSE_CHANGE, 1, frozenset({"project", "file", "instruction"}),
                                   run_propose_change, verify_propose_change, 170.0, 0, idempotent=False,
                                   verify_level="self_reported", method="model", target_kind="project",
                                   expects="A proposed diff is kept, and no file of the project is changed.",
                                   effects=frozenset({"cloud_send", "file_write"}),
                                   category="agent-orchestration", rollback="discard_change", reversible="partial"),
    # Reads the project and asks the local model; writes only its own diff under state/patches/.
    controls.PROPOSE_FIX: _spec(controls.PROPOSE_FIX, 1, frozenset({"project"}), run_propose_fix, verify_propose_fix,
                                320.0, 0, idempotent=False, verify_level="self_reported", method="model",
                                target_kind="project",
                                expects="A proposed fix is kept as a diff, and no file of the project is changed.",
                                effects=frozenset({"cloud_send", "file_write"}),
                                category="agent-orchestration", rollback="discard_change", reversible="partial"),
    # Asks the local model for a new test file and keeps it as a proposal; writes only its own diff.
    controls.PROPOSE_TESTS: _spec(controls.PROPOSE_TESTS, 1, frozenset({"project", "file", "what"}), run_propose_tests,
                                  verify_propose_tests, 320.0, 0, idempotent=False, verify_level="self_reported",
                                  method="model", target_kind="project",
                                  expects="A proposed test file is kept as a diff, and no file of the project is "
                                          "changed.",
                                  effects=frozenset({"cloud_send", "file_write"}),
                                  category="agent-orchestration", rollback="discard_change", reversible="partial"),
    # Opens one of your home folders in Thunar; nothing in it is touched.
    controls.OPEN_FOLDER: _spec(controls.OPEN_FOLDER, 1, frozenset({"folder"}), run_open_folder, verify_open_folder,
                                15.0, 0, idempotent=False, verify_level="effect", method="subprocess",
                                target_kind="folder", expects="A file manager window shows the folder, in front.",
                                effects=frozenset({"pointer", "spawn"}),
                                category="desktop-app-control", rollback="", reversible="yes"),
    # Read only: names in Downloads, or where a file of that name is in your home folders; spoken, not logged.
    controls.RECENT_DOWNLOADS: _spec(controls.RECENT_DOWNLOADS, 0, frozenset(), run_recent_downloads,
                                     verify_recent_downloads, 10.0, 0, idempotent=True, verify_level="self_reported",
                                     method="read", target_kind="folder",
                                     expects="The newest finished downloads are said.", private=True,
                                     effects=frozenset(),
                                     category="filesystem", rollback="", reversible="yes"),
    controls.FIND_HOME_FILE: _spec(controls.FIND_HOME_FILE, 0, frozenset({"file"}), run_find_home_file,
                                   verify_find_home_file, 15.0, 0, idempotent=True, verify_level="self_reported",
                                   method="read", target_kind="none",
                                   expects="Where files named {file} are in your home folders is said.", private=True,
                                   effects=frozenset(),
                                   category="filesystem", rollback="", reversible="yes"),
    # A DuckDuckGo search limited to one research site's domain, in Firefox (voice_os.research).
    controls.SEARCH_RESEARCH: _spec(controls.SEARCH_RESEARCH, 1, frozenset({"site", "query"}), run_search_research,
                                    verify_search_research, 22.0, 0, idempotent=False, verify_level="effect",
                                    method="subprocess", target_kind="site",
                                    expects="A search of the research site for {query} is in front.",
                                    effects=frozenset({"network", "pointer", "spawn"}),
                                    category="search-information", rollback="", reversible="partial"),
    # A coding agent's panel in VS Code by its own entry point (a vscode:// address or its key); nothing is typed.
    controls.OPEN_AGENT: _spec(controls.OPEN_AGENT, 1, frozenset({"agent"}), run_open_agent, verify_open_agent,
                               20.0, 0, idempotent=False, verify_level="effect", method="subprocess",
                               target_kind="app", expects="The coding agent's panel is open in VS Code, in front.",
                               effects=frozenset({"keys", "pointer", "spawn"}),
                               category="agent-orchestration", rollback="", reversible="yes"),
    # New folders and text files only, never over anything (voice_os.makefiles); checked on disk afterwards.
    # Tier 2 since Phase 7: writing what was gathered waits for "approve" after a preview of what the file will hold.
    controls.SAVE_SUMMARY: replace(_spec(controls.SAVE_SUMMARY, 2, frozenset({"name", "where"}), run_save_summary,
                                         verify_made, 5.0, 0, idempotent=False, verify_level="effect", method="file",
                                         target_kind="folder",
                                         expects="A new file in the {where} folder holds the gathered summaries.",
                                         effects=frozenset({"file_write"}),
                                         category="filesystem", rollback="", reversible="yes"),
                                   preview=preview_save_summary),
    controls.CREATE_FOLDER: _spec(controls.CREATE_FOLDER, 1, frozenset({"name", "where"}), run_create_folder, verify_made,
                                  5.0, 0, idempotent=False, verify_level="effect", method="file", target_kind="folder",
                                  expects="A new folder named {name} exists.",
                                  effects=frozenset({"file_write"}),
                                  category="filesystem", rollback="", reversible="yes"),
    controls.CREATE_FILE: _spec(controls.CREATE_FILE, 1, frozenset({"name", "where", "text"}), run_create_file, verify_made,
                                5.0, 0, idempotent=False, verify_level="effect", method="file", target_kind="folder",
                                expects="A new file named {name} holds the dictated text.",
                                effects=frozenset({"file_write"}),
                                category="filesystem", rollback="", reversible="yes"),
    # Moves one finished download into a home folder, never over a file; waits for approve. "move it back" undoes it.
    controls.MOVE_DOWNLOAD: _spec(controls.MOVE_DOWNLOAD, 2, frozenset({"file", "to"}), run_move_download, verify_move,
                                  10.0, 0, idempotent=False, verify_level="effect", method="file", target_kind="file",
                                  expects="The same file is in your {to} folder and no longer in Downloads.",
                                  effects=frozenset({"file_write"}),
                                  category="filesystem", rollback="move_back", reversible="yes"),
    controls.MOVE_BACK: _spec(controls.MOVE_BACK, 2, frozenset(), run_move_back, verify_move_back, 10.0, 0,
                              idempotent=False, verify_level="effect", method="file", target_kind="file",
                              expects="The file moved last is back in Downloads under its old name.",
                              effects=frozenset({"file_write"}),
                              category="recovery-rollback", rollback="", reversible="yes"),
    # A new summary file in Voice OS's own state/reports (O_EXCL, mode 600), opened in Mousepad; the project is only read.
    controls.PROJECT_SUMMARY: _spec(controls.PROJECT_SUMMARY, 1, frozenset({"project"}), run_project_summary,
                                    verify_project_summary, 40.0, 0, idempotent=False, verify_level="effect",
                                    method="file", target_kind="project",
                                    expects="A new summary file of the project is saved and open in Mousepad.",
                                    effects=frozenset({"file_write", "pointer", "spawn"}),
                                    category="search-information", rollback="", reversible="yes"),
    # Opens an approved project's file in VS Code (code -g); no key is pressed in the editor.
    controls.OPEN_FILE: _spec(controls.OPEN_FILE, 1, frozenset({"project", "file", "line"}), run_open_file,
                              verify_open_file, 40.0, 0, idempotent=False, verify_level="effect", method="subprocess",
                              target_kind="project", expects="The file {file} is open in VS Code, in front.",
                              effects=frozenset({"pointer", "spawn"}),
                              category="desktop-app-control", rollback="", reversible="yes"),
    # Read-only: git status of an approved project; why its tests failed; a page's summary. Spoken, not logged.
    controls.PROJECT_CHANGES: _spec(controls.PROJECT_CHANGES, 0, frozenset({"project"}), run_project_changes,
                                    verify_project_changes, 25.0, 0, idempotent=True, verify_level="self_reported",
                                    method="read", target_kind="project",
                                    expects="The project's changed files are said.", private=True,
                                    effects=frozenset(),
                                    category="search-information", rollback="", reversible="yes"),
    controls.EXPLAIN_FAILURES: _spec(controls.EXPLAIN_FAILURES, 0, frozenset(), run_explain_failures,
                                     verify_explain_failures, 170.0, 0, idempotent=False, verify_level="self_reported",
                                     method="model", target_kind="none", expects="Why the last tests failed is said.", private=True,
                                     effects=frozenset({"cloud_send"}),
                                     category="search-information", rollback="", reversible="partial"),
    controls.EXPLAIN_FILE: _spec(controls.EXPLAIN_FILE, 0, frozenset({"project", "file"}), run_explain_file,
                                 verify_explain_file, 170.0, 0, idempotent=False, verify_level="self_reported",
                                 method="model", target_kind="window",
                                 expects="An explanation of the file open in VS Code is said.", private=True,
                                 effects=frozenset({"cloud_send"}),
                                 category="search-information", rollback="", reversible="partial"),
    controls.SUMMARIZE_PAGE: _spec(controls.SUMMARIZE_PAGE, 0, frozenset(), run_summarize_page, verify_summarize_page,
                                   170.0, 0, idempotent=False, verify_level="self_reported", method="model",
                                   target_kind="tab", expects="A summary of the page in front is said.", private=True,
                                   effects=frozenset({"clipboard", "cloud_send", "keys", "pointer"}),
                                   category="search-information", rollback="", reversible="partial"),
    # Opens, moves between or closes menus; never presses Enter, so it chooses nothing.
    controls.MENU: _spec(controls.MENU, 1, frozenset({"action", "menu"}), run_menu_key, verify_menu_key, 6.0, 0,
                         idempotent=False, verify_level="delivered", method="keys", target_kind="window",
                         expects="The menu key was pressed in the window in use.",
                         effects=frozenset({"keys", "pointer"}),
                         category="desktop-app-control", rollback="menu_key", reversible="yes"),
    # Reads the Bridge and the accessibility tree, and OCR when the window names no controls: as long as a click.
    controls.LIST_CONTROLS: _spec(controls.LIST_CONTROLS, 0, frozenset(), run_list_controls, verify_list_controls, 45.0,
                                  0, idempotent=True, verify_level="self_reported", method="read",
                                  target_kind="window", expects="The controls of the window in use are said.", private=True,
                                  effects=frozenset(),
                                  category="desktop-app-control", rollback="", reversible="yes"),
    controls.SHOW_CHANGE: _spec(controls.SHOW_CHANGE, 0, frozenset(), run_show_change, verify_show_change, 5.0, 0,
                                idempotent=True, verify_level="self_reported", method="read", target_kind="none",
                                expects="The proposed change is said.", private=True,
                                effects=frozenset(),
                                category="filesystem", rollback="", reversible="yes"),
    controls.APPLY_CHANGE: _spec(controls.APPLY_CHANGE, 2, frozenset(), run_apply_change, verify_apply_change, 640.0, 0,
                                 idempotent=False, verify_level="effect", method="file", target_kind="file",
                                 expects="The project's files match the proposed change.",
                                 effects=frozenset({"file_write", "spawn"}),
                                 category="filesystem", rollback="undo_change", reversible="partial"),
    # Undo of a change that made a file deletes it: the binder names those files ("removes"), which makes it tier 3.
    controls.UNDO_CHANGE: replace(_spec(controls.UNDO_CHANGE, 2, frozenset(), run_undo_change, verify_undo_change,
                                        10.0, 0, idempotent=False, verify_level="effect", method="file",
                                        target_kind="file", expects="The changed files match their originals again.",
                                        effects=frozenset({"file_write"}),
                                        category="recovery-rollback", rollback="apply_change", reversible="partial"),
                                  bind=bind_undo_change, tier_of=undo_tier, bound_arguments=frozenset({"removes"})),
    # Tier 2 since I-8 (it was 0): the ask names the proposed change (preview), and the binder names the proposal by
    # its id ("change"), so approve discards that proposal or nothing.
    controls.DISCARD_CHANGE: replace(_spec(controls.DISCARD_CHANGE, 2, frozenset(), run_discard_change,
                                           verify_discard_change, 5.0, 0, idempotent=True, verify_level="effect",
                                           method="file", target_kind="none",
                                           expects="The proposed change is discarded.",
                                           effects=frozenset({"file_write"}),
                                           category="approval-cancellation", rollback="", reversible="no"),
                                     preview=preview_discard_change, bind=bind_discard_change,
                                     bound_arguments=frozenset({DISCARD_BOUND})),
    controls.CLICK: _spec(
        controls.CLICK, 1, frozenset({"label", "index"}), run_click, verify_click, 45.0, 0, idempotent=False,
        verify_level="delivered", method="click", target_kind="window",
        expects="The {label} control in the window in use was clicked, and the window changed.",
        effects=frozenset({"pointer"}),
        category="desktop-app-control", rollback="", reversible="no"
    ),
    # Copying changes only the clipboard, which is the point; what was copied is counted, not logged.
    controls.COPY: _spec(controls.COPY, 1, frozenset(), run_copy_selection, verify_copy_selection, 6.0, 0,
                         idempotent=True, verify_level="effect", method="keys", target_kind="window",
                         expects="The clipboard holds the text selected in the window in use.",
                         effects=frozenset({"clipboard", "keys", "pointer"}),
                         category="clipboard", rollback="", reversible="no"),
    controls.RECALL: _spec(controls.RECALL, 0, frozenset(), run_recall, verify_recall, 4.0, 0, idempotent=True,
                           verify_level="self_reported", method="read", target_kind="none",
                           expects="The last finished actions are said.",
                           effects=frozenset(),
                           category="persistent-memory", rollback="", reversible="yes"),
    # Only folders in config/approved-roots.txt; a new VS Code window needs memory, checked first. Idempotent: a window
    # that shows the project is brought forward instead of opening another.
    controls.OPEN_PROJECT: _spec(
        controls.OPEN_PROJECT, 1, frozenset({"project"}), run_open_project, verify_open_project, 40.0, 0,
        idempotent=True, verify_level="effect", method="subprocess", target_kind="project",
        expects="VS Code shows the project, in front.",
        effects=frozenset({"pointer", "spawn"}),
        category="desktop-app-control", rollback="", reversible="yes"
    ),
    controls.OWN_REPO: _spec(controls.OWN_REPO, 1, frozenset({"name"}), run_open_own_repository, verify_own_repository,
                             50.0, 0, idempotent=True, verify_level="effect", method="keys", target_kind="tab",
                             expects="The GitHub page of your repository {name} is in front.",
                             effects=frozenset({"clipboard", "keys", "network", "pointer", "type"}),
                             category="browser-navigation", rollback="page_control", reversible="yes"),
    controls.OWN_REPOS: _spec(controls.OWN_REPOS, 1, frozenset(), run_open_own_repositories, verify_own_repositories,
                              25.0, 0, idempotent=True, verify_level="effect", method="keys", target_kind="tab",
                              expects="The list of your GitHub repositories is in front.",
                              effects=frozenset({"clipboard", "keys", "network", "pointer", "type"}),
                              category="browser-navigation", rollback="page_control", reversible="yes"),
    # Enter in a dictated chat box sends it, so it is tier 3 and needs "approve submit".
    # Pressing Enter twice could send twice: these are never retried, whatever the retry limit says.
    # An allowlisted argument list in the approved project; tier from the command's rule (0 read, 1 open, 2 build/run).
    RUN_COMMAND: _spec(RUN_COMMAND, 0, frozenset({"project", "line"}), run_command, verify_run_command, 920.0, 0,
                       idempotent=False, verify_level="effect", method="subprocess", target_kind="project",
                       expects="The command ran in the approved project and its exit code is known.",
                       effects=frozenset({"file_write", "network", "spawn"}),
                       category="filesystem", rollback="", reversible="partial"),
    READ_REPORT: _spec(READ_REPORT, 0, frozenset(), run_read_report, verify_read_report, 3.0, 0, idempotent=True,
                       verify_level="self_reported", method="read", target_kind="none", expects="The report is said.",
                       # I-7: it says the page summaries, which summarize_page keeps private: the audit keeps a length.
                       private=True,
                       effects=frozenset(),
                       category="search-information", rollback="", reversible="yes"),
    SAVE_REPORT: _spec(SAVE_REPORT, 1, frozenset(), run_save_report, verify_save_report, 5.0, 0, idempotent=False,
                       verify_level="effect", method="file", target_kind="none",
                       expects="The report is saved in Voice OS's own folder.",
                       effects=frozenset({"file_write"}),
                       category="filesystem", rollback="", reversible="yes"),
    # The argument is the digest of the words (dictation.words_digest), never the words: the ask says them (preview),
    # and words changed while it waits change the preview, so the approval no longer matches.
    "send_message": replace(_spec("send_message", 3, frozenset({"message"}), run_send_message, verify_send_message,
                                  8.0, 0, idempotent=False, verify_level="effect", method="keys", target_kind="window",
                                  expects="The message box was read back empty after one Enter.",
                                  effects=frozenset({"clipboard", "cloud_send", "keys", "type"}),
                                  category="email-communication", rollback="", reversible="no"),
                            preview=preview_send_message),
    "submit_form": replace(_spec("submit_form", 3, frozenset({"message"}), run_submit_form, verify_submit_form, 12.0,
                                 0, idempotent=False, verify_level="effect", method="keys", target_kind="tab",
                                 expects="The page changed after one Enter in the proven field.",
                                 effects=frozenset({"keys", "network"}),
                                 category="browser-interaction", rollback="", reversible="no"),
                           preview=preview_submit_form),
}
# Capability packs (voice_os.packs): tier, argument check, run, verify and the contract are each pack module's own.
CAPABILITIES.update(packs.capabilities())

# Result destinations come from the browser report, before the tier is computed.
from voice_os.pagecontrol import bind_pick_result, pick_tier  # noqa: E402

CAPABILITIES[controls.PICK] = replace(CAPABILITIES[controls.PICK], bind=bind_pick_result,
                                    tier_of=pick_tier, bound_arguments=frozenset({"destination"}))
# A click's window is observed before its tier is computed: a confirming label carries the dialog's words.
CAPABILITIES[controls.CLICK] = replace(CAPABILITIES[controls.CLICK], bind=bind_click_context,
                                       bound_arguments=frozenset({"context", "control"}))

# Project files and screen words go where config/agent.txt's chain would send them now (voice_os.llm.route_label),
# bound before the tier is computed: a cloud route is tier 2, as the same files sent to Claude are (explain_with_claude),
# and the question names the provider. The binder always writes the route it finds, so a step that names its own
# route (a model's plan) cannot lower its tier. The purpose is the chain's route each one asks (voice_os.report).
from voice_os.llm import route_label  # noqa: E402

ROUTED = {controls.EXPLAIN: "", controls.EXPLAIN_FILE: "code", controls.EXPLAIN_FAILURES: "code",
          controls.PROPOSE_CHANGE: "change", controls.PROPOSE_FIX: "change", controls.PROPOSE_TESTS: "change",
          controls.DESCRIBE_SCREEN: ""}


def _route_binder(name: str) -> Callable[[dict[str, str], Any], str]:
    def bind(arguments: dict[str, str], ctx: Any) -> str:
        from voice_os.report import load_settings

        # Screen words may go to a cloud model only while cloud_screen_text says yes, project files only while
        # cloud_files does, read now (GATE-2 fix round 1, H-3).
        settings = load_settings()
        allowed = settings.cloud_screen_text if name == controls.DESCRIBE_SCREEN else settings.cloud_files
        arguments["route"] = route_label(getattr(ctx, "local_model", None), ROUTED[name], allowed)
        return ""

    return bind


from voice_os.cloudsend import route_tier  # noqa: E402  (also SENDS' tier; registry.route_tier stays)


for _name in ROUTED:
    CAPABILITIES[_name] = replace(CAPABILITIES[_name], bind=_route_binder(_name), tier_of=route_tier,
                                  bound_arguments=frozenset({"route"}))
# Claude has no local route: with cloud_files no, "explain with claude" says so before approve is asked (L-4).
CAPABILITIES[controls.EXPLAIN_CLAUDE] = replace(CAPABILITIES[controls.EXPLAIN_CLAUDE], bind=bind_explain_with_claude)

# I-3 (Ahmad, 2026-11-16: "Normalize equivalent UI and keyboard operations"; docs/gios/phase-c/I3_EQUIVALENT_TIERS.md):
# "close this tab" presses Ctrl+W, which is tier 2 said as keys (keyactions._CHANGES), and on the last tab it closes
# the window (close_window, tier 2), so it is tier 2 too. The other page actions keep tier 1.
CAPABILITIES[controls.PAGE] = replace(CAPABILITIES[controls.PAGE],
                                      tier_of=lambda arguments: 2 if arguments.get("action") == "close_tab" else 1)

# I-4 (Ahmad, 2026-11-16: "Bind execution to the exact approved project"; docs/gios/phase-c/I4_PROJECT_BINDING.md): a
# fix is proposed only for the project its step is bound to, refused before any question when the last test run is
# another project's (voice_os.fixes.project_problem; the handler checks again when it runs).
from voice_os.fixes import fix_binder  # noqa: E402

CAPABILITIES[controls.PROPOSE_FIX] = replace(CAPABILITIES[controls.PROPOSE_FIX],
                                             bind=fix_binder(_route_binder(controls.PROPOSE_FIX)))


# I-1 (Ahmad, 2026-11-16: "Ask every time"; docs/gios/phase-c/I1_CLOUD_DISCLOSURE.md): the person's words and a page's
# text go to a cloud model only after a question that names the models and says what is sent (voice_os.cloudsend).
# The packs bind their own (choose, folderpick, remember); summarize_page is a control, bound here.
from voice_os.cloudsend import BOUND as SENDS_BOUND, sends_binder  # noqa: E402

CAPABILITIES[controls.SUMMARIZE_PAGE] = replace(CAPABILITIES[controls.SUMMARIZE_PAGE],
                                                bind=sends_binder(controls.SUMMARIZE_PAGE), tier_of=route_tier,
                                                bound_arguments=SENDS_BOUND)
