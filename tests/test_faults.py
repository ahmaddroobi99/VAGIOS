"""The fault harness (tests/faults.py, Phase 8 roadmap task 13a): each fault does what it says and is undone.

Fake desktops, real ``sleep`` processes, a real read-only temporary folder and the real loopback Bridge with a
stand-in add-on; nothing touches the real desktop.
"""

from __future__ import annotations

import tempfile
import time
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from tests.faults import Faults, ended, running
from tests.test_bridge import PAGE
from tests.test_keyactions import MOUSEPAD, KeyDesk
from tests.test_m2 import step
from voice_os.approvals import Broker
from voice_os.cancel import CancelToken
from voice_os.dictation import window_in_use
from voice_os.runtime import Runtime
from voice_os.task import Task


class GrantChangeTests(unittest.TestCase):
    def test_the_change_happens_once_only_after_a_granted_approval_and_cleanup_puts_the_broker_back(self):
        changes = []
        broker = Broker()
        inner = unittest.TestCase()
        Faults(inner).on_grant(broker, lambda: changes.append("changed"))

        def ask():
            return broker.ask("runtime", capability="move_download", arguments={"file": "a.pdf"}, tier=2,
                              summary="move", seconds=15.0)

        # Other arguments than the ones asked about: refused, and nothing changes.
        self.assertNotEqual(broker.grant(ask(), "approve", "move_download", {"file": "b.pdf"}, 2), "")
        self.assertEqual(changes, [])
        self.assertEqual(broker.grant(ask(), "approve", "move_download", {"file": "a.pdf"}, 2), "")
        self.assertEqual(changes, ["changed"])
        self.assertEqual(broker.grant(ask(), "approve", "move_download", {"file": "a.pdf"}, 2), "")
        self.assertEqual(changes, ["changed"])
        inner.doCleanups()
        self.assertNotIn("grant", vars(broker))


class WindowSwitchTests(unittest.TestCase):
    def test_the_window_in_use_changes_only_once_an_approval_is_granted(self):
        faults = Faults(self)
        desk = KeyDesk()
        notes = desk.add(MOUSEPAD, "notes.txt - Mousepad")
        chat = desk.add(MOUSEPAD, "chat.txt - Mousepad")
        broker = Broker()
        faults.switch_on_grant(broker, desk, notes)
        ticket = broker.ask("runtime", capability="key_action", arguments={"keys": "save"}, tier=2, summary="save",
                            seconds=15.0)
        self.assertEqual(window_in_use(desk).wid, chat)
        self.assertEqual(broker.grant(ticket, "approve", "key_action", {"keys": "save"}, 2), "")
        self.assertEqual(window_in_use(desk).wid, notes)

    def test_a_refused_grant_switches_nothing_and_cleanup_puts_the_broker_back(self):
        desk = KeyDesk()
        notes = desk.add(MOUSEPAD, "notes.txt - Mousepad")
        chat = desk.add(MOUSEPAD, "chat.txt - Mousepad")
        broker = Broker()
        inner = unittest.TestCase()
        Faults(inner).switch_on_grant(broker, desk, notes)
        ticket = broker.ask("runtime", capability="key_action", arguments={"keys": "save"}, tier=2, summary="save",
                            seconds=15.0)
        # Another capability than the one asked about: refused, and the window stays.
        self.assertNotEqual(broker.grant(ticket, "approve", "press_keys", {"keys": "save"}, 2), "")
        self.assertEqual(window_in_use(desk).wid, chat)
        inner.doCleanups()
        self.assertNotIn("grant", vars(broker))


class ProcessTests(unittest.TestCase):
    def test_a_launched_program_runs_until_it_exits_on_its_own(self):
        faults = Faults(self)
        program = faults.launch()
        self.assertTrue(running(program))
        faults.exit(program)
        self.assertIsNotNone(program.poll())


class HangingStepTests(unittest.TestCase):
    def test_a_hanging_step_times_out_and_its_helper_is_ended(self):
        faults = Faults(self)
        runtime = Runtime(KeyDesk(), CancelToken(), capabilities={"inspect_active_window": faults.hanging()}, gateway=memory_gateway())
        said = runtime.execute(Task("t", "Read the active window.", 0, [step("inspect_active_window", {})]))
        self.assertEqual(said, "That timed out.")
        self.assertEqual(runtime.audit.records[-1]["evidence"], "timeout")
        self.assertEqual(len(faults.helpers), 1)
        self.assertTrue(ended(faults.helpers[0]))


class ReadOnlyFolderTests(unittest.TestCase):
    def test_a_write_fails_in_the_read_only_folder_and_works_again_after_cleanup(self):
        folder = Path(tempfile.mkdtemp())
        inner = unittest.TestCase()
        Faults(inner).read_only(folder)
        with self.assertRaises(PermissionError):
            (folder / "summary.txt").write_text("text", encoding="utf-8")
        inner.doCleanups()
        (folder / "summary.txt").write_text("text", encoding="utf-8")
        self.assertEqual((folder / "summary.txt").read_text(encoding="utf-8"), "text")


class SilentBridgeTests(unittest.TestCase):
    def test_a_silenced_add_on_counts_as_gone_until_it_asks_for_work_again(self):
        # bridge/dead-poll-and-stale-connection: after a request goes unanswered the add-on is not connected, so the
        # next request falls back at once instead of waiting on it again; its next poll connects it again.
        from unittest import mock

        from voice_os import bridge as bridge_module

        faults = Faults(self)
        with mock.patch.object(bridge_module, "POLL_SECONDS", 1.0):
            bridge, addon = faults.bridge(PAGE)
            self.assertTrue(bridge.connected)
            self.assertEqual(getattr(bridge.snapshot(), "title", ""), PAGE["title"])
            addon.silence()
            self.assertEqual(bridge.snapshot(timeout=0.3), "The browser bridge add-on did not answer in time.")
            self.assertFalse(bridge.connected)
            self.assertEqual(bridge.snapshot(timeout=0.3), "The browser bridge add-on is not connected.")
            addon.speak()
            deadline = time.monotonic() + 3
            while not bridge.connected and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertEqual(getattr(bridge.snapshot(), "title", ""), PAGE["title"])


if __name__ == "__main__":
    unittest.main()
