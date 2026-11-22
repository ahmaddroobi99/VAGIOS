"""Run an approved project's own declared tests, and say what failed.

Only projects in config/approved-roots.txt, and only commands the project
itself declares and that Voice OS knows: pytest (pyproject.toml, pytest.ini,
setup.cfg, setup.py or tox.ini with a tests folder), `npm test` (a "test"
script in package.json), `cargo test` (Cargo.toml) and `go test ./...`
(go.mod). Never a command from a model, a web page or a README. Tests run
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

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from voice_os.cancel import end_group
from voice_os.files import ApprovedRoot
from voice_os.paths import STATE, open_private, private_dir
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
class TestCommand:
    argv: list[str]
    kind: str

    def shown(self) -> str:
        return " ".join(self.argv)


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


def declared_tests(root: Path) -> TestCommand | None:
    """The project's own test command, when it declares one Voice OS knows; None otherwise."""
    if (root / "pyproject.toml").is_file() or (root / "pytest.ini").is_file() or (root / "setup.cfg").is_file() \
            or (root / "setup.py").is_file() or (root / "tox.ini").is_file():
        if (root / "tests").is_dir() or (root / "test").is_dir() or (root / "pytest.ini").is_file():
            python = next((str(path) for path in (root / ".venv" / "bin" / "python", root / "venv" / "bin" / "python")
                           if path.is_file()), "python3")
            return TestCommand([python, "-m", "pytest", "-q"], "pytest")
    package = root / "package.json"
    if package.is_file():
        try:
            scripts = json.loads(package.read_text(encoding="utf-8")).get("scripts") or {}
        except (OSError, ValueError, AttributeError):
            scripts = {}
        test = str(scripts.get("test") or "") if isinstance(scripts, dict) else ""
        if test and "no test specified" not in test:
            return TestCommand(["npm", "test", "--silent"], "npm")
    if (root / "Cargo.toml").is_file():
        return TestCommand(["cargo", "test", "--quiet"], "cargo")
    if (root / "go.mod").is_file():
        return TestCommand(["go", "test", "./..."], "go")
    return None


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
    with os.fdopen(open_private(log, os.O_WRONLY | os.O_TRUNC), "w", encoding="utf-8") as handle:
        handle.write(f"$ {command.shown()}  (in {root.path})\n{output}")
    ctx.cancel.check()
    counts, failed = summarize(command.kind, output)
    run = TestRun(root.name, command.shown(), process.returncode, time.monotonic() - started, counts, failed,
                  str(log), timed_out)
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
        explained += f" The full output is in {run.log}."
    elif run.exit_code == 0:
        explained += " Nothing failed."
    return explained


def verify_test_results(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    return isinstance(ctx.notes.get("tests"), TestRun), said
