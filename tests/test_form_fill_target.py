"""A fill approval belongs to the form that was previewed, even inside one process (the twin of test_form_target).

The fill (tier 2) is bound to the same form identity as the submit (tier 3): the window title and id, a digest of
the fields' labels, kinds, required marks and values, the process lifetime and its command line. Every field of these
fake forms records what is written into it, so an empty ``writes`` means neither the previewed form nor its
replacement received anything.
"""

from __future__ import annotations

import json
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from dataclasses import replace
from pathlib import Path

import pytest

from tests.test_form_target import FORM, OTHER, _tabs, _window, bus_session
from voice_os.audit import AuditLog
from voice_os.forms import Button, Field, FormSession, Snapshot

FILL = "fill the form my first name is ada"


def _field(writes, label, kind="text", required=False, value="", form="previewed"):
    item = Field(label, kind, required, value)
    item.set_text = lambda text, item=item: writes.append((form, item.label, text)) or True
    return item


def _session():
    writes = []
    fields = [_field(writes, "First name", required=True), _field(writes, "Email", required=True),
              _field(writes, "Summary", value="the earlier note")]
    current = [Snapshot("Application", 50, fields, [Button("Submit", lambda: True)], window="Original form",
                        window_id="0x101")]
    audit = AuditLog()
    session = FormSession(audit, inspect=lambda: current[0], command_line=lambda _pid: "form-app", gateway=memory_gateway())
    return session, current, writes, audit


def _replacement(writes, **changed):
    """The fields of another form: the same labels unless ``changed`` says otherwise; writes are marked "other"."""
    base = {"First name": ("text", True, ""), "Email": ("text", True, ""), "Summary": ("text", False, "the earlier note")}
    base.update(changed)
    return [_field(writes, label, kind, required, value, form="other")
            for label, (kind, required, value) in base.items() if kind]


def test_fill_approval_cannot_be_spent_on_another_window_of_the_same_process():
    session, current, writes, _audit = _session()
    assert "Say approve to fill." in session.handle(FILL)
    current[0] = replace(current[0], fields=_replacement(writes), window="Another form", window_id="0x102")

    said = session.approve_fill()

    assert writes == []
    assert "changed" in said.lower()


@pytest.mark.parametrize("changed", [
    {"title": "Different application"},
    {"window": "Another form"},
    {"window_id": "0x102"},
    {"unlabeled": 1},
    {"fields": "label"},
    {"fields": "added"},
    {"fields": "kind"},
    {"fields": "required"},
    {"fields": "value"},
    {"fields": "removed"},
])
def test_replaced_form_in_same_process_does_not_receive_fill_approval(changed):
    session, current, writes, audit = _session()
    session.handle(FILL)
    shapes = {
        "label": {"Email": ("", False, ""), "Recipient": ("text", True, "")},
        "added": {"Note": ("text", False, "")},
        "kind": {"Email": ("password", True, "")},
        "required": {"First name": ("text", False, "")},
        "value": {"Email": ("text", True, "mallory@example.com")},
        "removed": {"Summary": ("", False, "")},
    }
    if "fields" in changed:
        changed = {"fields": _replacement(writes, **shapes[changed["fields"]])}
    current[0] = replace(current[0], **changed)

    said = session.approve_fill()

    assert writes == []
    assert "changed" in said.lower()
    assert audit.records[-1]["verified"] is False
    assert audit.records[-1]["approval"] == "rejected"
    assert session.approve_fill() == "There is nothing to approve."


def test_mutating_existing_snapshot_does_not_mutate_approved_fill_target():
    session, current, writes, _audit = _session()
    session.handle(FILL)
    # The person (or the page) types into another field while the approval waits.
    current[0].fields[1].value = "mallory@example.com"

    session.approve_fill()

    assert writes == []


def test_unchanged_reinspected_form_can_be_filled_once():
    session, current, writes, _audit = _session()
    session.handle(FILL)
    current[0] = replace(current[0], fields=[replace(item) for item in current[0].fields])

    assert session.approve_fill() == "Filled First name. I did not submit."
    assert session.approve_fill() == "There is nothing to approve."

    assert writes == [("previewed", "First name", "Ada")]


def test_a_change_before_approve_does_not_move_the_fill_to_another_form():
    session, current, writes, _audit = _session()
    session.handle(FILL)
    current[0] = replace(current[0], fields=_replacement(writes), window="Another form", window_id="0x102")

    said = session.handle("change email to bob at example dot com")

    assert "changed" in said.lower()
    assert not session.fill_waiting()
    assert session.approve_fill() == "There is nothing to approve."
    assert writes == []


def test_a_change_before_approve_on_the_same_form_still_asks_again():
    session, _current, writes, _audit = _session()
    session.handle(FILL)

    said = session.handle("change email to bob at example dot com")

    assert "Email bob@example.com." in said
    assert "Say approve to fill." in said
    assert session.approve_fill() == "Filled First name and Email. I did not submit."
    assert writes == [("previewed", "First name", "Ada"), ("previewed", "Email", "bob@example.com")]


def test_fill_approval_digest_changes_with_form_but_does_not_log_values():
    session, current, _writes, audit = _session()
    session.handle(FILL)
    first = session.fill_ticket.digest
    current[0].fields[2].value = "a later note"
    session.handle(FILL)

    assert session.fill_ticket.digest != first
    recorded = json.dumps(audit.records + list(session.approvals.history))
    for value in ("the earlier note", "a later note", "Ada"):
        assert value not in recorded


@pytest.mark.parametrize("after", ["replacement-app", ""])
def test_changed_or_unreadable_process_command_does_not_receive_fill_approval(after):
    session, _current, writes, _audit = _session()
    command = ["form-app"]
    session.command_line = lambda _pid: command[0]
    session.handle(FILL)
    command[0] = after

    session.approve_fill()

    assert writes == []


@pytest.mark.parametrize("after,filled", [("100", True), ("200", False), ("", False), ("broken proc entry", False)])
def test_process_lifetime_must_still_match_to_receive_fill_approval(monkeypatch, after, filled):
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
    session, _current, writes, _audit = _session()
    session.handle(FILL)
    start[0] = after

    session.approve_fill()

    assert writes == ([("previewed", "First name", "Ada")] if filled else [])


def test_approve_fill_writes_into_the_window_in_front_not_into_another_window_of_the_process(monkeypatch):
    events = []
    # The other window is Firefox's last, so a walk of the whole program meets its First name first.
    session = bus_session(monkeypatch, _window(events, FORM, active=True), _window(events, OTHER))

    assert "Say approve to fill." in session.handle(FILL)
    session.approve_fill()

    # Before this fix: [("Checkout — Mozilla Firefox", "First name", "Ada")], written into the other window.
    assert events == [(FORM, "First name", "Ada")]


@pytest.mark.parametrize("behind_says_showing", [True, False])
def test_approve_fill_writes_into_the_tab_in_front_not_into_a_tab_behind(monkeypatch, behind_says_showing):
    events = []
    session = bus_session(monkeypatch, _tabs(events, behind_says_showing=behind_says_showing))

    session.handle(FILL)
    session.approve_fill()

    # Before this fix, when the tab behind's fields say they show: [("tab behind", "First name", "Ada")].
    assert events == [("tab in front", "First name", "Ada")]
