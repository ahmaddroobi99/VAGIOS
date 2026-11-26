"""The development gate: a control-invariant layer for the agents' commits (docs/process/PS2_WORKFLOW.md).

The model is PS2 (Yun, Li, Azizan, "Provably Safe, Yet Scalable RL", https://azizanlab.github.io/PS2-RL/). There a
safe set S holds the constraints that must hold at every step; a certified base set B is small and invariant; a backup
policy brings any state back to B; and a control-invariant layer projects every raw action onto the admissible set
before it is applied, so safety does not depend on trusting the policy. Here:

- S is the repository invariants below (CHECKS), judged in HEAD, the index and the working tree, and over every line
  the branch added in any commit, the index, the working tree or a commit message (voice_os.devgit).
- B is the base (``--base``; by default the newer fork point from origin/main and main). The ``base`` check reports
  whether docs/TESTLOG.md records a green whole-suite run there: the precondition of the paper's Thm 4.3, which the
  gate states but enforces only with ``--require-certified``.
- The backup policy is ``git revert`` of the branch's own (first-parent) commits, newest first, onto the branch head:
  the revert check proves it applies and arrives at the base's tree, on trees (git merge-tree), not a working tree.
  Per-batch entry files (docs/log.d, docs/status.d; voice_os.devlogs) keep a batch's merge revertible on a later main.
- The gate is the layer in name only: it does not compute a projection. It names each violated constraint with the
  smallest fix it knows, and ``--fix`` applies only the mechanical fixes that cannot weaken a constraint (ruff's safe
  fixes and the regenerated docs/CAPABILITIES.md). It never edits a log, a budget, a category list or a message.

It guarantees only what these checks encode: a logic bug that passes them passes the gate.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from voice_os import devlogs
from voice_os.devgit import (Added, GateError, RevTree, Scan, Tree, commit_of, git, net_scan, out, run_git, scan,
                             states)
from voice_os.files import KEY_SHAPE

CHECKS = ("base", "mypy", "ruff", "catalog", "contracts", "size", "append_only", "categories", "secrets", "commits",
          "mic", "revert", "logs", "targeted")
# targeted runs pytest on what a change reaches, so it is asked for (--targeted or --checks); the rest run by default,
# contracts among them: the one pytest of the default gate (C1.5).
DEFAULT_CHECKS = tuple(name for name in CHECKS if name != "targeted")
APPEND_ONLY = devlogs.APPEND_ONLY
TRAILER = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
# The line names the Claude model that made the commit, so a branch made under two models holds two lines. Unless
# --trailer names the one line to take, the commits check takes this shape with any model name and version.
CLAUDE_TRAILER = re.compile(r"Co-Authored-By: Claude [A-Z][A-Za-z]*(?: [A-Za-z0-9][A-Za-z0-9.]*)* <noreply@anthropic\.com>")
REVIEWS = Path("state/backups/program/s2-2026-11-11")
LOCK_WAIT = "1800"
SIZE_TEST = "tests/test_size_budget.py"
REPORT = "scripts/test_report.py"
CATALOG = "scripts/capability_catalog.py"
# The contract tests (C1.5, docs/gios/phase-c/C1_ACTION_REGISTRY.md §6): the conformance test, the decision table, the
# tier pins and the audit keys (test_c1_contracts); the owner table, the paths outside the runtime and their ratchet,
# and RFC-01's T5 (test_c1_owners); the C0.x tables and ratchets they build on (test_c0_ratchets).
CONTRACT_TESTS = ("tests/test_c1_contracts.py", "tests/test_c1_owners.py", "tests/test_c0_ratchets.py")


@dataclass(frozen=True)
class Violation:
    check: str
    message: str
    fix: str
    path: str | None = None
    line: int | None = None


@dataclass
class Check:
    name: str
    status: str = "pass"  # pass, fail, or advisory (found, reported, not failing)
    violations: list[Violation] = field(default_factory=list)
    detail: dict[str, object] = field(default_factory=dict)
    advice: list[Violation] = field(default_factory=list)  # advisory whatever the mode: never fails

    def add(self, violation: Violation) -> None:
        if violation not in self.violations:
            self.violations.append(violation)
        self.status = "fail"


@dataclass(frozen=True)
class Options:
    repo: Path
    base: str
    base_ref: str
    checks: tuple[str, ...]
    fix: bool
    python: str
    lock: Path
    trailer: str | None  # None: any Claude model's line (CLAUDE_TRAILER); a line: that line alone (--trailer)
    message_file: Path | None
    integrator: bool = False
    strict_logs: bool = True  # the logs check fails (AGENTS.md §2, approved 2026-11-11); --advisory-logs: advise
    require_certified: bool = False
    committed: bool = False  # judge HEAD alone (review, integration): what is not committed is not judged


def default_base(repo: Path) -> tuple[str, str]:
    """The fork point: merge-base HEAD with origin/main and with main, the newer of the two (the one that descends
    from the other). When neither descends from the other, origin/main and main have diverged and the gate cannot
    know which is the certified base: GateError."""
    found: dict[str, str] = {}
    for upstream in ("origin/main", "main"):
        done = git(repo, "merge-base", "HEAD", upstream, check=False)
        if done.returncode == 0 and done.stdout.strip():
            found[upstream] = done.stdout.strip()
    if not found:
        raise GateError("no origin/main or main to take the base from: pass --base")
    if len(found) == 1 or found["origin/main"] == found["main"]:
        upstream, base = next(iter(found.items()))
        return base, f"merge-base HEAD {upstream}"

    def descends(newer: str, older: str) -> bool:
        return git(repo, "merge-base", "--is-ancestor", older, newer, check=False).returncode == 0

    if descends(found["main"], found["origin/main"]):
        return found["main"], "merge-base HEAD main (newer than origin/main's)"
    if descends(found["origin/main"], found["main"]):
        return found["origin/main"], "merge-base HEAD origin/main (newer than main's)"
    raise GateError(f"origin/main and main have diverged: the fork points {found['origin/main'][:7]} (origin/main) "
                    f"and {found['main'][:7]} (main) do not descend from one another; pass --base")


def _lines(data: bytes) -> list[bytes]:
    return data.splitlines(keepends=True)


def _text(data: bytes | None) -> str:
    return data.decode("utf-8", "replace") if data is not None else ""


def _where(trees: list[str]) -> str:
    return ", ".join(trees)


# ------------------------------------------------------------------------------------------------ tool checks


def _locked(options: Options, *command: str) -> list[str]:
    """A command under the shared test lock (mypy and pytest share the machine with the other agents)."""
    return ["flock", "-w", LOCK_WAIT, str(options.lock), options.python, *command]


def _run(options: Options, command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=options.repo, capture_output=True, text=True, errors="replace", check=False)


def _tail(text: str, lines: int = 12) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])


_MYPY = re.compile(r"^(?P<path>[^:\n]+):(?P<line>\d+):(?:\d+:)? error: (?P<message>.*)$", re.MULTILINE)


def check_mypy(options: Options, check: Check) -> None:
    if not (options.repo / "src").is_dir():
        check.detail["present"] = False
        return
    done = _run(options, _locked(options, "-m", "mypy", "--strict", "src"))
    check.detail["summary"] = _tail(done.stdout, 1)
    if done.returncode == 0:
        return
    errors = list(_MYPY.finditer(done.stdout))
    for error in errors:
        check.add(Violation("mypy", error["message"], "fix the type error in the code (mypy --strict src); "
                            "never add an ignore or loosen the configuration to pass", error["path"],
                            int(error["line"])))
    if not errors:
        check.add(Violation("mypy", f"mypy exited {done.returncode}: {_tail(done.stdout + done.stderr)}",
                            "run mypy --strict src under the lock and read its output"))


_RUFF = re.compile(r"^(?P<path>[^:\n]+):(?P<line>\d+):\d+: (?P<code>[A-Z]+\d+) (?P<message>.*)$", re.MULTILINE)


def _ruff_targets(repo: Path) -> list[str]:
    return [name for name in ("src", "tests", "scripts") if (repo / name).is_dir()]


def check_ruff(options: Options, check: Check) -> None:
    targets = _ruff_targets(options.repo)
    if not targets:
        check.detail["present"] = False
        return
    done = _run(options, [options.python, "-m", "ruff", "check", "--output-format=concise", *targets])
    if done.returncode == 0:
        return
    found = list(_RUFF.finditer(done.stdout))
    for error in found:
        fixable = "[*]" in error["message"]
        fix = ("scripts/gate.py --fix applies it (ruff check --fix, safe fixes only)" if fixable
               else f"fix {error['code']} by hand; never add a noqa or drop the rule to pass")
        check.add(Violation("ruff", f"{error['code']} {error['message']}", fix, error["path"], int(error["line"])))
    if not found:
        check.add(Violation("ruff", f"ruff exited {done.returncode}: {_tail(done.stdout + done.stderr)}",
                            "run ruff check src tests scripts and read its output"))


def fix_ruff(options: Options) -> bool:
    targets = _ruff_targets(options.repo)
    if targets:
        _run(options, [options.python, "-m", "ruff", "check", "--fix", "--quiet", *targets])
    return bool(targets)


def check_catalog(options: Options, base: Tree, check: Check) -> None:
    if not (options.repo / CATALOG).is_file():
        if base.read(CATALOG) is not None:
            check.add(Violation("catalog", f"{CATALOG} was at the base and is gone", f"restore it: git checkout "
                                f"{options.base[:7]} -- {CATALOG}", CATALOG))
        else:
            check.detail["present"] = False
        return
    done = _run(options, [options.python, CATALOG, "--check"])
    if done.returncode != 0:
        check.add(Violation("catalog", f"docs/CAPABILITIES.md is out of date: {_tail(done.stdout + done.stderr, 3)}",
                            "scripts/gate.py --fix regenerates it (scripts/capability_catalog.py); commit the result",
                            "docs/CAPABILITIES.md"))


def check_contracts(options: Options, base: Tree, check: Check) -> None:
    """Every action's contract against the rules that decide for it (C1.5): a capability without a contract field, a
    difference between the declared data and a rule that is not a named exception, a new site of the four C0.x kinds or
    a new module that presses keys, clicks, types or starts a process without an entry, or a registered step's audit
    record without a contract key fails here. The tests run under the shared lock on the working tree."""
    files = [name for name in CONTRACT_TESTS if (options.repo / name).is_file()]
    gone = [name for name in CONTRACT_TESTS if name not in files and base.read(name) is not None]
    for name in gone:
        check.add(Violation("contracts", f"{name} was at the base and is gone", f"restore it: git checkout "
                            f"{options.base[:7]} -- {name}", name))
    if not files:
        check.detail["present"] = False
        return
    check.detail["files"] = files
    done = _run(options, _locked(options, "-m", "pytest", "-q", "-p", "no:cacheprovider", *files))
    check.detail["summary"] = _tail(done.stdout, 1)
    if done.returncode != 0:
        check.add(Violation("contracts", f"the contract tests failed: {_tail(done.stdout + done.stderr)}",
                            "give the action every contract field (voice_os.authz says what each means), an entry for a "
                            "new path or module, or name the difference as an exception in its test, in a reviewed "
                            "change; never loosen a pin to pass"))


def fix_catalog(options: Options) -> bool:
    if not (options.repo / CATALOG).is_file():
        return False
    return _run(options, [options.python, CATALOG]).returncode == 0


# ------------------------------------------------------------------------------------------- repository checks


def _literal(data: bytes, name: str) -> tuple[object, int] | None:
    """The literal value assigned to ``name`` at the top level of a Python file, and its line (SyntaxError and
    ValueError propagate: the caller reports them)."""
    for node in ast.parse(data).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value), node.lineno
    return None


def _budget(data: bytes | None, where: str, check: Check) -> dict[str, int] | None:
    """BUDGET from tests/test_size_budget.py as it is in one state; each bad entry is a violation."""
    if data is None:
        return None
    try:
        found = _literal(data, "BUDGET")
    except (SyntaxError, ValueError) as error:
        check.add(Violation("size", f"{SIZE_TEST} in {where} cannot be read: {error}", "make BUDGET a dict "
                            "literal again", SIZE_TEST))
        return {}
    if found is None or not isinstance(found[0], dict):
        check.add(Violation("size", f"{SIZE_TEST} in {where} has no BUDGET dict", "restore BUDGET", SIZE_TEST))
        return {}
    budgets: dict[str, int] = {}
    for name, value in found[0].items():
        if isinstance(value, int) and not isinstance(value, bool) and isinstance(name, str):
            budgets[name] = value
        else:
            check.add(Violation("size", f"BUDGET[{name!r}] in {where} is not a number of lines", "restore it",
                                SIZE_TEST, found[1]))
    return budgets


def check_size(options: Options, base: Tree, trees: list[Tree], check: Check) -> None:
    """NFR-005.2: ptt.py and autopilot.py do not grow. Per file named in the base's BUDGET or a state's, the budget
    is the least of the base's BUDGET, the state's BUDGET and the file's size at the base (the brief's 1945 and 1092
    are those sizes at 2983a55; main's test still says 1987 and 1159). The test, a name in it, or a budgeted file
    that was at the base and is gone in a state is a violation: removing a constraint's input does not pass it."""
    at_base = _budget(base.read(SIZE_TEST), "the base", check)
    seen: dict[str, dict[str, object]] = {}
    for tree in trees:
        data = tree.read(SIZE_TEST)
        if data is None and at_base is not None:
            check.add(Violation("size", f"{SIZE_TEST} was at the base and is gone in {tree.name}", f"restore it: "
                                f"git checkout {options.base[:7]} -- {SIZE_TEST}", SIZE_TEST))
        current = _budget(data, tree.name, check)
        if at_base is None and current is None:
            continue
        for name in sorted(set(at_base or {}) | set(current or {})):
            if at_base is not None and name in at_base and current is not None and name not in current:
                check.add(Violation("size", f"{name} was dropped from BUDGET in {tree.name}", f"put {name} back "
                                    f"in BUDGET ({at_base[name]})", SIZE_TEST))
            path = f"src/voice_os/{name}"
            base_data = base.read(path)
            limits = [value for value in ((at_base or {}).get(name), (current or {}).get(name)) if value is not None]
            if base_data is not None:
                limits.append(len(base_data.splitlines()))
            budget = min(limits)
            data_now = tree.read(path)
            if data_now is None:
                if base_data is not None:
                    check.add(Violation("size", f"{name} was at the base and is gone in {tree.name}", "a budgeted "
                                        "file is not removed in a batch; restore it", path))
                continue
            lines = len(data_now.splitlines())
            seen.setdefault(name, {"budget": budget, "base": len(base_data.splitlines()) if base_data else None})
            seen[name][tree.name] = lines
            if lines > budget:
                check.add(Violation(
                    "size", f"{name} is {lines} lines; budget {budget} (in {tree.name}; the least of the BUDGET at "
                    "the base, the BUDGET now and the size at the base)", f"move {lines - budget} or more lines "
                    f"out of {name} into another module; the budget is not raised", path, budget + 1))
    if not seen and at_base is None:
        check.detail["present"] = False
    check.detail["files"] = seen


def _first_difference(old: list[bytes], new: list[bytes]) -> int | None:
    """The first line of ``old`` that ``new`` does not keep byte for byte (line endings included). A last base line
    with no newline may gain one."""
    for index, line in enumerate(old):
        if index >= len(new):
            return index + 1
        if new[index] != line and not (index == len(old) - 1 and not line.endswith(b"\n")
                                       and new[index] in (line + b"\n", line + b"\r\n")):
            return index + 1
    return None


def check_append_only(options: Options, base: Tree, trees: list[Tree], check: Check) -> None:
    """docs/DECISIONS.md and docs/TESTLOG.md keep the base's text line for line, byte for byte, in HEAD, the index
    and the working tree; and a docs/log.d entry file the base has is unchanged (a docs/status.d file is its batch's
    to overwrite)."""
    found: dict[tuple[str, int, str], list[str]] = {}
    for path in APPEND_ONLY:
        before = base.read(path)
        if before is None:
            continue
        old = _lines(before)
        for tree in trees:
            current = tree.read(path)
            if current is None:
                found.setdefault((path, 1, "removed"), []).append(tree.name)
                continue
            line = _first_difference(old, _lines(current))
            if line is not None:
                new = _lines(current)
                what = ("removed" if line > len(new) else
                        "rewritten with other line endings" if new[line - 1].rstrip(b"\r\n") ==
                        old[line - 1].rstrip(b"\r\n") else "edited (or something was inserted above it)")
                found.setdefault((path, line, what), []).append(tree.name)
    for (path, line, what), where in found.items():
        check.add(Violation(
            "append_only", f"{path} line {line} is {what} in {_where(where)}: the file is append-only versus "
            f"{options.base_ref}", f"restore the base's text (git show {options.base[:7]}:{path}) byte for byte and "
            f"append your entry at the end instead of editing line {line}; better, write it to docs/log.d "
            "(docs/process/PS2_WORKFLOW.md §6)", path, line))
    for path, where in devlogs.changed_entries(base, trees).items():
        check.add(Violation("append_only", f"entry file {path} from the base is changed or removed in "
                            f"{_where(where)}", "restore it byte for byte; a correction is a new entry file that "
                            "says what it corrects", path))


def _categories(data: bytes, where: str, check: Check) -> tuple[dict[str, list[str]], int, list[str]] | None:
    try:
        found = _literal(data, "CATEGORIES")
    except (SyntaxError, ValueError) as error:
        check.add(Violation("categories", f"{REPORT} in {where} cannot be read: {error}", "make CATEGORIES a "
                            "dict literal again", REPORT))
        return None
    if found is None or not isinstance(found[0], dict):
        check.add(Violation("categories", f"{REPORT} in {where} has no CATEGORIES dict", f"restore CATEGORIES in "
                            f"{REPORT}", REPORT))
        return None
    where_listed: dict[str, list[str]] = {}
    for category, names in found[0].items():
        for name in str(names).split():
            where_listed.setdefault(name, []).append(str(category))
    return where_listed, found[1], [str(category) for category in found[0]]


def check_categories(options: Options, trees: list[Tree], check: Check) -> None:
    """Every tests/**/test_*.py is in exactly one category of scripts/test_report.py, as that script reads it: a
    test below a subfolder is named by the folder there and can never match, so it is a violation too; and a
    category name with no test file is stale."""
    counted: dict[str, int] = {}
    for tree in trees:
        data = tree.read(REPORT)
        if data is None:
            check.add(Violation("categories", f"{REPORT} is missing in {tree.name}", f"restore {REPORT}", REPORT))
            continue
        parsed = _categories(data, tree.name, check)
        if parsed is None:
            continue
        listed, line, names = parsed
        files = [path for path in tree.list("tests") if Path(path).name.startswith("test_")
                 and path.endswith(".py")]
        counted[tree.name] = len(files)
        stems: set[str] = set()
        for path in files:
            name = Path(path).stem.removeprefix("test_")
            if path.count("/") > 1:
                check.add(Violation("categories", f"{path} is below a subfolder of tests/ (in {tree.name}): "
                                    f"{REPORT} names it by the folder and cannot place it", "move it to tests/ "
                                    "and add its name to a category", path))
                continue
            stems.add(name)
            if name not in listed:
                check.add(Violation("categories", f"{path} is in no category of {REPORT}",
                                    f'add "{name}" to one category in {REPORT} CATEGORIES (line {line}): '
                                    f"{', '.join(names)}", path))
            elif len(listed[name]) > 1:
                check.add(Violation("categories", f"{name} is in {len(listed[name])} categories: "
                                    f"{', '.join(listed[name])}", f'keep "{name}" in one category of {REPORT}',
                                    REPORT, line))
        for name in sorted(set(listed) - stems):
            check.add(Violation("categories", f'"{name}" is in CATEGORIES but tests/test_{name}.py is not there '
                                f"(in {tree.name})", f'remove "{name}" from {REPORT} or restore the file',
                                REPORT, line))
    check.detail["files"] = counted


def check_secrets(scans: list[Scan], check: Check) -> None:
    """A value shaped like a key (voice_os.files.KEY_SHAPE: provider prefixes, a private key block, a JSON web token,
    a bearer value), anywhere on an added line, in any commit of the branch, in HEAD's content against the base (a
    merge's own resolution), the index, the working tree or a commit message: inside "NAME=value",
    '"api_key": "..."', "Authorization: Bearer ..." and "user:key@host" too. The named forms with a value of no known
    shape (password = "...") are left to the cloud filter: they match ordinary code. A file too large to scan is an
    advisory that names it."""
    found: dict[tuple[str, str], list[Added]] = {}
    lines = [added for scanned in scans for added in scanned.lines]
    for added in lines:
        for match in KEY_SHAPE.finditer(added.text):
            found.setdefault((added.path, match.group()), []).append(added)
    for (path, value), where in found.items():
        first = where[0]
        sources = sorted({added.source for added in where})
        in_history = any(source.startswith(("commit", "message")) or source == "HEAD" for source in sources)
        fix = ("remove it (and rotate the key if it is real); a test fixture builds the value at run time "
               '("sk-" + "..."), as tests/test_audit_log.py does for its ghp_ token')
        if in_history:
            fix += "; it is in the branch's history, so the commit or message that added it must be rewritten too"
        check.add(Violation("secrets", f"a value shaped like a key or token was added ({value[:4]}..., "
                            f"{len(value)} characters; in {', '.join(sources)})", fix, path, first.line))
    skipped = {path: why for scanned in scans for path, why in scanned.skipped.items()}
    for path, why in skipped.items():
        check.advice.append(Violation("secrets", f"no version of {path} was scanned for keys, in any commit or state: "
                                      f"one version is {why}, and the path is left out of every view", "keep large "
                                      "files out of the repository, or check each version of this one by hand", path))
    check.detail["added_lines"] = len(lines)
    check.detail["skipped"] = skipped


_STEP = re.compile(r"\bMIC[-_ ]?0?(\d{1,2})(?:\s*(?:–|—|-|\.\.\.?|…|to)\s*(?:MIC[-_ ]?)?0?(\d{1,2}))?")
_MARK = re.compile(r"(?i:\b(?:passed|passes|green|verified|done|ok|complete|completed|confirmed|accepted|"
                   r"signed[ -]off)\b)|\bPASS\b|✅|✓|✔|☑")
# A word that, within the three words before a mark, says the mark does not hold (yet).
_NEGATIONS = frozenset({"not", "never", "no", "nor", "without", "until", "unless", "before", "if", "once", "isn't",
                        "wasn't", "hasn't", "haven't", "aren't", "pending"})


# Where a clause ends: a negation before it says nothing about a mark after it ("No regressions; <step> passed").
# A hyphen inside a word (the step's own, or one in a compound) is not a dash.
_CLAUSE = re.compile(r"[,;:.!?()]|—|–|(?:^|\s)-+(?=\s|$)")


def _negated(text: str, at: int) -> bool:
    """A negation (_NEGATIONS) among the three words before position ``at``, in the same clause."""
    before = _CLAUSE.split(text[:at])[-1]
    return bool(_NEGATIONS & set(re.findall(r"[\w'-]+", before.casefold())[-3:]))


def check_mic(scanned: Scan, check: Check) -> None:
    """Only Ahmad's answer (scripts/acceptance_guide.py) settles a microphone step. A line that HEAD, the index or
    the working tree adds versus the base, or a commit message, that names one of steps 6 to 12 (MIC-06, MIC 7,
    MIC_12, or a range over them) and has a mark (_MARK) is a violation, unless a negation is among the three words
    before that mark or before every such step, in the same clause (up to , ; : . or a dash). A line heuristic: see
    docs/process/PS2_WORKFLOW.md §4."""
    seen: set[tuple[str, str]] = set()
    for added in scanned.lines:
        steps = []
        for step in _STEP.finditer(added.text):
            low = int(step.group(1))
            high = int(step.group(2)) if step.group(2) else low
            if low <= 12 and high >= 6:
                steps.append(step.start())
        if not steps or all(_negated(added.text, at) for at in steps) or (added.path, added.text) in seen:
            continue
        if any(not _negated(added.text, mark.start()) for mark in _MARK.finditer(added.text)):
            seen.add((added.path, added.text))
            check.add(Violation("mic", f"a line marks a microphone step in 6..12 as settled ({added.source}); "
                                "Ahmad's own answer is required", "write MANUAL-PENDING; Ahmad's answer in "
                                "scripts/acceptance_guide.py is what settles the step", added.path, added.line))


def _message_ends_with(message: str, trailer: str | None) -> bool:
    lines = [line.strip() for line in message.strip().splitlines() if line.strip()]
    if not lines:
        return False
    return CLAUDE_TRAILER.fullmatch(lines[-1]) is not None if trailer is None else lines[-1] == trailer


def check_commits(options: Options, check: Check) -> None:
    """Every commit of the branch (merges are git's and are listed, not judged) ends with the trailer: the
    Co-Authored-By line of a Claude model, whichever model made the commit, or the one line --trailer names."""
    commits = out(options.repo, "rev-list", "--reverse", f"{options.base}..HEAD").split()
    merges = set(out(options.repo, "rev-list", "--merges", f"{options.base}..HEAD").split())
    head = out(options.repo, "rev-parse", "HEAD")
    wanted = options.trailer or f"the line that names the Claude model that made it, such as: {TRAILER}"
    for commit in commits:
        if commit in merges:
            continue
        message = out(options.repo, "log", "-1", "--format=%B", commit)
        if not _message_ends_with(message, options.trailer):
            subject = message.splitlines()[0] if message else ""
            how = ("git commit --amend" if commit == head else
                   "reword it (a history rewrite: only before the branch is shared or reviewed)")
            check.add(Violation("commits", f"{commit[:7]} {subject!r} does not end with the trailer",
                                f"{how} so its message ends with: {wanted}"))
    if options.message_file is not None:
        message = options.message_file.read_text(encoding="utf-8")
        if not _message_ends_with(message, options.trailer):
            check.add(Violation("commits", f"the message in {options.message_file} does not end with the trailer",
                                f"end it with: {wanted}", str(options.message_file)))
    check.detail["commits"] = len(commits)
    check.detail["merges_not_judged"] = len(merges)


def revert_onto(repo: Path, tree: str, commit: str, mainline: int = 1) -> tuple[str | None, list[str]]:
    """``git revert -m <mainline> commit`` (-m 1 by default) applied to ``tree``: the new tree, or None and the
    conflicting paths. A revert is the three-way merge of the tree with the commit's parent, over the commit
    itself."""
    done = git(repo, "merge-tree", "--write-tree", "--name-only", f"--merge-base={commit}", tree,
               f"{commit}^{mainline}", check=False)
    lines = done.stdout.strip().splitlines()
    if done.returncode == 0 and lines:
        return lines[0], []
    if done.returncode == 1:
        conflicted = [line for line in lines[1:] if line and not line.startswith(("Auto-merging", "CONFLICT"))]
        return None, sorted(set(conflicted))
    raise GateError(f"git merge-tree for {commit[:7]}: {done.stderr.strip()}")


def check_revert(options: Options, check: Check) -> None:
    """The backup policy: the branch's first-parent commits, reverted newest first onto the head, apply cleanly and
    arrive at the base's tree (the tier-2 proof pattern, on trees). A first-parent merge whose second parent the
    base already holds (main merged into the branch) is the last step: reverted against that second parent, it
    takes away everything the branch had then, and older commits are not reverted again. How many commits revert
    alone onto the head is information: a later entry appended under an earlier one makes the earlier one not
    revert alone."""
    repo = options.repo
    if git(repo, "merge-base", "--is-ancestor", options.base, "HEAD", check=False).returncode != 0:
        check.add(Violation("revert", f"the base {options.base_ref} is not an ancestor of HEAD: the branch cannot be "
                            "judged against it", "judge against the fork point: --base $(git merge-base HEAD "
                            "origin/main)"))
        return
    commits = out(repo, "rev-list", "--first-parent", f"{options.base}..HEAD").split()
    head_tree = out(repo, "rev-parse", "HEAD^{tree}")
    tree = head_tree
    for commit in commits:
        parents = out(repo, "rev-list", "--parents", "-n", "1", commit).split()[1:]
        main_merged = len(parents) >= 2 and git(repo, "merge-base", "--is-ancestor", parents[1], options.base,
                                                check=False).returncode == 0
        reverted, conflicts = revert_onto(repo, tree, commit, 2 if main_merged else 1)
        if reverted is None:
            subject = out(repo, "log", "-1", "--format=%s", commit)
            check.add(Violation("revert", f"reverting {commit[:7]} {subject!r} after the commits above it conflicts "
                                f"in {', '.join(conflicts) or 'its paths'}", "split the commit so each concern "
                                "reverts on its own, or redo the merge so its first parent is the branch",
                                conflicts[0] if conflicts else None))
            break
        tree = reverted
        if main_merged:
            break
    arrives = check.status == "pass" and tree == out(repo, "rev-parse", f"{options.base}^{{tree}}")
    if check.status == "pass" and not arrives:
        check.add(Violation("revert", "reverting the branch's commits does not give the base's tree",
                            "judge against the fork point: --base $(git merge-base HEAD origin/main)"))
    alone = sum(1 for commit in commits if revert_onto(repo, head_tree, commit)[0] is not None)
    dirty = bool(out(repo, "status", "--porcelain", "--untracked-files=no"))
    check.detail.update({"commits": len(commits), "arrives_at_base": arrives, "revert_alone": alone,
                         "uncommitted_not_judged": dirty})


def check_logs(options: Options, base: Tree, trees: list[Tree], check: Check) -> None:
    """Per-batch entry files (voice_os.devlogs): a branch that is not the integrator's does not edit
    docs/DECISIONS.md, docs/TESTLOG.md or docs/STATUS.md, and names its entry files by the pattern. It fails by
    default, as AGENTS.md §2 asks since 2026-11-11 (docs/process/PS2_WORKFLOW.md §6); --advisory-logs makes it advise
    (a branch from before the rule). An entry file named for another batch
    than the branch's last name part is advice in every mode."""
    branch = git(options.repo, "symbolic-ref", "--short", "-q", "HEAD", check=False).stdout.strip()
    for finding in devlogs.findings(base, trees, integrator=options.integrator, branch=branch.rsplit("/", 1)[-1]):
        violation = Violation("logs", finding.message, finding.fix, finding.path)
        if finding.advice:
            check.advice.append(violation)
        else:
            check.add(violation)
    check.detail["mode"] = "strict" if options.strict_logs else "advisory"
    check.detail["integrator"] = options.integrator


def _module(path: str) -> str | None:
    """The dotted module a changed .py path is: src/voice_os/files.py is voice_os.files, tests/faults.py is
    tests.faults."""
    if not path.endswith(".py"):
        return None
    parts = path[:-3].split("/")
    if parts[0] == "src":
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) if parts else None


def _imports(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def _changed(repo: Path, base: str) -> list[str]:
    """Every path the working tree differs in from the base, committed or not, and untracked files."""
    names = run_git(repo, "diff", "--name-only", "--no-renames", "-z", base, "--").stdout
    untracked = run_git(repo, "ls-files", "--others", "--exclude-standard", "-z").stdout
    return sorted({name.decode("utf-8", "replace") for name in (names + b"\0" + untracked).split(b"\0") if name})


def targeted_files(repo: Path, changed: list[str]) -> list[str]:
    modules = {module for path in changed if (module := _module(path)) is not None}
    chosen: list[str] = []
    for path in sorted((repo / "tests").rglob("test_*.py")):
        relative = path.relative_to(repo).as_posix()
        try:
            imported = _imports(path.read_text(encoding="utf-8"))
        except SyntaxError:
            imported = set()
        if relative in changed or imported & modules:
            chosen.append(relative)
    return chosen


def check_targeted(options: Options, check: Check) -> None:
    files = targeted_files(options.repo, _changed(options.repo, options.base))
    check.detail["files"] = files
    if not files:
        check.detail["note"] = "no test file imports a changed module"
        return
    done = _run(options, _locked(options, "-m", "pytest", "-q", "-p", "no:cacheprovider", *files))
    check.detail["summary"] = _tail(done.stdout, 1)
    if done.returncode != 0:
        check.add(Violation("targeted", f"pytest exited {done.returncode}: {_tail(done.stdout + done.stderr)}",
                            "fix the code or the test so they agree; a test is changed only when the behaviour it "
                            "pins was meant to change"))


_GREEN = re.compile(r"\d+ passed.*(?<!\d)0 failed")


def certification(repo: Path, base: str) -> dict[str, object]:
    """Whether docs/TESTLOG.md or a docs/log.d test log entry file at the base has an entry that names the base (or an
    earlier first-parent commit that differs from it only under docs/) and records a run with "0 failed" over no
    named test file (a whole-suite run, not a targeted one)."""
    at_base = RevTree(repo, base, "base")
    entries = [path for path in at_base.list(devlogs.LOG_DIR) if path.endswith(".testlog.md")]
    log = "\n".join(_text(at_base.read(path)) for path in ["docs/TESTLOG.md", *entries])
    green = [(section, line) for section in re.split(r"(?m)^(?=## )", log) for line in section.splitlines()
             if _GREEN.search(line) and "tests/test_" not in line]
    for commit in out(repo, "rev-list", "--first-parent", "--max-count=20", base).split():
        evidence = [line for section, line in green if commit[:7] in section]
        if not evidence:
            continue
        changed = out(repo, "diff", "--name-only", commit, base).split("\n") if commit != base else []
        if all(not name or name.startswith("docs/") for name in changed):
            return {"certified": True, "run_at": commit[:7], "evidence": evidence[0].strip()[:200],
                    "docs_only_since": commit != base}
    return {"certified": False, "note": "no TESTLOG or docs/log.d test log entry with a whole-suite run with 0 "
            "failed at the base, or at a first-parent commit within 20 that differs from it only under docs/"}


def check_base(options: Options, check: Check) -> None:
    """The precondition of the guarantee (Thm 4.3: the start state is in the certified set): the base is green.
    Advisory unless --require-certified."""
    found = certification(options.repo, options.base)
    check.detail.update(found)
    if not found["certified"]:
        check.add(Violation("base", f"the base {options.base[:7]} has no recorded green whole-suite run: the gate's "
                            "guarantee assumes a certified base", "run the whole suite on the base under the lock and "
                            "record it in the log (integrator), or judge against a certified base with --base"))


# ---------------------------------------------------------------------------------------------------- the gate


FIXERS: dict[str, Callable[[Options], bool]] = {"ruff": fix_ruff, "catalog": fix_catalog}
ADVISORY_UNLESS: dict[str, Callable[[Options], bool]] = {
    "logs": lambda options: options.strict_logs,
    "base": lambda options: options.require_certified,
}


def _tool_drift(repo: Path) -> list[str]:
    """Files whose working-tree content differs from the index: mypy, ruff, the catalog and pytest judged the
    working tree, which is not what a commit of the index takes."""
    return _names_of(run_git(repo, "diff", "--name-only", "-z").stdout)


def _only(scanned: Scan, trees: list[Tree]) -> Scan:
    """The lines of a net scan that belong to these states, and the commit messages (judged with every state)."""
    names = {tree.name for tree in trees}
    lines = [line for line in scanned.lines if line.source in names
             or line.source.startswith(("message", "pending"))]
    return Scan(lines, scanned.skipped)


def _uncommitted(repo: Path) -> list[str]:
    """What a tool reading the working tree would see that HEAD does not have: tracked files whose index or working
    tree differs from HEAD, and untracked files that are not ignored (a module a test imports but nobody added)."""
    changed = _names_of(run_git(repo, "diff", "--name-only", "-z", "HEAD", "--").stdout)
    untracked = _names_of(run_git(repo, "ls-files", "-z", "--others", "--exclude-standard").stdout)
    return changed + [f"{name} (untracked)" for name in untracked]


def _names_of(raw: bytes) -> list[str]:
    return [name.decode("utf-8", "replace") for name in raw.split(b"\0") if name]


# Checks that judge content state by state. A violation found only in HEAD, which the index already fixes, is a
# warning ("commit it"), not a violation: otherwise the gate would refuse the very commit that fixes it. --committed
# judges HEAD alone, and there such a violation fails.
STATEFUL = ("size", "append_only", "categories", "mic", "logs")
TOOLS = ("mypy", "ruff", "catalog", "contracts", "targeted")


def run(options: Options) -> dict[str, object]:
    base = RevTree(options.repo, options.base, "base")
    head, *staged = states(options.repo)
    if options.committed:
        staged = [head]
    scans: dict[str, Scan] = {}

    def added() -> Scan:
        if "history" not in scans:
            scans["history"] = scan(options.repo, options.base, options.message_file, committed=options.committed)
        return scans["history"]

    def present() -> Scan:
        if "net" not in scans:
            scans["net"] = net_scan(options.repo, options.base, options.message_file, committed=options.committed)
        return scans["net"]

    dirty = _uncommitted(options.repo) if options.committed and set(TOOLS) & set(options.checks) else []

    def tool(judge: Callable[[Check], None]) -> Callable[[Check], None]:
        """With --committed, a tool check (which can judge only the working tree) fails when the working tree or
        the index is not HEAD, untracked files included."""
        def guarded(check: Check) -> None:
            if dirty:
                check.add(Violation(check.name, f"--committed judges HEAD, and the working tree is not HEAD in "
                                    f"{len(dirty)} file(s) ({', '.join(dirty[:5])}): this tool reads the working "
                                    "tree, untracked files too", "commit or remove them, or run --committed in a "
                                    "clean worktree of the commit (git worktree add --detach)"))
                return
            judge(check)
        return guarded

    stateful: dict[str, Callable[[Check, list[Tree]], None]] = {
        "size": lambda check, trees: check_size(options, base, trees, check),
        "append_only": lambda check, trees: check_append_only(options, base, trees, check),
        "categories": lambda check, trees: check_categories(options, trees, check),
        "mic": lambda check, trees: check_mic(_only(present(), trees), check),
        "logs": lambda check, trees: check_logs(options, base, trees, check),
    }
    runners: dict[str, Callable[[Check], None]] = {
        "base": lambda check: check_base(options, check),
        "mypy": lambda check: check_mypy(options, check),
        "ruff": lambda check: check_ruff(options, check),
        "catalog": lambda check: check_catalog(options, base, check),
        "contracts": lambda check: check_contracts(options, base, check),
        "secrets": lambda check: check_secrets([added(), present()], check),
        "commits": lambda check: check_commits(options, check),
        "revert": lambda check: check_revert(options, check),
        "targeted": lambda check: check_targeted(options, check),
    }

    def bound(judge: Callable[[Check, list[Tree]], None]) -> Callable[[Check], None]:
        return lambda check: judge(check, staged)

    runners.update({name: bound(judge) for name, judge in stateful.items()})
    runners.update({name: tool(runners[name]) for name in TOOLS})
    pending: list[str] = []

    def judged(name: str) -> Check:
        check = Check(name)
        try:
            runners[name](check)
        except Exception as error:  # a check that crashes fails, with the reason, and the others still run
            check.add(Violation(name, f"the check crashed: {type(error).__name__}: {error}", "fix what it names; "
                                "the gate fails closed"))
        strict = ADVISORY_UNLESS.get(name)
        if check.status == "fail" and strict is not None and not strict(options):
            check.status = "advisory"
        if name in stateful and not options.committed:
            in_head = Check(name)
            try:
                stateful[name](in_head, [head])
            except Exception:  # the staged states were judged above; HEAD alone adds only warnings
                return check
            places = {(violation.path, violation.line) for violation in check.violations}
            pending.extend(f"{name}: {violation.message}: only HEAD has it, the index fixes it; commit the fix"
                           for violation in in_head.violations if (violation.path, violation.line) not in places)
        return check

    checks: list[Check] = []
    fixed: list[str] = []
    for name in CHECKS:
        if name not in options.checks:
            continue
        check = judged(name)
        fixer = FIXERS.get(name)
        if options.fix and check.status == "fail" and fixer is not None and fixer(options):
            fixed.append(name)
            check = judged(name)
        checks.append(check)
    violations = [asdict(v) for check in checks if check.status == "fail" for v in check.violations]
    advisories = [asdict(v) for check in checks if check.status == "advisory" for v in check.violations]
    tools = set(TOOLS) & set(options.checks)
    drift = _tool_drift(options.repo) if tools and not options.committed else []
    warnings = ([f"the working tree differs from the index in {len(drift)} file(s) ({', '.join(drift[:5])}): "
                 f"{', '.join(sorted(tools))} judged the working tree; stage what was judged before committing"]
                if drift else []) + pending
    advisories += [asdict(v) for check in checks for v in check.advice]
    return {
        "repo": str(options.repo),
        "base_ref": options.base_ref,
        "base": options.base,
        "head": out(options.repo, "rev-parse", "HEAD"),
        "ok": not violations,
        "committed": options.committed,
        "checks": [{"name": c.name, "status": c.status, "violations": [asdict(v) for v in c.violations],
                    "advice": [asdict(v) for v in c.advice], "detail": c.detail} for c in checks],
        "violations": violations,
        "advisories": advisories,
        "warnings": warnings,
        "not_run": [name for name in CHECKS if name not in options.checks],
        "fixed": fixed,
    }


def _print(report: dict[str, object]) -> None:
    print(f"gate: base {str(report['base'])[:7]} ({report['base_ref']}), head {str(report['head'])[:7]}"
          + (" (--committed: HEAD alone)" if report["committed"] else ""))
    checks = report["checks"]
    assert isinstance(checks, list)
    labels = {"pass": "PASS", "fail": "FAIL", "advisory": "ADVISE"}
    for check in checks:
        print(f"  {labels.get(check['status'], check['status']):6} {check['name']}")
        for violation in check["violations"]:
            place = violation["path"] or ""
            if place and violation["line"]:
                place += f":{violation['line']}"
            print(f"         {place + ': ' if place else ''}{violation['message']}")
            print(f"           fix: {violation['fix']}")
        for advice in check["advice"]:
            print(f"         advise: {advice['path'] + ': ' if advice['path'] else ''}{advice['message']}")
            print(f"           fix: {advice['fix']}")
    warnings = report["warnings"]
    assert isinstance(warnings, list)
    for warning in warnings:
        print(f"warning: {warning}")
    for key, title in (("fixed", "fixed (mechanical, then judged again)"), ("not_run", "not run (not a pass)")):
        items = report[key]
        assert isinstance(items, list)
        if items:
            print(f"{title}: {'; '.join(str(item) for item in items)}")
    violations, advisories = report["violations"], report["advisories"]
    assert isinstance(violations, list) and isinstance(advisories, list)
    tail = f" ({len(advisories)} advisory)" if advisories else ""
    print(("OK: no violation of the checks that ran" if report["ok"] else f"{len(violations)} violation(s)") + tail)


# ------------------------------------------------------------------------------------------------- history


def _merge_of(repo: Path, ref: str, batch: str) -> str | None:
    """The merge of the batch's own branch (fix/<batch>, feat/<batch>, or any prefix ending in /<batch>): the whole
    last part of the branch name equals the batch."""
    pattern = re.compile(rf"^Merge branch '(?:[^'/]+/)*{re.escape(batch)}'")
    for line in out(repo, "log", "--merges", "--format=%H %s", ref).splitlines():
        commit, _, subject = line.partition(" ")
        if pattern.match(subject):
            return commit
    return None


def history(repo: Path, reviews: Path, beta: float, ref: str) -> dict[str, object]:
    """Review rounds N to approval per batch, from the review files, and β^N (fewer is better). An analogy only: in
    the paper N counts control steps until the state is back in B; here it counts review rounds until a reviewer
    approved. A file with no valid "round" (an int of at least 1) counts as N = 1, marked "assumed": the file keeps
    only the last review. A batch not approved scores 0. From git: whether the merge commit of the batch's branch
    reverts cleanly onto ``ref`` (git revert -m 1), and whether its only conflicts are in the shared docs. That is
    the revert of one merge commit onto a later main, not whether the batch can be undone: each conflict can be
    resolved by hand, and each branch reverts to its own base (the revert check)."""
    if not reviews.is_dir():
        raise GateError(f"no review folder {reviews}")
    ref_commit = commit_of(repo, ref)
    ref_tree = out(repo, "rev-parse", f"{ref_commit}^{{tree}}")
    rows: list[dict[str, object]] = []
    for path in sorted(reviews.glob("*.review.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        batch = path.name.removesuffix(".review.json")
        recorded = data.get("round")
        valid = isinstance(recorded, int) and not isinstance(recorded, bool) and recorded >= 1
        rounds = recorded if valid else 1
        approved = data.get("verdict") == "approve"
        row: dict[str, object] = {
            "batch": batch, "verdict": data.get("verdict"), "approved": approved, "rounds": rounds,
            "rounds_source": "recorded" if valid else "assumed",
            "score": round(beta ** rounds, 4) if approved else 0.0,
            "must_fix_open": len(data.get("must_fix") or []), "should_fix": len(data.get("should_fix") or []),
        }
        merge = _merge_of(repo, ref_commit, batch)
        row["merged"] = merge is not None
        if merge is not None:
            row["merge"] = merge[:7]
            row["commits"] = len(out(repo, "rev-list", f"{merge}^1..{merge}^2").split())
            reverted, conflicts = revert_onto(repo, ref_tree, merge)
            row["revert_clean"] = reverted is not None
            row["revert_conflicts"] = conflicts
            row["revert_clean_but_shared_docs"] = reverted is not None or set(conflicts) <= set(devlogs.SHARED_DOCS)
        rows.append(row)
    approved_rows = [row for row in rows if row["approved"]]
    merged = [row for row in rows if row["merged"]]

    def mean(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 4) if values else None

    summary: dict[str, object] = {
        "batches": len(rows), "approved": len(approved_rows),
        "assumed_rounds": sum(1 for row in rows if row["rounds_source"] == "assumed"),
        "mean_rounds_to_approve": mean([float(str(row["rounds"])) for row in approved_rows]),
        "mean_score_all": mean([float(str(row["score"])) for row in rows]),
        "merged": len(merged), "merge_commit_reverts_cleanly": sum(1 for row in merged if row["revert_clean"]),
        "merge_commit_reverts_but_shared_docs": sum(1 for row in merged if row["revert_clean_but_shared_docs"]),
        "beta": beta, "ref": ref_commit[:7],
        "note": "the merge commit's revert onto ref, not the paper's recoverability (states that reach B)",
    }
    return {"reviews": str(reviews), "batches": rows, "summary": summary}


def _print_history(report: dict[str, object]) -> None:
    rows = report["batches"]
    assert isinstance(rows, list)
    print("| Batch | Verdict | Rounds | Source | β^N | Merged | Merge commit reverts onto ref |")
    print("|---|---|---:|---|---:|---|---|")
    for row in rows:
        revert = "-" if not row["merged"] else ("clean" if row["revert_clean"] else
                                                 f"conflict: {', '.join(row['revert_conflicts'])}")
        print(f"| {row['batch']} | {row['verdict']} | {row['rounds']} | {row['rounds_source']} | {row['score']} | "
              f"{row.get('merge', 'no')} | {revert} |")
    print(json.dumps(report["summary"], ensure_ascii=False))


# ------------------------------------------------------------------------------------------------------- main


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="scripts/gate.py", description=__doc__.split("\n\n")[0] if __doc__ else "")
    parser.add_argument("--repo", type=Path, default=None, help="repository to judge (default: the current one)")
    parser.add_argument("--base", default=None, help="the certified base (default: the newer of merge-base HEAD "
                        "origin/main and merge-base HEAD main; refused when they diverge)")
    parser.add_argument("--checks", default=None, help=f"comma-separated subset of {', '.join(CHECKS)}")
    parser.add_argument("--targeted", action="store_true", help="also run pytest on the tests that import a "
                        "changed module (under the shared lock)")
    parser.add_argument("--fix", action="store_true", help="apply ruff's safe fixes and regenerate "
                        "docs/CAPABILITIES.md, then judge again; nothing else is ever changed")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--lock", type=Path, default=None, help="the shared test lock (default: <main "
                        "checkout>/state/pytest.lock)")
    parser.add_argument("--python", default=sys.executable, help="the interpreter for mypy, ruff and pytest")
    parser.add_argument("--trailer", default=None, help="the one line every commit message must end with (default: "
                        "the Co-Authored-By line of any Claude model; --collect writes this line, or the built-in one)")
    parser.add_argument("--message-file", type=Path, default=None, help="also judge this pending commit message")
    parser.add_argument("--committed", action="store_true", help="judge HEAD alone and fail on its violations "
                        "(review, integration): the index, the working tree and untracked files are not judged, and "
                        "the tool checks fail unless the working tree, untracked files included, is HEAD")
    parser.add_argument("--integrator", action="store_true", help="this branch integrates batches: it may edit "
                        "docs/DECISIONS.md, docs/TESTLOG.md and docs/STATUS.md, and may --collect")
    parser.add_argument("--strict-logs", action="store_true", help="the logs check fails (the default since AGENTS.md "
                        "§2 asks for entry files)")
    parser.add_argument("--advisory-logs", action="store_true", help="the logs check advises instead of failing: an "
                        "explicit opt-out, for a branch from before the rule")
    parser.add_argument("--require-certified", action="store_true", help="the base check fails instead of "
                        "advising when the base has no recorded green whole-suite run")
    parser.add_argument("--collect", action="store_true", help="integrator: append the entries in docs/log.d to "
                        "docs/DECISIONS.md and docs/TESTLOG.md in a commit of their own")
    parser.add_argument("--history", action="store_true", help="rounds to approval and β^N per batch instead")
    parser.add_argument("--reviews", type=Path, default=None, help=f"review folder (default: <main checkout>/{REVIEWS})")
    parser.add_argument("--beta", type=float, default=0.9, help="β for the arrival score β^N (default 0.9)")
    parser.add_argument("--ref", default="HEAD", help="history: the commit merges are reverted onto")
    return parser.parse_args(argv)


def _main_checkout(repo: Path) -> Path:
    """The main checkout (where state/ lives) of a repository or one of its worktrees."""
    return Path(out(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent


def _selected(raw: str | None, targeted: bool) -> tuple[str, ...]:
    names = DEFAULT_CHECKS if raw is None else tuple(name.strip() for name in raw.split(",") if name.strip())
    unknown = [name for name in names if name not in CHECKS]
    if unknown or not names:
        raise GateError(f"unknown check(s) {', '.join(unknown) or '(none given)'}; known: {', '.join(CHECKS)}")
    return tuple(dict.fromkeys((*names, "targeted") if targeted else names))


def _emit(report: dict[str, object], as_json: bool, human: Callable[[dict[str, object]], None]) -> None:
    if as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        human(report)


def main(argv: list[str] | None = None) -> int:
    args = _arguments(argv)
    try:
        if args.strict_logs and args.advisory_logs:  # before --history and --collect, which return early
            raise GateError("--strict-logs and --advisory-logs contradict each other: pass one")
        repo = Path(out(args.repo or Path.cwd(), "rev-parse", "--show-toplevel"))
        if args.history:
            reviews = args.reviews or _main_checkout(repo) / REVIEWS
            _emit(history(repo, reviews, args.beta, args.ref), args.json, _print_history)
            return 0
        if args.collect:
            if not args.integrator:
                raise GateError("--collect is the integrator's: pass --integrator on the integration branch")
            _emit(devlogs.collect(repo, args.trailer or TRAILER), args.json, devlogs.print_collected)
            return 0
        checks = _selected(args.checks, args.targeted)
        if args.committed and (args.message_file is not None or args.fix):
            raise GateError("--committed judges HEAD alone: --message-file and --fix are for a commit still to be made")
        if args.base:
            base, base_ref = commit_of(repo, args.base), args.base
        else:
            base, base_ref = default_base(repo)
        lock = args.lock or _main_checkout(repo) / "state" / "pytest.lock"
        options = Options(repo, base, base_ref, checks, args.fix, args.python, lock, args.trailer, args.message_file,
                          args.integrator, not args.advisory_logs, args.require_certified, args.committed)
    except GateError as error:
        print(f"gate: {error}", file=sys.stderr)
        return 2
    report = run(options)
    _emit(report, args.json, _print)
    return 0 if report["ok"] else 1

