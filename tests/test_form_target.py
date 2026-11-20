"""A submit approval belongs to the form that was previewed, even inside one process, and the press reaches only
the window in front (the tests on a fake accessibility bus, at the end)."""

from __future__ import annotations

import json
import sys
from tests.gateways import memory_gateway, memory_log  # noqa: F401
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
    session = FormSession(audit, inspect=lambda: current[0], command_line=lambda _pid: "form-app", gateway=memory_gateway())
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


# The window in front, and another window of the same Firefox (pid 50), as the window manager titles them.
FORM = "Contact us — Mozilla Firefox"
OTHER = "Checkout — Mozilla Firefox"


class _Node:
    """One object of a fake accessibility bus: what voice_os.forms reads of it. A field records what is written into
    it and a button its presses, as (window, label, what) in ``events``, so where each went shows."""

    def __init__(self, role, name="", states=("showing",), children=(), *, pid=0, events=None, window=""):
        self.role, self.name, self.states, self.children = role, name, set(states), list(children)
        self.pid, self.events, self.window, self.text, self.description = pid, events, window, "", ""

    @property
    def childCount(self):
        return len(self.children)

    def getChildAtIndex(self, index):
        return self.children[index]

    def getRole(self):
        return self.role

    def getState(self):
        return SimpleNamespace(contains=self.states.__contains__)

    def get_process_id(self):
        return self.pid

    def queryText(self):
        return SimpleNamespace(getText=lambda start, end: self.text[start:end])

    def queryEditableText(self):
        def write(text):
            self.events.append((self.window, self.name, text))
            self.text = text
            return True

        return SimpleNamespace(setTextContents=write)

    def queryAction(self):
        def press(_index):
            self.events.append((self.window, self.name, "pressed"))
            return True

        return SimpleNamespace(nActions=1, getName=lambda _index: "press", doAction=press)


def _bus(*apps):
    """pyatspi as voice_os.forms uses it: its roles and states, and a desktop of ``apps``."""
    return SimpleNamespace(
        ROLE_FRAME="frame", ROLE_DIALOG="dialog", ROLE_WINDOW="window", ROLE_PUSH_BUTTON="push button",
        ROLE_DOCUMENT_WEB="document web",
        ROLE_TEXT="text", ROLE_ENTRY="entry", ROLE_PASSWORD_TEXT="password text", STATE_SHOWING="showing",
        STATE_ACTIVE="active", STATE_EDITABLE="editable", STATE_REQUIRED="required",
        STATE_INVALID_ENTRY="invalid entry", Registry=SimpleNamespace(getDesktop=lambda _index: list(apps)),
    )


def _window(events, title, *, active=False, buttons=("Submit",)):
    """A showing Firefox window titled ``title`` whose page holds a form: First name and Email, both required, and
    ``buttons``. ``active`` is AT-SPI's mark of the window that has the focus."""
    shown = {"showing", "editable", "required"}
    page = _Node("document web", title, children=[
        _Node("entry", "First name", shown, events=events, window=title),
        _Node("entry", "Email", shown, events=events, window=title),
        *(_Node("push button", label, events=events, window=title) for label in buttons),
    ])
    return _Node("frame", title, {"showing", "active"} if active else {"showing"}, [page])


def bus_session(monkeypatch, *windows, front=FORM):
    """A FormSession that reads the fake bus: Firefox with ``windows`` in that order, and the window manager's active
    window, one of Firefox's, titled ``front``."""
    firefox = _Node("application", "Firefox", (), windows, pid=50)
    monkeypatch.setitem(sys.modules, "pyatspi", _bus(firefox))
    desktop = SimpleNamespace(active_window=lambda: SimpleNamespace(id="0x3a00007", title=front), pid=lambda _wid: 50)
    session = FormSession(AuditLog(), command_line=lambda _pid: "firefox", desktop=desktop, gateway=memory_gateway())
    session.sleep = lambda _seconds: None
    return session


def test_accessibility_snapshot_carries_the_real_window_title_and_id(monkeypatch):
    # Changed 2026-11-08: the program has its window, as a real one does; a form is read only inside it.
    app = _Node("application", "form-app", (), [_Node("frame", "Application form", {"showing", "active"})], pid=50)
    monkeypatch.setitem(sys.modules, "pyatspi", _bus(app))
    desktop = SimpleNamespace(active_window=lambda: SimpleNamespace(id="0x101", title="Application form"),
                              pid=lambda _window: 50)

    snapshot = inspect_active(lambda _pid: "form-app", desktop)

    assert snapshot.title == "form-app"
    assert snapshot.window == "Application form"
    assert snapshot.window_id == "0x101"


def test_approve_submit_presses_the_button_of_the_window_in_front_not_one_of_another_window(monkeypatch):
    events = []
    # The other window is Firefox's last, so a walk of the whole program meets its form first.
    session = bus_session(monkeypatch, _window(events, FORM, active=True), _window(events, OTHER))

    session.handle("submit")
    session.confirm_submit()

    # Before this fix: [("Checkout — Mozilla Firefox", "Submit", "pressed")], the other window's button.
    assert events == [(FORM, "Submit", "pressed")]


@pytest.mark.parametrize("active", [True, False])
def test_a_window_titled_as_the_one_in_front_is_told_apart_by_the_focus_or_left_alone(monkeypatch, active):
    events = []
    # A page in another window can take the title of the form's page, and name its button as it likes; AT-SPI marks
    # which of the two windows has the focus.
    copy = _window(events, FORM, buttons=("Purchase",))
    session = bus_session(monkeypatch, _window(events, FORM, active=active), copy)

    said = session.handle("submit")
    session.confirm_submit()

    if active:
        # Before this fix: [("Contact us — Mozilla Firefox", "Purchase", "pressed")], the copy's button.
        assert events == [(FORM, "Submit", "pressed")]
    else:
        assert said == ("Several Firefox windows have the same title, so I cannot tell which form is meant. "
                        "I have not touched it. Close the others and ask again.")
        assert events == []


class _Unreadable(_Node):
    """A window of the program the bus cannot read: it could be the one in front, or one titled as it."""

    def getRole(self):
        raise RuntimeError("The accessible object went away.")


@pytest.mark.parametrize("windows", [
    # No window of Firefox is titled as the one in front (its page renamed itself between the two reads).
    lambda events: [_window(events, OTHER, active=True)],
    # The one titled so is not the one AT-SPI marks as having the focus.
    lambda events: [_window(events, FORM), _window(events, OTHER, active=True)],
    # Another window of Firefox cannot be read.
    lambda events: [_window(events, FORM, active=True), _Unreadable("frame", FORM)],
], ids=["none titled so", "another has the focus", "one unreadable"])
def test_when_the_window_in_front_cannot_be_told_its_form_is_left_alone(monkeypatch, windows):
    events = []
    session = bus_session(monkeypatch, *windows(events))

    said = session.handle("submit")

    assert said == "I cannot tell which Firefox window is in front, so I have not touched its form."
    assert session.confirm_submit() == "There is nothing to submit."
    assert session.handle("review the form") == said
    assert events == []


SEVERAL = ("The form has 2 submit buttons, {}, so I will not choose one. Press the one you mean yourself. "
           "I have not submitted it.")


def test_a_form_with_more_than_one_submit_button_is_not_armed_and_nothing_is_pressed():
    session, current, presses, _audit = _session()
    # A page names its controls as it likes; this one comes first.
    current[0].buttons.insert(0, Button("Purchase", lambda: presses.append("Purchase") or True))

    said = session.handle("submit")
    session.confirm_submit()

    # Before this fix: ['Purchase'], the first of the two in the order they were read.
    assert presses == []
    assert said == SEVERAL.format("Purchase and Submit")
    assert session.approvals.waiting() is None


def test_of_two_submit_buttons_in_the_window_in_front_neither_is_pressed(monkeypatch):
    events = []
    session = bus_session(monkeypatch, _window(events, FORM, active=True, buttons=("Submit", "Send")))

    said = session.handle("submit")
    session.confirm_submit()

    # Before this fix: [("Contact us — Mozilla Firefox", "Send", "pressed")], the one the walk met first.
    assert events == []
    assert said == SEVERAL.format("Send and Submit")


def test_a_second_submit_button_shown_after_the_ask_cannot_spend_the_approval():
    session, current, presses, _audit = _session()
    session.handle("submit")
    # Before approve submit, the page shows another control labelled Submit, ahead of the first.
    current[0].buttons.insert(0, Button("Submit", lambda: presses.append("the new one") or True))

    said = session.confirm_submit()

    # Before this fix: ['the new one'].
    assert presses == []
    assert said == "The form changed. Ask to submit again so I can check the new form. I have not submitted it."


def _tabs(events, *, behind_says_showing):
    """Firefox's window in front, FORM, with two tabs: the one in front, and one behind it (last, so a walk meets its
    form first) whose page is not showing. ``behind_says_showing``: its fields and buttons still say they show."""
    def page(name, showing):
        inside = {"editable", "required", "showing"} if showing or behind_says_showing else {"editable", "required"}
        button = ("showing",) if showing or behind_says_showing else ()
        return _Node("document web", name, ("showing",) if showing else (), [
            _Node("entry", "First name", inside, events=events, window=name),
            _Node("entry", "Email", inside, events=events, window=name),
            _Node("push button", "Submit", button, events=events, window=name),
        ])

    return _Node("frame", FORM, {"showing", "active"}, [page("tab in front", True), page("tab behind", False)])


@pytest.mark.parametrize("behind_says_showing", [True, False])
def test_approve_submit_presses_the_button_of_the_tab_in_front_not_one_of_a_tab_behind(monkeypatch,
                                                                                         behind_says_showing):
    events = []
    session = bus_session(monkeypatch, _tabs(events, behind_says_showing=behind_says_showing))

    session.handle("submit")
    session.confirm_submit()

    # Before this fix, when the tab behind's controls say they show: [("tab behind", "Submit", "pressed")].
    assert events == [("tab in front", "Submit", "pressed")]
