"""The append-only audit log: what a record keeps of a secret, and what "what failed" answers from it.

Every secret below is invented. The log is a temporary file, read back as written, so a test sees what a later
session (or a report quoting records) would find on disk.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from voice_os.audit import AuditLog

PASSWORD = "hunter2Zq"
URL_TOKEN = "tok3nInvented998877"
KEY = "sk-ant-inventedabcdefghijklmnop"
USERINFO = "pa55Invented"
SIGNATURE = "f00dfacecafe1234"


class RedactionTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "audit.jsonl"
        self.log = AuditLog(self.path)

    def _written(self) -> str:
        return self.path.read_text(encoding="utf-8")

    def test_secret_values_never_reach_the_log_whatever_their_key(self):
        self.log.append({
            "capability": "insert_text", "tier": 2,
            "goal": f"log in with password {PASSWORD}",
            "arguments": {"url": f"https://example.invalid/callback?token={URL_TOKEN}&page=2",
                          "text": f"the key is {KEY}",
                          "remote": f"https://ahmad:{USERINFO}@git.example.invalid/repo.git",
                          "signed": f"https://bucket.example.invalid/f?X-Amz-Signature={SIGNATURE}&sig={SIGNATURE}",
                          "steps": [{"note": f"password: {PASSWORD}"}]},
            "outcome": f"Typed {KEY}.",
        })
        written = self._written()
        for secret in (PASSWORD, URL_TOKEN, KEY, USERINFO, SIGNATURE):
            with self.subTest(secret=secret):
                self.assertNotIn(secret, written)
                self.assertNotIn(secret, json.dumps(self.log.records))
        # Before the fix (24ad410) only keys named like a secret were redacted: every value above was kept verbatim.
        self.assertNotIn(PASSWORD, self.log.latest())

    def test_bytes_values_keys_and_spoken_passwd_are_scrubbed(self):
        token = "ghp_" + "Invented0123456789abcdefXYZ"
        self.log.append({"capability": "insert_text", "goal": f"type passwd {PASSWORD} then pwd {PASSWORD}x",
                         "arguments": {token: 1, "raw": f"password={PASSWORD}".encode()}})
        written = self._written()
        for secret in (PASSWORD, token):
            with self.subTest(secret=secret):
                self.assertNotIn(secret, written)

    def test_ordinary_values_and_key_named_redaction_are_kept(self):
        record = self.log.append({
            "capability": "open_url", "tier": 1, "goal": "open the password settings page",
            "arguments": {"url": "https://example.invalid/search?q=robotics&page=2", "api_key": "anything"},
            "outcome": "Opened the page.", "verified": True, "evidence": "title changed",
        })
        self.assertEqual(record["goal"], "open the password settings page")
        self.assertEqual(record["arguments"], {"url": "https://example.invalid/search?q=robotics&page=2",
                                               "api_key": "[redacted]"})
        self.assertEqual((record["outcome"], record["verified"], record["evidence"]),
                         ("Opened the page.", True, "title changed"))


class LastFailureTests(unittest.TestCase):
    def test_a_pending_approval_preview_or_cancel_is_not_a_failure(self):
        log = AuditLog()
        # The shapes Runtime writes: a step that waits for approve, a dry run, a stop and a rejected approval's ask.
        log.append({"capability": "files.save", "approval": "pending",
                    "outcome": "The new file x. Say approve to Save.", "verified": False, "evidence": "waiting"})
        self.assertEqual(log.last_failure(), "Nothing has failed.")
        log.append({"capability": "close_window", "approval": "not_required", "outcome": "Would close the window.",
                    "verified": False, "evidence": "dry run"})
        log.append({"capability": "close_window", "approval": "cancelled", "outcome": "Stopped.", "verified": False,
                    "evidence": "cancelled"})
        self.assertEqual(log.last_failure(), "Nothing has failed.")

    def test_the_last_real_failure_is_still_said_past_later_waiting_records(self):
        log = AuditLog()
        log.append({"capability": "click", "approval": "approved", "outcome": "The click did not change the page.",
                    "verified": False, "evidence": "nothing changed after click"})
        log.append({"capability": "files.save", "approval": "pending",
                    "outcome": "The new file x. Say approve to Save.", "verified": False, "evidence": "waiting"})
        self.assertEqual(log.last_failure(),
                         "The click did not change the page. Evidence: nothing changed after click.")


class LastLineTests(unittest.TestCase):
    """C6: a new AuditLog keeps the log's last record without reading the whole file, and a last line that was only
    half written (a crash, a full disk) still leaves the whole line before it, not nothing."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "audit.jsonl"

    def _write(self, records: list[dict[str, object]], tail: bytes = b"") -> None:
        with self.path.open("wb") as file:
            for record in records:
                file.write(json.dumps(record).encode("ascii") + b"\n")
            file.write(tail)

    def _load(self) -> tuple[AuditLog, int]:
        """The log as a new session loads it, and how many bytes it read from any file it opened."""
        import builtins
        import io
        from unittest import mock

        opened = io.open
        read: list[int] = []

        class Counting:
            def __init__(self, file):
                self.file = file

            def read(self, size=-1):
                data = self.file.read(size)
                read.append(len(data))
                return data

            def __getattr__(self, name):
                return getattr(self.file, name)

            def __enter__(self):
                return self

            def __exit__(self, *_exc):
                self.file.close()

        def counting_open(*args, **kwargs):
            return Counting(opened(*args, **kwargs))

        with mock.patch.object(io, "open", counting_open), mock.patch.object(builtins, "open", counting_open):
            log = AuditLog(self.path)
        return log, sum(read)

    def test_a_torn_last_line_yields_the_line_before(self):
        first = {"capability": "open_app", "outcome": "Opened Files.", "verified": True}
        second = {"capability": "close_window", "outcome": "Closed the window.", "verified": True}
        for case, tail in (
            ("cut in a value", b'{"capability": "click", "outc'),
            ("cut in a character", '{"outcome": "café'.encode("utf-8")[:-1]),
            ("cut, then blank lines", b'{"capability": "click"\n\n'),
        ):
            with self.subTest(case):
                self._write([first, second], tail)
                log, _ = self._load()
                self.assertEqual(log.records, [second])
                self.assertEqual(log.count, 1)
                self.assertIn("close_window", log.latest())

    def test_a_large_log_is_not_read_whole(self):
        filler = {"capability": "open_app", "outcome": "Opened Files.", "verified": True, "evidence": "x" * 400}
        last = {"capability": "close_window", "outcome": "Closed the window.", "verified": True}
        self._write([filler] * 20000 + [last])
        size = self.path.stat().st_size
        self.assertGreater(size, 8_000_000)
        log, read = self._load()
        self.assertEqual(log.records, [last])
        self.assertGreater(read, 0)
        self.assertLess(read, 1_200_000)  # the newest pieces only, never the whole log

    def test_a_last_record_longer_than_one_piece_is_kept_whole(self):
        long = {"capability": "files.read", "outcome": "Read it.", "verified": True, "evidence": "y" * 300_000}
        self._write([{"capability": "open_app"}, long], b"\n")
        log, _ = self._load()
        self.assertEqual(log.records, [long])

    def test_an_empty_or_unreadable_log_keeps_nothing(self):
        for case, tail in (("empty", b""), ("only a torn line", b'{"capability": "cli')):
            with self.subTest(case):
                self._write([], tail)
                log, _ = self._load()
                self.assertEqual((log.records, log.count), ([], 0))


if __name__ == "__main__":
    unittest.main()
