"""RFC-01 unit A7 and GATE-2's A7+: every typing phrase decided by the gateway, and typed only under its grant.

- Field dictation (``("field", "dictate_text")``, tier 1): one decision per phrase, recorded in every mode; the
  phrase's keys, pastes and clipboard run inside its grant; a phrase that acts on nothing gives its grant back.
- The writer's Mousepad typing and Ctrl+Z (``("writer", "type_text")``, ``("writer", "undo_typing")``) and the page
  draft's aim and typing (``("page", "aim_field")``, ``("page", "type_text")``): the same, each with its own pair.
- Read-only and dry-run keep each part's own words and type nothing, and the refusal is recorded; a typing effect
  reached without a grant is refused and never runs. A revoked owner, and an ``attempted`` that cannot be written,
  type nothing. T4: the field and the page hold the actor's gateway.
- Their keys, typing, pastes and the clipboard run the desktop layer's helper processes (xdotool, xclip). Inside a
  phrase each is tracked by the part's cancel token, has a time limit (typing's from its length), and fails the call
  when it does not finish; Stop, the time limit and SIGKILL each end it, reaped, on every path, and the phrase records
  it (fix round 1, the C2 review's M2; this listing said before that these paths start no child process).
- What a phrase proved follows ``completed``: verified, or verification_failed; one Stop ended reads cancelled (M1).

Fakes only: nothing runs on the desktop, temporary folders only.
"""

from __future__ import annotations

import os
import signal
import subprocess
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.test_authgate import _folder
from tests.test_dictation import _actor as _field_actor
from tests.test_dictation import _firefox
from tests.test_pagedraft import FIELD, DraftDesk, Pages, _page
from tests.test_revision import setup as _mousepad
from voice_os import authgate, authz, phrases, policy
from voice_os.approvals import Broker
from voice_os.sites import PageDraft


def _owned(gateway, owner: str) -> list[tuple[str, str, str]]:
    return [(str(event["event"]), str(event["capability"]), str(event["reason"])) for event in gateway.effects.events
            if event["owner"] == owner]


def _phrase_events(gateway, owner: str, capability: str) -> list[list[str]]:
    """The events of each of ``owner``'s actions of ``capability``, by action, in order."""
    found: dict[str, list[str]] = {}
    for event in gateway.effects.events:
        if event["owner"] == owner and event["capability"] == capability:
            found.setdefault(str(event["correlation_id"]), []).append(str(event["event"]))
    return list(found.values())


def _broken(_fd: int) -> None:
    raise OSError("disk full")


class FieldTests(unittest.TestCase):
    def _dictating(self, **mode: object):
        desk, wid, panel, page = _firefox()
        actor = _field_actor(desk, effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE), **mode)
        return desk, page, actor

    def test_a_phrase_types_under_its_own_grant_and_its_events_share_one_correlation_id(self):
        desk, page, actor = self._dictating()
        held: list[object] = []
        paste = desk.paste_text

        def watched(text: str, **kw: object) -> object:
            held.append(authgate.current())
            return paste(text, **kw)

        desk.paste_text = watched
        self.assertEqual(actor.accept("start dictation"),
                         "Dictation on in Firefox. I check every phrase and never press Enter.")
        self.assertEqual(actor.accept("hello world period"), "Wrote that.")
        self.assertEqual(page.text, "Hello world.")
        grant, kinds = held[-1]  # type: ignore[misc]
        self.assertEqual((grant.owner, grant.scope.capability, grant.tier), ("field", "dictate_text", 1))
        self.assertEqual(kinds, authz.OWNER_CONTRACTS[("field", "dictate_text")][0])
        self.assertTrue(all(item is not None for item in held))
        actions = _phrase_events(actor.gateway, "field", "dictate_text")
        # Fix round 1 (the C2 review's M1): what the phrase proved follows "completed".
        self.assertEqual(actions, [["requested", "authorized", "attempted", "completed", "verified"]] * 2)
        self.assertIsNone(authgate.current())

    def test_read_only_and_dry_run_keep_their_words_type_nothing_and_are_recorded(self):
        for mode, words, reason in (({"read_only": True}, "Read only mode will not type.", "read_only"),
                                    ({"dry_run": True}, "I would write in Firefox.", "dry_run")):
            with self.subTest(mode=mode):
                desk, page, actor = self._dictating(**mode)
                self.assertEqual(actor.accept("start dictation"), words)
                self.assertEqual((desk.pastes, page.text), ([], ""))
                self.assertEqual(_owned(actor.gateway, "field"),
                                 [("requested", "dictate_text", "ok"), ("denied", "dictate_text", reason)])

    def test_a_revoked_owner_types_nothing_and_the_refusal_is_recorded(self):
        desk, page, actor = self._dictating()
        actor.accept("start dictation")
        pasted = list(desk.pastes)
        actor.gateway.revoke(owner="field")
        self.assertEqual(actor.accept("hello world"), policy.UNLISTED)
        self.assertEqual((desk.pastes, page.text), (pasted, ""))
        self.assertEqual(_owned(actor.gateway, "field")[-2:],
                         [("requested", "dictate_text", "ok"), ("denied", "dictate_text", "revoked")])

    def test_an_attempted_that_cannot_be_written_types_nothing(self):
        desk, page, actor = self._dictating()
        actor.accept("start dictation")
        pasted = list(desk.pastes)
        actor.gateway.effects._sync = _broken
        self.assertEqual(actor.accept("hello world"), authgate.UNRECORDED)
        self.assertEqual((desk.pastes, page.text), (pasted, ""))
        self.assertEqual(_owned(actor.gateway, "field")[-1], ("failed", "dictate_text", "unrecorded"))

    def test_a_phrase_that_acts_on_nothing_gives_its_grant_back(self):
        _desk, _page_, actor = self._dictating()
        actor.accept("start dictation")
        self.assertEqual(actor.accept("pause dictation"), "Dictation paused.")
        self.assertEqual(actor.field.insert("hello").said, "Dictation is paused.")
        self.assertEqual(_phrase_events(actor.gateway, "field", "dictate_text")[-1],
                         ["requested", "authorized", "denied"])
        self.assertEqual(_owned(actor.gateway, "field")[-1], ("denied", "dictate_text", "released"))

    def test_a_typing_effect_reached_without_a_grant_is_refused_and_never_runs(self):
        desk, _page_, actor = self._dictating(read_only=True)
        said = actor.field.phrases.run("dictate_text", "probe", lambda: actor.field._paste("typed anyway"))
        self.assertEqual((said.said, said.verified), (phrases.READ_ONLY, False))
        self.assertEqual(desk.pastes, [])

    def test_a_phrase_inside_another_of_the_same_part_shares_its_decision(self):
        _desk, page, actor = self._dictating()
        actor.accept("start dictation")
        actor.accept("hello world")
        before = len(_phrase_events(actor.gateway, "field", "dictate_text"))
        said = actor.accept("change this field to good morning")
        self.assertIn("good morning", page.text.lower(), said)
        self.assertEqual(len(_phrase_events(actor.gateway, "field", "dictate_text")), before + 1)

    def test_the_field_and_the_page_hold_the_actor_s_gateway(self):
        _desk, _page_, actor = self._dictating()
        self.assertIs(actor.field.gateway, actor.gateway)
        self.assertIs(actor.page.gateway, actor.gateway)
        self.assertIs(actor.writer.phrases.gateway, actor.gateway)


class OutcomeTests(unittest.TestCase):
    """GATE-2 fix round 1, the C2 review's M1: a phrase ends with what its part proved (verified or
    verification_failed), and one that Stop ended while it acted reads cancelled (its P2b and P3b)."""

    def _phrase_outcome(self, actor) -> str:
        last = [event for event in actor.gateway.effects.events
                if event["owner"] == "field" and event["capability"] == "dictate_text"][-1]
        return authz.outcomes(actor.gateway.effects.events)[0][str(last["correlation_id"])]

    def test_a_phrase_whose_paste_did_not_land_reads_verification_failed(self):
        desk, wid, panel, page = _firefox()
        actor = _field_actor(desk, effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        actor.accept("start dictation")
        desk.paste_text = lambda _text, **_kw: False
        self.assertEqual(actor.accept("hello world period"), "That did not land in Firefox.")
        self.assertEqual(self._phrase_outcome(actor), "verification_failed")

    def test_a_phrase_stop_ended_while_it_acted_reads_cancelled(self):
        for lands in (True, False):
            with self.subTest(paste_lands=lands):
                desk, wid, panel, page = _firefox()
                actor = _field_actor(desk, effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                actor.accept("start dictation")
                real_paste = desk.paste_text

                def paste_then_stop(text: str, real_paste=real_paste, actor=actor, lands=lands, **kw: object) -> object:
                    actor.halt()  # Stop arrives while the paste runs
                    return real_paste(text, **kw) if lands else False

                desk.paste_text = paste_then_stop
                actor.accept("hello world period")
                self.assertEqual(self._phrase_outcome(actor), "cancelled")


class _Helpers:
    """Real helper processes, a harmless ``sleep 30`` standing in for a slow or hung ``xdotool type`` or paste, started
    by the real ``Desktop._run`` inside a phrase (so tracked by its part's token, voice_os.cancel.helpers), recorded with
    the grant held while each ran."""

    def __init__(self, limit: float = 10.0) -> None:
        self.limit = limit
        self.started: list[subprocess.Popen[bytes]] = []
        self.held: list[object] = []
        from voice_os import desktop as desktop_module

        real = desktop_module.end_group

        def recorded(process: subprocess.Popen[bytes], seconds: float) -> tuple[bytes, bool]:
            self.started.append(process)
            return real(process, seconds)

        self.patch = mock.patch.object(desktop_module, "end_group", side_effect=recorded)

    def paste(self, _text: str, **_kw: object) -> bool:
        from voice_os.desktop import Desktop

        held = authgate.current()
        self.held.append(held[0] if held else None)
        return Desktop._run(self, ["sleep", "30"], seconds=self.limit).returncode == 0  # type: ignore[arg-type]

    def type_text(self, _text: str) -> None:
        self.paste(_text)


class HelperTests(unittest.TestCase):
    """GATE-2 fix round 1, the C2 review's M2: on every typing path a desktop helper is tracked by the part's cancel
    token, has a time limit, and fails the call when it does not finish. For each path, the three ways a helper ends
    early: Stop, its time limit, and SIGKILL from outside. Each time the helper is ended and waited for (reaped), the
    phrase records it (cancelled for Stop, a failure otherwise, never completed), and its grant cannot be used again."""

    PATHS = ("field", "writer", "page", "listen")

    def _path(self, path: str, helpers: _Helpers):
        """(start the phrase, Stop it, the gateway, the phrase's owner and capability) for one typing path."""
        if path == "field":
            desk, _wid, _panel, _box = _firefox()
            actor = _field_actor(desk, effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
            actor.accept("start dictation")
            desk.paste_text = helpers.paste
            return (lambda: actor.accept("hello world period")), actor.halt, actor.gateway, "field", "dictate_text"
        if path == "writer":
            desk, wid, actor = _mousepad(effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
            actor.writer.start(window=wid)
            desk.paste_text = helpers.paste
            return (lambda: actor.writer.insert("good night").said), actor.halt, actor.gateway, "writer", "type_text"
        if path == "page":
            from voice_os.cancel import CancelToken

            desk = DraftDesk()
            gateway = authgate.Gateway(Broker(), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
            draft = PageDraft(desk, Pages(_page("https://claude.ai/new", FIELD)), gateway=gateway,
                              cancel=CancelToken())
            draft.start_on("claude")
            desk.paste_text = helpers.paste
            return (lambda: draft.insert("hello there").said), draft.cancel.cancel, gateway, "page", "type_text"
        from tests.test_voice_os import FakeDesktop, FakeInstaller, NoA11y
        from voice_os.engine import Engine
        from voice_os.session import Session

        folder = _folder(self)
        fake = FakeDesktop()
        fake.type_text = helpers.type_text  # type: ignore[method-assign]
        engine = Engine(lambda _text: None, desktop=fake, session=Session.load(folder / "session.json"),
                        installer=FakeInstaller(), a11y=NoA11y(), screen=None,
                        effects=authgate.EffectLog(folder / authgate.EFFECTS_FILE),
                        approvals_log=folder / "approvals.jsonl")
        return ((lambda: engine.handle("computer write hello period").say), lambda: engine.dictator.cancel.cancel(),
                engine.gateway, "engine", "dictate_text")

    def _ended(self, path: str, how: str) -> None:
        helpers = _Helpers(limit=0.3 if how == "time limit" else 10.0)
        start, stop, gateway, owner, capability = self._path(path, helpers)
        said: list[object] = []
        with helpers.patch:
            began = time.monotonic()
            worker = threading.Thread(target=lambda: said.append(start()))
            worker.start()
            while not helpers.started and time.monotonic() - began < 5:
                time.sleep(0.01)
            self.assertTrue(helpers.started, "no helper started")
            process = helpers.started[0]
            if how == "stop":
                stop()
            elif how == "killed":
                os.kill(process.pid, signal.SIGKILL)
            worker.join(10)
        self.assertFalse(worker.is_alive())
        self.assertLess(time.monotonic() - began, 5.0)  # ended early, never the helper's 30 s
        self.assertIsNotNone(process.returncode)  # waited for: no zombie left
        self.assertFalse(Path(f"/proc/{process.pid}").exists())
        last = [event for event in gateway.effects.events
                if event["owner"] == owner and event["capability"] == capability][-1]
        outcome = authz.outcomes(gateway.effects.events)[0][str(last["correlation_id"])]
        if how == "stop":
            self.assertEqual(outcome, "cancelled")
        else:
            self.assertIn(outcome, {"failed", "verification_failed"})
        grant = helpers.held[0]
        self.assertIsNotNone(grant)
        with self.assertRaises(authgate.Refused):
            with gateway.executing(grant):  # type: ignore[arg-type]
                self.fail("a used grant ran again")

    def test_stop_ends_the_helper_and_the_phrase_reads_cancelled(self):
        for path in self.PATHS:
            with self.subTest(path=path):
                self._ended(path, "stop")

    def test_a_helper_past_its_time_limit_is_ended_and_the_phrase_fails(self):
        for path in self.PATHS:
            with self.subTest(path=path):
                self._ended(path, "time limit")

    def test_a_helper_killed_from_outside_fails_the_phrase(self):
        for path in self.PATHS:
            with self.subTest(path=path):
                self._ended(path, "killed")

    def test_typing_is_given_a_time_limit_from_its_length(self):
        from voice_os.desktop import TYPE_MARGIN, typing_seconds

        self.assertEqual(typing_seconds("", 28), TYPE_MARGIN)
        self.assertAlmostEqual(typing_seconds("x" * 1000, 28), TYPE_MARGIN + 56.0)


class NoWindowForwardTests(unittest.TestCase):
    """GATE-2 fix round 1, the auth review's M-1 and the C2 review's L2: a phrase the gateway refused brings no window
    forward (read-only, a dry run, a revoked owner, an effect log that cannot keep the record), and says today's words."""

    CASES = ("read_only", "dry_run", "revoked", "unrecorded")

    @staticmethod
    def _spy(desk) -> list[object]:
        raised: list[object] = []
        real = desk.activate

        def activate(wid: object, *args: object, **kwargs: object) -> object:
            raised.append(wid)
            return real(wid, *args, **kwargs)

        desk.activate = activate
        return raised

    @staticmethod
    def _refuse(gateway, owner: str, case: str) -> None:
        if case == "revoked":
            gateway.revoke(owner=owner)
        elif case == "unrecorded":
            gateway.effects.healthy = False
            gateway.effects.path = None

    def _mode(self, case: str) -> dict[str, bool]:
        return {case: True} if case in {"read_only", "dry_run"} else {}

    def test_the_writer(self):
        words = {"read_only": "Read only mode will not type.", "dry_run": "I would write that in Mousepad.",
                 "revoked": policy.UNLISTED, "unrecorded": authgate.UNRECORDED}
        for case in self.CASES:
            with self.subTest(case=case):
                desk, wid, actor = _mousepad(effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE),
                                             **self._mode(case))
                actor.writer.window_id, actor.writer.drafting = wid, True
                self._refuse(actor.gateway, "writer", case)
                raised = self._spy(desk)
                self.assertEqual(actor.writer.insert("good night").said, words[case])
                self.assertEqual(raised, [])

    def test_the_page_draft(self):
        for case in self.CASES:
            with self.subTest(case=case):
                desk = DraftDesk()
                gateway = authgate.Gateway(Broker(), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                draft = PageDraft(desk, Pages(_page("https://claude.ai/new", FIELD)), gateway=gateway,
                                  **self._mode(case))
                self._refuse(gateway, "page", case)
                raised = self._spy(desk)
                said = draft.start_on("claude").said
                self.assertEqual(raised, [])
                self.assertEqual(said, {"read_only": phrases.READ_ONLY, "dry_run": phrases.DRY_RUN.format(place="Claude"),
                                        "revoked": policy.UNLISTED, "unrecorded": authgate.UNRECORDED}[case])

    def test_the_field(self):
        for case in ("revoked", "unrecorded"):
            with self.subTest(case=case):
                desk, _wid, _panel, _box = _firefox()
                actor = _field_actor(desk, effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                self._refuse(actor.gateway, "field", case)
                raised = self._spy(desk)
                said = actor.accept("start dictation")
                self.assertEqual(raised, [])
                self.assertEqual(said, {"revoked": policy.UNLISTED, "unrecorded": authgate.UNRECORDED}[case])

    def test_the_listen_dictator(self):
        from tests.test_voice_os import FakeDesktop, FakeInstaller, NoA11y
        from voice_os.engine import Engine
        from voice_os.session import Session

        for case in self.CASES:
            with self.subTest(case=case):
                folder = _folder(self)
                desktop = FakeDesktop()
                engine = Engine(lambda _text: None, desktop=desktop, session=Session.load(folder / "session.json"),
                                installer=FakeInstaller(), a11y=NoA11y(), screen=None,
                                effects=authgate.EffectLog(folder / authgate.EFFECTS_FILE),
                                approvals_log=folder / "approvals.jsonl", **self._mode(case))
                self._refuse(engine.gateway, "engine", case)
                engine.handle("computer write hello period")
                self.assertEqual((desktop.typed, desktop.keys), ([], []))



class PageAimRecordTests(unittest.TestCase):
    """GATE-2 fix round 2, the C2 re-check's N1 (its P2d): the page draft's aim records what it proved: a click that
    landed is verified (delivered), one that did not is a failure, and "manual" (the page reports no field, so nothing
    is clicked) claims no proof. The words, and drafting starting, are unchanged."""

    def _aim(self, setup: str):
        desk = DraftDesk()
        gateway = authgate.Gateway(Broker(), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        pages = Pages(_page("https://claude.ai/new", FIELD)) if setup != "no field" else Pages(_page("https://claude.ai/new"))
        draft = PageDraft(desk, pages, gateway=gateway)
        if setup == "click failed":
            desk.geometry = lambda _wid: (_ for _ in ()).throw(RuntimeError("no geometry"))  # type: ignore[method-assign]
        said = draft.start_on("claude").said
        return said, desk, gateway, draft

    def _aim_outcome(self, gateway) -> str:
        last = [event for event in gateway.effects.events
                if event["owner"] == "page" and event["capability"] == "aim_field"][-1]
        return authz.outcomes(gateway.effects.events)[0][str(last["correlation_id"])]

    def test_a_click_that_landed_is_verified(self):
        said, desk, gateway, draft = self._aim("landed")
        self.assertEqual(said, "Writing in Claude. I clicked the text field. I will not press Enter.")
        self.assertEqual(self._aim_outcome(gateway), "verified")

    def test_a_click_that_did_not_land_is_a_failure(self):
        said, desk, gateway, draft = self._aim("click failed")
        self.assertEqual(said, "Writing in Claude. I could not click the text field. I will not press Enter.")
        self.assertEqual((desk.clicks, self._aim_outcome(gateway)), ([], "verification_failed"))

    def test_nothing_clicked_on_a_page_that_reports_no_field_claims_no_proof(self):
        said, desk, gateway, draft = self._aim("no field")
        self.assertEqual(said, "Writing in Claude. Click the text field if the cursor is not there. I will not press "
                               "Enter.")
        self.assertEqual((desk.clicks, self._aim_outcome(gateway)), ([], "completed"))
        self.assertTrue(draft.drafting)  # it still writes where the cursor is, as before


class WriterTests(unittest.TestCase):
    def test_mousepad_typing_and_ctrl_z_run_under_their_own_pairs(self):
        desk, wid, actor = _mousepad(effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        self.assertTrue(actor.writer.start(window=wid).verified)
        self.assertEqual(actor.writer.insert("good night").said, "Wrote that.")
        self.assertEqual(actor.writer.scratch().said, "Scratched that.")
        self.assertEqual(_phrase_events(actor.gateway, "writer", "type_text"),
                         [["requested", "authorized", "attempted", "completed", "verified"]])
        self.assertEqual(_phrase_events(actor.gateway, "writer", "undo_typing"),
                         [["requested", "authorized", "attempted", "completed", "verified"]])

    def test_read_only_keeps_its_words_types_nothing_and_is_recorded(self):
        desk, wid, actor = _mousepad(read_only=True)
        actor.writer.window_id = wid
        actor.writer.drafting = True
        before = desk.body[wid]
        self.assertEqual(actor.writer.insert("good night").said, "Read only mode will not type.")
        self.assertEqual(desk.body[wid], before)
        self.assertIn(("denied", "type_text", "read_only"), _owned(actor.gateway, "writer"))

    def test_an_attempted_that_cannot_be_written_types_and_scratches_nothing(self):
        desk, wid, actor = _mousepad(effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        actor.writer.start(window=wid)
        self.assertEqual(actor.writer.insert("good night").said, "Wrote that.")
        typed = desk.body[wid]
        actor.gateway.effects._sync = _broken
        self.assertEqual(actor.writer.insert("more").said, authgate.UNRECORDED)
        self.assertEqual(actor.writer.scratch().said, authgate.UNRECORDED)
        self.assertEqual(desk.body[wid], typed)


class PageTests(unittest.TestCase):
    def _draft(self, *, effects=None, **mode: bool):
        desk = DraftDesk()
        gateway = authgate.Gateway(Broker(), effects=effects or authgate.EffectLog.memory())
        draft = PageDraft(desk, Pages(_page("https://claude.ai/new", FIELD)), gateway=gateway, **mode)
        return desk, draft, gateway

    def test_the_aim_and_the_typing_run_under_their_own_pairs(self):
        desk, draft, gateway = self._draft()
        self.assertEqual(draft.start_on("claude").said,
                         "Writing in Claude. I clicked the text field. I will not press Enter.")
        self.assertEqual(draft.insert("hello there").said, "Typed into Claude. I cannot read the page back.")
        self.assertEqual(desk.pastes, ["Hello there"])
        self.assertEqual(_phrase_events(gateway, "page", "aim_field"),
                         [["requested", "authorized", "attempted", "completed", "verified"]])
        self.assertEqual(_phrase_events(gateway, "page", "type_text"),
                         [["requested", "authorized", "attempted", "completed", "verified"]])
        # The page cannot be read back: only the paste's delivery was checked.
        self.assertEqual({event["verify_level"] for event in gateway.effects.events
                          if event["owner"] == "page" and event["event"] == "verified"}, {"delivered"})

    def test_a_restricted_mode_clicks_and_types_nothing_and_is_recorded(self):
        # GATE-2's F-2: before the gateway the page draft clicked and typed here (it has no mode check of its own).
        for mode, words in (({"read_only": True}, phrases.READ_ONLY), ({"dry_run": True}, "I would write in Claude.")):
            with self.subTest(mode=mode):
                desk, draft, gateway = self._draft(**mode)
                self.assertEqual(draft.start_on("claude").said, words)
                draft.drafting, draft.site, draft.window_id = True, draft.site, desk.wid
                self.assertEqual(draft.insert("hello there").said, words)
                self.assertEqual((desk.clicks, desk.pastes, desk.keys), ([], [], []))
                self.assertEqual([event for event, _capability, _reason in _owned(gateway, "page")],
                                 ["requested", "denied", "requested", "denied"])

    def test_an_attempted_that_cannot_be_written_types_nothing(self):
        folder = _folder(self)
        desk, draft, gateway = self._draft(effects=authgate.EffectLog(folder / authgate.EFFECTS_FILE))
        draft.start_on("claude")
        gateway.effects._sync = _broken
        self.assertEqual(draft.insert("hello there").said, authgate.UNRECORDED)
        self.assertEqual(desk.pastes, [])



class NotesRefusalTests(unittest.TestCase):
    """GATE-2 fix round 2, the auth re-check's N-1: "apply the notes" in read-only mode or a dry run is decided by the
    gateway first, on the typing phrase's own pair ("writer" for Mousepad, else "page"), so the refusal is recorded;
    its words are unchanged."""

    def test_read_only_and_dry_run_record_the_typing_they_refuse(self):
        from tests.gateways import memory_log
        from tests.test_m1 import Desk
        from voice_os.cancel import CancelToken
        from voice_os.ptt import Actor

        for mode, site, said, owner, reason in (
                ({"read_only": True}, "", "Read only mode will not type the notes.", "page", "read_only"),
                ({"dry_run": True}, "mousepad", "I would type the notes into Mousepad. I would not press Enter.",
                 "writer", "dry_run")):
            with self.subTest(mode=mode):
                actor = Actor(Desk(), CancelToken(), effects=memory_log(), **mode)
                actor.ideas.append("one")
                actor.session = "ideas"
                actor.site_mode = site
                self.assertEqual(actor.accept("apply the notes"), said)
                self.assertEqual([(event["owner"], event["event"], event["reason"])
                                  for event in actor.gateway.effects.events if event["capability"] == "type_text"],
                                 [(owner, "requested", "ok"), (owner, "denied", reason)])


if __name__ == "__main__":
    unittest.main()
