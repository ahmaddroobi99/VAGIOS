"""Read-only answers about memory and disk space, and the host's tier for `voice-os check`. Nothing is changed or
killed."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping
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


# The host and its tier (aios-spec CAP-0001, REQ-0001.01-.07: docs/aios-requirements/P00-setup/CAP-0001-host-tier.md).
# Tier A: a discrete GPU with at least 16 GB of VRAM; B: at least 8 GB; C: anything else, an unreadable VRAM included.
# GB here is 10^9 bytes: a driver reports a little less than the card's size (a 16 GB card about 16,376 MiB, an 8 GB
# one about 8,188 MiB), and 10^9 keeps those cards in their tier while a 12 GiB card stays under 16 and a 6 GiB under 8.
TIER_A_BYTES = 16 * 10**9
TIER_B_BYTES = 8 * 10**9
# Only listing commands, each with a time limit, so the whole inspection ends well inside REQ-0001.06's 30 seconds.
PROBE_SECONDS = 5.0
NVIDIA_QUERY = ("nvidia-smi", "--query-gpu=pci.bus_id,memory.total", "--format=csv,noheader,nounits")
PCI_DEVICES = Path("/sys/bus/pci/devices")
# `lspci -Dnn`: "<domain:bus:slot.fn> <class name> [<class>]: <name> [<vendor>:<device>]", then maybe " (rev ..)".
_LSPCI = re.compile(r"^(\S+) (.+?) \[([0-9a-f]{4})\]: (.+?) \[([0-9a-f]{4}):[0-9a-f]{4}\](?: \(rev [0-9a-f]+\))?\s*$")
_SLOT = re.compile(r"^[0-9a-f]{4,8}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
_NVIDIA, _AMD, _INTEL = "10de", "1002", "8086"


@dataclass(frozen=True)
class Gpu:
    slot: str
    name: str
    discrete: bool
    vram: int | None  # bytes; None when it could not be read (or the GPU is integrated)


@dataclass(frozen=True)
class Host:
    cpu: str | None
    ram: int | None
    gpus: tuple[Gpu, ...]
    tier: str | None  # "A", "B" or "C"; None when the CPU or the memory could not be read
    reason: str


def _listing(argv: tuple[str, ...]) -> str:
    """The output of a listing command that is installed, or "" (not installed, failed, too slow). No shell."""
    if shutil.which(argv[0]) is None:
        return ""
    try:
        result = subprocess.run(list(argv), capture_output=True, text=True, timeout=PROBE_SECONDS, check=False,
                                env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout if result.returncode == 0 else ""


def read_cpuinfo() -> str:
    try:
        return Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def run_lscpu() -> str:
    return _listing(("lscpu",))


def run_lspci() -> str:
    return _listing(("lspci", "-Dnn"))


def run_nvidia_smi() -> str:
    return _listing(NVIDIA_QUERY)


def sysfs_vram(slot: str, root: Path = PCI_DEVICES) -> int | None:
    """amdgpu's VRAM size in bytes for the GPU at PCI address ``slot``; None when there is no such file or number."""
    if not _SLOT.match(slot):
        return None
    try:
        text = (root / slot / "mem_info_vram_total").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return None
    return int(text) if text.isdigit() else None


def _field(text: str, key: str) -> str | None:
    """The value of the first "<key>: <value>" line with a value."""
    for line in text.splitlines():
        name, sep, value = line.partition(":")
        if sep and name.strip() == key and value.strip():
            return value.strip()
    return None


def cpu_model(cpuinfo: str, lscpu: Callable[[], str]) -> str | None:
    """The CPU's name from /proc/cpuinfo ("model name"), else from lscpu ("Model name", ARM); None when neither has
    it. lscpu runs only when /proc/cpuinfo does not say."""
    return _field(cpuinfo, "model name") or _field(lscpu(), "Model name")


def _discrete(vendor: str, name: str) -> bool:
    """NVIDIA and AMD graphics count as discrete, Intel's only when it is an Arc card. (An AMD APU's graphics count
    too; their small or unreadable VRAM still gives Tier C.)"""
    if vendor in (_NVIDIA, _AMD):
        return True
    return vendor == _INTEL and bool(re.search(r"\bArc\b", name))


def _nvidia_vram(smi: str) -> dict[str, int]:
    """Bytes by PCI address (bus:slot.fn, lower case) from NVIDIA_QUERY's output; values that are not numbers are
    left out."""
    found: dict[str, int] = {}
    for line in smi.splitlines():
        bus, _sep, mib = line.partition(",")
        if mib.strip().isdigit():
            found[bus.strip().lower().split(":", 1)[-1]] = int(mib.strip()) * 1024 * 1024
    return found


def inspect_host(
    *,
    cpuinfo: Callable[[], str] = read_cpuinfo,
    lscpu: Callable[[], str] = run_lscpu,
    meminfo: Callable[[], str] = read_meminfo,
    lspci: Callable[[], str] = run_lspci,
    nvidia_smi: Callable[[], str] = run_nvidia_smi,
    vram: Callable[[str], int | None] = sysfs_vram,
) -> Host:
    """The CPU, the RAM, the graphics and one tier (REQ-0001.01-.07). Only reads: /proc, sysfs and listing commands
    (lscpu when /proc/cpuinfo has no model name, lspci, nvidia-smi when an NVIDIA GPU is listed). Nothing is
    downloaded. Each reader is injectable, so tests give canned outputs."""
    cpu = cpu_model(cpuinfo(), lscpu)
    try:
        ram = _kib(meminfo(), "MemTotal")
    except OSError:
        ram = None
    display: list[tuple[str, str, str]] = []  # (slot, name, vendor) of each display controller (PCI class 03xx)
    for line in lspci().splitlines():
        found = _LSPCI.match(line)
        if found is not None and found.group(3).startswith("03"):
            display.append((found.group(1), found.group(4), found.group(5)))
    smi = _nvidia_vram(nvidia_smi()) if any(vendor == _NVIDIA for _slot, _name, vendor in display) else {}
    gpus: list[Gpu] = []
    for slot, name, vendor in display:
        discrete = _discrete(vendor, name)
        size = (smi.get(slot.lower().split(":", 1)[-1]) or vram(slot)) if discrete else None
        gpus.append(Gpu(slot, name, discrete, size))
    if cpu is None:
        return Host(None, ram, tuple(gpus), None, "the CPU model could not be read")
    if ram is None:
        return Host(cpu, None, tuple(gpus), None, "the memory total could not be read")
    sizes = [gpu.vram for gpu in gpus if gpu.discrete and gpu.vram is not None]
    best = max(sizes, default=0)
    if best >= TIER_A_BYTES:
        return Host(cpu, ram, tuple(gpus), "A", "a discrete GPU with at least 16 GB of VRAM")
    if best >= TIER_B_BYTES:
        return Host(cpu, ram, tuple(gpus), "B", "a discrete GPU with at least 8 GB and less than 16 GB of VRAM")
    if any(gpu.discrete and gpu.vram is None for gpu in gpus):
        return Host(cpu, ram, tuple(gpus), "C", "the VRAM could not be read")
    return Host(cpu, ram, tuple(gpus), "C", "no discrete GPU with at least 8 GB of VRAM")


def host_lines(host: Host) -> list[str]:
    """`voice-os check`'s lines for the host: CPU, RAM, the graphics, the discrete GPUs with their VRAM, the tier."""
    lines = [f"CPU: {host.cpu or 'unreadable'}",
             f"RAM: {host.ram / 1024**3:.1f} GiB" if host.ram is not None else "RAM: unreadable"]
    integrated = [gpu for gpu in host.gpus if not gpu.discrete]
    discrete = [gpu for gpu in host.gpus if gpu.discrete]
    lines += [f"GPU: {gpu.name} (integrated)" for gpu in integrated]
    if not host.gpus:
        lines.append("GPU: none listed")
    for gpu in discrete:
        size = f"VRAM {gpu.vram / 1024**3:.1f} GiB" if gpu.vram is not None else "VRAM unreadable"
        lines.append(f"Discrete GPU: {gpu.name}, {size}")
    if not discrete:
        lines.append("Discrete GPU: none")
    lines.append(f"Tier: {host.tier or 'none'} ({host.reason})")
    return lines


def desktop_session_line(environ: Mapping[str, str]) -> str:
    """The desktop session type (XDG_SESSION_TYPE), with a warning on Wayland: xdotool, wmctrl and xprop, which
    Voice OS acts and reads through, need X11 (next-steps I-5)."""
    kind = environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if kind == "x11":
        return "Desktop session: X11"
    if kind == "wayland":
        return ("Desktop session: Wayland. Voice OS needs an X11 session: xdotool, wmctrl and xprop do not work on "
                "Wayland.")
    if not kind:
        return "Desktop session: unknown (XDG_SESSION_TYPE is not set). Voice OS needs an X11 session."
    return f"Desktop session: {kind}. Voice OS needs an X11 session."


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
