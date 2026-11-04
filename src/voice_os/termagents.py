"""Coding agents in a terminal: dictation into Claude Code's or Codex's message box, and Enter only after approve submit.

Terminals are never a dictation target (voice_os.dictation), with one exception Ahmad approved on 2026-11-03: Xfce
Terminal when the program in front of its shell is a coding agent (``claude`` or ``codex``) and the agent's screen
shows its message box. Three checks come first, and again before every phrase and before Enter:

- The process: a shell of this terminal has the agent as its foreground process group (/proc/<shell>/stat field 8,
  tpgid). Back at the shell prompt, nothing is typed: words there would be a command line.
- The screen: Xfce Terminal's VTE widget gives the visible text to accessibility (read on 2026-11-03). The last
  lines must show the agent's message box ("❯ " in Claude Code 2.1, "›", "▌" or ">" in Codex) and nothing that asks a
  question ("Do you want to proceed?", "1. Yes", "(y/n)", trust prompts) or works ("esc to interrupt"): typed words
  could answer a question, and a running agent's screen changes under them.
- The words: nothing starting with ! / # @ or ?, which switch these agents to a shell command, a slash command,
  memory or a file picker.

Words are pasted with Ctrl+Shift+V, Xfce Terminal's paste, so the agent gets them as one bracketed paste (no key in
them acts), and each paste is read back on the screen. The screen text is read here and never logged, saved or sent.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

AGENTS = {"claude": "Claude Code", "codex": "Codex"}
PROMPT, BUSY, ASKING, UNCLEAR = "prompt", "busy", "asking", "unclear"
# The last lines of the screen that hold the message box, its hints and any question.
TAIL_LINES = 14

_ASKING = re.compile(
    r"do you want|do you trust|\btrust (?:the|this) (?:files|folder|directory)|\ballow\b[^\n]{0,60}\?|❯\s*\d+\.|"
    r"^\s*\d+\.\s+(?:yes|no)\b|\(y/n\)|\[y/n\]|\[y/N\]|\[Y/n\]|yes, and don't ask|no, and tell|"
    r"press enter to (?:continue|confirm)|approve\b[^\n]{0,40}\?|\bproceed\?",
    re.IGNORECASE | re.MULTILINE,
)
_BUSY = re.compile(r"esc to interrupt|esc to cancel|\bworking \(|thinking…|thinking\.\.\.", re.IGNORECASE)
# Claude Code 2.1.317 draws its box as "❯ " between two rules (read live on 2026-11-03); older ones drew "> ".
_PROMPTS = {
    "claude": re.compile(r"^\s*[│|]?\s*[❯>](?:\s|$)", re.MULTILINE),
    "codex": re.compile(r"^\s*[│|]?\s*[›▌❯>](?:\s|$)", re.MULTILINE),
}
# What switches these agents out of plain text: a shell command, a slash command, memory, a file or a help screen.
_COMMAND_START = ("!", "/", "#", "@", "?", "&")
_BOX = re.compile(r"[─-╿▀-▟]")


@dataclass(frozen=True)
class Proc:
    pid: int
    comm: str
    ppid: int
    pgrp: int
    tpgid: int
    argv: tuple[str, ...]


def _read(proc: Path, pid: int) -> Proc | None:
    try:
        stat = (proc / str(pid) / "stat").read_text(encoding="utf-8", errors="replace")
        argv = (proc / str(pid) / "cmdline").read_bytes().split(b"\0")
    except OSError:
        return None
    # The command name is in parentheses and may hold spaces: the fields after its last ")" are fixed.
    head, _sep, rest = stat.rpartition(")")
    fields = rest.split()
    comm = head.partition("(")[2]
    # After the name: state, ppid, pgrp, session, tty_nr, tpgid (proc(5)).
    if len(fields) < 6 or not all(fields[index].lstrip("-").isdigit() for index in (1, 2, 5)):
        return None
    return Proc(pid, comm, int(fields[1]), int(fields[2]), int(fields[5]),
                tuple(part.decode(errors="replace") for part in argv if part))


def _all(proc: Path) -> list[Proc]:
    found: list[Proc] = []
    try:
        names = os.listdir(proc)
    except OSError:
        return found
    for name in names:
        if name.isdigit():
            read = _read(proc, int(name))
            if read is not None:
                found.append(read)
    return found


def agent_of(process: Proc) -> str:
    """"claude" or "codex" when the process is one of those agents (its name, or a script it runs); else ""."""
    names = [process.comm, *(Path(part).name for part in process.argv[:3])]
    for name in names:
        plain = name.casefold().removesuffix(".js").removesuffix(".mjs")
        if plain in AGENTS:
            return plain
    return ""


def foreground_agents(terminal_pid: int, proc: Path = Path("/proc")) -> set[str]:
    """The agents a shell of this terminal runs in its foreground process group."""
    processes = _all(proc)
    found: set[str] = set()
    for shell in processes:
        # Each tab's program is the terminal's child: a shell, or the agent itself ("xfce4-terminal -x claude", seen
        # 2026-11-03). Its terminal's foreground group is tpgid; a shell at its own prompt is that group itself.
        if shell.ppid != terminal_pid or shell.tpgid <= 0:
            continue
        for process in processes:
            if process.pgrp != shell.tpgid:
                continue
            agent = agent_of(process)
            if agent:
                found.add(agent)
    return found


def tail(text: str, lines: int = TAIL_LINES) -> str:
    """The last non-empty lines of the screen."""
    kept = [line for line in text.splitlines() if line.strip()]
    return "\n".join(kept[-lines:])


def state(text: str, agent: str) -> str:
    """What the agent's screen shows: its message box (PROMPT), work in progress (BUSY), a question (ASKING), or
    UNCLEAR. A question anywhere in the last lines wins: words typed then could answer it."""
    bottom = tail(text)
    if _ASKING.search(bottom):
        return ASKING
    if _BUSY.search(bottom):
        return BUSY
    pattern = _PROMPTS.get(agent)
    if pattern is not None and pattern.search(bottom):
        return PROMPT
    return UNCLEAR


def squeezed(text: str) -> str:
    """Text without box lines and white space, so words the message box wraps over two lines still compare."""
    return re.sub(r"\s+", "", _BOX.sub("", text)).casefold()


def shows(screen: str, written: str) -> bool:
    """The last lines of the screen show what was written (its last 60 characters, or the agent's paste marker)."""
    bottom = squeezed(tail(screen))
    wanted = squeezed(written)[-60:]
    return bool(wanted) and (wanted in bottom or "[pastedtext" in bottom)


def refused_words(text: str) -> str:
    """Why these words are not typed into an agent's box; "" when they may be."""
    if text.lstrip().startswith(_COMMAND_START):
        return ("I do not type words that start with ! / # @ or ? into an agent: they would run a command or open a "
                "picker there.")
    return ""


def said(state_seen: str, agent: str) -> str:
    label = AGENTS.get(agent, "The agent")
    if state_seen == ASKING:
        return f"{label} is asking you something on the screen. Answer it yourself; I type nothing while it asks."
    if state_seen == BUSY:
        return f"{label} is working. Wait until it is done, then say start dictation again."
    return f"I cannot see {label}'s message box in the terminal, so I type nothing."
