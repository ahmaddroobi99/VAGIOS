"""Developer commands by voice or by plan: an allowlist of argument lists, never a shell.

AGENTS.md forbids an unrestricted shell for the runtime model. This module is
the bounded alternative: a command line (spoken, "run command git status", or
from a model plan) is split into words and accepted only when it starts with
an allowlisted program and sub-command, every flag is one that rule lists, and
every other word is a plain relative name inside the approved project
(no ``/`` at the start, no ``..``, no ``~``, nothing that looks like a key
file). There is no shell, so ``|``, ``;``, ``&&``, ``$( )`` and redirections
cannot exist: those characters are refused before splitting.

Risk is the rule's, in code: reading (git status, grep, ls, df, nvidia-smi,
ros2 topic list) is tier 0, opening a path in VS Code is tier 1, anything that
builds, runs project code or changes the repository (pytest, make, cmake,
colcon, cargo, git add/switch/stash) is tier 2 and waits for "approve".
Deleting, privileges, network fetch-and-run, commits and pushes are not on
the list at all and are refused by name. Commands run in the approved
project folder, in their own process group (Stop ends them), with a time
limit and secret-looking environment variables removed. The full output goes
to state/commands/ (mode 600); what is spoken or shown to a model is a short,
scrubbed tail, treated as untrusted data.
"""

from __future__ import annotations

import os
import re
import shlex
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.devtools import _environment
from voice_os.paths import STATE
from voice_os.projects import resolve

RUN_COMMAND = "run_command"
LOGS = STATE / "commands"
READ_SECONDS = 30.0
WORK_SECONDS = 900.0
SPOKEN_LINES = 4
OBSERVED_CHARS = 2400
MAX_LINE = 200
MAX_WORDS = 16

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


@dataclass(frozen=True)
class Rule:
    """``prefix`` is the program and sub-command words; ``flags`` ending in ``*`` match by prefix."""

    prefix: tuple[str, ...]
    tier: int
    flags: frozenset[str] = frozenset()
    operands: int = 0
    paths: bool = True

    def allows_flag(self, token: str) -> bool:
        if token in self.flags:
            return True
        if "-[0-9]*" in self.flags and re.fullmatch(r"-\d{1,4}", token):
            return True
        return any(
            flag.endswith("*") and not flag.startswith("-[") and token.startswith(flag[:-1]) for flag in self.flags
        )


def _rule(prefix: str, tier: int, flags: str = "", operands: int = 0, *, paths: bool = True) -> Rule:
    return Rule(tuple(prefix.split()), tier, frozenset(flags.split()), operands, paths)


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
    _rule("grep", 0, "-r -R -n -i -l -c -w -rn -rni -ri -in -nr -E -F -v --include=* --exclude=* --exclude-dir=* -A -B -C -m", 4),
    _rule("rg", 0, "-n -i -l -c -w -F -t -g --type=* --glob=* -A -B -C -m", 4),
    _rule("find", 0, "-name -iname -type -maxdepth -mindepth -path -newer -size -mtime", 6),
    _rule("du", 0, "-sh -h -s -d -d1 --max-depth=*", 2),
    _rule("df", 0, "-h", 1, paths=False),
    _rule("free", 0, "-h -m -g", 0),
    _rule("uname", 0, "-a -r -m", 0),
    _rule("uptime", 0),
    _rule("nproc", 0),
    _rule("lscpu", 0),
    _rule("lsusb", 0),
    _rule("lsblk", 0),
    _rule("nvidia-smi", 0, "-L --query-gpu=* --format=*", 0),
    _rule("which", 0, "", 3, paths=False),
    _rule("python3 --version", 0),
    _rule("python --version", 0),
    _rule("gcc --version", 0),
    _rule("cmake --version", 0),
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
    argv: tuple[str, ...]
    rule: Rule

    @property
    def tier(self) -> int:
        return self.rule.tier

    def shown(self) -> str:
        return " ".join(self.argv)


def _match(words: list[str]) -> Rule | None:
    """The longest rule whose prefix starts ``words``."""
    best: Rule | None = None
    for rule in RULES:
        size = len(rule.prefix)
        if tuple(words[:size]) == rule.prefix and (best is None or size > len(best.prefix)):
            best = rule
    return best


def _operand_problem(token: str, rule: Rule) -> str:
    if not _OPERAND.match(token):
        return f"{token} is not a plain name"
    if rule.paths and (token.startswith(("/", "~")) or ".." in token.split("/")):
        return f"{token} points outside the project"
    if _SECRET_NAME.search(token):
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
    operands = 0
    for token in words[len(rule.prefix):]:
        if token.startswith("-"):
            if not rule.allows_flag(token):
                return f"The flag {token} is not allowed for {' '.join(rule.prefix)}."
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
    return CommandLine(tuple(words), rule)


def tier_of(line: str) -> int:
    """Tier for ``line``: the rule's, or 4 for anything refused."""
    checked = parse_line(line)
    return 4 if isinstance(checked, str) else checked.tier


@dataclass
class CommandRun:
    project: str
    command: str
    exit_code: int | None
    seconds: float
    output: str
    log: str
    timed_out: bool = False

    def tail(self, lines: int = SPOKEN_LINES) -> list[str]:
        kept = [_shown(line) for line in self.output.splitlines() if line.strip()]
        return kept[-lines:]

    def observed(self) -> str:
        """The output a model may see: scrubbed and cut, labelled as data."""
        text = "\n".join(_shown(line) for line in self.output.splitlines())
        if len(text) > OBSERVED_CHARS:
            text = "[earlier output cut]\n" + text[-OBSERVED_CHARS:]
        return text

    def summary(self) -> str:
        if self.timed_out:
            return f"{self.command} ran too long, so I stopped it."
        state = "finished" if self.exit_code == 0 else f"ended with exit code {self.exit_code}"
        tail = self.tail()
        said = f"Ran {self.command} in {self.project}: it {state}."
        if tail:
            said += " Last lines: " + " / ".join(line[:120] for line in tail)
        return said


def _shown(line: str) -> str:
    return "[withheld]" if _SECRET_LINE.search(line) else line.rstrip()


def _command_environment() -> dict[str, str]:
    """The environment without secret-looking names, and without git's numbered config variables.

    The secret filter drops GIT_CONFIG_KEY_<n> ("key") but would keep GIT_CONFIG_COUNT,
    and git then refuses to start ("missing config key"); the whole set goes together.
    """
    return {name: value for name, value in _environment().items() if not name.startswith("GIT_CONFIG_")}


def _argv(command: CommandLine, root: Path) -> list[str]:
    """Project Python for python and pytest when the project has a virtual environment."""
    argv = list(command.argv)
    if argv[0] in {"python", "python3", "pytest"}:
        python = next(
            (str(path) for path in (root / ".venv" / "bin" / "python", root / "venv" / "bin" / "python") if path.is_file()),
            "python3",
        )
        argv = [python, "-m", "pytest", *argv[1:]] if argv[0] == "pytest" else [python, *argv[1:]]
    return argv


def run_command(arguments: dict[str, str], ctx: Any) -> str:
    checked = parse_line(arguments["line"])
    if isinstance(checked, str):
        return checked
    root, problem = resolve({"project": arguments.get("project", "this")}, ctx)
    if root is None:
        return problem
    ctx.cancel.check()
    LOGS.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    limit = READ_SECONDS if checked.tier == 0 else WORK_SECONDS
    try:
        process = subprocess.Popen(
            _argv(checked, root.path), cwd=root.path, env=_command_environment(), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
        )
    except OSError as error:
        return f"I could not start {checked.shown()}: {error.strerror or error}."
    ctx.cancel.track(process)
    timed_out = False
    try:
        output_bytes, _ = process.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except OSError:
            pass
        output_bytes, _ = process.communicate()
    output = output_bytes.decode("utf-8", errors="replace")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = LOGS / f"{root.name}-{stamp}-{checked.argv[0]}.log"
    log.write_text(f"$ {checked.shown()}  (in {root.path})\n{output}", encoding="utf-8")
    log.chmod(0o600)
    ctx.cancel.check()
    run = CommandRun(root.name, checked.shown(), process.returncode, time.monotonic() - started, output, str(log),
                     timed_out)
    ctx.notes["command"] = run
    ctx.notes["project"] = root.name
    return run.summary()


def verify_run_command(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    run = ctx.notes.get("command")
    if not isinstance(run, CommandRun) or run.timed_out or run.exit_code is None:
        return False, said
    return said.startswith("Ran "), f"exit {run.exit_code}; log {run.log}"


_SPOKEN = re.compile(r"^(?i:please\s+)?(?i:run|execute)\s+(?i:the\s+)?(?i:command)\s+(?P<line>.+)$")


def spoken_line(text: str) -> str | None:
    """The command in "run command git status", or None when ``text`` is not that form."""
    found = _SPOKEN.match(" ".join(text.split()))
    return found.group("line").strip() if found else None
