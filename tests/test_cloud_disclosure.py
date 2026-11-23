"""I-1: the person's words and a page's text reach a cloud model only after a question that names the provider and
says what is sent (Ahmad, 2026-11-16: "Ask every time"; docs/gios/phase-c/I1_CLOUD_DISCLOSURE.md).

Six capabilities sent at tier 0 or 1 with no question before the fix: ``choose_option`` and ``open_best`` (the
person's words, and search results while ``cloud_page_text`` is on), ``find_folder`` and ``open_folder_for`` (the
person's words), ``summarize_page`` and ``summarize_it`` (the page's title and text). On a cloud route they now ask
first (voice_os.cloudsend: tier 2, the bound route and what is sent). These tests were written before the fix and
landed as strict expected failures (Ahmad's D8); each failed on the code before it with the request it sent, and
passes now. Three of them pin what must not change. A failed check raises ``Gap`` (unittest's
``failureException`` here), as when they were expected failures.

Every model here is a fake: nothing reaches a network or a paid model.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from tests.grants import with_grant
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_assistant import FakeAssistant
from tests.test_autonomy import Scripted
from tests.test_browse import NOTES, BrowserDesk, BrowserScreen, _browser, sentence
from tests.test_choose import RESULTS, _fast, _web, _world
from tests.test_folderpick import _home
import tests.test_phase7_flow as flow
from tests.test_m1 import Desk
from tests.test_remember import MemoryTestCase
from tests.test_routes import _cloud
from tests.test_schedules import Scheduled
from voice_os import choose as choose_module
from voice_os import pagecontrol
from voice_os.a11y import Field
from voice_os.assistant import Answer
from voice_os.cancel import CancelToken
from voice_os.choose import LIKES
from voice_os.codehelp import MAX_CONTEXT_CHARS, run_summarize_page
from voice_os.controls import goal_line
from voice_os.handsfree import Gate, direct
from voice_os.llm import ModelChain
from voice_os.folderpick import run_find_folder
from voice_os.ptt import Actor
from voice_os.report import AgentSettings
from voice_os.runtime import plan
from voice_os.task import PAGE_SENT, Step, Task, describe

FLASH = "OpenRouter deepseek/deepseek-v4.1-flash"
SUMMARY = "It explains how to install the program."


class Gap(AssertionError):
    """A failed check of this file's own (the expected failure while the tests waited for the fix)."""


class Cloud(FakeAssistant):
    """A cloud provider's stand-in (voice_os.report.is_cloud reads ``cloud``); its label names the provider."""

    label = FLASH
    cloud = True


class Local(FakeAssistant):
    label = "qwen3 on this computer"
    cloud = False


class CloudScripted(Scripted):
    label = FLASH


def _settings(**changes: object) -> mock._patch[object]:
    return mock.patch("voice_os.report.load_settings", return_value=AgentSettings(**changes))  # type: ignore[arg-type]


def _summary(model: object, **actor: object) -> tuple[BrowserDesk, BrowserScreen, Actor]:
    desk, screen, made = _browser(["Install notes"], {"Install notes": NOTES}, agent_model=model, **actor)
    return desk, screen, made


def _sent(model: object) -> str:
    prompts = getattr(model, "prompts", [])
    return f"the cloud model got {len(prompts)} request(s){': ' + repr(prompts[0][:120]) if prompts else ''}"


def _folders(model: object, *, read_only: bool = False) -> tuple[Actor, list[tuple[str, ...]]]:
    """As tests/test_folderpick.py's actor, with the read-only switch."""
    desk = Desk()
    spawned: list[tuple[str, ...]] = []

    def spawn(argv: list[str]) -> None:
        spawned.append(tuple(argv))
        desk.add("thunar", f"{argv[-1].rsplit('/', 1)[-1]} - Thunar")

    actor = Actor(desk, CancelToken(), spawn=spawn, agent_model=model, read_only=read_only, effects=memory_log())
    actor.runtime.home = _home()
    return actor, spawned


class PageSummaryTests(unittest.TestCase):
    """"summarize this page" (summarize_page, tier 0) sends the page's title and up to 6,000 characters of its text."""

    failureException = Gap

    def test_a_cloud_summary_asks_first_naming_the_provider_and_the_page_and_sends_after_approve(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(cloud)
        with _settings(cloud_page_text=True):
            asked = actor.accept("summarize this page")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(cloud)}")
            self.assertIn("OpenRouter", asked)
            self.assertIn("title and text", asked)
            self.assertEqual(cloud.prompts, [])
            self.assertEqual(actor.accept("approve"), f"Install notes. {SUMMARY}")
        self.assertEqual(len(cloud.prompts), 1)
        self.assertIn("Run the installer once.", cloud.prompts[0])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["approval"]), ("summarize_page", 2, "spoken"))

    def test_a_rejected_summary_sends_nothing(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(cloud)
        with _settings(cloud_page_text=True):
            first = actor.accept("summarize this page")
            actor.accept("reject")
        self.assertEqual(cloud.prompts, [], f"said {first!r}; {_sent(cloud)}")

    def test_read_only_mode_sends_no_page_text_to_a_cloud_model(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(cloud, read_only=True)
        with _settings(cloud_page_text=True):
            said = actor.accept("summarize this page")
        self.assertEqual(cloud.prompts, [], f"said {said!r}; {_sent(cloud)}")

    def test_providers_that_changed_after_the_question_get_nothing(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        local = Local(answer=Answer(text="A local summary.", model="qwen3", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(ModelChain([cloud, local]))
        with _settings(cloud_page_text=True):
            asked = actor.accept("summarize this page")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(cloud)}")
            cloud.key = ""  # the key is gone before the answer: the route is not the one asked about
            said = actor.accept("approve")
        self.assertIn("sent nothing", said)
        self.assertEqual((cloud.prompts, local.prompts), ([], []))

    def test_a_page_that_changed_after_the_question_is_not_sent(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        desk, screen, actor = _summary(cloud)
        # The other page has words of its own, so only the binding to the page asked about can keep them here.
        screen.page_words["Bank statement"] = sentence("Account 4417 balance 2,310 dollars", 200, (1, 1, 1))
        with _settings(cloud_page_text=True):
            asked = actor.accept("summarize this page")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(cloud)}")
            desk._show("Bank statement")  # another page in that tab before the answer
            said = actor.accept("approve")
        self.assertIn("changed since you asked", said)
        self.assertEqual(cloud.prompts, [])

    def test_a_summary_run_without_a_bound_route_sends_nothing_to_a_cloud_model(self):
        # Fail closed: a run that no question bound to a cloud route (a direct call) keeps the text on this computer.
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        desk = BrowserDesk(["Notes - Mozilla Firefox"])
        ctx = SimpleNamespace(agent_model=cloud, local_model=None, desktop=desk, notes={}, cancel=CancelToken(),
                              screen=BrowserScreen(desk, {"Notes - Mozilla Firefox": NOTES}))
        with _settings(cloud_page_text=True):
            said = run_summarize_page({}, ctx)
        self.assertEqual(cloud.prompts, [], f"said {said!r}; {_sent(cloud)}")

    def test_a_local_route_summarizes_at_once_and_the_cloud_gets_nothing(self):
        # Unchanged by the fix: the first ready model runs here, so nothing is asked and nothing leaves.
        cloud = Cloud(key="", answer=Answer(text="unused", model="deepseek", stop_reason="end_turn"))
        local = Local(answer=Answer(text=SUMMARY, model="qwen3", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(ModelChain([cloud, local]))
        with _settings(cloud_page_text=True):
            said = actor.accept("summarize this page")
        self.assertEqual(said, f"Install notes. {SUMMARY}")
        self.assertEqual(cloud.prompts, [])
        self.assertIn("Run the installer once.", local.prompts[0])
        self.assertEqual(actor.runtime.audit.records[-1]["tier"], 0)

    def test_with_cloud_page_text_off_nothing_is_sent_and_the_local_model_is_not_asked(self):
        # Unchanged by the fix: no question, no cloud request, and the local model behind the cloud one is not asked
        # either; the page's own key sentences when it has any (this one has none), else why not. A real CloudModel
        # with a fake transport, as tests/test_routes.py:143-155 uses for the same rule through a direct call.
        seen: list[str] = []
        with tempfile.TemporaryDirectory() as folder:
            groq = _cloud("groq", Path(folder) / "usage.jsonl", seen)
            local = Local(answer=Answer(text="A local summary.", model="qwen3", stop_reason="end_turn"))
            _desk, _screen, actor = _summary(ModelChain([groq, local]))
            with _settings(cloud_page_text=False):
                said = actor.accept("summarize this page")
        self.assertEqual(said, "Summarizing needs a language model: sending page text to a cloud model is off in "
                               "config/agent.txt (cloud_page_text). Say read this page instead.")
        self.assertEqual((seen, local.prompts), ([], []))


class RememberedPageTests(MemoryTestCase):
    """"summarize it" (summarize_it, tier 0): the page opened last, while it is in front."""

    failureException = Gap

    def test_summarize_it_asks_first_naming_the_provider_and_the_page(self):
        model = CloudScripted(SUMMARY, cloud=True)
        actor = self.actor(model)
        with _settings(cloud_page_text=True):
            actor.accept("open the second result")
            asked = actor.accept("summarize it")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("OpenRouter", asked)
        self.assertIn("title and text", asked)
        self.assertEqual(model.prompts, [])
        with _settings(cloud_page_text=True):
            said = actor.accept("approve")
        self.assertEqual(said, f"Kalman filter - Wikipedia. {SUMMARY}")
        self.assertEqual(len(model.prompts), 1)
        self.assertIn("Page title: Kalman filter - Wikipedia", model.prompts[0])

    def test_summarize_it_planned_ahead_binds_its_route_before_its_page_check(self):
        # No page was opened, so its own check says so; the route is bound all the same, as a schedule needs.
        model = CloudScripted(SUMMARY, cloud=True)
        actor = self.actor(model)
        with _settings(cloud_page_text=True):
            spec = actor.runtime.spec_for("summarize it")
        assert spec is not None and not isinstance(spec, str)
        self.assertEqual((spec.tier, spec.arguments.get("route"), spec.arguments.get("sends")), (2, FLASH, "page"))


class ChoiceTests(unittest.TestCase):
    """"which one is about …" (choose_option, tier 0) and "open the one about …" (open_best, tier 1) over search
    results in Firefox: the person's words always, and the results while cloud_page_text is on."""

    failureException = Gap

    def test_choosing_among_search_results_asks_first_naming_the_provider_the_words_and_the_results(self):
        model = CloudScripted({"pick": 1, "why": "It explains the basics."}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            asked = actor.accept("which one is about control")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("OpenRouter", asked)
        self.assertIn("words", asked)
        self.assertIn("results", asked)
        self.assertEqual(model.prompts, [])

    def test_the_words_alone_are_asked_about_too(self):
        # With both switches off only the words would go (voice_os.options.choose); they are the person's own.
        model = CloudScripted({"prefer": ["control"], "avoid": []}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=False):
            asked = actor.accept("which one is about control")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("words", asked)
        self.assertNotIn("results", asked)
        self.assertEqual(model.prompts, [])

    def test_only_the_data_the_question_named_is_sent(self):
        # Bound with the approval: the results stay here when the question named only the words, even if the switch
        # that lets them go is turned on before the answer.
        model = CloudScripted({"prefer": ["control"], "avoid": []}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches:
            with _settings(cloud_choice_text=False, cloud_page_text=False):
                asked = actor.accept("which one is about control")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(model)}")
            self.assertNotIn("results", asked)
            with _settings(cloud_choice_text=False, cloud_page_text=True):
                actor.accept("approve")
        self.assertEqual(len(model.prompts), 1)
        for title in RESULTS:
            self.assertNotIn(title, model.prompts[0])

    def test_choose_for_me_names_the_remembered_words_before_it_sends_them(self):
        # "choose for me" plans with no words of its own; it sends what the person said they like earlier.
        model = CloudScripted({"pick": 2, "why": "It explains Kalman filters."}, cloud=True)
        actor, _desk, world, patches = _web(model)
        actor.runtime.notes[LIKES] = "kalman filters"
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            asked = actor.accept("choose for me")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("kalman filters", asked)
        self.assertEqual(model.prompts, [])
        actor.runtime.notes[LIKES] = "pid control"  # said in between: the approval was for the words it named
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            actor.accept("approve")
        self.assertEqual(len(model.prompts), 1)
        self.assertIn("kalman filters", model.prompts[0])
        self.assertNotIn("pid control", model.prompts[0])

    def test_open_the_one_about_asks_first_and_after_approve_sends_once_and_opens(self):
        model = CloudScripted({"pick": 4, "why": "It is about robot arms."}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            asked = actor.accept("open the one about robot arms")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(model)}; opened {world.picks}")
            self.assertEqual((model.prompts, world.picks), ([], []))
            actor.accept("approve")
        # The pick inside open_best is the approved send: the cloud model is asked once, with the results the question
        # named, and the pick opens.
        self.assertEqual(len(model.prompts), 1)
        self.assertIn("Robot arm kinematics - Wikipedia", model.prompts[0])
        self.assertEqual(world.picks, ["Robot arm kinematics - Wikipedia"])

    def test_an_unknown_sends_is_refused_by_the_argument_check(self):
        from voice_os.installcap import browser_capabilities
        from voice_os.registry import validate

        table = browser_capabilities()
        cloud = "deepseek/deepseek-v4.1-flash at OpenRouter"
        self.assertIsNone(validate(table["choose_option"], {"want": "robots", "route": cloud, "sends": "words"}))
        for sends in ("words,bogus", "words,results,options", "everything"):
            with self.subTest(sends=sends):
                self.assertEqual(validate(table["choose_option"], {"want": "robots", "route": cloud, "sends": sends}),
                                 "bad argument")
                self.assertEqual(validate(table["summarize_page"], {"route": cloud, "sends": sends}), "bad argument")

    def test_a_list_goes_only_as_the_bound_sends_names_it(self):
        from voice_os.choose import _bound_list
        from voice_os.options import KIND_FOLDER, KIND_ITEM, KIND_RESULT, KIND_THEME

        cloud = "deepseek/deepseek-v4.1-flash at OpenRouter"
        self.assertTrue(_bound_list({"want": "x"}, KIND_RESULT))  # no binding: only local models are asked
        self.assertFalse(_bound_list({"want": "x", "route": cloud}, KIND_RESULT))  # a cloud route without "sends"
        for kind, named in ((KIND_RESULT, "results"), (KIND_THEME, "themes"), (KIND_FOLDER, "folders"),
                            (KIND_ITEM, "options")):
            with self.subTest(kind=kind):
                self.assertTrue(_bound_list({"route": cloud, "sends": f"words,{named}"}, kind))
                self.assertFalse(_bound_list({"route": cloud, "sends": "words"}, kind))
                other = "options" if named != "options" else "results"
                self.assertFalse(_bound_list({"route": cloud, "sends": f"words,{other}"}, kind))

    def test_open_the_one_about_sends_only_what_its_question_named(self):
        model = CloudScripted({"prefer": ["robot"], "avoid": []}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches:
            with _settings(cloud_choice_text=False, cloud_page_text=False):
                asked = actor.accept("open the one about robot arms")
            self.assertTrue(asked.startswith("Say approve to send your words to "), asked)
            with _settings(cloud_choice_text=False, cloud_page_text=True):
                actor.accept("approve")
        self.assertEqual(len(model.prompts), 1)
        for title in RESULTS:
            self.assertNotIn(title, model.prompts[0])

    def test_a_choice_whose_models_changed_after_the_question_sends_nothing(self):
        model = CloudScripted({"pick": 1, "why": "It explains the basics."}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            asked = actor.accept("which one is about control")
            self.assertTrue(asked.startswith("Say approve to send "), asked)
            model.problem = "no key"  # the provider is gone before the answer
            said = actor.accept("approve")
        self.assertIn("sent nothing", said)
        self.assertEqual(model.prompts, [])

    def test_the_color_theme_picker_says_every_installed_theme_goes_and_only_then_sends_it(self):
        themes = [("Abyss", "dark"), ("Bluloco Light", "light"), ("Dark 2026", "dark"), ("Light 2026", "light"),
                  ("Tomorrow Night Blue", "dark")]
        for shared in (True, False):
            model = CloudScripted({"pick": 5, "why": "Deep blue."} if shared else {"prefer": ["blue"], "avoid": []},
                                  cloud=True)
            actor, desk, world = _world(model)
            # Three rows drawn; Tomorrow Night Blue and Abyss are installed but not drawn (as tests/test_choose.py).
            world.quick = [("plus Browse Additional Color Themes...", ()),
                           ("Light 2026, Default Light, light themes", ()), ("Bluloco Light", ()),
                           ("Dark 2026, Default Dark, dark themes", ())]
            world.quick_all = list(world.quick) + [("Tomorrow Night Blue", ()), ("Abyss", ())]
            world.focus = Field("list item", "Bluloco Light", 607, 180, 709, 28, editable=False, password=False)
            with self.subTest(cloud_choice_text=shared), _fast(themes), \
                    mock.patch.object(choose_module, "SETTINGS", world.settings), _settings(cloud_choice_text=shared):
                asked = actor.accept("i like dark blue themes")
                what = "your words and every installed theme" if shared else "your words"
                self.assertEqual(asked, f"Say approve to send {what} to {FLASH}, a cloud model, to pick the option "
                                        "that fits: dark blue themes.")
                self.assertEqual(model.prompts, [])
                actor.accept("approve")
                self.assertEqual(len(model.prompts), 1)
                self.assertEqual("Abyss" in model.prompts[0], shared)

    def test_hands_free_words_without_the_name_send_nothing_to_a_cloud_model(self):
        # "which one is about robots" is one of the 9 fixed phrases that act without her name today (I-1). Whether
        # it then needs the name or asks is the fix's choice; either way nothing leaves before an approve.
        model = CloudScripted({"pick": 4, "why": "It is about robot arms."}, cloud=True)
        actor, _desk, world, patches = _web(model)
        gate = Gate()
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            heard = gate.admit("which one is about robots", actor)
            said = actor.accept(heard) if heard is not None else ""
        self.assertEqual(model.prompts, [], f"admitted {heard!r}; said {said!r}; {_sent(model)}")

    def test_a_local_model_chooses_at_once_from_the_results(self):
        # Unchanged by the fix: a model that runs here sees the results with no question.
        model = Scripted({"pick": 1, "why": "It explains the basics."})
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            said = actor.accept("which one is about control")
        self.assertTrue(said.startswith("I would pick number 1"), said)
        self.assertIn("PID control explained simply", model.prompts[0])


class FolderTests(unittest.TestCase):
    """"which folder has …" (find_folder, tier 0) and "open the folder for …" (open_folder_for, tier 1): the
    person's words, and the folder list only with cloud_choice_text."""

    failureException = Gap

    def test_which_folder_asks_first_naming_the_provider_and_the_words(self):
        model = CloudScripted({"prefer": ["robot", "simulation"], "avoid": []}, cloud=True)
        actor, spawned = _folders(model)
        with _settings(cloud_choice_text=False):
            asked = actor.accept("which folder has my robotics work")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("OpenRouter", asked)
        self.assertIn("words", asked)
        self.assertEqual(model.prompts, [])

    def test_open_the_folder_for_asks_before_it_sends_or_opens_anything(self):
        model = CloudScripted({"prefer": ["robot", "simulation"], "avoid": []}, cloud=True)
        actor, spawned = _folders(model)
        with _settings(cloud_choice_text=False):
            asked = actor.accept("open the folder for my robotics work")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}; opened {spawned}")
        self.assertEqual((model.prompts, spawned), ([], []))

    def test_the_folder_list_goes_only_when_the_question_named_it(self):
        model = CloudScripted({"prefer": ["robot", "simulation"], "avoid": []}, cloud=True)
        actor, _spawned = _folders(model)
        with _settings(cloud_choice_text=False):
            self.assertEqual(actor.accept("which folder has my robotics work"),
                             f"Say approve to send your words to {FLASH}, a cloud model, to find the folder for robotics "
                             "work.")
        with _settings(cloud_choice_text=True):  # turned on before the answer: the question named only the words
            actor.accept("approve")
        self.assertEqual(len(model.prompts), 1)
        for name in ("Robotics-Sim", "Thesis", "Projects", "ros2_ws"):
            self.assertNotIn(name, model.prompts[0])

    def test_with_choice_text_on_the_question_names_the_folder_list_and_it_goes(self):
        model = CloudScripted({"pick": 1, "why": "It holds the ROS workspace."}, cloud=True)
        actor, _spawned = _folders(model)
        with _settings(cloud_choice_text=True):
            self.assertEqual(actor.accept("which folder has my robotics work"),
                             f"Say approve to send your words and your folder list (each folder's name, where it is and "
                             f"what it holds) to {FLASH}, a cloud model, to find the folder for robotics work.")
            actor.accept("approve")
        self.assertEqual(len(model.prompts), 1)
        self.assertIn("Robotics-Sim", model.prompts[0])

    def test_a_folder_choice_whose_models_changed_after_the_question_sends_nothing(self):
        model = CloudScripted({"prefer": ["robot"], "avoid": []}, cloud=True)
        actor, _spawned = _folders(model)
        with _settings(cloud_choice_text=False):
            actor.accept("which folder has my robotics work")
            model.problem = "no key"
            said = actor.accept("approve")
        self.assertIn("sent nothing", said)
        self.assertEqual(model.prompts, [])

    def test_a_folder_choice_run_without_a_bound_route_sends_nothing_to_a_cloud_model(self):
        model = CloudScripted({"prefer": ["robot"], "avoid": []}, cloud=True)
        actor, _spawned = _folders(model)
        with _settings(cloud_choice_text=True):
            said = run_find_folder({"want": "robotics work"}, actor.runtime)
        self.assertEqual(model.prompts, [], said)

    def test_read_only_mode_sends_no_words_to_a_cloud_model(self):
        model = CloudScripted({"prefer": ["robot", "simulation"], "avoid": []}, cloud=True)
        actor, _spawned = _folders(model, read_only=True)
        with _settings(cloud_choice_text=False):
            said = actor.accept("which folder has my robotics work")
        self.assertEqual(model.prompts, [], f"said {said!r}; {_sent(model)}")


class ApprovedWordsTests(unittest.TestCase):
    """The words Ahmad approved for the questions (D2), the nine nameless phrases (D3), the plan text, and the tier a
    step planned ahead or planned by the autopilot carries."""

    failureException = Gap
    ROUTE = "deepseek/deepseek-v4.1-flash at OpenRouter, openai/gpt-4o at OpenRouter"
    MODELS = "DeepSeek, then OpenAI models through OpenRouter, cloud models each named in the plan"

    def test_each_question_names_the_models_and_says_what_is_sent(self):
        models = self.MODELS
        cases = [
            ("summarize_page", {}, "page",
             f"send this page's title and text to {models}, to summarize the page in front"),
            ("summarize_it", {}, "page",
             f"send that page's title and text to {models}, to summarize the page I opened last"),
            ("choose_option", {"want": "robots"}, "words,results",
             f"send your words and the search results on the screen to {models}, to pick the option that fits: "
             "robots"),
            ("choose_option", {"want": "dark"}, "words,options",
             f"send your words and the options in that list to {models}, to pick the option that fits: dark"),
            ("choose_option", {"want": "robots"}, "words",
             f"send your words to {models}, to pick the option that fits: robots"),
            ("open_best", {"want": "robot arms"}, "words,results",
             f"send your words and the search results on the screen to {models}, to open the one that fits: "
             "robot arms"),
            ("find_folder", {"want": "thesis"}, "words",
             f"send your words to {models}, to find the folder for thesis"),
            ("find_folder", {"want": "thesis"}, "words,folders",
             f"send your words and your folder list (each folder's name, where it is and what it holds) to "
             f"{models}, to find the folder for thesis"),
            ("open_folder_for", {"want": "thesis"}, "words",
             f"send your words to {models}, to open the folder for thesis"),
        ]
        for capability, spoken, sends, question in cases:
            with self.subTest(capability=capability, sends=sends):
                self.assertEqual(goal_line(capability, {**spoken, "route": self.ROUTE, "sends": sends}), question)
        # On a local route nothing leaves, and the goal is today's.
        self.assertEqual(goal_line("summarize_page", {"route": "local", "sends": "page"}),
                         "Summarize the page in front.")

    def test_the_nine_nameless_phrases_need_her_name_and_still_mean_the_same(self):
        # D3: their tier is bound at run time now, so the existing safe-direct rule wants her name (handsfree.direct).
        nine = {"choose for me": "choose_option", "pick the best one for me": "choose_option",
                "which one should i choose": "choose_option", "which one is about robots": "choose_option",
                "open the one about robots": "open_best", "play the one about robots": "open_best",
                "where do i keep my notes": "find_folder", "which folder has my projects": "find_folder",
                "open the folder for my projects": "open_folder_for"}
        for phrase, capability in nine.items():
            with self.subTest(phrase=phrase):
                self.assertFalse(direct(phrase))
                task = plan(phrase, library=None)
                self.assertIsInstance(task, Task)
                self.assertEqual([step.capability for step in task.steps], [capability])

    def test_the_plan_names_the_models_and_how_much_of_a_page_goes(self):
        task = Task(id="t1", goal="Send this page's title and text to …, to summarize the page in front.", risk=2,
                    steps=[Step(id="s1", capability="summarize_page", arguments={"route": self.ROUTE, "sends": "page"},
                                expects="", timeout_s=170.0, retry_limit=0, idempotent=False, recovery="",
                                on_cancel="")],
                    status="awaiting_confirmation")
        said = describe(task)
        self.assertIn(f"It may send them to, in order: {self.ROUTE}.", said)
        self.assertIn("It sends the page's title and up to 6,000 characters of its text; lines that look like keys or "
                      "passwords are left out.", said)

    def test_a_step_planned_ahead_binds_its_route_so_a_schedule_says_it_will_ask(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(cloud)
        with _settings(cloud_page_text=True):
            spec = actor.runtime.spec_for("summarize this page")
        self.assertNotIsInstance(spec, str)
        assert spec is not None and not isinstance(spec, str)
        self.assertEqual((spec.tier, spec.arguments.get("route"), spec.arguments.get("sends")), (2, FLASH, "page"))
        self.assertEqual(cloud.prompts, [])

    def test_the_plan_text_says_the_limit_the_summary_uses(self):
        self.assertIn(f"up to {MAX_CONTEXT_CHARS:,} characters", PAGE_SENT)


class ResearchPlanTests(unittest.TestCase):
    """A research goal (tests/test_phase7_flow.py) on a cloud summary route: each page's summary asks before it is
    sent, and the plan goes on after each approve (the autopilot plans "summarize this page" at the tier of its words,
    so autopilot._repeats lets it run on each page; the runtime asks at the step)."""

    failureException = Gap

    def setUp(self) -> None:
        old = pagecontrol.SETTLE_SECONDS
        pagecontrol.SETTLE_SECONDS = 0.2
        self.addCleanup(setattr, pagecontrol, "SETTLE_SECONDS", old)
        self.state = Path(tempfile.mkdtemp()) / "state"
        self.home = _home()

    def test_each_summary_asks_before_its_page_is_sent(self):
        model = CloudScripted(flow.FIRST, flow.SECOND, flow.CHECK, cloud=True)
        actor, _desk, _spawned = flow.ResearchFlowTests._actor(self, model)  # type: ignore[arg-type]
        with _settings(cloud_page_text=True):
            said = actor.accept(flow.GOAL)
            self.assertIn("Say approve to send this page's title and text to", said)
            self.assertEqual(model.prompts, [])
            said = actor.accept("approve")
            self.assertIn("Say approve to send this page's title and text to", said)
            self.assertEqual(len(model.prompts), 1)
            said = actor.accept("approve")
        self.assertEqual(len(model.prompts), 2)
        self.assertIn("will hold 2 summaries", said)


class ScheduleTests(unittest.TestCase):
    """A schedule of one of the six says it will ask; a fire whose route changed says what it would have sent."""

    failureException = Gap

    def test_the_preview_says_it_will_ask_and_a_changed_route_is_refused_by_what_it_sends(self):
        model = CloudScripted({"prefer": ["robot"], "avoid": []}, cloud=True)
        box = Scheduled(agent_model=model)
        box.actor.runtime.home = _home()
        preview = box.say("at nine pm which folder has my robotics work")
        self.assertIn("It will ask you to say approve each time", preview)
        box.say("approve")
        model.problem = "no key"
        box.wall.move(hours=6, minutes=28)
        heard = " ".join(box.tick())
        self.assertIn("Where it would send your words changed since you scheduled it (now: the local model), so I did "
                      "not run it. Schedule it again.", heard)
        self.assertEqual(model.prompts, [])


class Refusing(FakeAssistant):
    """A cloud model that is ready but fails when asked (a rate limit after the request went out, a timeout)."""

    label = FLASH
    cloud = True

    def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
        self.prompts.append(prompt)
        return Answer(problem="429 too many requests")


class TruthfulReplyTests(unittest.TestCase):
    """The reply after a pick says what the request did, from the models it went to (options.sent: the chain's
    attempts): a cloud model that answered, a cloud request that failed, or nothing sent (Ahmad, 2026-11-16: "It must
    distinguish successful transmission, attempted transmission, and local-only execution")."""

    failureException = Gap
    LISTED = "the folder names"

    def _options(self):
        from voice_os.options import Option

        return [Option(1, "Robotics-Sim", "on your desktop; holds ros2_ws", "/r", "folder"),
                Option(2, "Thesis", "in Documents", "/t", "folder")]

    def _note(self, model, share):
        from voice_os.options import choose, match_note

        picked = choose(self._options(), "robotics", model, share_options=share)
        self.assertNotIsInstance(picked, str)
        assert not isinstance(picked, str)
        return picked, match_note(picked, self.LISTED)

    def test_each_reply_follows_what_the_request_did(self):
        from voice_os.llm import Budget

        terms = {"prefer": ["robotics"], "avoid": []}
        failed_then_unusable = ModelChain([Refusing(), Local(answer=Answer(text="not a pick"))])
        failed_then_terms = ModelChain([Refusing(), Local(answer=Answer(text=json.dumps(terms)))])
        never_asked = ModelChain([CloudScripted("unused", cloud=True)], budget=Budget(deadline=1.0),
                                 clock=lambda: 100.0)
        cases = [
            ("a cloud model got the list and answered unusably", CloudScripted("not a pick", cloud=True), True,
             ("answered", True, False),
             " A cloud model got your words and the folder names, but I could not use its answer, so I matched your "
             "words myself."),
            ("a cloud request with the list failed", Refusing(), True, ("failed", True, False),
             " I tried to send your words and the folder names to a cloud model, but the request failed, so I matched "
             "your words myself."),
            ("a cloud model got the words and its answer was used", CloudScripted(terms, cloud=True), False,
             ("answered", False, False),
             " A cloud model got your words, not the folder names, and I matched its answer to the folder names on this "
             "computer."),
            ("a cloud model got the words and answered unusably", CloudScripted("not terms", cloud=True), False,
             ("answered", False, False),
             " A cloud model got your words, not the folder names, but I could not use its answer, so I matched your "
             "words myself."),
            ("the cloud failed, then the model here answered unusably", failed_then_unusable, True, ("failed", True, True),
             " I tried to send your words and the folder names to a cloud model, but the request failed; the model on "
             "this computer could not help either, so I matched your words myself."),
            ("the cloud failed, then the model here helped", failed_then_terms, False, ("failed", False, True),
             " I tried to send your words to a cloud model, but the request failed; the model on this computer helped me "
             "match them."),
            ("a model on this computer only", Scripted("not a pick"), True, ("", True, True),
             " I matched your words on this computer; nothing left it."),
            ("no model", None, True, ("", False, False), " I matched your words on this computer; nothing left it."),
            ("the deadline passed before any request", never_asked, True, ("", True, False),
             " I matched your words on this computer; nothing left it."),
        ]
        for name, model, share, record, note in cases:
            with self.subTest(name):
                picked, said = self._note(model, share)
                self.assertEqual((picked.cloud, picked.with_list, picked.local_answered), record)
                self.assertEqual(said, note)
        self.assertEqual(never_asked.models[0].prompts, [])

    @with_grant("cloud_send")  # it calls options.choose itself, as a capability's step would
    def test_a_real_cloud_model_is_recorded_as_cloud_whether_it_answers_or_fails(self):
        # Real providers count as cloud by their type (report.is_cloud), not by a "cloud" attribute the stand-ins have.
        from tests.test_autonomy import _opener
        from voice_os.llm import PROVIDERS, CloudModel

        groq = next(provider for provider in PROVIDERS if provider.name == "groq")
        with tempfile.TemporaryDirectory() as folder:
            usage = Path(folder) / "usage.jsonl"
            reply = {"model": "m", "choices": [{"message": {"content": "not a pick"}}], "usage": {}}
            answering = CloudModel(groq, environ={groq.key_env: "k"}, opener=_opener(reply), usage=usage)
            failing = CloudModel(groq, environ={groq.key_env: "k"}, opener=_opener(error=429), usage=usage)
            local = Local(answer=Answer(text="not a pick"))
            picked, said = self._note(ModelChain([answering, local]), True)
            self.assertEqual((picked.cloud, picked.local_answered), ("answered", False))
            self.assertEqual(said, " A cloud model got your words and the folder names, but I could not use its "
                                   "answer, so I matched your words myself.")
            picked, said = self._note(ModelChain([failing, local]), True)
            self.assertEqual((picked.cloud, picked.local_answered), ("failed", True))
            self.assertEqual(said, " I tried to send your words and the folder names to a cloud model, but the request "
                                   "failed; the model on this computer could not help either, so I matched your words "
                                   "myself.")

    def test_a_pick_a_model_made_adds_nothing(self):
        picked, said = self._note(CloudScripted({"pick": 1, "why": "ROS."}, cloud=True), True)
        self.assertEqual((picked.how, picked.cloud, said), ("model", "answered", ""))
        # The cloud failed and the model here picked: the pick is its own, and nothing false is said.
        chain = ModelChain([Refusing(), Local(answer=Answer(text=json.dumps({"pick": 1, "why": "ROS."})))])
        picked, said = self._note(chain, True)
        self.assertEqual((picked.how, picked.cloud, picked.local_answered, said), ("model", "failed", True, ""))

    def test_after_an_approved_folder_list_send_the_reply_says_the_cloud_model_got_it(self):
        model = CloudScripted("not a pick", cloud=True)
        actor, _spawned = _folders(model)
        with _settings(cloud_choice_text=True):
            actor.accept("which folder has my robotics work")
            said = actor.accept("approve")
        self.assertEqual(len(model.prompts), 1)
        self.assertIn("Robotics-Sim", model.prompts[0])
        self.assertIn("A cloud model got your words and the folder names, but I could not use its answer", said)
        self.assertNotIn("nothing left", said)

    def test_after_an_approved_results_send_the_reply_says_the_cloud_model_got_them(self):
        model = CloudScripted("not a pick", cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            actor.accept("which one is about control")
            said = actor.accept("approve")
        self.assertEqual(len(model.prompts), 1)
        self.assertIn("A cloud model got your words and the list, but I could not use its answer", said)
        self.assertNotIn("nothing left", said)


if __name__ == "__main__":
    unittest.main()
