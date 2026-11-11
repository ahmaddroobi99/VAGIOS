"""The development gate: a control-invariant layer for the agents' commits (docs/process/PS2_WORKFLOW.md).

The model is PS2 (Yun, Li, Azizan, "Provably Safe, Yet Scalable RL", https://azizanlab.github.io/PS2-RL/). There a
safe set S holds the constraints that must hold at every step; a certified base set B is small and invariant; a backup
policy brings any state back to B; and a control-invariant layer projects every raw action onto the admissible set
before it is applied, so safety does not depend on trusting the policy. Here:

- S is the repository invariants below (CHECKS): mypy --strict, ruff, the capability catalog, the size budgets, the
  append-only decision and test logs, a category for every test file, no key-shaped value added, the attribution
  trailer on every commit, and no MIC-06..MIC-12 microphone step marked as settled by an agent.
- B is the base (``--base``, by default the fork point from origin/main): main at a green full-suite run.
- The backup policy is ``git revert`` of the branch's own (first-parent) commits, newest first, onto the branch head:
  the revert check proves it applies and arrives at the base's tree, without touching a working tree (git merge-tree
  does each revert on trees).
- The gate is the layer: every agent runs it before each commit, it names each violated constraint with the minimal
  fix, and ``--fix`` applies only the mechanical fixes that cannot weaken a constraint (ruff's safe fixes and the
  regenerated docs/CAPABILITIES.md). It never edits an append-only file, a budget, a category list or a message.

What it guarantees is only what these checks encode (the paper's Thm 4.3 holds only for the constraints in K(x)): a
logic bug that passes them passes the gate. ``history`` measures the other half, how fast batches arrived back at an
approved state (β^N for N review rounds), from the review files and git, and says which numbers are assumed.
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

from voice_os.files import SECRET_SHAPE

CHECKS = ("mypy", "ruff", "catalog", "size", "append_only", "categories", "secrets", "commits", "mic", "revert",
          "targeted")
# targeted runs pytest, so it is asked for (--targeted or --checks); the rest run by default.
DEFAULT_CHECKS = tuple(name for name in CHECKS if name != "targeted")
APPEND_ONLY = ("docs/DECISIONS.md", "docs/TESTLOG.md")
# Files every batch writes to (the two logs and the status page): a revert of an earlier batch meets a later one there.
SHARED_DOCS = (*APPEND_ONLY, "docs/STATUS.md")
TRAILER = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
REVIEWS = Path("state/backups/program/s2-2026-11-11")
LOCK_WAIT = "1800"
_UNTRACKED_LIMIT = 2_000_000


class GateError(Exception):
    """A usage error (unknown check, a base that is not a commit): exit 2, nothing judged."""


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
    status: str = "pass"  # pass or fail; a check that cannot run fails (the gate fails closed)
    violations: list[Violation] = field(default_factory=list)
    detail: dict[str, object] = field(default_factory=dict)

    def add(self, violation: Violation) -> None:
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
    trailer: str
    message_file: Path | None


# --------------------------------------------------------------------------------------------------------- git


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    done = subprocess.run(["git", "-C", str(repo), "-c", "core.quotePath=false", *args], capture_output=True,
                          text=True, errors="replace", check=False)
    if check and done.returncode != 0:
        raise GateError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done


def _out(repo: Path, *args: str) -> str:
    return _git(repo, *args).stdout.strip()


def _commit_of(repo: Path, ref: str) -> str:
    done = _git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
    if done.returncode != 0:
        raise GateError(f"{ref} is not a commit in {repo}")
    return done.stdout.strip()


def _show(repo: Path, ref: str, path: str) -> str | None:
    done = _git(repo, "show", f"{ref}:{path}", check=False)
    return done.stdout if done.returncode == 0 else None


def default_base(repo: Path) -> str:
    """The fork point from origin/main (or main): the certified base the branch started from."""
    for upstream in ("origin/main", "main"):
        done = _git(repo, "merge-base", "HEAD", upstream, check=False)
        if done.returncode == 0:
            return done.stdout.strip()
    raise GateError("no origin/main or main to take the base from: pass --base")


def _untracked(repo: Path) -> list[str]:
    return [name for name in _out(repo, "ls-files", "--others", "--exclude-standard", "-z").split("\0") if name]


def _changed(repo: Path, base: str) -> list[str]:
    """Every path the working tree differs in from the base, committed or not, and untracked files."""
    names = [name for name in _out(repo, "diff", "--name-only", "--no-renames", "-z", base, "--").split("\0") if name]
    return sorted(set(names) | set(_untracked(repo)))


_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def _readable(path: Path) -> str | None:
    """A regular file's text, or None for a link, a folder, a large file or a binary one."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > _UNTRACKED_LIMIT:
        return None
    data = path.read_bytes()
    return None if b"\0" in data else data.decode("utf-8", errors="replace")


def added_lines(repo: Path, base: str) -> list[tuple[str, int, str]]:
    """(path, line number, text) of each line the working tree has that the base does not: git diff -U0 against the
    base, and every line of an untracked file."""
    found: list[tuple[str, int, str]] = []
    diff = _out(repo, "diff", "-U0", "--no-color", "--no-ext-diff", "--no-renames", base, "--")
    path: str | None = None
    number = 0
    for line in diff.split("\n"):
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif (hunk := _HUNK.match(line)) is not None:
            number = int(hunk.group(1))
        elif line.startswith("+") and path is not None:
            found.append((path, number, line[1:]))
            number += 1
    for name in _untracked(repo):
        text = _readable(repo / name)
        if text is not None:
            found.extend((name, index, line) for index, line in enumerate(text.splitlines(), start=1))
    return found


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


CATALOG = "scripts/capability_catalog.py"


def check_catalog(options: Options, check: Check) -> None:
    if not (options.repo / CATALOG).is_file():
        check.detail["present"] = False
        return
    done = _run(options, [options.python, CATALOG, "--check"])
    if done.returncode != 0:
        check.add(Violation("catalog", f"docs/CAPABILITIES.md is out of date: {_tail(done.stdout + done.stderr, 3)}",
                            "scripts/gate.py --fix regenerates it (scripts/capability_catalog.py); commit the result",
                            "docs/CAPABILITIES.md"))


def fix_catalog(options: Options) -> bool:
    if not (options.repo / CATALOG).is_file():
        return False
    return _run(options, [options.python, CATALOG]).returncode == 0


# ------------------------------------------------------------------------------------------- repository checks


def _literal(source: str, name: str) -> tuple[object, int] | None:
    """The literal value assigned to ``name`` at the top level of ``source``, and its line."""
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value), node.lineno
    return None


SIZE_TEST = "tests/test_size_budget.py"


def check_size(options: Options, check: Check) -> None:
    """NFR-005.2: ptt.py and autopilot.py do not grow. The budget is the test's BUDGET, or the file's size at the
    base when that is smaller (the brief's 1945 and 1092 are those sizes at 2983a55; the test still says 1987 and
    1159): the gate holds the line where the base left it and never above the test."""
    test = options.repo / SIZE_TEST
    found = _literal(test.read_text(encoding="utf-8"), "BUDGET") if test.is_file() else None
    if found is None or not isinstance(found[0], dict):
        check.detail["present"] = False
        return
    budgets: dict[str, dict[str, int | None]] = {}
    for name, allowed in found[0].items():
        if not isinstance(name, str) or not isinstance(allowed, int):
            continue
        path = f"src/voice_os/{name}"
        at_base = _show(options.repo, options.base, path)
        base_lines = len(at_base.splitlines()) if at_base is not None else None
        budget = min(allowed, base_lines) if base_lines is not None else allowed
        current = options.repo / path
        lines = len(current.read_text(encoding="utf-8").splitlines()) if current.is_file() else 0
        budgets[name] = {"lines": lines, "budget": budget, "test": allowed, "base": base_lines}
        if lines > budget:
            check.add(Violation(
                "size", f"{name} is {lines} lines; budget {budget} ({SIZE_TEST} allows {allowed}, the base has "
                f"{base_lines})", f"move {lines - budget} or more lines out of {name} into another module; the "
                "budget is not raised", path, budget + 1))
    check.detail["files"] = budgets


def _first_difference(old: list[str], new: list[str]) -> int | None:
    for index, line in enumerate(old):
        if index >= len(new) or new[index] != line:
            return index + 1
    return None


def check_append_only(options: Options, check: Check) -> None:
    for path in APPEND_ONLY:
        before = _show(options.repo, options.base, path)
        if before is None:
            continue
        current = options.repo / path
        if not current.is_file():
            check.add(Violation("append_only", f"{path} was removed", f"restore it: git checkout {options.base_ref} "
                                f"-- {path}", path, 1))
            continue
        old, new = before.splitlines(), current.read_text(encoding="utf-8", errors="replace").splitlines()
        line = _first_difference(old, new)
        if line is None:
            continue
        what = "removed" if line > len(new) else "edited (or something was inserted above it)"
        check.add(Violation(
            "append_only", f"{path} line {line} is {what}: the file is append-only versus {options.base_ref}",
            f"restore lines 1-{len(old)} as they are at the base (git show {options.base_ref}:{path}) and append your "
            f"entry at the end instead of editing line {line}; a correction is a new entry that says what it "
            "replaces", path, line))


REPORT = "scripts/test_report.py"


def check_categories(options: Options, check: Check) -> None:
    script = options.repo / REPORT
    found = _literal(script.read_text(encoding="utf-8"), "CATEGORIES") if script.is_file() else None
    categories = found[0] if found is not None else None
    if found is None or not isinstance(categories, dict):
        check.add(Violation("categories", f"{REPORT} has no CATEGORIES dict", f"restore CATEGORIES in {REPORT}",
                            REPORT))
        return
    line = found[1]
    where: dict[str, list[str]] = {}
    for category, names in categories.items():
        for name in str(names).split():
            where.setdefault(name, []).append(str(category))
    listed = ", ".join(str(category) for category in categories)
    files = sorted((options.repo / "tests").glob("test_*.py"))
    for path in files:
        name = path.stem.removeprefix("test_")
        relative = path.relative_to(options.repo).as_posix()
        if name not in where:
            check.add(Violation("categories", f"{relative} is in no category of {REPORT}",
                                f'add "{name}" to one category in {REPORT} CATEGORIES (line {line}): {listed}',
                                relative))
        elif len(where[name]) > 1:
            check.add(Violation("categories", f"{name} is in {len(where[name])} categories: "
                                f"{', '.join(where[name])}", f'keep "{name}" in one category of {REPORT}',
                                REPORT, line))
    stems = {path.stem.removeprefix("test_") for path in files}
    check.detail["files"] = len(files)
    check.detail["listed_without_file"] = sorted(set(where) - stems)


def _key_shaped(found: str) -> bool:
    """A SECRET_SHAPE match that is a key by its shape (a provider prefix, a private key block, a JSON web token, a
    bearer value), not the "name = value" forms the cloud filter also cuts: those match code such as
    ``token = CancelToken()``, which a diff gate must not refuse. Measured on the S2 diff (24ad410..2983a55, 9466
    added lines): every match 39 lines, the key shapes 2 (both test fixtures)."""
    low = found.casefold()
    return low.startswith(("-----begin", "bearer")) or not any(mark in found for mark in ":=<>\"' \t")


def check_secrets(options: Options, check: Check, lines: list[tuple[str, int, str]]) -> None:
    for path, number, text in lines:
        for match in SECRET_SHAPE.finditer(text):
            value = match.group()
            if _key_shaped(value):
                check.add(Violation(
                    "secrets", f"a value shaped like a key or token was added ({value[:4]}..., {len(value)} "
                    "characters; voice_os.files.SECRET_SHAPE)", "remove it (and rotate the key if it is real); a "
                    'test fixture builds the value at run time ("sk-" + "..."), as tests/test_audit_log.py does '
                    "for its ghp_ token", path, number))
    check.detail["added_lines"] = len(lines)


_MIC = re.compile(r"\bMIC-0?(\d{1,2})(?:\s*(?:–|—|-|\.\.\.?|…|to)\s*(?:MIC-)?0?(\d{1,2}))?")
_PASS_WORD = re.compile(r"\b(?:pass|passed|passes|done|confirmed|accepted|signed[ -]off)\b|✅|✓|☑", re.IGNORECASE)
_NOT_PASSED = re.compile(r"\b(?:not|never|no|pending|manual-pending|remain|remains|open|await|awaits|awaiting|until|"
                         r"unless|only|must|need|needs|todo|fail|failed|blocked)\b", re.IGNORECASE)


def check_mic(options: Options, check: Check, lines: list[tuple[str, int, str]]) -> None:
    """Only Ahmad's answer marks a microphone step passed (scripts/acceptance_guide.py): an added line that names one
    of MIC-06..MIC-12 (or a range over them) with a pass word and no word that says it is still open."""
    for path, number, text in lines:
        named = False
        for found in _MIC.finditer(text):
            low = int(found.group(1))
            high = int(found.group(2)) if found.group(2) else low
            named = named or (low <= 12 and high >= 6)
        if named and _PASS_WORD.search(text) and not _NOT_PASSED.search(text):
            check.add(Violation("mic", "a line says a microphone step in 6..12 is settled; only Ahmad's "
                                "answer can", "write MANUAL-PENDING: only Ahmad's own answer "
                                "(scripts/acceptance_guide.py) marks the step", path, number))


def _message_ends_with(message: str, trailer: str) -> bool:
    lines = [line.strip() for line in message.strip().splitlines() if line.strip()]
    return bool(lines) and lines[-1] == trailer


def check_commits(options: Options, check: Check) -> None:
    """Every commit of the branch (merges are git's and are listed, not judged) ends with the trailer."""
    commits = _out(options.repo, "rev-list", "--reverse", f"{options.base}..HEAD").split()
    merges = set(_out(options.repo, "rev-list", "--merges", f"{options.base}..HEAD").split())
    head = _out(options.repo, "rev-parse", "HEAD")
    for commit in commits:
        if commit in merges:
            continue
        message = _out(options.repo, "log", "-1", "--format=%B", commit)
        if not _message_ends_with(message, options.trailer):
            subject = message.splitlines()[0] if message else ""
            how = ("git commit --amend" if commit == head else
                   "reword it (a history rewrite: only before the branch is shared or reviewed)")
            check.add(Violation("commits", f"{commit[:7]} {subject!r} does not end with the trailer",
                                f"{how} so its message ends with: {options.trailer}"))
    if options.message_file is not None:
        message = options.message_file.read_text(encoding="utf-8")
        if not _message_ends_with(message, options.trailer):
            check.add(Violation("commits", f"the message in {options.message_file} does not end with the trailer",
                                f"end it with: {options.trailer}", str(options.message_file)))
    check.detail["commits"] = len(commits)
    check.detail["merges_not_judged"] = len(merges)


def _revert_onto(repo: Path, tree: str, commit: str) -> tuple[str | None, list[str]]:
    """``git revert commit`` (-m 1 for a merge) applied to ``tree``: the new tree, or None and the conflicting paths.
    A revert is the three-way merge of the tree with the commit's first parent, over the commit itself."""
    done = _git(repo, "merge-tree", "--write-tree", "--name-only", f"--merge-base={commit}", tree, f"{commit}^1",
                check=False)
    lines = done.stdout.strip().splitlines()
    if done.returncode == 0 and lines:
        return lines[0], []
    if done.returncode == 1:
        conflicted = [line for line in lines[1:] if line and not line.startswith(("Auto-merging", "CONFLICT"))]
        return None, sorted(set(conflicted))
    raise GateError(f"git merge-tree for {commit[:7]}: {done.stderr.strip()}")


def check_revert(options: Options, check: Check) -> None:
    """The backup policy: the branch's first-parent commits, reverted newest first onto the head, apply cleanly and
    arrive at the base's tree (the tier-2 proof pattern, without a working tree). How many commits revert alone onto
    the head is reported as information: a later entry appended under an earlier one makes the earlier one not revert
    alone, and that is allowed."""
    repo = options.repo
    if _git(repo, "merge-base", "--is-ancestor", options.base, "HEAD", check=False).returncode != 0:
        check.add(Violation("revert", f"the base {options.base_ref} is not an ancestor of HEAD: the branch cannot be "
                            "judged against it", "judge against the fork point: --base $(git merge-base HEAD "
                            "origin/main)"))
        return
    commits = _out(repo, "rev-list", "--first-parent", f"{options.base}..HEAD").split()
    head_tree = _out(repo, "rev-parse", "HEAD^{tree}")
    tree = head_tree
    for commit in commits:
        reverted, conflicts = _revert_onto(repo, tree, commit)
        if reverted is None:
            subject = _out(repo, "log", "-1", "--format=%s", commit)
            check.add(Violation("revert", f"reverting {commit[:7]} {subject!r} after the commits above it conflicts "
                                f"in {', '.join(conflicts) or 'its paths'}", "split the commit so each concern "
                                "reverts on its own, or redo the merge so its first parent is the branch",
                                conflicts[0] if conflicts else None))
            break
        tree = reverted
    arrives = check.status == "pass" and tree == _out(repo, "rev-parse", f"{options.base}^{{tree}}")
    if check.status == "pass" and not arrives:
        check.add(Violation("revert", "reverting the branch's commits does not give the base's tree",
                            "judge against the fork point: --base $(git merge-base HEAD origin/main)"))
    alone = sum(1 for commit in commits if _revert_onto(repo, head_tree, commit)[0] is not None)
    dirty = bool(_out(repo, "status", "--porcelain", "--untracked-files=no"))
    check.detail.update({"commits": len(commits), "arrives_at_base": arrives, "revert_alone": alone,
                         "uncommitted_not_judged": dirty})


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


def targeted_files(repo: Path, changed: list[str]) -> list[str]:
    modules = {module for path in changed if (module := _module(path)) is not None}
    chosen: list[str] = []
    for path in sorted((repo / "tests").glob("test_*.py")):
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


# ---------------------------------------------------------------------------------------------------- the gate


FIXERS: dict[str, Callable[[Options], bool]] = {"ruff": fix_ruff, "catalog": fix_catalog}


_GREEN = re.compile(r"\d+ passed.*(?<!\d)0 failed")


def _sections(log: str) -> list[str]:
    """docs/TESTLOG.md split into its "## " entries."""
    return re.split(r"(?m)^(?=## )", log)


def _certified(repo: Path, base: str) -> dict[str, object]:
    """Information, not a check: whether docs/TESTLOG.md at the base has an entry that names the base (or an earlier
    first-parent commit that differs from it only under docs/) and records a run with "0 failed" over no named test
    file (a whole-suite run, not a targeted one)."""
    log = _show(repo, base, "docs/TESTLOG.md") or ""
    green = [(section, line) for section in _sections(log) for line in section.splitlines()
             if _GREEN.search(line) and "tests/test_" not in line]
    for commit in _out(repo, "rev-list", "--first-parent", "--max-count=20", base).split():
        evidence = [line for section, line in green if commit[:7] in section]
        if not evidence:
            continue
        changed = _out(repo, "diff", "--name-only", commit, base).split("\n") if commit != base else []
        if all(not name or name.startswith("docs/") for name in changed):
            return {"certified": True, "run_at": commit[:7], "evidence": evidence[0].strip()[:200],
                    "docs_only_since": commit != base}
    return {"certified": False, "note": "no TESTLOG entry with a whole-suite run with 0 failed at the base, or at a "
            "first-parent commit within 20 that differs from it only under docs/"}


def run(options: Options) -> dict[str, object]:
    lines: list[tuple[str, int, str]] | None = None

    def added() -> list[tuple[str, int, str]]:
        nonlocal lines
        if lines is None:
            lines = added_lines(options.repo, options.base)
        return lines

    runners: dict[str, Callable[[Check], None]] = {
        "mypy": lambda check: check_mypy(options, check),
        "ruff": lambda check: check_ruff(options, check),
        "catalog": lambda check: check_catalog(options, check),
        "size": lambda check: check_size(options, check),
        "append_only": lambda check: check_append_only(options, check),
        "categories": lambda check: check_categories(options, check),
        "secrets": lambda check: check_secrets(options, check, added()),
        "commits": lambda check: check_commits(options, check),
        "mic": lambda check: check_mic(options, check, added()),
        "revert": lambda check: check_revert(options, check),
        "targeted": lambda check: check_targeted(options, check),
    }
    checks: list[Check] = []
    fixed: list[str] = []
    for name in CHECKS:
        if name not in options.checks:
            continue
        check = Check(name)
        runners[name](check)
        fixer = FIXERS.get(name)
        if options.fix and check.status == "fail" and fixer is not None and fixer(options):
            fixed.append(name)
            check = Check(name)
            runners[name](check)
        checks.append(check)
    violations = [asdict(violation) for check in checks for violation in check.violations]
    return {
        "repo": str(options.repo),
        "base_ref": options.base_ref,
        "base": options.base,
        "head": _out(options.repo, "rev-parse", "HEAD"),
        "base_certification": _certified(options.repo, options.base),
        "ok": not violations,
        "checks": [{"name": c.name, "status": c.status, "violations": [asdict(v) for v in c.violations],
                    "detail": c.detail} for c in checks],
        "violations": violations,
        "not_run": [name for name in CHECKS if name not in options.checks],
        "fixed": fixed,
    }


def _print(report: dict[str, object]) -> None:
    print(f"gate: base {str(report['base'])[:7]} ({report['base_ref']}), head {str(report['head'])[:7]}")
    checks = report["checks"]
    assert isinstance(checks, list)
    for check in checks:
        print(f"  {check['status'].upper():4} {check['name']}")
        for violation in check["violations"]:
            place = violation["path"] or ""
            if place and violation["line"]:
                place += f":{violation['line']}"
            print(f"       {place + ': ' if place else ''}{violation['message']}")
            print(f"         fix: {violation['fix']}")
    if report["fixed"]:
        print(f"fixed (mechanical, then judged again): {', '.join(report['fixed'])}")  # type: ignore[arg-type]
    if report["not_run"]:
        print(f"not run (not a pass): {', '.join(report['not_run'])}")  # type: ignore[arg-type]
    count = len(report["violations"])  # type: ignore[arg-type]
    print("OK: no violation of the checks that ran" if report["ok"] else f"{count} violation(s)")


# ------------------------------------------------------------------------------------------------- history


def _merge_of(repo: Path, ref: str, batch: str) -> str | None:
    pattern = re.compile(rf"^Merge branch '[^']*\b{re.escape(batch)}'")
    for line in _out(repo, "log", "--merges", "--format=%H %s", ref).splitlines():
        commit, _, subject = line.partition(" ")
        if pattern.match(subject):
            return commit
    return None


def history(repo: Path, reviews: Path, beta: float, ref: str) -> dict[str, object]:
    """Rounds to approval per batch from the review files, and β^N, the value of arriving back in B after N review
    rounds (fewer is better). A review file with no "round" is counted as one round and marked "assumed": the file
    keeps only the last review, so an earlier rejected round could be missing. A batch not approved scores 0 and
    has not arrived. From git: whether the batch's merge reverts cleanly onto ``ref`` (git revert -m 1), the
    recoverability the paper measures, as found, and whether its only conflicts are in SHARED_DOCS (every batch
    writes to them, so an earlier batch's revert meets a later batch's entry there)."""
    if not reviews.is_dir():
        raise GateError(f"no review folder {reviews}")
    ref_commit = _commit_of(repo, ref)
    ref_tree = _out(repo, "rev-parse", f"{ref_commit}^{{tree}}")
    rows: list[dict[str, object]] = []
    for path in sorted(reviews.glob("*.review.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        batch = path.name.removesuffix(".review.json")
        recorded = data.get("round")
        rounds = recorded if isinstance(recorded, int) and recorded > 0 else 1
        approved = data.get("verdict") == "approve"
        row: dict[str, object] = {
            "batch": batch, "verdict": data.get("verdict"), "approved": approved, "rounds": rounds,
            "rounds_source": "recorded" if isinstance(recorded, int) else "assumed",
            "score": round(beta ** rounds, 4) if approved else 0.0,
            "must_fix_open": len(data.get("must_fix") or []), "should_fix": len(data.get("should_fix") or []),
        }
        merge = _merge_of(repo, ref_commit, batch)
        row["merged"] = merge is not None
        if merge is not None:
            row["merge"] = merge[:7]
            row["commits"] = len(_out(repo, "rev-list", f"{merge}^1..{merge}^2").split())
            reverted, conflicts = _revert_onto(repo, ref_tree, merge)
            row["revert_clean"] = reverted is not None
            row["revert_conflicts"] = conflicts
            row["revert_clean_but_logs"] = reverted is not None or set(conflicts) <= set(SHARED_DOCS)
        rows.append(row)
    approved_rows = [row for row in rows if row["approved"]]
    merged = [row for row in rows if row["merged"]]
    clean = [row for row in merged if row.get("revert_clean")]

    def mean(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 4) if values else None

    summary: dict[str, object] = {
        "batches": len(rows), "approved": len(approved_rows),
        "assumed_rounds": sum(1 for row in rows if row["rounds_source"] == "assumed"),
        "mean_rounds_to_approve": mean([float(str(row["rounds"])) for row in approved_rows]),
        "mean_score_all": mean([float(str(row["score"])) for row in rows]),
        "merged": len(merged), "merge_reverts_cleanly": len(clean),
        "recoverability": round(len(clean) / len(merged), 4) if merged else None,
        "merge_reverts_but_logs": sum(1 for row in merged if row.get("revert_clean_but_logs")),
        "beta": beta, "ref": ref_commit[:7],
    }
    return {"reviews": str(reviews), "batches": rows, "summary": summary}


def _print_history(report: dict[str, object]) -> None:
    rows = report["batches"]
    assert isinstance(rows, list)
    print("| Batch | Verdict | Rounds | Source | β^N | Merged | Merge reverts on ref |")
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
    parser.add_argument("--base", default=None, help="the certified base (default: merge-base HEAD origin/main)")
    parser.add_argument("--checks", default=None, help=f"comma-separated subset of {', '.join(CHECKS)}")
    parser.add_argument("--targeted", action="store_true", help="also run pytest on the tests that import a "
                        "changed module (under the shared lock)")
    parser.add_argument("--fix", action="store_true", help="apply ruff's safe fixes and regenerate "
                        "docs/CAPABILITIES.md, then judge again; nothing else is ever changed")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--lock", type=Path, default=None, help="the shared test lock (default: <main "
                        "checkout>/state/pytest.lock)")
    parser.add_argument("--python", default=sys.executable, help="the interpreter for mypy, ruff and pytest")
    parser.add_argument("--trailer", default=TRAILER, help="the line every commit message ends with")
    parser.add_argument("--message-file", type=Path, default=None, help="also judge this pending commit message")
    parser.add_argument("--history", action="store_true", help="rounds to approval and β^N per batch instead")
    parser.add_argument("--reviews", type=Path, default=None, help=f"review folder (default: <main checkout>/{REVIEWS})")
    parser.add_argument("--beta", type=float, default=0.9, help="β for the arrival score β^N (default 0.9)")
    parser.add_argument("--ref", default="HEAD", help="history: the commit merges are reverted onto")
    return parser.parse_args(argv)


def _main_checkout(repo: Path) -> Path:
    """The main checkout (where state/ lives) of a repository or one of its worktrees."""
    common = Path(_out(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    return common.parent


def _selected(raw: str | None, targeted: bool) -> tuple[str, ...]:
    names = DEFAULT_CHECKS if raw is None else tuple(name.strip() for name in raw.split(",") if name.strip())
    unknown = [name for name in names if name not in CHECKS]
    if unknown or not names:
        raise GateError(f"unknown check(s) {', '.join(unknown) or '(none given)'}; known: {', '.join(CHECKS)}")
    return tuple(dict.fromkeys((*names, "targeted") if targeted else names))


def main(argv: list[str] | None = None) -> int:
    args = _arguments(argv)
    try:
        repo = Path(_out(args.repo or Path.cwd(), "rev-parse", "--show-toplevel"))
        if args.history:
            reviews = args.reviews or _main_checkout(repo) / REVIEWS
            report = history(repo, reviews, args.beta, args.ref)
            if args.json:
                print(json.dumps(report, indent=2, ensure_ascii=False))
            else:
                _print_history(report)
            return 0
        checks = _selected(args.checks, args.targeted)
        base_ref = args.base or "merge-base HEAD origin/main"
        base = _commit_of(repo, args.base) if args.base else default_base(repo)
        lock = args.lock or _main_checkout(repo) / "state" / "pytest.lock"
        options = Options(repo, base, base_ref, checks, args.fix, args.python, lock, args.trailer, args.message_file)
        report = run(options)
    except GateError as error:
        print(f"gate: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        _print(report)
    return 0 if report["ok"] else 1
