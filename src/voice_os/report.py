"""Summaries read aloud, collected into a report, and the agent's sharing settings.

"summarize this page" (voice_os.codehelp) uses the agent model when one is set
and keeps each summary in this session's report; "read the report" says them
again and "save the report" writes them to state/reports/ (mode 600).

What may leave this computer when the agent model is a cloud provider is set
in config/agent.txt, one "<name> <value>" per line:

    autonomy auto              auto: steps of tier 0-1 run without asking; plan: ask before each model plan
    cloud_page_text yes        page text for "summarize this page"
    cloud_command_output yes   scrubbed output of allowlisted developer commands, for the autopilot
    cloud_screen_text no       OCR text of the front window, for the autopilot (titles are always shared)
    cloud_files yes            project files for explanations, code changes and new tests
    providers openrouter groq gemini devdigest cerebras openrouter-free   ("providers local": the local model only)

With a local model everything stays on this computer and these switches do
not apply.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.paths import ROOT, STATE, open_private, private_dir

AGENT_FILE = ROOT / "config" / "agent.txt"
REPORTS = STATE / "reports"
READ_REPORT = "read_report"
SAVE_REPORT = "save_report"


@dataclass(frozen=True)
class AgentSettings:
    autonomy: str = "auto"
    cloud_page_text: bool = True
    cloud_command_output: bool = True
    cloud_screen_text: bool = False
    # Project files (explanations, code changes, tests written): may they go to a cloud model?
    cloud_files: bool = True
    providers: tuple[str, ...] = ("openrouter", "groq", "gemini", "devdigest", "cerebras", "openrouter-free")


def load_settings(path: Path = AGENT_FILE) -> AgentSettings:
    """Settings from config/agent.txt; unknown names and bad values keep the defaults."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return AgentSettings()
    values: dict[str, list[str]] = {}
    for line in lines:
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 2:
            values[parts[0].casefold()] = [part.casefold() for part in parts[1:]]
    base = AgentSettings()

    def flag(name: str, default: bool) -> bool:
        value = values.get(name, [""])[0]
        return default if value not in {"yes", "no", "true", "false", "on", "off"} else value in {"yes", "true", "on"}

    autonomy = values.get("autonomy", [base.autonomy])[0]
    return AgentSettings(
        autonomy=autonomy if autonomy in {"auto", "plan"} else base.autonomy,
        cloud_page_text=flag("cloud_page_text", base.cloud_page_text),
        cloud_command_output=flag("cloud_command_output", base.cloud_command_output),
        cloud_screen_text=flag("cloud_screen_text", base.cloud_screen_text),
        cloud_files=flag("cloud_files", base.cloud_files),
        providers=tuple(values.get("providers", list(base.providers))),
    )


def is_cloud(model: Any) -> bool:
    """True when ``model`` would send text off this computer now."""
    cloud = getattr(model, "cloud", None)
    if isinstance(cloud, bool):
        return cloud
    return type(model).__name__ in {"CloudModel", "Assistant"}


def add_to_report(notes: dict[str, Any], name: str, summary: str) -> None:
    """Keep a page summary for "read the report" and "save the report"."""
    notes.setdefault("reports", []).append((name, summary))


def run_read_report(_arguments: dict[str, str], ctx: Any) -> str:
    reports = ctx.notes.get("reports") or []
    if not reports:
        return "The report is empty. Open a page and say summarize this page."
    noun = "page" if len(reports) == 1 else "pages"
    parts = [f"{number}, {name}: {summary}" for number, (name, summary) in enumerate(reports, 1)]
    return f"Report of {len(reports)} {noun}. " + " ".join(parts)


def verify_read_report(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    return said.startswith("Report of "), said[:80]


def run_save_report(_arguments: dict[str, str], ctx: Any) -> str:
    reports = ctx.notes.get("reports") or []
    if not reports:
        return "The report is empty, so nothing was saved."
    private_dir(REPORTS)
    path = REPORTS / f"report-{time.strftime('%Y%m%d-%H%M%S')}.md"
    # Made 600 before any text is in it; write_text below keeps that mode.
    os.close(open_private(path, os.O_WRONLY))
    lines = ["# Voice OS report", ""]
    for name, summary in reports:
        lines += [f"## {name}", "", summary, ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    path.chmod(0o600)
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
