"""Coding agents in VS Code by voice: "open claude code", "open codex", "open copilot chat", then dictation into
the agent's message box, and "send it" after "approve submit".

Each agent is opened by its own entry point, fixed here and never taken from speech:
- Claude Code: its URI, ``code --open-url vscode://anthropic.claude-code/open`` (the extension's handler runs
  "claude-vscode.primaryEditor.open": Claude Code in an editor tab, cursor in its message box);
- Codex: its URI, ``code --open-url vscode://openai.chatgpt/`` (the extension shows its home route);
- GitHub Copilot: the Chat view, Ctrl+Alt+I (VS Code's default key).

No key is typed into VS Code to get there: typing into a command palette that did not open would have gone into
the file. Claude Code's tab puts its name in the window title, which is the evidence that its box has the
cursor; for a side panel the title does not change, so the person is asked first.

The Actor then starts field dictation in that window (voice_os.dictation): the box is proved like any text
field, by a marker pasted and read back, and Enter is never pressed while dictating. Sending to the agent waits
for "approve submit" (tier 3), as in ChatGPT.
"""

from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass
from typing import Any

from voice_os.apps import APPS, focus_or_launch
from voice_os.authgate import require


@dataclass(frozen=True)
class Agent:
    key: str
    label: str
    # A vscode:// address the extension handles, or keys that open the agent; exactly one is set.
    uri: str = ""
    keys: str = ""
    # A word the VS Code window title shows when the agent's box is in front ("" for side panels).
    title_word: str = ""


AGENTS = {
    "claude": Agent("claude", "Claude Code", uri="vscode://anthropic.claude-code/open", title_word="Claude Code"),
    "codex": Agent("codex", "Codex", uri="vscode://openai.chatgpt/"),
    "copilot": Agent("copilot", "Copilot Chat", keys="ctrl+alt+i"),
}
_ALIASES = {
    "claude code": "claude",
    "the claude code agent": "claude",
    "codex": "codex",
    "open ai codex": "codex",
    "copilot": "copilot",
    "co pilot": "copilot",
    "copilot chat": "copilot",
    "git hub copilot": "copilot",
    "github copilot": "copilot",
}
AGENT_PHRASE = re.compile(
    r"^(?:please\s+)?(?:open|start|focus|talk to|switch to|go to)\s+(?:the\s+)?(?P<agent>"
    + "|".join(sorted((re.escape(alias) for alias in _ALIASES), key=len, reverse=True))
    + r")(?:\s+(?:agent|chat))?(?:\s+in\s+(?:vs code|vscode|visual studio code))?$"
)
OPEN_SECONDS = 8.0


def agent_named(phrase: str) -> Agent | None:
    found = AGENT_PHRASE.match(" ".join(phrase.split()))
    return None if found is None else AGENTS[_ALIASES[found.group("agent")]]


def _spawn(argv: tuple[str, ...]) -> Any:
    require("spawn", "agents._spawn")
    return subprocess.Popen(list(argv), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run_open_agent(arguments: dict[str, str], ctx: Any) -> str:
    agent = AGENTS.get(arguments["agent"])
    if agent is None:
        return "I know Claude Code, Codex and Copilot Chat."
    ctx.notes.pop("agent", None)
    opened = focus_or_launch(APPS["vscode"], ctx.desktop, ctx.cancel, dry_run=ctx.dry_run, spawn=ctx.spawn)
    if ctx.dry_run:
        return f"I would open {agent.label} in VS Code."
    if opened != "Visual Studio Code is open.":
        return opened
    active = ctx.desktop.active_window()
    if active is None:
        return "VS Code did not take focus."
    wid = active.id
    ctx.cancel.check()
    if agent.keys:
        ctx.desktop.key(agent.keys)
    else:
        process = (ctx.spawn or _spawn)(("code", "--open-url", agent.uri))
        if process is not None:
            ctx.cancel.track(process)
    end = time.monotonic() + (OPEN_SECONDS if agent.title_word else 1.0)
    shown = False
    while True:
        ctx.cancel.check()
        if agent.title_word and agent.title_word.casefold() in str(ctx.desktop.title(wid) or "").casefold():
            shown = True
            break
        if time.monotonic() >= end:
            break
        time.sleep(0.2)
    ctx.desktop.activate(wid)
    now = ctx.desktop.active_window()
    if now is None or now.id != wid:
        return f"VS Code lost focus while opening {agent.label}."
    if agent.title_word and not shown:
        return f"{agent.label} did not open in VS Code. Is its extension installed and signed in?"
    # Whether the window title proves the agent's box is in front; for a side panel the person is asked.
    ctx.notes["agent"] = (agent.key, wid, shown)
    return f"{agent.label} is open in VS Code."


def verify_open_agent(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    noted = ctx.notes.get("agent")
    active = ctx.desktop.active_window()
    if not isinstance(noted, tuple) or noted[0] != arguments.get("agent") or active is None:
        return False, said
    # The message box itself is proved when dictation starts there (a marker pasted and read back).
    return active.id == noted[1] and said.endswith(" is open in VS Code."), f"VS Code in front: {active.title}"
