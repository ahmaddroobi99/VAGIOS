"""Plain words to one allowlisted command line, run and answered: "what is my ip address", "show the last five commits".

The command-line generator at the level of the operating system, with no shell and no model in the loop. A fixed
phrase table and a few anchored templates turn a plain question into exactly one command line, and that line takes
the path of "run command <line>" (voice_os.commands): ``parse_line`` decides whether it is allowed, ``tier_of`` its
tier, and ``run_command`` runs it as an argument list in its own process group, with a time limit, secret-looking
variables out of its environment and the full output in state/commands/ (mode 600). This module adds nothing to
that allowlist and leaves its checks to it, then narrows further: only reading lines (tier 0) are made, and the
capability takes no line but one this module makes (``made_here``), so a plan cannot hand it another allowed
line. Spoken words fill only bounded slots: a count from 1 to 50, a file name with its extension (or Makefile,
Dockerfile, LICENSE, README), up to six search words and one program name, each plain (letters, digits and
"_", ".", "-", "/" inside a name), never starting with "-" and never holding ".." as a folder.

Questions about this computer need no approved project (``Rule.project`` in voice_os.commands); questions about
git and files run in the approved project in view, or the one named ("show the branches of classroom os"). A
spoken file name ("read me dot md") is found in the project at run time, with case, "_", "-" and spaces ignored,
and the line runs with the file's real relative path, which the allowlist checks again.

What is said is read from the command's scrubbed output and shaped for listening (voice_os.clireadings). The step
is verified from the run itself: it ran to the end with an exit code that answers (grep's 1 is "no line mentions
it"), its log on disk names the command, and what was said is what was read from that output.

Phrases that already mean something keep their meaning, so none of these is listed: "show the git status" and
"what changed in the project" (voice_os.codehelp), memory and free disk space (voice_os.sysinfo), "what is running"
(the open windows), "show the files" (opens the file manager), and "find files named …" / "search the code for …"
(the approved-file search, voice_os.files). The name and line searches here are "list the files named …" and
"grep for …". Questions that only look like these ("how many lines does a sonnet have", "is the update
installed") are not taken: a file needs its extension and a program is one plain name.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from voice_os.apps import resolve_app
from voice_os.clireadings import MAX_LINE_SAID, reading
from voice_os.packs import Match, Pack, PackCapability
from voice_os.text import number_word

CLI_ANSWER = "cli_answer"
# Commits or lines a phrase may ask for.
MAX_COUNT = 50
DEFAULT_LINES = 10
# Files looked at when a spoken file name is found in the project.
MAX_FILES_SEEN = 20000

# df without the in-memory and snap filesystems (voice_os.commands allows exactly these flags).
DISK_USE = "df -h --exclude-type=tmpfs --exclude-type=squashfs --exclude-type=efivarfs --exclude-type=devtmpfs"
PROCESSES = "ps -eo pid,comm,%cpu,%mem --sort=-%cpu"
PROCESSES_BY_MEMORY = "ps -eo pid,comm,%cpu,%mem --sort=-%mem"
# Searches skip hidden folders (.git, .venv), installed packages and bytecode.
FIND_TAIL = "-not -path */.* -not -path */node_modules/* -not -path */__pycache__/*"
GREP_HEAD = "grep -rn -i -I -E --exclude-dir=.* --exclude-dir=node_modules --exclude-dir=__pycache__"

# Questions about this computer: the line, then the phrases that mean it.
_COMPUTER_ASKED: dict[str, tuple[str, ...]] = {
    "ip -brief address": (
        "what is my ip address", "what's my ip address", "whats my ip address", "what is my ip", "what's my ip",
        "what is my local ip address", "show my ip address", "tell me my ip address", "what is the ip address",
        "show the network interfaces", "list the network interfaces",
    ),
    "ip route": ("what is my gateway", "what is my default gateway", "what is the default gateway",
                 "show the routing table"),
    "ss -tuln": ("which ports are open", "what ports are open", "which ports are listening", "show the open ports",
                 "list the open ports", "show the listening ports"),
    PROCESSES: (
        "list the processes", "show the processes", "show me the processes", "what processes are running",
        "which processes are running", "show the running processes", "list the running processes",
        "what is using the cpu", "what is using my cpu", "show the top processes",
        "which process is using the most cpu",
    ),
    PROCESSES_BY_MEMORY: ("list the processes by memory", "show the processes by memory",
                          "which process is using the most memory"),
    "uptime -p": ("how long has the computer been on", "how long has the computer been running",
                  "how long has this computer been on", "what is the uptime", "what's the uptime", "show the uptime"),
    "uname -r": ("what kernel am i running", "which kernel am i running", "what kernel am i using",
                 "what is the kernel version", "what's the kernel version", "show the kernel version"),
    "hostname": ("what is this computer called", "what is the computer called", "what is the name of this computer",
                 "what is the hostname", "what's the hostname", "what is my hostname"),
    "whoami": ("what is my user name", "what is my username", "which user am i", "who am i logged in as"),
    "nproc": ("how many cores do i have", "how many cpu cores do i have", "how many processors do i have",
              "how many threads do i have"),
    "lscpu": ("what processor do i have", "what cpu do i have", "which processor do i have", "which cpu do i have",
              "show the cpu details"),
    "lsblk -d -e7": ("list the disks", "show the disks", "what disks do i have", "list the drives", "show the drives"),
    DISK_USE: ("show disk usage", "show the disk usage", "show me the disk usage", "how full are the disks",
               "how full are my disks"),
    "lsusb": ("list the usb devices", "show the usb devices", "what usb devices are connected", "what is plugged in"),
    "lspci": ("list the pci devices", "show the pci devices", "what graphics card do i have",
              "which graphics card do i have", "what gpu do i have"),
    "xrandr --current": ("what is my screen resolution", "what is the screen resolution", "what's my screen resolution",
                         "list the displays", "show the displays", "which monitors are connected"),
    "nmcli device status": ("show the network status", "which wifi am i on", "what wifi am i on",
                            "what wifi am i connected to", "what network am i connected to", "am i connected to wifi",
                            "am i connected to the wifi"),
    "python3 --version": ("which python am i using", "what python am i using", "what python version do i have",
                          "what version of python do i have", "what version of python am i using"),
    "node --version": ("what version of node do i have", "which node version do i have", "what node version do i have"),
    "git --version": ("what version of git do i have", "which git version do i have", "what git version do i have"),
}
# Questions about the approved project in view; each may end with "in <project>", "of <project>" or "for <project>".
_PROJECT_ASKED: dict[str, tuple[str, ...]] = {
    "git branch --show-current": ("which branch am i on", "what branch am i on", "which branch are we on",
                                  "what branch are we on", "what is the current branch", "show the current branch"),
    "git branch -a": ("show the branches", "list the branches", "show all the branches", "list all the branches",
                      "what branches are there"),
    "git log --oneline -10": ("show the commits", "list the commits", "show the recent commits", "show the git log",
                              "show the commit history"),
    "git log --oneline -1": ("what was the last commit", "what is the last commit", "show the last commit",
                             "show the latest commit"),
    "ls -la": ("list the files here", "list the files", "list all the files", "show the files here",
               "what files are here", "list this folder"),
}
_COMPUTER = {phrase: line for line, phrases in _COMPUTER_ASKED.items() for phrase in phrases}
_PROJECT = {phrase: line for line, phrases in _PROJECT_ASKED.items() for phrase in phrases}

_COUNT = r"(?P<n>[a-z0-9]+(?: [a-z0-9]+){0,3})"
_COMMITS = re.compile(rf"^(?:(?:show|list|read|give|tell)(?: me)?|what (?:are|were)) (?:the )?"
                      rf"(?:last|latest|most recent|previous) {_COUNT} commits$")
_FILE = r"(?:the file )?(?P<file>.+?)"
# A project file named in words, and the line each question makes of it.
_FILE_QUESTIONS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"^count the lines (?:in|of) {_FILE}$"), "wc -l {name}"),
    (re.compile(rf"^how many lines (?:are )?(?:there )?in {_FILE}$"), "wc -l {name}"),
    (re.compile(rf"^how many lines does {_FILE} have$"), "wc -l {name}"),
    (re.compile(rf"^(?:show|read|print)(?: me)? (?:the )?(?:first|top) (?:{_COUNT} )?lines (?:of|in|from) {_FILE}$"),
     "head -n {count} {name}"),
)
_THIS_FILE = frozenset({"this", "it", "this file", "that file", "the file", "this one"})
# Files said without an extension that are still taken for files.
_BARE_FILES = frozenset({"makefile", "dockerfile", "license", "readme"})
_NAMED = (
    re.compile(r"^(?:list|show)(?: me)? (?:all )?(?:the )?files (?:named|called) (?P<name>.+)$"),
    re.compile(r"^(?:which|what) files are (?:named|called) (?P<name>.+)$"),
)
_MENTIONS = (
    re.compile(r"^grep (?:the (?:code|project) )?for (?P<words>.+)$"),
    re.compile(r"^(?:which|what) lines mention (?P<words>.+)$"),
    re.compile(r"^show(?: me)? the lines that mention (?P<words>.+)$"),
    re.compile(r"^where is (?P<words>.+?) used in (?:the|this) (?:code|project)$"),
)
_INSTALLED = (re.compile(r"^where is (?P<program>[a-z0-9 ]+) installed$"),
              re.compile(r"^is (?P<program>[a-z0-9 ]+) installed$"))
# Words that make "is ... installed" a sentence rather than a program's name.
_NOT_PROGRAMS = frozenset({"the", "a", "an", "my", "your", "our", "it", "this", "that", "there", "everything",
                           "anything", "something", "he", "she", "they", "we", "you", "i"})
_PROJECT_NAME = re.compile(r"[a-z0-9][a-z0-9 .'-]{0,40}")
# A found file's path as one command word: no spaces or quotes ("My Notes.md" would be two words).
_PLAIN_PATH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./+@%,=:-]{0,199}")
_HERE = frozenset({"this", "here", "project", "folder", "repository", "repo", "this project", "this folder",
                   "this repository", "this repo", "current project"})


def _step(line: str, project: str) -> Match:
    """The answer step for ``line``, or the allowlist's own reason for refusing it."""
    from voice_os.commands import parse_line

    checked = parse_line(line)
    if isinstance(checked, str):
        return checked
    if checked.tier != 0:
        return "That command would change something, so a question never runs it."
    return CLI_ANSWER, {"project": project, "line": checked.shown()}


def _count(words: str | None, default: int) -> int | None:
    """A spoken count ("five", "twenty five", "5", "a few"), ``default`` when none was said; None for other words."""
    if words is None:
        return default
    if words in {"few", "a few"}:
        return 5
    from voice_os.controls import spoken_number

    return spoken_number(words)


def _project_match(head: str, project: str) -> Match:
    line = _PROJECT.get(head)
    if line is not None:
        return _step(line, project)
    found = _COMMITS.match(head)
    count = _count(found.group("n"), 10) if found is not None else None
    if count is None:
        return None
    if not 1 <= count <= MAX_COUNT:
        return f"Say how many commits, from 1 to {MAX_COUNT}."
    return _step(f"git log --oneline -{count}", project)


def spoken_file(text: str) -> str | None:
    """A spoken file name as a relative name: "read me dot md" is readme.md, "src slash app dot py" src/app.py,
    "test app dot py" test_app.py (found at run time with "_", "-" and spaces alike). None when it is no plain
    name, or has no extension and is not one of the usual bare names (Makefile): then it is likely no file."""
    name = re.sub(r"\bread me\b", "readme", text.strip())
    for word, mark in (("dot", "."), ("slash", "/"), ("underscore", "_")):
        name = re.sub(rf"\s*\b{word}\b\s*", mark, name)
    name = "_".join(name.split())
    if not re.fullmatch(r"[a-z0-9_][a-z0-9_./-]{0,79}", name) or ".." in name.split("/") or name.endswith("/"):
        return None
    last = name.split("/")[-1]
    return name if re.fullmatch(r"[a-z0-9_-]+(?:\.[a-z0-9_-]+)+", last) or last in _BARE_FILES else None


def _words(text: str) -> list[str] | None:
    """Plain search words, "dot" and "underscore" joined in: "os dot environ" is ["os.environ"]; None otherwise."""
    joined = re.sub(r"\s*\bunderscore\b\s*", "_", re.sub(r"\s*\bdot\b\s*", ".", text.strip()))
    tokens = joined.split()
    if not 1 <= len(tokens) <= 6 or len(joined) > 60:
        return None
    if any(re.fullmatch(r"[a-z0-9_][a-z0-9_.]{0,39}", token) is None for token in tokens):
        return None
    return tokens


def _program(text: str) -> str | None:
    """A program name for which: an allowlisted app's program ("vs code" is code), one plain word, or a word and a
    number ("python three" is python3); None for anything else."""
    app = resolve_app(text)
    if app is not None and app.launch:
        return app.launch[0]
    words = text.split()
    if not 1 <= len(words) <= 2 or words[0] in _NOT_PROGRAMS:
        return None
    number = number_word(words[1]) if len(words) == 2 else None
    if len(words) == 2 and number is None:
        return None
    name = words[0] + (str(number) if number is not None else "")
    return name if re.fullmatch(r"[a-z0-9][a-z0-9._+-]{0,39}", name) else None


def _file_match(phrase: str) -> Match:
    """Line counts and first lines of a project file named in plain words."""
    for pattern, template in _FILE_QUESTIONS:
        found = pattern.match(phrase)
        if found is None:
            continue
        spoken = found.group("file").strip()
        if spoken in _THIS_FILE:
            return "Say the file's name, such as count the lines in read me dot md."
        name = spoken_file(re.sub(r"^the ", "", spoken))
        count = _count(found.groupdict().get("n"), DEFAULT_LINES)
        if name is None or count is None:
            return None
        if not 1 <= count <= MAX_COUNT:
            return f"Say how many lines, from 1 to {MAX_COUNT}."
        return _step(template.format(name=name, count=count), "this")
    return None


def _secret_words(found: Match, tokens: list[str]) -> Match:
    """The allowlist refuses a search word shaped like a key file's name ("token", "secret", "password"): its
    decision, said in a search's terms. Lines holding such words would come back "[withheld]" anyway."""
    if isinstance(found, str) and "looks like a secret file" in found:
        return (f"I do not search for {' '.join(tokens)}: words like token, secret and password are kept out of "
                "commands so no key is read out.")
    return found


def _search_match(phrase: str) -> Match:
    """Files by name, lines that mention words, and where a program is installed."""
    for pattern in _NAMED:
        found = pattern.match(phrase)
        if found is not None:
            tokens = _words(found.group("name"))
            if tokens is None:
                return "Say the name in plain words, such as list the files named kalman filter."
            return _secret_words(_step(f"find . -type f -iname *{'*'.join(tokens)}* {FIND_TAIL}", "this"), tokens)
    for pattern in _MENTIONS:
        found = pattern.match(phrase)
        if found is not None:
            tokens = _words(found.group("words"))
            if tokens is None:
                return "Say the words to look for in plain letters and numbers, such as grep for kalman gain."
            # "kalman gain" also finds kalman_gain, kalman-gain and KalmanGain (-i, -E).
            return _secret_words(_step(f"{GREP_HEAD} {'.?'.join(tokens)}", "this"), tokens)
    for pattern in _INSTALLED:
        found = pattern.match(phrase)
        if found is not None:
            program = _program(found.group("program"))
            return _step(f"which {program}", "this") if program is not None else None
    return None


def _project_name(name: str) -> str | None:
    """"this" for the project in view, else a project's spoken name; None when it is no plain name."""
    name = re.sub(r"^(?:the|my) ", "", name)
    if name not in _HERE:
        name = re.sub(r" (?:project|repository|repo|folder)$", "", name)
    if name in _HERE:
        return "this"
    return name if _PROJECT_NAME.fullmatch(name) else None


def match(phrase: str) -> Match:
    line = _COMPUTER.get(phrase)
    if line is not None:
        return _step(line, "this")
    found = _project_match(phrase, "this") or _file_match(phrase) or _search_match(phrase)
    if found is not None:
        return found
    # "show the branches of classroom os", "list the files in this folder": the last "in", "of" or "for" first.
    words = phrase.split()
    for index in range(len(words) - 2, 0, -1):
        if words[index] in {"in", "of", "for"}:
            project = _project_name(" ".join(words[index + 1:]))
            found = _project_match(" ".join(words[:index]), project) if project is not None else None
            if found is not None:
                return found
    return None


# The lines this module makes, and nothing else, are what its capability runs.
_LINES = frozenset(_COMPUTER.values()) | frozenset(_PROJECT.values())
_MADE = (
    re.compile(r"git log --oneline -(?P<n>\d{1,2})"),
    re.compile(r"wc -l [a-z0-9_][a-z0-9_./-]{0,79}"),
    re.compile(r"head -n (?P<n>\d{1,2}) [a-z0-9_][a-z0-9_./-]{0,79}"),
    re.compile(r"find \. -type f -iname \*[a-z0-9_.*]{1,60}\* " + re.escape(FIND_TAIL)),
    re.compile(re.escape(GREP_HEAD) + r" [a-z0-9_.?]{1,80}"),
    re.compile(r"which [a-z0-9][a-z0-9._+-]{0,39}"),
)


def made_here(line: str) -> bool:
    """True for a line one of this module's phrases makes: a table line, or a template with its bounded slots."""
    if line in _LINES:
        return True
    for pattern in _MADE:
        found = pattern.fullmatch(line)
        if found is not None:
            count = found.groupdict().get("n")
            return count is None or 1 <= int(count) <= MAX_COUNT
    return False


# Running a step.


def _key(name: str) -> str:
    return re.sub(r"[\s_-]+", "", name.casefold())


def _project_files(root: Path) -> Iterator[Path]:
    """Files of the project; hidden and skipped folders (.git, .venv, state, …) left out, links never followed."""
    from voice_os.files import SKIP_DIRS

    seen = 0
    for folder, folders, names in os.walk(root):
        folders[:] = sorted(name for name in folders if name not in SKIP_DIRS and not name.startswith("."))
        for name in sorted(names):
            seen += 1
            if seen > MAX_FILES_SEEN:
                return
            path = Path(folder) / name
            if not path.is_symlink():
                yield path


def find_project_file(root: Path, name: str, project: str) -> tuple[str | None, str]:
    """The project file a spoken name means, as a path relative to ``root``, or None and what to say.

    Every project file whose name (with its folders, when some were said) matches with case, "_", "-" and spaces
    ignored; of those, the one nearest the project's top when no other is as near ("read me dot md" is README.md,
    not docs/README.md; the answer names the path it read). Never a secret file, never a link.
    """
    from voice_os.files import is_secret

    wanted = [_key(part) for part in name.split("/")]
    found = [path for path in _project_files(root)
             if [_key(part) for part in path.relative_to(root).parts[-len(wanted):]] == wanted]
    kept = [path for path in found if not is_secret(path)]
    if not kept:
        if found:
            return None, f"{name} looks like a secret file, so I will not read it."
        return None, f"I cannot find {name} in {project}."
    nearest = min(len(path.relative_to(root).parts) for path in kept)
    top = [path for path in kept if len(path.relative_to(root).parts) == nearest]
    if len(top) > 1:
        names = ", ".join(path.relative_to(root).as_posix() for path in kept[:3])
        return None, f"There are several files called {name} in {project}: {names}. Say the folder too."
    relative = top[0].relative_to(root).as_posix()
    if not _PLAIN_PATH.fullmatch(relative):
        return None, f"{relative} has a space or a mark in its name, so I do not pass it to a command."
    return relative, ""


def _with_file(argv: tuple[str, ...], project: str, ctx: Any) -> tuple[str, str, str]:
    """(line, project, problem): the line with its spoken file name replaced by the project file it means."""
    from voice_os.projects import resolve

    root, problem = resolve({"project": project}, ctx)
    if root is None:
        return "", "", problem
    relative, problem = find_project_file(root.path, argv[-1], root.name)
    if relative is None:
        return "", "", problem
    return " ".join((*argv[:-1], relative)), root.name, ""


def run_cli_answer(arguments: dict[str, str], ctx: Any) -> str:
    from voice_os.commands import CommandRun, parse_line, run_command

    ctx.notes.pop(CLI_ANSWER, None)
    checked = parse_line(arguments["line"])
    if isinstance(checked, str):
        return checked
    told = reading(checked.rule.prefix)
    if told is None or not made_here(checked.shown()):
        return "I run only the command lines my own questions make."
    line, project = checked.shown(), arguments["project"]
    if told.file:
        line, project, problem = _with_file(checked.argv, project, ctx)
        if problem:
            return problem
    before = ctx.notes.get("command")
    # run_command checks the line again, so a found file's path passes the same allowlist as a spoken one.
    said = run_command({"project": project, "line": line}, ctx)
    run = ctx.notes.get("command")
    if not isinstance(run, CommandRun) or run is before or run.command != line or run.timed_out:
        # Refused, no project, could not start, or stopped at its time limit: run_command said which.
        return said
    if run.exit_code not in told.codes:
        tail = " / ".join(text.strip()[:MAX_LINE_SAID] for text in run.tail(2))
        where = f" in {run.project}" if run.project else ""
        return f"{line} did not work{where}" + (f": {tail}" if tail else f", exit code {run.exit_code}") + "."
    spoken = told.say(run.lines(), run.project, tuple(line.split()))
    ctx.notes[CLI_ANSWER] = (run.command, spoken)
    return spoken


def verify_cli_answer(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """The command ran to the end with an exit code that answers, its log names it, and the answer is read from it."""
    from voice_os.commands import NOT_KEPT, CommandRun

    answered, run = ctx.notes.get(CLI_ANSWER), ctx.notes.get("command")
    if not isinstance(answered, tuple) or not isinstance(run, CommandRun):
        return False, said
    try:
        # A read-only session keeps no log file (voice_os.commands.NOT_KEPT): the run's output is held in memory.
        logged = run.log == NOT_KEPT or Path(run.log).read_text(encoding="utf-8", errors="replace").startswith(
            f"$ {run.command}  (in ")
    except OSError:
        logged = False
    ok = answered == (run.command, said) and not run.timed_out and logged
    return ok, f"{run.command}: exit {run.exit_code}; {len(run.lines())} output lines; log {run.log}"


def _arguments_ok(arguments: dict[str, str]) -> bool:
    """A line this module makes, allowed at tier 0, in the project in view or one named in plain words."""
    from voice_os.commands import tier_of

    if set(arguments) != {"project", "line"}:
        return False
    project = arguments["project"]
    if project != "this" and _PROJECT_NAME.fullmatch(project) is None:
        return False
    return made_here(arguments["line"]) and tier_of(arguments["line"]) == 0


def _tier(arguments: dict[str, str]) -> int:
    """The allowlist's tier for the line; 4 for a line this module does not make, which never runs here."""
    from voice_os.commands import tier_of

    line = arguments.get("line", "")
    return tier_of(line) if made_here(line) else 4


def _goal(arguments: dict[str, str]) -> str:
    from voice_os.commands import parse_line

    line, project = arguments.get("line", ""), arguments.get("project", "this")
    checked = parse_line(line)
    if not isinstance(checked, str) and not checked.rule.project:
        where = "on this computer"
    else:
        where = "in the project in view" if project == "this" else f"in {project}"
    return f"Run {line} {where} and say what it shows."


def _grammar() -> tuple[str, ...]:
    # A few whole questions, each word in the small speech model; the other phrases are heard by the free pass.
    return ("what is my ip address", "list the processes", "show disk usage", "which branch am i on",
            "show the last five commits", "list the files here", "which python am i using",
            "what kernel am i running", "how long has the computer been on")


PACK = Pack(
    name="plain words to command lines",
    capabilities=(
        PackCapability(
            name=CLI_ANSWER,
            tier=0,
            arguments=frozenset({"project", "line"}),
            run=run_cli_answer,
            verify=verify_cli_answer,
            valid=_arguments_ok,
            goal=_goal,
            timeout_s=40.0,
            tier_of=_tier,
            idempotent=True,
            verify_level="self_reported",
            method="subprocess",
            target_kind="project",
            expects="The command's answer is said and its whole output is kept in a log.",
            retry_limit=0,
            effects=frozenset({"spawn"}),
            category="search-information", rollback="", reversible="yes",
        ),
    ),
    match=match,
    phrases=_grammar,
    commands=("what is my ip address | which ports are open | list the processes | show disk usage | "
              "how long has the computer been on | what kernel am i running | which python am i using | "
              "show the last <number> commits | which branch am i on | show the branches | list the files here | "
              "list the files named <name> | grep for <words> | count the lines in <file name> | "
              "show the first <number> lines of <file name> | is <program> installed"),
)
