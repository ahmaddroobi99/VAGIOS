"""GATE-3 step 0: decisions entry 85's tracking items (the C2 re-check's information, carried to GATE-3).

- The runtime's steps run under ``cancel.tracking``: the desktop and clipboard helpers a step starts are its token's.
- The clipboard's reads are tracked by the phrase's or the step's token and refused once Stop came; its writes are
  refused once Stop came and never tracked (the ``xclip -i`` that serves the clipboard must outlive the paste); what a
  paste saved is put back whatever the token says.
- Stop's own key release (``Desktop.release_modifiers``, authgate.EXEMPT) runs under a cancelled token, untracked.
- Typing's time limit has a ceiling: a longer text is typed by several helpers, each within TYPE_CEILING.

Fakes only: no helper runs on the desktop (subprocess is patched).
"""

from __future__ import annotations

import subprocess
import unittest
from unittest import mock

from voice_os.cancel import CancelToken, Cancelled, helpers, tracking
from tests.grants import with_grant


def _desktop():
    from voice_os.desktop import Desktop
    from voice_os.motion import MotionSettings

    return Desktop(motion=MotionSettings(animate=False))


class _Process(subprocess.Popen):  # type: ignore[type-arg]
    """A finished helper, as subprocess.Popen returns it, started nowhere: the real class, so the token's isinstance
    checks hold while it stands in for Popen. ``started`` counts the helpers made."""

    started: list[object] = []

    def __init__(self, args, **_kwargs):  # noqa: D107 - no process is started
        self.args, self.pid, self.returncode, self._child_created = args, 4242, None, False
        _Process.started.append(args)

    def communicate(self, timeout=None):
        self.returncode = 0
        return b"held text", b""

    def wait(self, timeout=None):
        self.returncode = 0
        return 0


class RuntimeTrackingTests(unittest.TestCase):
    def test_a_step_s_run_tracks_its_helpers_on_its_own_token(self):
        from tests.gateways import memory_gateway
        from tests.test_m1 import Desk
        from tests.test_m2 import step
        from tests.faults import FAKE_CONTRACT
        from voice_os.contracts import Capability
        from voice_os.runtime import Runtime
        from voice_os.task import Task

        seen: list[object] = []

        def run(_arguments, _ctx):
            seen.append(helpers())
            return "Looked."

        capability = Capability("inspect_active_window", 0, 5.0, 0, True, frozenset(), run,
                                lambda *_: (True, "looked"), **FAKE_CONTRACT)
        runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": capability},
                          gateway=memory_gateway())
        runtime.execute(Task("t", "Look.", 0, [step("inspect_active_window", {})]))
        self.assertEqual(len(seen), 1)
        self.assertIsInstance(seen[0], CancelToken)
        self.assertIsNone(helpers())  # only while the run runs


class ClipboardTrackingTests(unittest.TestCase):
    @with_grant("clipboard")
    def test_a_clipboard_read_is_tracked_and_refused_after_stop(self):
        desk = _desktop()
        token = CancelToken()
        tracked: list[object] = []
        _Process.started.clear()
        with mock.patch("voice_os.desktop.subprocess.Popen", _Process), \
                mock.patch.object(token, "track", side_effect=tracked.append), tracking(token):
            self.assertEqual(desk.clipboard_text(), "held text")
        self.assertEqual((len(tracked), len(_Process.started)), (1, 1))
        token.cancel()
        _Process.started.clear()
        with mock.patch("voice_os.desktop.subprocess.Popen", _Process), \
                mock.patch("voice_os.desktop.subprocess.run") as ran, tracking(token):
            with self.assertRaises(Cancelled):
                desk.clipboard_text()
            with self.assertRaises(Cancelled):
                desk.set_clipboard_text("x")
        self.assertEqual((len(_Process.started), ran.call_count), (0, 0))

    @with_grant("type")
    def test_what_a_paste_saved_is_put_back_after_stop_and_its_holder_is_never_tracked(self):
        desk = _desktop()
        token = CancelToken()
        writes: list[bytes] = []

        def run(args, **kwargs):
            if "-i" in args:
                writes.append(kwargs.get("input"))
            return subprocess.CompletedProcess(args, 0, b"", b"")

        def key(_combo):
            token.cancel()  # Stop lands as Ctrl+V is pressed

        with mock.patch("voice_os.desktop.subprocess.run", side_effect=run), \
                mock.patch("voice_os.desktop.subprocess.Popen", _Process), \
                mock.patch.object(desk, "save_clipboard", return_value=("text", b"old")), \
                mock.patch.object(desk, "key", side_effect=key), tracking(token):
            desk.paste("new words")
        self.assertEqual(writes, [b"new words", b"old"])  # the person's clipboard is put back, after Stop too


class ReleaseModifiersTests(unittest.TestCase):
    def test_stop_s_key_release_runs_under_a_cancelled_token(self):
        desk = _desktop()
        token = CancelToken()
        token.cancel()
        with mock.patch("voice_os.desktop.subprocess.run",
                        return_value=subprocess.CompletedProcess([], 0, b"", b"")) as ran, \
                mock.patch("voice_os.desktop.subprocess.Popen") as started, tracking(token):
            desk.release_modifiers()
        self.assertEqual(ran.call_args.args[0][:2], ["xdotool", "keyup"])
        started.assert_not_called()  # not tracked


class TypingCeilingTests(unittest.TestCase):
    @with_grant("type")
    def test_a_long_text_is_typed_by_helpers_each_within_the_ceiling(self):
        from voice_os.desktop import TYPE_CEILING, typing_seconds

        desk = _desktop()
        typed: list[tuple[str, float]] = []
        with mock.patch.object(desk, "_typed", side_effect=lambda _args, text, delay: typed.append((text, delay))):
            desk.type_text("x" * 20000)
        self.assertGreater(len(typed), 1)
        self.assertEqual("".join(text for text, _delay in typed), "x" * 20000)
        self.assertTrue(all(typing_seconds(text, delay) <= TYPE_CEILING for text, delay in typed))
        typed.clear()
        with mock.patch.object(desk, "_typed", side_effect=lambda _args, text, delay: typed.append((text, delay))):
            desk.type_text("a short one")
        self.assertEqual([text for text, _delay in typed], ["a short one"])


if __name__ == "__main__":
    unittest.main()
