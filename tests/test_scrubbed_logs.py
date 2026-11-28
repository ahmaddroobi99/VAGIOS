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
from voice_os.files import ApprovedRoot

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


if __name__ == "__main__":
    unittest.main()
