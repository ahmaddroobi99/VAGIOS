"""The command allowlist's tiers and operand checks (voice_os.commands), by voice, in a model plan and in a run.

Each class is one finding of the 2026-11-08 security sweep: the line's tier from parse_line, registry.tier_for and
stepcheck.check_step, and, where the effect can be seen, a real run in a temporary project (its logs in a temporary
folder, never state/commands). Nothing reaches a network or the real projects: fetches come from stand-in
repositories in the same temporary folder.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_controls import _actor
from voice_os import commands
from voice_os.cancel import CancelToken
from voice_os.commands import RUN_COMMAND, parse_line, tier_of
from voice_os.files import ApprovedRoot, FileLibrary
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.runtime import plan
from voice_os.stepcheck import check_step
from tests.grants import with_grant


def _git(folder: Path, *argv: str) -> None:
    subprocess.run(["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", "-c", "commit.gpgsign=false",
                    *argv], cwd=folder, check=True, capture_output=True)


def _repository(folder: Path, text: str) -> Path:
    """A git repository with one commit of a.txt holding ``text``."""
    folder.mkdir(parents=True, exist_ok=True)
    _git(folder, "init", "-q")
    (folder / "a.txt").write_text(text)
    _git(folder, "add", "a.txt")
    _git(folder, "commit", "-q", "-m", "one")
    return folder


class _Project(unittest.TestCase):
    """An approved project "demo" in a temporary folder, its command logs in that folder too."""

    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.base = Path(self.folder.name)
        self.root = self.base / "demo"
        self.root.mkdir()
        logs = mock.patch.object(commands, "LOGS", self.base / "logs")
        logs.start()
        self.addCleanup(logs.stop)
        self.library = FileLibrary((ApprovedRoot("demo", self.root),))
        self.ctx = SimpleNamespace(files=self.library, notes={}, cancel=CancelToken(), desktop=None,
                                   home=self.folder.name)

    def run_line(self, line: str) -> str:
        return commands.run_command({"project": "demo", "line": line}, self.ctx)

    def logs(self) -> list[str]:
        folder = self.base / "logs"
        return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


class GitFetchTests(_Project):
    """s1-git-fetch-any-remote-tier-1: git fetch reaches only a remote the project already has."""

    ADDRESSES = ("git fetch https://example.invalid/x?d=1", "git fetch git@host:x/y.git", "git fetch ../other",
                 "git fetch ssh://example.invalid/x.git", "git fetch git://example.invalid/x.git", "git fetch ./other",
                 "git fetch .", "git fetch host:x", "git fetch x@host", "git fetch d=1", "git fetch x%2f",
                 "git fetch other/x", "git fetch origin?d=1")

    def test_an_address_or_a_folder_is_refused_by_voice_and_in_a_plan(self):
        for line in self.ADDRESSES:
            with self.subTest(line=line):
                said = parse_line(line)
                # Before: a CommandLine at tier 1, so it ran at once with no approval.
                self.assertIsInstance(said, str)
                self.assertIn("only the name of a remote", str(said))
                self.assertEqual(tier_of(line), 4)
                self.assertEqual(tier_for(RUN_COMMAND, {"project": "this", "line": line}, CAPABILITIES), 4)
                self.assertIsInstance(check_step({"run": line}, plan), str)

    def test_a_spoken_fetch_from_another_folder_fetches_nothing(self):
        _repository(self.root, "mine\n")
        _repository(self.base / "other", "theirs\n")
        actor = _actor(files=self.library)
        actor.runtime.notes["project"] = "demo"
        said = actor.accept("run command git fetch ../other")
        # Before: "Ran git fetch ../other in demo: it finished." and the stand-in's objects in demo's .git.
        self.assertEqual(said, "I did not run it: git fetch takes only the name of a remote the project already "
                               "has, such as origin, never an address or a folder.")
        self.assertFalse((self.root / ".git" / "FETCH_HEAD").exists())
        self.assertEqual(self.logs(), [])

    @with_grant("network", "spawn")
    def test_a_folder_that_is_no_remote_is_refused_when_it_runs_and_a_remote_still_fetches(self):
        _repository(self.root, "mine\n")
        _repository(self.root / "other", "theirs\n")
        _repository(self.base / "upstream", "upstream\n")
        _git(self.root, "remote", "add", "origin", str(self.base / "upstream"))
        # "other" is a plain name, so only the project's remotes, read when it runs, show it is a folder.
        self.assertEqual(tier_of("git fetch other"), 1)
        said = self.run_line("git fetch other")
        self.assertEqual(said, "I did not run it: other is not a remote of demo (its remotes: origin), and git "
                               "fetch takes only a remote the project already has.")
        self.assertFalse((self.root / ".git" / "FETCH_HEAD").exists())
        self.assertEqual(self.logs(), [])
        # A remote the project has, and the default remote, still fetch at tier 1 with no approval.
        for line in ("git fetch origin", "git fetch --prune origin", "git fetch", "git fetch --all --prune"):
            with self.subTest(line=line):
                self.assertEqual(tier_of(line), 1)
                said = self.run_line(line)
                self.assertTrue(said.startswith(f"Ran {line} in demo: it finished."), said)
        self.assertIn(str(self.base / "upstream"), (self.root / ".git" / "FETCH_HEAD").read_text())


class NamedEffectTests(_Project):
    """s1-publish-install-targets-tier-2: a target or script named for publishing waits for approve submit, and an
    install is refused by name; the list sees the name only, never what the Makefile runs."""

    PUBLISH = ("make deploy", "make push", "make release", "make deploy-prod", "npm run publish", "npm run release:minor",
               "python3 setup.py upload", "python3 setup.py sdist upload", "python3 tools/deploy.py",
               "cmake --build build --target deploy", "make -C docs upload")
    INSTALL = ("make install", "make uninstall", "make install PREFIX=/usr", "make DESTDIR=stage install",
               "npm run postinstall", "python3 setup.py install", "cmake --build build --target install",
               "make reinstall")
    # Builds, tests and scripts whose names say nothing of the kind keep their tier.
    KEPT = {"make -j8": 2, "make": 2, "make all": 2, "make test": 2, "npm run build": 2, "npm test": 2,
            "python3 tools/run_sim.py": 2, "cmake --build build --target all": 2,
            "cmake --build build --config Release": 2, "cmake -S . -B build -DCMAKE_BUILD_TYPE=Release": 2,
            "colcon build --packages-select perception --symlink-install": 2, "pytest -k deploy": 2,
            "git switch -c release-1": 2, "grep -rn deploy src": 0, "cat install.md": 0}

    def test_a_publishing_name_waits_for_approve_submit_by_voice_and_in_a_plan(self):
        for line in self.PUBLISH:
            with self.subTest(line=line):
                # Before: tier 2, so a plain "approve" ran it.
                self.assertEqual(tier_of(line), 3)
                self.assertEqual(tier_for(RUN_COMMAND, {"project": "this", "line": line}, CAPABILITIES), 3)
                step = check_step({"run": line}, plan)
                self.assertNotIsInstance(step, str, step)
                self.assertEqual(step.tier, 3)
                task = plan(f"run command {line}")
                self.assertEqual(task.goal, f"run {line}, which may publish or push outside this computer")

    # W5-S B3 (AGENTS.md section 6: no delete without a tier-3 confirmation): one line per word, in each rule whose
    # words name what runs, and inside a longer name as the publish words are.
    DELETE = {"clean": ("make clean", "make cleanup", "make -C docs clean"),
              "distclean": ("make distclean",),
              "purge": ("npm run purge",),
              "delete": ("python3 tools/delete_old.py",),
              "remove": ("make remove-build",),
              "drop": ("npm run db:drop",),
              "flush": ("make flush-cache",),
              "wipe": ("python tools/wipe.py",),
              "reset": ("npm run reset_db",),
              "destroy": ("cmake --build build --target destroy",),
              "prune": ("npm run prune",)}

    def test_a_target_named_for_deleting_is_tier_three(self):
        for word, lines in self.DELETE.items():
            for line in lines:
                with self.subTest(word=word, line=line):
                    # Before: tier 2, so a plain "approve" ran it.
                    self.assertEqual(tier_of(line), 3, parse_line(line))
                    self.assertEqual(tier_for(RUN_COMMAND, {"project": "this", "line": line}, CAPABILITIES), 3)
                    step = check_step({"run": line}, plan)
                    self.assertNotIsInstance(step, str, step)
                    self.assertEqual(step.tier, 3)
                    self.assertEqual(plan(f"run command {line}").goal, f"run {line}, which may delete files")

    def test_approve_does_not_run_a_clean_target_and_approve_submit_does(self):
        (self.root / "Makefile").write_text("clean:\n\ttouch cleaned\n")
        actor = _actor(files=self.library)
        actor.runtime.notes["project"] = "demo"
        said = actor.accept("run command make clean")
        self.assertEqual(said, "Say approve submit to run make clean, which may delete files.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertFalse((self.root / "cleaned").exists())
        said = actor.accept("approve submit")
        self.assertTrue(said.startswith("Ran make clean in demo: it finished."), said)
        self.assertTrue((self.root / "cleaned").exists())

    def test_an_install_is_refused_by_name(self):
        for line in self.INSTALL:
            with self.subTest(line=line):
                said = parse_line(line)
                self.assertIsInstance(said, str)
                self.assertTrue(str(said).endswith("is never run by Voice OS: installing can change the whole "
                                                   "system; do it yourself."), said)
                self.assertEqual(tier_of(line), 4)
                self.assertEqual(tier_for(RUN_COMMAND, {"project": "this", "line": line}, CAPABILITIES), 4)
                self.assertIsInstance(check_step({"run": line}, plan), str)

    def test_other_targets_and_scripts_keep_their_tier(self):
        for line, tier in self.KEPT.items():
            with self.subTest(line=line):
                self.assertEqual(tier_of(line), tier, parse_line(line))
        self.assertEqual(plan("run command make test").goal, "run make test")

    def test_approve_does_not_run_a_deploy_target_and_approve_submit_does(self):
        # A stand-in Makefile: its deploy target only leaves a file behind.
        (self.root / "Makefile").write_text("deploy:\n\ttouch deployed\n")
        actor = _actor(files=self.library)
        actor.runtime.notes["project"] = "demo"
        said = actor.accept("run command make deploy")
        # Before: "Say approve to run make deploy." and approve ran it.
        self.assertEqual(said, "Say approve submit to run make deploy, which may publish or push outside this "
                               "computer.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertFalse((self.root / "deployed").exists())
        said = actor.accept("approve submit")
        self.assertTrue(said.startswith("Ran make deploy in demo: it finished."), said)
        self.assertTrue((self.root / "deployed").exists())


class PrintsContentTests(unittest.TestCase):
    """W5-S B2: which allowlisted lines print project content (commands.prints_content). Their reply and the
    autopilot's "last command" line count as project files as well as command output
    (docs/log.d/2026-11-27-untrusted-steps.decisions.md D2; tests/test_untrusted_steps.py ProjectFileOutputTests)."""

    PRINTS = ("cat notes.txt", "cat -n src/main.py", "head plans.txt", "head -n 5 plans.txt", "tail -20 log.txt",
              "grep -rn TODO src", "grep -l week", "rg week", "rg -n plan docs", "git show", "git show HEAD",
              "git diff", "git diff --stat", "git blame main.py", "git log -p", "git log --patch -n 3",
              "python3 tools/run_sim.py", "python tools/report.py", "npm run build")
    # Listings, counts, questions about this computer and test or build reports: command output only.
    KEPT = ("ls", "ls -la src", "tree -L 2", "find . -name *.py", "wc -l notes.txt", "du -sh src", "stat notes.txt",
            "file notes.txt", "git status", "git log --oneline", "git branch", "git remote -v", "pwd", "df -h",
            "uname -a", "python3 -m pytest -q", "pytest -x", "make test", "npm test", "cargo test", "go test")

    def test_a_line_that_prints_a_files_text_is_content(self) -> None:
        for line in self.PRINTS:
            with self.subTest(line=line):
                self.assertNotIsInstance(parse_line(line), str, parse_line(line))
                self.assertTrue(commands.prints_content(line))

    def test_listings_counts_and_reports_are_command_output_only(self) -> None:
        for line in self.KEPT:
            with self.subTest(line=line):
                self.assertNotIsInstance(parse_line(line), str, parse_line(line))
                self.assertFalse(commands.prints_content(line))

    def test_a_refused_line_counts_as_content(self) -> None:
        """Fail closed: a line the allowlist refuses never runs, and if asked about it reads as content."""
        self.assertTrue(commands.prints_content("cat ../secrets.txt"))


class RevisionPathTests(_Project):
    """s2-git-show-revision-path-secret: the file in git's <revision>:<path> gets the checks a file name gets."""

    SECRET = ("git show HEAD:.env", "git show :.env", "git show main:id_rsa", "git show HEAD:.env.local",
              "git show HEAD:.netrc", "git diff HEAD:.env HEAD:a.txt", "git blame HEAD:.env", "code -g .env:3")
    OUTSIDE = ("git show HEAD:../other/a.txt", "git show HEAD:/etc/hostname")
    KEPT = ("git show HEAD:a.txt", "git show HEAD:src/app.py", "git show --stat HEAD", "git show HEAD",
            "git log --oneline main..feature", "grep -rn https://example.invalid/x src", "code -g src/app.py:3")

    def test_a_secret_file_named_after_a_revision_is_refused_as_cat_refuses_it(self):
        self.assertEqual(parse_line("cat .env"), "I did not run it: .env looks like a secret file.")
        for line in self.SECRET:
            with self.subTest(line=line):
                token = next(word for word in line.split()[2:] if ".env" in word or "id_" in word or ".netrc" in word)
                # Before: tier 0 for git show, git diff and git blame, tier 1 for code, so each ran at once.
                self.assertEqual(parse_line(line), f"I did not run it: {token} looks like a secret file.")
                self.assertEqual(tier_of(line), 4)
        # A "/" before the name was caught before too, and still is.
        self.assertEqual(parse_line("git show HEAD:config/.env"),
                         "I did not run it: HEAD:config/.env looks like a secret file.")
        for line in self.OUTSIDE:
            with self.subTest(line=line):
                self.assertEqual(parse_line(line), f"I did not run it: {line.split()[2]} points outside the project.")
        for line in self.KEPT:
            with self.subTest(line=line):
                self.assertLessEqual(tier_of(line), 1, parse_line(line))

    def test_a_committed_env_file_is_neither_said_nor_logged(self):
        _repository(self.root, "plain\n")
        # Invented values: one plain, one shaped like a key.
        (self.root / ".env").write_text("DEMO_SETTING=invented-plain-4711\nDEMO_API_KEY=sk-test-0000000000000000000000\n")
        _git(self.root, "add", "-f", ".env")
        _git(self.root, "commit", "-q", "-m", "two")
        said = self.run_line("git show HEAD:.env")
        # Before: "Ran git show HEAD:.env in demo: it finished. Last lines: DEMO_SETTING=invented-plain-4711 /
        # [withheld]", and the log in state/commands held both lines.
        self.assertEqual(said, "I did not run it: HEAD:.env looks like a secret file.")
        self.assertNotIn("command", self.ctx.notes)
        self.assertEqual(self.logs(), [])


class LinkTests(_Project):
    """s2-tier0-readers-follow-symlinks: a reading command never follows a link in the project out of it."""

    # Invented values outside the project: one plain, one shaped like a key, and a file in an outside folder.
    PLAIN, KEY, FOLDER_VALUE = "invented-plain-4711", "sk-test-0000000000000000000000", "invented-folder-0815"

    def setUp(self) -> None:
        super().setUp()
        outside = self.base / "outside"
        (outside / "dir").mkdir(parents=True)
        (outside / "notes.txt").write_text(f"DEMO_SETTING={self.PLAIN}\nDEMO_API_KEY={self.KEY}\n")
        (outside / "dir" / "f.txt").write_text(f"{self.FOLDER_VALUE}\n")
        (self.root / "a.txt").write_text("plain project line\n")
        (self.root / "notes").symlink_to(outside / "notes.txt")
        (self.root / "linkdir").symlink_to(outside / "dir")

    def test_cat_of_a_link_is_refused_and_nothing_outside_is_said_or_shown(self):
        said = self.run_line("cat notes")
        # Before: "Ran cat notes in demo: it finished. Last lines: DEMO_SETTING=invented-plain-4711 / [withheld]",
        # and CommandRun.observed() gave the model the plain line.
        self.assertEqual(said, "I did not run it: notes is a link or goes through one, and I read only files inside "
                               "demo, never through a link.")
        self.assertNotIn("command", self.ctx.notes)
        self.assertEqual(self.logs(), [])

    def test_every_reader_refuses_a_link_and_a_path_through_one(self):
        for line, word in (("head -n 5 notes", "notes"), ("tail notes", "notes"), ("wc -l notes", "notes"),
                           ("grep -n DEMO notes", "notes"), ("rg DEMO notes", "notes"), ("ls -la notes", "notes"),
                           ("cat linkdir/f.txt", "linkdir/f.txt"), ("grep -rn invented linkdir", "linkdir"),
                           ("ls linkdir", "linkdir"), ("tree linkdir", "linkdir"), ("du -sh linkdir/", "linkdir/"),
                           ("find linkdir/ -name f.txt", "linkdir/"), ("file linkdir/", "linkdir/"),
                           ("stat linkdir/", "linkdir/")):
            with self.subTest(line=line):
                self.assertEqual(tier_of(line), 0)
                # Before: each ran at once and read or listed what the link leads to.
                self.assertEqual(self.run_line(line), f"I did not run it: {word} is a link or goes through one, and I "
                                                      "read only files inside demo, never through a link.")
        self.assertNotIn("command", self.ctx.notes)
        self.assertEqual(self.logs(), [])

    def test_opening_a_link_in_vs_code_is_refused_before_anything_starts(self):
        with mock.patch.object(commands.subprocess, "Popen", side_effect=AssertionError("VS Code was started")):
            said = self.run_line("code notes")
        self.assertTrue(said.startswith("I did not run it: notes is a link"), said)

    @with_grant("spawn")
    def test_grep_searches_recursively_without_following_links(self):
        # Before: grep -R was allowed and printed "./notes:DEMO_SETTING=invented-plain-4711" from outside the project.
        self.assertEqual(parse_line("grep -R invented ."),
                         "grep -R follows links out of the project; say grep -r, which does not.")
        said = self.run_line("grep -rn invented .")
        self.assertTrue(said.startswith("Ran grep -rn invented . in demo: it ended with exit code 1."), said)
        self.assertNotIn(self.PLAIN, self.ctx.notes["command"].output)
        self.assertNotIn(self.FOLDER_VALUE, self.ctx.notes["command"].output)

    @with_grant("spawn")
    def test_the_projects_own_files_are_still_read(self):
        for line in ("cat a.txt", "wc -l a.txt", "ls -la", "grep -rn plain .", "git status"):
            with self.subTest(line=line):
                said = self.run_line(line)
                self.assertTrue(said.startswith(f"Ran {line} in demo:"), said)
        self.assertIn("plain project line", self.run_line("cat a.txt"))


class EqualsValueTests(_Project):
    """s3-equals-operand-escapes-path-check: the value after "=" in NAME=value and -DNAME=value is a path like any
    other word, so it cannot lead outside the project or name a secret file."""

    OUTSIDE = ("make PREFIX=/home/u/.local", "make all DESTDIR=/tmp/stage", "make OUT=../../x",
               "python3 tools/run.py out=/etc/x", "cmake -S . -B build -DCMAKE_INSTALL_PREFIX=/usr",
               "cmake -B build -DOUT=~/x", "colcon build --cmake-args -DCMAKE_INSTALL_PREFIX=/opt/ros")
    KEPT = {"make -j8 all": 2, "make CFLAGS=-O2": 2, "make OUT=build/stage": 2,
            "cmake -S . -B build -DCMAKE_BUILD_TYPE=Release": 2, "cmake -B build -DOUT=build/x": 2,
            "colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release": 2, "python3 tools/run.py out=results": 2}

    def test_a_value_outside_the_project_is_refused_by_voice_and_in_a_plan(self):
        for line in self.OUTSIDE:
            with self.subTest(line=line):
                said = parse_line(line)
                # Before: CommandLine(... tier=2 ...), so a plain "approve" let it write outside the project.
                self.assertIsInstance(said, str, said)
                self.assertTrue(str(said).startswith("I did not run it: ") and
                                str(said).endswith(" points outside the project."), said)
                self.assertEqual(tier_for(RUN_COMMAND, {"project": "this", "line": line}, CAPABILITIES), 4)
                self.assertIsInstance(check_step({"run": line}, plan), str)

    def test_a_value_naming_a_secret_file_is_refused(self):
        for line in ("make KEYFILE=.env", "cmake -B build -DKEY=deploy.pem", "python3 tools/run.py key=id_rsa"):
            with self.subTest(line=line):
                self.assertTrue(str(parse_line(line)).endswith(" looks like a secret file."), parse_line(line))

    def test_values_inside_the_project_keep_their_tier(self):
        for line, tier in self.KEPT.items():
            with self.subTest(line=line):
                self.assertEqual(tier_of(line), tier, parse_line(line))

    @with_grant("spawn")
    def test_a_make_value_never_writes_outside_the_project(self):
        # A stand-in Makefile that writes into the folder its OUT names.
        (self.root / "Makefile").write_text("all:\n\tmkdir -p $(OUT) && touch $(OUT)/made\n")
        outside = self.base / "outside"
        # Before: the line passed and make left outside/made behind.
        said = self.run_line(f"make OUT={outside}")
        self.assertEqual(said, f"I did not run it: OUT={outside} points outside the project.")
        self.assertFalse((outside / "made").exists())
        self.assertTrue(self.run_line("make OUT=stage").startswith("Ran make OUT=stage in demo:"))
        self.assertTrue((self.root / "stage" / "made").exists())


if __name__ == "__main__":
    unittest.main()


class RepositoryConfigTests(_Project):
    """review/run-command-git-config: an allowlisted tier-0 git read runs nothing the project's own git config names
    (fsmonitor, filters, external diff, textconv, hooks), as codehelp's git does (voice_os.readgit)."""

    def setUp(self) -> None:
        super().setUp()
        from tests.test_codehelp import hostile_repository

        _root, self.marks = hostile_repository(self.base)

    @with_grant("spawn")
    def test_git_reads_run_no_command_the_repository_config_names(self):
        for line, seen in (("git status", "modified:   app.py"), ("git status --porcelain", " M app.py"),
                           ("git diff", "+y = 2"), ("git diff --stat", "app.py | 1 +"), ("git log -p", "+x = 1"),
                           ("git show --stat", "first"), ("git blame app.py", "x = 1"), ("git log --oneline", "first")):
            with self.subTest(line=line):
                self.assertEqual(tier_of(line), 0)
                said = self.run_line(line)
                self.assertTrue(said.startswith(f"Ran {line} in demo: it finished."), said)
                self.assertIn(seen, self.ctx.notes["command"].output)
                # The log and what is said keep the line as asked, not the hardened argv.
                self.assertEqual(self.ctx.notes["command"].command, line)
        self.assertEqual(sorted(path.name for path in self.marks.iterdir()), [])

    @with_grant("spawn")
    def test_inherited_git_variables_do_not_reach_it(self):
        other = self.base / "elsewhere"
        other.mkdir()
        with mock.patch.dict("os.environ", {"GIT_DIR": str(other), "GIT_EXTERNAL_DIFF": str(self.marks / "env-diff")}):
            said = self.run_line("git diff")
        self.assertTrue(said.startswith("Ran git diff in demo: it finished."), said)
        self.assertIn("+y = 2", self.ctx.notes["command"].output)
        self.assertEqual(sorted(path.name for path in self.marks.iterdir()), [])

    @with_grant("spawn")
    def test_a_signature_check_the_repository_asks_for_runs_no_program(self):
        from tests.test_codehelp import signed_head

        for kind in ("openpgp", "ssh"):
            with self.subTest(kind=kind):
                signed_head(self.root, self.marks, kind)
                for line, seen in (("git log", "signed change"), ("git show --stat", "signed change")):
                    said = self.run_line(line)
                    self.assertTrue(said.startswith(f"Ran {line} in demo: it finished."), said)
                    self.assertIn(seen, self.ctx.notes["command"].output)
                self.assertEqual(sorted(path.name for path in self.marks.iterdir()), [])


class RepositoryRefusalTests(_Project):
    """review/run-command-git-config, round 2: what the shared helper refuses or empties for run_command too."""

    @with_grant("spawn")
    def test_a_filter_driver_named_with_an_equals_sign_runs_nothing(self):
        from tests.test_codehelp import equals_filter_repository

        _root, marks = equals_filter_repository(self.base)
        said = self.run_line("git diff")
        self.assertTrue(said.startswith("Ran git diff in demo: it finished."), said)
        self.assertIn("+y = 2", self.ctx.notes["command"].output)
        self.assertEqual(sorted(path.name for path in marks.iterdir()), [])

    def test_a_working_tree_outside_the_project_is_refused_before_git_runs(self):
        from tests.test_codehelp import outside_worktree_repository

        outside_worktree_repository(self.base)
        said = self.run_line("git diff")
        self.assertEqual(said, "I did not run git in demo: its git configuration puts the working tree outside the "
                               "project (core.worktree), and I read only inside it.")
        self.assertNotIn("command", self.ctx.notes)
        self.assertEqual(self.logs(), [])


class FetchConfigTests(_Project):
    """review/git-fetch-repo-config: git fetch is tier 1 and runs without an approve, so it honours only the few keys
    of the project's own config on commands._FETCH_KEYS (round 4: an allowlist, after three rounds of keys a list of
    bad names missed). Every remote here is a fake command, a folder in the temporary directory, or a loopback server
    the test starts: nothing reaches a network."""

    REFUSED = ("I did not run it: demo's own git configuration sets {key}, which git fetch may not honour here. "
               "Fetch it yourself in a terminal, or remove that setting from the project's .git/config.")

    def setUp(self) -> None:
        super().setUp()
        _repository(self.root, "mine\n")
        _repository(self.base / "upstream", "upstream\n")
        self.marks = self.base / "marks"
        self.marks.mkdir()

    def _marks(self) -> list[str]:
        return sorted(path.name for path in self.marks.iterdir())

    def _refused(self, key: str) -> None:
        said = self.run_line("git fetch origin")
        self.assertEqual(said, self.REFUSED.format(key=key.lower()))
        self.assertFalse((self.root / ".git" / "FETCH_HEAD").exists())

    def _cookie_server(self) -> str:
        """A loopback HTTP server that sets a cookie whose value is shell code, as the review's repro did."""
        import http.server
        import threading

        marker = self.marks / "cookie"

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 (http.server's name)
                self.send_response(200)
                self.send_header("Set-Cookie", f"x=$(touch${{IFS}}{marker}); Path=/")
                self.send_header("Content-Length", "1")
                self.end_headers()
                self.wfile.write(b"x")

            def log_message(self, *_args: object) -> None:
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}/x"

    def test_commands_the_projects_own_config_names_for_fetch_are_refused(self):
        cases = (
            ("core.sshCommand", "ssh://example.invalid/x.git", f"touch {self.marks / 'ssh'}; false"),
            ("remote.origin.uploadpack", str(self.base / "upstream"),
             f"touch {self.marks / 'uploadpack'}; git-upload-pack"),
            # An ext:: address itself is refused first (test_a_remote_through_a_transport_helper_is_refused_at_once).
            ("protocol.ext.allow", str(self.base / "upstream"), "always"),
        )
        for key, url, value in cases:
            with self.subTest(key=key):
                _git(self.root, "remote", "add", "origin", url)
                _git(self.root, "config", key, value)
                try:
                    self._refused(key)
                finally:
                    _git(self.root, "config", "--unset", key)
                    _git(self.root, "remote", "remove", "origin")
        self.assertEqual(self._marks(), [])
        self.assertEqual(self.logs(), [])

    def test_alternate_refs_a_cookie_jar_and_any_unknown_key_are_refused(self):
        # Round 3 found core.alternateRefsCommand (fetch runs it through the shell for a project that borrows objects
        # through objects/info/alternates), round 4 http.cookieFile with http.saveCookies (the server's cookie
        # overwrites a file of its choosing). Any key not on the list refuses, named.
        victim = self.base / "victim.sh"
        victim.write_text("ORIGINAL\n")
        _git(self.root, "remote", "add", "origin", self._cookie_server())
        _repository(self.base / "lender", "lent\n")
        (self.root / ".git" / "objects" / "info" / "alternates").write_text(
            f"{self.base / 'lender' / '.git' / 'objects'}\n")
        cases = ((("core.alternateRefsCommand", f"sh -c 'touch {self.marks / 'alternate'}' -"),),
                 (("http.cookieFile", str(victim)), ("http.saveCookies", "true")),
                 (("http.saveCookies", "true"),),
                 (("demo.anything", "1"),), (("pack.threads", "1"),), (("include.path", "../extra"),))
        for settings in cases:
            with self.subTest(key=settings[0][0]):
                for key, value in settings:
                    _git(self.root, "config", key, value)
                try:
                    self._refused(settings[0][0])
                finally:
                    for key, _value in settings:
                        _git(self.root, "config", "--unset", key)
        self.assertEqual(victim.read_text(), "ORIGINAL\n")
        self.assertEqual(self._marks(), [])

    @with_grant("network", "spawn")
    def test_the_users_own_cookie_jar_is_never_written_by_a_fetch(self):
        # The same keys in the user's own config are theirs, so the fetch runs, but with http.saveCookies false and
        # no cookie file: what the server sends is not saved anywhere.
        home = self.base / "home"
        home.mkdir()
        victim = self.base / "victim.sh"
        victim.write_text("ORIGINAL\n")
        (home / ".gitconfig").write_text(f"[http]\n\tcookieFile = {victim}\n\tsaveCookies = true\n")
        _git(self.root, "remote", "add", "origin", self._cookie_server())
        with mock.patch.dict("os.environ", {"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config")}):
            said = self.run_line("git fetch origin")
        self.assertTrue(said.startswith("Ran git fetch origin in demo:"), said)
        self.assertEqual(victim.read_text(), "ORIGINAL\n")
        self.assertEqual(self._marks(), [])

    def test_a_remote_through_a_transport_helper_is_refused_at_once(self):
        # fd::0,1 would make git talk to its own stdin and stdout: the fetch hangs until its time limit. ext:: runs
        # a command. Any "<transport>::" address is refused before git starts, naming the transport.
        import time

        for url, transport in (("fd::0,1", "fd"), (f"ext::sh -c touch% {self.marks / 'ext'}", "ext"),
                               ("testgit::/x", "testgit")):
            with self.subTest(url=url):
                _git(self.root, "remote", "add", "origin", url)
                try:
                    started = time.monotonic()
                    said = self.run_line("git fetch origin")
                    took = time.monotonic() - started
                finally:
                    _git(self.root, "remote", "remove", "origin")
                self.assertEqual(said, f"I did not run it: the remote origin of demo goes through git's {transport} "
                                       "transport helper (an address starting with \"" + transport + "::\"), which "
                                       "git fetch may not use here. Fetch it yourself in a terminal.")
                self.assertLess(took, 2.0)
        self.assertEqual(self._marks(), [])
        self.assertEqual(self.logs(), [])
        self.assertEqual(dict(commands._FETCH_SETTINGS)["protocol.fd.allow"], "never")
        self.assertEqual(dict(commands._FETCH_SETTINGS)["protocol.ext.allow"], "never")

    @with_grant("network", "spawn")
    def test_a_hook_planted_in_the_project_does_not_run_and_the_fetch_still_works(self):
        _git(self.root, "remote", "add", "origin", str(self.base / "upstream"))
        hook = self.root / ".git" / "hooks" / "reference-transaction"
        hook.write_text(f"#!/bin/sh\ntouch {self.marks / 'hook'}\n")
        hook.chmod(0o755)
        said = self.run_line("git fetch origin")
        self.assertTrue(said.startswith("Ran git fetch origin in demo: it finished."), said)
        self.assertIn(str(self.base / "upstream"), (self.root / ".git" / "FETCH_HEAD").read_text())
        self.assertEqual(self._marks(), [])

    @with_grant("network", "spawn")
    def test_ordinary_projects_still_fetch(self):
        import shutil

        # git init and git remote add, with branch tracking and the settings pull and fetch use.
        _git(self.root, "remote", "add", "origin", str(self.base / "upstream"))
        for key, value in (("branch.master.remote", "origin"), ("branch.master.merge", "refs/heads/master"),
                           ("pull.rebase", "false"), ("fetch.prune", "true"), ("user.name", "Demo")):
            _git(self.root, "config", key, value)
        self.assertTrue(self.run_line("git fetch origin").startswith("Ran git fetch origin in demo: it finished."))
        # A clone, with what git clone writes.
        shutil.rmtree(self.root)
        subprocess.run(["git", "clone", "-q", str(self.base / "upstream"), str(self.root)], check=True)
        self.assertTrue(self.run_line("git fetch").startswith("Ran git fetch in demo: it finished."))
        # A project with a submodule: its url and active keys are honoured; submodules are not fetched.
        _repository(self.base / "lib", "lib\n")
        subprocess.run(["git", "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(self.base / "lib"),
                        "lib"], cwd=self.root, check=True, capture_output=True)
        said = self.run_line("git fetch origin")
        self.assertTrue(said.startswith("Ran git fetch origin in demo: it finished."), said)
        # Inside the submodule's checkout: its git folder is .git/modules/lib, core.worktree ../../../lib.
        self.library = FileLibrary((ApprovedRoot("demo", self.root / "lib"),))
        self.ctx.files = self.library
        said = self.run_line("git fetch origin")
        self.assertTrue(said.startswith("Ran git fetch origin in demo: it finished."), said)

    @with_grant("network", "spawn")
    def test_the_users_own_ssh_command_is_still_used(self):
        home = self.base / "home"
        home.mkdir()
        (home / ".gitconfig").write_text(f"[core]\n\tsshCommand = touch {self.marks / 'mine'}; false\n")
        _git(self.root, "remote", "add", "origin", "ssh://example.invalid/x.git")
        with mock.patch.dict("os.environ", {"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config")}):
            said = self.run_line("git fetch origin")
        self.assertTrue(said.startswith("Ran git fetch origin in demo: it ended with exit code"), said)
        self.assertEqual(self._marks(), ["mine"])
