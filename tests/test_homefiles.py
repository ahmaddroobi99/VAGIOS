"""Read-only questions about your own files: newest downloads, where a file is, and opening its folder.

Every home folder here is a scratch folder; Thunar is a stand-in that only records what it was asked to open.
"""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path

from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os import homefiles
from voice_os.cancel import CancelToken, Cancelled
from voice_os.controls import control_command
from voice_os.homefiles import ago, downloads_line, find_in_home, recent_downloads


def _touch(path: Path, age: float = 0.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")
    moment = time.time() - age
    os.utime(path, (moment, moment))
    return path


class ParseTests(unittest.TestCase):
    def test_the_phrases_and_what_they_mean(self):
        cases = {
            "what did i download": ("recent_downloads", {}),
            "what is in my downloads folder": ("recent_downloads", {}),
            "where is the file resume dot pdf": ("find_home_file", {"file": "resume dot pdf"}),
            "find the file called notes dot txt": ("find_home_file", {"file": "notes dot txt"}),
            "where did i put budget dot xlsx": ("find_home_file", {"file": "budget dot xlsx"}),
            "open that folder": ("open_folder", {"folder": "found"}),
        }
        for phrase, (capability, arguments) in cases.items():
            with self.subTest(phrase=phrase):
                control = control_command(phrase)
                self.assertIsNotNone(control)
                assert control is not None
                self.assertEqual((control.capability, control.arguments), (capability, arguments))

    def test_finding_words_on_a_page_is_still_the_page_search(self):
        control = control_command("find installation on the page")
        assert control is not None
        self.assertEqual(control.capability, "find_on_page")


class DownloadsLineTests(unittest.TestCase):
    def test_ages(self):
        self.assertEqual([ago(s) for s in (5, 90, 7200, 90000, 3 * 86400)],
                         ["just now", "1 minute ago", "2 hours ago", "yesterday", "3 days ago"])

    def test_newest_first_partial_and_hidden_files_left_out_and_secret_names_withheld(self):
        folder = Path(tempfile.mkdtemp())
        _touch(folder / "old.zip", 3 * 86400)
        _touch(folder / "report.pdf", 300)
        _touch(folder / "passwords.csv", 60)
        _touch(folder / "photo.jpg", 7200)
        _touch(folder / "movie.mkv.part")
        _touch(folder / ".hidden")
        (folder / "a folder").mkdir()
        (folder / "link.pdf").symlink_to(folder / "report.pdf")
        done, arriving = recent_downloads(folder)
        self.assertEqual([path.name for path, _ in done], ["passwords.csv", "report.pdf", "photo.jpg", "old.zip"])
        self.assertEqual(arriving, 1)
        said = downloads_line(done, arriving, time.time())
        self.assertEqual(said, "Your newest downloads: a private file, 1 minute ago; report.pdf, 5 minutes ago; "
                               "photo.jpg, 2 hours ago; and 1 more. One download is still arriving.")

    def test_a_placeholder_beside_its_part_file_is_still_arriving(self):
        # Firefox keeps an empty file at the final name beside name.part until the download ends.
        folder = Path(tempfile.mkdtemp())
        _touch(folder / "report.pdf", 300)
        _touch(folder / "big.zip").write_bytes(b"")
        _touch(folder / "big.zip.part")
        _touch(folder / "setup.exe")
        _touch(folder / "setup.exe.crdownload")
        done, arriving = recent_downloads(folder)
        self.assertEqual([path.name for path, _ in done], ["report.pdf"])
        self.assertEqual(arriving, 2)

    def test_one_and_none(self):
        now = time.time()
        self.assertEqual(downloads_line([(Path("a.pdf"), now - 10)], 0, now), "Your newest download is a.pdf, just now.")
        self.assertEqual(downloads_line([], 2, now),
                         "There are no finished downloads in your downloads folder. 2 downloads are still arriving.")


class FindTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())

    def test_any_letter_case_hidden_and_pruned_folders_skipped_and_files_outside_the_folders_ignored(self):
        _touch(self.home / "Documents" / "Jobs" / "Resume.PDF")
        _touch(self.home / "Documents" / ".cache" / "resume.pdf")
        _touch(self.home / "Downloads" / "node_modules" / "resume.pdf")
        _touch(self.home / ".local" / "resume.pdf")
        _touch(self.home / "resume.pdf")
        found, short = find_in_home(self.home, ["resume.pdf"], CancelToken())
        self.assertEqual(found, [self.home / "Documents" / "Jobs" / "Resume.PDF"])
        self.assertFalse(short)

    def test_folders_too_deep_and_the_entry_limit_are_reported_as_a_short_search(self):
        deep = self.home / "Documents"
        for level in range(homefiles.SCAN_DEPTH + 1):
            deep = deep / f"d{level}"
        _touch(deep / "x.txt")
        found, short = find_in_home(self.home, ["x.txt"], CancelToken())
        self.assertEqual((found, short), ([], True))
        for index in range(5):
            _touch(self.home / "Music" / f"song{index}.mp3")
        old = homefiles.SCAN_LIMIT
        homefiles.SCAN_LIMIT = 2
        self.addCleanup(setattr, homefiles, "SCAN_LIMIT", old)
        self.assertTrue(find_in_home(self.home, ["song4.mp3"], CancelToken())[1])

    def test_stop_ends_the_search(self):
        _touch(self.home / "Documents" / "a.txt")
        cancel = CancelToken()
        cancel.cancel()
        with self.assertRaises(Cancelled):
            find_in_home(self.home, ["a.txt"], cancel)


class ActorTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.desk = Desk()
        self.desk.add("voice-os voice-os", "Voice OS")
        self.spawned: list[tuple[str, ...]] = []

        def spawn(argv):
            self.spawned.append(tuple(argv))
            self.desk.order.insert(0, self.desk.add("thunar Thunar", f"{Path(argv[1]).name} - Thunar"))

        self.actor = _actor(self.desk, spawn=spawn)
        self.actor.runtime.home = self.home

    def test_newest_downloads_are_spoken_and_the_log_keeps_no_names(self):
        # A name no field of an audit record can hold by itself: since the batch honest-outcomes the record's proof
        # word for a result the capability reports about itself is "reported", which a file called report.pdf hid in.
        _touch(self.home / "Downloads" / "zebraquartz.pdf", 120)
        said = self.actor.accept("what did i download")
        self.assertEqual(said, "Your newest download is zebraquartz.pdf, 2 minutes ago.")
        record = self.actor.runtime.audit.records[-1]
        self.assertTrue(record["verified"])
        self.assertNotIn("zebraquartz", str(record))
        self.assertEqual(self.spawned, [])

    def test_no_downloads_folder(self):
        self.assertEqual(self.actor.accept("what did i download"), "You have no downloads folder.")

    def test_one_file_found_then_its_folder_opens_and_the_log_keeps_no_names(self):
        _touch(self.home / "Documents" / "Jobs" / "resume.pdf", 3 * 86400)
        said = self.actor.accept("where is the file resume dot pdf")
        self.assertEqual(said, "resume.pdf is in Documents/Jobs, changed 3 days ago. Say open that folder to see it.")
        self.assertEqual(self.actor.accept("open that folder"), "The folder is open.")
        self.assertEqual(self.spawned, [("thunar", str(self.home / "Documents" / "Jobs"))])
        records = self.actor.runtime.audit.records
        self.assertTrue(all(record["verified"] for record in records[-2:]))
        # The name you said is your command, kept like a search's words; where the file was found is not kept.
        self.assertEqual(records[-2]["arguments"], {"file": "resume dot pdf"})
        self.assertNotIn("Jobs", str(records))

    def test_several_none_and_a_secret_name(self):
        for folder in ("Desktop", "Downloads", "Documents/old", "Documents/older"):
            _touch(self.home / folder / "notes.txt")
        said = self.actor.accept("where is the file notes dot txt")
        self.assertEqual(said, "There are 4 files called notes.txt: in Desktop, in Downloads, in Documents/old, and 1 more.")
        self.assertEqual(self.actor.accept("open that folder"),
                         "No file was found to show. Say where is the file, and its name.")
        self.assertEqual(self.actor.accept("where is the file plan dot md"), "I cannot find plan.md in your home folders.")
        self.assertEqual(self.actor.accept("where is the file passwords dot txt"), "I do not look for secret files.")
        self.assertEqual(self.spawned, [])

    def test_a_spoken_name_with_spaces_matches_underscores(self):
        _touch(self.home / "Documents" / "tax_return.pdf")
        said = self.actor.accept("where is the file tax return dot pdf")
        self.assertTrue(said.startswith("tax_return.pdf is in Documents, changed just now."), said)

    def test_a_folder_that_has_gone_is_not_opened(self):
        path = _touch(self.home / "Documents" / "Jobs" / "resume.pdf")
        self.actor.accept("where is the file resume dot pdf")
        path.unlink()
        path.parent.rmdir()
        self.assertEqual(self.actor.accept("open that folder"),
                         "No file was found to show. Say where is the file, and its name.")
        self.assertEqual(self.spawned, [])


if __name__ == "__main__":
    unittest.main()
