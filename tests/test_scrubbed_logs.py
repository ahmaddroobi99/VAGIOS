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

from tests.grants import with_grant
from tests.test_commands import _Project
from voice_os import commands, devtools, files
from voice_os.cancel import CancelToken
from voice_os.files import KEY_SHAPE, ApprovedRoot, scrub_text
from voice_os.llm import PROVIDERS

SECRET = "hunter2-not-real"
CONFIG = f"db:\n  user: ahmad\n  password: {SECRET}\n  name: inventory\n"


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


if __name__ == "__main__":
    unittest.main()
