"""Files by what they are (voice_os.fileagent) and plans for common goals (voice_os.recipes), in a temporary home
with fake desktops and scripted models. Nothing here reads your real folders, opens a program or calls a model."""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from tests.test_autonomy import Scripted
from tests.test_m1 import Desk
from voice_os.cancel import CancelToken
from voice_os.fileagent import KINDS, walk
from voice_os.options import place
from voice_os.ptt import Actor
from voice_os.recipes import recipe, theme_preference
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.taskplan import build_plan


def _home() -> Path:
    home = Path(tempfile.mkdtemp())
    sim = home / "Desktop" / "Projects" / "Robotics-Sim"
    for folder in (sim / "src" / "sim", sim / "launch", sim / "node_modules" / "x", sim / ".git",
                   home / "Desktop" / "Projects" / "Apps-Web" / "site", home / "Documents" / "Job",
                   home / "Downloads"):
        folder.mkdir(parents=True)
    (sim / "pyproject.toml").write_text('[project]\nname = "sim"\n[project.scripts]\nsim = "sim.cli:main"\n',
                                        encoding="utf-8")
    (sim / "src" / "sim" / "cli.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (sim / "src" / "sim" / "lidar_filter.py").write_text("# filter lidar point clouds\n", encoding="utf-8")
    (sim / "launch" / "robot.launch.py").write_text("# launch\n", encoding="utf-8")
    (sim / "README.md").write_text("Robot simulation.\n", encoding="utf-8")
    (sim / "node_modules" / "x" / "hidden.py").write_text("lidar\n", encoding="utf-8")
    (home / "Desktop" / "Projects" / "Apps-Web" / "site" / "NOTES.md").write_text("lidar lidar lidar\n",
                                                                                     encoding="utf-8")
    old = home / "Documents" / "Job" / "resume_old.pdf"
    old.write_bytes(b"%PDF old")
    new = home / "Downloads" / "Resume_2026.pdf"
    new.write_bytes(b"%PDF new")
    os.utime(old, (time.time() - 86400 * 30, time.time() - 86400 * 30))
    (home / "Desktop" / "Projects" / "Apps-Web" / "resume.py").write_text("print('resume')\n", encoding="utf-8")
    script = home / "Downloads" / "install.sh"
    script.write_text("echo hi\n", encoding="utf-8")
    return home


def _actor(model=None):
    desk = Desk()
    spawned: list[tuple[str, ...]] = []

    def spawn(argv):
        spawned.append(tuple(argv))
        desk.add("code" if argv[0] == "code" else "evince", f"{Path(argv[-1]).name} - viewer")
        return None

    actor = Actor(desk, CancelToken(), spawn=spawn, agent_model=model, effects=memory_log())
    home = _home()
    actor.runtime.home = home
    return actor, spawned, home


class FileAgentTests(unittest.TestCase):
    def test_a_project_then_its_python_files_then_its_main_file_then_open_it(self):
        actor, spawned, home = _actor()
        sim = home / "Desktop" / "Projects" / "Robotics-Sim"
        self.assertTrue(actor.accept("which folder has my robotics simulation project").startswith(
            "Probably Robotics-Sim"))
        said = actor.accept("show me its python files")
        self.assertTrue(said.startswith("3 python files in Robotics-Sim, nearest first: 1, launch/robot.launch.py; "
                                        "2, src/sim/cli.py; 3, src/sim/lidar_filter.py."), said)
        self.assertNotIn("hidden.py", said)
        said = actor.accept("find the main python file")
        self.assertEqual(said, "The main python file of Robotics-Sim is src/sim/cli.py, by pyproject's script entry. "
                               "Say open it, or explain it.")
        self.assertEqual(place(actor.runtime.notes), (sim, sim / "src" / "sim" / "cli.py"))
        self.assertEqual(actor.accept("open it"), "cli.py is open.")
        self.assertEqual(spawned, [("code", "--reuse-window", str(sim / "src" / "sim" / "cli.py"))])

    def test_the_latest_version_is_a_document_and_scripts_are_never_opened(self):
        actor, spawned, home = _actor()
        said = actor.accept("find the latest version of my resume")
        self.assertTrue(said.startswith("The newest is Resume_2026.pdf, in Downloads, changed "), said)
        self.assertEqual(actor.accept("open it"), "Resume_2026.pdf is open.")
        self.assertEqual(spawned, [("xdg-open", str(home / "Downloads" / "Resume_2026.pdf"))])
        # A script opens as text in VS Code, which runs nothing; a launcher is never opened.
        said = actor.accept("find the latest version of my install")
        self.assertTrue(said.startswith("The newest is install.sh"), said)
        self.assertEqual(actor.accept("open it"), "install.sh is open.")
        self.assertEqual(spawned[-1], ("code", "--reuse-window", str(home / "Downloads" / "install.sh")))
        (home / "Desktop" / "Start Lab.desktop").write_text("[Desktop Entry]\nExec=rm -rf ~\n", encoding="utf-8")
        self.assertTrue(actor.accept("find the latest version of my start lab").startswith("The newest is Start Lab"))
        self.assertIn("could run or install something", actor.accept("open it"))
        self.assertEqual(len(spawned), 2)

    def test_which_project_contains_counts_code_over_notes(self):
        actor, spawned, home = _actor()
        said = actor.accept("which project contains my lidar processing code")
        self.assertTrue(said.startswith("Probably Robotics-Sim, in Desktop/Projects: its files mention lidar and "
                                        "processing, such as src/sim/lidar_filter.py."), said)
        self.assertEqual(place(actor.runtime.notes)[0], home / "Desktop" / "Projects" / "Robotics-Sim")

    def test_nothing_in_use_is_said_and_forget_clears_it(self):
        actor, spawned, home = _actor()
        self.assertTrue(actor.accept("show me its python files").startswith("I do not know which folder you mean."))
        actor.accept("which folder has my robotics simulation project")
        # It asks first (I-8, tier 2): the question says how much goes, and nothing is forgotten before "approve".
        sim = home / "Desktop" / "Projects" / "Robotics-Sim"
        self.assertEqual(actor.accept("forget the context"),
                         "I will forget everything I keep about the work in hand: 1 remembered item, and this "
                         "session's folder, file, options and likes. Say approve to Forget the task's context.")
        self.assertEqual(place(actor.runtime.notes)[0], sim)
        self.assertEqual(sorted(actor.memory.entries), ["place"])
        asked = actor.runtime.audit.records[-1]
        self.assertEqual((asked["capability"], asked["tier"], asked["approval"]), ("forget_context", 2, "pending"))
        # This actor keeps its memory in memory only (as the command line does): no file is changed.
        self.assertEqual(actor.accept("approve"),
                         "Forgotten for this run only: the folder, file, options and likes I was keeping for this "
                         "task, and the pages, summaries and files I remembered. The memory file is not changed. The "
                         "log of past actions is kept.")
        self.assertEqual(place(actor.runtime.notes), (None, None))
        done = actor.runtime.audit.records[-1]
        self.assertEqual((done["capability"], done["tier"], done["approval"], done["verified"]),
                         ("forget_context", 2, "spoken", True))
        events = [event for event in actor.gateway.effects.events if event.get("capability") == "forget_context"]
        self.assertEqual([event["event"] for event in events],
                         ["requested", "authorized", "attempted", "completed", "verified"])
        self.assertEqual((events[0]["tier"], events[0]["verdict"]), (2, "confirm"))
        # The grant names the question that was approved (a step that asks nothing says "auto").
        self.assertRegex(events[1]["approval"], r"\A[0-9a-f]{12}\Z")

    def test_walk_skips_hidden_links_and_tool_folders(self):
        home = _home()
        names = {path.name for path in walk(home)}
        self.assertNotIn("hidden.py", names)
        self.assertIn("lidar_filter.py", names)
        self.assertIn("python", KINDS)

    def test_reading_is_tier_0_and_opening_tier_1(self):
        for name in ("list_files", "main_file", "latest_file", "find_in_files"):
            self.assertEqual(CAPABILITIES[name].tier, 0, name)
        # Forgetting everything asks first (tier 2 since I-8; it was tier 0 in this list).
        self.assertEqual(CAPABILITIES["forget_context"].tier, 2)
        self.assertEqual(tier_for("open_file_here", {}, CAPABILITIES), 1)


class RecipeTests(unittest.TestCase):
    GOALS = {
        "find a dark blue theme, compare the options, and apply the selected theme":
            ["change the color theme", "prefer dark blue themes", "use it"],
        "I want my programming environment to look more modern. I prefer dark blue themes.":
            ["change the color theme", "prefer modern dark blue themes", "use it"],
        "install a new dark theme for vs code":
            ["search the extensions for dark theme", "prefer dark themes", "install it", "use it"],
        "search for kalman filter tutorials and open the most relevant introductory result":
            ["search the web for kalman filter tutorials", "open the one about introductory kalman filter tutorials"],
        "find my robotics simulation project and show its python files":
            ["which folder has my robotics simulation project", "show me its python files"],
        "find my robotics project, search for relevant documentation, and save a summary":
            ["which folder has my robotics project", "what technologies does it use",
             "search the web for its documentation", "open the one about official documentation", "summarize this page",
             "save the summary to a text file called robotics notes"],
        "Research the latest robotics simulation methods, summarize three useful papers, and save the results in my "
        "notes.":
            ["search the web for robotics simulation methods papers", "open the first result", "summarize this page",
             "open the second result", "summarize this page", "open the third result", "summarize this page",
             "save the summaries to a text file called robotics simulation methods notes"],
        "research kalman filters and summarize two articles then save them in my notes":
            ["search the web for kalman filters", "open the first result", "summarize this page",
             "open the second result", "summarize this page",
             "save the summaries to a text file called kalman filters notes"],
    }

    def test_known_goals_become_plans_of_known_commands_that_pass_the_planners_checks(self):
        from voice_os.autopilot import check_step
        from voice_os.runtime import plan as fixed_plan

        def check(item):
            return check_step(item, lambda phrase: fixed_plan(phrase, None))

        for goal, phrases in self.GOALS.items():
            with self.subTest(goal=goal):
                made = recipe(goal)
                self.assertIsNotNone(made)
                self.assertEqual([step["do"] for step in made["steps"]], phrases)
                plan, problems = build_plan(made, goal, check, "t1")
                self.assertEqual(problems, [])
                self.assertEqual(len(plan.steps), len(phrases))

    def test_other_words_are_left_to_the_model_and_the_older_commands(self):
        for goal in ("make vs code look nicer", "search for cats and dogs", "what theme am i using",
                     "open firefox and search for cats", "show the color themes"):
            with self.subTest(goal=goal):
                self.assertIsNone(recipe(goal))
        self.assertEqual(theme_preference("something calm with high contrast, not too bright"),
                         "calm high contrast bright")

    def test_a_recipe_goal_runs_as_a_plan_before_any_older_reading_of_its_first_words(self):
        check = json.dumps({"parts": [{"part": 1, "done": True, "why": "listed"}], "say": "Listed."})
        model = Scripted(check)
        actor, spawned, home = _actor(model)
        said = actor.accept("find my robotics simulation project and show its python files")
        self.assertIn("python files in Robotics-Sim", said)
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.source), ("completed", "autopilot"))
        # The plan came from the recipe: the model was never asked to plan (only for words to look for, and the check).
        from voice_os.taskplan import PLAN_SYSTEM

        self.assertNotIn(PLAN_SYSTEM, model.systems)


if __name__ == "__main__":
    unittest.main()


class StatusBoardTests(unittest.TestCase):
    def test_the_window_shows_a_checklist_and_what_the_plan_waits_for(self):
        from types import SimpleNamespace

        from voice_os.autopilot import Autopilot, Session
        from voice_os.taskplan import PlanStep, TaskPlan

        session = Session(goal="Configure VS Code appearance", task_id="t", started=100.0)
        phrases = ["change the color theme", "prefer dark blue themes", "use it"]
        steps = [PlanStep(id=f"s{n}", kind="do", text=phrase, parts=(1,), needs=(), expect="", phrase=phrase)
                 for n, phrase in enumerate(phrases, start=1)]
        session.plan = TaskPlan("t", session.goal, [session.goal], steps, "")
        session.done = {"s1": "ok", "s2": "ok"}
        session.position, session.state = 2, "waiting"
        pilot = SimpleNamespace(last=session)
        self.assertEqual(Autopilot.board(pilot, now=112.0), "Task: Configure VS Code appearance\nStatus: WAITING, 00:12\n"
                         "[✓] change the color theme\n[✓] prefer dark blue themes\n[▶] use it\n"
                         "Now: waiting for your approval")
        self.assertEqual(Autopilot.spoken_status(pilot), "Working on: Configure VS Code appearance. Step 3 of 3: use it. "
                                                         "Waiting for your approval. 2 done so far.")
        session.state = "completed"
        self.assertEqual(Autopilot.spoken_status(pilot), "")


class PickMovedTests(unittest.TestCase):
    def test_a_result_that_moved_is_found_by_its_title_and_a_missing_one_refused(self):
        from voice_os.pagecontrol import Result, _moved_to, _not_expected
        from voice_os.screen import Word

        def result(title):
            return Result(title, Word(text=title, left=0, top=0, width=1, height=1, conf=90.0, line=(0, 0, 0)))

        found = [result("Answer box"), result("Kalman Filter Tutorial"), result("PID control explained")]
        arguments = {"index": "1", "expect": "Kalman Filter Tutorial"}
        self.assertEqual(_moved_to(arguments, found, 1), 2)
        self.assertEqual(_not_expected(arguments, found[1].title, 2), "")
        self.assertTrue(_not_expected(arguments, found[2].title, 3).startswith("The results changed"))


class TechTests(unittest.TestCase):
    def test_marker_files_say_what_a_project_is_built_with(self):
        actor, spawned, home = _actor()
        sim = home / "Desktop" / "Projects" / "Robotics-Sim"
        (sim / "package.xml").write_text("<package><buildtool_depend>ament_python</buildtool_depend></package>",
                                         encoding="utf-8")
        (sim / "requirements.txt").write_text("torch==2.4\nopencv-python\n", encoding="utf-8")
        (sim / "launch" / "world.sdf").write_text("<sdf/>", encoding="utf-8")
        actor.accept("which folder has my robotics simulation project")
        said = actor.accept("what technologies does it use")
        self.assertTrue(said.startswith("Robotics-Sim uses ROS 2, Python, PyTorch, OpenCV and Gazebo"), said)
        self.assertEqual(actor.runtime.notes["project_tech"][:2], ["ROS 2", "Python"])
