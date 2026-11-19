"""RFC-01 Q2 and BC-5 (Ahmad, 2026-11-14; GATE-2 step 3): the prototype listen path through one gateway.

- ``voice_os.engine.Engine`` builds one ``Gateway`` with the approvals trail and the effect log; every runtime it makes
  and its prototype ``Dictator`` hold it, and its Stop goes through it (BC-5: the listen path's questions are written to
  the trail and cancelled by its Stop).
- The dictator's phrases are ``("engine", "dictate_text")`` at tier 1, typed only under their grant; read-only and a
  dry run type nothing (F-3: the engine did not hand its dictator its dry run before), and the refusal is recorded; an
  ``attempted`` that cannot be written types nothing. The listen path's steps' events share one correlation id each.

Fakes only: nothing runs on the desktop, temporary folders only.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_authgate import _capability, _folder, _task
from tests.test_voice_os import FakeDesktop, FakeInstaller, NoA11y
from voice_os import authgate
from voice_os.engine import Engine
from voice_os.session import Session


def _engine(case: unittest.TestCase, **flags: object) -> tuple[Engine, FakeDesktop, Path]:
    folder = _folder(case)
    desktop = FakeDesktop()
    engine = Engine(lambda _text: None, desktop=desktop, session=Session.load(folder / "session.json"),
                    installer=FakeInstaller(), a11y=NoA11y(), screen=None,
                    effects=authgate.EffectLog(folder / authgate.EFFECTS_FILE),
                    approvals_log=folder / "approvals.jsonl", **flags)  # type: ignore[arg-type]
    return engine, desktop, folder


def _dictated(engine: Engine) -> list[tuple[str, str]]:
    return [(str(event["event"]), str(event["reason"])) for event in engine.gateway.effects.events
            if event["owner"] == "engine"]


class OneGatewayTests(unittest.TestCase):
    def test_the_runtimes_and_the_dictator_hold_the_engine_s_one_gateway(self):
        engine, _desktop, _folder_ = _engine(self)
        self.assertIs(engine._actions().gateway, engine.gateway)
        self.assertIs(engine.dictator.gateway, engine.gateway)
        made: list[object] = []
        from voice_os import runtime as runtime_module

        real = runtime_module.Runtime

        class Seen(real):  # type: ignore[misc, valid-type]
            def __init__(self, *args: object, **kwargs: object) -> None:
                super().__init__(*args, **kwargs)  # type: ignore[arg-type]
                made.append(self.gateway)

        runtime_module.Runtime = Seen  # type: ignore[misc]
        try:
            engine.handle("computer open mousepad", follow=False)
        finally:
            runtime_module.Runtime = real  # type: ignore[misc]
        self.assertTrue(made)
        self.assertTrue(all(gateway is engine.gateway for gateway in made))

    def test_bc5_a_question_is_written_to_the_trail_and_stop_cancels_it_through_the_gateway(self):
        engine, _desktop, folder = _engine(self)
        runtime = engine._actions()
        runtime.capabilities = {**runtime.capabilities, "note_it": _capability("note_it", 2, lambda _a, _c: "Noted.")}
        self.assertEqual(runtime.execute(_task("note_it", 2)), "Say approve to note it.")
        self.assertIs(engine.gateway.current, runtime.ticket)
        self.assertEqual(engine.handle("stop", follow=True).say, "Stopped.")
        self.assertIsNone(engine.gateway.current)
        trail = [json.loads(line)["event"] for line in (folder / "approvals.jsonl").read_text().splitlines()]
        self.assertEqual(trail[-2:], ["requested", "stopped"])
        reasons = [event["reason"] for event in engine.gateway.effects.read()
                   if event["capability"] == "note_it" and event["event"] == "denied"]
        self.assertEqual(reasons, ["dropped"])

    def test_an_allowed_step_s_events_share_one_correlation_id(self):
        engine, _desktop, _folder_ = _engine(self)
        runtime = engine._actions()
        runtime.capabilities = {**runtime.capabilities, "note_it": _capability("note_it", 1, lambda _a, _c: "Noted.")}
        self.assertEqual(runtime.execute(_task("note_it", 1)), "Noted.")
        events = [event for event in engine.gateway.effects.events if event["capability"] == "note_it"]
        self.assertEqual([event["event"] for event in events],
                         ["requested", "authorized", "attempted", "completed", "verified"])
        self.assertEqual(len({event["correlation_id"] for event in events}), 1)


class DictatorTests(unittest.TestCase):
    def test_a_dictated_phrase_types_under_its_own_grant(self):
        engine, desktop, _folder_ = _engine(self)
        held: list[object] = []
        typed = desktop.type_text

        def watched(text: str) -> None:
            held.append(authgate.current())
            typed(text)

        desktop.type_text = watched  # type: ignore[method-assign]
        self.assertEqual(engine.handle("computer write hello period").say, "Writing.")
        self.assertEqual(desktop.typed, ["Hello."])
        grant, _kinds = held[0]  # type: ignore[misc]
        self.assertEqual((grant.owner, grant.scope.capability, grant.tier), ("engine", "dictate_text", 1))
        self.assertEqual(_dictated(engine), [("requested", "ok"), ("authorized", "ok"), ("attempted", "ok"),
                                             ("completed", "ok")])

    def test_read_only_and_a_dry_run_type_nothing_and_are_recorded(self):
        for flags, reason in (({"read_only": True}, "read_only"), ({"dry_run": True}, "dry_run")):
            with self.subTest(flags=flags):
                engine, desktop, _folder_ = _engine(self, **flags)
                said = engine.handle("computer write hello period").say
                # Nothing typed or pressed, and no window brought forward (fix round 1, the auth review's M-1).
                self.assertEqual((desktop.typed, desktop.keys), ([], []))
                self.assertIn(("denied", reason), _dictated(engine))
                if flags.get("read_only"):
                    self.assertEqual(said, "Read only mode will not type.")

    def test_an_attempted_that_cannot_be_written_types_nothing(self):
        engine, desktop, _folder_ = _engine(self)
        engine.handle("computer write hello period")

        def broken(_fd: int) -> None:
            raise OSError("disk full")

        engine.gateway.effects._sync = broken
        self.assertEqual(engine.handle("good morning", follow=True).say, authgate.UNRECORDED)
        self.assertEqual(desktop.typed, ["Hello."])



class InfoFixTests(unittest.TestCase):
    """GATE-2 fix round 1: the auth review's Info 5 (a restricted listen session writes no session file) and its Info 2
    with the C2 review's L5 (the command line's actor records on state/effects.jsonl whenever it acts on the real
    desktop)."""

    def test_a_read_only_or_dry_run_listen_session_writes_no_session_file(self):
        for flags in ({"read_only": True}, {"dry_run": True}):
            with self.subTest(flags=flags):
                engine, _desktop, folder = _engine(self, **flags)
                engine.handle("computer write hello period")
                engine.handle("stop", follow=True)
                self.assertFalse((folder / "session.json").exists())
        engine, _desktop, folder = _engine(self)
        engine.handle("computer write hello period")
        self.assertTrue((folder / "session.json").exists())  # an ordinary session keeps its file, as before

    def test_the_command_line_actor_s_log_is_the_state_file_on_the_real_desktop(self):
        from tests.test_browse import BrowserDesk
        from voice_os import __main__ as cli
        from voice_os.desktop import Desktop

        state = Path(tempfile.mkdtemp())
        with mock.patch("voice_os.paths.STATE", state):
            self.assertEqual(cli.effect_log(None).path, state / authgate.EFFECTS_FILE)
            self.assertEqual(cli.effect_log(Desktop()).path, state / authgate.EFFECTS_FILE)
            self.assertIsNone(cli.effect_log(BrowserDesk(["New Tab"])).path)  # a stand-in desk: in memory


if __name__ == "__main__":
    unittest.main()
