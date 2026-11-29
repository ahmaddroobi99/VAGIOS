"""W5-I (panel B, 2026-11-27): the files Voice OS writes itself keep no secret in clear.

B4. A command's log (state/commands) and a test run's log (state/test-runs) are written through the scrubber the reply
uses (voice_os.commands._shown_lines): a line that may hold a key or password is "[withheld]" on disk as it is in the
reply and in the model's copy. When the scrubber fails, no log is written (fail closed). Each folder keeps its newest
voice_os.commands.KEPT_LOGS logs; a log still being written (younger than the longest a command may run) is never
removed, and a link in the folder is never followed or removed.

B5. Every cloud provider voice_os.llm configures has its key's shape in the scrubber (ProviderKeyTests).

Real paths: commands.run_command and devtools.execute_tests run real allowlisted commands in a temporary project, their
log folders patched to temporary folders, as tests/test_commands.py and tests/test_devtools.py drive them.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests import test_clispeak, test_fixes
from tests.grants import with_grant
from tests.test_autopilot_private_text import Rig, plan_of
from tests.test_commands import _Project
from tests.test_controls import _actor
from voice_os import agentjobs, commands, devtools, files
from voice_os.cancel import CancelToken
from voice_os.files import KEY_SHAPE, ApprovedRoot, FileLibrary, scrub_text
from voice_os.llm import PROVIDERS, scrub

SECRET = "hunter2-not-real"
CONFIG = f"db:\n  user: ahmad\n  password: {SECRET}\n  name: inventory\n"
# Secrets whose value is on the line after their name (security review r1, S2; its probe
# test_zz_probe_security_logs.py): the reply's line-by-line filter kept all four, and so did the log.
NEXT_LINE_SECRETS = {
    "yaml_block": f"db:\n  password: |\n    {SECRET}\n  name: inventory\n",
    "yaml_next_line": f"db:\n  password:\n    {SECRET}\n  name: inventory\n",
    "python_paren": f'API_KEY = (\n    "{SECRET}"\n)\nNAME = "inventory"\n',
    "shell_continuation": f"export DB_PASSWORD=\\\n  {SECRET}\necho done\n",
}
# Secrets written after their name and a space or a tab, not ":" or "=" (review r2 R1, its probe SpacedSecrets).
SPACED_SECRETS = {
    "cli_flag": f"mysql --user root --password {SECRET} inventory",
    "netrc": f"machine example.com login ahmad password {SECRET}",
    "sentence": f"Your new API token is {SECRET}",
    "token_word": f"token {SECRET}",
    "tab": f"password\t{SECRET}",
}


class CommandLogTests(_Project):
    """B4: a command's log on disk holds what the reply may say, never a printed key."""

    def log_text(self) -> str:
        [name] = self.logs()
        return (self.base / "logs" / name).read_text(encoding="utf-8")

    @with_grant("spawn")
    def test_a_printed_key_is_not_written_to_the_log(self) -> None:
        """The panel's spike (panel/B/spike_cmdlog.log): the reply withheld the password, the log kept it."""
        (self.root / "config.yaml").write_text(CONFIG, encoding="utf-8")
        said = self.run_line("cat config.yaml")
        self.assertNotIn(SECRET, said)
        text = self.log_text()
        self.assertNotIn(SECRET, text)
        self.assertEqual(text.splitlines()[0], f"$ cat config.yaml  (in {self.root})")  # agentjobs reads this line
        self.assertIn("user: ahmad", text)
        self.assertIn("name: inventory", text)
        self.assertIn("[withheld]", text)
        self.assertEqual(oct((self.base / "logs" / self.logs()[0]).stat().st_mode & 0o777), "0o600")

    @with_grant("spawn")
    def test_a_private_key_block_is_withheld_whole_in_the_log(self) -> None:
        # Built at run time, so the gate's key check (voice_os.devgate.check_secrets) sees no key block in this file.
        mark = "-----{} OPENSSH " + "PRIVATE KEY-----"
        block = mark.format("BEGIN") + "\nb3BlbnNzaC1rZXktdjEAAAAA\nQUJDREVGR0hJSktMTU5PUA\n" + mark.format("END")
        (self.root / "id.txt").write_text(block + "\nafter\n", encoding="utf-8")
        self.run_line("cat id.txt")
        text = self.log_text()
        self.assertNotIn("b3BlbnNzaC1rZXktdjEAAAAA", text)
        self.assertNotIn("QUJDREVGR0hJSktMTU5PUA", text)
        self.assertIn("after", text)

    @with_grant("spawn")
    def test_when_the_scrubber_fails_no_log_is_written(self) -> None:
        (self.root / "config.yaml").write_text(CONFIG, encoding="utf-8")
        with mock.patch.object(commands, "_log_text", side_effect=RuntimeError("scrubber broke")):
            said = self.run_line("cat config.yaml")
        self.assertTrue(said.startswith("Ran cat config.yaml in demo: it finished."), said)
        self.assertNotIn(SECRET, said)
        self.assertEqual(self.logs(), [])
        self.assertEqual(self.ctx.notes["command"].log, commands.NOT_SCRUBBED)

    @with_grant("spawn")
    def test_old_logs_are_pruned_and_a_running_one_is_kept(self) -> None:
        """The newest KEPT_LOGS logs stay and the older go; a log changed within RUNNING_SECONDS (one another run may
        still be writing) stays beyond the bound; a link in the folder is never followed or removed."""
        self.assertEqual(commands.KEPT_LOGS, 200)  # the bound docs/KNOWN_LIMITS.md names
        folder = self.base / "logs"
        folder.mkdir(mode=0o700)
        old = time.time() - 30 * 86400
        aged = []
        for number in range(6):
            path = folder / f"demo-20260101-00000{number}-cat.log"
            path.write_text("$ cat a  (in x)\n", encoding="utf-8")
            os.utime(path, (old + number, old + number))
            aged.append(path.name)
        running = []
        for number in range(2):  # their names are the oldest; their last change is a minute ago
            path = folder / f"demo-20250101-00000{number}-make.log"
            path.write_text("$ make  (in x)\n", encoding="utf-8")
            os.utime(path, (time.time() - 60, time.time() - 60))
            running.append(path.name)
        outside = self.base / "outside.log"
        outside.write_text("not ours\n", encoding="utf-8")
        os.utime(outside, (old - 10, old - 10))
        link = folder / "demo-20240101-000000-cat.log"
        link.symlink_to(outside)
        os.utime(link, (old - 10, old - 10), follow_symlinks=False)
        (self.root / "a.txt").write_text("one line\n", encoding="utf-8")
        before = set(self.logs())
        with mock.patch.object(commands, "KEPT_LOGS", 4):
            self.run_line("cat a.txt")
        [first] = set(self.logs()) - before
        # The newest four (the new log, the two running ones, the newest old one) stay; the five older ones go.
        self.assertEqual(set(self.logs()), {first, *running, aged[-1], link.name})
        self.assertTrue(outside.is_file())
        time.sleep(1.1)  # the next log's name has another second
        with mock.patch.object(commands, "KEPT_LOGS", 1):
            self.run_line("cat a.txt")
        [second] = set(self.logs()) - before - {first}
        # Beyond a bound of one, the logs changed in the last RUNNING_SECONDS stay; the old one goes.
        self.assertEqual(set(self.logs()), {second, first, *running, link.name})
        self.assertTrue(outside.is_file())
        self.assertTrue(link.is_symlink())


    @with_grant("spawn")
    def test_a_secret_on_the_line_after_its_name_is_not_written_to_the_log(self) -> None:
        """Review r1 S2: the log goes through files._withhold, which withholds a named secret's value on the lines
        after its name (files._value_lines); the line after the value stays."""
        for number, (shape, text) in enumerate(NEXT_LINE_SECRETS.items()):
            with self.subTest(shape=shape):
                for old in self.logs():
                    (self.base / "logs" / old).unlink()
                (self.root / f"c{number}.txt").write_text(text, encoding="utf-8")
                self.run_line(f"cat c{number}.txt")
                logged = self.log_text()
                self.assertNotIn(SECRET, logged)
                self.assertIn("inventory" if shape != "shell_continuation" else "echo done", logged)

    @with_grant("spawn")
    def test_a_line_that_only_names_a_secret_word_is_kept_in_the_log(self) -> None:
        """Review r1 C1 and C2 (E7): code reads the log back, so a line with a word such as token or password and no
        secret value is kept; the reply still withholds it."""
        (self.root / "words.txt").write_text("FAILED tests/test_tokens.py::test_add\nsee password-manager/README\n",
                                             encoding="utf-8")
        said = self.run_line("cat words.txt")
        self.assertNotIn("test_tokens", said)
        logged = self.log_text()
        self.assertIn("FAILED tests/test_tokens.py::test_add", logged)
        self.assertIn("see password-manager/README", logged)

    @with_grant("spawn")
    def test_a_secret_written_after_its_name_and_a_space_is_not_written_to_the_log(self) -> None:
        """Review r2 R1 (E12; the reviewer's probe SpacedSecrets): a secret's name that stands alone, with its value
        after a space or a tab (a command's flag, a .netrc line, a sentence), withholds its line in the log, as the
        reply does; the lines round it stay."""
        (self.root / "spaced.txt").write_text("first line\n" + "\n".join(SPACED_SECRETS.values()) + "\nlast line\n",
                                              encoding="utf-8")
        said = self.run_line("cat spaced.txt")
        self.assertNotIn(SECRET, said)
        logged = self.log_text()
        self.assertNotIn(SECRET, logged)
        self.assertIn("first line", logged)
        self.assertIn("last line", logged)
        for shape, line in SPACED_SECRETS.items():
            with self.subTest(shape=shape):
                self.assertNotIn(SECRET, commands._log_text("$ cat spaced.txt  (in /tmp/demo)", line + "\n"))

    def test_the_paths_of_test_files_named_for_a_secret_word_stay_in_the_log(self) -> None:
        """Review r2 R1: the stand-alone rule leaves a name inside a path or a test id alone (the reviewer's sweep of
        nine file names), so the fix loop still finds the failing files (review r1 C1)."""
        for name in ("test_token.py", "test_tokens.py", "test_password.py", "test_secret.py", "test_auth.py",
                     "test_api_key.py", "test_authorization.py", "test_bearer.py", "test_session_token.py"):
            with self.subTest(name=name):
                output = (f"tests/{name} F\ntests/{name}:10: AssertionError\n{name}::test_add FAILED\n"
                          f"FAILED tests/{name}::test_add - assert -1 == 3\n")
                self.assertEqual(commands._log_text("$ pytest  (in /tmp/password-manager)", output),
                                 "$ pytest  (in /tmp/password-manager)\n" + output)


class ReplyNextLineTests(_Project):
    """Review r2 R2 (E13; the coordinator's answer 2, item 2): the reply, the lines shown and the model's copy of a
    command's output (CommandRun.lines, .observed) withhold a named secret's value on the lines after its name, as
    project files and the log do (files._value_lines); an ordinary line is shown as before."""

    @with_grant("spawn")
    def test_a_value_on_the_line_after_its_name_is_in_no_reply_shown_line_or_model_copy(self) -> None:
        for number, (shape, text) in enumerate(NEXT_LINE_SECRETS.items()):
            with self.subTest(shape=shape):
                (self.root / f"n{number}.txt").write_text(text, encoding="utf-8")
                said = self.run_line(f"cat n{number}.txt")
                run = self.ctx.notes["command"]
                self.assertNotIn(SECRET, said)
                self.assertFalse([line for line in run.lines() if SECRET in line], run.lines())
                self.assertNotIn(SECRET, run.observed())
                # What consent's context carries to a cloud model with cloud_command_output yes (the "last command"
                # line), after the cloud prompt's own scrub.
                self.assertNotIn(SECRET, scrub(f"Last command, {run.command}, exit code 0:\n{run.observed()}"))
                self.assertIn("inventory" if shape != "shell_continuation" else "echo done", run.observed())

    @with_grant("spawn")
    def test_ordinary_lines_are_shown_as_before(self) -> None:
        """The pin of what stays: lines under a name that is not a secret's (a YAML block, an empty value, a bracket,
        a continuation), and blank lines are shown and given to the model as they were."""
        text = ("db:\n  user: ahmad\n  notes: |\n    keep the inventory small\n  hosts:\n    - lab\n\n"
                "NAMES = (\n    \"alpha\",\n)\nexport PATH_EXTRA=\\\n  /opt/bin\nlast line\n")
        (self.root / "plain.txt").write_text(text, encoding="utf-8")
        said = self.run_line("cat plain.txt")
        run = self.ctx.notes["command"]
        self.assertEqual(run.lines(), [line.rstrip() for line in text.splitlines() if line.strip()])
        self.assertEqual(run.observed(), "\n".join(line.rstrip() for line in text.splitlines()))
        self.assertIn("/opt/bin / last line", said)
        self.assertNotIn("[withheld]", said)

    def test_an_autopilot_steps_reply_takes_no_next_line_value_to_a_cloud_model(self) -> None:
        """Through the public path: with cloud_command_output and cloud_files yes, a step's "cat" prints a next-line
        secret; no cloud request carries its value, and the person hears the step ran."""
        for number, (shape, text) in enumerate(NEXT_LINE_SECRETS.items()):
            with self.subTest(shape=shape):
                rig = Rig(self, on=("cloud_command_output", "cloud_files"), project=True)
                (rig.folder / "demo" / f"s{number}.txt").write_text(text, encoding="utf-8")
                rig.answers["plan"] = plan_of("show my config", {"run": f"cat s{number}.txt"})
                said = rig.say("autopilot show my config")
                if rig.actor.gateway.waiting() is not None:
                    said += " || " + rig.say("approve")
                self.assertIn(f"Ran cat s{number}.txt", said)
                self.assertTrue(rig.cloud(), said)
                self.assertFalse([sent.kind for sent in rig.cloud() if SECRET in sent.text], said)


class PruneFolderTests(unittest.TestCase):
    """Review r1 S6 (M11): a log folder that is itself a link is never pruned."""

    def test_a_log_folder_that_is_a_link_is_left_alone(self) -> None:
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        base = Path(held.name)
        real = base / "elsewhere"
        real.mkdir()
        old = time.time() - 30 * 86400
        for number in range(3):
            path = real / f"demo-20260101-00000{number}-cat.log"
            path.write_text("$ cat a  (in x)\n", encoding="utf-8")
            os.utime(path, (old + number, old + number))
        folder = base / "logs"
        folder.symlink_to(real, target_is_directory=True)
        with mock.patch.object(commands, "KEPT_LOGS", 1):
            commands.prune_logs(folder)
        self.assertEqual(len(list(real.iterdir())), 3)
        with mock.patch.object(commands, "KEPT_LOGS", 1):
            commands.prune_logs(real)  # the control: the same folder, not through the link, is pruned
        self.assertEqual(len(list(real.iterdir())), 1)


class FixLoopLogTests(unittest.TestCase):
    """Review r1 C1 (the reviewer's probe FixLoopOnATokenProject): the fix loop finds the files it may change in the
    test-run log (fixes.failing_files), so a failing test file whose name holds "token" still gets a proposal. The
    calculator project of tests/test_fixes.FixTests, its test file renamed test_tokens.py."""

    _failing_run = test_fixes.FixTests._failing_run
    _read = test_fixes.FixTests._read

    def setUp(self) -> None:
        test_fixes.FixTests.setUp(self)

    def test_a_failing_test_file_named_test_tokens_still_gets_a_proposal(self) -> None:
        (self.root / "tests" / "test_calc.py").rename(self.root / "tests" / "test_tokens.py")
        said = test_fixes.FixTests._proposed(self)
        self.assertTrue(said.startswith("Proposed change to 2 files"), said)
        logged = Path(self.actor.runtime.notes["tests"].log).read_text(encoding="utf-8")
        self.assertIn("tests/test_tokens.py", logged)
        self.assertNotIn("not-real", logged)  # the project's .env key is never in the log


class CliAnswerLogTests(unittest.TestCase):
    """Review r1 C2 (the reviewer's probe CliAnswerVerification): clispeak.verify_cli_answer reads the log's first
    line, "$ <command>  (in <folder>)", which is written as the command and the approved folder are, so a project in a
    folder named password-manager is verified, as at BASE."""

    def setUp(self) -> None:
        test_clispeak.RunTests.setUp(self)

    @with_grant("spawn")
    def test_a_project_in_a_folder_named_password_manager_is_verified(self) -> None:
        root = Path(self.folder.name) / "password-manager"
        root.mkdir()
        (root / "README.md").write_text("# PM\nhello\n", encoding="utf-8")
        self.ctx.files = FileLibrary((ApprovedRoot("demo", root),))
        said, ok, evidence = test_clispeak.RunTests._ask(self, "count the lines in read me dot md")
        self.assertTrue(ok, evidence)
        self.assertEqual(Path(self.ctx.notes["command"].log).read_text(encoding="utf-8").splitlines()[0],
                         f"$ wc -l README.md  (in {root})")

    @with_grant("spawn")
    def test_a_question_in_a_password_manager_project_is_recorded_verified(self) -> None:
        """The same through the actor: the audit records the cli_answer step as verified."""
        root = Path(self.folder.name) / "password-manager"
        root.mkdir()
        (root / "README.md").write_text("# PM\nhello\n", encoding="utf-8")
        actor = _actor(files=FileLibrary((ApprovedRoot("demo", root),)))
        actor.runtime.notes["project"] = "demo"
        actor.accept("count the lines in read me dot md")
        records = [(r.get("capability"), r.get("verified")) for r in actor.runtime.audit.records]
        self.assertIn(("cli_answer", True), records)


class TestRunLogTests(unittest.TestCase):
    """B4: a test run's log (state/test-runs) is written through the same scrubber."""

    def setUp(self) -> None:
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        self.base = Path(held.name)
        self.root = self.base / "demo"
        self.root.mkdir()
        runs = mock.patch.object(devtools, "RUNS", self.base / "runs")
        runs.start()
        self.addCleanup(runs.stop)
        self.ctx = SimpleNamespace(notes={}, cancel=CancelToken())
        # The key is in a file the run prints, not in its command line (the log's first line names the command).
        (self.root / "run.py").write_text(f"print('api_key = {SECRET}')\nprint('1 passed')\n", encoding="utf-8")
        self.command = files.TestCommand([sys.executable, "run.py"], "pytest")

    @with_grant("spawn")
    def test_a_key_a_test_prints_is_not_written_to_the_test_run_log(self) -> None:
        run = devtools.execute_tests(ApprovedRoot("demo", self.root), self.command, self.ctx)
        assert isinstance(run, devtools.TestRun)
        text = Path(run.log).read_text(encoding="utf-8")
        self.assertNotIn(SECRET, text)
        self.assertIn("1 passed", text)
        self.assertTrue(text.startswith(f"$ {self.command.shown()}  (in {self.root})\n"), text)

    @with_grant("spawn")
    def test_when_the_scrubber_fails_no_test_run_log_is_written(self) -> None:
        with mock.patch.object(commands, "_log_text", side_effect=RuntimeError("scrubber broke")):
            run = devtools.execute_tests(ApprovedRoot("demo", self.root), self.command, self.ctx)
        assert isinstance(run, devtools.TestRun)
        self.assertEqual(run.log, commands.NOT_SCRUBBED)
        self.assertEqual(list((self.base / "runs").iterdir()) if (self.base / "runs").is_dir() else [], [])

    @with_grant("spawn")
    def test_when_the_log_was_not_kept_test_results_says_so(self) -> None:
        """Review r1 C4: "test results" names where the full output is, or, when none was written, why."""
        (self.root / "run.py").write_text("import sys\nprint('FAILED tests/test_a.py::test_one - assert 1 == 2')\n"
                                          "print('1 failed in 0.01s')\nsys.exit(1)\n", encoding="utf-8")
        with mock.patch.object(commands, "_log_text", side_effect=RuntimeError("scrubber broke")):
            run = devtools.execute_tests(ApprovedRoot("demo", self.root), self.command, self.ctx)
        assert isinstance(run, devtools.TestRun)
        self.assertTrue(run.failed, run)
        said = devtools.run_test_results({}, self.ctx)
        self.assertNotIn("is in not kept", said)
        self.assertIn(f"Its full output was {commands.NOT_SCRUBBED}.", said)

    @with_grant("spawn")
    def test_agentjobs_finds_the_test_log_of_a_folder_named_password_manager(self) -> None:
        """Review r1 C2: agentjobs.latest_test_output knows a folder's log by its first line, kept as written."""
        root = self.base / "password-manager"
        root.mkdir()
        # A script named pytest, so the log's first line names a test command (agentjobs._TEST_COMMAND).
        (root / "pytest").write_text("print('1 passed')\n", encoding="utf-8")
        command = files.TestCommand([sys.executable, "pytest"], "pytest")
        with mock.patch.object(commands, "LOGS", self.base / "logs"):
            run = devtools.execute_tests(ApprovedRoot("pm", root), command, self.ctx)
            assert isinstance(run, devtools.TestRun)
            self.assertEqual(agentjobs.latest_test_output(root), Path(run.log))


# The key each cloud provider Voice OS configures takes (voice_os.llm.PROVIDERS by key_env, and the assistant's
# Anthropic key, voice_os.assistant), as a made-up key of that provider's published shape; None where the provider
# publishes no prefix, with the reason. Every key is built at run time, so the gate's key check (voice_os.devgate.
# check_secrets) finds none in this file.
KEY_SHAPES: dict[str, tuple[str | None, str]] = {
    "GROQ_API_KEY": ("gsk" + "_" + "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4z" * 2, "Groq: gsk_, then letters and digits"),
    "GEMINI_API_KEY": ("AI" + "za" + "SyAb3dEf6hIj9kLm2nOp5qRs8tUv1wXy4z", "Google: AIza, then 35 characters"),
    "OPENROUTER_API_KEY": ("sk" + "-or-v1-" + "0a1b2c3d4e5f6a7b" * 4, "OpenRouter: sk-or-v1-, then 64 hex digits"),
    "CEREBRAS_API_KEY": ("c" + "sk-" + "abcdEFGH1234ijklMNOP5678qrstUVWX9012yzAB",
                         "Cerebras: csk-, then letters and digits (panel B, B5)"),
    "ANTHROPIC_API_KEY": ("sk" + "-ant-api03-" + "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4z" * 3, "Anthropic: sk-ant-"),
    "DEVDIGEST_API_KEY": (None, "Developers Digest publishes no key prefix, so a bare key has no shape to find; "
                                "on a line that names it (DEVDIGEST_API_KEY=..., api_key: ...) it is withheld by "
                                "that name"),
}


class ProviderKeyTests(unittest.TestCase):
    """B5: a key of every cloud provider Voice OS configures is scrubbed wherever it stands in a text."""

    def test_every_configured_provider_key_shape_is_scrubbed(self) -> None:
        configured = {provider.key_env for provider in PROVIDERS} | {"ANTHROPIC_API_KEY"}
        # A provider added to voice_os.llm without its key's shape here fails this line.
        self.assertLessEqual(configured, set(KEY_SHAPES), "a configured provider has no key shape in KEY_SHAPES")
        for variable, (key, why) in KEY_SHAPES.items():
            with self.subTest(variable=variable, why=why):
                if key is None:
                    for line in (f"{variable}=dd4f00a1b2c3d4e5f6", 'api_key: "dd4f00a1b2c3d4e5f6"'):
                        self.assertNotIn("dd4f00a1b2c3d4e5f6", scrub_text(line), line)
                    continue
                for text in (key, f"the key is {key} here", f"({key})", f"key={key}", f"'{key}'"):
                    scrubbed = scrub_text(text)
                    self.assertNotIn(key[-12:], scrubbed, text)
                    self.assertIn("[withheld]", scrubbed, text)
                    self.assertEqual(commands._shown(text), "[withheld]", text)
                self.assertIsNotNone(KEY_SHAPE.search(f"value {key}"), "the gate's key check finds it too")

    def test_a_word_that_ends_in_sk_before_a_dash_is_not_a_key(self) -> None:
        """The look-behind that keeps "vosk-model" and "task-list" is kept for the new prefix: "desk-lamp-..." stays."""
        for text in ("vosk-model-small-en-us-0.15", "task-list-of-the-week-ahead", "the desk-lamp-controller-v2"):
            self.assertEqual(scrub_text(text), text)

    def test_csk_inside_a_word_is_not_a_cerebras_key(self) -> None:
        """Review r1 C3: the csk- rule's own look-behind. "desk-..." cannot reach it (its letters before the dash are
        "esk"), so the case is a word that ends in csk before a key-long run of letters and digits."""
        for text in ("abcsk-a1b2c3d4e5f6g7h8i9j0k", "the tcsk-0123456789abcdefghij build"):
            self.assertEqual(scrub_text(text), text)


if __name__ == "__main__":
    unittest.main()
