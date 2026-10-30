"""Memory of Voice OS and of the machine, read from /proc.

On 2026-10-30 earlyoom killed Firefox tabs and then the session's D-Bus
daemon, which ended the whole desktop session and Voice OS with it. Voice OS
was not a target. One line a minute in state/logs/memory.log shows next time
whether Voice OS grew before such an event. Nothing here frees, kills, or
changes a system setting.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

LOG_LIMIT = 256_000
# Below this the window says memory is low. earlyoom here acts at 10% of memory and swap.
LOW_MIB = 400


@dataclass
class Sample:
    when: str
    rss_kib: int
    helpers_kib: int
    available_kib: int
    swap_free_kib: int

    def line(self) -> str:
        return (
            f"{self.when} rss_kib={self.rss_kib} helpers_kib={self.helpers_kib} "
            f"available_kib={self.available_kib} swap_free_kib={self.swap_free_kib}"
        )

    @property
    def low(self) -> bool:
        return 0 < self.available_kib < LOW_MIB * 1024


def _meminfo(proc: Path) -> dict[str, int]:
    values: dict[str, int] = {}
    try:
        lines = (proc / "meminfo").read_text(encoding="ascii").splitlines()
    except OSError:
        return values
    for line in lines:
        name, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            values[name] = int(parts[0])
    return values


def _rss(proc: Path, pid: int) -> int:
    try:
        for line in (proc / str(pid) / "status").read_text(encoding="ascii").splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        return 0
    return 0


def _children(proc: Path, pid: int) -> list[int]:
    found: list[int] = []
    for task in sorted((proc / str(pid) / "task").glob("*")):
        try:
            found += [int(item) for item in (task / "children").read_text(encoding="ascii").split()]
        except (OSError, ValueError):
            continue
    return found


def sample(pid: int, proc: Path = Path("/proc"), clock: float | None = None) -> Sample:
    """This process, the processes it started (the Piper voice, OCR), and the machine."""
    helpers = 0
    seen = {pid}
    queue = _children(proc, pid)
    while queue:
        child = queue.pop()
        if child in seen:
            continue
        seen.add(child)
        helpers += _rss(proc, child)
        queue += _children(proc, child)
    info = _meminfo(proc)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(clock))
    return Sample(stamp, _rss(proc, pid), helpers, info.get("MemAvailable", 0), info.get("SwapFree", 0))


def record(path: Path, item: Sample, limit: int = LOG_LIMIT) -> None:
    """Append one line; past the limit the log moves to memory.log.1, replacing the older one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > limit:
        path.replace(path.with_name(path.name + ".1"))
    with path.open("a", encoding="ascii") as handle:
        handle.write(item.line() + "\n")


def summary(path: Path) -> str:
    """Spoken-length summary of the log: how many samples, largest Voice OS, least memory free."""
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except OSError:
        return "There is no memory log yet."
    rows = []
    for line in lines:
        fields = dict(part.split("=", 1) for part in line.split()[1:] if "=" in part)
        try:
            rows.append((line.split()[0], int(fields["rss_kib"]) + int(fields["helpers_kib"]), int(fields["available_kib"])))
        except (KeyError, ValueError, IndexError):
            continue
    if not rows:
        return "There is no memory log yet."
    largest = max(rows, key=lambda row: row[1])
    least = min(rows, key=lambda row: row[2])
    return (
        f"{len(rows)} samples from {rows[0][0]} to {rows[-1][0]}. "
        f"Voice OS with its helpers peaked at {largest[1] // 1024} MiB at {largest[0]}. "
        f"Least memory available: {least[2] // 1024} MiB at {least[0]}."
    )
