"""Allowlisted capabilities. A name that is not here cannot run."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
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
from voice_os.apps import App, _candidates, focus_or_launch, resolve_app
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
from voice_os.assistant import run_explain_architecture, run_explain_with_claude, verify_explain_architecture
from voice_os.windows import BOUND as WINDOW_BOUND
from voice_os.windows import bound_ok, run_close_window, run_window_control, verify_close_window, verify_window_control
from voice_os.projects import (
    open_repo_of_this_command,
    run_open_project,
    verify_open_project,
    window_for_recent_repo,
)
from voice_os.clicks import run_click, tier_for_label, verify_click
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
    run_apply_change,
    run_discard_change,
    run_propose_change,
    run_show_change,
    run_undo_change,
    verify_apply_change,
    verify_discard_change,
    verify_propose_change,
    verify_show_change,
    verify_undo_change,
)
from voice_os.copying import run_copy_selection, verify_copy_selection
from voice_os.recall import run_recall, verify_recall
from voice_os.dictation import (
    PANEL_TITLE,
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
# YouTube result numbers that can be picked: the first ten results, or the last one seen.
PICK_INDEXES = frozenset({str(number) for number in range(1, 11)} | {"last"})


@dataclass(frozen=True)
class Capability:
    name: str
    tier: int
    timeout_s: float
    retry_limit: int
    idempotent: bool
    arguments: frozenset[str]
    run: Callable[[dict[str, str], Any], str]
    verify: Callable[[dict[str, str], Any, str], tuple[bool, str]]
    # What the step will do, shown before its approval is asked (Phase 7: a preview before writing a file):
    # (sentence, ready). Not ready: nothing would be done, so the approval is not asked and the sentence is said.
    preview: Callable[[dict[str, str], Any], tuple[str, bool]] | None = None
    # Phase 8 capability contract: target kind, method, verification model and expected outcome.
    target_kind: str = "none"
    method: str = "run"
    verify_level: str = "effect"
    expects: str = "the action has the expected effect"
    bind: Callable[[dict[str, str], Any], str] | None = None
    goal: Callable[[dict[str, str]], str] | None = None
    valid: Callable[[dict[str, str]], bool] | None = None
    private: bool = False


def validate(capability: Capability, arguments: dict[str, Any]) -> str | None:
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
    packed = packs.capabilities().get(name)
    if packed is not None:
        return packed.valid({key: str(value) for key, value in arguments.items()})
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
        return arguments.get("index") in PICK_INDEXES
    if name == controls.SYSTEM:
        return arguments.get("topic") in controls.SYSTEM_TOPICS
    if name == controls.CLICK:
        label = str(arguments.get("label", ""))
        return (
            set(arguments) == {"label", "index"}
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
        return max(capability.tier, tier_for_label(str(arguments.get("label", ""))))
    if name == RUN_COMMAND:
        return command_tier(str(arguments.get("line", "")))
    packed = packs.capabilities().get(name)
    if packed is not None and packed.tier_of is not None:
        return max(capability.tier, packed.tier_of({key: str(value) for key, value in arguments.items()}))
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
    if active is not None and (active.title or "") == PANEL_TITLE:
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


def _target_kind_for(arguments: frozenset[str]) -> str:
    if "app" in arguments:
        return "app"
    if "site" in arguments:
        return "site"
    if "project" in arguments:
        return "project"
    if "path" in arguments or "file" in arguments or "folder" in arguments:
        return "file"
    if "window" in arguments:
        return "window"
    if "agent" in arguments:
        return "job"
    return "none"


def _method_for(name: str) -> str:
    if name.startswith("focus_") or name == "focus_application":
        return "focus"
    if name.startswith("launch_") or name == "launch_application":
        return "launch"
    if name.startswith("search_"):
        return "search"
    if name.startswith("read_") or name == "inspect_active_window":
        return "read"
    if name.startswith("plan_") or name.startswith("explain_"):
        return "describe"
    return "run"


def _spec(
    name: str,
    tier: int,
    arguments: frozenset[str],
    run: Callable[[dict[str, str], Any], str],
    verify: Callable[[dict[str, str], Any, str], tuple[bool, str]],
    timeout_s: float,
    retry_limit: int,
    *,
    idempotent: bool = True,
    target_kind: str | None = None,
    method: str | None = None,
    verify_level: str = "effect",
    expects: str = "the action has the expected effect",
    bind: Callable[[dict[str, str], Any], str] | None = None,
    goal: Callable[[dict[str, str]], str] | None = None,
    valid: Callable[[dict[str, str]], bool] | None = None,
    preview: Callable[[dict[str, str], Any], tuple[str, bool]] | None = None,
    private: bool = False,
) -> Capability:
    return Capability(
        name=name,
        tier=tier,
        timeout_s=timeout_s,
        retry_limit=retry_limit,
        idempotent=idempotent,
        arguments=arguments,
        run=run,
        verify=verify,
        preview=preview,
        target_kind=target_kind or _target_kind_for(arguments),
        method=method or _method_for(name),
        verify_level=verify_level,
        expects=expects,
        bind=bind or (lambda _arguments, _ctx: ""),
        goal=goal or (lambda _arguments: name.replace("_", " ")),
        valid=valid or (lambda _arguments: True),
        private=private,
    )


CAPABILITIES: dict[str, Capability] = {
    # The ceiling covers Firefox's 30 second cold start; other apps answer within 8.
    "launch_application": _spec(
        "launch_application",
        1,
        frozenset({"app"}),
        run_launch,
        verify_window,
        40.0,
        1,
        target_kind="app",
        method="launch",
        expects="the app is open and active",
    ),
    "focus_application": _spec(
        "focus_application",
        1,
        frozenset({"app"}),
        run_focus,
        verify_window,
        8.0,
        1,
        target_kind="app",
        method="focus",
        expects="the app is open and active",
    ),
    "inspect_active_window": _spec(
        "inspect_active_window",
        0,
        frozenset(),
        run_inspect,
        verify_inspect,
        2.0,
        0,
        target_kind="window",
        method="read",
        expects="the active window title is reported",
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
        "open_site", 1, frozenset({"site"}), run_open_site, verify_open_site, 22.0, 0
    ),
    "search_web": _spec(
        "search_web", 1, frozenset({"query"}), run_search_web, verify_search_web, 22.0, 0
    ),
    "search_github": _spec(
        "search_github",
        1,
        frozenset({"query", "kind"}),
        run_search_github,
        verify_search_github,
        22.0,
        0,
    ),
    "search_maps": _spec(
        "search_maps", 1, frozenset({"query"}), run_search_maps, verify_search_maps, 22.0, 0
    ),
    "search_site": _spec(
        "search_site",
        1,
        frozenset({"site", "kind", "query"}),
        run_search_site,
        verify_search_site,
        22.0,
        0,
    ),
    "open_library": _spec(
        "open_library", 1, frozenset({"page"}), run_open_library, verify_open_library, 22.0, 0
    ),
    "open_section": _spec(
        "open_section",
        1,
        frozenset({"site", "section"}),
        run_open_section,
        verify_open_section,
        22.0,
        0,
    ),
    controls.PAGE: _spec(
        controls.PAGE, 1, frozenset({"action"}), run_page_control, verify_page_control, 10.0, 0
    ),
    controls.MEDIA: _spec(
        controls.MEDIA, 1, frozenset({"action"}), run_media_control, verify_media_control, 8.0, 0
    ),
    controls.SEEK: _spec(
        controls.SEEK, 1, frozenset({"seconds"}), run_media_seek, verify_media_seek, 6.0, 0
    ),
    controls.PLAYING: _spec(
        controls.PLAYING, 0, frozenset(), run_media_status, verify_media_status, 4.0, 0
    ),
    controls.VOLUME: _spec(
        controls.VOLUME, 1, frozenset({"change"}), run_set_volume, verify_set_volume, 4.0, 0
    ),
    controls.LOUDNESS: _spec(
        controls.LOUDNESS, 0, frozenset(), run_volume_status, verify_volume_status, 3.0, 0
    ),
    controls.PICK: _spec(
        controls.PICK, 1, frozenset({"index"}), run_pick_anywhere, verify_pick_anywhere, 30.0, 0
    ),
    controls.RESULTS: _spec(
        controls.RESULTS, 0, frozenset(), run_list_results, verify_list_results, 20.0, 0
    ),
    controls.SYSTEM: _spec(
        controls.SYSTEM, 0, frozenset({"topic"}), run_system_status, verify_system_status, 6.0, 0
    ),
    controls.READ_PAGE: _spec(controls.READ_PAGE, 0, frozenset(), run_read_page, verify_read_page, 20.0, 0),
    controls.READ_SELECTION: _spec(
        controls.READ_SELECTION, 0, frozenset(), run_read_selection, verify_read_selection, 4.0, 0
    ),
    controls.FIND_TEXT: _spec(controls.FIND_TEXT, 1, frozenset({"text"}), run_find_on_page, verify_find_on_page, 20.0, 0),
    controls.SWITCH_TAB: _spec(controls.SWITCH_TAB, 1, frozenset({"name"}), run_switch_tab, verify_switch_tab, 40.0, 0),
    controls.OPEN_REPO: _spec(controls.OPEN_REPO, 1, frozenset({"name"}), run_open_repository, verify_repository, 30.0, 0),
    controls.FIND_REPO: _spec(controls.FIND_REPO, 1, frozenset({"name"}), run_find_repository, verify_repository, 45.0, 0),
    controls.OPEN_README: _spec(controls.OPEN_README, 1, frozenset(), run_open_readme, verify_open_readme, 30.0, 0),
    # Screen awareness reads the front window; what it reads is spoken, not logged.
    controls.SCREEN: _spec(controls.SCREEN, 0, frozenset(), run_screen_report, verify_screen_report, 40.0, 0),
    controls.WINDOWS: _spec(controls.WINDOWS, 0, frozenset(), run_list_windows, verify_list_windows, 10.0, 0),
    controls.DESCRIBE_SCREEN: _spec(
        controls.DESCRIBE_SCREEN, 1, frozenset(), run_describe_screen, verify_describe_screen, 170.0, 0
    ),
    # The local model reads approved files on this computer and only speaks: tier 1.
    controls.EXPLAIN: _spec(
        controls.EXPLAIN, 1, frozenset({"project"}), run_explain_architecture, verify_explain_architecture, 170.0, 0
    ),
    # Project files leave this computer for the Claude API: it waits for approve.
    controls.EXPLAIN_CLAUDE: _spec(
        controls.EXPLAIN_CLAUDE, 2, frozenset({"project"}), run_explain_with_claude, verify_explain_architecture, 130.0, 0
    ),
    controls.WINDOW: _spec(controls.WINDOW, 1, frozenset({"action", "window"}), run_window_control, verify_window_control, 10.0, 0),
    # Closing may lose unsaved work in programs that do not ask: it waits for approve.
    controls.CLOSE_WINDOW: _spec(controls.CLOSE_WINDOW, 2, frozenset({"window", *WINDOW_BOUND}), run_close_window,
                                 verify_close_window, 12.0, 0),
    # Tier 1, raised to 3 by tier_for when the label sends, pays, deletes or publishes. Never repeated.
    controls.RUN_TESTS: _spec(controls.RUN_TESTS, 2, frozenset({"project"}), run_tests, verify_run_tests, 620.0, 0, idempotent=False),
    controls.TEST_RESULTS: _spec(controls.TEST_RESULTS, 0, frozenset(), run_test_results, verify_test_results, 5.0, 0),
    controls.PROPOSE_CHANGE: _spec(controls.PROPOSE_CHANGE, 1, frozenset({"project", "file", "instruction"}),
                                   run_propose_change, verify_propose_change, 170.0, 0, idempotent=False),
    # Reads the project and asks the local model; writes only its own diff under state/patches/.
    controls.PROPOSE_FIX: _spec(controls.PROPOSE_FIX, 1, frozenset({"project"}), run_propose_fix, verify_propose_fix,
                                320.0, 0, idempotent=False),
    # Asks the local model for a new test file and keeps it as a proposal; writes only its own diff.
    controls.PROPOSE_TESTS: _spec(controls.PROPOSE_TESTS, 1, frozenset({"project", "file", "what"}), run_propose_tests,
                                  verify_propose_tests, 320.0, 0, idempotent=False),
    # Opens one of your home folders in Thunar; nothing in it is touched.
    controls.OPEN_FOLDER: _spec(controls.OPEN_FOLDER, 1, frozenset({"folder"}), run_open_folder, verify_open_folder,
                                15.0, 0, idempotent=False),
    # Read only: names in Downloads, or where a file of that name is in your home folders; spoken, not logged.
    controls.RECENT_DOWNLOADS: _spec(controls.RECENT_DOWNLOADS, 0, frozenset(), run_recent_downloads,
                                     verify_recent_downloads, 10.0, 0),
    controls.FIND_HOME_FILE: _spec(controls.FIND_HOME_FILE, 0, frozenset({"file"}), run_find_home_file,
                                   verify_find_home_file, 15.0, 0),
    # A DuckDuckGo search limited to one research site's domain, in Firefox (voice_os.research).
    controls.SEARCH_RESEARCH: _spec(controls.SEARCH_RESEARCH, 1, frozenset({"site", "query"}), run_search_research,
                                    verify_search_research, 22.0, 0),
    # A coding agent's panel in VS Code by its own entry point (a vscode:// address or its key); nothing is typed.
    controls.OPEN_AGENT: _spec(controls.OPEN_AGENT, 1, frozenset({"agent"}), run_open_agent, verify_open_agent,
                               20.0, 0, idempotent=False),
    # New folders and text files only, never over anything (voice_os.makefiles); checked on disk afterwards.
    # Tier 2 since Phase 7: writing what was gathered waits for "approve" after a preview of what the file will hold.
    controls.SAVE_SUMMARY: replace(_spec(controls.SAVE_SUMMARY, 2, frozenset({"name", "where"}), run_save_summary,
                                         verify_made, 5.0, 0, idempotent=False), preview=preview_save_summary),
    controls.CREATE_FOLDER: _spec(controls.CREATE_FOLDER, 1, frozenset({"name", "where"}), run_create_folder, verify_made,
                                  5.0, 0, idempotent=False),
    controls.CREATE_FILE: _spec(controls.CREATE_FILE, 1, frozenset({"name", "where", "text"}), run_create_file, verify_made,
                                5.0, 0, idempotent=False),
    # Moves one finished download into a home folder, never over a file; waits for approve. "move it back" undoes it.
    controls.MOVE_DOWNLOAD: _spec(controls.MOVE_DOWNLOAD, 2, frozenset({"file", "to"}), run_move_download, verify_move,
                                  10.0, 0, idempotent=False),
    controls.MOVE_BACK: _spec(controls.MOVE_BACK, 2, frozenset(), run_move_back, verify_move_back, 10.0, 0,
                              idempotent=False),
    # A new summary file in Voice OS's own state/reports (O_EXCL, mode 600), opened in Mousepad; the project is only read.
    controls.PROJECT_SUMMARY: _spec(controls.PROJECT_SUMMARY, 1, frozenset({"project"}), run_project_summary,
                                    verify_project_summary, 40.0, 0, idempotent=False),
    # Opens an approved project's file in VS Code (code -g); no key is pressed in the editor.
    controls.OPEN_FILE: _spec(controls.OPEN_FILE, 1, frozenset({"project", "file", "line"}), run_open_file,
                              verify_open_file, 40.0, 0, idempotent=False),
    # Read-only: git status of an approved project; why its tests failed; a page's summary. Spoken, not logged.
    controls.PROJECT_CHANGES: _spec(controls.PROJECT_CHANGES, 0, frozenset({"project"}), run_project_changes,
                                    verify_project_changes, 25.0, 0),
    controls.EXPLAIN_FAILURES: _spec(controls.EXPLAIN_FAILURES, 0, frozenset(), run_explain_failures,
                                     verify_explain_failures, 170.0, 0, idempotent=False),
    controls.EXPLAIN_FILE: _spec(controls.EXPLAIN_FILE, 0, frozenset({"project", "file"}), run_explain_file,
                                 verify_explain_file, 170.0, 0, idempotent=False),
    controls.SUMMARIZE_PAGE: _spec(controls.SUMMARIZE_PAGE, 0, frozenset(), run_summarize_page, verify_summarize_page,
                                   170.0, 0, idempotent=False),
    # Opens, moves between or closes menus; never presses Enter, so it chooses nothing.
    controls.MENU: _spec(controls.MENU, 1, frozenset({"action", "menu"}), run_menu_key, verify_menu_key, 6.0, 0,
                         idempotent=False),
    # Reads the Bridge and the accessibility tree, and OCR when the window names no controls: as long as a click.
    controls.LIST_CONTROLS: _spec(controls.LIST_CONTROLS, 0, frozenset(), run_list_controls, verify_list_controls, 45.0,
                                  0),
    controls.SHOW_CHANGE: _spec(controls.SHOW_CHANGE, 0, frozenset(), run_show_change, verify_show_change, 5.0, 0),
    controls.APPLY_CHANGE: _spec(controls.APPLY_CHANGE, 2, frozenset(), run_apply_change, verify_apply_change, 640.0, 0,
                                 idempotent=False),
    controls.UNDO_CHANGE: _spec(controls.UNDO_CHANGE, 2, frozenset(), run_undo_change, verify_undo_change, 10.0, 0,
                                idempotent=False),
    controls.DISCARD_CHANGE: _spec(controls.DISCARD_CHANGE, 0, frozenset(), run_discard_change, verify_discard_change, 5.0, 0),
    controls.CLICK: _spec(
        controls.CLICK, 1, frozenset({"label", "index"}), run_click, verify_click, 45.0, 0, idempotent=False
    ),
    # Copying changes only the clipboard, which is the point; what was copied is counted, not logged.
    controls.COPY: _spec(controls.COPY, 1, frozenset(), run_copy_selection, verify_copy_selection, 6.0, 0),
    controls.RECALL: _spec(controls.RECALL, 0, frozenset(), run_recall, verify_recall, 4.0, 0),
    # Only folders in config/approved-roots.txt; a new VS Code window needs memory, checked first.
    controls.OPEN_PROJECT: _spec(
        controls.OPEN_PROJECT, 1, frozenset({"project"}), run_open_project, verify_open_project, 40.0, 0
    ),
    controls.OWN_REPO: _spec(controls.OWN_REPO, 1, frozenset({"name"}), run_open_own_repository, verify_own_repository, 50.0, 0),
    controls.OWN_REPOS: _spec(controls.OWN_REPOS, 1, frozenset(), run_open_own_repositories, verify_own_repositories, 25.0, 0),
    # Enter in a dictated chat box sends it, so it is tier 3 and needs "approve submit".
    # Pressing Enter twice could send twice: these are never retried, whatever the retry limit says.
    # An allowlisted argument list in the approved project; tier from the command's rule (0 read, 1 open, 2 build/run).
    RUN_COMMAND: _spec(RUN_COMMAND, 0, frozenset({"project", "line"}), run_command, verify_run_command, 920.0, 0,
                       idempotent=False),
    READ_REPORT: _spec(READ_REPORT, 0, frozenset(), run_read_report, verify_read_report, 3.0, 0),
    SAVE_REPORT: _spec(SAVE_REPORT, 1, frozenset(), run_save_report, verify_save_report, 5.0, 0, idempotent=False),
    "send_message": _spec("send_message", 3, frozenset(), run_send_message, verify_send_message, 8.0, 0, idempotent=False),
    "submit_form": _spec("submit_form", 3, frozenset(), run_submit_form, verify_submit_form, 12.0, 0, idempotent=False),
}
# Capability packs (voice_os.packs): tier, argument check, run and verify are each pack module's own code.
CAPABILITIES.update({
    packed.name: _spec(packed.name, packed.tier, packed.arguments, packed.run, packed.verify, packed.timeout_s,
                       packed.retry_limit, idempotent=packed.idempotent)
    for packed in packs.capabilities().values()
})
