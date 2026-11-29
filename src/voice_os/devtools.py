"""Run an approved project's own declared tests, and say what failed.

Only projects in config/approved-roots.txt, and only commands the project
itself declares and that Voice OS knows: pytest (pyproject.toml, pytest.ini,
setup.cfg, setup.py or tox.ini with a tests folder), `npm test` (a "test"
script in package.json), `cargo test` (Cargo.toml) and `go test ./...`
(go.mod), as voice_os.files.declared_tests reads them. Never a command from a model, a web page or a README. Tests run
the project's code on this computer, so the step is tier 2 and waits for
“approve”. No shell: an argument list in the project folder, its own
process group (Stop ends it), a time limit, and secret-looking environment
variables left out. The full output goes to state/test-runs/ (mode 600);
only counts and failing test names are spoken, with secret-looking lines
withheld, because test output is untrusted text. The files these commands
read as their configuration or run before any test (is_runner_file:
conftest.py, package.json, build.rs, ...) are never given to the model to
change, since applying a change runs the tests at once.
"""

from __future__ import annotations

import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from voice_os.cancel import CancelToken, end_group
from voice_os.files import SKIP_DIRS, ApprovedRoot, confined_file, safe_text, safe_text_from_file
# What a project declares is read in voice_os.files; these two are asked of this module too (voice_os.patches).
from voice_os.files import TestCommand as TestCommand, declared_tests as declared_tests
from voice_os.paths import STATE, private_dir
from voice_os.projects import resolve
from voice_os.authgate import require

RUNS = STATE / "test-runs"
TEST_SECONDS = 600.0
_SECRET_NAME = re.compile(r"key|token|secret|password|passwd|auth|credential|cookie|session", re.IGNORECASE)
_SECRET_LINE = re.compile(r"(api[_-]?key|token|secret|password|authorization|bearer)\s*[:=]", re.IGNORECASE)
_PYTEST_SUMMARY = re.compile(r"(\d+ (?:passed|failed|errors?|skipped|xfailed|xpassed|deselected|warnings?)\b.*?) in [\d.]+s")
_PYTEST_FAILED = re.compile(r"^(?:FAILED|ERROR) (\S+)")
# Files a project's test or build command reads as its configuration or runs as code whichever tests are chosen, at
# any depth (a workspace runs its members' too). A model's edit to one would choose what runs (package.json's test
# script, pytest's addopts and plugins, a build.rs, a toolchain line), and "apply the change" runs the tests in the
# same step, so voice_os.patches and voice_os.fixes never give one to the model to change. Lower case.
RUNNER_FILES = frozenset({
    # pytest, and Python packaging and task tools
    "conftest.py", "pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml", "pyproject.toml", "setup.cfg",
    "setup.py", "tox.ini", "noxfile.py",
    # npm test: the scripts, and npm's own settings (script-shell, node-options)
    "package.json", ".npmrc",
    # cargo test and go test, and the toolchain they pick
    "cargo.toml", "build.rs", "rust-toolchain", "rust-toolchain.toml", "go.mod", "go.work",
    # make and cmake
    "makefile", "gnumakefile", "cmakelists.txt",
})
# The test tools an npm test script starts load their configuration as code: jest.config.js, vitest.config.ts,
# vite.config.mjs, karma.conf.js, babel.config.json (babel-jest), .babelrc, .mocharc.yml.
_TOOL_CONFIG = re.compile(r"^(?:(?:jest|vitest|vite|karma|ava|babel|playwright|cypress)\.(?:config|conf|workspace)"
                          r"\.[a-z]+|\.(?:babelrc|mocharc)(?:\.[a-z]+)?)$")


def is_runner_file(relative: str | Path) -> bool:
    """True for a file a test or build command runs as its configuration (RUNNER_FILES), in any folder."""
    parts = Path(relative).parts
    name = parts[-1].lower() if parts else ""
    if name in RUNNER_FILES or name.endswith((".mk", ".cmake")) or _TOOL_CONFIG.match(name):
        return True
    # cargo's own settings can name the command that runs the test binaries.
    return len(parts) > 1 and parts[-2] == ".cargo" and name in {"config", "config.toml"}


@dataclass
class TestRun:
    project: str
    command: str
    exit_code: int | None
    seconds: float
    counts: str
    failed: list[str] = field(default_factory=list)
    log: str = ""
    timed_out: bool = False

    def summary(self) -> str:
        if self.timed_out:
            return f"The tests of {self.project} ran longer than {int(TEST_SECONDS // 60)} minutes, so I stopped them."
        head = f"Tests of {self.project}, {self.command}: "
        if self.counts:
            head += self.counts + "."
        else:
            head += "they passed." if self.exit_code == 0 else f"they ended with exit code {self.exit_code}."
        if self.failed:
            shown = ", ".join(self.failed[:5]) + (f", and {len(self.failed) - 5} more" if len(self.failed) > 5 else "")
            head += f" Failed: {shown}."
        return head


# What counts as a test file when asking which changed files the tests import, and how many are read at most.
_TEST_FILE = re.compile(r"^(?:test_.+\.py|.+_test\.py|conftest\.py|.+_test\.go|.+\.(?:test|spec)\.[cm]?[jt]sx?)$")
_TEST_DIRS = frozenset({"tests", "test", "__tests__"})
_IMPORTABLE = (".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".go", ".rs")
MAX_TEST_FILES = 400
# The search for test files looks at this many files and folders at most, tests or not, and looks at Stop every
# _CHECK_EVERY of them: an approved folder can be a whole home project tree, and the search runs inside a reply.
MAX_FILES_SEEN = 20_000
_CHECK_EVERY = 200
_PY_IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+(\.*[\w.]*)[ \t]+import[ \t]+(\([^)]*\)|[^\n#;]+)|import[ \t]+([^\n#;]+))",
                        re.MULTILINE)
_JS_IMPORT = re.compile(r"""(?:\bfrom\s+|\bimport\s*\(?\s*|\brequire\s*\(\s*)["']([^"']+)["']""")


def _is_test_file(relative: Path) -> bool:
    name = relative.name
    return bool(_TEST_FILE.match(name)) or (name.endswith(_IMPORTABLE) and bool(_TEST_DIRS & set(relative.parts[:-1])))


def _imported_names(text: str) -> set[str]:
    """What a test file imports: Python modules as dotted names (and each name imported from one), JavaScript module
    specifiers by their last part without its extension."""
    names: set[str] = set()
    for source, imported, plain in _PY_IMPORT.findall(text):
        if plain:
            names.update(part.split(" as ")[0].strip() for part in plain.split(","))
            continue
        base = source.lstrip(".")
        for part in imported.replace("(", " ").replace(")", " ").split(","):
            item = part.strip().split(" as ")[0].strip()
            if item and item != "*":
                names.add(f"{base}.{item}" if base else item)
        if base:
            names.add(base)
    for specifier in _JS_IMPORT.findall(text):
        last = specifier.rstrip("/").rsplit("/", 1)[-1]
        names.add(last.split(".")[0] if "." in last else last)
    return {name for name in names if re.fullmatch(r"[\w.@-]+", name)}


def _module_names(relative: Path) -> set[str]:
    """The names an import of this file can use: every dotted tail of its path ("src/calc/ops.py": src.calc.ops,
    calc.ops, ops; a package's __init__.py by its folder), and a JavaScript file's own name."""
    parts = list(relative.with_suffix("").parts)
    if parts and parts[-1] in {"__init__", "index"} and len(parts) > 1:
        parts = parts[:-1]
    return {".".join(parts[start:]) for start in range(len(parts))}


def untested_files(root: Path, changed: list[str], cancel: CancelToken | None = None) -> list[str]:
    """Changed code files no test file of the project imports (``changed`` are paths inside ``root``).

    Read only: test files are found by name (test_*.py, *_test.py, conftest.py, *_test.go, *.test.js, *.spec.ts,
    ... or any code file in a tests, test or __tests__ folder), outside SKIP_DIRS and hidden folders, links not
    followed, at most MAX_TEST_FILES, each read through voice_os.files (inside the project, its first 64 KiB). A
    Python or JavaScript file counts as imported when a test imports one of its module names; a Go file when its
    folder has a _test.go file; a Rust file when it holds its own #[test] or #[cfg(test)], or a test names it.
    Changed test files themselves and files that are not code are never listed. A heuristic: it under-counts what
    the tests reach, never invents a test.

    Bounded: the search ends after MAX_FILES_SEEN files and folders, whatever they are (tests past that are not
    found, so more is listed, never less). ``cancel`` is the step's token: Stop ends the search (Cancelled), looked
    at before it starts and every _CHECK_EVERY files."""
    targets = [Path(name) for name in changed if name.endswith(_IMPORTABLE) and not _is_test_file(Path(name))]
    if not targets:
        return []
    if cancel is not None:
        cancel.check()
    real = root.resolve()
    imported: set[str] = set()
    texts: list[str] = []
    go_folders: set[Path] = set()
    seen = 0
    looked = 0
    for folder, folders, names in os.walk(real, followlinks=False):
        folders[:] = sorted(name for name in folders if name not in SKIP_DIRS and not name.startswith("."))
        looked += 1
        for name in sorted(names):
            looked += 1
            if looked > MAX_FILES_SEEN:
                break
            if cancel is not None and looked % _CHECK_EVERY == 0:
                cancel.check()
            relative = Path(folder, name).relative_to(real)
            if not _is_test_file(relative):
                continue
            seen += 1
            if name.endswith("_test.go"):
                go_folders.add(relative.parent)
            path = confined_file(real, Path(folder, name))
            text = safe_text_from_file(path) if path is not None else None
            if text is not None:
                imported |= _imported_names(text)
                texts.append(text)
            if seen >= MAX_TEST_FILES:
                break
        if seen >= MAX_TEST_FILES or looked > MAX_FILES_SEEN:
            break
    left: list[str] = []
    for target in targets:
        if target.suffix == ".go":
            covered = target.parent in go_folders
        elif target.suffix == ".rs":
            own = safe_text(real, str(target)) or ""
            covered = "#[test]" in own or "#[cfg(test)]" in own or any(
                re.search(rf"\b{re.escape(target.stem)}\b", text) for text in texts)
        else:
            covered = bool(_module_names(target) & imported)
        if not covered:
            left.append(str(target))
    return left


def _environment() -> dict[str, str]:
    environment = {name: value for name, value in os.environ.items() if not _SECRET_NAME.search(name)}
    # No bytecode written into the project: a change applied within a second of the last run, with the
    # same file size, would otherwise be shadowed by its stale .pyc (Python checks mtime in whole seconds).
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return environment


def _shown_line(line: str) -> str:
    return "[withheld]" if _SECRET_LINE.search(line) else line.strip()


def summarize(kind: str, output: str) -> tuple[str, list[str]]:
    """Counts and failing test names from a test run's output."""
    lines = output.splitlines()
    counts = ""
    failed: list[str] = []
    if kind == "pytest":
        for line in reversed(lines):
            found = _PYTEST_SUMMARY.search(line)
            if found:
                counts = found.group(1)
                break
        failed = [found.group(1) for line in lines if (found := _PYTEST_FAILED.match(line.strip()))]
    elif kind == "npm":
        for line in reversed(lines):
            if re.search(r"\bTests?:\s+.*\d", line):
                counts = _shown_line(line).replace("Tests:", "").strip()
                break
        failed = [_shown_line(line).lstrip("✕× ").strip() for line in lines if line.strip().startswith(("✕", "×"))]
    elif kind == "cargo":
        result = next((line for line in reversed(lines) if line.startswith("test result:")), "")
        counts = ", ".join(part.strip() for part in result.replace("test result:", "").split(";")[:2]) if result else ""
        failed = [line.split()[1] for line in lines if line.startswith("test ") and line.rstrip().endswith("FAILED")]
    elif kind == "go":
        failed = [line.split()[2] for line in lines if line.startswith("--- FAIL:") and len(line.split()) > 2]
    return counts, [_shown_line(name) for name in failed if name]


def run_tests(arguments: dict[str, str], ctx: Any) -> str:
    root, problem = resolve(arguments, ctx)
    if root is None:
        return problem
    command = declared_tests(root.path)
    if command is None:
        return f"{root.name} declares no test command I know: pytest, npm test, cargo test or go test."
    ctx.notes["project"] = root.name
    run = execute_tests(root, command, ctx)
    return run.summary() if isinstance(run, TestRun) else run


def execute_tests(root: ApprovedRoot, command: TestCommand, ctx: Any) -> TestRun | str:
    """Run ``command`` in ``root``: the run (also kept in ctx.notes["tests"]), or why it could not start."""
    require("spawn", "devtools.execute_tests")
    ctx.cancel.check()
    private_dir(RUNS)
    started = time.monotonic()
    try:
        process = subprocess.Popen(
            command.argv, cwd=root.path, env=_environment(), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
        )
    except OSError as error:
        return f"I could not start {command.shown()}: {error.strerror or error}."
    ctx.cancel.track(process)
    # Past its time limit it gets SIGTERM, then SIGKILL, and the wait for its output is bounded (voice_os.cancel).
    output_bytes, timed_out = end_group(process, TEST_SECONDS)
    # Ended and waited for: a later Stop must not signal its process id, which may be another program's now.
    ctx.cancel.untrack(process)
    output = output_bytes.decode("utf-8", errors="replace")
    log = RUNS / f"{root.name}-{time.strftime('%Y%m%d-%H%M%S')}.log"
    # Scrubbed as a command's log is, or not written at all, and the folder pruned (W5-I B4, E4).
    from voice_os.commands import write_log

    kept = write_log(log, f"$ {command.shown()}  (in {root.path})", output)
    ctx.cancel.check()
    counts, failed = summarize(command.kind, output)
    run = TestRun(root.name, command.shown(), process.returncode, time.monotonic() - started, counts, failed,
                  kept, timed_out)
    ctx.notes["tests"] = run
    return run


def verify_run_tests(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    run = ctx.notes.get("tests")
    if not isinstance(run, TestRun) or run.timed_out or run.exit_code is None:
        return False, said
    return said.startswith("Tests of "), f"exit {run.exit_code}; {run.counts or 'no counts'}; log {run.log}"


def run_test_results(_arguments: dict[str, str], ctx: Any) -> str:
    """The last test run, again, with where its full output is."""
    run = ctx.notes.get("tests")
    if not isinstance(run, TestRun):
        return "No tests have run in this session. Say run the tests."
    explained = run.summary()
    if run.failed and run.exit_code != 0:
        # A log that was not written says why (commands.NOT_SCRUBBED, W5-I E7), never "is in not kept".
        explained += f" Its full output was {run.log}." if run.log.startswith("not kept:") else (
            f" The full output is in {run.log}.")
    elif run.exit_code == 0:
        explained += " Nothing failed."
    return explained


def verify_test_results(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    return isinstance(ctx.notes.get("tests"), TestRun), said
