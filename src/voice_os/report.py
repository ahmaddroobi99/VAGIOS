"""Summaries read aloud, collected into a report, and the agent's sharing settings.

"summarize this page" (voice_os.codehelp) uses the agent model when one is set
and keeps each summary in this session's report; "read the report" says them
again and "save the report" writes them to state/reports/ (mode 600).

What may leave this computer when the agent model is a cloud provider is set
in config/agent.txt, one "<name> <value>" per line:

    autonomy auto              auto: steps of tier 0-1 run without asking; plan: ask before each model plan
    cloud_page_text yes        page text for "summarize this page"
    cloud_command_output yes   scrubbed output of allowlisted developer commands, for the autopilot
    cloud_screen_text no       OCR text of the front window, for the autopilot (titles are always shared),
                               "describe my screen" (after approve) and drafts to rewrite
    cloud_choice_text no       the options a list shows ("choose for me": names and descriptions), for picking one;
                               when no, only your own words about what you like go to the model (voice_os.options)
    cloud_files yes            project files for explanations, code changes and new tests, each after approve
    providers openrouter groq gemini devdigest cerebras openrouter-free   ("providers local": the local model only)
    route plan groq gemini     one kind of request (plan, check, summary, code) asks these providers in this order
    spend_cap openrouter 0.5   at most this much a day at one provider (dollars; credits for devdigest); no line, no cap

A route reorders or narrows the providers line and never adds a provider to it, so what may leave this
computer is still decided by that line; "providers local" keeps every route local too. The local model is
last on every route ("route code local": code on this computer only).

With a local model everything stays on this computer and these switches do
not apply.

The file is read when each request is decided (voice_os.llm.listed), so removing a provider takes effect at once
and adding one waits for a restart; it fails closed: a cloud switch with any other value than yes, no, true,
false, on or off reads no, a bare providers line reads local, and a file that cannot be read is CLOSED.
"""

from __future__ import annotations

import math
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.paths import ROOT, STATE, open_private, private_dir
from voice_os.authgate import require

AGENT_FILE = ROOT / "config" / "agent.txt"
REPORTS = STATE / "reports"
# The kinds of model request a "route" line may name: autopilot plans and decisions, the check of what was done,
# page summaries, code (explanations of files and test failures) and change (code changes, fixes, new tests; with no
# "change" route they ask the "code" route). The usage log records one of these words.
PURPOSES = ("plan", "check", "summary", "code", "change")
READ_REPORT = "read_report"
# "spend_cap <provider> <amount>" (detailed-b LLM-004): at most this much a day at one provider; no line, no cap.
SPEND_CAP = "spend_cap"
SAVE_REPORT = "save_report"


@dataclass(frozen=True)
class AgentSettings:
    autonomy: str = "auto"
    cloud_page_text: bool = True
    cloud_command_output: bool = True
    cloud_screen_text: bool = False
    # The items of the list "choose for me" picks from (extension names and descriptions, theme names)?
    cloud_choice_text: bool = False
    # Project files (explanations, code changes, tests written): may they go to a cloud model?
    cloud_files: bool = True
    providers: tuple[str, ...] = ("openrouter", "groq", "gemini", "devdigest", "cerebras", "openrouter-free", "openrouter-pro")
    # (purpose, providers) from "route <purpose> <provider> ..." lines, in the order of PURPOSES.
    routes: tuple[tuple[str, tuple[str, ...]], ...] = ()
    # (provider, amount) from "spend_cap <provider> <amount>" lines (detailed-b LLM-004): what the provider may cost in
    # a day, in dollars of its own reported cost (credits for devdigest); voice_os.llm.CloudModel.capped checks it.
    spend_caps: tuple[tuple[str, float], ...] = ()


# The switches that say what may go to a cloud model (voice_os.consent reads them for every request).
SWITCHES = ("cloud_page_text", "cloud_command_output", "cloud_screen_text", "cloud_choice_text", "cloud_files")
# What config/agent.txt consents to when it cannot be read (GATE-2 fix round 1, L-2): nothing leaves this computer.
CLOSED = AgentSettings(cloud_page_text=False, cloud_command_output=False, cloud_screen_text=False,
                       cloud_choice_text=False, cloud_files=False, providers=("local",))


# Every setting config/agent.txt may hold, and where each is read (fix round 3, the consent re-check 2's R2-2): the
# sharing settings and autonomy here (load_settings), the motion settings in voice_os.motion.load_motion, page_fetch in
# voice_os.webresults.fetch_allowed. The file is read strictly: a line whose first word is none of them, once "-" is
# read as "_" and a ":" or "=" after the name as the space it stands for, reads CLOSED; so does a route line whose
# purpose is not one of PURPOSES (a plural, a colon), or that names no provider; so does a spend_cap line that is not
# "spend_cap <provider> <amount>" (_spend_cap). settings_problem names the line.
KNOWN_SETTINGS = frozenset({*SWITCHES, "providers", "route", "autonomy", "animate", "glide_ms", "typing_delay_ms",
                            "scroll_delay_ms", "page_fetch", "effect_guard",
                            "spend_cap"})  # one line per provider, read into AgentSettings.spend_caps (_spend_cap)


def setting_line(line: str) -> list[str]:
    """One line of config/agent.txt as its words, case folded, without its comment, the setting's name normalised: "-"
    read as "_", and a ":" or "=" after the name (``cloud-page-text: no``, ``glide_ms=320``) as the space it stands for.
    A route line keeps its words as written, so a colon in it is seen (``_unreadable``)."""
    words = [word.casefold() for word in line.split("#", 1)[0].split()]
    if not words or words[0].partition(":")[0].partition("=")[0].replace("-", "_") == "route":
        return words  # a route line as written: a ":" or "=" anywhere in it is seen (_unreadable)
    head, rest = words[0], words[1:]
    for mark in (":", "="):
        if mark in head:
            head, _, after = head.partition(mark)
            rest = [after, *rest] if after else rest
    if rest and rest[0] in {":", "="}:
        rest = rest[1:]
    head = head.replace("-", "_")
    return [head, *rest] if head else rest


def _unreadable(words: list[str]) -> bool:
    """A line strict reading refuses: a name that is no setting, or a route line that is not "route <purpose>
    <provider> …" with a purpose from PURPOSES and nothing else in it but provider names."""
    if not words:
        return False
    if words[0] == "effect_guard":  # its one value, or the line is said (SEC-3: a typo never turns the guard off)
        return words[1:] not in (["off"], ["observe"], ["enforce"])
    if words[0] != "route":
        return words[0] not in KNOWN_SETTINGS or (words[0] == SPEND_CAP and _spend_cap(words) is None)
    return len(words) < 3 or words[1] not in PURPOSES or any(mark in word for word in words for mark in ":=")


def settings_problem(path: Path = AGENT_FILE) -> str:
    """Why config/agent.txt consents to nothing (``load_settings`` reads it CLOSED), for ``voice-os check`` and the
    window's start-up log; "" when it is read as written."""
    return _read(path)[1]


def load_settings(path: Path = AGENT_FILE) -> AgentSettings:
    """Settings from config/agent.txt; unknown names and bad values keep the defaults, except where they are the
    person's consent to send (GATE-2 fix round 1, L-2): a cloud switch whose value is not yes, no, true, false, on or
    off reads "no", a bare providers line reads "local", and a file that cannot be read sends nothing (CLOSED). Fix
    round 2, decided for Ahmad to confirm under his "require existing valid authorization" and "fail closed": a missing
    file reads CLOSED too. Fix round 3: the file is read strictly (KNOWN_SETTINGS), and a line it cannot read makes the
    whole file read CLOSED (``settings_problem`` says which)."""
    return _read(path)[0]


def _spend_cap(words: list[str]) -> tuple[str, float] | None:
    """A "spend_cap <provider> <amount>" line as (provider, amount): the name of one of voice_os.llm.PROVIDERS and a
    finite amount of 0 or more; None for any other line, which the strict reader refuses (``_unreadable``: CLOSED).
    A mistyped provider is refused, not dropped: it would leave the provider meant without its cap."""
    from voice_os.llm import PROVIDERS  # here: voice_os.llm imports this module

    if len(words) != 3 or words[1] not in {provider.name for provider in PROVIDERS}:
        return None
    try:
        amount = float(words[2])
    except ValueError:
        return None
    return (words[1], amount) if math.isfinite(amount) and amount >= 0 else None


def _read(path: Path) -> tuple[AgentSettings, str]:
    name = "config/agent.txt" if path == AGENT_FILE else str(path)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return CLOSED, f"{name} is missing, so nothing leaves this computer."
    except (OSError, UnicodeError):
        return CLOSED, f"{name} cannot be read, so nothing leaves this computer."
    values: dict[str, list[str]] = {}
    routes: dict[str, tuple[str, ...]] = {}
    caps: dict[str, float] = {}
    for number, line in enumerate(lines, 1):
        parts = setting_line(line)
        if _unreadable(parts):
            return CLOSED, (f"{name} line {number} ({line.strip()[:60]!r}) is not a setting I can read, so nothing "
                            "leaves this computer.")
        cap = _spend_cap(parts) if parts and parts[0] == SPEND_CAP else None
        if cap is not None:
            caps[cap[0]] = cap[1]  # one per provider; a later line for the same provider replaces an earlier one
        elif len(parts) >= 3 and parts[0] == "route" and parts[1] in PURPOSES:
            # A later line for the same purpose replaces an earlier one, like every other setting.
            routes[parts[1]] = tuple(parts[2:])
        elif parts == ["providers"]:
            values["providers"] = ["local"]
        elif len(parts) == 1 and parts[0] in SWITCHES:
            values[parts[0]] = [""]  # a switch with no value reads "no" (L-2)
        elif len(parts) >= 2 and parts[0] != "route":
            values[parts[0]] = parts[1:]
    base = AgentSettings()

    def flag(name: str, default: bool) -> bool:
        if name not in values:
            return default
        return values[name][0] in {"yes", "true", "on"}

    autonomy = values.get("autonomy", [base.autonomy])[0]
    return AgentSettings(
        autonomy=autonomy if autonomy in {"auto", "plan"} else base.autonomy,
        cloud_page_text=flag("cloud_page_text", base.cloud_page_text),
        cloud_command_output=flag("cloud_command_output", base.cloud_command_output),
        cloud_screen_text=flag("cloud_screen_text", base.cloud_screen_text),
        cloud_choice_text=flag("cloud_choice_text", base.cloud_choice_text),
        cloud_files=flag("cloud_files", base.cloud_files),
        providers=tuple(values.get("providers", list(base.providers))),
        routes=tuple((purpose, routes[purpose]) for purpose in PURPOSES if purpose in routes),
        spend_caps=tuple(caps.items()),
    ), ""


def guard_setting(path: Path = AGENT_FILE) -> str:
    """What the effect guard may do in this process (voice_os.authgate.limit), as config/agent.txt says it
    (``read_guard``): what each composition root passes on."""
    return read_guard(path)


def read_guard(path: Path) -> str:
    """config/agent.txt's "effect_guard off|observe|enforce" (GATE-3). "off" when the line is missing or the file cannot
    be read: the guard is turned on only by the person's own setting. A value that is not exactly one of the three
    reads "off" and is a line the strict reader refuses, so ``settings_problem`` names it; a refused line elsewhere
    closes sharing and does not lower a valid guard line (SEC-3 of the security review of 2026-11-25)."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return "off"
    found = "off"
    for line in lines:
        words = setting_line(line)
        if words and words[0] == "effect_guard":
            found = words[1] if not _unreadable(words) else "off"
    return found


def is_cloud(model: Any) -> bool:
    """True when ``model`` would send text off this computer now."""
    cloud = getattr(model, "cloud", None)
    if isinstance(cloud, bool):
        return cloud
    return type(model).__name__ in {"CloudModel", "Assistant"}


def task_now(ctx: Any) -> str:
    """The task a summary made now belongs to: the autopilot plan or the task of several steps in progress
    (voice_os.contextstore.ContextStore.current_task, which the actor feeds); "" for a single command."""
    memory = getattr(ctx, "memory", None)
    try:
        return str(memory.current_task(active_only=True) or "") if memory is not None else ""
    except Exception:
        return ""


def add_to_report(notes: dict[str, Any], name: str, summary: str, url: str = "", task: str = "") -> None:
    """Keep a page summary, with the page's web address when it was read ("" otherwise), for "read the report",
    "save the report" and "save the summary to a text file". Made inside a task (task_now), it carries that task, so
    the task saves its own summaries only (voice_os.makefiles). A page summarized again (the same name and address,
    in the same task, or both outside any task) keeps only its new summary, as the newest: a step run again after a
    restart, or "summarize this page" said twice, is kept once. Pages whose address was not read are never taken for
    one another."""
    reports = notes.setdefault("reports", [])
    if url:
        reports[:] = [entry for entry in reports if not _same_page(entry, task, name, url)]
    reports.append((name, summary, url, task) if task else (name, summary, url))


def _same_page(entry: Any, task: str, name: str, url: str) -> bool:
    found = report_entries([entry])
    return report_task(entry) == task and bool(found) and (found[0][0], found[0][2]) == (name, url)


def report_task(entry: Any) -> str:
    """The task a kept summary was made in ("" for a single command, or one kept before tasks were noted)."""
    if isinstance(entry, (tuple, list)) and len(entry) > 3 and isinstance(entry[3], str):
        return entry[3]
    return ""


def report_entries(reports: Any) -> list[tuple[str, str, str]]:
    """The kept summaries as (page name, summary, address); entries kept before addresses were kept have none."""
    entries: list[tuple[str, str, str]] = []
    for entry in reports or []:
        if isinstance(entry, (tuple, list)) and len(entry) >= 2:
            entries.append((str(entry[0]), str(entry[1]), str(entry[2]) if len(entry) > 2 and entry[2] else ""))
    return entries


def run_read_report(_arguments: dict[str, str], ctx: Any) -> str:
    reports = report_entries(ctx.notes.get("reports"))
    if not reports:
        return "The report is empty. Open a page and say summarize this page."
    noun = "page" if len(reports) == 1 else "pages"
    parts = [f"{number}, {name}: {summary}" for number, (name, summary, _url) in enumerate(reports, 1)]
    return f"Report of {len(reports)} {noun}. " + " ".join(parts)


def verify_read_report(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    return said.startswith("Report of "), said[:80]


def run_save_report(_arguments: dict[str, str], ctx: Any) -> str:
    require("file_write", "report.run_save_report")
    reports = report_entries(ctx.notes.get("reports"))
    if not reports:
        return "The report is empty, so nothing was saved."
    private_dir(REPORTS)
    lines = ["# Voice OS report", ""]
    for name, summary, url in reports:
        lines += [f"## {name}", "", *([url, ""] if url else []), summary, ""]
    stamp = time.strftime('%Y%m%d-%H%M%S')
    # A new file only (O_EXCL, never through a link, made 600): a report saved in the same second gets the next number.
    for number in range(1, 100):
        path = REPORTS / (f"report-{stamp}.md" if number == 1 else f"report-{stamp}-{number}.md")
        try:
            descriptor = open_private(path, os.O_WRONLY | os.O_EXCL | os.O_NOFOLLOW)
        except FileExistsError:
            continue
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines))
        break
    else:
        return "Too many reports were saved this second, so nothing was saved. Say it again."
    ctx.notes["saved_report"] = str(path)
    return f"Saved the report of {len(reports)} pages in {path.name}."


def verify_save_report(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    saved = ctx.notes.get("saved_report")
    return isinstance(saved, str) and Path(saved).is_file() and said.startswith("Saved"), str(saved)


PHRASES = {
    "read the report": READ_REPORT,
    "read me the report": READ_REPORT,
    "tell me the report": READ_REPORT,
    "what is in the report": READ_REPORT,
    "save the report": SAVE_REPORT,
    "save report": SAVE_REPORT,
}
