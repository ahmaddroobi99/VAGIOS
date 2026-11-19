"""Folders by what they are for (voice_os.folderpick), in a temporary home folder with a fake Thunar. No real
folder is read or opened, and no model is called."""

from __future__ import annotations

import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from unittest import mock

from tests.test_autonomy import Scripted
from tests.test_m1 import Desk
from voice_os.cancel import CancelToken
from voice_os.folderpick import folder_options, open_path
from voice_os.options import TERMS_SYSTEM
from voice_os.ptt import Actor
from voice_os.report import AgentSettings


def _home() -> Path:
    home = Path(tempfile.mkdtemp())
    for folder in ("Desktop/Projects/Robotics-Sim/ros2_ws", "Desktop/Projects/Apps-Web", "Desktop/Notes-Media",
                   "Documents/Thesis", "Documents/Taxes", ".secret/inside", "node_modules/x", "Pictures"):
        (home / folder).mkdir(parents=True)
    (home / "Documents" / "Thesis" / "thesis_draft.txt").write_text("draft", encoding="utf-8")
    (home / "Desktop" / "Install Handy.desktop").write_text("[Desktop Entry]", encoding="utf-8")
    (home / "Desktop" / "linked").symlink_to(home / "Documents")
    return home


def _actor(model=None):
    desk = Desk()
    spawned: list[tuple[str, ...]] = []

    def spawn(argv):
        spawned.append(tuple(argv))
        desk.add("thunar", f"{Path(argv[-1]).name} - Thunar")
        return None

    actor = Actor(desk, CancelToken(), spawn=spawn, agent_model=model, effects=memory_log())
    home = _home()
    actor.runtime.home = home
    return actor, spawned, home


class FolderOptionTests(unittest.TestCase):
    def test_visible_folders_one_level_down_with_where_they_are_and_what_they_hold(self):
        home = _home()
        options = {option.name: option for option in folder_options(home)}
        self.assertEqual(options["Robotics-Sim"].detail, "in Projects, on your desktop; holds ros2_ws")
        self.assertEqual(options["Thesis"].detail, "in Documents; holds thesis_draft.txt")
        self.assertEqual(options["Notes-Media"].detail, "on your desktop; empty")
        for never in (".secret", "inside", "node_modules", "linked", "Install Handy.desktop", "Desktop"):
            self.assertNotIn(never, options)


class FolderFlowTests(unittest.TestCase):
    def test_which_folder_has_my_thesis_then_open_it(self):
        actor, spawned, home = _actor()
        said = actor.accept("which folder has my thesis")
        self.assertTrue(said.startswith("Probably Thesis, in Documents. It mentions thesis."), said)
        self.assertEqual(spawned, [])
        self.assertEqual(actor.accept("open it"), "The folder Thesis is open.")
        self.assertEqual(spawned, [("thunar", str(home / "Documents" / "Thesis"))])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), ("open_option", True))

    def test_open_the_folder_for_opens_the_pick_at_once(self):
        actor, spawned, home = _actor()
        said = actor.accept("open the folder for my robotics work")
        self.assertTrue(said.startswith("Opened Robotics-Sim, in Projects, on your desktop."), said)
        self.assertEqual(spawned, [("thunar", str(home / "Desktop" / "Projects" / "Robotics-Sim"))])

    def test_what_is_inside_a_folder_then_open_one_by_number(self):
        actor, spawned, home = _actor()
        said = actor.accept("what is inside projects")
        self.assertEqual(said, "I see 2 folders in Projects. 1, Apps-Web. 2, Robotics-Sim. "
                               "Say open number one, or open the second one.")
        self.assertEqual(actor.accept("open the second one"), "The folder Robotics-Sim is open.")
        self.assertEqual(spawned, [("thunar", str(home / "Desktop" / "Projects" / "Robotics-Sim"))])

    def test_nothing_fitting_is_said_and_nothing_opens(self):
        actor, spawned, _home_folder = _actor()
        self.assertIn("No folder name I can see fits", actor.accept("open the folder for my sailing boats"))
        self.assertEqual(spawned, [])

    def test_a_cloud_model_gets_your_words_and_never_the_folder_names(self):
        model = Scripted({"prefer": ["robot", "ros", "simulation"], "avoid": []}, cloud=True)
        actor, _spawned, _home_folder = _actor(model)
        with mock.patch("voice_os.report.load_settings", return_value=AgentSettings(cloud_choice_text=False)):
            # The words go only after a question that says so (I-1, cloudsend.SENDS).
            self.assertEqual(actor.accept("which folder has my robotics work"),
                             "Say approve to send your words to scripted, a cloud model, to find the folder for "
                             "robotics work.")
            self.assertEqual(model.prompts, [])
            said = actor.accept("approve")
        self.assertTrue(said.startswith("Probably Robotics-Sim"), said)
        self.assertEqual(model.systems, [TERMS_SYSTEM])
        for name in ("Robotics-Sim", "Thesis", "Projects", "ros2_ws"):
            self.assertNotIn(name, model.prompts[0])

    def test_only_visible_folders_inside_home_open(self):
        actor, spawned, home = _actor()
        self.assertIn("not one of your visible folders", open_path(actor.runtime, home / ".secret" / "inside"))
        self.assertIn("not one of your visible folders", open_path(actor.runtime, Path("/etc")))
        self.assertEqual(spawned, [])


if __name__ == "__main__":
    unittest.main()


class ThunarScreen:
    """Thunar's location box, as accessibility shows it after Ctrl+L, and moving the window by it."""

    def __init__(self, desk, wid, folder: Path) -> None:
        self.desk = desk
        self.wid = wid
        self.folder = folder
        self.box_shown = False
        self.moves: list[str] = []

    def location(self, wid, wait=2.0):
        return str(self.folder) + "/" if self.box_shown else None

    def go_location(self, wid, old, new, wait=3.0):
        if not self.box_shown or old != str(self.folder) + "/":
            return "missing"
        self.moves.append(new)
        self.folder = Path(new.rstrip("/"))
        self.desk.set_title(self.wid, f"{self.folder.name} - Thunar")
        return "pressed"


class InWindowTests(unittest.TestCase):
    def _thunar(self):
        from tests.test_keyactions import KeyDesk

        desk = KeyDesk()
        home = _home()
        wid = desk.add("thunar thunar", "Projects - Thunar")
        desk.active = desk.panel
        screen = ThunarScreen(desk, wid, home / "Desktop" / "Projects")
        desk.on_key = lambda combo: setattr(screen, "box_shown", combo == "ctrl+l" or (screen.box_shown and
                                                                                        combo != "Escape"))
        spawned: list[tuple[str, ...]] = []
        actor = Actor(desk, CancelToken(), spawn=lambda argv: spawned.append(tuple(argv)), screen=screen, effects=memory_log())
        actor.runtime.home = home
        return actor, spawned, home, screen

    def test_what_folders_are_here_reads_the_folder_the_window_shows(self):
        actor, spawned, home, screen = self._thunar()
        self.assertEqual(actor.accept("what folders are here"),
                         "I see 2 folders in Projects. 1, Apps-Web. 2, Robotics-Sim. Say go into, and a name, or open "
                         "number one.")
        self.assertFalse(screen.box_shown)
        self.assertEqual(actor.accept("open number two"), "The folder Robotics-Sim is open.")
        self.assertEqual(screen.moves, [str(home / "Desktop" / "Projects" / "Robotics-Sim") + "/"])
        self.assertEqual(spawned, [])

    def test_go_into_moves_the_same_window_and_open_a_name_is_claimed_here(self):
        actor, spawned, home, screen = self._thunar()
        self.assertEqual(actor.accept("go into robotics sim"), "In Robotics-Sim.")
        self.assertEqual(actor.desktop.title(screen.wid), "Robotics-Sim - Thunar")
        self.assertEqual(spawned, [])
        screen.folder = home / "Desktop" / "Projects"
        actor.desktop.set_title(screen.wid, "Projects - Thunar")
        self.assertEqual(actor.accept("open apps web"), "In Apps-Web.")
        self.assertEqual(actor.accept("go into sailing"), "There is no folder called sailing here.")

    def test_outside_the_file_manager_it_says_so(self):
        actor, spawned, home = _actor()
        self.assertTrue(actor.accept("what folders are here").startswith("Use this in the file manager."))
