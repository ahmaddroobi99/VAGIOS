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

from voice_os.paths import append_private, private_dir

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


# Memory a program takes when it starts, in MiB: estimates from ps RSS of the running copies on
# 2026-11-01 (Firefox's main process 475 MiB plus content processes of 300-600 MiB each; VS Code's
# seven processes 1.5 GiB with projects open), rounded down for a fresh start. Small programs are not checked.
START_MIB = {"firefox": 800, "vscode": 1000}
# earlyoom here sends SIGTERM when available memory AND free swap are both at or below 10%
# (/etc/default/earlyoom). A start that would leave memory under 15% while swap is under 25% free is
# refused, so Voice OS is never what pushes the machine to the point where earlyoom picks a victim:
# on 2026-10-30 that victim was the session's D-Bus daemon, and the desktop session ended.
MEM_FLOOR = 0.15
SWAP_FLOOR = 0.25


def launch_headroom(app_key: str, proc: Path = Path("/proc"), need_mib: int | None = None) -> str:
    """Why starting this program now could end the session, or "" when it fits. Only reads /proc/meminfo.

    ``need_mib``: the program's own estimate, for programs not in START_MIB (voice_os.appcatalog).
    """
    need = START_MIB.get(app_key, 0) if need_mib is None else need_mib
    if not need:
        return ""
    info = _meminfo(proc)
    total, available = info.get("MemTotal", 0), info.get("MemAvailable", 0)
    swap_total, swap_free = info.get("SwapTotal", 0), info.get("SwapFree", 0)
    if not total:
        return ""
    after = available - need * 1024
    swap_low = swap_total == 0 or swap_free <= SWAP_FLOOR * swap_total
    if after > MEM_FLOOR * total or not swap_low:
        return ""
    return (f"it needs about {need} MB and only {max(available, 0) // 1024} MB of memory is free with swap almost full. "
            "Close a program or some browser tabs first; when memory runs out, the system ends programs, "
            "and once it ended the whole desktop session")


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


def _cmdline(proc: Path, pid: int) -> list[str]:
    try:
        raw = (proc / str(pid) / "cmdline").read_bytes()
    except OSError:
        return []
    return [part.decode("utf-8", "replace") for part in raw.split(b"\0") if part]


def runtime_name(argv: list[str]) -> str:
    """A name for an assistant runtime that uses memory alongside Voice OS, or "".

    Matched on the program and its own arguments, never on a shell's command
    string, so a terminal that merely mentions Voice OS does not count.
    """
    if not argv:
        return ""
    program = argv[0].rsplit("/", 1)[-1]
    if program in {"llama-server", "ollama"}:
        return f"{program} (local model)"
    if program.startswith("python") or program == "voice-os":
        args = argv[1:]
        if program == "voice-os" or args[:2] == ["-m", "voice_os"]:
            return "Voice OS"
        if args[:2] == ["-m", "runtime.launch"]:
            folder = argv[0].split("/.venv/", 1)[0].rsplit("/", 1)[-1] if "/.venv/" in argv[0] else "a project"
            return f"{folder} runtime.launch"
    return ""


def other_runtimes(own_pid: int, proc: Path = Path("/proc")) -> list[tuple[int, str, int]]:
    """Other Voice OS copies and assistant runtimes with their RSS in KiB. Only read, never stopped."""
    found = []
    for entry in proc.iterdir():
        if not entry.name.isdigit() or int(entry.name) == own_pid:
            continue
        name = runtime_name(_cmdline(proc, int(entry.name)))
        if name:
            found.append((int(entry.name), name, _rss(proc, int(entry.name))))
    return sorted(found)


def record(path: Path, item: Sample, limit: int = LOG_LIMIT) -> None:
    """Append one line; past the limit the log moves to memory.log.1, replacing the older one."""
    private_dir(path.parent)
    if path.exists() and path.stat().st_size > limit:
        path.replace(path.with_name(path.name + ".1"))
    append_private(path, item.line() + "\n", encoding="ascii")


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
