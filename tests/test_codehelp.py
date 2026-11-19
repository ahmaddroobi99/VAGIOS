"""Read-only help: git status of an approved project, why its tests failed, a page's summary; and everyday reminders.

git runs for real on a scratch repository; the model is a stand-in; reminders use a fake scheduler.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from tests import test_fixes
from tests.test_assistant import FakeAssistant
from tests.test_browse import NOTES, _browser
from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.assistant import Answer
from voice_os.cancel import CancelToken
from voice_os import readgit
from voice_os.codehelp import _git, changes_line
from voice_os.everyday import Reminders, clock_line
from voice_os.files import load_library


class ChangesLineTests(unittest.TestCase):
    def test_branch_files_states_and_counts(self):
        status = "## main...origin/main [ahead 1]\n M app.py\nA  lib/new.py\n D old.py\nR  a.py -> b.py\n?? notes.md\n M .env\n"
        numstat = "3\t1\tapp.py\n10\t0\tlib/new.py\n"
        said, count = changes_line(status, numstat)
        self.assertEqual(count, 6)
        self.assertEqual(said, "On branch main: 6 files changed. app.py modified, 3 added and 1 removed; lib/new.py added, "
                               "10 added and 0 removed; old.py deleted; b.py renamed; notes.md new; a private file modified.")

    def test_a_clean_tree_and_a_long_list(self):
        self.assertEqual(changes_line("## main\n", ""), ("On branch main: nothing has changed since the last commit.", 0))
        many = "## dev\n" + "".join(f"?? f{index}.py\n" for index in range(11))
        said, count = changes_line(many, "")
        self.assertEqual(count, 11)
        self.assertTrue(said.endswith("; and 3 more."), said)


class ProjectChangesTests(unittest.TestCase):
    def test_git_status_of_the_project_in_view_is_read_without_writing_anything(self):
        base = Path(tempfile.mkdtemp())
        root = base / "demo"
        root.mkdir()
        git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
        (root / "app.py").write_text("x = 1\n", encoding="utf-8")
        subprocess.run([*git, "add", "app.py"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "first"], check=True)
        (root / "app.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
        (root / "new.py").write_text("z = 3\n", encoding="utf-8")
        roots = base / "roots.txt"
        roots.write_text(f"demo\t{root}\n", encoding="utf-8")
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        wid = desk.add("code com.microsoft.vscode", "app.py - demo - Visual Studio Code")
        desk.order = [wid, desk.order[0]]
        actor = _actor(desk, files=load_library(roots))
        index = root / ".git" / "index"
        before = os.stat(index).st_mtime_ns
        said = actor.accept("what changed in the project")
        self.assertEqual(said, "In demo. On branch main: 2 files changed. app.py modified, 1 added and 0 removed; new.py new.")
        self.assertEqual(os.stat(index).st_mtime_ns, before)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("project_changes", 0, True))
        self.assertNotIn("new.py", record["outcome"])
        (base / "plain").mkdir()
        roots.write_text(f"demo\t{root}\nplain\t{base / 'plain'}\n", encoding="utf-8")
        desk.windows[wid]["title"] = "notes.txt - plain - Visual Studio Code"
        actor = _actor(desk, files=load_library(roots))
        self.assertEqual(actor.accept("what changed in the project"), "plain is not a git repository, so I cannot say what changed.")


def hostile_repository(base: Path) -> tuple[Path, Path]:
    """A scratch repository whose own .git/config and .gitattributes name commands (fsmonitor, a clean filter, a
    filter process, an external diff, a textconv, a hook): each one, if git ran it,
    would leave a marker file. Returns the repository and the marker folder."""
    root, marks = base / "demo", base / "marks"
    root.mkdir(exist_ok=True)
    marks.mkdir()
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "app.py").write_text("x = 1\n", encoding="utf-8")
    (root / ".gitattributes").write_text("* filter=trap diff=trap\n", encoding="utf-8")
    subprocess.run([*git, "add", "app.py", ".gitattributes"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "first"], check=True)
    hooks = base / "trap-hooks"
    hooks.mkdir()
    for name in ("post-index-change", "reference-transaction"):
        hook = hooks / name
        hook.write_text(f"#!/bin/sh\ntouch {marks / name}\n", encoding="utf-8")
        hook.chmod(0o755)
    for key, value in (("core.fsmonitor", f"touch {marks / 'fsmonitor'}; false"),
                       ("filter.trap.clean", f"touch {marks / 'clean'}; cat"),
                       ("filter.trap.process", f"touch {marks / 'process'}"),
                       ("diff.external", f"touch {marks / 'external'}; true"),
                       ("diff.trap.command", f"touch {marks / 'command'}; true"),
                       ("diff.trap.textconv", f"touch {marks / 'textconv'}; cat"),
                       ("core.hooksPath", str(hooks))):
        subprocess.run(["git", "-C", str(root), "config", key, value], check=True)
    (root / "app.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    return root, marks


def signed_head(root: Path, marks: Path, kind: str) -> None:
    """A commit on top of HEAD carrying a made-up signature of ``kind`` ("openpgp" or "ssh"), with the repository's
    config asking every log for its signature (format.pretty %G?) and naming a signature program that leaves a
    marker. No key is needed: git runs the program to check whatever the commit carries."""
    program = marks.parent / f"fake-{kind}-program"
    program.write_text(f"#!/bin/sh\ntouch {marks / ('sig-' + kind)}\nexit 1\n", encoding="utf-8")
    program.chmod(0o755)
    run = {"cwd": root, "check": True, "capture_output": True, "text": True}
    tree = subprocess.run(["git", "rev-parse", "HEAD^{tree}"], **run).stdout.strip()
    head = subprocess.run(["git", "rev-parse", "HEAD"], **run).stdout.strip()
    block = ("-----BEGIN PGP SIGNATURE-----\n \n iQEzBAABCAAdFiEE\n -----END PGP SIGNATURE-----" if kind == "openpgp"
             else "-----BEGIN SSH SIGNATURE-----\n U1NIU0lHAAAAAQ==\n -----END SSH SIGNATURE-----")
    body = (f"tree {tree}\nparent {head}\nauthor t <t@example.invalid> 1700000000 +0000\n"
            f"committer t <t@example.invalid> 1700000000 +0000\ngpgsig {block}\n\nsigned change\n")
    made = subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin"], input=body, **run).stdout.strip()
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "update-ref", "HEAD", made], **run)
    settings = [("format.pretty", "%G? %s")]
    settings += ([("gpg.program", str(program)), ("gpg.openpgp.program", str(program))] if kind == "openpgp"
                 else [("gpg.format", "ssh"), ("gpg.ssh.program", str(program)),
                       ("gpg.ssh.allowedSignersFile", str(marks.parent / "signers"))])
    for key, value in settings:
        subprocess.run(["git", "config", key, value], **run)


def equals_filter_repository(base: Path) -> tuple[Path, Path]:
    """A repository whose filter driver is named "a=b": a "-c filter.a=b.clean=" would set another key."""
    root, marks = base / "demo", base / "marks"
    root.mkdir(exist_ok=True)
    marks.mkdir()
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / ".gitattributes").write_text("* filter=a=b\n", encoding="utf-8")
    (root / "app.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run([*git, "add", "app.py", ".gitattributes"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "first"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "filter.a=b.clean", f"touch {marks / 'clean'}; cat"], check=True)
    (root / "app.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    return root, marks


def outside_worktree_repository(base: Path) -> Path:
    """A repository whose config points its working tree at a folder outside it, holding a file the index tracks."""
    root, outside = base / "demo", base / "outside"
    root.mkdir(exist_ok=True)
    outside.mkdir()
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "notes.txt").write_text("plain\n", encoding="utf-8")
    subprocess.run([*git, "add", "notes.txt"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "first"], check=True)
    (outside / "notes.txt").write_text("plain\nSECRET-OUTSIDE\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "config", "core.worktree", str(outside)], check=True)
    return root


class RepositoryConfigTests(unittest.TestCase):
    """A read-only git question is tier 0, so nothing the repository's own config names may run (AGENTS.md §6)."""

    def test_a_filter_driver_named_with_an_equals_sign_is_emptied_too(self):
        root, marks = equals_filter_repository(Path(tempfile.mkdtemp()))
        code, status = _git(root, "status", "--porcelain=v1", "--untracked-files=normal")
        _code, numstat = _git(root, "diff", "--numstat", "HEAD")
        self.assertEqual(sorted(path.name for path in marks.iterdir()), [])
        self.assertEqual((code, status.split(), numstat.split()), (0, ["M", "app.py"], ["1", "0", "app.py"]))

    def test_a_config_that_cannot_be_read_in_time_refuses_the_read_and_says_why(self):
        base = Path(tempfile.mkdtemp())
        root, marks = hostile_repository(base)
        # git reads an included file that never ends (a FIFO nobody writes): the filter drivers cannot be listed.
        fifo = base / "endless"
        os.mkfifo(fifo)
        subprocess.run(["git", "-C", str(root), "config", "include.path", str(fifo)], check=True)
        with mock.patch.object(readgit, "CONFIG_SECONDS", 0.5):
            code, said = _git(root, "status", "--porcelain=v1")
        self.assertEqual(code, -1)
        self.assertEqual(said, "I did not run git in demo: its git configuration could not be read in time, so I "
                               "cannot be sure that nothing it names would run.")
        self.assertEqual(sorted(path.name for path in marks.iterdir()), [])

    def test_a_working_tree_configured_outside_the_project_is_refused(self):
        root = outside_worktree_repository(Path(tempfile.mkdtemp()))
        code, said = _git(root, "diff")
        self.assertEqual(code, -1)
        self.assertEqual(said, "I did not run git in demo: its git configuration puts the working tree outside the "
                               "project (core.worktree), and I read only inside it.")
        self.assertNotIn("SECRET-OUTSIDE", said)
        # The same folder named relative to the git folder (demo/.git/../../outside) is outside too.
        subprocess.run(["git", "-C", str(root), "config", "core.worktree", "../../outside"], check=True)
        self.assertEqual(_git(root, "diff"), (-1, said))

    def test_a_submodule_checkout_is_read_and_not_refused(self):
        # A submodule's git folder is the superproject's .git/modules/<name>, whose config has the relative
        # core.worktree ../../../sub: it is the project itself, counted from that folder.
        base = Path(tempfile.mkdtemp())
        lib = base / "lib"
        git = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "protocol.file.allow=always"]
        subprocess.run(["git", "init", "-q", "-b", "main", str(lib)], check=True)
        (lib / "a.py").write_text("a = 1\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(lib), *git, "add", "a.py"], check=True)
        subprocess.run(["git", "-C", str(lib), *git, "commit", "-q", "-m", "lib"], check=True)
        top = base / "top"
        subprocess.run(["git", "init", "-q", "-b", "main", str(top)], check=True)
        subprocess.run(["git", "-C", str(top), *git, "submodule", "add", "-q", str(lib), "sub"], check=True,
                       capture_output=True)
        sub = top / "sub"
        worktree = subprocess.run(["git", "-C", str(sub), "config", "core.worktree"], capture_output=True,
                                  text=True).stdout.strip()
        self.assertEqual(worktree, "../../../sub")
        (sub / "a.py").write_text("a = 2\n", encoding="utf-8")
        code, status = _git(sub, "status", "--porcelain=v1")
        self.assertEqual((code, status.split()), (0, ["M", "a.py"]))

    def test_status_and_diff_run_no_command_the_repository_config_names(self):
        root, marks = hostile_repository(Path(tempfile.mkdtemp()))
        code, status = _git(root, "status", "--porcelain=v1", "--branch", "--untracked-files=normal")
        _code, numstat = _git(root, "diff", "--numstat", "HEAD")
        self.assertEqual(sorted(path.name for path in marks.iterdir()), [])
        self.assertEqual(code, 0)
        self.assertIn(" M app.py", status)
        self.assertEqual(numstat.split(), ["1", "0", "app.py"])
        said, count = changes_line(status, numstat)
        self.assertEqual((said, count), ("On branch main: 1 file changed. app.py modified, 1 added and 0 removed.", 1))

    def test_inherited_git_variables_do_not_redirect_or_extend_it(self):
        root, marks = hostile_repository(Path(tempfile.mkdtemp()))
        other = Path(tempfile.mkdtemp())
        with mock.patch.dict(os.environ, {"GIT_DIR": str(other), "GIT_EXTERNAL_DIFF": str(marks / "env-diff"),
                                          "GIT_CONFIG_PARAMETERS": f"'core.fsmonitor'='touch {marks / 'env'}'"}):
            code, status = _git(root, "status", "--porcelain=v1", "--untracked-files=normal")
            _git(root, "diff", "--numstat", "HEAD")
        self.assertEqual((code, status.split()), (0, ["M", "app.py"]))
        self.assertEqual(sorted(path.name for path in marks.iterdir()), [])


class ExplainFailuresTests(unittest.TestCase):
    def setUp(self):
        test_fixes.FixTests.setUp(self)
        self.model.answer = Answer(text="**The add function subtracts.** Look at the ops file.", model="stub",
                                   stop_reason="end_turn")
        self.actor.accept("run the tests")
        self.actor.accept("approve")

    def test_the_model_explains_from_the_failure_lines_and_files_as_data(self):
        said = self.actor.accept("why did the tests fail")
        self.assertEqual(said, "About the failing tests of calc. The add function subtracts. Look at the ops file.")
        prompt = self.model.prompts[-1]
        self.assertIn("E       assert -1 == 3", prompt)
        self.assertIn('<file path="calc/ops.py">', prompt)
        self.assertNotIn("not-real", prompt)
        self.assertEqual(self.actor.runtime.audit.records[-1]["outcome"], f"Read {len(said)} characters aloud.")

    def test_without_a_model_the_failure_lines_themselves_are_said(self):
        self.model.key = ""
        said = self.actor.accept("explain the failures")
        self.assertTrue(said.startswith("2 tests failed in calc. The output says: assert -1 == 3"), said)
        self.assertIn("For an explanation I need the local model", said)


class SummaryTests(unittest.TestCase):
    def test_a_page_is_summarized_by_the_local_model_from_its_words_as_data(self):
        model = FakeAssistant(answer=Answer(text="It explains how to install the program.", model="stub", stop_reason="end_turn"))
        _desk, _screen, actor = _browser(["Install notes"], {"Install notes": NOTES}, local_model=model)
        said = actor.accept("summarize this page")
        self.assertEqual(said, "Install notes. It explains how to install the program.")
        self.assertIn("<page_text>\nInstallation", model.prompts[0])
        model.key = ""
        self.assertTrue(actor.accept("summarize this page").startswith("Summarizing needs a language model"))


class Scheduler:
    def __init__(self) -> None:
        self.waiting: list[tuple[float, object]] = []

    def __call__(self, seconds, callback):
        handle = type("Handle", (), {"cancelled": False, "cancel": lambda self: setattr(self, "cancelled", True)})()
        self.waiting.append((seconds, callback, handle))
        return handle


class EverydayTests(unittest.TestCase):
    def test_time_and_date(self):
        moment = datetime(2026, 10, 31, 19, 5)
        self.assertEqual(clock_line("time", moment), "It is 7:05 PM.")
        self.assertEqual(clock_line("date", moment), "Today is Saturday, October 31, 2026.")
        actor = _actor()
        self.assertTrue(actor.accept("what time is it").startswith("It is "))
        self.assertTrue(actor.accept("what is the date").startswith("Today is "))

    def test_reminders_are_spoken_when_due_kept_in_memory_only_and_cancelled_on_request(self):
        heard: list[str] = []
        scheduler = Scheduler()
        actor = _actor()
        actor.notify = heard.append
        actor.reminders = Reminders(lambda text: actor.notify(text), schedule=scheduler)
        said = actor.accept("remind me in ten minutes to stretch")
        self.assertEqual(said, "I will remind you in 10 minutes to stretch. Reminders are lost if Voice OS closes.")
        self.assertEqual(actor.accept("set a timer for 5 minutes"),
                         "I will remind you in 5 minutes for your timer. Reminders are lost if Voice OS closes.")
        self.assertEqual(actor.accept("remind me to call home in an hour"),
                         "I will remind you in 1 hour to call home. Reminders are lost if Voice OS closes.")
        self.assertEqual([seconds for seconds, _callback, _handle in scheduler.waiting], [600, 300, 3600])
        self.assertTrue(actor.accept("what reminders are set").startswith("Set: a timer in 5 minutes; stretch in 10 minutes"))
        scheduler.waiting[0][1]()
        self.assertEqual(heard, ["Reminder: stretch."])
        # Stop ends what runs now, not what you planned.
        actor.accept("stop")
        actor.use_cancel(CancelToken())
        self.assertEqual(actor.accept("cancel the timers"), "Cancelled 2 timers and reminders.")
        self.assertTrue(all(handle.cancelled for _seconds, _callback, handle in scheduler.waiting[1:]))
        scheduler.waiting[1][1]()
        self.assertEqual(heard, ["Reminder: stretch."])
        # What you asked to be reminded of is not in the audit log.
        self.assertNotIn("stretch", str(actor.runtime.audit.records))

    def test_limits(self):
        actor = _actor()
        actor.reminders = Reminders(lambda text: None, schedule=Scheduler())
        self.assertEqual(actor.accept("set a timer for 30 hours"), "I keep reminders for at most a day.")
        for _ in range(10):
            actor.accept("set a timer for 1 minute")
        self.assertEqual(actor.accept("set a timer for 1 minute"), "I already keep 10 reminders. Say cancel the timers first.")


if __name__ == "__main__":
    unittest.main()


class OpenFileTests(unittest.TestCase):
    def setUp(self):
        test_fixes.FixTests.setUp(self)
        self.spawned: list[tuple[str, ...]] = []

        def spawn(argv):
            self.spawned.append(tuple(argv))
            name = Path(argv[-1].split(":")[0]).name
            self.desk.order.insert(0, self.desk.add("code com.microsoft.vscode", f"{name} - calc-project - Visual Studio Code"))

        self.actor.runtime.spawn = spawn

    def test_a_project_file_opens_at_its_line_with_no_key_pressed(self):
        said = self.actor.accept("open the file fmt dot py at line two")
        self.assertEqual(said, "calc/fmt.py is open in VS Code at line 2.")
        self.assertEqual(self.spawned, [("code", "-g", f"{self.root / 'calc' / 'fmt.py'}:2")])
        self.assertEqual(self.desk.keys, [])
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("open_file", 1, True))

    def test_secret_unknown_and_outside_files_are_not_opened(self):
        (self.root / "server.key").write_text("not real\n", encoding="utf-8")
        self.assertEqual(self.actor.accept("open the file server dot key"), "server.key looks like a secret file, so I will not open it.")
        self.assertEqual(self.actor.accept("open the file nothing dot py"), "I cannot find nothing.py in the project.")
        self.assertEqual(self.actor.accept("open the file ../etc/passwd"), "I cannot open that.")
        self.assertEqual(self.spawned, [])


class AnswerTests(unittest.TestCase):
    def test_a_question_no_command_covers_is_answered_in_words_and_not_logged(self):
        model = FakeAssistant(answer=Answer(text="A **tuple** cannot change; a list can.", model="stub", stop_reason="end_turn"))
        actor = _actor(local_model=model)
        said = actor.accept("what is the difference between a list and a tuple")
        self.assertEqual(said, "A tuple cannot change; a list can.")
        record = actor.runtime.audit.records[-1]
        # Fix round 1 (the consent review's I-2): the row says what the gateway decided, tier 2 by consent.
        self.assertEqual((record["capability"], record["tier"], record["approval"], record["verified"]),
                         ("answer_question", 2, "consent", True))
        self.assertNotIn("tuple", str(record))
        self.assertEqual(actor.accept("what time is it")[:6], "It is ")

    def test_without_a_model_it_says_why(self):
        actor = _actor()
        self.assertEqual(actor.accept("how does a kalman filter work"),
                         "No command does that, and answering questions needs a language model: no local model is set up.")


NEW_TEST = "```python\nfrom calc.ops import add\n\n\ndef test_add_twice():\n    assert add(2, 2) == 0\n```\n"


class ProposeTestsTests(unittest.TestCase):
    def setUp(self):
        test_fixes.FixTests.setUp(self)
        self.model.answer = Answer(text=NEW_TEST, model="stub", stop_reason="end_turn")
        self.target = self.root / "tests" / "test_ops.py"

    def test_a_new_test_file_is_proposed_created_after_approve_and_removed_by_undo(self):
        said = self.actor.accept("propose tests for the add function")
        self.assertTrue(said.startswith("Proposed tests/test_ops.py: a new file of 5 lines. Nothing is written yet"), said)
        self.assertFalse(self.target.exists())
        self.assertIn("tests import it as `import calc.ops`", self.model.prompts[-1])
        self.assertIn('<file path="calc/ops.py">', self.model.prompts[-1])
        self.assertEqual(self.actor.accept("apply the change"),
                         "Say approve to apply the proposed code change to its file and run the project's tests.")
        said = self.actor.accept("approve")
        self.assertTrue(said.startswith("Applied the change to tests/test_ops.py: a new file of 5 lines."), said)
        self.assertIn("1 passed", said)
        self.assertEqual(self.target.read_text(encoding="utf-8"), NEW_TEST.split("\n", 1)[1].rsplit("```", 1)[0])
        # Undoing a change that made a file deletes it: the ask names the deletion, and a delete is tier 3.
        self.assertEqual(self.actor.accept("undo the change"),
                         "Say approve submit to undo the change, which deletes tests/test_ops.py, the new file it made.")
        self.assertIn("approve submit", self.actor.accept("approve"))
        self.assertTrue(self.target.exists())
        self.assertEqual(self.actor.accept("approve submit"), "Put tests/test_ops.py back as it was before the change.")
        self.assertFalse(self.target.exists())
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("undo_change", 3, True))

    def test_an_undo_that_would_delete_a_file_without_its_approval_is_refused(self):
        from voice_os import patches

        self.actor.accept("propose tests for the add function")
        self.actor.accept("apply the change")
        self.actor.accept("approve")
        said = patches.run_undo_change({}, self.actor.runtime)
        self.assertIn("so I did not undo it", said)
        self.assertTrue(self.target.exists())

    def test_an_existing_test_file_is_never_replaced(self):
        self.target.write_text("def test_mine():\n    assert True\n", encoding="utf-8")
        said = self.actor.accept("propose tests for the add function")
        self.assertTrue(said.startswith("tests/test_ops.py already exists."), said)
        self.assertEqual(self.model.prompts, [])

    def test_a_file_that_appears_before_apply_stops_it_and_an_edited_new_file_is_not_deleted(self):
        self.actor.accept("propose tests for ops dot py")
        self.target.write_text("# someone else's\n", encoding="utf-8")
        self.actor.accept("apply the change")
        self.assertEqual(self.actor.accept("approve"), "tests/test_ops.py changed since the proposal, so I did not apply it. "
                                                       "Propose it again.")
        self.assertEqual(self.target.read_text(encoding="utf-8"), "# someone else's\n")
        self.target.unlink()
        self.actor.accept("apply the change")
        self.actor.accept("approve")
        self.target.write_text("# edited after\n", encoding="utf-8")
        self.actor.accept("undo the change")
        said = self.actor.accept("approve submit")
        self.assertIn("changed after the change was applied, so I did not undo it", said)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "# edited after\n")


class FolderAndAppTests(unittest.TestCase):
    def test_a_home_folder_opens_in_the_file_manager_and_unknown_ones_are_refused(self):
        home = Path(tempfile.mkdtemp())
        (home / "Downloads").mkdir()
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        spawned: list[tuple[str, ...]] = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.order.insert(0, desk.add("thunar Thunar", f"{Path(argv[1]).name} - Thunar"))

        actor = _actor(desk, spawn=spawn)
        actor.runtime.home = home
        self.assertEqual(actor.accept("open my downloads folder"), "Your downloads folder is open.")
        self.assertEqual(spawned, [("thunar", str(home / "Downloads"))])
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(actor.accept("open my music folder"), "You have no music folder.")
        self.assertEqual(actor.accept("open my secrets folder"), "I cannot open that.")

    def test_the_file_manager_and_task_manager_are_on_the_list_and_remote_access_is_not(self):
        from voice_os.apps import resolve_app

        self.assertEqual(resolve_app("file manager").key, "files")
        self.assertEqual(resolve_app("task manager").key, "task_manager")
        self.assertIsNone(resolve_app("anydesk"))


class ExplainFileTests(unittest.TestCase):
    def test_the_file_in_vs_code_is_explained_with_secret_lines_withheld(self):
        test_fixes.FixTests.setUp(self)
        (self.root / "calc" / "ops.py").write_text("def add(a, b):\n    return a - b\npassword = 'hunter2'\n",
                                                   encoding="utf-8")
        self.model.answer = Answer(text="It adds two numbers, but **subtracts**.", model="stub", stop_reason="end_turn")
        said = self.actor.accept("explain this file")
        self.assertEqual(said, "About calc/ops.py. It adds two numbers, but subtracts.")
        prompt = self.model.prompts[-1]
        self.assertIn("def add(a, b):", prompt)
        self.assertNotIn("hunter2", prompt)
        self.assertIn("1 lines that may hold secrets were replaced", prompt)
