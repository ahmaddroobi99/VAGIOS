"""Developer commands by voice or by plan: an allowlist of argument lists, never a shell.

AGENTS.md forbids an unrestricted shell for the runtime model. This module is
the bounded alternative: a command line (spoken, "run command git status", or
from a model plan) is split into words and accepted only when it starts with
an allowlisted program and sub-command, every flag is one that rule lists, and
every other word is a plain relative name inside the approved project
(no ``/`` at the start, no ``..``, no ``~``, nothing that looks like a key
file). There is no shell, so ``|``, ``;``, ``&&``, ``$( )`` and redirections
cannot exist: those characters are refused before splitting. Those checks see
only words, so when a reading command (tier 0 or 1, git's aside) runs, every
word that names something in the project is looked up: a link, or a path
through one, is refused, since cat, head, grep, ls, code and the others follow
it out of the project; grep searches folders with -r, which follows no link
it finds (-R would), and rg is never given -L.

Risk is the rule's, in code: reading (git status, grep, ls, df, nvidia-smi,
ros2 topic list) is tier 0, opening a path in VS Code is tier 1, anything that
builds, runs project code or changes the repository (pytest, make, cmake,
colcon, cargo, git add/switch/stash) is tier 2 and waits for "approve".
A build target or script is known here only by its name: a make target, an
npm run script, a Python script or its words, or a cmake --target whose name
says publish, push, deploy, release or upload is tier 3 and waits for
"approve submit", and one whose name holds install is refused, since an
install can change the whole system (sudo inside a Makefile would reach the
real one). The list cannot see inside a Makefile, package.json or script: a
target named build that pushes still runs at tier 2.
Deleting, privileges, network fetch-and-run, commits and pushes are not on
the list at all and are refused by name. ``git fetch`` reaches only a remote
the project already has: its one word is a plain remote name (never an
address or a folder), and ``git remote`` must list it when it runs. Commands
run in the approved project folder, in their own process group (Stop ends
them), with a time limit and secret-looking environment variables removed.
The full output goes to state/commands/ (mode 600); what is spoken or shown
to a model is a short, scrubbed tail, treated as untrusted data.

Questions about this computer rather than a project (uname -r, uptime -p,
ip -brief address, ss -tuln, ps with a fixed column list, lscpu, lsblk,
xrandr --query, nmcli device status) are rules with ``project=False``: each
takes only the flags and sub-commands listed for it, and none of those changes
anything. ``ip route`` takes no further words, so ``ip route add`` is refused;
``hostname`` and ``date`` take no operand, which is how they would be set;
``xrandr`` is allowed only as ``--query`` or ``--current``. Such a command needs no
approved project: it runs in the project in view when there is one (so
``python3 --version`` there means the project's own Python), else in the home
folder. voice_os.clispeak turns plain questions into these lines.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os import readgit
from voice_os.cancel import end_group
from voice_os.devtools import _environment
from voice_os.files import ApprovedRoot
from voice_os.paths import STATE, open_private, private_dir
from voice_os.policy import keeps
from voice_os.projects import resolve
from voice_os.authgate import require

RUN_COMMAND = "run_command"
LOGS = STATE / "commands"
# CommandRun.log of a run in a read-only session, which keeps no log file.
NOT_KEPT = "not kept: this session changes no files"
READ_SECONDS = 30.0
WORK_SECONDS = 900.0
# How many logs each log folder keeps (state/commands, state/test-runs), the newest by their last change (W5-I B4,
# docs/log.d/2026-11-28-scrubbed-logs.decisions.md E4).
KEPT_LOGS = 200
# A log changed more recently than the longest a command or a test run may take may still be written: never removed.
RUNNING_SECONDS = WORK_SECONDS + 60.0
# A run's log when its output could not be scrubbed: none is written (fail closed).
NOT_SCRUBBED = "not kept: its output could not be checked for secrets"
SPOKEN_LINES = 4
OBSERVED_CHARS = 2400
MAX_LINE = 200
MAX_WORDS = 16
REMOTES_SECONDS = 5.0

_FORBIDDEN_MARKS = ("|", ";", "&", "$", "`", ">", "<", "\n", "\\", "(", ")", "{", "}", "'", '"')
_OPERAND = re.compile(r"^[A-Za-z0-9_.:=,+@%*?\[\]-][A-Za-z0-9_./:=,+@%*?\[\]-]*$")
_SECRET_NAME = re.compile(
    r"(^|/)(\.env(\..*)?|id_[a-z0-9]+|.*\.pem|.*\.key|.*\.p12|.*credentials.*|.*secret.*|.*password.*|"
    r"\.netrc|\.pgpass|\.npmrc|\.pypirc|.*token.*)$",
    re.IGNORECASE,
)
_SECRET_LINE = re.compile(
    r"(api[_-]?key|token|secret|password|authorization|bearer|sk-[A-Za-z0-9]{16,}|gsk_[A-Za-z0-9]{16,})",
    re.IGNORECASE,
)
# The first and last lines of a private key block: every line between them is withheld too.
_KEY_BEGIN = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
_KEY_END = re.compile(r"-----END [A-Z ]*PRIVATE KEY-----")
# Named so the refusal says "never" rather than "not on the list".
NEVER = frozenset(
    {
        "sudo", "su", "pkexec", "doas", "rm", "rmdir", "shred", "dd", "mkfs", "fdisk", "parted", "mount",
        "umount", "chmod", "chown", "chattr", "shutdown", "reboot", "poweroff", "halt", "systemctl", "service",
        "kill", "killall", "pkill", "curl", "wget", "nc", "ncat", "ssh", "scp", "rsync", "bash", "sh", "zsh",
        "fish", "eval", "exec", "env", "xargs", "crontab", "apt", "apt-get", "snap", "dpkg", "mv", "cp", "tee",
        "truncate", "ln",
    }
)
NEVER_GIT = frozenset({"push", "commit", "reset", "clean", "rebase", "merge", "rm", "gc", "filter-branch", "config"})
# A remote's name as git fetch takes it: no ":", "/", "@", "?", "=" or "%" (an address) and no leading "." (a folder).
_FETCH = ("git", "fetch")
_REMOTE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
# Rules whose words name what runs: every word (None), or only the word after a flag (cmake's --target).
_NAMED_RUNS: dict[tuple[str, ...], str | None] = {("make",): None, ("npm", "run"): None, ("python3",): None,
                                                  ("python",): None, ("cmake",): "--target"}
# A name holding one of these may publish beyond this computer: tier 3. One holding "install" is refused.
_PUBLISHES = ("publish", "push", "deploy", "release", "upload")
# W5-S B3 (AGENTS.md section 6: no delete without a tier-3 confirmation): a name holding one of these may delete files.
_DELETES = ("clean", "purge", "delete", "remove", "drop", "flush", "wipe", "reset", "destroy", "prune")
# Flags left off because they follow links out of the project, and the flag that does not.
_LINK_FLAGS = {("grep", "-R"): "-r"}


@dataclass(frozen=True)
class Rule:
    """``prefix`` is the program and sub-command words; ``flags`` ending in ``*`` match by prefix.

    ``paths``: the operands are paths inside the project (checked for ``..``, ``/`` and ``~``); False for names
    such as a program or a package. ``project``: the command reads the approved project folder; False for a
    question about this computer, which needs no approved project.
    """

    prefix: tuple[str, ...]
    tier: int
    flags: frozenset[str] = frozenset()
    operands: int = 0
    paths: bool = True
    project: bool = True

    def allows_flag(self, token: str) -> bool:
        if token in self.flags:
            return True
        if "-[0-9]*" in self.flags and re.fullmatch(r"-\d{1,4}", token):
            return True
        return any(
            flag.endswith("*") and not flag.startswith("-[") and token.startswith(flag[:-1]) for flag in self.flags
        )


def _rule(prefix: str, tier: int, flags: str = "", operands: int = 0, *, paths: bool = True,
          project: bool = True) -> Rule:
    return Rule(tuple(prefix.split()), tier, frozenset(flags.split()), operands, paths, project)


# df without the in-memory and snap filesystems, which are most of its lines on this laptop (14 lines, 6 disks).
_DF_REAL = "--exclude-type=tmpfs --exclude-type=squashfs --exclude-type=efivarfs --exclude-type=devtmpfs"


RULES: tuple[Rule, ...] = (
    # Tier 0: reading the project and this computer.
    _rule("git status", 0, "-s --short -b --branch --porcelain", 3),
    _rule("git log", 0, "--oneline --stat --graph --decorate --all -n -p --patch --since=* --author=* -[0-9]*", 3),
    _rule("git diff", 0, "--stat --cached --staged --name-only --name-status --shortstat", 3),
    _rule("git branch", 0, "-a -v -vv -r --list --show-current", 0),
    _rule("git show", 0, "--stat --name-only --oneline", 2),
    _rule("git remote", 0, "-v", 0),
    _rule("git blame", 0, "-L*", 1),
    _rule("git tag", 0, "--list -l", 0),
    _rule("git stash list", 0, "", 0),
    _rule("ls", 0, "-l -a -la -al -lh -lah -alh -R -1 -h -t -lt -ltr -S", 3),
    _rule("pwd", 0),
    _rule("tree", 0, "-L -d -a -I", 3),
    _rule("wc", 0, "-l -w -c", 6),
    _rule("head", 0, "-n -[0-9]*", 3),
    _rule("tail", 0, "-n -[0-9]*", 3),
    _rule("cat", 0, "-n", 2),
    # -I skips binary files; with no folder named, -r searches the working folder (an --exclude-dir=.* glob would
    # also exclude a "." given on the line, so voice_os.clispeak names none). No -R: it follows every link it finds.
    _rule("grep", 0, "-r -n -i -I -l -c -w -rn -rni -ri -in -nr -E -F -v --include=* --exclude=* --exclude-dir=* "
                     "-A -B -C -m", 4),
    _rule("rg", 0, "-n -i -l -c -w -F -t -g --type=* --glob=* -A -B -C -m", 4),
    # -not only negates a test, as in -not -path */.* (no -exec, -delete, -fprint or -prune).
    _rule("find", 0, "-name -iname -type -maxdepth -mindepth -path -newer -size -mtime -not", 6),
    _rule("du", 0, "-sh -h -s -d -d1 --max-depth=*", 2),
    _rule("file", 0, "-b", 3),
    _rule("stat", 0, "", 3),
    # This computer: no approved project is needed (Rule.project).
    _rule("df", 0, f"-h {_DF_REAL}", 1, paths=False, project=False),
    _rule("free", 0, "-h -m -g", 0, project=False),
    _rule("uname", 0, "-a -r -m -s", 0, project=False),
    _rule("uptime", 0, "-p", 0, project=False),
    _rule("whoami", 0, project=False),
    # No flags and no operands: "hostname NAME" and "date -s" would set them.
    _rule("hostname", 0, project=False),
    _rule("date", 0, project=False),
    _rule("nproc", 0, project=False),
    _rule("lscpu", 0, project=False),
    _rule("lsusb", 0, project=False),
    _rule("lspci", 0, project=False),
    _rule("lsblk", 0, "-d -e7", 0, project=False),
    # Only these ip forms; every other ip sub-command (link set, address add, route add, flush) is refused.
    _rule("ip -brief address", 0, project=False),
    _rule("ip -br a", 0, project=False),
    _rule("ip route", 0, project=False),
    # Listening sockets only: no -K (kill), no -p, no filter words.
    _rule("ss", 0, "-tuln -tln -uln", 0, project=False),
    # A fixed column list: the program name (comm), never its arguments, which can hold keys.
    _rule("ps -eo pid,comm,%cpu,%mem", 0, "--sort=-%cpu --sort=-%mem", 0, project=False),
    # Reading the screen layout; any other xrandr flag changes it. --current reads it without polling the outputs
    # again (xrandr(1)), which on some laptops makes the screen flicker.
    _rule("xrandr --query", 0, project=False),
    _rule("xrandr --current", 0, project=False),
    _rule("nmcli device status", 0, project=False),
    _rule("nvidia-smi", 0, "-L --query-gpu=* --format=*", 0, project=False),
    _rule("which", 0, "", 3, paths=False, project=False),
    _rule("python3 --version", 0, project=False),
    _rule("python --version", 0, project=False),
    _rule("node --version", 0, project=False),
    _rule("git --version", 0, project=False),
    _rule("gcc --version", 0, project=False),
    _rule("cmake --version", 0, project=False),
    _rule("pip list", 0, "--outdated", 0),
    _rule("pip show", 0, "", 3, paths=False),
    _rule("ros2 topic list", 0, "-t", 0),
    _rule("ros2 topic info", 0, "-v", 1, paths=False),
    _rule("ros2 node list", 0),
    _rule("ros2 pkg list", 0),
    _rule("docker ps", 0, "-a", 0),
    _rule("docker images", 0),
    # Tier 1: opens a window; reversible.
    _rule("code", 1, "-r -n -g", 2),
    # Only from a remote the project has: a plain name (_REMOTE), listed by git remote when it runs (_remote_problem).
    _rule("git fetch", 1, "--all --prune", 1, paths=False),
    # Tier 2: runs project code, builds, or changes the working tree. Waits for approve.
    _rule("python3 -m pytest", 2, "-q -x -v -k -s --lf --ff -m --maxfail=*", 3),
    _rule("python -m pytest", 2, "-q -x -v -k -s --lf --ff -m --maxfail=*", 3),
    _rule("pytest", 2, "-q -x -v -k -s --lf --ff -m --maxfail=*", 3),
    _rule("python3", 2, "", 4),
    _rule("python", 2, "", 4),
    _rule("make", 2, "-j* -C -k", 3),
    _rule("cmake", 2, "-S -B -G --build -j* --parallel --target --config -D*", 6),
    _rule("ctest", 2, "--test-dir --output-on-failure -R -j*", 3),
    _rule("colcon build", 2, "--packages-select --symlink-install --packages-up-to --cmake-args -D*", 6),
    _rule("colcon test", 2, "--packages-select", 3),
    _rule("catkin build", 2, "", 3, paths=False),
    _rule("cargo build", 2, "--release -p", 1),
    _rule("cargo test", 2, "--release -p --quiet", 2),
    _rule("cargo check", 2, "", 0),
    _rule("npm test", 2, "--silent", 0),
    _rule("npm run", 2, "--silent", 1, paths=False),
    _rule("go build", 2, "", 2),
    _rule("go test", 2, "-v -run", 2),
    _rule("git add", 2, "-p -A -u", 6),
    _rule("git switch", 2, "-c", 1, paths=False),
    _rule("git checkout -b", 2, "", 1, paths=False),
    _rule("git stash", 2, "", 0),
    _rule("git stash pop", 2, "", 0),
)


@dataclass(frozen=True)
class CommandLine:
    """A checked line; ``publishes`` is the target or script name that says it may publish (tier 3), else "";
    ``deletes`` the one that says it may delete files (tier 3, W5-S B3), else ""."""

    argv: tuple[str, ...]
    rule: Rule
    publishes: str = ""
    deletes: str = ""

    @property
    def tier(self) -> int:
        return max(self.rule.tier, 3) if self.publishes or self.deletes else self.rule.tier

    def shown(self) -> str:
        return " ".join(self.argv)

    def goal(self) -> str:
        """What the step does, read inside "Say approve to ...", so it stays lower case."""
        said = f"run {self.shown()}"
        if self.publishes:
            return f"{said}, which may publish or push outside this computer"
        return f"{said}, which may delete files" if self.deletes else said


def _match(words: list[str]) -> Rule | None:
    """The longest rule whose prefix starts ``words``."""
    best: Rule | None = None
    for rule in RULES:
        size = len(rule.prefix)
        if tuple(words[:size]) == rule.prefix and (best is None or size > len(best.prefix)):
            best = rule
    return best


def _named_effect(words: list[str], rule: Rule) -> tuple[str, str]:
    """("install", "publish" or "delete", the word) when a target or script name says so; ("", "") otherwise."""
    if rule.prefix not in _NAMED_RUNS:
        return "", ""
    after = _NAMED_RUNS[rule.prefix]
    rest = words[len(rule.prefix):]
    if after is None:
        names = [word for word in rest if not word.startswith("-")]
    else:
        names = [word for before, word in zip(rest, rest[1:], strict=False) if before == after]
    for kind, found in (("install", ("install",)), ("publish", _PUBLISHES), ("delete", _DELETES)):
        for word in names:
            if any(name in word.casefold() for name in found):
                return kind, word
    return "", ""


def _operand_problem(token: str, rule: Rule) -> str:
    if rule.prefix == _FETCH and not _REMOTE.fullmatch(token):
        return ("git fetch takes only the name of a remote the project already has, such as origin, never an address "
                "or a folder")
    if not _OPERAND.match(token):
        return f"{token} is not a plain name"
    # git's <revision>:<path> names a file after its first ":" (git show HEAD:.env), VS Code's -g <file>:<line>
    # before it: the path part gets every check the whole word gets.
    places = (token, token.partition(":")[2]) if rule.prefix[0] == "git" and ":" in token else (token,)
    return _place_problem(token, rule, places)


def _place_problem(token: str, rule: Rule, places: tuple[str, ...]) -> str:
    """Why ``token`` is refused when any of ``places`` (the word, or the parts of it naming a path) leads outside
    the project or names a secret file ("" when none does). A NAME=value word (make PREFIX=/usr, a script's
    out=~/x) and a -DNAME=value flag (cmake, colcon) name a path after their first "=", so that part is checked too."""
    places = (*places, *(word.partition("=")[2] for word in places if "=" in word))
    if rule.paths and any(place.startswith(("/", "~")) or ".." in place.split("/") for place in places):
        return f"{token} points outside the project"
    if any(_SECRET_NAME.search(part) for place in (token, *places) for part in (place, *place.split(":"))):
        return f"{token} looks like a secret file"
    return ""


def parse_line(line: str) -> CommandLine | str:
    """The checked command, or why it is refused (a sentence to say)."""
    line = " ".join(line.split())
    if not line:
        return "Say which command to run."
    if len(line) > MAX_LINE:
        return "That command is too long."
    if any(mark in line for mark in _FORBIDDEN_MARKS):
        return "Commands run without a shell, so pipes, quotes, redirection and chaining are refused."
    try:
        words = shlex.split(line)
    except ValueError:
        return "I could not split that command."
    if not words or len(words) > MAX_WORDS:
        return "That command has too many words."
    program = words[0]
    if program in NEVER or program.startswith(("/", ".")):
        return f"{program} is never run by Voice OS."
    if program == "git" and len(words) > 1 and words[1] in NEVER_GIT:
        return f"git {words[1]} is never run by Voice OS; do it yourself."
    rule = _match(words)
    if rule is None:
        return f"{' '.join(words[:2])} is not on the command allowlist."
    effect, named = _named_effect(words, rule)
    if effect == "install":
        return f"{' '.join(words)} is never run by Voice OS: installing can change the whole system; do it yourself."
    operands = 0
    for token in words[len(rule.prefix):]:
        if token.startswith("-"):
            if not rule.allows_flag(token):
                instead = _LINK_FLAGS.get((rule.prefix[0], token))
                if instead:
                    return (f"{rule.prefix[0]} {token} follows links out of the project; say {rule.prefix[0]} "
                            f"{instead}, which does not.")
                return f"The flag {token} is not allowed for {' '.join(rule.prefix)}."
            # cmake -DCMAKE_INSTALL_PREFIX=/usr: the define's value is a word like any other.
            problem = _place_problem(token, rule, (token[2:],)) if token.startswith("-D") and "=" in token else ""
            if problem:
                return f"I did not run it: {problem}."
            continue
        problem = _operand_problem(token, rule)
        if problem:
            return f"I did not run it: {problem}."
        operands += 1
    if operands > rule.operands:
        return f"{' '.join(rule.prefix)} takes at most {rule.operands} names here."
    if rule.prefix[0] in {"python", "python3"} and len(rule.prefix) == 1:
        script = next((word for word in words[1:] if not word.startswith("-")), "")
        if not script.endswith(".py"):
            return "Python runs only a .py file from the project."
    return CommandLine(tuple(words), rule, named if effect == "publish" else "", named if effect == "delete" else "")


def tier_of(line: str) -> int:
    """Tier for ``line``: the rule's, or 4 for anything refused."""
    checked = parse_line(line)
    return 4 if isinstance(checked, str) else checked.tier


# W5-S B2 (docs/log.d/2026-11-27-untrusted-steps.decisions.md D2): the lines whose output is a project file's text
# (or whatever the project's own code prints), so their reply and the autopilot's "last command" line count as project
# files as well as command output. Listings, counts, questions about this computer and test or build reports are
# command output only (cloud_command_output's documented purpose: test failures); git log only with a patch.
CONTENT_RULES = frozenset({("cat",), ("head",), ("tail",), ("grep",), ("rg",), ("git", "show"), ("git", "diff"),
                           ("git", "blame"), ("python3",), ("python",), ("npm", "run")})


def prints_content(line: str) -> bool:
    """Whether ``line`` prints project content; a line the allowlist refuses counts (fail closed)."""
    checked = parse_line(line)
    if isinstance(checked, str):
        return True
    patch = checked.rule.prefix == ("git", "log") and not {"-p", "--patch"}.isdisjoint(checked.argv)
    return checked.rule.prefix in CONTENT_RULES or patch


@dataclass
class CommandRun:
    """One finished command; ``project`` is the approved root it ran in, "" when it ran for this computer alone."""

    project: str
    command: str
    exit_code: int | None
    seconds: float
    output: str
    log: str
    timed_out: bool = False

    def lines(self) -> list[str]:
        """Every non-empty output line, scrubbed: a secret-looking line, a named secret's value on the lines after its
        name, and each line of a private key, is "[withheld]". Scrubbed whole, then the blank lines dropped (E13)."""
        output = self.output.splitlines()
        return [shown for line, shown in zip(output, _shown_lines(output), strict=True) if line.strip()]

    def tail(self, lines: int = SPOKEN_LINES) -> list[str]:
        return self.lines()[-lines:]

    def observed(self) -> str:
        """The output a model may see: scrubbed and cut, labelled as data."""
        text = "\n".join(_shown_lines(self.output.splitlines()))
        if len(text) > OBSERVED_CHARS:
            text = "[earlier output cut]\n" + text[-OBSERVED_CHARS:]
        return text

    def summary(self) -> str:
        if self.timed_out:
            return f"{self.command} ran too long, so I stopped it."
        state = "finished" if self.exit_code == 0 else f"ended with exit code {self.exit_code}"
        tail = self.tail()
        where = f"in {self.project}" if self.project else "on this computer"
        said = f"Ran {self.command} {where}: it {state}."
        if tail:
            said += " Last lines: " + " / ".join(line[:120] for line in tail)
        return said


def _shown(line: str) -> str:
    """The line as it may be said or shown to a model: "[withheld]" when it names a secret or holds anything
    voice_os.llm.scrub cuts (a token by its prefix, a JSON web token, a password inside an address)."""
    from voice_os.llm import scrub

    return "[withheld]" if _SECRET_LINE.search(line) or scrub(line) != line else line.rstrip()


def _shown_lines(lines: list[str]) -> list[str]:
    """Each line as _shown gives it, the lines that hold a named secret's value after its name withheld (as project
    files and the log are: files._value_lines, W5-I E13), and every line of a private key block withheld, from its
    first line to its last."""
    from voice_os.files import _value_lines

    values = _value_lines(lines)
    shown: list[str] = []
    inside = False
    for index, line in enumerate(lines):
        inside = inside or _KEY_BEGIN.search(line) is not None
        shown.append("[withheld]" if inside or index in values else _shown(line))
        if inside and _KEY_END.search(line):
            inside = False
    return shown


def _log_text(header: str, output: str) -> str:
    """What a log may hold (W5-I E7): the header, the command and the approved folder as the reply names them, with a
    key's shape cut (files.scrub_text), since code reads it back (clispeak.verify_cli_answer, agentjobs); and the
    output through files._withhold: every line with a secret, a named secret's value on the lines after its name, a
    private key block whole; and a line that names a secret (_names_a_secret, E12 and N-run-14: "--password X",
    "token X", "--db_password X"). A word such as token inside a path or a test id stays (fixes.failing_files reads its
    path), and a line the fix loop reads a path from keeps the path when a secret's name is after it (_PATH_HEAD,
    N-run-15): "FAILED tests/test_auth.py::test_login [withheld]"."""
    from voice_os.files import _withhold, scrub_text

    body, _count = _withhold(output, "[withheld]")
    lines = []
    for line in body.split("\n"):
        head = _PATH_HEAD.match(line)
        if _names_a_secret(line[head.end():] if head else line):
            line = f"{head.group()} [withheld]" if head else "[withheld]"
        lines.append(line)
    body = "\n".join(lines)
    return "\n".join([scrub_text(header), *([body] if body else [])]) + "\n"


# The start of a line the fix loop reads a file from (fixes._NODE and fixes._TRACE): a pytest "FAILED path.py::test",
# a frame "path.py:N:" and a traceback's 'File "path.py", line N,'. A path or a test id is never a secret's name
# (_names_a_secret), so what is after it is what _log_text judges and withholds.
_PATH_HEAD = re.compile(r'(?:FAILED|ERROR) [\w./-]+\.py(?:::\S*)?|\s*[\w./-]+\.py:\d+:|\s*File "[^"\n]+\.py", line \d+,?')
# What may follow a secret's word in a name (_names_a_secret, N-run-14): a short ending (SECRET_KEY, password_hash,
# tokenValue, token_v2), then nothing that joins the name to a longer word (tokenizer, test_token_refresh, secret.txt).
_NAME_END = re.compile(r"(?:[_.-]?(?:key|hash|value|b64|base64|id|v?\d+))?(?![A-Za-z0-9]|[_.][A-Za-z0-9])",
                       re.IGNORECASE)


def _names_a_secret(line: str) -> bool:
    """True when ``line`` names a secret (W5-I E12, N-run-14): a _SECRET_LINE word that stands alone ("--password X",
    "token X") or that ends a name it is joined into by "_", "." or "-" or in camel case ("--db_password X",
    "MY_API_KEY X", "--accessToken X", "spring.datasource.password X"), with at most a short ending after it
    (_NAME_END: "SECRET_KEY X"); not inside a longer word ("tokenizer", "max_tokens", "test_token_refresh"), and not
    in a run of characters between spaces that holds "/" or "::", so not in a path or a test id."""
    for chunk in line.split():
        if "/" in chunk or "::" in chunk:
            continue
        for found in _SECRET_LINE.finditer(chunk):
            start = found.start()
            before = chunk[start - 1] if start else ""
            camel = (before.islower() or before.isdigit()) and chunk[start].isupper()
            if (not before.isalnum() or camel) and _NAME_END.match(chunk, found.end()):
                return True
    return False


def write_log(log: Path, header: str, output: str) -> str:
    """Write ``log`` (mode 600) through _log_text, then prune its folder: the log's path, or NOT_SCRUBBED when the
    scrubber failed and nothing was written (W5-I B4, E4 and E7: a log never holds a secret)."""
    try:
        text = _log_text(header, output)
    except Exception:
        return NOT_SCRUBBED
    with os.fdopen(open_private(log, os.O_WRONLY | os.O_TRUNC), "w", encoding="utf-8") as handle:
        handle.write(text)
    prune_logs(log.parent)
    return str(log)


def prune_logs(folder: Path) -> None:
    """Remove the oldest ``*.log`` files in ``folder`` beyond the newest KEPT_LOGS: only regular files directly in it (a
    link is never followed or removed; a folder that is a link is left alone), never one changed in the last
    RUNNING_SECONDS, which a run may still be writing. A failure leaves the logs."""
    try:
        if folder.is_symlink():
            return
        logs: list[tuple[float, str]] = []
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.name.endswith(".log") and entry.is_file(follow_symlinks=False):
                    logs.append((entry.stat(follow_symlinks=False).st_mtime, entry.name))
    except OSError:
        return
    logs.sort(reverse=True)
    recent = time.time() - RUNNING_SECONDS
    for changed, name in logs[KEPT_LOGS:]:
        if changed < recent:
            try:
                (folder / name).unlink()
            except OSError:
                continue


def _command_environment() -> dict[str, str]:
    """The environment without secret-looking names, and without git's numbered config variables.

    The secret filter drops GIT_CONFIG_KEY_<n> ("key") but would keep GIT_CONFIG_COUNT,
    and git then refuses to start ("missing config key"); the whole set goes together.
    """
    return {name: value for name, value in _environment().items() if not name.startswith("GIT_CONFIG_")}


def _git_read(command: CommandLine) -> bool:
    """A tier-0 git read in a project (git status, diff, log ...): run through voice_os.readgit."""
    return command.rule.prefix[0] == "git" and command.rule.tier == 0 and command.rule.project


def _argv(command: CommandLine, root: Path | None) -> list[str]:
    """Project Python for python and pytest when the project has a virtual environment; none outside a project."""
    argv = list(command.argv)
    if argv[0] in {"python", "python3", "pytest"}:
        places = (root / ".venv" / "bin" / "python", root / "venv" / "bin" / "python") if root is not None else ()
        python = "python3"
        for candidate in places:
            if candidate.is_file():
                if candidate.is_symlink() and not (candidate.parent.parent / "pyvenv.cfg").is_file():
                    python = sys.executable
                else:
                    python = str(candidate)
                break
        argv = [python, "-m", "pytest", *argv[1:]] if argv[0] == "pytest" else [python, *argv[1:]]
    return argv


def _remote_problem(command: CommandLine, root: ApprovedRoot) -> str:
    """Why git fetch with a name is refused now: the name is none of the remotes ``git remote`` lists in the project
    ("" when it is one, or when no name was given). git reads a word that names no remote as a folder or an address
    (``git fetch other`` fetches from ./other), so the project's own remotes are read when the command runs."""
    named = [word for word in command.argv[len(command.rule.prefix):] if not word.startswith("-")]
    if command.rule.prefix != _FETCH or not named:
        return ""
    # Read as a tier-0 git read is (voice_os.readgit): nothing the project's config names runs for the list either.
    prepared = readgit.prepare(root.path, ["remote"], _command_environment())
    if isinstance(prepared, str):
        return prepared
    try:
        listed = subprocess.run(prepared.argv, env=prepared.env, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=REMOTES_SECONDS, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return f"I could not list the remotes of {root.name}, so I did not fetch."
    remotes = listed.stdout.split() if listed.returncode == 0 else []
    if named[0] in remotes:
        return ""
    have = ", ".join(remotes) or "none"
    return (f"I did not run it: {named[0]} is not a remote of {root.name} (its remotes: {have}), and git fetch "
            "takes only a remote the project already has.")


# The only keys of the project's own config (scope local or worktree: .git/config, config.worktree and anything they
# include; include.path itself is not here) that git fetch may honour. Round 4: three rounds of bad names each
# missed one (core.sshCommand ..., core.alternateRefsCommand, http.cookieFile with http.saveCookies), so any other
# key refuses the fetch, named. What git init, git clone, git remote add, git submodule add and branch tracking
# write, and a few settings of pull and fetch itself. Lower case, as git config --list gives names; core.worktree is
# checked as a tier-0 read checks it (voice_os.readgit). The user's own config is not limited.
_FETCH_KEYS = re.compile(
    r"^(?:core\.(?:repositoryformatversion|filemode|bare|logallrefupdates|ignorecase|precomposeunicode|symlinks|"
    r"worktree)|extensions\.(?:objectformat|worktreeconfig|refstorage)|"
    r"remote\.[^\n]+\.(?:url|fetch|tagopt|prune|prunetags|mirror)|branch\.[^\n]+\.(?:remote|merge|rebase)|"
    r"submodule\.[^\n]+\.(?:url|active)|user\.(?:name|email)|pull\.(?:rebase|ff)|fetch\.(?:prune|prunetags)|"
    r"init\.defaultbranch)$")
# A remote address through a transport helper: "<transport>::<address>" (git-remote-<transport>).
_TRANSPORT = re.compile(r"^([A-Za-z0-9][A-Za-z0-9+.-]*)::")
# What every fetch gets on top: no hook (a planted .git/hooks/reference-transaction), no fsmonitor, no alternate refs
# command, no fd:: or ext:: transport (also through a user's own url.insteadOf), no cookie saved (a user's own
# http.cookieFile with http.saveCookies would let the server write it), no submodule fetch (each runs with its own
# config) and no automatic maintenance afterwards.
_FETCH_SETTINGS = (("core.hooksPath", "/dev/null"), ("core.fsmonitor", "false"), ("core.alternateRefsCommand", ""),
                   ("http.saveCookies", "false"), ("http.cookieFile", ""), ("protocol.fd.allow", "never"),
                   ("protocol.ext.allow", "never"), ("fetch.recurseSubmodules", "false"),
                   ("maintenance.auto", "false"), ("gc.auto", "0"))


def _fetch_environment(root: ApprovedRoot, env: dict[str, str]) -> dict[str, str] | str:
    """git fetch's environment with _FETCH_SETTINGS, or why it is refused: the project's own config sets a key that is
    not on _FETCH_KEYS (or a core.worktree outside the project), or the config cannot be read in time (fails
    closed)."""
    try:
        listed = subprocess.run(["git", "-C", str(root.path), "config", "--list", "--show-scope", "-z"], env=env,
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=REMOTES_SECONDS, check=False)
    except (OSError, subprocess.TimeoutExpired):
        listed = None
    if listed is None or listed.returncode != 0:
        return f"I did not run it: the git configuration of {root.name} could not be read, so I did not fetch."
    parts = listed.stdout.decode("utf-8", errors="replace").split("\0")
    for scope, entry in zip(parts[0::2], parts[1::2], strict=False):
        name, _newline, value = entry.partition("\n")
        if scope not in {"local", "worktree"}:
            continue
        helper = _TRANSPORT.match(value) if name.startswith("remote.") and name.endswith(".url") else None
        if helper:
            # fd::0,1 would talk to git's own stdin and stdout and hang until the time limit; ext:: runs a command.
            remote = name[len("remote."):-len(".url")]
            return (f"I did not run it: the remote {remote} of {root.name} goes through git's {helper.group(1)} "
                    f"transport helper (an address starting with \"{helper.group(1)}::\"), which git fetch may not "
                    "use here. Fetch it yourself in a terminal.")
        if not _FETCH_KEYS.match(name) or (name == "core.worktree" and readgit.outside(root.path, value, env)):
            return (f"I did not run it: {root.name}'s own git configuration sets {name}, which git fetch may not "
                    "honour here. Fetch it yourself in a terminal, or remove that setting from the project's "
                    ".git/config.")
    fetched = {name: value for name, value in env.items() if not name.startswith("GIT_CONFIG_")}
    fetched["GIT_CONFIG_COUNT"] = str(len(_FETCH_SETTINGS))
    for number, (key, value) in enumerate(_FETCH_SETTINGS):
        fetched[f"GIT_CONFIG_KEY_{number}"] = key
        fetched[f"GIT_CONFIG_VALUE_{number}"] = value
    return fetched


def _link_problem(command: CommandLine, root: ApprovedRoot) -> str:
    """Why a reading command is refused when it runs: a word names a link in the project, or a path through one, or
    leads outside it ("" when none does). cat, head, grep, ls, code and the other readers (tier 0 and 1) follow a link
    given to them, so a cloned project's notes -> ~/.ssh/... would be read out (voice_os.clispeak never follows one
    either). git reads a link as the text it holds and refuses a path beyond one, so its words are not looked up;
    a tier-2 command runs the project's own code, which can read anything, and is left to its approval."""
    rule = command.rule
    if not rule.paths or rule.tier > 1 or rule.prefix[0] == "git":
        return ""
    top = root.path.resolve()
    for word in command.argv[len(rule.prefix):]:
        if word.startswith("-"):
            continue
        # code -g <file>:<line> opens the file before the ":".
        for name in dict.fromkeys((word, word.partition(":")[0])):
            path = root.path
            for part in Path(name).parts:
                path = path / part
                if path.is_symlink():
                    return (f"I did not run it: {word} is a link or goes through one, and I read only files inside "
                            f"{root.name}, never through a link.")
                if not path.exists():
                    break
            else:
                if not path.resolve().is_relative_to(top):
                    return f"I did not run it: {word} is outside {root.name}."
    return ""


def _start(argv: list[str], folder: Path, env: dict[str, str]) -> subprocess.Popen[bytes]:
    """One allowlisted command, started in a session of its own (the effect guard's spawn primitive)."""
    require("spawn", "commands._start")
    return subprocess.Popen(argv, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, start_new_session=True)


def _start_fetch(argv: list[str], folder: Path, env: dict[str, str]) -> subprocess.Popen[bytes]:
    """``git fetch``: a command that reaches the network (the effect guard's network primitive, then spawn's)."""
    require("network", "commands._start_fetch")
    return _start(argv, folder, env)


def run_command(arguments: dict[str, str], ctx: Any) -> str:
    checked = parse_line(arguments["line"])
    if isinstance(checked, str):
        return checked
    wanted = arguments.get("project", "this")
    root, problem = resolve({"project": wanted}, ctx)
    # A question about this computer runs in the project in view when there is one, else in the home folder;
    # a project that was named and is not approved is said, never swapped for another folder.
    if root is None and (checked.rule.project or wanted != "this"):
        return problem
    folder = root.path if root is not None else Path(getattr(ctx, "home", None) or Path.home())
    ctx.cancel.check()
    problem = (_remote_problem(checked, root) or _link_problem(checked, root)) if root is not None else ""
    if problem:
        return problem
    argv, env = _argv(checked, root.path if root is not None else None), _command_environment()
    if root is not None and _git_read(checked):
        # A tier-0 git read runs nothing the project's git config names, or does not run (voice_os.readgit).
        prepared = readgit.prepare(root.path, argv[1:], env)
        if isinstance(prepared, str):
            return prepared
        argv, env = prepared.argv, prepared.env
    elif root is not None and checked.rule.prefix == _FETCH:
        fetching = _fetch_environment(root, env)
        if isinstance(fetching, str):
            return fetching
        env = fetching
    private_dir(LOGS)
    started = time.monotonic()
    limit = READ_SECONDS if checked.tier == 0 else WORK_SECONDS
    try:
        start = _start_fetch if checked.rule.prefix == _FETCH else _start
        process = start(argv, folder, env)
    except OSError as error:
        return f"I could not start {checked.shown()}: {error.strerror or error}."
    ctx.cancel.track(process)
    # Past its time limit it gets SIGTERM, then SIGKILL, and the wait for its output is bounded (voice_os.cancel).
    output_bytes, timed_out = end_group(process, limit)
    # Ended and waited for: a later Stop must not signal its process id, which may be another program's now.
    ctx.cancel.untrack(process)
    output = output_bytes.decode("utf-8", errors="replace")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    name = root.name if root is not None else ""
    log = LOGS / f"{name or 'computer'}-{stamp}-{checked.argv[0]}.log"
    kept = NOT_KEPT
    if keeps(ctx):
        # Made 600 when it is created (voice_os.paths), never readable by others for a moment before a chmod. A
        # read-only session keeps no log (voice_os.policy.persists): the output is said and held for the session.
        # Written through _log_text (W5-I E7, E12), or not written at all, and the folder pruned (B4, E4).
        kept = write_log(log, f"$ {checked.shown()}  (in {folder})", output)
    ctx.cancel.check()
    run = CommandRun(name, checked.shown(), process.returncode, time.monotonic() - started, output, kept, timed_out)
    ctx.notes["command"] = run
    if root is not None:
        ctx.notes["project"] = root.name
    return run.summary()


# The tier-0 reads whose exit 1 still means they read what they were asked to: what that exit says. Any other
# non-zero exit of a read is a failure, whatever its output (stderr is in it: "cat: x: No such file").
_READ_EXITS: dict[tuple[str, ...], str] = {
    ("grep",): "no match",
    ("rg",): "no match",
    ("find",): "find: some folders could not be read",
    ("du",): "du: some folders could not be read",
    ("which",): "which: not found",
    ("pip", "show"): "pip show: not installed",
}
# Of those, the reads that also exit 1 when they read nothing at all ("find nothere"): verified only with a line of
# their output that is not their own complaint, so a found file or a size is there.
_PARTIAL = frozenset({("find",), ("du",)})


def verify_run_command(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """Verified when the command exited 0, so a failed build, switch, script or read is never recorded as done and a
    later plan step does not build on a state never reached. The one exception is a tier-0 read whose exit 1 means a
    partial read or no match (_READ_EXITS; for find and du only with a result line, _PARTIAL): verified, and the
    evidence says what that exit means."""
    run = ctx.notes.get("command")
    if not isinstance(run, CommandRun) or run.timed_out or run.exit_code is None or not said.startswith("Ran "):
        return False, said
    if run.exit_code == 0:
        return True, f"exit 0; log {run.log}"
    checked = parse_line(arguments.get("line", ""))
    meaning = "" if isinstance(checked, str) or checked.tier != 0 else _READ_EXITS.get(checked.rule.prefix, "")
    if run.exit_code == 1 and meaning and not isinstance(checked, str):
        if checked.rule.prefix in _PARTIAL:
            own = f"{checked.argv[0]}:"
            if not any(line.strip() and not line.startswith(own) for line in run.output.splitlines()):
                return False, f"exit 1 ({checked.argv[0]} read nothing); log {run.log}"
        return True, f"exit 1 ({meaning}); log {run.log}"
    return False, f"exit {run.exit_code}; log {run.log}"


_SPOKEN = re.compile(r"^(?i:please\s+)?(?i:run|execute)\s+(?i:the\s+)?(?i:command)\s+(?P<line>.+)$")


def spoken_line(text: str) -> str | None:
    """The command in "run command git status", or None when ``text`` is not that form."""
    found = _SPOKEN.match(" ".join(text.split()))
    return found.group("line").strip() if found else None
