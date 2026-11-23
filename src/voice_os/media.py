"""Media playback and output volume.

Playback uses MPRIS, the D-Bus interface Firefox publishes while a page plays
media (MPRIS D-Bus Interface Specification 2.2,
https://specifications.freedesktop.org/mpris-spec/2.2/). It needs no window
focus and no screen reading. Volume uses PipeWire's ``wpctl`` on the default
output. Both run local programs without a shell; nothing here uses the network.
"""

from __future__ import annotations

import re
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from voice_os.controls import MAX_VOLUME
from voice_os.authgate import require

Runner = Callable[[list[str]], "str | None"]

_BUS = ["gdbus", "call", "--session"]
_PATH = "/org/mpris/MediaPlayer2"
_PLAYER = "org.mpris.MediaPlayer2.Player"
_SINK = "@DEFAULT_AUDIO_SINK@"
_TITLE = re.compile(r"'xesam:title':\s*<(?P<quote>['\"])(?P<text>(?:\\.|(?!(?P=quote)).)*)(?P=quote)>")
NOT_PLAYING = "Nothing is playing in the browser."
# Players are listed but none answers: snap Firefox's AppArmor profile refuses MPRIS calls from processes
# labelled "vscode", i.e. a Voice OS started inside VS Code (found live 2026-11-01).
BLOCKED = ("I cannot read the browser's player from here: a security rule blocks it when Voice OS was started "
           "inside VS Code. Start Voice OS from the applications menu for playback control.")


def run_tool(argv: list[str]) -> str | None:
    """Standard output of one local program, or None when it failed."""
    require("spawn", "media.run_tool")
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout


# The reads: the bus's list of names, a player's property, the output's volume. Each is one fixed program call that
# changes nothing (RFC-01 §4.6: a read is tier 0 and the effect guard does not govern it), so "what is playing", the
# volume asked, the actor's "is a video playing" and a capability's check after its grant's block read the same with
# the guard enforced (the GATE-3 review's finding 4). Anything else goes through ``run_tool``, the guarded primitive.
_READ_METHODS = frozenset({"org.freedesktop.DBus.ListNames", "org.freedesktop.DBus.Properties.Get"})


def is_read(argv: list[str]) -> bool:
    """True for a read only: ``gdbus call --session … --method`` ListNames or Properties.Get (one method, nothing
    after its arguments), or ``wpctl get-volume`` of the default output."""
    if argv == ["wpctl", "get-volume", _SINK]:
        return True
    if argv[: len(_BUS)] != _BUS or argv.count("--method") != 1 or "--" in argv:
        return False
    method = argv[argv.index("--method") + 1] if argv.index("--method") + 1 < len(argv) else ""
    return method in _READ_METHODS


def read_tool(argv: list[str]) -> str | None:
    """Standard output of one read (``is_read``), or None when it failed; anything that is not a read is handed to
    ``run_tool``, which the effect guard governs."""
    if not is_read(argv):
        return run_tool(argv)
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def metadata_title(text: str) -> str:
    """The ``xesam:title`` string from gdbus's printed Metadata dictionary."""
    found = _TITLE.search(text)
    if found is None:
        return ""
    return re.sub(r"\\(.)", r"\1", found.group("text")).strip()


@dataclass(frozen=True)
class Player:
    name: str
    status: str
    title: str


class Media:
    """MPRIS players on the session bus."""

    def __init__(self, run: Runner = run_tool, sleep: Callable[[float], None] = time.sleep,
                 read: Runner | None = None) -> None:
        self._run = run
        self._sleep = sleep
        # Its reads (read_tool) with the real programs; a given runner (a test's) answers both.
        self._read = read if read is not None else read_tool if run is run_tool else run

    def players(self) -> list[str]:
        out = self._read(
            [
                *_BUS,
                "--dest",
                "org.freedesktop.DBus",
                "--object-path",
                "/org/freedesktop/DBus",
                "--method",
                "org.freedesktop.DBus.ListNames",
            ]
        )
        return sorted(set(re.findall(r"'(org\.mpris\.MediaPlayer2\.[A-Za-z0-9_.\-]+)'", out or "")))

    def _get(self, name: str, prop: str) -> str:
        out = self._read(
            [
                *_BUS,
                "--dest",
                name,
                "--object-path",
                _PATH,
                "--method",
                "org.freedesktop.DBus.Properties.Get",
                _PLAYER,
                prop,
            ]
        )
        return out or ""

    def status(self, name: str) -> str:
        found = re.search(r"'(Playing|Paused|Stopped)'", self._get(name, "PlaybackStatus"))
        return found.group(1) if found else ""

    def title(self, name: str) -> str:
        return metadata_title(self._get(name, "Metadata"))

    def position(self, name: str) -> int | None:
        """Microseconds from the start, or None when the player does not say."""
        found = re.search(r"<(?:int64\s+|@x\s+)?(-?\d+)>", self._get(name, "Position"))
        return int(found.group(1)) if found else None

    def can(self, name: str, prop: str) -> bool:
        return "<true>" in self._get(name, prop)

    def call(self, name: str, method: str, *args: str) -> bool:
        argv = [*_BUS, "--dest", name, "--object-path", _PATH, "--method", f"{_PLAYER}.{method}"]
        if args:
            argv += ["--", *args]
        return self._run(argv) is not None

    def blocked(self) -> bool:
        """True when players exist but none of them answers (the calls are refused, not merely idle)."""
        names = self.players()
        return bool(names) and all(not self._get(name, "PlaybackStatus") for name in names)

    def current(self) -> Player | None:
        """The player to control: a playing one first, then a paused one. Firefox wins ties."""
        found = []
        for name in self.players():
            status = self.status(name)
            if status:
                found.append(Player(name, status, self.title(name)))
        if not found:
            return None
        rank = {"Playing": 0, "Paused": 1, "Stopped": 2}
        found.sort(key=lambda item: (rank.get(item.status, 3), 0 if ".firefox" in item.name else 1, item.name))
        return found[0]

    def wait_status(self, name: str, wanted: set[str], tries: int = 10) -> str:
        status = self.status(name)
        for _ in range(tries):
            if status in wanted:
                return status
            self._sleep(0.15)
            status = self.status(name)
        return status

    def wait_title(self, name: str, before: str, tries: int = 20) -> str:
        title = self.title(name)
        for _ in range(tries):
            if title and title != before:
                return title
            self._sleep(0.15)
            title = self.title(name)
        return title


@dataclass(frozen=True)
class Level:
    percent: int
    muted: bool


class Volume:
    """The default PipeWire output, through wpctl."""

    def __init__(self, run: Runner = run_tool, read: Runner | None = None) -> None:
        self._run = run
        # Its read (read_tool) with the real program; a given runner (a test's) answers both.
        self._read = read if read is not None else read_tool if run is run_tool else run

    def read(self) -> Level | None:
        out = self._read(["wpctl", "get-volume", _SINK])
        found = re.search(r"Volume:\s*([0-9]+(?:\.[0-9]+)?)(\s*\[MUTED\])?", out or "")
        if found is None:
            return None
        return Level(round(float(found.group(1)) * 100), bool(found.group(2)))

    def set_percent(self, percent: int) -> bool:
        return self._run(["wpctl", "set-volume", _SINK, f"{percent / 100:.2f}"]) is not None

    def set_muted(self, muted: bool) -> bool:
        return self._run(["wpctl", "set-mute", _SINK, "1" if muted else "0"]) is not None


def spoken_title(title: str, limit: int = 70) -> str:
    """A title short enough to say. Empty becomes "the video"."""
    clean = " ".join(title.split())
    if not clean:
        return "the video"
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(" -,:;|")


def duration_words(seconds: int) -> str:
    minutes, rest = divmod(abs(seconds), 60)
    parts = []
    if minutes:
        parts.append(f"{minutes} minute" + ("" if minutes == 1 else "s"))
    if rest:
        parts.append(f"{rest} second" + ("" if rest == 1 else "s"))
    return " and ".join(parts) or "0 seconds"


def run_media_control(arguments: dict[str, str], ctx: Any) -> str:
    media: Media | None = ctx.media
    if media is None:
        return "Media control is not connected."
    player = media.current()
    if player is None:
        return BLOCKED if media.blocked() else NOT_PLAYING
    action = arguments["action"]
    label = spoken_title(player.title)
    if action == "pause":
        if player.status != "Playing":
            return f"Already paused: {label}."
        media.call(player.name, "Pause")
        if media.wait_status(player.name, {"Paused", "Stopped"}) in {"Paused", "Stopped"}:
            return f"Paused {label}."
        return f"{label} did not pause."
    if action == "play":
        if player.status == "Playing":
            return f"Already playing: {label}."
        media.call(player.name, "Play")
        if media.wait_status(player.name, {"Playing"}) == "Playing":
            return f"Playing {label}."
        return f"{label} did not start."
    method, ability = ("Next", "CanGoNext") if action == "next" else ("Previous", "CanGoPrevious")
    if not media.can(player.name, ability):
        return f"This page has no {'next' if action == 'next' else 'previous'} video."
    media.call(player.name, method)
    title = media.wait_title(player.name, player.title)
    if title and title != player.title:
        return f"Playing {spoken_title(title)}."
    return f"The {'next' if action == 'next' else 'previous'} video did not start."


def verify_media_control(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    media: Media | None = ctx.media
    if media is None:
        return False, "not connected"
    player = media.current()
    if player is None:
        return False, "no player"
    evidence = f"{player.status}: {player.title or player.name}"
    action = arguments["action"]
    if action == "pause":
        done = said.startswith(("Paused ", "Already paused"))
        return done and player.status in {"Paused", "Stopped"}, evidence
    if action == "play":
        done = said.startswith(("Playing ", "Already playing"))
        return done and player.status == "Playing", evidence
    done = said.startswith("Playing ") and spoken_title(player.title) in said
    return done, evidence


def run_media_seek(arguments: dict[str, str], ctx: Any) -> str:
    media: Media | None = ctx.media
    if media is None:
        return "Media control is not connected."
    player = media.current()
    if player is None:
        return BLOCKED if media.blocked() else NOT_PLAYING
    seconds = int(arguments["seconds"])
    if not media.can(player.name, "CanSeek"):
        return "This player cannot skip from here."
    before = media.position(player.name)
    media.call(player.name, "Seek", f"int64 {seconds * 1_000_000}")
    media._sleep(0.3)
    after = media.position(player.name)
    words = duration_words(seconds)
    way = "ahead" if seconds > 0 else "back"
    if before is None or after is None:
        return f"I sent skip {way} {words}. The player did not report its position."
    moved = (after - before) / 1_000_000
    at_start = seconds < 0 and after <= 2_000_000
    if abs(moved - seconds) <= 3 or at_start:
        ctx.notes["seek"] = (player.name, after, time.monotonic(), player.status == "Playing")
        return f"Skipped {way} {words}."
    return f"The video did not skip. It is at {duration_words(after // 1_000_000)}."


def verify_media_seek(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    media: Media | None = ctx.media
    mark = ctx.notes.get("seek")
    if media is None or not said.startswith("Skipped ") or mark is None:
        return False, said
    name, landed, when, playing = mark
    now = media.position(name)
    if now is None:
        return False, "position unknown"
    drift = (time.monotonic() - when) * 1_000_000 if playing else 0
    expected = landed + drift
    return abs(now - expected) <= 3_000_000, f"position {now // 1_000_000}s"


def run_media_status(_arguments: dict[str, str], ctx: Any) -> str:
    media: Media | None = ctx.media
    if media is None:
        return "Media control is not connected."
    player = media.current()
    if player is None:
        return BLOCKED if media.blocked() else NOT_PLAYING
    if player.status == "Playing":
        return f"Playing {spoken_title(player.title)}."
    return f"{player.status}: {spoken_title(player.title)}."


def verify_media_status(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    media: Media | None = ctx.media
    if media is None:
        return False, "not connected"
    player = media.current()
    if player is None:
        return said == NOT_PLAYING, "no player"
    return spoken_title(player.title) in said, f"{player.status}: {player.title}"


def run_set_volume(arguments: dict[str, str], ctx: Any) -> str:
    volume: Volume | None = ctx.volume
    if volume is None:
        return "Volume control is not connected."
    level = volume.read()
    if level is None:
        return "I cannot read the volume."
    change = arguments["change"]
    if change == "mute":
        if level.muted:
            return "The sound is already muted."
        volume.set_muted(True)
        return "Muted." if _read_muted(volume) is True else "The sound did not mute."
    if change == "unmute":
        volume.set_muted(False)
        after = volume.read()
        if after is None or after.muted:
            return "The sound is still muted."
        return f"Sound is on. Volume is {after.percent} percent."
    ceiling = max(MAX_VOLUME, level.percent)
    if change == "up":
        if level.percent >= ceiling:
            return f"The volume is already {level.percent} percent, the most I set."
        target = min(ceiling, level.percent + 10)
    elif change == "down":
        target = max(0, level.percent - 10)
    else:
        target = int(change)
    volume.set_percent(target)
    # Turning the sound up while it is muted means the person wants to hear it.
    if level.muted and target > 0 and change != "down":
        volume.set_muted(False)
    ctx.notes["volume"] = target
    after = volume.read()
    if after is None or abs(after.percent - target) > 1:
        return "The volume did not change."
    line = f"Volume is {after.percent} percent."
    return line + " The sound is muted." if after.muted else line


def _read_muted(volume: Volume) -> bool | None:
    level = volume.read()
    return None if level is None else level.muted


def verify_set_volume(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    volume: Volume | None = ctx.volume
    if volume is None:
        return False, "not connected"
    level = volume.read()
    if level is None:
        return False, "volume unreadable"
    evidence = f"{level.percent}%{' muted' if level.muted else ''}"
    change = arguments["change"]
    if change == "mute":
        return level.muted and said in {"Muted.", "The sound is already muted."}, evidence
    if change == "unmute":
        return (not level.muted) and said.startswith("Sound is on."), evidence
    if said.startswith("The volume is already"):
        return True, evidence
    target = ctx.notes.get("volume")
    return said.startswith("Volume is ") and isinstance(target, int) and abs(level.percent - target) <= 1, evidence


def run_volume_status(_arguments: dict[str, str], ctx: Any) -> str:
    volume: Volume | None = ctx.volume
    if volume is None:
        return "Volume control is not connected."
    level = volume.read()
    if level is None:
        return "I cannot read the volume."
    line = f"The volume is {level.percent} percent."
    return line + " The sound is muted." if level.muted else line


def verify_volume_status(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    volume: Volume | None = ctx.volume
    level = None if volume is None else volume.read()
    if level is None:
        return False, "volume unreadable"
    return f"{level.percent} percent" in said, f"{level.percent}%{' muted' if level.muted else ''}"
