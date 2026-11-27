"""The suite-wide guards of tests/conftest.py: no test reaches the network, and none changes the repository's state/.

next-steps C-6 and detailed-b NFR-012 and LLM-004 (the guard part): every model, store and page a test meets is a
stand-in, but nothing checked it. A CloudModel built without an opener would have asked its provider, and the test
would have passed or failed with the Wi-Fi. The guard refuses, before anything leaves, every connection and datagram to
an address that is not this computer and every lookup of a name that is not its own, and fails the test it happened in.

The refusals are proved in an inner pytest run over a copy of tests/conftest.py (as tests/test_session_temp.py does);
its probe carries a backstop of its own, so nothing leaves this computer even where the guard is missing.

p7-p8 NFR-006.2: the repository's state/ is where the running Voice OS keeps the person's records. A test module that
changed anything there (a name, a size, a time) fails; the shared lock file is left out. The inner run watches a
temporary folder of its own (the conftest's WATCH_ENV), never the real one.
"""

from __future__ import annotations

import importlib.util
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

CONFTEST = Path(__file__).with_name("conftest.py")
SRC = Path(__file__).resolve().parents[1] / "src"
ELSEWHERE = "192.0.2.1"  # TEST-NET-1 (RFC 5737): no computer has it
NAME = "voice-os-guard-probe.invalid"  # .invalid never resolves (RFC 2606)

NETWORK_PROBE = f'''
import socket
import sys
import tempfile
from pathlib import Path

REACHED = "the guard let this through"


def _backstop(event, arguments):
    """Added after the suite's own hook, so it speaks only where that one let the event pass: nothing leaves this
    computer even when the guard under test is missing."""
    if event in ("socket.connect", "socket.sendto") and isinstance(arguments[1], tuple) and arguments[1][0] == "{ELSEWHERE}":
        raise RuntimeError(REACHED)
    if event in ("socket.getaddrinfo", "socket.gethostbyname") and arguments[0] == "{NAME}":
        raise RuntimeError(REACHED)


sys.addaudithook(_backstop)


def test_a_connection_to_another_computer_that_the_code_shrugs_off():
    with socket.socket() as sock:
        try:
            sock.connect(("{ELSEWHERE}", 443))
        except OSError:
            pass  # what code under test does with a network that is down: the test must fail all the same


def test_a_datagram_to_another_computer():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.sendto(b"x", ("{ELSEWHERE}", 9))
        except OSError:
            pass


def test_a_lookup_of_a_name_that_is_not_this_computers():
    try:
        socket.getaddrinfo("{NAME}", 443)
    except OSError:
        pass


def test_this_computer_is_no_network():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        with socket.socket() as client:
            client.connect(server.getsockname())
    path = "probe.socket"  # in the run's own folder: a socket path holds 108 bytes, and a temp folder can be longer
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(path)
        server.listen(1)
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(path)
    left, right = socket.socketpair()
    left.sendall(b"x")
    assert right.recv(1) == b"x"
    left.close()
    right.close()
    assert socket.getaddrinfo("localhost", 80) and socket.getaddrinfo("127.0.0.1", 80)


def test_the_test_after_a_refused_one_starts_clean():
    pass
'''


def _hooks() -> ModuleType:
    """A separate copy of tests/conftest.py: its guard is driven here by hand and never hooked, so nothing it refuses
    or records is this session's."""
    spec = importlib.util.spec_from_file_location("suite_guard_hooks", CONFTEST)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _inner_run(files: dict[str, str], *options: str, **environ: str) -> subprocess.CompletedProcess[str]:
    """A pytest run of its own over ``files``, with a copy of tests/conftest.py and this tree's voice_os."""
    probe = Path(tempfile.mkdtemp())
    (probe / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (probe / "conftest.py").write_text(CONFTEST.read_text(encoding="utf-8"), encoding="utf-8")
    for name, text in files.items():
        (probe / name).write_text(text, encoding="utf-8")
    # A wide terminal, so each line of the short summary keeps its message (pytest cuts it to the width).
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(probe), str(SRC)]), COLUMNS="1000", **environ)
    env.pop("PYTEST_ADDOPTS", None)
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *options, "--rootdir",
                           str(probe), str(probe)], cwd=probe, env=env, capture_output=True, text=True, timeout=120,
                          check=False)


def _errors(output: str) -> dict[str, str]:
    """The tests an inner run reports as errors (a fixture failed them after they ran), with what was said."""
    found: dict[str, str] = {}
    for line in output.splitlines():
        if line.startswith("ERROR "):
            name, _, said = line[len("ERROR "):].partition(" - ")
            found[name.rpartition("::")[2]] = said
    return found


def _sock(family: int = socket.AF_INET) -> Any:
    return SimpleNamespace(family=family)


class NetworkGuardTests(unittest.TestCase):
    def test_a_non_loopback_connect_fails_the_test(self):
        """A connection, a datagram and a name lookup that would leave this computer are refused before they do, and
        each fails its own test although the code shrugged the refusal off; the tests around them pass."""
        done = _inner_run({"test_probe.py": NETWORK_PROBE})
        said = done.stdout + done.stderr
        self.assertNotIn("the guard let this through", said)
        self.assertEqual(done.returncode, 1, said)
        errors = _errors(done.stdout)
        self.assertEqual(sorted(errors), ["test_a_connection_to_another_computer_that_the_code_shrugs_off",
                                          "test_a_datagram_to_another_computer",
                                          "test_a_lookup_of_a_name_that_is_not_this_computers"], said)
        self.assertIn(f"socket.connect {ELSEWHERE}", errors["test_a_connection_to_another_computer_that_the_code_shrugs_off"])
        self.assertIn(f"socket.sendto {ELSEWHERE}", errors["test_a_datagram_to_another_computer"])
        self.assertIn(f"socket.getaddrinfo {NAME}", errors["test_a_lookup_of_a_name_that_is_not_this_computers"])
        for error in errors.values():
            self.assertIn("reached for the network", error)
        self.assertIn("5 passed, 3 errors", done.stdout)

    def test_what_is_this_computer_and_what_is_not(self):
        guard = _hooks().NetworkGuard()
        guard.on = True
        own = socket.gethostname()
        guard.names = guard.names | {own.casefold()}
        allowed: list[tuple[str, tuple[Any, ...]]] = [
            ("socket.connect", (_sock(), ("127.0.0.1", 80))),
            ("socket.connect", (_sock(), ("127.8.9.1", 80))),
            ("socket.connect", (_sock(), ("localhost", 80))),
            ("socket.connect", (_sock(), ("", 80))),  # every address of this computer
            ("socket.connect", (_sock(), ("0.0.0.0", 80))),
            ("socket.connect", (_sock(socket.AF_INET6), ("::1", 80, 0, 0))),
            ("socket.connect", (_sock(socket.AF_INET6), ("::ffff:127.0.0.1", 80, 0, 0))),
            ("socket.connect", (_sock(socket.AF_UNIX), "/run/user/1000/bus")),
            ("socket.connect", (_sock(socket.AF_UNIX), b"\0abstract")),
            ("socket.sendto", (_sock(), ("127.0.0.1", 9))),
            ("socket.sendmsg", (_sock(), None)),  # a socket that is already connected: judged when it connected
            ("socket.getaddrinfo", (None, 80, 0, 0, 0)),
            ("socket.getaddrinfo", ("", 80, 0, 0, 0)),
            ("socket.getaddrinfo", ("localhost", 80, 0, 0, 0)),
            ("socket.getaddrinfo", ("LocalHost", 80, 0, 0, 0)),
            ("socket.getaddrinfo", (b"127.0.0.1", 80, 0, 0, 0)),
            ("socket.getaddrinfo", (ELSEWHERE, 443, 0, 0, 0)),  # an address is not looked up (connecting to it is refused)
            ("socket.getaddrinfo", (own, 0, 0, 0, 0)),
            ("socket.gethostbyname", (own,)),
            ("socket.gethostbyaddr", (own,)),  # socket.getfqdn(): this computer's own name
            ("socket.gethostbyaddr", ("127.0.0.1",)),
            ("socket.bind", (_sock(), ("0.0.0.0", 0))),  # listening sends nothing
            ("socket.gethostname", ()),
            ("open", ("/etc/hosts", "r", 0)),
        ]
        for event, arguments in allowed:
            with self.subTest(allowed=event, arguments=repr(arguments[-1] if arguments else "")):
                guard.audit(event, arguments)
        self.assertEqual(guard.found, [])
        refused: list[tuple[str, tuple[Any, ...], str]] = [
            ("socket.connect", (_sock(), (ELSEWHERE, 443)), ELSEWHERE),
            ("socket.connect", (_sock(), ("api.groq.com", 443)), "api.groq.com"),
            ("socket.connect", (_sock(), ("10.0.0.7", 22)), "10.0.0.7"),  # the local network is not this computer
            ("socket.connect", (_sock(socket.AF_INET6), ("2001:db8::1", 443, 0, 0)), "2001:db8::1"),
            ("socket.connect", (_sock(socket.AF_INET6), (f"::ffff:{ELSEWHERE}", 443, 0, 0)), ELSEWHERE),
            ("socket.connect", (_sock(getattr(socket, "AF_NETLINK", 16)), (0, 0)), "socket.connect"),
            ("socket.sendto", (_sock(), ("255.255.255.255", 9)), "255.255.255.255"),
            ("socket.sendmsg", (_sock(), (ELSEWHERE, 9)), ELSEWHERE),
            ("socket.getaddrinfo", ("api.groq.com", 443, 0, 0, 0), "api.groq.com"),
            ("socket.getaddrinfo", (b"example.com", 443, 0, 0, 0), "example.com"),
            ("socket.gethostbyname", (NAME,), NAME),
            ("socket.gethostbyaddr", (ELSEWHERE,), ELSEWHERE),  # the name of an address is asked of the network
        ]
        for count, (event, arguments, named) in enumerate(refused, 1):
            with self.subTest(refused=event, named=named):
                with self.assertRaises(OSError) as raised:
                    guard.audit(event, arguments)
                self.assertIn("no network in tests", str(raised.exception))
                self.assertEqual(len(guard.found), count)
                self.assertTrue(guard.found[-1].startswith(event) and named in guard.found[-1], guard.found[-1])

    def test_a_guard_that_is_not_on_refuses_and_records_nothing(self):
        """A copy of conftest.py whose session ended (tests/test_session_temp.py makes some): an audit hook cannot be
        taken off, so it must do nothing."""
        guard = _hooks().NetworkGuard()
        guard.audit("socket.connect", (_sock(), (ELSEWHERE, 443)))
        guard.audit("socket.getaddrinfo", (NAME, 443, 0, 0, 0))
        self.assertEqual(guard.found, [])


STATE_PROBE = '''
import os
from pathlib import Path

FOLDER = Path(os.environ["{env}"])


def test_a_write_under_state():
    (FOLDER / "logs").mkdir(exist_ok=True)
    (FOLDER / "logs" / "model-usage.jsonl").write_text("{{}}\\n", encoding="utf-8")


def test_the_lock_file_is_left_out():
    (FOLDER / "pytest.lock").touch()
'''

QUIET_PROBE = '''
import os
from pathlib import Path

FOLDER = Path(os.environ["{env}"])


def test_a_read_changes_nothing():
    assert sorted(path.name for path in FOLDER.iterdir()) == ["audit.jsonl"]
    (FOLDER / "pytest.lock").touch()
'''


class StateGuardTests(unittest.TestCase):
    def test_a_write_under_state_fails_the_module(self):
        """A module that wrote under state/ fails, naming what changed; a module that only read it passes, and the
        shared lock file is left out of both."""
        hooks = _hooks()
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state"
            state.mkdir()
            (state / "audit.jsonl").write_text("{}\n", encoding="utf-8")
            done = _inner_run({"test_writes.py": STATE_PROBE.format(env=hooks.WATCH_ENV),
                               "test_reads.py": QUIET_PROBE.format(env=hooks.WATCH_ENV)},
                              **{hooks.WATCH_ENV: str(state)})
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 1, said)
        self.assertIn("3 passed, 1 error", done.stdout, said)
        errors = _errors(done.stdout)
        self.assertEqual(list(errors), ["test_the_lock_file_is_left_out"], said)  # the module's last test
        self.assertIn("NFR-006.2: test_writes changed", errors["test_the_lock_file_is_left_out"])
        self.assertIn("logs/model-usage.jsonl", said)
        self.assertNotIn("pytest.lock,", said)

    def test_what_counts_as_a_change(self):
        hooks = _hooks()
        before = {".": (0, 1), "a": (3, 5), "pytest.lock": (0, 7)}
        self.assertEqual(hooks.state_changes(before, dict(before)), [])
        self.assertEqual(hooks.state_changes(before, {**before, "pytest.lock": (0, 9)}), [])
        self.assertEqual(hooks.state_changes(before, {**before, "a": (4, 5)}), ["a"])
        self.assertEqual(hooks.state_changes(before, {**before, "a": (3, 6)}), ["a"])
        self.assertEqual(hooks.state_changes(before, {**before, ".": (0, 2), "b": (0, 2)}), [".", "b"])
        self.assertEqual(hooks.state_changes({".": (0, 1)}, {".": (0, 2), "pytest.lock": (0, 2)}), [])
        self.assertEqual(hooks.state_changes({}, {}), [])


def test_this_session_is_guarded(_network_guard: Any) -> None:
    """The fixture every test of this run holds: the hook is in place and on."""
    assert _network_guard.on and _network_guard.hooked
    assert socket.gethostname().casefold() in _network_guard.names


def test_this_session_watches_the_repository_state(_state_is_left_alone: str) -> None:
    """The fixture every module of this run holds watches this tree's own state/ (voice_os.paths.STATE)."""
    from voice_os import paths

    assert _state_is_left_alone == str(paths.STATE)

if __name__ == "__main__":
    unittest.main()
