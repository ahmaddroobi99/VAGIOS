"""Maximize, minimize, restore and close, checked against a fake window manager; the Phase 5 sentence."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.test_browse import BrowserDesk, BrowserScreen, LIST_URL
from tests.test_controls import _actor
from voice_os.agent import split_steps


class WindowDesk(BrowserDesk):
    """Firefox, a VS Code window and the Voice OS panel, with EWMH states."""

    def __init__(self, tabs=("New Tab",)):
        super().__init__(list(tabs))
        self.code = self.add("code", "notes.py - OS - Visual Studio Code")
        self.states: dict[int, set[str]] = {self.wid: set(), self.code: set()}
        self.obeys = True
        self.asks_to_save: set[int] = set()
        self.order = [self.code, self.wid, self.panel]

    def stacking(self):
        return [wid for wid in self.order if any(item["id"] == wid for item in self.windows)]

    def window_kind(self, wid):
        return "normal"

    def viewable(self, wid):
        return "hidden" not in self.states.get(wid, set())

    def wm_class(self, wid):
        return {"firefox": "navigator firefox_firefox", "code": "code code"}.get(self._get(wid)["cls"], "python3 python3")

    def activate(self, wid):
        super().activate(wid)
        # The parent constructor activates the panel before these exist.
        if not hasattr(self, "order"):
            return
        self.states.get(wid, set()).discard("hidden")
        if wid in self.order:
            self.order.remove(wid)
            self.order.insert(len(self.order) - 1, wid)

    def window_state(self, wid):
        return set(self.states.get(wid, set()))

    def maximize(self, wid):
        if self.obeys:
            self.states[wid] |= {"maximized_vert", "maximized_horz"}

    def unmaximize(self, wid):
        if self.obeys:
            self.states[wid] -= {"maximized_vert", "maximized_horz"}

    def minimize(self, wid):
        if self.obeys:
            self.states[wid].add("hidden")

    def close_window(self, wid):
        if wid not in self.asks_to_save:
            self.windows = [item for item in self.windows if item["id"] != wid]


def _windows(**kwargs):
    desk = WindowDesk(**kwargs)
    return desk, _actor(desk, screen=BrowserScreen(desk, {}))


class WindowTests(unittest.TestCase):
    def setUp(self):
        import voice_os.windows as windows

        self.addCleanup(setattr, windows, "WAIT_SECONDS", windows.WAIT_SECONDS)
        self.addCleanup(setattr, windows, "CLOSE_SECONDS", windows.CLOSE_SECONDS)
        windows.WAIT_SECONDS = 0.2
        windows.CLOSE_SECONDS = 0.2

    def test_maximize_minimize_restore_are_read_back_from_the_window_manager(self):
        desk, actor = _windows()
        self.assertEqual(actor.accept("maximize firefox"), "Firefox is maximized.")
        self.assertEqual(desk.states[desk.wid], {"maximized_vert", "maximized_horz"})
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(actor.accept("maximize firefox"), "Firefox is already maximized.")
        self.assertEqual(actor.accept("minimize vs code"), "VS Code is minimized.")
        self.assertIn("hidden", desk.states[desk.code])
        self.assertEqual(actor.accept("restore vs code"), "VS Code is restored.")
        self.assertEqual(desk.states[desk.code], set())
        self.assertTrue(all(record["verified"] for record in actor.runtime.audit.records))

    def test_it_means_the_window_under_voice_os_and_never_voice_os(self):
        desk, actor = _windows()
        self.assertEqual(actor.accept("maximize it"), "Firefox is maximized.")
        self.assertEqual(desk.states[desk.code], set())
        desk.windows = [item for item in desk.windows if item["id"] == desk.panel]
        self.assertEqual(actor.accept("maximize this window"), "I cannot see a window to act on.")
        self.assertEqual(actor.accept("minimize mousepad"), "Mousepad has no open window.")

    def test_restore_it_brings_back_the_window_just_minimized(self):
        desk, actor = _windows()
        self.assertEqual(actor.accept("minimize it"), "Firefox is minimized.")
        # The minimized window is no longer the window in use, but "it" still means it.
        self.assertEqual(actor.accept("restore it"), "Firefox is restored.")
        self.assertEqual(desk.states[desk.wid], set())
        self.assertEqual(desk.states[desk.code], set())

    def test_a_window_manager_that_ignores_the_request_is_reported(self):
        desk, actor = _windows()
        desk.obeys = False
        self.assertEqual(actor.accept("maximize firefox"), "Firefox did not change.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_closing_waits_for_approve_and_reports_a_save_question(self):
        desk, actor = _windows()
        self.assertEqual(actor.accept("close vs code"),
                         "Say approve to close the window titled notes.py - OS - Visual Studio Code.")
        self.assertIn(desk.code, desk.stacking())
        self.assertEqual(actor.accept("approve"), "Closed the VS Code window.")
        self.assertNotIn(desk.code, desk.stacking())
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        desk.asks_to_save.add(desk.wid)
        actor.accept("close firefox")
        said = actor.accept("approve")
        self.assertEqual(said, "Firefox is still open. It may be asking about unsaved work; answer it there.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])
        actor.accept("close firefox")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertIn(desk.wid, desk.stacking())


class PhaseFiveTests(unittest.TestCase):
    SENTENCE = "open firefox maximize it navigate to git hub find my repositories then switch to vs code"

    def test_the_sentence_splits_into_five_checked_steps(self):
        self.assertEqual(
            split_steps(self.SENTENCE),
            ["open firefox", "maximize it", "navigate to git hub", "find my repositories", "switch to vs code"],
        )

    def test_the_sentence_runs_and_every_step_is_verified(self):
        desk, actor = _windows()

        def spawn(argv):
            desk._show("GitHub")

        actor.spawn = spawn
        actor.runtime.spawn = spawn
        said = actor.accept(self.SENTENCE)
        self.assertTrue(said.startswith("Done, 5 steps. Firefox is open. Firefox is maximized. GitHub is open. "), said)
        self.assertIn("Opened the repositories of ahmaddroobi99.", said)
        records = actor.runtime.audit.records
        self.assertEqual(
            [record["capability"] for record in records],
            ["launch_application", "window_control", "open_site", "open_own_repositories", "launch_application"],
        )
        self.assertTrue(all(record["verified"] for record in records))
        self.assertEqual(desk.pasted, [LIST_URL])
        self.assertEqual(desk.active.id, desk.code)


if __name__ == "__main__":
    unittest.main()


class FinalScenarioRunTests(unittest.TestCase):
    """The roadmap's final sentence, end to end on the fake desktop, with a stand-in local model."""

    SENTENCE = (
        "a i o s open firefox go to my repositories find my classroom os repository open its read me "
        "switch to vs code and explain the project architecture"
    )

    def _scenario(self, approved=True, open_in_code=True):
        import tempfile
        from pathlib import Path

        from tests.test_assistant import FakeAssistant
        from tests.test_browse import OWN_URL, README_TITLE, README_URL, REPO_TITLE
        from voice_os.assistant import Answer
        from voice_os.files import load_library

        base = Path(tempfile.mkdtemp())
        for folder, heading in (("ClassroomOS", "# ClassroomOS\n\nA classroom platform.\n"), ("OS", "# Voice OS\n")):
            (base / folder).mkdir()
            (base / folder / "README.md").write_text(heading, encoding="utf-8")
        roots = base / "roots.txt"
        listed = f"voice-os\t{base / 'OS'}\n" + (f"classroomos\t{base / 'ClassroomOS'}\n" if approved else "")
        roots.write_text(listed, encoding="utf-8")

        desk = WindowDesk(tabs=("GitHub",))
        self.launched: list[tuple[str, ...]] = []
        if open_in_code:
            self.classroom = desk.add("code", "README.md - ClassroomOS - Visual Studio Code")
            desk.states[self.classroom] = set()
            # The VS Code window used last is this repository's, as when you talk to Claude in it.
            desk.order = [self.classroom, desk.code, desk.wid, desk.panel]

        def spawn(argv):
            self.launched.append(tuple(argv))
            self.classroom = desk.add("code", f"Welcome - {Path(argv[-1]).name} - Visual Studio Code")
            desk.order.insert(len(desk.order) - 1, self.classroom)

        desk.pages[OWN_URL] = REPO_TITLE
        desk.pages[README_URL] = README_TITLE
        self.local = FakeAssistant(answer=Answer(text="It is a classroom platform.", model="qwen3:0.6b", stop_reason="end_turn"))
        actor = _actor(desk, screen=BrowserScreen(desk, {}), files=load_library(roots), local_model=self.local, spawn=spawn)
        return desk, actor

    def test_all_six_steps_run_verified_and_the_explanation_is_about_classroomos(self):
        desk, actor = self._scenario()

        said = actor.accept(self.SENTENCE)

        self.assertTrue(said.startswith("Done, 6 steps."), said)
        self.assertTrue(said.endswith("About classroomos. It is a classroom platform."), said)
        records = actor.runtime.audit.records
        self.assertEqual(
            [record["capability"] for record in records],
            ["launch_application", "open_own_repositories", "open_own_repository", "open_readme",
             "launch_application", "explain_architecture"],
        )
        self.assertTrue(all(record["verified"] for record in records))
        self.assertEqual(desk.active.id, self.classroom)
        self.assertEqual(self.launched, [])
        self.assertIn("'classroomos'", self.local.prompts[0])

    def test_the_brief_example_runs_seven_steps_and_the_tests_wait_for_approve(self):
        import sys
        from unittest.mock import patch

        desk, actor = self._scenario(open_in_code=False)
        classroom = Path(actor.runtime.files.named("classroomos").path)
        (classroom / "pyproject.toml").write_text("[project]\nname='classroom'\n", encoding="utf-8")
        (classroom / "tests").mkdir()
        (classroom / "tests" / "test_lessons.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
        (classroom / ".venv" / "bin").mkdir(parents=True)
        (classroom / ".venv" / "bin" / "python").symlink_to(sys.executable)
        opened = actor.runtime.spawn

        def spawn(argv):
            # Firefox opens GitHub in its window; code opens the folder in a new VS Code window.
            return opened(argv) if argv[0] == "code" else desk._show("GitHub")

        actor.runtime.spawn = spawn
        sentence = ("AIOS, open Firefox, go to GitHub, find my ClassroomOS repository, examine its architecture, "
                    "open the project in VS Code, run its tests, and explain the results.")
        runs = Path(tempfile.mkdtemp())
        with patch("voice_os.projects.available_memory_bytes", return_value=4 << 30), patch("voice_os.devtools.RUNS", runs):
            said = actor.accept(sentence)
            self.assertIn("classroomos is open in VS Code. Say approve to run the declared tests of this project", said)
            self.assertTrue(said.endswith("After that, I continue with: explain the results."), said)
            said = actor.accept("approve")
        self.assertIn("Tests of classroomos", said)
        self.assertIn("1 passed", said)
        capabilities = [record["capability"] for record in actor.runtime.audit.records if record.get("verified")]
        self.assertEqual(
            capabilities,
            ["launch_application", "open_site", "open_own_repository", "explain_architecture", "open_project",
             "run_tests", "test_results"],
        )
        task = actor.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states.count("verified")), ("completed", 7))

    def test_switch_heard_as_search_still_switches(self):
        from voice_os.parse import parse

        command = parse("search to vs code")
        self.assertEqual((command.name, command.target), ("open_app", "vs code"))
        # A real search is untouched.
        self.assertNotEqual(parse("search to the moon").name, "open_app")
        # Two more slips from the same runs; "open firefox and vs code" still names two apps.
        self.assertEqual(parse("fine installation on the page").extra, {"text": "installation"})
        self.assertEqual(parse("open classroom o s and vs code").extra, {"project": "classroom o s"})
        self.assertNotEqual(parse("open firefox and vs code").name, "open_project")

    def test_a_repository_not_open_in_vs_code_is_opened_there_and_explained(self):
        from unittest.mock import patch

        desk, actor = self._scenario(open_in_code=False)

        with patch("voice_os.projects.available_memory_bytes", return_value=4 << 30):
            said = actor.accept(self.SENTENCE)

        self.assertTrue(said.startswith("Done, 6 steps."), said)
        self.assertTrue(said.endswith("About classroomos. It is a classroom platform."), said)
        self.assertEqual([argv[0] for argv in self.launched], ["code"])
        self.assertTrue(self.launched[0][1].endswith("ClassroomOS"))
        self.assertEqual(desk.active.id, self.classroom)
        self.assertTrue(all(record["verified"] for record in actor.runtime.audit.records))

    def test_a_repository_that_is_not_approved_stops_the_command_before_any_explanation(self):
        _desk, actor = self._scenario(approved=False, open_in_code=False)

        said = actor.accept(self.SENTENCE)

        self.assertIn("ClassroomOS is not an approved project, so I will not open it in VS Code.", said)
        records = actor.runtime.audit.records
        self.assertEqual(records[-1]["capability"], "launch_application")
        self.assertFalse(records[-1]["verified"])
        self.assertEqual(self.launched, [])
        # Nothing about Voice OS (the other VS Code window) was explained instead.
        self.assertEqual(self.local.prompts, [])
