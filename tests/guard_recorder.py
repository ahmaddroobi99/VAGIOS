"""GATE-3's measurement (RFC-01 A8; Ahmad's observe-stage requirements of 2026-11-18): two recorders, in the test session
only, on when VOICE_OS_GUARD_RECORD names a JSON file to write at the session's end (tests/conftest.py).

1. **The guard's witness** (``voice_os.authgate.witness``): every call of a guarded primitive, granted or not, with its
   ``where``, ``kind`` and decision, the test that made it, and where it came from: ``entry``, the outermost voice_os
   function under the test's own frame (what the test called), and ``caller``, the nearest voice_os function that is
   not the primitive itself.
2. **A second, independent recorder below the primitives** (``sys.addaudithook``): every process started, signal sent,
   file written, renamed or removed, socket connected, URL requested and foreign (ctypes) function called, with the
   nearest voice_os frame, whether a live grant was held (``authgate.current``), whether a guarded primitive or an
   exempt internal entry is on the stack, and whether a written path lies in the run's temporary folder. An effect
   with no grant, outside a guarded primitive and outside an exempt internal entry, is a missed sink (classified in
   docs/aios/EFFECT_COVERAGE.md).

Only names, kinds, counts and test ids are kept, never an argument's value: no typed text, file contents, prompt text or
path (a path is reduced to "temp", "home", "state" or "other"). The hook holds no reference to any frame or object
after it returns. An audit hook cannot be removed: when recording is off it returns at its first test.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
import threading
from collections import Counter
from pathlib import Path
from typing import Any

from voice_os import authgate

_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
# Audit events (Python's audit events table) and the effect kind each is.
EVENTS = {
    "subprocess.Popen": "spawn", "os.system": "spawn", "os.exec": "spawn", "os.posix_spawn": "spawn",
    "os.spawn": "spawn", "os.fork": "spawn", "os.forkpty": "spawn", "pty.spawn": "spawn",
    "os.kill": "signal", "os.killpg": "signal",
    "open": "file_write", "os.rename": "file_write", "os.remove": "file_write", "os.rmdir": "file_write",
    "os.mkdir": "file_write", "os.chmod": "file_write", "os.chown": "file_write", "os.symlink": "file_write",
    "os.link": "file_write", "os.truncate": "file_write", "os.utime": "file_write", "shutil.copyfile": "file_write",
    "shutil.copymode": "file_write", "shutil.copystat": "file_write", "shutil.copytree": "file_write",
    "shutil.move": "file_write", "shutil.rmtree": "file_write", "shutil.unpack_archive": "file_write",
    "socket.connect": "network", "socket.sendto": "network", "socket.bind": "network",
    "urllib.Request": "network", "http.client.connect": "network",
    "ctypes.call_function": "ctypes",
}
_SRC = str(Path(authgate.__file__).resolve().parent) + os.sep
_TESTS = str(Path(__file__).resolve().parent) + os.sep


def _codes(names: object) -> set[object]:
    """The code objects of the functions named "module.Class.function" (a voice_os module path joined by dots)."""
    found: set[object] = set()
    for where in names:  # type: ignore[attr-defined]
        parts = str(where).split(".")
        for split in range(len(parts) - 1, 0, -1):
            try:
                value: Any = importlib.import_module("voice_os." + ".".join(parts[:split]))
            except ImportError:
                continue
            try:
                for name in parts[split:]:
                    value = getattr(value, name)
            except AttributeError:
                break
            code = getattr(getattr(value, "__func__", value), "__code__", None)
            if code is not None:
                found.add(code)
            break
    return found


class Recorder:
    def __init__(self, temp: str) -> None:
        self.temp = temp
        self.home = os.path.expanduser("~")
        self.test = ""
        self.on = False
        self.guarded: Counter[tuple[str, ...]] = Counter()
        self.hooked: Counter[tuple[str, ...]] = Counter()
        self.first: dict[tuple[str, ...], str] = {}
        self.tests_per: dict[tuple[str, ...], set[str]] = {}
        self._local = threading.local()
        self.primitives = _codes(authgate.PRIMITIVES)
        self.internal = _codes(authgate.INTERNAL)
        # An entry that names a whole module (Voice OS's own voice, microphone, screen capture).
        self.internal_modules = {"voice_os." + where for where in authgate.INTERNAL if "." not in where}

    # -- the guard's witness

    def witnessed(self, record: dict[str, str]) -> None:
        if not self.on:
            return
        entry, caller = self._origin(sys._getframe(2))
        key = (record["where"], record["kind"], record["decision"], record["owner"], record["capability"], entry,
               caller)
        self._count(self.guarded, key)

    def _origin(self, frame: Any) -> tuple[str, str]:
        """(entry, caller): the outermost voice_os function under the test's frame, and the nearest voice_os function
        that is not a guarded primitive."""
        entry = caller = ""
        while frame is not None:
            name = frame.f_code.co_filename
            if name.startswith(_TESTS):
                break
            if name.startswith(_SRC):
                where = _name(frame)
                entry = where
                if not caller and frame.f_code not in self.primitives:
                    caller = where
            frame = frame.f_back
        return entry, caller

    # -- the audit hook

    def audit(self, event: str, args: tuple[Any, ...]) -> None:
        kind = EVENTS.get(event)
        if kind is None or not self.on or getattr(self._local, "busy", False):
            return
        place = ""
        if kind == "file_write" and _relative_to_a_folder(event, args):
            place = "dirfd"
        elif event == "open":
            mode, flags = args[1], args[2] if len(args) > 2 else 0
            if isinstance(mode, str):
                if not any(letter in mode for letter in "wax+"):
                    return
            elif not (isinstance(flags, int) and flags & _WRITE_FLAGS):
                return
            place = place or self._place(args[0])
        elif kind == "file_write" and args:
            place = place or self._place(args[0])
        self._local.busy = True
        try:
            frame = sys._getframe(1)
            site, via, inside, internal = "", "", False, False
            while frame is not None:
                code = frame.f_code
                if code.co_filename.startswith(_TESTS):
                    break
                if code in self.primitives:
                    inside = True
                if code in self.internal or frame.f_globals.get("__name__") in self.internal_modules:
                    internal = True
                if code.co_filename.startswith(_SRC):
                    if not site:
                        site = _name(frame)
                    if not via and not code.co_name.startswith("_"):
                        via = _name(frame)
                frame = frame.f_back
            if not site:
                return  # the test's own effect, or the interpreter's
            held = authgate.current()
            granted = "none" if held is None else "granted" if kind in held[1] else "other_kind"
            key = (event, kind, site, via, granted, "primitive" if inside else "internal" if internal else "outside",
                   place)
            self._count(self.hooked, key)
        finally:
            self._local.busy = False

    def _place(self, path: object) -> str:
        try:
            text = os.fsdecode(path) if not isinstance(path, int) else ""
        except (TypeError, ValueError):
            return ""
        if not text:
            return "descriptor"
        if text == os.devnull:
            return "devnull"
        text = os.path.abspath(text)
        if text.startswith(self.temp):
            return "temp"
        if text.startswith(self.home):
            return "home"
        return "other"

    def _count(self, counter: Counter[tuple[str, ...]], key: tuple[str, ...]) -> None:
        counter[key] += 1
        if key not in self.first:
            self.first[key] = self.test
        tests = self.tests_per.setdefault(key, set())
        if len(tests) < 1000:
            tests.add(self.test)

    def report(self, path: Path) -> None:
        def rows(counter: Counter[tuple[str, ...]], fields: tuple[str, ...]) -> list[dict[str, object]]:
            return [{**dict(zip(fields, key, strict=True)), "count": count, "tests": len(self.tests_per.get(key, ())),
                     "first_test": self.first.get(key, ""),
                     # every test of a guarded call made without a grant: each is given its grant (A9)
                     **({"test_ids": sorted(self.tests_per.get(key, ()))}
                        if fields[2] == "decision" and key[2] != "granted" else {})}
                    for key, count in sorted(counter.items())]

        path.write_text(json.dumps({
            "guarded": rows(self.guarded, ("where", "kind", "decision", "owner", "capability", "entry", "caller")),
            "hooked": rows(self.hooked, ("event", "kind", "site", "via", "grant", "under", "place")),
        }, indent=1, sort_keys=True), encoding="utf-8")


# The audit events whose arguments carry folder descriptors, by position: a relative path is resolved against them,
# never against the current folder.
_DIR_FDS = {"os.remove": (1,), "os.rmdir": (1,), "os.mkdir": (2,), "os.chmod": (2,), "os.rename": (2, 3),
            "os.symlink": (2,), "os.link": (2, 3), "os.utime": (3,), "os.chown": (3,)}


def _relative_to_a_folder(event: str, args: tuple[Any, ...]) -> bool:
    """Whether the file event names its path relative to a folder descriptor (os.remove(name, dir_fd=…))."""
    for index in _DIR_FDS.get(event, ()):
        if len(args) > index and isinstance(args[index], int) and args[index] >= 0:
            return True
    return False


def _name(frame: Any) -> str:
    module = str(frame.f_globals.get("__name__", "")).removeprefix("voice_os.")
    return f"{module}.{frame.f_code.co_qualname}"


def start(temp: str) -> Recorder:
    recorder = Recorder(temp)
    authgate.witness = recorder.witnessed
    sys.addaudithook(recorder.audit)
    recorder.on = True
    return recorder


def default_temp() -> str:
    return os.path.abspath(tempfile.gettempdir()) + os.sep
