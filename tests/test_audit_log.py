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


if __name__ == "__main__":
    unittest.main()
