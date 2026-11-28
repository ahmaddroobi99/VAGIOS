"""The capability contract (Phase 8 roadmap task 2; REQ-P8-006.2; findings idempotent-default-true and
capability-model-split; critic C3).

Every capability Voice OS can run, the registry's own and every pack's, states five things with no default: whether
running it twice leaves the same state as once (idempotent), how well its check can see that it worked
(verify_level), how it acts (method), what should be true afterwards (expects) and what it acts on (target_kind). A
tier 3 step is never idempotent, only an idempotent step of tier 0 or 1 may be retried, and a step that opens a new
tab, closes a window, sends, writes or starts a job is not idempotent. A plan's ActionSpec takes these fields from the
capability it runs.
"""

from __future__ import annotations

import dataclasses
import re
import unittest

from tests.gateways import memory_gateway, memory_log  # noqa: F401
from tests.test_autonomy import Scripted, _plan
from tests.test_engine import Runs
from voice_os import packs
from voice_os.autopilot import Autopilot
from voice_os.contracts import METHODS, TARGET_KINDS, VERIFY_LEVELS, ActionSpec
from voice_os.installcap import INSTALL_EXTENSION
from voice_os.registry import CAPABILITIES, Capability, tier_for
from voice_os.runtime import Runtime
from voice_os.cancel import CancelToken
from voice_os.task import Task
from tests.test_m2 import step

CONTRACT = ("idempotent", "verify_level", "method", "expects", "target_kind", "effects", "category", "rollback",
            "reversible")


def _all() -> dict[str, Capability]:
    return {**CAPABILITIES, INSTALL_EXTENSION.name: INSTALL_EXTENSION}


# Each step whose flag the removed default (idempotent=True) had set, and that is not idempotent, with why. This is a
# change in behaviour: after a failure that looks passing the autopilot no longer runs it once more by itself, and a
# replan may not run it again once it ran (voice_os.autopilot).
NOW_NOT_IDEMPOTENT = {
    "search_web": "opens a new tab each time (sites.open_https reuse=False)",
    "search_github": "opens a new tab each time",
    "search_maps": "opens a new tab each time",
    "search_site": "opens a new tab each time",
    "open_library": "opens a new tab each time",
    "open_section": "opens a new tab each time",
    "search_research": "opens a new tab each time",
    "search_docs": "opens a new tab each time",
    "page_control": "opens or closes a tab, or goes one page further back or forward, each time",
    "pick_result": "opens the result's page each time",
    "find_on_page": "moves to the next match each time",
    "media_control": "next and previous move one video further each time",
    "media_seek": "moves the position by the seconds again each time",
    "set_volume": "louder and quieter change the volume again each time",
    "nudge_pointer": "moves the pointer again each time",
    "window_control": "after minimizing, the window in use is another one, and it would be minimized next",
    "close_window": "closes a window",
    "explain_with_claude": "sends the project's files to the Claude API each time",
    "open_option": "its tier rises to 3 by the item's label (a delete or publish), and tier 3 is never repeated",
    "open_folder_for": "opens another file manager window each time",
    "open_here": "opens another file manager window each time",
}
# Steps that open a new tab, close a window, send, write or start a job (the roadmap's rule), each by name.
OPENS_A_TAB = ("search_web", "search_github", "search_maps", "search_site", "open_library", "open_section",
               "search_research", "search_docs", "search_web_site", "open_web_place", "page_control", "pick_result")
CLOSES = ("close_window", "page_control", "stop_app", "force_stop_app", "restart_app")
SENDS = ("send_message", "submit_form", "explain_with_claude", "start_agent_job", "start_agent_pipeline",
         "install_option", "install_extension")
WRITES = ("save_summary_file", "create_folder", "create_file", "move_download", "move_back", "project_summary",
          "apply_change", "undo_change", "organize_files", "move_files", "rename_files", "undo_files", "save_report",
          "propose_change", "propose_fix", "propose_tests", "forget_last", "clear_task_context", "set_editor_setting",
          "undo_editor_setting", "set_os_setting", "undo_os_setting")
STARTS = ("run_tests", "run_command", "start_agent_job", "start_agent_pipeline", "open_installed_app",
          "open_coding_agent", "open_folder", "open_desktop_folder", "open_folder_for", "open_here", "restart_app",
          "open_extension_page")
# Capabilities whose tier the arguments can raise to 3 (registry.tier_for), with arguments that do.
RAISED_TO_THREE = {
    "click_control": {"label": "send", "index": "only"},
    "press_keys": {"keys": "Return", "times": "1", "wid": "7", "class": "navigator firefox", "title": "Chat"},
    "click_hint": {"label": "send", "number": "2", "place": "10,20", "window": "7"},
    "open_option": {"option": "it", "kind": "item", "name": "delete all", "window": "7"},
}


class ContractTests(unittest.TestCase):
    def test_packs_register_the_same_capability_including_callbacks(self):
        for name, packed in packs.capabilities().items():
            with self.subTest(capability=name):
                self.assertIs(CAPABILITIES[name], packed)

    def test_validation_and_tiering_use_the_registered_contract(self):
        from voice_os.registry import validate

        original = CAPABILITIES["list_desktop"]
        changed = dataclasses.replace(original, valid=lambda args: False, tier_of=lambda args: 3)
        self.assertIsNotNone(validate(changed, {}))
        self.assertEqual(tier_for(changed.name, {}, {changed.name: changed}), 3)

    def test_every_capability_states_its_whole_contract(self):
        capabilities = _all()
        self.assertEqual(len(capabilities), 161, "the registry's 75, the packs' 85 and the add-on install")
        for name, capability in capabilities.items():
            with self.subTest(capability=name):
                self.assertIsInstance(capability.idempotent, bool)
                self.assertIn(capability.verify_level, VERIFY_LEVELS)
                self.assertIn(capability.method, METHODS)
                self.assertIn(capability.target_kind, TARGET_KINDS)
                self.assertRegex(capability.expects, r"^[A-Z].{8,200}\.$")
                for named in re.findall(r"\{([a-z0-9_]+)\}", capability.expects):
                    self.assertIn(named, capability.arguments)
                self.assertTrue(1.0 <= capability.timeout_s <= 920.0, capability.timeout_s)

    def test_tier_three_is_never_idempotent_and_only_repeatable_low_tier_steps_are_retried(self):
        for name, capability in _all().items():
            with self.subTest(capability=name):
                if capability.tier >= 3:
                    self.assertFalse(capability.idempotent)
                if capability.retry_limit > 0:
                    self.assertTrue(capability.idempotent and capability.tier <= 1)
        for name, arguments in RAISED_TO_THREE.items():
            with self.subTest(raised=name):
                self.assertEqual(tier_for(name, arguments, CAPABILITIES), 3)
                self.assertFalse(CAPABILITIES[name].idempotent)

    def test_steps_that_open_a_tab_close_send_write_or_start_are_not_idempotent(self):
        capabilities = _all()
        for group in (OPENS_A_TAB, CLOSES, SENDS, WRITES, STARTS):
            for name in group:
                with self.subTest(capability=name):
                    self.assertFalse(capabilities[name].idempotent)

    def test_each_idempotence_change_is_deliberate(self):
        for name, why in NOW_NOT_IDEMPOTENT.items():
            with self.subTest(capability=name, why=why):
                self.assertFalse(CAPABILITIES[name].idempotent)

    def test_no_contract_field_has_a_default(self):
        for kind in (Capability, packs.PackCapability):
            given = {item.name: item for item in dataclasses.fields(kind)}
            for name in CONTRACT:
                with self.subTest(kind=kind.__name__, field=name):
                    self.assertIs(given[name].default, dataclasses.MISSING)
                    self.assertIs(given[name].default_factory, dataclasses.MISSING)
        whole = dataclasses.asdict(CAPABILITIES["list_windows"]) | {"run": CAPABILITIES["list_windows"].run,
                                                                     "verify": CAPABILITIES["list_windows"].verify}
        for name in CONTRACT:
            with self.subTest(left_out=name), self.assertRaises(TypeError):
                Capability(**{key: value for key, value in whole.items() if key != name})

    def test_an_entry_that_breaks_the_contract_cannot_be_made(self):
        base = CAPABILITIES["list_windows"]
        for change in ({"tier": 3, "idempotent": True}, {"retry_limit": 1, "idempotent": False},
                       {"retry_limit": 1, "tier": 2}, {"method": "shell"}, {"verify_level": "hoped"},
                       {"target_kind": "anything"}, {"expects": ""}, {"expects": "The {window} is listed."},
                       {"idempotent": "yes"}, {"effects": frozenset({"telepathy"})}, {"effects": {"keys"}},
                       {"effects": ("keys",)}, {"category": "games"}, {"reversible": "maybe"},
                       {"rollback": "Undo It"}, {"rollback": None}, {"effects": frozenset(), "reversible": "no"},
                       {"effects": frozenset({"file_write"}), "reversible": "no", "rollback": "undo_files"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                dataclasses.replace(base, **change)
        packed = packs.capabilities()["list_desktop"]
        with self.assertRaises(ValueError):
            dataclasses.replace(packed, tier=3, idempotent=True)

    def test_every_pack_capability_reaches_the_registry_with_its_contract(self):
        for name, packed in packs.capabilities().items():
            with self.subTest(capability=name):
                registered = CAPABILITIES[name]
                self.assertEqual([getattr(registered, field) for field in CONTRACT],
                                 [getattr(packed, field) for field in CONTRACT])


class SpecContractTests(unittest.TestCase):
    def test_a_planned_step_takes_its_contract_from_the_capability_it_runs(self):
        runtime = Runtime(None, CancelToken(), gateway=memory_gateway())
        for phrase, name in (("search the web for kalman filters", "search_web"), ("what windows are open",
                                                                                     "list_windows")):
            with self.subTest(phrase=phrase):
                spec = runtime.spec_for(phrase)
                assert isinstance(spec, ActionSpec)
                capability = CAPABILITIES[name]
                self.assertEqual((spec.capability, spec.idempotent, spec.retry_limit, spec.timeout_s, spec.method,
                                  spec.verify_level, spec.target.kind),
                                 (name, capability.idempotent, capability.retry_limit, capability.timeout_s,
                                  capability.method, capability.verify_level, capability.target_kind))
        searched = runtime.spec_for("search the web for kalman filters")
        assert isinstance(searched, ActionSpec)
        self.assertEqual(searched.expects, "A DuckDuckGo results page for kalman filters is in front.")

    def test_a_spec_with_a_contract_value_outside_the_closed_sets_cannot_be_made(self):
        spec = Runtime(None, CancelToken(), gateway=memory_gateway()).spec_for("what windows are open")
        assert isinstance(spec, ActionSpec)
        for change in ({"method": "shell"}, {"verify_level": "hoped"}, {"tier": 3, "approval": "approve submit"},
                       {"retry_limit": 1, "idempotent": False}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                dataclasses.replace(spec, **change)

    def test_the_digest_covers_how_the_step_is_carried_out_and_checked(self):
        spec = Runtime(None, CancelToken(), gateway=memory_gateway()).spec_for("what windows are open")
        assert isinstance(spec, ActionSpec)
        for change in ({"method": "click"}, {"verify_level": "effect"}):
            with self.subTest(change=change):
                self.assertNotEqual(dataclasses.replace(spec, **change).digest(), spec.digest())
                self.assertEqual(ActionSpec.from_json({**spec.to_json(), **change}),
                                 "it was changed after it was stored")


class BehaviourTests(unittest.TestCase):
    """What the idempotence changes do: the autopilot runs a repeatable step once more after a failure that looks
    passing, and a step that opens a new tab each time is not run again by itself (it may have opened one)."""

    GOAL = "search the web for kalman filters and tell me what windows are open"

    def test_actor_only_phrases_cannot_bypass_the_contract_inside_a_plan(self):
        from voice_os.stepcheck import check_step
        from voice_os.runtime import plan
        from tests.test_controls import _actor
        from tests.test_dictation import Desk

        for phrase in ("start dictation", "write a poem about mountains", "what time is it"):
            self.assertIsInstance(check_step({"do": phrase}, plan), str)
        actor = _actor(Desk())
        tiers, specs, problem = actor.orchestrator.validate(["start dictation", "what windows are open"])
        self.assertIn("registered capability", problem)

    def _plan(self):
        return _plan(["search the web for kalman filters", "tell me what windows are open"],
                     {"part": 1, "do": "search the web for kalman filters"},
                     {"part": 2, "do": "what windows are open"})

    def test_a_search_that_did_not_show_is_not_searched_again_by_itself(self):
        runs = Runs({"search the web for kalman filters": ["fail:Firefox did not take focus."]})
        said = Autopilot(Scripted(self._plan(), {"say": "no plan"}, {"say": "no"}), runs.hooks()).start(self.GOAL)
        self.assertEqual([call for call in runs.calls if "search the web for kalman filters" in call],
                         [["search the web for kalman filters", "what windows are open"]])
        self.assertNotIn("once more", said)

    def test_a_repeatable_step_is_still_tried_once_more(self):
        runs = Runs({"what windows are open": ["fail:Firefox did not take focus.", "ok"]})
        said = Autopilot(Scripted(self._plan()), runs.hooks()).start(self.GOAL)
        self.assertEqual(runs.calls[-1], ["what windows are open"])
        self.assertTrue(said.endswith("checked: 2 parts, 2 steps."), said)

    def test_failed_private_read_does_not_keep_screen_words(self):
        secret = "Meeting with Jane at the oncology clinic"
        capability = dataclasses.replace(CAPABILITIES["read_selection"],
                                         run=lambda args, ctx: secret,
                                         verify=lambda args, ctx, said: (False, secret))
        runtime = Runtime(None, CancelToken(), capabilities={capability.name: capability}, gateway=memory_gateway())
        task = Task("private", "Read the selection.", 0, [step(capability.name, {})])
        self.assertEqual(runtime.execute(task), secret)
        self.assertNotIn(secret, str(runtime.audit.records))
        self.assertFalse(runtime.audit.records[-1]["verified"])

    def test_archive_result_requires_approval_bound_to_its_destination(self):
        from tests.test_bridge_results import BridgeScreen, ClickDesk, _link, results_page
        from tests.test_controls import _actor

        for extension in ("deb", "AppImage", "exe", "zip", "%7Aip"):
            with self.subTest(extension=extension):
                desk = ClickDesk()
                screen = BridgeScreen(desk)
                desk.screen = screen
                page = results_page()
                address = "https://downloads.example.org/tool." + extension
                page["elements"] = [_link("Download this useful application", address, 120)]
                screen.page = page
                actor = _actor(desk, screen=screen)
                said = actor.accept("open the first result")
                self.assertIn("approve submit", said)
                self.assertEqual(desk.points, [])
                self.assertEqual(actor.runtime.pending.risk, 3)
                self.assertEqual(actor.runtime.pending.steps[0].arguments["destination"], address)
                # A replacement at the same result number must not consume this approval.
                page["elements"] = [_link("Download this useful application", "https://downloads.example.org/other.zip", 120)]
                actor.accept("approve submit")
                self.assertEqual(desk.points, [])

    def test_validation_refusal_names_the_bad_argument(self):
        runtime = Runtime(None, CancelToken(), gateway=memory_gateway())
        task = Task("bad", "Search.", 1, [step("search_web", {"query": "unsafe; words"})])
        said = runtime.execute(task)
        self.assertIn("query", said)
        self.assertIn("character", said)
        self.assertFalse(runtime.audit.records[-1]["verified"])


if __name__ == "__main__":
    unittest.main()
