"""A bounded stability run: the real actor, approval broker, orchestrator, task store and patch code on fakes.

    .venv/bin/python scripts/soak.py [minutes] [report.json]

Each round speaks a mix of commands to one long-lived Actor: several-step
tasks, approvals and rejections, Stop in the middle of a wait, a real pytest
run of a scratch project (a child process each time), a model fix proposed by
a stand-in model, applied after approve and undone. The desktop, browser and
model are the test suite's fakes, so nothing on this computer is clicked,
typed into or loaded, and no network is used. Every few rounds it samples the
process's resident memory, threads, open file descriptors and live child
processes, and checks that the task store and the approval broker hold no
stale state. It prints one line per sample and a summary, and fails (exit 1)
when memory keeps growing, a child process or a descriptor leaks, or state is
left behind.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from tests.test_assistant import FakeAssistant  # noqa: E402
from tests.test_browse import BrowserDesk, BrowserScreen  # noqa: E402
from tests.test_controls import _actor  # noqa: E402
from voice_os.assistant import Answer  # noqa: E402
from voice_os.cancel import CancelToken  # noqa: E402
from voice_os.files import load_library  # noqa: E402

SAMPLE_EVERY = 5
# A breath between rounds, so the run does not hold a CPU core of the desktop it shares.
PAUSE_SECONDS = 0.5
# Growth of resident memory after warm-up that counts as a leak, in KiB.
GROWTH_LIMIT_KIB = 20 * 1024
OPS = "def add(a, b):\n    return a - b\n"
FIX = "File: calc/ops.py\n<<<<<<< SEARCH\n    return a - b\n=======\n    return a + b\n>>>>>>> REPLACE\n"


def _status(field: str) -> int:
    for line in Path("/proc/self/status").read_text(encoding="ascii").splitlines():
        if line.startswith(field + ":"):
            return int(line.split()[1])
    return 0


def _children() -> int:
    me = str(os.getpid())
    count = 0
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            fields = (entry / "stat").read_text(encoding="ascii").rsplit(")", 1)[1].split()
        except OSError:
            continue
        if fields[1] == me and fields[0] != "Z":
            count += 1
    return count


def _project(base: Path) -> Path:
    root = base / "calc-project"
    (root / "calc").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "pyproject.toml").write_text("[project]\nname='calc'\n", encoding="utf-8")
    (root / "calc" / "__init__.py").write_text("", encoding="utf-8")
    (root / "calc" / "ops.py").write_text(OPS, encoding="utf-8")
    (root / "tests" / "conftest.py").write_text(
        "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parents[1]))\n", encoding="utf-8")
    (root / "tests" / "test_calc.py").write_text(
        "from calc.ops import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n", encoding="utf-8")
    (root / ".venv" / "bin").mkdir(parents=True)
    (root / ".venv" / "bin" / "python").symlink_to(sys.executable)
    return root


def _round(actor: object, desk: BrowserDesk, number: int) -> list[str]:
    """One round of commands; the replies that were not what the round expects."""
    say = actor.accept  # type: ignore[attr-defined]
    wrong: list[str] = []

    def expect(phrase: str, start: str) -> str:
        said = str(say(phrase))
        if not said.startswith(start):
            wrong.append(f"{phrase!r} -> {said[:120]!r}")
        return said

    desk._show("New Tab")
    said = str(actor._run_steps(["open git hub", "what windows are open"], goal="look around"))  # type: ignore[attr-defined]
    if not said.startswith("Done, 2 steps."):
        wrong.append(f"two steps -> {said[:120]!r}")
    expect("open git hub and close this window", "GitHub is open. Say approve to")
    expect("reject", "Rejected.")
    expect("open git hub and close this window", "GitHub is open. Say approve to")
    expect("stop", "Stopped.")
    actor.use_cancel(CancelToken())  # type: ignore[attr-defined]
    expect("approve", "There is nothing to approve.")
    expect("open git hub and run apt upgrade", "Step 2, run apt upgrade:")
    expect("model status", "Local model")
    if number % 3 == 0:
        # Read-only commands added 2026-10-31 and 2026-11-01: help topics, downloads, finding a file by name.
        expect("what can i say", "I'm Layla. Simple commands such as open firefox need no name")
        expect("help with code", "Say open classroom os in vs code")
        expect("what did i download", "Your newest download is notes.txt")
        expect("where is the file notes dot txt", "notes.txt is in Downloads")
    if number % 2 == 0:
        expect("run the tests of calc", "Say approve to run the declared tests")
        expect("approve", "Tests of calc")
        expect("propose a fix for the failing tests", "Proposed change to calc/ops.py")
        expect("show the change", "Change to calc/ops.py")
        expect("apply the change", "Say approve to apply")
        expect("approve", "Applied the change to calc/ops.py")
        expect("undo the change", "Say approve to put")
        expect("approve", "Put calc/ops.py back")
    return wrong


def main() -> int:
    minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 5.0
    report = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    base = Path(tempfile.mkdtemp(prefix="voice-os-soak-"))
    project = _project(base)
    roots = base / "roots.txt"
    roots.write_text(f"calc\t{project}\n", encoding="utf-8")
    desk = BrowserDesk(["New Tab"])
    model = FakeAssistant(answer=Answer(text=FIX, model="stub", stop_reason="end_turn"))
    model.status = lambda: "Local model: stub."  # type: ignore[attr-defined]
    with patch("voice_os.devtools.RUNS", base / "runs"), patch("voice_os.patches.PATCHES", base / "patches"):
        actor = _actor(desk, screen=BrowserScreen(desk, {}), files=load_library(roots), local_model=model,
                       spawn=lambda argv: desk._show("GitHub"), tasks=base / "tasks.sqlite3")
        (base / "Downloads").mkdir()
        (base / "Downloads" / "notes.txt").write_text("soak\n", encoding="utf-8")
        actor.runtime.home = base
        samples: list[dict[str, float]] = []
        problems: list[str] = []
        began = time.monotonic()
        number = 0
        while time.monotonic() - began < minutes * 60:
            number += 1
            problems.extend(f"round {number}: {line}" for line in _round(actor, desk, number))
            if actor.approvals.waiting() is not None or actor.confirm_wait is not None or actor.orchestrator.waiting_task:
                problems.append(f"round {number}: an approval or task was left waiting")
            if (project / "calc" / "ops.py").read_text(encoding="utf-8") != OPS:
                problems.append(f"round {number}: the project file was left changed")
            time.sleep(PAUSE_SECONDS)
            if number % SAMPLE_EVERY == 0:
                sample = {
                    "round": number,
                    "seconds": round(time.monotonic() - began, 1),
                    "rss_kib": _status("VmRSS"),
                    # Pages swapped out leave RSS but not the process: growth is judged on both.
                    "swap_kib": _status("VmSwap"),
                    "threads": _status("Threads"),
                    "fds": len(os.listdir("/proc/self/fd")),
                    "children": _children(),
                    "audit_records": len(actor.runtime.audit.records),
                    "stored_tasks": actor.tasks.count(),
                    "approval_history": len(actor.approvals.history),
                }
                samples.append(sample)
                print(json.dumps(sample), flush=True)
                if problems:
                    break
    warm = samples[len(samples) // 4] if samples else None
    last = samples[-1] if samples else None
    growth = (last["rss_kib"] + last["swap_kib"] - warm["rss_kib"] - warm["swap_kib"]) if warm and last else 0
    if last and warm:
        if growth > GROWTH_LIMIT_KIB:
            problems.append(f"resident plus swapped memory grew {growth} KiB after warm-up")
        if last["fds"] > warm["fds"] + 4:
            problems.append(f"open descriptors grew from {warm['fds']} to {last['fds']}")
        if last["children"]:
            problems.append(f"{last['children']} child processes still alive")
        if last["threads"] > warm["threads"] + 4:
            problems.append(f"threads grew from {warm['threads']} to {last['threads']}")
    summary = {"rounds": number, "minutes": round((time.monotonic() - began) / 60, 2), "memory_growth_kib_after_warmup": growth,
               "peak_rss_kib": max((sample["rss_kib"] for sample in samples), default=0), "problems": problems[:20]}
    print(json.dumps(summary), flush=True)
    if report is not None:
        report.write_text(json.dumps({"summary": summary, "samples": samples}, indent=1), encoding="utf-8")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
