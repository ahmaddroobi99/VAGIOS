"""GATE-3, A9 (RFC-01 BC-6, BC-7; Ahmad's D3): the effect guard enforced, every kind.

D3's eight requirements, each tested here:
1. default deny: a primitive raises Unauthorised outside Gateway.executing, before its effect;
2. explicit capability ownership: the grant held names its owner and capability, and permits only its own kinds;
3. a valid authorisation context: a forged, used, expired, revoked or stopped grant lets nothing act;
4. approval bound to its target: a spoken approval for one action does not let another act;
5. compatibility with the effect declaration: a kind the grant does not declare is refused, and a scope wider than it
   declares is refused before anything runs;
6. cancellation propagates: Stop inside the block refuses the next effect as Stop (Stopped), a revocation part way
   (BC-12);
7. the audit record is persisted before execution: with no ``attempted``, no effect;
8. failures are reported consistently: Unauthorised, recorded ``failed`` ``interrupted``, said with PART_WAY.
Also: no alternate path (a direct call of an acting function), and a capability's thread started without copy_context
loses its grant (BC-7).

Fakes only: every primitive's effect below the guard is patched and asserted not reached; nothing runs on the desktop,
the network or a provider.
"""

from __future__ import annotations

import contextvars
import dataclasses
import subprocess
import threading
import unittest
from unittest import mock

from tests.gateways import memory_gateway
from voice_os import authgate, authz
from voice_os.authz import AuthorisationRequest


def _request(**changes: object) -> AuthorisationRequest:
    fields: dict[str, object] = {
        "owner": "runtime", "capability": "open_app", "tier": 0, "tier_source": "registry", "arguments": {},
        "summary": "open it", "seconds": 15.0, "read_only": False, "dry_run": False,
        "effects": frozenset({"pointer"})}
    fields.update(changes)
    return AuthorisationRequest(**fields)  # type: ignore[arg-type]


def _gateway(**options: object):
    return memory_gateway(registry_tier=lambda _name: 0, **options)


def _desktop():
    from voice_os.desktop import Desktop
    from voice_os.motion import MotionSettings

    return Desktop(motion=MotionSettings(animate=False))


class EveryKindTests(unittest.TestCase):
    def test_every_kind_is_enforced_and_its_mode_is_pinned(self):
        self.assertEqual(dict(authgate.MODES), {kind: "enforce" for kind in authz.EFFECT_KINDS})
        self.assertEqual(authgate.MODE, "enforce")

    def test_1_default_deny_every_primitive_s_check_refuses_outside_a_grant(self):
        for where, kinds in authgate.PRIMITIVES.items():
            for kind in kinds:
                with self.subTest(where=where, kind=kind):
                    if where in authgate.EXEMPT:
                        authgate.require(kind, where)  # Stop's key release, after every grant was removed
                        continue
                    with self.assertRaises(authgate.Unauthorised):
                        authgate.require(kind, where)

    def test_1_default_deny_before_the_effect_itself(self):
        # One real primitive of each kind, called outside a grant: it raises before what it would have done.
        from voice_os import a11y, filejournal, lifecycle, llm, procctl, sites, webresults
        from voice_os.assistant import _create

        desk = _desktop()
        node = mock.Mock()
        cases = {
            "keys": lambda: desk.key("ctrl+v"),
            "pointer": lambda: desk.click(10, 10),
            "type": lambda: desk.type_text("words"),
            "clipboard": lambda: desk.set_clipboard_text("words"),
            "spawn": lambda: sites._spawn(("firefox", "https://example.org")),
            "spawn (power)": lambda: lifecycle.start_power("shutdown"),
            "signal": lambda: procctl.send_signal(4242, 15, 1),
            "file_write": lambda: filejournal.move_noreplace(3, "a", 3, "b"),
            "network": lambda: webresults.fetch_text("https://example.org"),
            "cloud_send": lambda: _create(node),
            "type (AT-SPI)": lambda: a11y.set_text_contents(node, "words"),
            "cloud_send (provider)": lambda: llm.CloudModel(llm.PROVIDERS[0], environ={}, opener=node)._ask_model(
                "m", "k", [], 10),
        }
        with mock.patch("subprocess.run") as ran, mock.patch("subprocess.Popen") as started, \
                mock.patch("os.pidfd_open") as opened, mock.patch.object(filejournal, "_renameat2") as renamed, \
                mock.patch("urllib.request.urlopen") as fetched:
            for kind, call in cases.items():
                with self.subTest(kind=kind), self.assertRaises(authgate.Unauthorised):
                    call()
        for effect in (ran, started, opened, renamed, fetched):
            effect.assert_not_called()
        self.assertEqual(node.mock_calls, [])  # no AT-SPI call, no SDK call, no provider request

    def test_2_the_grant_held_names_its_owner_and_capability_and_permits_only_its_kinds(self):
        gateway = _gateway()
        grant = gateway.authorise(_request()).grant
        with gateway.executing(grant):
            held, kinds = authgate.current()  # type: ignore[misc]
            self.assertEqual((held.owner, held.scope.capability, kinds), ("runtime", "open_app", frozenset({"pointer"})))
            authgate.require("pointer", "desktop.Desktop.click")
            with self.assertRaises(authgate.Unauthorised):
                authgate.require("keys", "desktop.Desktop.key")

    def test_3_a_forged_used_expired_revoked_or_stopped_grant_lets_nothing_act(self):
        clock = [0.0]
        for case in ("forged", "used", "expired", "revoked", "stopped"):
            with self.subTest(case=case):
                gateway = _gateway(clock=lambda: clock[0])
                grant = gateway.authorise(_request()).grant
                if case == "forged":
                    grant = dataclasses.replace(grant)
                elif case == "used":
                    with gateway.executing(grant):
                        pass
                elif case == "expired":
                    clock[0] += 3600.0
                elif case == "revoked":
                    gateway.revoke(capability="open_app")
                else:
                    gateway.stop()
                ran = []
                with self.assertRaises(authgate.Refused):
                    with gateway.executing(grant):
                        ran.append("acted")
                self.assertEqual(ran, [])
                clock[0] = 0.0

    def test_4_an_approval_is_bound_to_its_action(self):
        gateway = _gateway()
        decision = gateway.authorise(_request(tier=2, arguments={"target": "a"}))
        self.assertIsNotNone(decision.request)
        refused = gateway.confirm(decision, "approve", {"target": "b"}, 2, "open_app")
        self.assertIsInstance(refused, authz.Refusal)
        with self.assertRaises(authgate.Unauthorised):
            authgate.require("pointer", "desktop.Desktop.click")  # nothing was granted: nothing may act

    def test_5_a_kind_not_declared_is_refused_and_a_wider_scope_runs_nothing(self):
        gateway = _gateway()
        grant = gateway.authorise(_request()).grant
        with self.assertRaises(authgate.Unauthorised), gateway.executing(grant, frozenset({"pointer", "keys"})):
            self.fail("ran with a scope wider than the grant declares")
        grant = gateway.authorise(_request()).grant
        with self.assertRaises(authgate.Unauthorised), gateway.executing(grant):
            authgate.require("spawn", "sites._spawn")

    def test_6_stop_inside_the_block_refuses_the_next_effect_as_stop_and_a_revocation_part_way(self):
        for name, end, refused, part_way, last in (
                ("stop", lambda gateway: gateway.stop(), authgate.Stopped, False, ("cancelled", "stopped")),
                ("revoke", lambda gateway: gateway.revoke(capability="open_app"), authgate.Unauthorised, True,
                 ("failed", "interrupted"))):
            with self.subTest(end=name):
                gateway = _gateway()
                grant = gateway.authorise(_request()).grant
                with self.assertRaises(authgate.Refused) as raised, gateway.executing(grant):
                    authgate.require("pointer", "desktop.Desktop.click")
                    end(gateway)
                    authgate.require("pointer", "desktop.Desktop.click")
                self.assertIs(type(raised.exception), refused)
                self.assertIs(raised.exception.part_way, part_way)
                events = [(event["event"], event["reason"]) for event in gateway.effects.events
                          if event.get("grant_id") == grant.grant_id]
                self.assertEqual(events[-1], last)

    def test_7_with_no_attempted_record_nothing_acts(self):
        gateway = _gateway(effects=authgate.EffectLog(None))  # a log that cannot keep a durable record
        grant = gateway.authorise(_request()).grant
        reached = []
        with mock.patch("subprocess.run", side_effect=lambda *a, **k: reached.append(a)):
            with self.assertRaises(authgate.Refused):
                with gateway.executing(grant):
                    _desktop().click(1, 1)
        self.assertEqual(reached, [])

    def test_8_a_step_that_reaches_an_undeclared_effect_fails_part_way_with_the_usual_words(self):
        from tests.faults import FAKE_CONTRACT
        from tests.test_m1 import Desk
        from tests.test_m2 import step
        from voice_os.cancel import CancelToken
        from voice_os.contracts import Capability
        from voice_os.runtime import Runtime
        from voice_os.task import Task

        desk = _desktop()

        def run(_arguments, _ctx):
            desk.key("ctrl+w")  # a key the capability does not declare
            return "Closed."

        capability = Capability("inspect_active_window", 0, 5.0, 0, True, frozenset(), run,
                                lambda *_: (True, "closed"), **{**FAKE_CONTRACT, "effects": frozenset({"pointer"})})
        gateway = memory_gateway()
        runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": capability}, gateway=gateway)
        with mock.patch("subprocess.run") as ran:
            said = runtime.execute(Task("t", "Close it.", 0, [step("inspect_active_window", {})]))
        ran.assert_not_called()
        self.assertEqual(said, authgate.PART_WAY)
        self.assertIn(("failed", "interrupted"), [(event["event"], event["reason"]) for event in gateway.effects.events])


class ThreadTests(unittest.TestCase):
    def test_bc7_a_thread_started_without_copy_context_loses_the_grant(self):
        gateway = _gateway()
        grant = gateway.authorise(_request()).grant
        seen: list[object] = []

        def act() -> None:
            try:
                authgate.require("pointer", "desktop.Desktop.click")
                seen.append("acted")
            except authgate.Unauthorised:
                seen.append("refused")

        with gateway.executing(grant):
            bare = threading.Thread(target=act)
            bare.start()
            bare.join()
            copied = threading.Thread(target=contextvars.copy_context().run, args=(act,))
            copied.start()
            copied.join()
        self.assertEqual(seen, ["refused", "acted"])


class AlternatePathTests(unittest.TestCase):
    """A direct call of an acting function outside Gateway.executing raises before any effect."""

    def test_the_installer_a_desktop_effect_a_signal_and_a_file_move_called_directly(self):
        from voice_os import filejournal, procctl
        from voice_os.extension import ExtensionInstaller

        installer = ExtensionInstaller.__new__(ExtensionInstaller)
        with mock.patch("subprocess.Popen") as started, mock.patch("subprocess.run") as ran, \
                mock.patch("os.pidfd_open") as opened, mock.patch.object(filejournal, "_renameat2") as renamed:
            for name, call in (("install_addon", lambda: installer._open()),
                               ("a key", lambda: _desktop().key("Return")),
                               ("a signal", lambda: procctl.send_signal(4242, 9, 1)),
                               ("a file move", lambda: filejournal.move_noreplace(3, "a", 3, "b"))):
                with self.subTest(path=name), self.assertRaises(authgate.Unauthorised):
                    call()
        for effect in (started, ran, opened, renamed):
            effect.assert_not_called()



class InstallerEffectsTests(unittest.TestCase):
    """Guard readiness (b): the real add-on installer (extension.ExtensionInstaller.install_addon), run from its start
    to the add-on installed against fake primitives under enforce, inside the spoken tier-3 grant of install_extension:
    every kind it uses is one the capability declares, so its approved step is not refused part way."""

    def test_the_real_installer_uses_only_kinds_install_extension_declares(self):
        import json
        import os
        import shutil
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace

        from tests.test_addon_store import install_grant
        from voice_os import extension
        from voice_os.amo import Addon
        from voice_os.screen import Shot, Word

        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "debug").mkdir()
        profile = folder / "firefox-test"
        page = "https://addons.mozilla.org/en-US/firefox/addon/ublock-origin/"
        addon = Addon("uBlock Origin", "ublock-origin", "uBlock0@raymondhill.net", page, "", "Raymond Hill")
        wid, pid = 7, 4242
        used: list[str] = []

        def word(text: str, left: int, top: int) -> Word:
            return Word(text, left, top, 40, 20, 90, (1, 1, top))

        class Desk:
            """The desktop's primitives as they are guarded (authgate.PRIMITIVES), with nothing under them."""

            launched = False
            clipboard = "what was on the clipboard"

            def _primitive(self, name: str) -> None:
                where = f"desktop.Desktop.{name}"
                for kind in authgate.PRIMITIVES[where]:
                    authgate.require(kind, where)
                used.append(name)

            # Reads (tier 0, not the guard's).
            def firefox_windows(self): return [wid] if Desk.launched else []
            def title(self, _wid): return "uBlock Origin – Get this Extension for Firefox (en-US) – Add-ons for Firefox"
            def area(self, _wid): return 1280 * 820
            def pid(self, _wid): return pid
            def geometry(self, _wid): return (40, 30, 1280, 820)
            def active_window(self): return SimpleNamespace(id=wid)
            def windows_by_class(self, _name): return [wid]
            def save_clipboard(self): return self.clipboard
            def clipboard_text(self): return self.clipboard

            # Effects.
            def resize(self, *_args): self._primitive("resize")
            def move(self, *_args): self._primitive("move")
            def activate(self, *_args): self._primitive("activate")
            def click(self, *_args): self._primitive("click")
            def type_text(self, _text): self._primitive("type_text")

            def click_word(self, _wid, pressed):
                self._primitive("click_word")
                if pressed.top == 300:  # the page's Add to Firefox: Firefox installs it, as its prompt would
                    (profile / "extensions.json").write_text(json.dumps(
                        {"addons": [{"id": addon.guid, "type": "extension"}]}), encoding="utf-8")

            def key(self, combo):
                self._primitive("key")
                if combo == "ctrl+Insert":  # Firefox's copy of the address bar
                    self.clipboard = page

            def set_clipboard_text(self, text):
                self._primitive("set_clipboard_text")
                self.clipboard = text

            def restore_clipboard(self, previous):
                self._primitive("restore_clipboard")
                self.clipboard = previous

        class Screen:
            def words(self, _wid):
                return [word("Search", 100, 100), word("for", 150, 100), word("add-ons", 190, 100),
                        word("Okay", 300, 200)]

            def shot(self, _wid):
                return Shot([word("Add", 500, 300), word("to", 545, 300), word("Firefox", 570, 300)], b"")

        def started(*_args, **_kwargs):
            Desk.launched = True
            if not profile.is_dir():
                os.mkdir(profile, 0o700)
            os.symlink(f"127.0.0.1:+{pid}", profile / "lock")
            return SimpleNamespace(pid=pid, poll=lambda: None)

        installer = extension.ExtensionInstaller(Desk(), Screen(), lambda _text: None, profile=str(profile))  # type: ignore[arg-type]
        with mock.patch.object(extension, "PROFILE_ROOT", folder), mock.patch.object(extension, "DEBUG", folder / "debug"), \
                mock.patch.object(extension.subprocess, "Popen", side_effect=started), \
                mock.patch.object(extension, "is_daily_firefox_pid", return_value=False), \
                mock.patch.object(extension, "_same_process_tree", return_value=True), \
                mock.patch("voice_os.extension.time.sleep"), mock.patch.object(authgate, "LIMIT", "enforce"), \
                mock.patch.object(extension.os, "getpgid", side_effect=lambda found: found), \
                mock.patch.object(extension.os, "killpg") as killed, \
                install_grant():  # the spoken grant of an approved install_extension step, its declared effects
            # C4 of the review of 2026-11-27: should the install fail, _stop_ours would signal the fake Firefox's
            # process group; pid 4242 is no process of this test's, so that signal is caught here, never sent.
            said = installer.install_addon(addon)
        killed.assert_not_called()
        self.assertEqual(said, "uBlock Origin is installed.")
        # It went through every stage: the window placed, the search typed, the address read through the clipboard,
        # Add to Firefox pressed, the done prompt dismissed.
        for name in ("resize", "activate", "type_text", "key", "set_clipboard_text", "restore_clipboard", "click_word"):
            self.assertIn(name, used)


class ExpiryTests(unittest.TestCase):
    """C1 of the review of 2026-11-27 (guard readiness (a), D11): a consented send names no lifetime, so its grant expires
    GRACE after it is made, yet its block rightly runs longer (a model that times out after llm.CLOUD_TIMEOUT, then the
    next model of the chain, in the same send). Under enforce the next model is still asked. Fake openers: nothing
    leaves the machine (as tests/test_consent_fixes.py's StopTests)."""

    def test_a_consented_send_still_asks_the_next_model_after_a_long_timeout(self):
        from pathlib import Path

        from tests.test_authgate import _folder
        from tests.test_browse import BrowserDesk
        from tests.test_consent_fixes import _Resp, _settings
        from tests.test_controls import _actor
        from voice_os import consent
        from voice_os.llm import CLOUD_TIMEOUT, PROVIDERS, CloudModel, ModelChain

        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        now = [1000.0]
        actor.gateway.clock = lambda: now[0]
        asked: list[str] = []

        def first(_request: object, timeout: float) -> _Resp:
            asked.append("groq")
            now[0] += CLOUD_TIMEOUT  # the first provider timed out after its whole timeout
            raise TimeoutError("timed out")

        def second(_request: object, timeout: float) -> _Resp:
            asked.append("gemini")
            return _Resp("Lima.")

        by = {provider.name: provider for provider in PROVIDERS}
        env = {"GROQ_API_KEY": "k1", "GEMINI_API_KEY": "k2"}
        chain = ModelChain([CloudModel(by["groq"], environ=env, key_file=Path("/nonexistent"), opener=first, usage=None),
                            CloudModel(by["gemini"], environ=env, key_file=Path("/nonexistent"), opener=second,
                                       usage=None)])
        self.assertGreater(CLOUD_TIMEOUT, authgate.GRACE)  # the send outlives its grant's expiry
        with _settings(), mock.patch.object(authgate, "LIMIT", "enforce"):
            answer = consent.gated(actor, chain, "answer_question", None).ask("what is the capital of peru")
        self.assertEqual(asked, ["groq", "gemini"])
        self.assertEqual(answer.text, "Lima.")
        events = [event["event"] for event in actor.gateway.effects.read() if event["capability"] == "answer_question"]
        self.assertIn("completed", events)
        self.assertNotIn("failed", events)


class MediaReadTests(unittest.TestCase):
    """The GATE-3 review's finding 4: "what is playing", the volume asked, the actor's "is a video playing" and a
    media capability's check after its grant's block read the player and the volume. Reads are tier 0 and not the
    guard's: they go through media.read_tool, which admits only fixed reads; every change goes through the guarded
    media.run_tool."""

    def test_only_fixed_reads_are_reads(self):
        from voice_os import media

        bus = ["gdbus", "call", "--session", "--dest", "org.mpris.MediaPlayer2.firefox", "--object-path",
               "/org/mpris/MediaPlayer2", "--method"]
        for argv, read in (
                ([*bus, "org.freedesktop.DBus.Properties.Get", "org.mpris.MediaPlayer2.Player", "PlaybackStatus"], True),
                (["gdbus", "call", "--session", "--dest", "org.freedesktop.DBus", "--object-path", "/org/freedesktop/DBus",
                  "--method", "org.freedesktop.DBus.ListNames"], True),
                (["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], True),
                ([*bus, "org.mpris.MediaPlayer2.Player.PlayPause"], False),
                ([*bus, "org.mpris.MediaPlayer2.Player.Seek", "--", "5000000"], False),
                ([*bus, "org.freedesktop.DBus.Properties.Get", "--method", "org.mpris.MediaPlayer2.Player.Stop"], False),
                ([*bus, "org.freedesktop.DBus.Properties.Get", "--", "x"], False),
                (["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.50"], False),
                (["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@", "extra"], False)):
            with self.subTest(argv=argv):
                self.assertIs(media.is_read(argv), read)

    def test_reads_answer_outside_a_grant_and_changes_are_refused_before_they_run(self):
        from voice_os import media

        ran: list[list[str]] = []

        def run(argv, **_options):
            ran.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, "(<'Playing'>,)\n", "")

        with mock.patch("subprocess.run", side_effect=run):
            self.assertEqual(media.Media().status("org.mpris.MediaPlayer2.firefox"), "Playing")
            self.assertIsNone(media.Volume().read())  # answered, read as no level
            reads = len(ran)
            with self.assertRaises(authgate.Unauthorised):
                media.Media().call("org.mpris.MediaPlayer2.firefox", "PlayPause")
            with self.assertRaises(authgate.Unauthorised):
                media.Volume().set_percent(50)
            with self.assertRaises(authgate.Unauthorised):
                media.read_tool(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1"])  # not a read: the guarded way
        self.assertEqual(reads, 2)
        self.assertEqual(len(ran), reads)  # no change ran

    def test_a_read_and_a_change_make_their_program_call_through_one_helper(self):
        """The architecture review's R13: read_tool and run_tool share one private program call, so a read and a
        change answer alike for every outcome; only run_tool asks the guard first."""
        from tests.grants import granted
        from voice_os import media

        read = ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"]
        change = ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.50"]
        outcomes = (
            ("answered", subprocess.CompletedProcess(read, 0, "Volume: 0.40\n", ""), "Volume: 0.40\n"),
            ("failed", subprocess.CompletedProcess(read, 1, "partial\n", "no sink"), None),
            ("missing", FileNotFoundError("wpctl"), None),
            ("hung", subprocess.TimeoutExpired("wpctl", 3), None))
        for label, outcome, expected in outcomes:
            calls: list[tuple[list[str], dict[str, object]]] = []

            def run(argv, outcome=outcome, calls=calls, **options):
                calls.append((list(argv), options))
                if isinstance(outcome, BaseException):
                    raise outcome
                return outcome

            with self.subTest(outcome=label), mock.patch("subprocess.run", side_effect=run):
                self.assertEqual(media.read_tool(read), expected)
                with granted("spawn"):
                    self.assertEqual(media.run_tool(change), expected)
                self.assertEqual([argv for argv, _ in calls], [read, change])
                self.assertEqual(calls[0][1], calls[1][1])
                self.assertEqual(calls[0][1], {"capture_output": True, "text": True, "timeout": 3, "check": False})

        helped: list[list[str]] = []
        with mock.patch.object(media, "_output", side_effect=lambda argv: helped.append(list(argv)) or "out"):
            self.assertEqual(media.read_tool(read), "out")
            with granted("spawn"):
                self.assertEqual(media.run_tool(change), "out")
            with self.assertRaises(authgate.Unauthorised):
                media.run_tool(change)  # the guard is asked before the helper
        self.assertEqual(helped, [read, change])


if __name__ == "__main__":
    unittest.main()
