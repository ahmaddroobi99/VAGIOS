"""How a command's output is said: the scrubbed lines of one finished command, shaped for listening.

voice_os.clispeak runs a command line made from plain words; this module turns its output into the answer. The
last lines of a command (what voice_os.commands says for "run command ...") are the wrong answer for most of
these: ``ps --sort=-%cpu`` puts the busiest program first, ``git log`` the newest commit, and ``ip`` the loopback
before the real interface. So each reading is a pure function of the output lines (already scrubbed: a
secret-looking line is "[withheld]"), the approved project the command ran in ("" when it ran for this computer
alone) and the command's words, and keeps what a listener needs: the newest commits, the interface that has an
address, the ports open beyond this computer, the fullest disk, the busiest programs, the graphics controller
among the PCI devices. Long lists are cut at MAX_SAID items and the rest counted; the full output stays in the
command's log.

Each reading expects the exact line voice_os.clispeak makes (its capability accepts no other), and the shapes
are this laptop's own output on 2026-11-01 (Xubuntu: GNU coreutils and grep, util-linux, iproute2, procps,
NetworkManager, xrandr), recorded with made-up names and addresses in tests/test_clispeak.py.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

# Items of a list said aloud; the rest are counted.
MAX_SAID = 10
MAX_LINE_SAID = 160


def _in(where: str) -> str:
    return f" in {where}" if where else ""


def _listed(items: list[str], separator: str = ", ") -> str:
    shown = separator.join(items[:MAX_SAID])
    return f"{shown}{separator}and {len(items) - MAX_SAID} more" if len(items) > MAX_SAID else shown


def _count_of(count: int, word: str, plural: str = "") -> str:
    return f"{count} {word}" if count == 1 else f"{count} {plural or word + 's'}"


def _ended(text: str) -> str:
    """One full stop at the end, also after quoted output that ends in its own."""
    return text if text.endswith((".", "!", "?")) else f"{text}."


_UNITS = {"K": "kilobytes", "M": "megabytes", "G": "gigabytes", "T": "terabytes"}


def size_words(text: str) -> str:
    """A size as df and lsblk print it, in words: "8.2G" is "8.2 gigabytes", "1G" is "1 gigabyte"."""
    found = re.fullmatch(r"(\d+(?:[.,]\d+)?)([KMGT])?", text.strip())
    if found is None:
        return text
    number, unit = found.groups()
    word = _UNITS[unit] if unit else "bytes"
    return f"{number} {word[:-1] if number == '1' else word}"


def _link(device: str) -> str:
    if device.startswith("wl"):
        return f"Wi-Fi ({device})"
    if device.startswith(("en", "eth")):
        return f"Ethernet ({device})"
    return device


# The project: git, files and lines.


def _say_commits(lines: list[str], where: str, _argv: tuple[str, ...]) -> str:
    # git log --oneline: "<short hash> <subject>", newest first.
    subjects = [re.sub(r"^[0-9a-f]{7,40}\s+", "", line.strip()) for line in lines]
    if not subjects:
        return f"There are no commits{_in(where)} yet."
    if len(subjects) == 1:
        return _ended(f"The last commit{_in(where)}: {subjects[0]}")
    return _ended(f"The last {len(subjects)} commits{_in(where)}, newest first: {_listed(subjects, '; ')}")


def _say_branches(lines: list[str], where: str, argv: tuple[str, ...]) -> str:
    if "--show-current" in argv:
        if not lines:
            return f"No branch is checked out{_in(where)}: it is on a detached commit."
        return f"You are on branch {lines[0].strip()}{_in(where)}."
    local: list[str] = []
    remote: list[str] = []
    for line in lines:
        # "* main" is the current branch, "+ pack/cli" is checked out in another worktree.
        name = line[2:].strip()
        if not name or " -> " in name:
            continue
        if name.startswith("remotes/"):
            remote.append(name.removeprefix("remotes/"))
        else:
            local.append(f"{name} (current)" if line.startswith("*") else name)
    said = f"{_count_of(len(local), 'branch', 'branches')}{_in(where)}: {_listed(local)}."
    if remote:
        said += f" {_count_of(len(remote), 'remote branch', 'remote branches')}: {_listed(remote)}."
    return said


_PERMISSIONS = re.compile(r"^[dlcbps-][rwxsStT-]{9}[.+@]?$")


def _say_listing(lines: list[str], where: str, _argv: tuple[str, ...]) -> str:
    # ls -la: "total N", then "<mode> <links> <owner> <group> <size> <month> <day> <time> <name>".
    folders: list[str] = []
    files: list[str] = []
    hidden = withheld = 0
    for line in lines:
        parts = line.split(None, 8)
        if line == "[withheld]":
            withheld += 1
        elif len(parts) == 9 and _PERMISSIONS.match(parts[0]):
            name = parts[8].split(" -> ")[0]
            if name in {".", ".."}:
                continue
            if name.startswith("."):
                hidden += 1
            else:
                (folders if parts[0].startswith("d") else files).append(name)
    if not folders and not files and not hidden and not withheld:
        return f"The folder{_in(where)} is empty."
    extra = ([f"{hidden} hidden"] if hidden else []) + ([f"{withheld} withheld"] if withheld else [])
    said = (f"{'In ' + where if where else 'Here'}: {_count_of(len(folders), 'folder')} and "
            f"{_count_of(len(files), 'file')}{', and ' + ' and '.join(extra) if extra else ''}.")
    if folders:
        said += f" Folders: {_listed(folders)}."
    if files:
        said += f" Files: {_listed(files)}."
    return said


def _say_named(lines: list[str], where: str, argv: tuple[str, ...]) -> str:
    spoken = " ".join(part for part in argv[argv.index("-iname") + 1].split("*") if part)
    names = ["a withheld name" if line == "[withheld]" else line.strip().removeprefix("./") for line in lines]
    if not names:
        return f"No file{_in(where)} has {spoken} in its name."
    verb = "has" if len(names) == 1 else "have"
    return f"{_count_of(len(names), 'file')}{_in(where)} {verb} {spoken} in the name: {_listed(names)}."


def _say_mentions(lines: list[str], where: str, argv: tuple[str, ...]) -> str:
    # grep -rn: "<path>:<line number>:<text>". Only the places are said, never the text.
    spoken = argv[-1].replace(".?", " ")
    places: list[str] = []
    files: set[str] = set()
    for line in lines:
        found = re.match(r"^(?P<path>[^:]+):(?P<number>\d+):", line)
        if found is not None:
            files.add(found.group("path"))
            places.append(f"{found.group('path')} line {found.group('number')}")
        elif line == "[withheld]":
            places.append("a withheld line")
    if not places:
        return f"No line{_in(where)} mentions {spoken}."
    verb = "mentions" if len(places) == 1 else "mention"
    return (f"{_count_of(len(places), 'line')}{_in(where)} {verb} {spoken}, in {_count_of(len(files), 'file')}: "
            f"{_listed(places)}.")


def _say_line_count(lines: list[str], _where: str, argv: tuple[str, ...]) -> str:
    found = re.match(r"^\s*(\d+)\s+(.+)$", lines[0]) if lines else None
    if found is None:
        return f"I could not read the line count of {argv[-1]}."
    return f"{found.group(2)} has {_count_of(int(found.group(1)), 'line')}."


def _say_head(lines: list[str], _where: str, argv: tuple[str, ...]) -> str:
    # head -n <count> <file>; blank lines are not said.
    if not lines:
        return f"{argv[-1]} is empty."
    shown = " / ".join(line.strip()[:MAX_LINE_SAID] for line in lines)
    return _ended(f"The first {_count_of(int(argv[2]), 'line')} of {argv[-1]}: {shown}")


# This computer.


def _say_first(template: str) -> Callable[[list[str], str, tuple[str, ...]], str]:
    """A reading that puts the first output line into ``template`` ({text}; {where} is " in <project>" or "")."""

    def say(lines: list[str], where: str, _argv: tuple[str, ...]) -> str:
        text = lines[0].strip().rstrip(".") if lines else "unknown"
        return template.format(text=text, where=_in(where))

    return say


def _say_cores(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    count = lines[0].strip() if lines else "?"
    return "1 logical processor is available." if count == "1" else f"{count} logical processors are available."


def _say_cpu(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    fields = {key.strip(): value.strip() for key, _, value in (line.partition(":") for line in lines)}
    model = " ".join(re.sub(r"\((?:R|TM)\)", "", fields.get("Model name", "")).replace(" @ ", " at ").split())
    if not model:
        return "I could not read the processor details."
    threads, cores = fields.get("CPU(s)", ""), fields.get("Core(s) per socket", "")
    sockets = fields.get("Socket(s)", "1")
    counts = [_count_of(int(cores) * int(sockets), "core")] if cores.isdigit() and sockets.isdigit() else []
    counts += [_count_of(int(threads), "thread")] if threads.isdigit() else []
    said = f"{model}, {' and '.join(counts)}" if counts else model
    top = fields.get("CPU max MHz", "")
    if re.fullmatch(r"\d+(?:\.\d+)?", top):
        said += f", up to {float(top) / 1000:.1f} gigahertz"
    return f"{said}."


def _say_disks(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    # lsblk -d -e7: NAME MAJ:MIN RM SIZE RO TYPE MOUNTPOINTS, the whole disks only, no loop devices.
    disks: list[str] = []
    for line in lines:
        fields = line.split()
        if len(fields) < 6 or fields[0] == "NAME":
            continue
        mount = " ".join(fields[6:])
        place = ", used as swap" if mount == "[SWAP]" else f", mounted at {mount}" if mount else ""
        disks.append(f"{fields[0]}, {size_words(fields[3])}{place}")
    if not disks:
        return "I could not read the disks."
    return f"{_count_of(len(disks), 'disk')}: {_listed(disks, '; ')}."


def _say_disk_use(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    # df -h: Filesystem Size Used Avail Use% Mounted on.
    disks: list[tuple[int, str, str]] = []
    for line in lines:
        parts = line.split()
        if len(parts) < 6 or not re.fullmatch(r"\d+%", parts[4]):
            continue
        target = " ".join(parts[5:])
        disks.append((int(parts[4][:-1]), target,
                      f"{target} is {parts[4]} full, {size_words(parts[3])} free of {size_words(parts[1])}"))
    if not disks:
        return "I could not read the disk use."
    fullest = max(disks)
    return f"Disk use: {_listed([text for _, _, text in disks], '; ')}. The fullest is {fullest[1]} at {fullest[0]}%."


def _say_addresses(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    # ip -brief address: "<interface> <state> <address>/<prefix> ...", IPv6 addresses hold ":".
    found: list[tuple[str, str]] = []
    for line in lines:
        fields = line.split()
        if len(fields) >= 2 and fields[0] != "lo":
            found.extend((field.split("/")[0], _link(fields[0])) for field in fields[2:]
                         if ":" not in field and "." in field)
    if not found:
        return "No network interface has an IPv4 address, so this computer looks offline."
    if len(found) == 1:
        return f"Your local IP address is {found[0][0]}, on {found[0][1]}."
    return f"Your local IP addresses: {_listed([f'{address} on {link}' for address, link in found], '; ')}."


def _say_gateway(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    for line in lines:
        found = re.match(r"^default via (\S+) dev (\S+)", line)
        if found:
            return f"Your default gateway is {found.group(1)}, through {_link(found.group(2))}."
    return "There is no default route, so this computer has no way to the internet."


def _say_ports(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    # ss -tuln: Netid State Recv-Q Send-Q Local-Address:Port Peer-Address:Port.
    seen: dict[str, dict[int, bool]] = {"tcp": {}, "udp": {}}
    for line in lines:
        fields = line.split()
        if len(fields) < 5 or fields[0] not in seen:
            continue
        address, _, port = fields[4].rpartition(":")
        if port.isdigit():
            # Open to the network when any of its listening addresses is not this computer's own.
            local = address.startswith("127.") or address == "[::1]" or address.endswith("%lo")
            seen[fields[0]][int(port)] = seen[fields[0]].get(int(port), False) or not local
    said: list[str] = []
    for protocol, ports in seen.items():
        if ports:
            numbers = [str(port) for port in sorted(ports)]
            reachable = [str(port) for port in sorted(ports) if ports[port]]
            tail = f"; open to the network: {_listed(reachable)}" if reachable else ", for this computer only"
            said.append(f"{protocol.upper()} ports listening: {_listed(numbers)}{tail}.")
    return " ".join(said) or "No ports are listening."


def _say_processes(lines: list[str], _where: str, argv: tuple[str, ...]) -> str:
    # ps -eo pid,comm,%cpu,%mem: the program name may hold spaces ("Isolated Web Co"); ps itself is left out
    # (live it showed 100% CPU, its own few milliseconds averaged).
    by_memory = "--sort=-%mem" in argv
    rows = [f"{' '.join(fields[1:-2])} {fields[-1] if by_memory else fields[-2]}%"
            for fields in (line.split() for line in lines)
            if len(fields) >= 4 and fields[0].isdigit() and fields[1:-2] != ["ps"]]
    if not rows:
        return "I could not read the process list."
    if by_memory:
        return f"{len(rows)} processes. Using the most memory: {_listed(rows[:5])}."
    return f"{len(rows)} processes. Using the most CPU, averaged since each started: {_listed(rows[:5])}."


def _say_usb(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    devices: list[str] = []
    for line in lines:
        found = re.match(r"^Bus \d+ Device \d+: ID ([0-9a-f]{4}:[0-9a-f]{4})\s*(.*)$", line)
        if found is not None and not found.group(2).endswith("root hub"):
            devices.append(found.group(2).strip() or f"an unnamed device {found.group(1)}")
    if not devices:
        return "No USB devices are connected, apart from the built-in hubs."
    return f"{_count_of(len(devices), 'USB device')}: {_listed(devices, '; ')}."


_GRAPHICS = frozenset({"VGA compatible controller", "3D controller", "Display controller"})


def _say_pci(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    # lspci: "<slot> <class>: <device>".
    rows = [line.split(" ", 1)[1].partition(": ") for line in lines if " " in line and ": " in line]
    if not rows:
        return "I could not read the PCI devices."
    graphics = [name for kind, _, name in rows if kind in _GRAPHICS]
    if not graphics:
        return f"{_count_of(len(rows), 'PCI device')}, none of them a graphics controller."
    return f"Graphics: {_listed(graphics, '; ')}. {_count_of(len(rows), 'PCI device')} in all."


def _say_displays(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    # xrandr --current: "<output> connected [primary] <w>x<h>+<x>+<y> ...", then its modes, the one in use starred.
    shown: list[list[str]] = []
    for line in lines:
        fields = line.split()
        if len(fields) >= 2 and fields[1] == "connected":
            size = next((field.split("+")[0] for field in fields if re.fullmatch(r"\d+x\d+\+\d+\+\d+", field)), "")
            label = f"{fields[0]}, {size.replace('x', ' by ')}" if size else f"{fields[0]}, connected but off"
            shown.append([label, ", primary" if "primary" in fields else ""])
        elif shown and line.startswith(" ") and "*" in line:
            rate = re.match(r"\d+(?:\.\d+)?", next(field for field in fields if "*" in field))
            if rate:
                shown[-1][0] += f" at {round(float(rate.group()))} hertz"
    if not shown:
        return "No display is connected."
    items = [label + mark for label, mark in shown]
    return f"One display: {items[0]}." if len(items) == 1 else f"{len(items)} displays: {_listed(items, '; ')}."


def _say_network(lines: list[str], _where: str, _argv: tuple[str, ...]) -> str:
    # nmcli device status pads its columns, and a connection name may hold spaces: rows are cut where the
    # header's columns start.
    if not lines:
        return "I could not read the network devices."
    starts = [found.start() for found in re.finditer(r"\S+", lines[0])]
    kinds = {"wifi": "Wi-Fi", "ethernet": "Ethernet"}
    connected: list[str] = []
    others: list[str] = []
    for line in lines[1:]:
        row = [line[start:end].strip() for start, end in zip(starts, [*starts[1:], len(line) + 1], strict=True)]
        if len(row) < 4 or row[1] in {"loopback", "wifi-p2p"}:
            continue
        device, kind, state, connection = row[:4]
        if state == "connected":
            connected.append(f"{kinds.get(kind, kind)} {device} is connected to {connection}")
        else:
            others.append(f"{device} is {state}")
    if connected:
        return f"{'; '.join(connected)}."
    return f"No network device is connected: {_listed(others, '; ')}." if others else "No network device is connected."


def _say_which(lines: list[str], _where: str, argv: tuple[str, ...]) -> str:
    if not lines:
        return f"{argv[-1]} is not installed, or not on the program path."
    return f"{argv[-1]} is at {lines[0].strip()}."


@dataclass(frozen=True)
class Reading:
    """How one command's output is said. ``codes``: the exit codes that are answers (grep's 1 is "no line").
    ``file``: the last word is a project file named in words, found by name before the command runs."""

    say: Callable[[list[str], str, tuple[str, ...]], str]
    codes: frozenset[int] = frozenset({0})
    file: bool = False


_OR_NONE = frozenset({0, 1})
READINGS: dict[tuple[str, ...], Reading] = {
    ("git", "log"): Reading(_say_commits),
    ("git", "branch"): Reading(_say_branches),
    ("ls",): Reading(_say_listing),
    # find also ends with 1 when it could not read a folder; what it could read is still the answer.
    ("find",): Reading(_say_named, _OR_NONE),
    ("grep",): Reading(_say_mentions, _OR_NONE),
    ("wc",): Reading(_say_line_count, file=True),
    ("head",): Reading(_say_head, file=True),
    ("df",): Reading(_say_disk_use),
    ("uname",): Reading(_say_first("You are running kernel {text}.")),
    ("uptime",): Reading(_say_first("The computer has been {text}.")),
    ("hostname",): Reading(_say_first("This computer is called {text}.")),
    ("whoami",): Reading(_say_first("You are logged in as {text}.")),
    ("nproc",): Reading(_say_cores),
    ("lscpu",): Reading(_say_cpu),
    ("lsblk",): Reading(_say_disks),
    ("ip", "-brief", "address"): Reading(_say_addresses),
    ("ip", "route"): Reading(_say_gateway),
    ("ss",): Reading(_say_ports),
    ("ps", "-eo", "pid,comm,%cpu,%mem"): Reading(_say_processes),
    ("lsusb",): Reading(_say_usb),
    ("lspci",): Reading(_say_pci),
    ("xrandr", "--current"): Reading(_say_displays),
    ("nmcli", "device", "status"): Reading(_say_network),
    ("python3", "--version"): Reading(_say_first("{text}{where}.")),
    ("node", "--version"): Reading(_say_first("Node {text}.")),
    ("git", "--version"): Reading(_say_first("{text}.")),
    ("which",): Reading(_say_which, _OR_NONE),
}


def reading(prefix: tuple[str, ...]) -> Reading | None:
    """How the output of a command with this rule prefix is said; None for a command that has no reading."""
    return READINGS.get(prefix)
