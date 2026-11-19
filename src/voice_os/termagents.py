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
them acts), and each paste is read back on the screen: the whole box must be the words (holds), when each phrase is
kept and again right before Enter. The screen text is read here and never logged, saved or sent.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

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


@dataclass(frozen=True)
class Frame:
    """Where the agent's box sits on its screen, read when the box held only the marker: the lines just above it
    and every line below it. The agent waits at its prompt all through dictation, so neither changes, and what lies
    between them is the whole box: blank lines and lines that look like a prompt are in it too."""

    above: tuple[str, ...]
    below: tuple[str, ...]


# How many lines above the box mark its top edge. They must show exactly once over the box.
_ABOVE_LINES = 3


def _lines(screen: str) -> list[str]:
    lines = [line.rstrip() for line in screen.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def frame(screen: str, agent: str, written: str) -> Frame | None:
    """The Frame of the box when one line of the screen is the prompt holding ``written`` and nothing else (the
    marker, at the start of dictation); None when no line, or more than one, does."""
    pattern = _PROMPTS.get(agent)
    wanted = squeezed(written)
    if pattern is None or not wanted:
        return None
    lines = _lines(screen)
    found = []
    for index, line in enumerate(lines):
        match = pattern.match(line)
        if match is not None and squeezed(line[match.end():]) == wanted:
            found.append(index)
    if len(found) != 1:
        return None
    first = found[0]
    return Frame(tuple(lines[max(0, first - _ABOVE_LINES):first]), tuple(lines[first + 1:]))


def box(screen: str, agent: str, edges: Frame) -> str | None:
    """The whole of the agent's box, squeezed: every line between the lines above it and the lines below it, from its
    prompt on. None when an edge is not found as it was (the lines below changed, or the lines above show other than
    once) or the box does not start with the prompt: fail closed."""
    pattern = _PROMPTS.get(agent)
    if pattern is None:
        return None
    lines = _lines(screen)
    under = len(edges.below)
    if under and tuple(lines[-under:]) != edges.below:
        return None
    body = lines[:len(lines) - under]
    start = 0
    over = len(edges.above)
    if over:
        hits = [index for index in range(len(body) - over + 1) if tuple(body[index:index + over]) == edges.above]
        if len(hits) != 1:
            return None
        start = hits[0] + over
    inside = body[start:]
    match = pattern.match(inside[0]) if inside else None
    if match is None:
        return None
    return squeezed(inside[0][match.end():] + "".join(inside[1:]))


def holds(screen: str, agent: str, edges: Frame, written: str) -> bool:
    """The agent's box holds exactly what was written, all of it and nothing else. A paste marker ("[Pasted text #1
    +3 lines]") hides what it stands for, so a box showing one does not hold the words; neither does one whose last
    characters match but that holds more, on any of its lines."""
    shown = box(screen, agent, edges)
    return shown is not None and bool(squeezed(written)) and shown == squeezed(written)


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


# --- finding an agent's terminal, and reading its answer (Phase 6, Workstream E) ---

TERMINAL_CLASS = "xfce4-terminal"
ANSWER_WORDS = 70
_RULE = re.compile(r"^\s*[─━-]{8,}\s*$")
_USER_LINE = re.compile(r"^\s*[>❯›]\s+\S")
_TOOL_OUTPUT = re.compile(r"^\s*⎿")
_MARKS = re.compile(r"^\s*[⏺●✻✳⎿]\s*")


def agent_windows(desktop: Any, read_screen: Any, agent: str, proc: Path = Path("/proc")) -> list[tuple[int, str]]:
    """Xfce Terminal windows whose foreground program is ``agent``, front first, with the state each screen shows."""
    found: list[tuple[int, str]] = []
    try:
        order = list(reversed(desktop.stacking()))
        windows = set(desktop.windows_by_class(TERMINAL_CLASS))
    except Exception:
        return found
    for wid in order:
        if wid not in windows:
            continue
        try:
            if agent not in foreground_agents(int(desktop.pid(wid)), proc):
                continue
            screen = read_screen(wid) if read_screen is not None else None
        except Exception:
            continue
        found.append((wid, state(screen, agent) if screen is not None else UNCLEAR))
    return found


def last_answer(screen: str) -> str:
    """The agent's last answer on its screen: the lines above its message box back to the last request shown, without
    tool output, box lines or marks; its last ANSWER_WORDS words. "" when none shows."""
    lines = screen.splitlines()
    # The message box: the last rule above the prompt line.
    bottom = len(lines)
    for index in range(len(lines) - 1, -1, -1):
        if _RULE.match(lines[index]):
            bottom = index
            if index > 0 and any(_RULE.match(line) for line in lines[max(0, index - 3):index]):
                continue
            break
    kept: list[str] = []
    for line in reversed(lines[:bottom]):
        if _RULE.match(line):
            continue
        if _USER_LINE.match(line):
            break
        if _TOOL_OUTPUT.match(line) or not line.strip():
            continue
        kept.append(_MARKS.sub("", _BOX.sub("", line)).strip())
    words = " ".join(reversed([line for line in kept if line])).split()
    return " ".join(words[-ANSWER_WORDS:])


# The pack: "what did claude say", "is codex done".
_ANSWER_PHRASES = {
    "claude": ("what did claude say", "what did claude code say", "read claude's answer", "read claudes answer",
               "read claude code's answer", "is claude done", "is claude code done", "what is claude doing",
               "what did claude answer", "what did claude code answer"),
    "codex": ("what did codex say", "read codex's answer", "read codexs answer", "is codex done",
              "what is codex doing", "what did codex answer"),
}
DONE_NOTE = "agent_answer"


def match(phrase: str) -> Any:
    for agent, phrases in _ANSWER_PHRASES.items():
        if phrase in phrases:
            return "agent_answer", {"agent": agent}
    return None


def run_agent_answer(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    agent = arguments["agent"]
    label = AGENTS[agent]
    reader = getattr(ctx.screen, "terminal_text", None) if ctx.screen is not None else None
    # A test gives the runtime its own /proc, as process control's tests do (voice_os.procctl).
    windows = agent_windows(ctx.desktop, reader, agent, Path(getattr(ctx, "proc", None) or "/proc"))
    if not windows:
        # No terminal shows the agent: its latest read-only job answers, when it has one (voice_os.agentjobs).
        from voice_os.agentjobs import job_answer

        answer = job_answer(agent, ctx)
        if answer:
            ctx.notes[DONE_NOTE] = f"read {label}'s latest job"
            return answer
        return f"{label} is not running in a terminal I can see, and has no job."
    wid, seen = windows[0]
    screen = reader(wid) if reader is not None else None
    if screen is None:
        return f"I cannot read {label}'s terminal."
    if seen == BUSY:
        ctx.notes[DONE_NOTE] = "busy"
        return f"{label} is still working."
    if seen == ASKING:
        question = [line.strip() for line in tail(screen, 6).splitlines() if line.strip()]
        ctx.notes[DONE_NOTE] = "asking"
        return f"{label} is asking you something: {' '.join(question[:3])[:300]}. Answer it yourself."
    answer = last_answer(screen)
    if not answer:
        return f"I see no answer from {label} on its screen yet."
    ctx.notes[DONE_NOTE] = f"{len(answer.split())} words read from {label}'s screen"
    return f"{label} says: {answer}"


def verify_agent_answer(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE_NOTE)
    return (True, str(done)) if done else (False, said)


def _pack() -> Any:
    from voice_os.packs import Pack, PackCapability

    return Pack(
        name="coding agents in a terminal",
        capabilities=(
            PackCapability(
                name="agent_answer",
                tier=0,
                arguments=frozenset({"agent"}),
                run=run_agent_answer,
                verify=verify_agent_answer,
                valid=lambda arguments: set(arguments) == {"agent"} and arguments.get("agent") in AGENTS,
                goal=lambda arguments: f"Read {AGENTS.get(arguments.get('agent', ''), 'the agent')}'s last "
                                             "answer.",
                timeout_s=8.0,
                private=True,
                idempotent=True,
                verify_level="self_reported",
                method="read",
                target_kind="job",
                expects="The agent's last answer is said, or that it has none yet.",
                retry_limit=0,
                effects=frozenset(),
                category="agent-orchestration", rollback="", reversible="yes",
            ),
        ),
        match=match,
        phrases=lambda: ("what did claude say", "what did codex say", "is claude done"),
        commands="ask claude code to <request> | what did claude say | is claude done",
    )


PACK = _pack()
