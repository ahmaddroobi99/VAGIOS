"""Every temp folder and file the tests make through tempfile, or that the processes they start make under TMPDIR, goes
under one folder per pytest run, removed when the run ends.

About 60 test files make folders with tempfile.mkdtemp() and leave them, so each whole run left about 2,860 folders in
the system temp folder; on 2026-11-14 they had used up every inode of the /tmp tmpfs, and tests and tools failed with
"No space left on device" (tests/test_session_temp.py).

pytest_configure makes one folder where tempfile would have put the tests' own (under the caller's TMPDIR, else /tmp: on
the same filesystem and outside any git repository, which some tests rely on) and points tempfile, and TMPDIR, which the
processes a test starts inherit, at it. pytest_unconfigure puts both back and removes that folder with everything in it.
A run ended by Ctrl-C still removes it; a run ended by a signal pytest does not handle (SIGTERM, SIGHUP, SIGKILL) leaves
its one folder behind.
"""

from __future__ import annotations

import contextlib
import errno
import ipaddress
import os
import shutil
import socket
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

PREFIX = "voice-os-tests-"
_RUN = pytest.StashKey[tuple[Path, str | None, str | None]]()
# GATE-3's measurement (tests/guard_recorder.py): on only when VOICE_OS_GUARD_RECORD names the JSON file it writes at
# the run's end. The variable is taken out of the environment once read, so the processes a test starts record nothing.
RECORD = "VOICE_OS_GUARD_RECORD"
_RECORDER = pytest.StashKey[tuple[Any, Path]]()


def pytest_configure(config: pytest.Config) -> None:
    folder = Path(tempfile.mkdtemp(prefix=PREFIX))
    config.stash[_RUN] = (folder, os.environ.get("TMPDIR"), tempfile.tempdir)
    os.environ["TMPDIR"] = str(folder)
    tempfile.tempdir = str(folder)
    # The tests run the guard's own table (voice_os.authgate.MODE and its per-kind modes): its limit is raised from
    # the shipped "off", which the running Voice OS keeps until the person's config/agent.txt says otherwise.
    # Every composition root a test builds (an actor, a window, the listen engine) passes on report.guard_setting, so the
    # tests' own setting is given there: the session's report.guard_setting reads "enforce" (report.read_guard, which
    # reads the file, is what tests/test_effect_guard.py tests).
    from voice_os import authgate, report

    report.guard_setting = lambda path=None: "enforce"  # type: ignore[assignment]
    authgate.limit("enforce")
    NETWORK.start()  # before any test module is imported (next-steps C-6, below)
    from voice_os import paths

    config.stash[_STATE] = os.environ.get(WATCH_ENV) or str(paths.STATE)  # p7-p8 NFR-006.2, below
    wanted = os.environ.pop(RECORD, "")
    if wanted:
        from tests.guard_recorder import start

        config.stash[_RECORDER] = (start(str(folder) + os.sep), Path(wanted))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item: pytest.Item, nextitem: pytest.Item | None) -> Any:
    found = item.config.stash.get(_RECORDER, None)
    if found is not None:
        found[0].test = item.nodeid
    yield


def pytest_unconfigure(config: pytest.Config) -> None:
    NETWORK.on = False
    found = config.stash.get(_RECORDER, None)
    if found is not None:
        recorder, path = found
        recorder.on = False
        recorder.report(path)
    run = config.stash.get(_RUN, None)
    if run is None:
        return
    folder, environ, before = run
    if environ is None:
        os.environ.pop("TMPDIR", None)
    else:
        os.environ["TMPDIR"] = environ
    tempfile.tempdir = before
    remove(folder)


def remove(folder: Path) -> None:
    """The run's folder and everything in it. A test may leave a folder read-only or unreadable, so each folder under it
    is made its owner's to change before the removal, never through a symlink, since one may point at a real folder
    outside (shutil.rmtree removes a link itself, not what it points at). A run folder whose path is a symlink is not
    the folder this run made, so it is left alone; what could not be removed is said in one line."""
    if os.path.islink(folder):
        print(f"tests/conftest.py: {folder} is a symlink, not this run's temp folder; left as it is", file=sys.stderr)
        return
    _own(str(folder))
    for root, folders, _files in os.walk(folder):
        for name in folders:
            _own(os.path.join(root, name))
    shutil.rmtree(folder, ignore_errors=True)
    if os.path.lexists(folder):
        print(f"tests/conftest.py: could not remove all of {folder} (a process a test started may still write there)",
              file=sys.stderr)


def _own(path: str) -> None:
    """Make the folder at ``path`` its owner's to change, without following a symlink."""
    with contextlib.suppress(OSError):
        try:
            os.chmod(path, 0o700, follow_symlinks=False)
        except NotImplementedError:
            # No chmod that leaves links alone here (it raises this for a link, or everywhere): check, then change.
            if not os.path.islink(path):
                os.chmod(path, 0o700)


# RFC-01's T6 runs over the runtime's suites (RFC-01 §6, A3) and the ones that drive Stop, approvals and steps through
# it, by file name: pytest imports the test files as top-level modules (tests/ is no package). Named here, so a run of
# this file alone elsewhere (tests/test_session_temp.py copies it) never imports the sentinel.
T6_SUITES = frozenset({
    "test_m2", "test_task_approvals", "test_prepared_specs", "test_target_binding", "test_autonomy", "test_schedules",
    "test_approvals", "test_cancel_safety", "test_step_tokens", "test_controls",
    # RFC-01 A6: the actor's suites, whose questions' approves run steps through the runtime.
    "test_longtask", "test_supervise", "test_handsfree", "test_autofix", "test_orchestrator",
    "test_readonly_confirm_gap", "test_actor_gateway",
    # A capability added after the coverage ratchet was built is run here by its own suite, through the actor and the
    # gateway (the whole-suite run of d7031079 on 2026-11-28 failed the ratchet for export_task_history).
    "test_task_history", "test_presence",
})


# The memory of the machine the suite runs on never decides a test. memwatch.launch_headroom falls back to the real
# /proc when a test's context names no proc, and refuses a large start (Firefox, VS Code) while memory and swap are
# both nearly used: on 2026-11-23 the gate failed in test_m3, test_ws_persistence and test_ws_recovery only while this
# laptop's free swap was under 25 %. So the real /proc reads as a roomy machine in every test; any other folder (a
# test's own fake /proc, as in tests/test_memwatch.py) is read as it is (tests/test_host_isolation.py).
ROOMY = {"MemTotal": 8_000_000, "MemAvailable": 6_000_000, "SwapTotal": 8_000_000, "SwapFree": 8_000_000}


@pytest.fixture(autouse=True)
def _host_memory_is_roomy(monkeypatch: pytest.MonkeyPatch) -> None:
    from voice_os import memwatch

    real = memwatch._meminfo
    monkeypatch.setattr(memwatch, "_meminfo",
                        lambda proc: dict(ROOMY) if Path(proc) == Path("/proc") else real(proc))


@pytest.fixture(scope="module", autouse=True)
def _gateway_sentinel(request: pytest.FixtureRequest) -> Any:
    """RFC-01's T6 (tests/gateway_sentinel.py): in the runtime's suites, every capability's run must hold a grant."""
    if Path(str(request.module.__file__)).stem not in T6_SUITES:
        yield None
        return
    from tests.gateway_sentinel import watching

    with watching() as sentinel:
        yield sentinel
    T6_RAN.add(Path(str(request.module.__file__)).stem)


@pytest.fixture(autouse=True)
def _gateway_sentinel_check(_gateway_sentinel: Any) -> Any:
    yield
    if _gateway_sentinel is not None and _gateway_sentinel.violations:
        found = list(_gateway_sentinel.violations)
        _gateway_sentinel.violations.clear()
        pytest.fail(f"RFC-01 T6: a capability ran outside Gateway.executing or under another grant: {found}")


# Every registered capability is run on a fake by some test (detailed-b NFR-006): the sentinel records each name whose
# run it saw called (tests/gateway_sentinel.py RAN), and a run that went through every T6 suite whole (no -k, -m,
# --deselect, a test id or a stop after failures) is judged at its end against the list of those no test runs today
# (tests/test_capability_coverage.py NEVER_RUN, which may only shrink). With CAPABILITY_RECORD_ENV naming a file, the
# record is written there instead of judged, to build that list (the test log says how).
CAPABILITY_RECORD_ENV = "VOICE_OS_CAPABILITY_RECORD"
T6_RAN: set[str] = set()


def _whole(config: pytest.Config) -> bool:
    """Whether this run's selection leaves every test of the files it names (and ran past every failure)."""
    chosen = (config.getoption("keyword", ""), config.getoption("markexpr", ""), config.getoption("deselect", None))
    return not any(chosen) and not config.getoption("maxfail", 0) and not any("::" in arg for arg in config.args)


@pytest.fixture(scope="session", autouse=True)
def _capability_coverage(request: pytest.FixtureRequest) -> Any:
    yield
    if T6_RAN != T6_SUITES or not _whole(request.config):
        return  # not every runtime suite ran whole: nothing to judge
    from tests.gateway_sentinel import RAN, coverage_problems
    from tests.test_capability_coverage import NEVER_RUN, UNSTABLE
    from voice_os.registry import CAPABILITIES

    record = os.environ.get(CAPABILITY_RECORD_ENV, "")
    if record:
        Path(record).write_text("".join(f"{name}\n" for name in sorted(RAN)), encoding="utf-8")
        return
    # UNSTABLE: run only when other test files ran first; never counted as run (tests/test_capability_coverage.py).
    problems = coverage_problems(CAPABILITIES, RAN - UNSTABLE, NEVER_RUN)
    if problems:
        pytest.fail("detailed-b NFR-006: " + "; ".join(problems))


# No test reaches the network (next-steps C-6; detailed-b NFR-012 and LLM-004). Every model, store and page a test
# meets is a stand-in, but nothing checked it: a CloudModel built without an opener would have asked its provider, and
# the test would have passed or failed with the Wi-Fi. From pytest_configure on, an audit hook (PEP 578) refuses, before
# anything leaves, each connection and datagram to an address that is not this computer (loopback; a Unix socket has no
# address elsewhere) and each lookup of a name that is not its own, and the test it happened in fails, whatever the
# code under test did with the refusal (tests/test_suite_guards.py). Not seen: what a process started by a test does.
_SENDS = frozenset({"socket.connect", "socket.sendto", "socket.sendmsg"})
_LOOKUPS = frozenset({"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"})
_OWN_NAMES = frozenset({"localhost", "ip6-localhost", "ip6-loopback"})


class NetworkGuard:
    """What the session's audit hook refused since the last test was judged (``found``). An audit hook cannot be taken
    off again, so it does nothing unless ``on``."""

    def __init__(self) -> None:
        self.on = False
        self.hooked = False
        self.names = _OWN_NAMES
        self.found: list[str] = []

    def start(self) -> None:
        if not self.hooked:
            with contextlib.suppress(OSError):
                self.names = _OWN_NAMES | {socket.gethostname().casefold()}
            sys.addaudithook(self.audit)
            self.hooked = True
        self.on = True

    def here(self, host: str) -> bool:
        """Whether ``host`` is this computer: a loopback address, the address that means all of its own, or one of
        its names."""
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            return host in self.names or host.endswith(".localhost")
        address = getattr(address, "ipv4_mapped", None) or address
        return address.is_loopback or address.is_unspecified

    def audit(self, event: str, arguments: tuple[Any, ...]) -> None:
        if not self.on or not (event in _SENDS or event in _LOOKUPS):
            return
        subject = arguments[1] if event in _SENDS and len(arguments) > 1 else arguments[0] if arguments else None
        if event in _SENDS:
            family = getattr(arguments[0], "family", None) if arguments else None
            if family == socket.AF_UNIX or subject is None:
                return  # a Unix socket; or a message on a socket that was judged when it connected
            if family not in (socket.AF_INET, socket.AF_INET6) or not isinstance(subject, tuple) or not subject:
                self.refuse(event, f"a socket of family {family!s}", OSError(errno.ENETUNREACH, ""))
            subject = subject[0]
        if isinstance(subject, (bytes, bytearray)):
            subject = bytes(subject).decode("ascii", "replace")
        if not isinstance(subject, str):
            return  # a lookup of no name: this computer's own addresses
        host = subject.strip("[]").partition("%")[0].casefold()
        if not host or self.here(host):
            return
        if event in _LOOKUPS and event != "socket.gethostbyaddr" and _is_address(host):
            return  # an address is not looked up; connecting to it is judged above (its name would be: gethostbyaddr)
        self.refuse(event, host, OSError(errno.ENETUNREACH, "") if event in _SENDS
                    else socket.gaierror(socket.EAI_NONAME, ""))

    def refuse(self, event: str, what: str, error: OSError) -> None:
        self.found.append(f"{event} {what}"[:160])
        error.strerror = f"tests/conftest.py: no network in tests ({event} {what}"[:200] + ")"
        raise error


def _is_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


NETWORK = NetworkGuard()


@pytest.fixture(scope="session", autouse=True)
def _network_guard() -> Any:
    yield NETWORK
    if NETWORK.found:  # after the last test was judged: a fixture's or a class's own clean-up
        found = list(NETWORK.found)
        NETWORK.found.clear()
        pytest.fail(f"next-steps C-6: the run reached for the network after its last test: {found}")


@pytest.fixture(autouse=True)
def _no_network(_network_guard: NetworkGuard) -> Any:
    yield
    if _network_guard.found:
        found = list(_network_guard.found)
        _network_guard.found.clear()
        pytest.fail("next-steps C-6: this test (or what was set up for it) reached for the network, which the suite "
                    f"refuses: {found}. Give the code under test a stand-in (an opener, a fetch, a server on 127.0.0.1).")


# No test changes the repository's state/ folder (p7-p8 NFR-006.2): it is where the running Voice OS keeps what was
# said, seen and planned, and a test that wrote there would change the person's own records. Around each test module
# the folder's entries are listed with their sizes and the times they last changed, and a module that left a
# difference fails (tests/test_suite_guards.py). The shared lock file, which every pytest run of this machine is started
# under, is left out. The folder is voice_os.paths.STATE as the session starts (WATCH_ENV names another one, for the
# guard's own test only), so a test that points STATE elsewhere for itself is still judged against the real one. What
# the listing cannot tell apart: a change by another process (Voice OS running from this tree: run the tests from a
# worktree or a clean export).
WATCH_ENV = "VOICE_OS_TEST_STATE_GUARD"
LOCK_NAME = "pytest.lock"
_STATE = pytest.StashKey[str]()


def state_snapshot(folder: str) -> dict[str, tuple[int, int]]:
    """Every entry under ``folder`` by its path from there, and the folder itself as ".", each with its size and the
    time it last changed; nothing for a folder that is not there. No symlink below it is followed."""
    found: dict[str, tuple[int, int]] = {}
    try:
        found["."] = (0, os.stat(folder).st_mtime_ns)
    except OSError:
        return found
    cut = len(folder.rstrip(os.sep)) + 1
    for root, folders, files in os.walk(folder):
        for name in (*folders, *files):
            path = os.path.join(root, name)
            with contextlib.suppress(OSError):
                status = os.lstat(path)
                found[path[cut:]] = (status.st_size, status.st_mtime_ns)
    return found


def state_changes(before: dict[str, tuple[int, int]], after: dict[str, tuple[int, int]]) -> list[str]:
    """The entries that came, went, or changed in size or time between two listings, the lock file left out (and the
    folder's own time with it, when the lock file itself came or went)."""
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    if LOCK_NAME in changed and (LOCK_NAME in before) != (LOCK_NAME in after):
        changed.discard(".")
    changed.discard(LOCK_NAME)
    return sorted(changed)


@pytest.fixture(scope="module", autouse=True)
def _state_is_left_alone(request: pytest.FixtureRequest) -> Any:
    folder = request.config.stash.get(_STATE, "")
    before = state_snapshot(folder) if folder else {}
    yield folder
    changed = state_changes(before, state_snapshot(folder)) if folder else []
    if changed:
        pytest.fail(f"p7-p8 NFR-006.2: {request.module.__name__} changed {len(changed)} of the entries of {folder} "
                    f"({', '.join(changed[:8])}{', ...' if len(changed) > 8 else ''}). A test writes only under a "
                    "temporary folder of its own. (Voice OS running from this tree changes them too: run the tests "
                    "from a worktree or a clean export.)")
