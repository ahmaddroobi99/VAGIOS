"""Headless review cases for Claude's in-progress accessibility reader."""

from types import SimpleNamespace
from unittest.mock import patch

from voice_os.a11y import controls_in


class Node:
    def __init__(self, role, name, children=(), states=("showing", "sensitive")):
        self.role, self.name, self.children, self.states = role, name, children, states
        self.childCount = len(children)

    def getRoleName(self):
        return self.role

    def getState(self):
        return SimpleNamespace(contains=lambda value: value in self.states)

    def getChildAtIndex(self, index):
        return self.children[index]

    def get_process_id(self):
        return 4242

    def queryComponent(self):
        return SimpleNamespace(getExtents=lambda _: SimpleNamespace(x=10, y=20, width=80, height=30))


def read(tops, title):
    desktop = Node("desktop", "", [Node("application", "Editor", tops)])
    api = SimpleNamespace(
        Registry=SimpleNamespace(getDesktop=lambda _: desktop),
        STATE_SHOWING="showing", STATE_SENSITIVE="sensitive", STATE_ACTIVE="active", DESKTOP_COORDS=0,
    )
    with patch("voice_os.a11y._pyatspi", return_value=api):
        return controls_in(4242, title)


def test_missing_target_frame_never_exposes_an_unrelated_popup():
    popup = Node("window", "", [Node("push button", "Save")])
    assert read([Node("frame", "Different document"), popup], "Missing document") == []


def test_duplicate_window_titles_are_not_treated_as_one_target():
    first = Node("frame", "Untitled", [Node("push button", "Save")])
    second = Node("frame", "Untitled", [Node("push button", "Delete")])
    assert read([first, second], "Untitled") == []


def test_hidden_duplicate_title_does_not_hide_a_unique_visible_frame():
    first = Node("frame", "Untitled", [Node("push button", "Save")])
    hidden = Node("frame", "Untitled", [Node("push button", "Delete")], states=())
    assert [control.name for control in read([first, hidden], "Untitled")] == ["Save"]


def test_matching_frame_does_not_claim_an_unrelated_top_level_popup():
    chosen = Node("frame", "Notes", [Node("push button", "Save")])
    popup = Node("window", "", [Node("push button", "Publish")])
    assert [control.name for control in read([chosen, popup], "Notes")] == ["Save"]


def test_unique_frame_exposes_only_its_showing_sensitive_controls():
    chosen = Node("frame", "Notes", [
        Node("push button", "Save"),
        Node("push button", "Hidden", states=("sensitive",)),
        Node("push button", "Disabled", states=("showing",)),
        Node("label", "Delete"),
    ])
    other = Node("frame", "Other", [Node("push button", "Publish")])
    assert [control.name for control in read([chosen, other], "Notes")] == ["Save"]
