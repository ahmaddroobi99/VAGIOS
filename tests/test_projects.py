"""Which project "this project" means, and opening an approved project in VS Code.

The fake desktop from the dictation tests stands in for windows; spawning
VS Code adds a window to it. Nothing here touches the real desktop.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_assistant import FakeAssistant
from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.assistant import Answer
from voice_os.files import load_library
from voice_os.parse import parse
from voice_os.projects import Here, code_folders, current_project

CODE = "code com.microsoft.vscode"
FIREFOX = "navigator firefox_firefox"


def _two_projects() -> tuple[Path, Path, Path]:
    base = Path(tempfile.mkdtemp())
    for folder, heading in (("ClassroomOS", "# ClassroomOS\n\nA classroom platform.\n"), ("OS", "# Voice OS\n\nVoice control.\n")):
        (base / folder).mkdir()
        (base / folder / "README.md").write_text(heading, encoding="utf-8")
    (base / "ClassroomOS" / ".env").write_text("DATABASE_PASSWORD=not-real\n", encoding="utf-8")
    roots = base / "roots.txt"
    roots.write_text(f"voice-os\t{base / 'OS'}\nclassroomos\t{base / 'ClassroomOS'}\n", encoding="utf-8")
    return roots, base / "ClassroomOS", base / "OS"


class TitleTests(unittest.TestCase):
    def test_folder_names_come_from_vs_code_titles(self):
        self.assertEqual(code_folders("app.py - ClassroomOS - Visual Studio Code")[0], "ClassroomOS")
        self.assertEqual(code_folders("● README.md - OS - Visual Studio Code")[0], "OS")
        self.assertEqual(code_folders("Welcome - Visual Studio Code"), [])
        # One part: a folder with no editor open, or an editor with no folder.
        self.assertEqual(code_folders("ClassroomOS - Visual Studio Code"), ["ClassroomOS"])
        self.assertEqual(code_folders("notes.txt - Visual Studio Code"), [])
        self.assertEqual(code_folders("● Untitled-1 - Visual Studio Code"), [])
        self.assertEqual(code_folders("Extension: Codex - Visual Studio Code"), [])
        self.assertEqual(code_folders("main.ts - Studio (Workspace) - Visual Studio Code")[0], "Studio")
        self.assertEqual(code_folders("GitHub - Mozilla Firefox"), [])


class SoundAlikeTests(unittest.TestCase):
    def test_bent_spoken_names_find_the_one_approved_project_they_sound_like(self):
        from voice_os.projects import sounds_like_root

        roots, _classroom, _voice = _two_projects()
        library = load_library(roots)
        # As synthetic speech heard "classroom os" on 2026-10-31.
        for heard in ("classroom or was", "close resume o s", "class room os", "classroom or less"):
            with self.subTest(heard=heard):
                self.assertEqual(sounds_like_root(library, heard).name, "classroomos")
        for heard in ("last resume o s", "moon base", "us", ""):
            with self.subTest(heard=heard):
                self.assertIsNone(sounds_like_root(library, heard))

    def test_open_in_vs_code_takes_a_bent_name(self):
        roots, classroom, _voice = _two_projects()
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        launched: list[tuple[str, ...]] = []

        def spawn(argv):
            launched.append(tuple(argv))
            desk.raise_(desk.add(CODE, f"Welcome - {Path(argv[-1]).name} - Visual Studio Code"))

        actor = _actor(desk, files=load_library(roots), spawn=spawn)
        with patch("voice_os.projects.available_memory_bytes", return_value=4 << 30):
            said = actor.accept("open classroom or was in vs code")
        self.assertEqual(said, "classroomos is open in VS Code.")
        self.assertEqual(launched, [("code", str(classroom.resolve()))])


class HereTests(unittest.TestCase):
    def setUp(self):
        roots, _classroom, _voice = _two_projects()
        self.library = load_library(roots)
        self.desk = Desk()
        self.desk.add("voice-os voice-os", "Voice OS")

    def _under(self, cls: str, title: str) -> None:
        wid = self.desk.add(cls, title)
        panel = self.desk.order[0]
        self.desk.order = [wid, panel]

    def test_the_vs_code_folder_is_this_project(self):
        self._under(CODE, "README.md - ClassroomOS - Visual Studio Code")
        self.assertEqual(current_project(self.desk, self.library), Here("classroomos", "ClassroomOS", "VS Code"))

    def test_this_repository_folder_matches_its_listed_name(self):
        self._under(CODE, "Welcome - OS - Visual Studio Code")
        self.assertEqual(current_project(self.desk, self.library).root, "voice-os")

    def test_a_github_repository_in_firefox_is_this_project(self):
        self._under(FIREFOX, "GitHub - ahmaddroobi99/ClassroomOS: A classroom platform — Mozilla Firefox")
        self.assertEqual(current_project(self.desk, self.library).root, "classroomos")

    def test_an_unlisted_folder_is_named_but_not_chosen(self):
        self._under(CODE, "main.py - AIOS-main - Visual Studio Code")
        self.assertEqual(current_project(self.desk, self.library), Here("", "AIOS-main", "VS Code"))

    def test_otherwise_the_last_project_used(self):
        self._under("mousepad org.xfce.mousepad", "Untitled 1 - Mousepad")
        self.assertEqual(current_project(self.desk, self.library, "classroomos").root, "classroomos")
        self.assertEqual(current_project(self.desk, self.library).root, "")


class ExplainHereTests(unittest.TestCase):
    def _actor(self, title: str):
        roots, _classroom, _voice = _two_projects()
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        wid = desk.add(CODE, title)
        desk.order = [wid, desk.order[0]]
        local = FakeAssistant(answer=Answer(text="It is a classroom platform.", model="qwen3:0.6b", stop_reason="end_turn"))
        return _actor(desk, files=load_library(roots), local_model=local), local

    def test_explain_the_project_architecture_reads_the_project_open_in_vs_code(self):
        actor, local = self._actor("README.md - ClassroomOS - Visual Studio Code")
        self.assertEqual(actor.accept("explain the project architecture"), "About classroomos. It is a classroom platform.")
        self.assertIn("'classroomos'", local.prompts[0])
        self.assertIn("A classroom platform.", local.prompts[0])
        self.assertNotIn("not-real", local.prompts[0])

    def test_an_unlisted_folder_in_vs_code_is_refused_and_nothing_is_sent(self):
        actor, local = self._actor("main.py - AIOS-main - Visual Studio Code")
        said = actor.accept("explain the project architecture")
        self.assertIn("AIOS-main is not an approved project", said)
        self.assertEqual(local.prompts, [])

    def test_file_search_without_a_name_uses_the_project_in_view(self):
        actor, _local = self._actor("README.md - ClassroomOS - Visual Studio Code")
        self.assertIn("in classroomos", actor.accept("find classroom platform"))


class OpenProjectTests(unittest.TestCase):
    def setUp(self):
        roots, self.classroom, _voice = _two_projects()
        self.desk = Desk()
        self.desk.add("voice-os voice-os", "Voice OS")
        self.launched: list[tuple[str, ...]] = []

        def spawn(argv):
            self.launched.append(tuple(argv))
            self.desk.add(CODE, f"Welcome - {Path(argv[-1]).name} - Visual Studio Code")
            self.desk.raise_(self.desk.order[-1])
            return None

        self.actor = _actor(self.desk, files=load_library(roots), spawn=spawn)

    def test_the_phrase_names_an_approved_project(self):
        command = parse("open classroom os in vs code")
        self.assertEqual((command.name, command.extra), ("open_project", {"project": "classroom os"}))

    def test_an_approved_project_opens_in_vs_code_and_is_verified(self):
        with patch("voice_os.projects.available_memory_bytes", return_value=4 << 30):
            said = self.actor.accept("open classroom os in vs code")
        self.assertEqual(said, "classroomos is open in VS Code.")
        self.assertEqual(self.launched, [("code", str(self.classroom.resolve()))])
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("open_project", 1, True))
        # The project is now "this project" for the next request.
        self.assertEqual(self.actor.runtime.project_here(), "classroomos")

    def test_a_folder_that_opens_with_no_editor_is_verified_too(self):
        def bare(argv):
            self.launched.append(tuple(argv))
            self.desk.raise_(self.desk.add(CODE, f"{Path(argv[-1]).name} - Visual Studio Code"))

        self.actor.runtime.spawn = bare
        with patch("voice_os.projects.available_memory_bytes", return_value=4 << 30):
            said = self.actor.accept("open classroom os in vs code")
        self.assertEqual(said, "classroomos is open in VS Code.")
        self.assertTrue(self.actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(self.actor.runtime.project_here(), "classroomos")

    def test_an_open_window_is_brought_forward_without_launching_again(self):
        wid = self.desk.add(CODE, "app.ts - ClassroomOS - Visual Studio Code")
        self.desk.order.insert(0, self.desk.order.pop())
        self.assertEqual(self.actor.accept("open classroom os in vs code"), "classroomos is open in VS Code.")
        self.assertEqual(self.launched, [])
        self.assertEqual(self.desk.active, wid)

    def test_a_trailing_project_word_may_be_part_of_the_name_or_not(self):
        from voice_os.projects import find_root

        roots, _classroom, _voice = _two_projects()
        library = load_library(roots)
        dashed = Path(tempfile.mkdtemp()) / "roots.txt"
        dashed.write_text(f"demo-project\t{_voice}\n", encoding="utf-8")
        self.assertEqual(find_root(load_library(dashed), "demo project").name, "demo-project")
        self.assertEqual(find_root(library, "voice os project").name, "voice-os")
        self.assertEqual(find_root(library, "classroom os repo").name, "classroomos")
        self.assertIsNone(find_root(library, "project"))

    def test_an_unlisted_project_is_not_opened(self):
        said = self.actor.accept("open the moon base in vs code")
        self.assertIn("moon base is not an approved project", said)
        self.assertEqual(self.launched, [])

    def test_low_memory_refuses_a_new_window(self):
        with patch("voice_os.projects.available_memory_bytes", return_value=600 << 20):
            said = self.actor.accept("open classroom os in vs code")
        self.assertIn("Memory is too low", said)
        self.assertEqual(self.launched, [])


class SwitchTests(unittest.TestCase):
    def test_switch_to_vs_code_brings_the_window_used_last_not_the_largest(self):
        class Sized(Desk):
            def windows_by_name(self, token):
                return [wid for wid, item in self.windows.items() if token in item["title"]]

            def geometry(self, wid):
                return (0, 0, 1900, 1000) if wid == big else (0, 0, 900, 700)

        desk = Sized()
        big = desk.add(CODE, "Welcome - OS - Visual Studio Code")
        recent = desk.add(CODE, "README.md - ClassroomOS - Visual Studio Code")
        desk.raise_(desk.add("voice-os voice-os", "Voice OS"))
        actor = _actor(desk)
        self.assertEqual(actor.accept("switch to vs code"), "Visual Studio Code is open.")
        self.assertEqual(desk.active, recent)


class Named(Desk):
    def windows_by_name(self, token):
        return [wid for wid, item in self.windows.items() if token in item["title"]]


class RecentRepositoryTests(unittest.TestCase):
    def _desk(self):
        desk = Named()
        classroom = desk.add(CODE, "README.md - ClassroomOS - Visual Studio Code")
        desk.add(CODE, "Welcome - OS - Visual Studio Code")
        desk.raise_(desk.add("voice-os voice-os", "Voice OS"))
        return desk, classroom

    def test_switch_to_vs_code_soon_after_a_github_repository_brings_that_project(self):
        import time

        desk, classroom = self._desk()
        actor = _actor(desk)
        actor.runtime.notes.update(repo=("ahmaddroobi99", "ClassroomOS"), repo_at=time.monotonic())
        self.assertEqual(actor.accept("switch to vs code"), "Visual Studio Code is open.")
        self.assertEqual(desk.active, classroom)
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_a_repository_from_an_earlier_command_is_not_opened_by_a_switch(self):
        import time

        desk = Named()
        other = desk.add(CODE, "Welcome - OS - Visual Studio Code")
        desk.raise_(desk.add("voice-os voice-os", "Voice OS"))
        launched: list[tuple[str, ...]] = []
        actor = _actor(desk, spawn=lambda argv: launched.append(tuple(argv)))
        actor.runtime.notes.update(repo=("ahmaddroobi99", "ClassroomOS"), repo_at=time.monotonic(), repo_command="earlier")
        self.assertEqual(actor.accept("switch to vs code"), "Visual Studio Code is open.")
        self.assertEqual(desk.active, other)
        self.assertEqual(launched, [])

    def test_an_old_repository_does_not_steer_the_switch(self):
        import time

        desk, classroom = self._desk()
        actor = _actor(desk)
        actor.runtime.notes.update(repo=("ahmaddroobi99", "ClassroomOS"), repo_at=time.monotonic() - 600)
        actor.accept("switch to vs code")
        self.assertNotEqual(desk.active, classroom)

    def test_a_verified_repository_step_records_when_it_was_seen(self):
        from tests.test_browse import OWN_URL, REPO_TITLE, _browser

        desk, _screen, actor = _browser(["GitHub"])
        desk.pages[OWN_URL] = REPO_TITLE
        actor.accept("open my classroom os repository")
        self.assertIsInstance(actor.runtime.notes.get("repo_at"), float)


class FinalScenarioTests(unittest.TestCase):
    def test_the_whole_sentence_splits_into_six_steps(self):
        from voice_os.agent import split_steps
        from voice_os.parse import strip_aios

        sentence = (
            "a i o s open firefox go to my repositories find my classroom os repository open its read me "
            "switch to vs code and explain the project architecture"
        )
        self.assertEqual(
            split_steps(strip_aios(sentence)),
            [
                "open firefox",
                "go to my repositories",
                "find my classroom os repository",
                "open its read me",
                "switch to vs code",
                "explain the project architecture",
            ],
        )
        self.assertEqual(
            split_steps("open classroom os in vs code and explain the project architecture"),
            ["open classroom os in vs code", "explain the project architecture"],
        )


class WindowPlannerTests(unittest.TestCase):
    def test_the_window_planner_uses_the_project_in_view_too(self):
        from voice_os.installcap import browser_planner

        roots, _classroom, _voice = _two_projects()
        library = load_library(roots)
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        wid = desk.add(CODE, "README.md - ClassroomOS - Visual Studio Code")
        desk.order = [wid, desk.order[0]]
        actors = []
        planner = browser_planner(here=lambda: actors[0].runtime.project_here())
        actor = _actor(desk, files=library, planner=planner)
        actors.append(actor)
        with patch("voice_os.runtime.load_library", return_value=library):
            self.assertIn("in classroomos", actor.accept("find classroom platform"))


class ConfigReloadTests(unittest.TestCase):
    def test_a_root_added_while_running_is_seen_without_a_restart(self):
        import os

        roots, classroom, voice = _two_projects()
        config = roots.with_name("approved-roots.txt")
        config.write_text(f"voice-os\t{voice}\n", encoding="utf-8")
        with patch("voice_os.runtime.CONFIG", config), patch("voice_os.files.CONFIG", config):
            actor = _actor(Desk())
            self.assertEqual([root.name for root in actor.runtime.files.roots], ["voice-os"])
            config.write_text(f"voice-os\t{voice}\nclassroomos\t{classroom}\n", encoding="utf-8")
            later = config.stat().st_mtime + 5
            os.utime(config, (later, later))
            self.assertEqual([root.name for root in actor.runtime.files.roots], ["voice-os", "classroomos"])


if __name__ == "__main__":
    unittest.main()
