"""Headless accessibility safety tests; not real GNOME/XFCE acceptance."""

import sys
import types
import unittest
from unittest.mock import patch

from voice_os.a11y import A11y, _focus
from tests.grants import with_grant


class States:
    def __init__(self, *values):
        self.values = set(values)

    def contains(self, name):
        return name in self.values


class Node:
    def __init__(self, role="frame", name="", states=(), children=(), result=True, actions=()):
        self.role, self.name, self.states = role, name, States(*states)
        self.children = list(children)
        self.result = result
        self.actions = list(actions)
        self.focus_calls = 0
        self.action_calls = []

    @property
    def childCount(self):
        return len(self.children)

    def getChildAtIndex(self, index):
        return self.children[index]

    def getRole(self):
        return self.role

    def getState(self):
        return self.states

    def queryComponent(self):
        return self

    def grabFocus(self):
        self.focus_calls += 1
        return self.result

    def queryAction(self):
        return self

    @property
    def nActions(self):
        return len(self.actions)

    def getName(self, index):
        return self.actions[index]

    def doAction(self, index):
        self.action_calls.append(index)
        return self.result


def fixture(*frames):
    root = Node(children=[Node(children=list(frames))])
    fake = types.SimpleNamespace(
        ROLE_ENTRY="entry", ROLE_PASSWORD_TEXT="password", ROLE_PAGE_TAB="tab",
        STATE_SHOWING="showing", STATE_EDITABLE="editable", STATE_ACTIVE="active",
        Registry=types.SimpleNamespace(getDesktop=lambda _n: root.children),
    )
    return fake


class FocusTests(unittest.TestCase):
    @with_grant("pointer")
    def test_password_fields_do_not_count_or_focus(self):
        password = Node("password", "Password", ("showing", "editable"))
        user = Node("entry", "User", ("showing", "editable"))
        frame = Node(states=("active",), children=(password, user))
        with patch.dict(sys.modules, {"pyatspi": fixture(frame)}):
            a = A11y()
            self.assertEqual(a.editable_count(), 1)
            self.assertTrue(a.focus_field(0))
            self.assertEqual(password.focus_calls, 0)
            self.assertEqual(user.focus_calls, 1)

    def test_hidden_fields_are_not_selected(self):
        hidden = Node("entry", "Hidden", ("editable",))
        shown = Node("entry", "Shown", ("showing", "editable"))
        with patch.dict(sys.modules, {"pyatspi": fixture(Node(states=("active",), children=(hidden, shown)))}):
            self.assertEqual(A11y().editable_count(), 1)
            self.assertFalse(A11y().focus_field(1))
            self.assertEqual(hidden.focus_calls, 0)

    def test_duplicate_sheet_names_refused_without_side_effect(self):
        first = Node("tab", "Budget", ("showing",))
        second = Node("tab", "budget", ("showing",))
        with patch.dict(sys.modules, {"pyatspi": fixture(Node(states=("active",), children=(first, second)))}):
            self.assertFalse(A11y().focus_sheet("budget"))
            self.assertEqual(first.focus_calls + second.focus_calls, 0)

    @with_grant("pointer")
    def test_unique_sheet_name_can_focus(self):
        item = Node("tab", "Sheet 1", ("showing",))
        with patch.dict(sys.modules, {"pyatspi": fixture(Node(states=("active",), children=(item,)))}):
            self.assertTrue(A11y().focus_sheet("  sheet 1  "))

    def test_multiple_active_frames_refused(self):
        edit = Node("entry", "Summary", ("editable", "showing"))
        one = Node(states=("active",), children=(edit,))
        two = Node(states=("active",))
        with patch.dict(sys.modules, {"pyatspi": fixture(one, two)}):
            self.assertFalse(A11y().focus_field(0))
            self.assertEqual(edit.focus_calls, 0)

    def test_stale_frame_aborts_before_acting(self):
        edit = Node("entry", "Summary", ("editable", "showing"))
        one = Node(states=("active",), children=(edit,))
        two = Node(states=("active",))
        with patch.dict(sys.modules, {"pyatspi": fixture(one)}):
            a = A11y()
            with patch.object(a, "_active_frame", side_effect=(one, two)):
                self.assertFalse(a.focus_field(0))
        self.assertEqual(edit.focus_calls, 0)

    @with_grant("pointer")
    def test_focus_false_not_counted_as_success(self):
        edit = Node(result=False)
        self.assertFalse(_focus(edit))
        self.assertEqual(edit.focus_calls, 1)

    def test_fallback_never_uses_unnamed_action(self):
        node = Node(result=True, actions=("delete",))
        node.queryComponent = lambda: (_ for _ in ()).throw(RuntimeError("no component"))
        self.assertFalse(_focus(node))
        self.assertEqual(node.action_calls, [])

    @with_grant("pointer")
    def test_fallback_named_action_must_report_success(self):
        node = Node(result=False, actions=("activate",))
        node.queryComponent = lambda: (_ for _ in ()).throw(RuntimeError("no component"))
        self.assertFalse(_focus(node))
        self.assertEqual(node.action_calls, [0])

    def test_missing_pyatspi_fails_closed(self):
        with patch.dict(sys.modules, {"pyatspi": None}):
            self.assertFalse(A11y().focus_field(0))
            self.assertFalse(A11y().focus_sheet("Budget"))
            self.assertEqual(A11y().editable_count(), 0)


if __name__ == "__main__":
    unittest.main()
