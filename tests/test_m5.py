"""Form preview, fill, and the stop before submit."""

from __future__ import annotations

import ast
import json
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from voice_os.cancel import CancelToken
from voice_os.forms import Button, Field, Snapshot, parse_facts
from voice_os.ptt import Actor

ROOT = Path(__file__).resolve().parents[1]


def _field(label, required=False, kind="text", value=""):
    item = Field(label, kind, required, value)
    item.writes = []

    def set_text(text, item=item):
        item.writes.append(text)
        item.value = text
        return True

    item.set_text = set_text
    return item


def _form(pid=50):
    fields = [
        _field("First name", required=True),
        _field("Last name", required=True),
        _field("Email", required=True),
        _field("Summary"),
        _field("Password", kind="password"),
    ]
    presses = []

    def press():
        presses.append(True)
        return True

    snapshot = Snapshot("Voice OS form", pid, fields, [Button("Submit", press)])
    # The window the form is in, as the window manager names it.
    snapshot.window = "Voice OS form — Mozilla Firefox"
    return snapshot, presses


def _goes_to(snapshot, title="Thank you — Mozilla Firefox"):
    """The page sends the form when its submit button is pressed: read again, the window is titled ``title``
    and shows no form. That is what "Submitted the form" needs (REQ-P7-002); a press the form does not show
    is unconfirmed (tests/test_form_submit.py)."""
    button = snapshot.buttons[0]
    press = button.press

    def submit():
        pressed = press()
        snapshot.fields, snapshot.buttons, snapshot.window = [], [], title
        return pressed

    button.press = submit


def _actor(snapshot, **kwargs):
    kwargs.setdefault("effects", memory_log())
    return Actor(object(), CancelToken(), inspect=lambda: snapshot, **kwargs)


class ParseTests(unittest.TestCase):
    def test_email_words_become_an_address(self):
        facts = parse_facts("my first name is ada my email is ada at example dot com")
        self.assertEqual(facts["First name"], "Ada")
        self.assertEqual(facts["Email"], "ada@example.com")


class FillTests(unittest.TestCase):
    def test_preview_then_approve_leaves_unknown_fields_blank(self):
        snapshot, presses = _form()
        with tempfile.TemporaryDirectory() as folder:
            drafts = Path(folder) / "drafts.jsonl"
            actor = _actor(snapshot, drafts=drafts)
            said = actor.accept(
                "fill the form my first name is ada my last name is lovelace my email is ada@example.com"
            )
            self.assertIn("First name Ada.", said)
            self.assertIn("Last name Lovelace.", said)
            self.assertIn("Email ada@example.com.", said)
            self.assertIn("Summary stays blank.", said)
            self.assertIn("Password stays blank.", said)
            self.assertIn("Say approve to fill.", said)
            self.assertIn("I will not submit.", said)
            self.assertEqual(presses, [])
            self.assertEqual(snapshot.fields[0].writes, [])
            self.assertEqual(actor.accept("yes"), "Say approve or reject.")
            self.assertEqual(snapshot.fields[0].writes, [])
            filled = actor.accept("approve")
            self.assertEqual(filled, "Filled First name, Last name, and Email. I did not submit.")
            self.assertEqual(snapshot.fields[0].value, "Ada")
            self.assertEqual(snapshot.fields[1].value, "Lovelace")
            self.assertEqual(snapshot.fields[2].value, "ada@example.com")
            self.assertEqual(snapshot.fields[3].value, "")
            self.assertEqual(snapshot.fields[4].value, "")
            self.assertEqual(snapshot.fields[4].writes, [])
            self.assertEqual(presses, [])
            record = actor.runtime.audit.records[-1]
            self.assertEqual(record["capability"], "fill_form")
            self.assertTrue(record["verified"])
            self.assertEqual(record["tier"], 2)
            self.assertNotIn("ada@example.com", json.dumps(record))
            saved = drafts.read_text(encoding="utf-8")
            self.assertNotIn("ada@", saved)
            self.assertIn('"version": 1', saved)

    def test_invalid_email_and_password_are_not_filled(self):
        snapshot, _presses = _form()
        actor = _actor(snapshot)
        said = actor.accept("fill the form my email is not-an-email my password is secret")
        self.assertIn("Email is not valid.", said)
        self.assertIn("Password stays blank.", said)
        actor.accept("approve")
        self.assertEqual(snapshot.fields[2].writes, [])
        self.assertEqual(snapshot.fields[4].writes, [])
        self.assertNotIn("secret", json.dumps(actor.runtime.audit.records[-1]))

    def test_change_before_approve_replaces_the_preview(self):
        snapshot, _presses = _form()
        actor = _actor(snapshot)
        actor.accept("fill the form my email is ada@example.com")
        said = actor.accept("change email to ada@example.org")
        self.assertIn("Email ada@example.org.", said)
        actor.accept("approve")
        self.assertEqual(snapshot.fields[2].value, "ada@example.org")

    def test_yes_and_submit_do_not_press_the_button(self):
        snapshot, presses = _form()
        # Changed 2026-11-08: the page really sends the form when pressed. A press alone was "Submitted the
        # form." here, the false success REQ-P7-002 forbids; that needs the form gone and the title changed.
        _goes_to(snapshot)
        actor = _actor(snapshot)
        actor.accept("fill the form my first name is ada")
        self.assertEqual(actor.accept("submit the form"), "Approve the fill before submitting.")
        self.assertEqual(presses, [])
        actor.accept("approve")
        self.assertIn("I have not submitted it.", actor.accept("submit"))
        self.assertEqual(presses, [])
        self.assertEqual(actor.accept("yes"), "Say approve or reject.")
        # Changed 2026-11-02: the armed submit is tier 3, so plain approve asks for approve submit, as a step does.
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(presses, [])
        self.assertEqual(actor.accept("approve submit"),
                         "Submitted the form: the form is gone and the page is now Thank you.")
        self.assertEqual(presses, [True])
        record = actor.runtime.audit.records[-1]
        self.assertEqual(record["capability"], "submit_form")
        self.assertEqual(record["tier"], 3)
        self.assertEqual(record["approval"], "spoken")
        self.assertEqual((record["verified"], record["evidence"]),
                         (True, "form gone and window title changed after submit"))

    def test_approval_expires(self):
        snapshot, _presses = _form()
        now = [0.0]
        actor = _actor(snapshot, clock=lambda: now[0])
        actor.accept("fill the form my first name is ada")
        now[0] = 16
        self.assertEqual(actor.accept("approve"), "That approval expired.")
        self.assertEqual(snapshot.fields[0].writes, [])

    def test_reject_drops_the_preview(self):
        snapshot, _presses = _form()
        actor = _actor(snapshot)
        actor.accept("fill the form my first name is ada")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(snapshot.fields[0].writes, [])

    def test_profile_is_used_only_when_it_exists(self):
        snapshot, _presses = _form()
        actor = _actor(snapshot, profile=Path("/tmp/voice-os-missing-profile.json"))
        self.assertEqual(actor.accept("fill the form from my profile"), "There is no approved profile.")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            path.write_text(
                json.dumps(
                    {
                        "first_name": "ada",
                        "last_name": "lovelace",
                        "email": "ada@example.com",
                        "password": "secret",
                    }
                ),
                encoding="utf-8",
            )
            actor = _actor(snapshot, profile=path)
            said = actor.accept("fill the form from my profile")
            self.assertIn("First name Ada.", said)
            self.assertIn("Password stays blank.", said)
            self.assertNotIn("secret", said)
            actor.accept("approve")
            self.assertEqual(snapshot.fields[4].writes, [])

    def test_missing_fields_are_named(self):
        snapshot, _presses = _form()
        actor = _actor(snapshot)
        said = actor.accept("show me the fields that still need information")
        self.assertIn("First name", said)
        self.assertIn("Last name", said)
        self.assertIn("Email", said)
        self.assertNotIn("Summary", said)
        self.assertNotIn("Password", said)


class SafetyTests(unittest.TestCase):
    def test_protected_windows_and_a_text_editor_are_not_forms(self):
        for pid, command in ((301690, ""), (275136, ""), (9, "stage-desk/index.html")):
            snapshot, _presses = _form(pid=pid)
            actor = _actor(snapshot, command_line=lambda current, command=command, pid=pid: command if current == pid else "")
            self.assertEqual(actor.accept("review the form"), "The form is not in focus.")
            self.assertEqual(snapshot.fields[0].writes, [])
        editor = Snapshot("Notes", 50, [_field("Document")])
        actor = _actor(editor)
        self.assertEqual(actor.accept("fill the form my first name is ada"), "There is no form in focus.")
        self.assertEqual(editor.fields[0].writes, [])

    def test_unlabeled_field_is_not_filled(self):
        snapshot, _presses = _form()
        snapshot.unlabeled = 1
        actor = _actor(snapshot)
        said = actor.accept("fill the form my first name is ada")
        self.assertIn("One field has no label.", said)

    def test_dry_run_and_read_only_do_not_fill(self):
        snapshot, presses = _form()
        dry = _actor(snapshot, dry_run=True)
        said = dry.accept("fill the form my first name is ada")
        self.assertIn("The form would not change.", said)
        self.assertEqual(dry.accept("approve"), "There is nothing to approve.")
        locked = _actor(snapshot, read_only=True)
        self.assertEqual(locked.accept("fill the form my first name is ada"), "Read only mode will not fill the form.")
        self.assertEqual(snapshot.fields[0].writes, [])
        self.assertEqual(presses, [])

    def test_an_ordinary_phrase_does_not_inspect(self):
        def explode():
            raise AssertionError("inspected")

        actor = Actor(object(), CancelToken(), inspect=explode, effects=memory_log())
        self.assertEqual(actor.accept("make me a sandwich"), "I did not catch that.")
        self.assertEqual(actor.accept(""), "I did not catch that.")


class IsolationTests(unittest.TestCase):
    def test_form_modules_do_not_import_the_network_or_the_installer(self):
        for name in ("ptt.py", "forms.py"):
            source = (ROOT / "src" / "voice_os" / name).read_text(encoding="utf-8")
            self.assertNotIn("urllib", source)
            self.assertNotIn("voice_os.amo", source)
            self.assertNotIn("voice_os.extension", source)
            self.assertNotIn("voice_os.installcap", source)
            tree = ast.parse(source)
            modules = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules.append(node.module)
            for module in modules:
                self.assertNotIn("urllib", module)
                self.assertNotIn("extension", module.split("."))
                self.assertNotIn("installcap", module.split("."))


if __name__ == "__main__":
    unittest.main()
