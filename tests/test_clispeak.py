"""Plain words to allowlisted command lines (voice_os.clispeak), and how their output is said (voice_os.clireadings).

No desktop here. Phrases are matched as text; readings get recorded output in this laptop's shapes (2026-11-01),
with made-up names and documentation addresses (192.0.2.x); the runs are real read-only commands (git log, wc,
grep, find, head, uname, which) in a temporary git project, their logs in a temporary folder.
"""

from __future__ import annotations

import platform
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from voice_os import commands
from voice_os.cancel import CancelToken
from voice_os.clireadings import READINGS, reading, size_words
from voice_os.clispeak import (
    _COMPUTER,
    _PROJECT,
    CLI_ANSWER,
    DISK_USE,
    FIND_TAIL,
    GREP_HEAD,
    PROCESSES,
    PROCESSES_BY_MEMORY,
    made_here,
    match,
    run_cli_answer,
    spoken_file,
    verify_cli_answer,
)
from voice_os.commands import parse_line
from voice_os.controls import control_command, goal_line
from voice_os.files import ApprovedRoot, FileLibrary
from voice_os.parse import parse
from voice_os.registry import CAPABILITIES, tier_for, validate
from tests.grants import with_grant


def _line(phrase: str) -> str:
    found = match(phrase)
    assert isinstance(found, tuple), (phrase, found)
    return found[1]["line"]


# Phrases of the templates (the tables are checked whole below).
_MADE = {
    "show the last five commits": "git log --oneline -5",
    "show the last 12 commits": "git log --oneline -12",
    "what were the last three commits": "git log --oneline -3",
    "show me the last few commits": "git log --oneline -5",
    "list the files in this folder": "ls -la",
    "list the files named kalman filter": f"find . -type f -iname *kalman*filter* {FIND_TAIL}",
    "which files are called test underscore app": f"find . -type f -iname *test_app* {FIND_TAIL}",
    "grep for kalman gain": f"{GREP_HEAD} kalman.?gain",
    "which lines mention os dot environ": f"{GREP_HEAD} os.environ",
    "where is spoken number used in this project": f"{GREP_HEAD} spoken.?number",
    "count the lines in read me dot md": "wc -l readme.md",
    "how many lines does parse dot py have": "wc -l parse.py",
    "how many lines are there in the makefile": "wc -l makefile",
    "show the first lines of src slash app dot py": "head -n 10 src/app.py",
    "show me the first twenty lines of test app dot py": "head -n 20 test_app.py",
    "is git installed": "which git",
    "is python three installed": "which python3",
    "where is vs code installed": "which code",
}


class PhraseTests(unittest.TestCase):
    def test_each_question_makes_its_exact_line(self):
        table = {
            "what is my ip address": "ip -brief address",
            "list the processes": PROCESSES,
            "which process is using the most memory": PROCESSES_BY_MEMORY,
            "show disk usage": DISK_USE,
            "which branch am i on": "git branch --show-current",
            "show the branches": "git branch -a",
            "list the files here": "ls -la",
            "which python am i using": "python3 --version",
            "how long has the computer been on": "uptime -p",
            "what kernel am i running": "uname -r",
            "which ports are open": "ss -tuln",
            "what is my default gateway": "ip route",
            "what is my screen resolution": "xrandr --current",
            "which wifi am i on": "nmcli device status",
            "what graphics card do i have": "lspci",
            **_MADE,
        }
        for phrase, line in table.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(match(phrase), (CLI_ANSWER, {"project": "this", "line": line}))

    def test_a_project_can_be_named_after_in_of_or_for(self):
        self.assertEqual(match("show the branches of classroom os"),
                         (CLI_ANSWER, {"project": "classroom os", "line": "git branch -a"}))
        self.assertEqual(match("which branch am i on in the voice os project"),
                         (CLI_ANSWER, {"project": "voice os", "line": "git branch --show-current"}))
        self.assertEqual(match("show the last five commits for this repo"),
                         (CLI_ANSWER, {"project": "this", "line": "git log --oneline -5"}))
        # Questions about this computer take no project.
        self.assertIsNone(match("what is my ip address in classroom os"))

    def test_counts_are_bounded(self):
        self.assertEqual(_line("show the last fifty commits"), "git log --oneline -50")
        self.assertEqual(match("show the last sixty commits"), "Say how many commits, from 1 to 50.")
        self.assertEqual(match("show the last zero commits"), "Say how many commits, from 1 to 50.")
        self.assertEqual(match("show the first ninety lines of read me dot md"), "Say how many lines, from 1 to 50.")
        self.assertIsNone(match("show the last banana commits"))

    def test_only_plain_words_fill_the_slots(self):
        refused = {
            "grep for $(reboot)": "plain letters and numbers",
            "grep for a b c d e f g": "plain letters and numbers",
            "list the files named ../etc": "plain words",
            "grep for token": "I do not search for token",
            "list the files named secret": "I do not search for secret",
            "count the lines in secrets dot txt": "looks like a secret file",
            "count the lines in this file": "Say the file's name",
        }
        for phrase, why in refused.items():
            with self.subTest(phrase=phrase):
                found = match(phrase)
                self.assertIsInstance(found, str)
                self.assertIn(why, str(found))
        self.assertEqual(spoken_file("read me dot md"), "readme.md")
        self.assertEqual(spoken_file("src slash voice os slash parse dot py"), "src/voice_os/parse.py")
        for spoken in ("dot env", "my essay", "a sonnet", "slash etc slash passwd dot txt", "dot dot slash x dot py",
                       "src slash dot dot slash x dot py"):
            with self.subTest(spoken=spoken):
                self.assertIsNone(spoken_file(spoken))

    def test_sentences_that_only_look_like_these_are_left_alone(self):
        for phrase in ("how many lines does a sonnet have", "how many lines are there in a poem",
                       "count the lines in my essay", "is the update installed", "is it installed",
                       "is everything installed", "is windows really installed",
                       "show me the commits of the day before"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(match(phrase))

    def test_older_meanings_are_kept(self):
        kept = {
            "what is running": "list_windows",
            "show the files": "open_app",
            "find files named kalman": "search_approved_files",
            "search the code for kalman": "search_approved_files",
            "show the git status": "project_changes",
            "what changed in the project": "project_changes",
            "what is using my memory": "system_status",
            "how much disk space do i have": "system_status",
        }
        for phrase, name in kept.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, name)
        self.assertEqual(parse("list the processes").name, CLI_ANSWER)

    def test_every_line_is_allowed_read_only_made_here_and_has_a_reading(self):
        lines = {*_COMPUTER.values(), *_PROJECT.values(), *_MADE.values()}
        for line in lines:
            with self.subTest(line=line):
                checked = parse_line(line)
                self.assertNotIsInstance(checked, str, checked)
                assert not isinstance(checked, str)
                self.assertEqual(checked.tier, 0)
                self.assertTrue(made_here(line))
                self.assertIsNotNone(reading(checked.rule.prefix))
        self.assertTrue(all(isinstance(prefix, tuple) for prefix in READINGS))


class CapabilityTests(unittest.TestCase):
    def test_the_capability_takes_no_line_but_its_own(self):
        capability = CAPABILITIES[CLI_ANSWER]
        self.assertIsNone(validate(capability, {"project": "this", "line": "uname -r"}))
        self.assertIsNone(validate(capability, {"project": "classroom os", "line": "git log --oneline -7"}))
        for line in ("git log --stat", "git log --oneline -99", "git log --oneline -0", "rm -rf x", "cat .env",
                     "ls -la src", "grep -rn x /etc", "head -n 10 ../x", "which a b", "uname -a", "ps aux",
                     "ls; rm x", "git add -A", "python3 -m pytest", "date -s 12:00"):
            with self.subTest(line=line):
                self.assertEqual(validate(capability, {"project": "this", "line": line}),
                                 "argument line contains a forbidden character" if ";" in line
                                 else "invalid argument values: line, project")
        self.assertEqual(validate(capability, {"project": "../etc", "line": "uname -r"}),
                         "invalid argument values: line, project")
        self.assertEqual(tier_for(CLI_ANSWER, {"project": "this", "line": "uname -r"}, CAPABILITIES), 0)
        self.assertEqual(tier_for(CLI_ANSWER, {"project": "this", "line": "rm -rf x"}, CAPABILITIES), 4)
        self.assertEqual(tier_for(CLI_ANSWER, {"project": "this", "line": "make -j8"}, CAPABILITIES), 4)

    def test_run_refuses_a_line_it_did_not_make_without_running_anything(self):
        ctx = SimpleNamespace(files=FileLibrary(()), notes={}, cancel=CancelToken(), desktop=None)
        with mock.patch.object(commands.subprocess, "Popen") as popen:
            self.assertEqual(run_cli_answer({"project": "this", "line": "git log --stat"}, ctx),
                             "I run only the command lines my own questions make.")
            self.assertEqual(run_cli_answer({"project": "this", "line": "rm -rf x"}, ctx),
                             "rm is never run by Voice OS.")
        popen.assert_not_called()

    def test_a_question_is_a_control_with_a_plain_goal(self):
        found = control_command("what is my ip address")
        assert found is not None
        self.assertEqual(found.capability, CLI_ANSWER)
        self.assertEqual(goal_line(found.capability, found.arguments),
                         "Run ip -brief address on this computer and say what it shows.")
        found = control_command("which branch am i on")
        assert found is not None
        self.assertEqual(goal_line(found.capability, found.arguments),
                         "Run git branch --show-current in the project in view and say what it shows.")


def _said(prefix: tuple[str, ...], output: str, where: str = "", line: str = "") -> str:
    found = reading(prefix)
    assert found is not None
    run = commands.CommandRun(where, line, 0, 0.1, output, "log")
    return found.say(run.lines(), where, tuple((line or " ".join(prefix)).split()))


class ReadingTests(unittest.TestCase):
    def test_this_computer(self):
        cases = [
            (("ip", "-brief", "address"),
             "lo               UNKNOWN        127.0.0.1/8 ::1/128 \n"
             "wlp0s20f3        UP             192.0.2.37/24 fe80::1:2:3:4/64 \n",
             "Your local IP address is 192.0.2.37, on Wi-Fi (wlp0s20f3)."),
            (("ip", "-brief", "address"), "lo UNKNOWN 127.0.0.1/8 ::1/128\nwlp0s20f3 DOWN\n",
             "No network interface has an IPv4 address, so this computer looks offline."),
            (("ip", "route"),
             "default via 192.0.2.1 dev wlp0s20f3 proto dhcp src 192.0.2.37 metric 600 \n"
             "192.0.2.0/24 dev wlp0s20f3 proto kernel scope link src 192.0.2.37 metric 600 \n",
             "Your default gateway is 192.0.2.1, through Wi-Fi (wlp0s20f3)."),
            (("ss",),
             "Netid State  Recv-Q Send-Q    Local Address:Port  Peer Address:Port\n"
             "udp   UNCONN 0      0            127.0.0.54:53         0.0.0.0:*   \n"
             "udp   UNCONN 0      0         127.0.0.53%lo:53         0.0.0.0:*   \n"
             "udp   UNCONN 0      0               0.0.0.0:5353       0.0.0.0:*   \n"
             "udp   UNCONN 0      0                 [::1]:323           [::]:*   \n"
             "tcp   LISTEN 0      511           127.0.0.1:43305      0.0.0.0:*   \n"
             "tcp   LISTEN 0      4096      127.0.0.53%lo:53         0.0.0.0:*   \n"
             "tcp   LISTEN 0      4096          127.0.0.1:11434      0.0.0.0:*   \n",
             "TCP ports listening: 53, 11434, 43305, for this computer only. "
             "UDP ports listening: 53, 323, 5353; open to the network: 5353."),
            (("df",),
             "Filesystem               Size  Used Avail Use% Mounted on\n"
             "/dev/mapper/vg0-lv_root   79G   27G   49G  35% /\n"
             "/dev/nvme0n1p5          1022M  6.4M 1016M   1% /boot/efi\n"
             "/dev/mapper/vg0-lv_var    50G   39G  8.2G  83% /var\n",
             "Disk use: / is 35% full, 49 gigabytes free of 79 gigabytes; /boot/efi is 1% full, 1016 megabytes free "
             "of 1022 megabytes; /var is 83% full, 8.2 gigabytes free of 50 gigabytes. The fullest is /var at 83%."),
            (("lsblk",),
             "NAME    MAJ:MIN RM   SIZE RO TYPE MOUNTPOINTS\n"
             "zram0   251:0    0   3.7G  0 disk [SWAP]\n"
             "nvme0n1 259:0    0 476.9G  0 disk \n",
             "2 disks: zram0, 3.7 gigabytes, used as swap; nvme0n1, 476.9 gigabytes."),
            (("lscpu",),
             "Architecture:                            x86_64\n"
             "CPU(s):                                  8\n"
             "Model name:                              Intel(R) Core(TM) i3-N305\n"
             "Core(s) per socket:                      8\n"
             "Socket(s):                               1\n"
             "CPU max MHz:                             3800.0000\n",
             "Intel Core i3-N305, 8 cores and 8 threads, up to 3.8 gigahertz."),
            (("nproc",), "8\n", "8 logical processors are available."),
            (("uptime",), "up 2 hours, 16 minutes\n", "The computer has been up 2 hours, 16 minutes."),
            (("uname",), "7.0.0-38-generic\n", "You are running kernel 7.0.0-38-generic."),
            (("hostname",), "demo-laptop\n", "This computer is called demo-laptop."),
            (("python3", "--version"), "Python 3.14.4\n", "Python 3.14.4."),
            (("node", "--version"), "v22.22.1\n", "Node v22.22.1."),
            (("xrandr", "--current"),
             "Screen 0: minimum 320 x 200, current 1920 x 1080, maximum 16384 x 16384\n"
             "eDP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis) 344mm x 193mm\n"
             "   1920x1080     60.01*+  60.01  \n"
             "   1680x1050     60.01  \n"
             "HDMI-1 disconnected (normal left inverted right x axis y axis)\n",
             "One display: eDP-1, 1920 by 1080 at 60 hertz, primary."),
            (("nmcli", "device", "status"),
             "DEVICE             TYPE      STATE                   CONNECTION \n"
             "wlp0s20f3          wifi      connected               Home Net   \n"
             "lo                 loopback  connected (externally)  lo         \n"
             "p2p-dev-wlp0s20f3  wifi-p2p  disconnected            --         \n",
             "Wi-Fi wlp0s20f3 is connected to Home Net."),
            (("nmcli", "device", "status"),
             "DEVICE     TYPE  STATE         CONNECTION \nwlp0s20f3  wifi  disconnected  --         \n",
             "No network device is connected: wlp0s20f3 is disconnected."),
            (("lsusb",),
             "Bus 001 Device 001: ID 1d6b:0002 Linux Foundation 2.0 root hub\n"
             "Bus 003 Device 002: ID 3554:fc06 CX 2.4G Receiver\n"
             "Bus 003 Device 004: ID 8087:0026 Intel Corp. AX201 Bluetooth\n",
             "2 USB devices: CX 2.4G Receiver; Intel Corp. AX201 Bluetooth."),
            (("lspci",),
             "00:00.0 Host bridge: Intel Corporation Device 4617\n"
             "00:02.0 VGA compatible controller: Intel Corporation Alder Lake-N [UHD Graphics]\n"
             "00:14.3 Network controller: Intel Corporation Alder Lake-N PCH CNVi WiFi\n",
             "Graphics: Intel Corporation Alder Lake-N [UHD Graphics]. 3 PCI devices in all."),
            (("which",), "/usr/bin/git\n", "git is at /usr/bin/git."),
            (("which",), "", "git is not installed, or not on the program path."),
        ]
        for prefix, output, said in cases:
            with self.subTest(prefix=prefix, said=said):
                line = "which git" if prefix == ("which",) else ""
                self.assertEqual(_said(prefix, output, line=line), said)

    def test_the_busiest_programs_come_first_and_ps_itself_is_left_out(self):
        output = ("    PID COMMAND         %CPU %MEM\n"
                  "  20001 ps               100  0.0\n"
                  "  10193 Isolated Web Co 17.2  7.9\n"
                  "   5421 code            16.5  5.5\n"
                  "   9743 firefox         10.1  5.6\n"
                  "  14115 code             6.3 11.2\n"
                  "   1749 Xorg             6.2  1.0\n"
                  "    999 tiny             0.0  0.1\n")
        self.assertEqual(_said(("ps", "-eo", "pid,comm,%cpu,%mem"), output, line=PROCESSES),
                         "6 processes. Using the most CPU, averaged since each started: Isolated Web Co 17.2%, "
                         "code 16.5%, firefox 10.1%, code 6.3%, Xorg 6.2%.")
        self.assertTrue(_said(("ps", "-eo", "pid,comm,%cpu,%mem"), output, line=PROCESSES_BY_MEMORY)
                        .startswith("6 processes. Using the most memory: Isolated Web Co 7.9%, code 5.5%"))

    def test_the_project(self):
        self.assertEqual(_said(("git", "log"), "9e15985 test: golden parses\nd55cd20 refactor: capability packs\n",
                               "demo", "git log --oneline -2"),
                         "The last 2 commits in demo, newest first: test: golden parses; refactor: capability packs.")
        self.assertEqual(_said(("git", "log"), "", "demo", "git log --oneline -2"), "There are no commits in demo yet.")
        self.assertEqual(_said(("git", "branch"), "pack/cli\n", "demo", "git branch --show-current"),
                         "You are on branch pack/cli in demo.")
        self.assertEqual(_said(("git", "branch"),
                               "* main\n+ pack/cli\n  pack/keys\n  remotes/origin/HEAD -> origin/main\n"
                               "  remotes/origin/main\n", "demo", "git branch -a"),
                         "3 branches in demo: main (current), pack/cli, pack/keys. 1 remote branch: origin/main.")
        listing = ("total 24\n"
                   "drwxr-xr-x  5 ahmad ahmad 4096 Nov  1 21:00 .\n"
                   "drwxr-xr-x 30 ahmad ahmad 4096 Nov  1 20:00 ..\n"
                   "drwxr-xr-x  8 ahmad ahmad 4096 Nov  1 21:00 .git\n"
                   "-rw-r--r--  1 ahmad ahmad  120 Nov  1 21:00 READ ME.md\n"
                   "drwxr-xr-x  3 ahmad ahmad 4096 Nov  1 21:00 src\n"
                   "lrwxrwxrwx  1 ahmad ahmad    6 Nov  1 21:00 models -> /data/models\n"
                   "-rw-------  1 ahmad ahmad   60 Nov  1 21:00 api_token.txt\n")
        self.assertEqual(_said(("ls",), listing, "demo", "ls -la"),
                         "In demo: 1 folder and 2 files, and 1 hidden and 1 withheld. Folders: src. "
                         "Files: READ ME.md, models.")
        grep = "src/a.py:3:kalman_gain = 1\nsrc/b.py:9:KalmanGain()\nsrc/b.py:12:password=x\n"
        self.assertEqual(_said(("grep",), grep, "demo", f"{GREP_HEAD} kalman.?gain"),
                         "3 lines in demo mention kalman gain, in 2 files: src/a.py line 3, src/b.py line 9, "
                         "a withheld line.")
        self.assertEqual(_said(("grep",), "", "demo", f"{GREP_HEAD} kalman.?gain"),
                         "No line in demo mentions kalman gain.")
        self.assertEqual(_said(("find",), "./src/kalman_filter.py\n", "demo",
                               f"find . -type f -iname *kalman*filter* {FIND_TAIL}"),
                         "1 file in demo has kalman filter in the name: src/kalman_filter.py.")
        self.assertEqual(_said(("wc",), "  120 README.md\n", "demo", "wc -l README.md"), "README.md has 120 lines.")
        self.assertEqual(_said(("head",), "# Demo\n\nAPI_KEY=abc\n", "demo", "head -n 10 README.md"),
                         "The first 10 lines of README.md: # Demo / [withheld].")

    def test_sizes_in_words(self):
        self.assertEqual(size_words("8.2G"), "8.2 gigabytes")
        self.assertEqual(size_words("1G"), "1 gigabyte")
        self.assertEqual(size_words("512"), "512 bytes")
        self.assertEqual(size_words("odd"), "odd")


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", *argv], cwd=root,
                   check=True, capture_output=True)


class RunTests(unittest.TestCase):
    """Real read-only commands in a temporary project; the logs go to a temporary folder."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name) / "demo"
        (self.root / "docs").mkdir(parents=True)
        (self.root / "src").mkdir()
        (self.root / "README.md").write_text("# Demo\nhello\nAPI_KEY=must-not-be-said\n")
        (self.root / "docs" / "README.md").write_text("other\n")
        (self.root / "src" / "kalman_filter.py").write_text("kalman_gain = 1\n")
        logs = mock.patch.object(commands, "LOGS", Path(self.folder.name) / "logs")
        logs.start()
        self.addCleanup(logs.stop)
        self.addCleanup(self.folder.cleanup)
        self.ctx = SimpleNamespace(files=FileLibrary((ApprovedRoot("demo", self.root),)), notes={},
                                   cancel=CancelToken(), desktop=None, home=self.folder.name)

    def _ask(self, phrase: str) -> tuple[str, bool, str]:
        found = match(phrase)
        assert isinstance(found, tuple), found
        said = run_cli_answer(found[1], self.ctx)
        ok, evidence = verify_cli_answer(found[1], self.ctx, said)
        return said, ok, evidence

    @with_grant("spawn")
    def test_git_questions_are_answered_from_the_repository(self):
        _git(self.root, "init", "-q", "-b", "main")
        _git(self.root, "add", "README.md")
        _git(self.root, "commit", "-q", "-m", "first")
        _git(self.root, "add", "src")
        _git(self.root, "commit", "-q", "-m", "second")
        said, ok, evidence = self._ask("show the last two commits")
        self.assertEqual(said, "The last 2 commits in demo, newest first: second; first.")
        self.assertTrue(ok, evidence)
        self.assertIn("git log --oneline -2: exit 0", evidence)
        self.assertEqual(oct(Path(self.ctx.notes["command"].log).stat().st_mode & 0o777), "0o600")
        said, ok, _ = self._ask("which branch am i on")
        self.assertEqual((said, ok), ("You are on branch main in demo.", True))

    @with_grant("spawn")
    def test_a_failed_command_is_said_and_not_verified(self):
        said, ok, _ = self._ask("show the last two commits")
        self.assertTrue(said.startswith("git log --oneline -2 did not work in demo: "), said)
        self.assertFalse(ok)

    @with_grant("spawn")
    def test_a_spoken_file_name_is_found_in_the_project(self):
        said, ok, _ = self._ask("count the lines in read me dot md")
        self.assertEqual((said, ok), ("README.md has 3 lines.", True))
        self.assertEqual(self.ctx.notes["command"].command, "wc -l README.md")
        said, ok, _ = self._ask("show the first lines of read me dot md")
        self.assertEqual(said, "The first 10 lines of README.md: # Demo / hello / [withheld].")
        self.assertNotIn("must-not-be-said", said)
        said, ok, _ = self._ask("count the lines in docs slash read me dot md")
        self.assertEqual(said, "docs/README.md has 1 line.")

    def test_missing_ambiguous_and_secret_files_are_said_and_nothing_runs(self):
        (self.root / "a").mkdir()
        (self.root / "b").mkdir()
        (self.root / "a" / "notes.txt").write_text("x\n")
        (self.root / "b" / "notes.txt").write_text("y\n")
        (self.root / "logins.json").write_text("{}\n")
        (self.root / "My Notes.md").write_text("z\n")
        cases = {
            "count the lines in nothing dot txt": "I cannot find nothing.txt in demo.",
            "count the lines in notes dot txt": "There are several files called notes.txt in demo: a/notes.txt, "
                                                "b/notes.txt. Say the folder too.",
            "count the lines in logins dot json": "logins.json looks like a secret file, so I will not read it.",
            "count the lines in my notes dot md": "My Notes.md has a space or a mark in its name, so I do not pass it "
                                                  "to a command.",
        }
        for phrase, expected in cases.items():
            with self.subTest(phrase=phrase):
                said, ok, _ = self._ask(phrase)
                self.assertEqual((said, ok), (expected, False))
        self.assertNotIn("command", self.ctx.notes)

    @with_grant("spawn")
    def test_searches_by_name_and_by_words(self):
        said, ok, _ = self._ask("list the files named kalman")
        self.assertEqual((said, ok), ("1 file in demo has kalman in the name: src/kalman_filter.py.", True))
        said, ok, _ = self._ask("grep for kalman gain")
        self.assertEqual((said, ok), ("1 line in demo mentions kalman gain, in 1 file: src/kalman_filter.py line 1.",
                                      True))
        said, ok, _ = self._ask("grep for nowhere to be found")
        self.assertEqual((said, ok), ("No line in demo mentions nowhere to be found.", True))

    @with_grant("spawn")
    def test_a_question_about_this_computer_needs_no_project(self):
        self.ctx.files = FileLibrary(())
        said, ok, _ = self._ask("what kernel am i running")
        self.assertEqual((said, ok), (f"You are running kernel {platform.release()}.", True))
        self.assertEqual(self.ctx.notes["command"].project, "")
        self.assertNotIn("project", self.ctx.notes)
        said, ok, _ = self._ask("is zzqxv installed")
        self.assertEqual((said, ok), ("zzqxv is not installed, or not on the program path.", True))
        # A git question still needs an approved project.
        found = match("which branch am i on")
        assert isinstance(found, tuple)
        self.assertEqual(run_cli_answer(found[1], self.ctx), "Say which project. Approved projects are none.")

    def test_a_named_project_that_is_not_approved_is_said(self):
        said = run_cli_answer({"project": "classroom os", "line": "git branch -a"}, self.ctx)
        self.assertEqual(said, "classroom os is not an approved project. Approved projects are demo.")
        self.assertEqual(commands.run_command({"project": "classroom os", "line": "uname -r"}, self.ctx), said)


if __name__ == "__main__":
    unittest.main()
