"""Read-only answers about memory and disk space. Nothing is changed or killed."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_GB = 1024**3
_MB = 1024**2
# Program file names that read better as product names.
_NAMES = {
    "firefox": "Firefox",
    "code": "Visual Studio Code",
    "python": "Python",
    "python3": "Python",
    "Xorg": "the display server",
    "xfwm4": "the window manager",
    "xfdesktop": "the desktop",
    "thunar": "Thunar",
    "mousepad": "Mousepad",
    "xfce4-terminal": "the terminal",
    "dockerd": "Docker",
    "java": "Java",
    "node": "Node",
}


def read_meminfo() -> str:
    return Path("/proc/meminfo").read_text(encoding="ascii")


def process_table() -> str:
    try:
        result = subprocess.run(
            ["ps", "-eo", "rss=,args="], capture_output=True, text=True, timeout=5, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout if result.returncode == 0 else ""


@dataclass(frozen=True)
class Disk:
    total: int
    free: int


def home_disk() -> Disk:
    usage = shutil.disk_usage(Path.home())
    return Disk(usage.total, usage.free)


def _kib(meminfo: str, key: str) -> int | None:
    for line in meminfo.splitlines():
        if line.startswith(key + ":"):
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                return int(parts[1]) * 1024
    return None


def program_name(args: str) -> str:
    first = args.split()[0] if args.split() else ""
    base = os.path.basename(first.rstrip(":"))
    if base.startswith("python3."):
        base = "python3"
    return _NAMES.get(base, base)


def top_programs(table: str, count: int = 3) -> list[tuple[str, int]]:
    """Resident memory summed by program, largest first."""
    totals: dict[str, int] = {}
    for line in table.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) != 2 or not parts[0].isdigit():
            continue
        rss = int(parts[0]) * 1024
        if rss == 0 or parts[1].startswith("["):
            continue
        name = program_name(parts[1])
        if name:
            totals[name] = totals.get(name, 0) + rss
    return sorted(totals.items(), key=lambda item: item[1], reverse=True)[:count]


def size_words(size: int) -> str:
    if size >= _GB:
        return f"{size / _GB:.1f} gigabytes"
    return f"{round(size / _MB)} megabytes"


def memory_line(meminfo: str, table: str) -> str:
    total = _kib(meminfo, "MemTotal")
    available = _kib(meminfo, "MemAvailable")
    if total is None or available is None:
        return "I cannot read the memory figures."
    used = total - available
    line = f"Memory: {used / _GB:.1f} of {total / _GB:.1f} gigabytes in use."
    top = top_programs(table)
    if not top:
        return line
    named = [f"{name} at {size_words(size)}" for name, size in top]
    if len(named) == 1:
        return f"{line} The most is {named[0]}."
    return f"{line} The most is {named[0]}, then {', then '.join(named[1:])}."


def disk_line(disk: Disk) -> str:
    return f"Your home disk has {disk.free / _GB:.0f} gigabytes free of {disk.total / _GB:.0f}."


class SystemInfo:
    """Readers are injectable so tests do not depend on this machine."""

    def __init__(
        self,
        meminfo: Callable[[], str] = read_meminfo,
        processes: Callable[[], str] = process_table,
        disk: Callable[[], Disk] = home_disk,
    ) -> None:
        self.meminfo = meminfo
        self.processes = processes
        self.disk = disk


def run_system_status(arguments: dict[str, str], ctx: Any) -> str:
    system: SystemInfo | None = ctx.system
    if system is None:
        return "System status is not connected."
    if arguments["topic"] == "memory":
        return memory_line(system.meminfo(), system.processes())
    return disk_line(system.disk())


def verify_system_status(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    system: SystemInfo | None = ctx.system
    if system is None:
        return False, "not connected"
    if arguments["topic"] == "memory":
        meminfo = system.meminfo()
        total = _kib(meminfo, "MemTotal")
        if total is None:
            return False, "meminfo unreadable"
        return f"of {total / _GB:.1f} gigabytes" in said, f"MemTotal {total} bytes"
    disk = system.disk()
    free_now = disk.free / _GB
    try:
        spoken = float(said.split(" has ", 1)[1].split(" gigabytes", 1)[0])
    except (IndexError, ValueError):
        return False, said
    return abs(spoken - free_now) <= 1.0, f"free {free_now:.1f} GB of {disk.total / _GB:.0f}"
