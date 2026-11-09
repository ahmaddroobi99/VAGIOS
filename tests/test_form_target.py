"""A submit approval belongs to the form that was previewed, even inside one process."""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from voice_os.audit import AuditLog
from voice_os.forms import Button, Field, FormSession, Snapshot, inspect_active


def _session():
    presses = []
    current = [Snapshot("Application", 50, [Field("Email", "text", True, "ada@example.com")],
                        [Button("Submit", lambda: presses.append(True) or True)])]
    audit = AuditLog()
    session = FormSession(audit, inspect=lambda: current[0], command_line=lambda _pid: "form-app")
    # The waits between the reads of the form after a press (voice_os.forms) take no time here.
    session.sleep = lambda _seconds: None
    return session, current, presses, audit


@pytest.mark.parametrize("changed", [
    {"title": "Different application"},
    {"fields": [Field("Recipient", "text", True, "ada@example.com")]},
    {"fields": [Field("Email", "text", True, "mallory@example.com")]},
    {"fields": [Field("Email", "text", True, "ada@example.com"), Field("Note", "text", False, "send me")]},
    {"fields": []},
    {"fields": [Field("Email", "password", True, "ada@example.com")]},
    {"unlabeled": 1},
])
def test_replaced_form_in_same_process_does_not_receive_approval(changed):
    session, current, presses, audit = _session()
    session.handle("submit")
    current[0] = replace(current[0], **changed)

    said = session.confirm_submit()

    assert presses == []
    assert "changed" in said.lower()
    assert audit.records[-1]["verified"] is False
    assert audit.records[-1]["approval"] == "rejected"
    assert session.confirm_submit() == "There is nothing to submit."


def test_mutating_existing_snapshot_does_not_mutate_approved_target():
    session, current, presses, _audit = _session()
    session.handle("submit")
    current[0].fields[0].value = "mallory@example.com"

    session.confirm_submit()

    assert presses == []


def test_changed_submit_button_cannot_spend_approval():
    session, current, presses, _audit = _session()
    session.handle("submit")
    current[0].buttons[0].label = "Purchase"

    session.confirm_submit()

    assert presses == []


def test_unchanged_reinspected_form_can_be_submitted_once():
    session, current, presses, _audit = _session()
    session.handle("submit")
    current[0] = replace(current[0], fields=[replace(item) for item in current[0].fields])

    session.confirm_submit()
    session.confirm_submit()

    assert presses == [True]


def test_repeated_submit_binds_the_new_preview():
    session, current, presses, _audit = _session()
    session.handle("submit")
    current[0].fields[0].value = "new@example.com"
    session.handle("submit")

    session.confirm_submit()

    assert presses == [True]


def test_approval_digest_changes_with_form_but_does_not_log_values():
    session, current, _presses, audit = _session()
    session.handle("submit")
    first = session.submit_ticket.digest
    current[0].fields[0].value = "new@example.com"
    session.handle("submit")

    assert session.submit_ticket.digest != first
    recorded = json.dumps(audit.records + list(session.approvals.history))
    assert "ada@example.com" not in recorded
    assert "new@example.com" not in recorded


@pytest.mark.parametrize("after", ["replacement-app", ""])
def test_changed_or_unreadable_process_command_does_not_receive_approval(after):
    session, _current, presses, _audit = _session()
    command = ["form-app"]
    session.command_line = lambda _pid: command[0]
    session.handle("submit")
    command[0] = after

    session.confirm_submit()

    assert presses == []


@pytest.mark.parametrize("after,expected", [("100", [True]), ("200", []), ("", []), ("broken proc entry", [])])
def test_process_lifetime_must_still_match_to_receive_approval(monkeypatch, after, expected):
    start = ["100"]
    read_text = Path.read_text

    def read(path, *args, **kwargs):
        if str(path) == "/proc/50/stat":
            if not start[0]:
                raise FileNotFoundError(path)
            # Field 22 is starttime, after the comm in parentheses and fields 3–21.
            return "50 (a form (app)) S " + "0 " * 18 + start[0] + " 0"
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    session, _current, presses, _audit = _session()
    session.handle("submit")
    start[0] = after

    session.confirm_submit()

    assert presses == expected


@pytest.mark.parametrize("attribute,after", [("window", "Another form"), ("window_id", "0x102")])
def test_same_process_same_fields_in_another_window_does_not_receive_approval(attribute, after):
    session, current, presses, _audit = _session()
    current[0].window = "Original form"
    current[0].window_id = "0x101"
    session.handle("submit")
    setattr(current[0], attribute, after)

    session.confirm_submit()

    assert presses == []


def test_accessibility_snapshot_carries_the_real_window_title_and_id(monkeypatch):
    app = SimpleNamespace(name="form-app", get_process_id=lambda: 50, childCount=0)
    bus = SimpleNamespace(Registry=SimpleNamespace(getDesktop=lambda _index: [app]))
    monkeypatch.setitem(sys.modules, "pyatspi", bus)
    desktop = SimpleNamespace(active_window=lambda: SimpleNamespace(id="0x101", title="Application form"),
                              pid=lambda _window: 50)

    snapshot = inspect_active(lambda _pid: "form-app", desktop)

    assert snapshot.title == "form-app"
    assert snapshot.window == "Application form"
    assert snapshot.window_id == "0x101"
