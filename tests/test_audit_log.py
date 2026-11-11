"""The append-only audit log: what a record keeps of a secret.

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


if __name__ == "__main__":
    unittest.main()
