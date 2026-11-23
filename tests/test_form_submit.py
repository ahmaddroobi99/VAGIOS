"""Submitting a web form: "Submitted" only when the form, read again after the press, shows it went (REQ-P7-002).

"approve submit" presses the form's submit button once (voice_os.forms). The form is then read again the way it was
read before the press, a moment apart, for a few seconds at most: the form gone from its window, whose title changed,
is submitted, and what was seen is said; a field the page now marks invalid on the form still shown is not submitted
(FAILED); anything else (the same form still there, the form gone with no new title, the form not readable in its
window, a Stop before it was read again) may or may not have sent it. That is said ("Pressed the submit button, but I
cannot confirm the form was sent."), recorded unverified and classed UNKNOWN (REQ-P7-002.4, 002.7), so a task stops
there, and nothing presses the button a second time (002.5).

The form is tests/test_m5.py's; the page around it is a fake (Page): what reading the form returns before and after
the press. Nothing touches the real desktop.
"""

from __future__ import annotations

import sys
import tempfile
import types
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from unittest import mock

from tests.test_autonomy import Scripted, _plan
from tests.test_controls import _actor as desk_actor
from tests.test_dictation import Desk
from tests.test_m5 import _field, _form
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.contracts import Outcome, classify, result_from_records
from voice_os.forms import FormNote, FormSession, _press, inspect_active
from voice_os.orchestrator import Hooks, Orchestrator
from voice_os.ptt import Actor
from voice_os.taskstore import TaskStore
from tests.grants import with_grant

TITLE = "Voice OS form — Mozilla Firefox"
THANKS = "Thank you — Mozilla Firefox"
WINDOW = "0x3a00007"
# A field that stays from page to page, as a browser's address bar does when it is read with the page.
ADDRESS = "Search with Google or enter address"
UNSURE = "Pressed the submit button, but I cannot confirm the form was sent."
CHECK = "Check the page before submitting again."
STILL_THERE = f"{UNSURE} The form is still there. {CHECK}"
SUBMITTED = "Submitted the form: the form is gone and the page is now Thank you."
NOT_SUBMITTED = "The form was not submitted: the page marks Email as invalid."


class Page:
    """The form of tests/test_m5.py on a page in the Firefox window WINDOW, titled TITLE, with the ADDRESS field read
    along with it when ``address_bar``. Reading the form (``inspect``) returns what the page shows. Once its submit
    button was pressed, the page does ``then`` at the ``look``-th read:

    - None: nothing; it shows the same form;
    - "next page": it goes to another page, titled THANKS, without the form;
    - "same title": the form goes away and the window keeps its title;
    - "button hidden": it hides the submit button, keeps the fields and is retitled while it sends;
    - "invalid": it marks Email invalid and keeps the form;
    - "elsewhere": another program's window comes in front, so the form cannot be read;
    - "other window": another Firefox window, without the form and titled otherwise, comes in front.
    """

    def __init__(self, then: str | None = None, look: int = 1, address_bar: bool = False) -> None:
        self.snapshot, self.presses = _form()
        self.snapshot.window, self.snapshot.window_id = TITLE, WINDOW
        if address_bar:
            self.snapshot.fields.append(_field(ADDRESS, value="https://forms.example/contact"))
        self.then = then
        self.look = look
        # Reads of the form since the press, and the waits before them (they take no time here).
        self.looks = 0
        self.waits: list[float] = []

    def inspect(self):
        if self.presses:
            self.looks += 1
            if self.looks == self.look:
                self._react()
            if self.then == "elsewhere" and self.looks >= self.look:
                raise FormNote("The form is not in focus.")
        return self.snapshot

    def _react(self) -> None:
        if self.then in {"next page", "same title", "other window"}:
            # Only a field that stays from page to page is left.
            self.snapshot.fields = [item for item in self.snapshot.fields if item.label == ADDRESS]
            self.snapshot.buttons = []
            if self.then == "next page":
                self.snapshot.window = THANKS
            elif self.then == "other window":
                self.snapshot.window, self.snapshot.window_id = "Inbox — Mozilla Firefox", "0x3a00099"
        elif self.then == "button hidden":
            self.snapshot.buttons = []
            self.snapshot.window = "Sending… — Mozilla Firefox"
        elif self.then == "invalid":
            self.snapshot.fields[2].invalid = True

    def session(self) -> tuple[FormSession, AuditLog]:
        audit = AuditLog()
        session = FormSession(audit, inspect=self.inspect, command_line=lambda _pid: "firefox", gateway=memory_gateway())
        session.sleep = self.waits.append
        return session, audit

    def actor(self) -> Actor:
        actor = Actor(object(), CancelToken(), inspect=self.inspect, command_line=lambda _pid: "firefox", effects=memory_log())
        actor.forms.sleep = self.waits.append
        return actor


def _submit(page: Page) -> tuple[Actor, str, dict]:
    """"submit the form", then "approve submit": the actor, what it said, and the record of the press."""
    actor = page.actor()
    asked = actor.accept("submit the form")
    assert asked == "Say approve submit to submit the form. I have not submitted it.", asked
    said = actor.accept("approve submit")
    return actor, said, actor.runtime.audit.records[-1]


class SubmitOutcomeTests(unittest.TestCase):
    def test_a_press_after_which_the_form_shows_no_change_is_unconfirmed_and_never_pressed_again(self):
        page = Page()
        actor, said, record = _submit(page)
        # Before this fix: "Submitted the form.", recorded verified with "submit clicked", for the press alone.
        self.assertEqual(said, STILL_THERE)
        self.assertEqual((record["capability"], record["tier"], record["approval"], record["verified"],
                          record["evidence"], record["outcome"]),
                         ("submit_form", 3, "spoken", False, "form still there after submit", said))
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertIs(result_from_records([record], said).outcome, Outcome.UNKNOWN)
        # Read again several times after short waits, a few seconds in all, then given up on.
        self.assertGreater(page.looks, 1)
        self.assertEqual(len(page.waits), page.looks)
        self.assertLessEqual(sum(page.waits), 6.0)
        # The same approval again presses nothing; neither does a plain approve, nor the session asked again.
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(actor.forms.confirm_submit(), "There is nothing to submit.")
        self.assertEqual(page.presses, [True])
        submits = [item for item in actor.runtime.audit.records if item.get("capability") == "submit_form"]
        self.assertEqual([classify(item) for item in submits], [Outcome.WAITING, Outcome.UNKNOWN])
        self.assertFalse(any(item.get("verified") for item in actor.runtime.audit.records))

    def test_a_form_gone_from_its_window_whose_title_changed_is_submitted_and_what_was_seen_is_said(self):
        # The page takes a moment: the third read after the press shows the next page.
        page = Page("next page", look=3)
        actor, said, record = _submit(page)
        self.assertEqual(said, SUBMITTED)
        self.assertEqual((record["capability"], record["tier"], record["verified"], record["evidence"],
                          record["outcome"]),
                         ("submit_form", 3, True, "form gone and window title changed after submit", said))
        self.assertIs(classify(record), Outcome.SUCCEEDED)
        # Read until it showed, then no more.
        self.assertEqual(page.looks, 3)
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(page.presses, [True])

    def test_a_field_that_stays_from_page_to_page_does_not_keep_a_form_that_went_there(self):
        page = Page("next page", address_bar=True)
        _actor, said, record = _submit(page)
        self.assertEqual(said, SUBMITTED)
        self.assertIs(classify(record), Outcome.SUCCEEDED)

    def test_a_hidden_button_with_the_required_fields_still_shown_is_not_called_submitted(self):
        page = Page("button hidden")
        _actor, said, record = _submit(page)
        self.assertEqual(said, STILL_THERE)
        self.assertEqual((record["verified"], record["evidence"]), (False, "form still there after submit"))
        self.assertIs(classify(record), Outcome.UNKNOWN)

    def test_a_field_the_page_marks_invalid_after_the_press_is_not_submitted(self):
        page = Page("invalid")
        actor, said, record = _submit(page)
        self.assertEqual(said, NOT_SUBMITTED)
        self.assertEqual((record["verified"], record["evidence"], record["arguments"]["labels"]),
                         (False, "field marked invalid after submit", "Email"))
        # Seen not to have gone: a failure, not an unknown.
        self.assertIs(classify(record), Outcome.FAILED)
        self.assertEqual(page.looks, 1)
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(page.presses, [True])

    def test_a_field_already_invalid_before_the_press_is_said_but_is_no_evidence_either_way(self):
        # Shown before the press as well, the mark says nothing about what the press did.
        page = Page()
        page.snapshot.fields[2].invalid = True
        _actor, said, record = _submit(page)
        self.assertEqual(said, f"{UNSURE} The form is still there, and the page marks Email as invalid. {CHECK}")
        self.assertEqual((record["verified"], record["evidence"], record["arguments"]["labels"]),
                         (False, "form still there after submit", "Email"))
        self.assertIs(classify(record), Outcome.UNKNOWN)

    def test_the_form_gone_while_the_window_keeps_its_title_is_unconfirmed(self):
        page = Page("same title")
        _actor, said, record = _submit(page)
        self.assertEqual(said, f"{UNSURE} The form is gone, but I did not see the page title change. {CHECK}")
        self.assertEqual((record["verified"], record["evidence"]), (False, "form gone, no new title after submit"))
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertEqual(page.presses, [True])

    def test_a_form_that_cannot_be_read_again_is_unconfirmed(self):
        page = Page("elsewhere")
        _actor, said, record = _submit(page)
        self.assertEqual(said, f"{UNSURE} I could not read the form again. {CHECK}")
        self.assertEqual((record["verified"], record["evidence"]), (False, "form not read after submit"))
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertEqual(page.presses, [True])

    def test_another_window_of_the_same_program_in_front_is_not_the_page_the_form_went_to(self):
        # Its title differs and it shows no form, as the next page would; but it is not the form's window.
        page = Page("other window")
        _actor, said, record = _submit(page)
        self.assertEqual(said, f"{UNSURE} I could not read the form again. {CHECK}")
        self.assertEqual((record["verified"], record["evidence"]), (False, "form not read after submit"))
        self.assertIs(classify(record), Outcome.UNKNOWN)

    def test_stop_while_the_form_is_read_again_ends_the_wait_and_the_press_stays_unconfirmed(self):
        page = Page()
        actor = page.actor()
        actor.accept("submit the form")

        def wait(seconds: float) -> None:
            page.waits.append(seconds)
            if len(page.waits) == 2:
                # The Stop button while the second wait runs: the panel cancels the token in use.
                actor.cancel.cancel()

        actor.forms.sleep = wait
        said = actor.accept("approve submit")
        self.assertEqual(said, f"{UNSURE} You stopped me before I could see what it did. {CHECK}")
        # Read once, after the first wait; nothing after the Stop. The evidence is what that read showed.
        self.assertEqual((len(page.waits), page.looks), (2, 1))
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (False, "form still there after submit"))
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertEqual(page.presses, [True])

    def test_stop_while_the_form_is_read_for_the_press_presses_nothing(self):
        page = Page()
        actor = page.actor()
        actor.accept("submit the form")
        read = page.inspect

        def inspect():
            # The Stop button while the form is read again just before the press: the panel cancels the token.
            actor.cancel.cancel()
            return read()

        actor.forms.inspect = inspect
        self.assertEqual(actor.accept("approve submit"), "Stopped. I have not submitted the form.")
        self.assertEqual(page.presses, [])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"], record["evidence"]),
                         ("submit_form", False, "cancelled"))
        self.assertIs(classify(record), Outcome.CANCELLED)

    def test_an_error_while_the_form_is_read_again_leaves_the_press_recorded_and_unconfirmed(self):
        page = Page()
        actor = page.actor()
        actor.accept("submit the form")
        read = page.inspect

        def inspect():
            if page.presses:
                raise RuntimeError("The accessibility bus went away.")
            return read()

        actor.forms.inspect = inspect
        said = actor.accept("approve submit")
        self.assertEqual(said, f"{UNSURE} I could not read the form again. {CHECK}")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"], record["evidence"]),
                         ("submit_form", False, "form not read after submit"))
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertEqual(page.presses, [True])

    def test_a_press_the_toolkit_did_not_answer_is_looked_at_and_never_called_not_run(self):
        # The press call failed with no answer (_press gives None): it may have reached the page.
        for then, expected, outcome in ((None, STILL_THERE, Outcome.UNKNOWN), ("next page", SUBMITTED, Outcome.SUCCEEDED)):
            with self.subTest(then=then):
                page = Page(then)
                page.snapshot.buttons[0].press = lambda page=page: page.presses.append(True)
                _actor, said, record = _submit(page)
                self.assertEqual(said, expected)
                self.assertIs(classify(record), outcome)
                self.assertEqual(page.presses, [True])

    def test_a_press_the_toolkit_refused_is_not_run_and_nothing_is_read_again(self):
        page = Page()
        page.snapshot.buttons[0].press = lambda: False
        _actor, said, record = _submit(page)
        self.assertEqual(said, "The submit button did not run.")
        self.assertEqual((record["verified"], record["evidence"]), (False, "not clicked"))
        self.assertIs(classify(record), Outcome.FAILED)
        self.assertEqual((page.looks, page.waits), (0, []))


class SubmitStepTests(unittest.TestCase):
    """A form's submit as a step of a task (voice_os.orchestrator).

    Through the actor no task and no autopilot plan reaches it now: "submit the form" as a step is refused before
    anything runs, an actor-only action (the last test; tests/test_task_approvals.py FormStepTests; M8.1, on
    feat/p8-contract). The orchestrator still judges a step that
    waited on an approval by what the approve recorded (Orchestrator.after_approval, which Actor._continue_task hands
    the records), as it judges any step whose record is unconfirmed, an unconfirmed send_message's included
    (voice_os.contracts._UNCONFIRMED): here a task's step waits on the form session's own submit, and the press's
    record decides whether the task goes on."""

    STEPS = ["submit the form", "what windows are open"]

    def _task(self, page: Page) -> tuple[Orchestrator, TaskStore, FormSession, AuditLog, list[str]]:
        session, audit = page.session()
        ran: list[str] = []

        def run(step: str) -> tuple[str, list[dict]]:
            ran.append(step)
            if step != "submit the form":
                return f"Did {step}.", [{"capability": "list_windows", "verified": True, "evidence": "listed"}]
            mark = audit.mark()
            said = session.handle(step) or ""
            return said, audit.since(mark)

        store = TaskStore(None)
        hooks = Hooks(run=run, cancelled=lambda: False, waiting=session.submit_waiting, drafting=lambda: False,
                      asked=lambda: session.submit_ticket)
        return Orchestrator(hooks, store), store, session, audit, ran

    def test_the_task_goes_on_only_after_a_submit_seen_to_go_and_stops_where_it_was_not(self):
        cases = (
            # The form still there: unconfirmed, left "running" (it may have happened), so a resume warns first and
            # the autopilot never repeats it; the next step does not run.
            (None, STILL_THERE, "I did not run: what windows are open.", ("failed", ["running", "pending"])),
            # Refused by the page: failed, and the next step does not run.
            ("invalid", NOT_SUBMITTED, "I did not run: what windows are open.", ("failed", ["failed", "pending"])),
            # Seen to go: the task goes on.
            ("next page", SUBMITTED, "Done, the last 1 of 2 steps. Did what windows are open.",
             ("completed", ["verified", "verified"])),
        )
        for then, said_after, rest_after, left in cases:
            with self.subTest(then=then):
                page = Page(then)
                orchestrator, store, session, audit, ran = self._task(page)
                asked = orchestrator.start("send the form", self.STEPS)
                self.assertEqual(asked, "Say approve submit to submit the form. I have not submitted it. After that, "
                                        "I continue with: what windows are open.")
                self.assertEqual(store.recent(1)[0].status, "awaiting_approval")
                # "approve submit", as the actor hands it on (Actor._approving, then _continue_task).
                orchestrator.approving()
                mark = audit.mark()
                said = session.confirm_submit()
                rest = orchestrator.after_approval(audit.since(mark), said)
                self.assertEqual((said, rest), (said_after, rest_after))
                stored = store.recent(1)[0]
                self.assertEqual((stored.status, stored.step_states), left)
                self.assertEqual(ran, self.STEPS if then == "next page" else self.STEPS[:1])
                # Nothing presses it again: the session asked again has nothing to submit.
                self.assertEqual(session.confirm_submit(), "There is nothing to submit.")
                self.assertEqual(page.presses, [True])

    def test_no_task_or_autopilot_plan_of_the_actor_reaches_the_press(self):
        # Both are refused before anything runs, so the only press is the person's own "submit the form".
        page = Page()
        desk = Desk()
        desk.add("navigator firefox_firefox", TITLE)
        plan = _plan(["submit the form", "tell me what windows are open"], {"part": 1, "do": "submit the form"},
                     {"part": 2, "do": "what windows are open"})
        actor = desk_actor(desk, inspect=page.inspect, tasks=Path(tempfile.mkdtemp()) / "tasks.sqlite3",
                           agent_model=Scripted(plan, plan))
        actor.forms.command_line = lambda _pid: "firefox"
        said = actor._run_steps(self.STEPS, goal="send the form")
        self.assertIn("no registered capability", said)
        self.assertIn("nothing ran", said)
        said = actor.accept("autopilot submit the form and tell me what windows are open")
        self.assertIn("I could not plan that", said)
        self.assertIn("submit the form: not one command Voice OS knows", said)
        self.assertIsNone(actor.approvals.waiting())
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(page.presses, [])


class _Node:
    """One object of a fake accessibility tree: what voice_os.forms reads of it."""

    def __init__(self, role: str, name: str = "", states=(), children=(), pid: int = 0, text: str = "") -> None:
        self.role, self.name, self.states = role, name, set(states)
        self.children, self.pid, self.text = list(children), pid, text
        self.description = ""

    @property
    def childCount(self) -> int:
        return len(self.children)

    def getChildAtIndex(self, index: int):
        return self.children[index]

    def getRole(self) -> str:
        return self.role

    def getState(self):
        return types.SimpleNamespace(contains=self.states.__contains__)

    def get_process_id(self) -> int:
        return self.pid

    def queryText(self):
        return types.SimpleNamespace(getText=lambda start, end: self.text[start:end])


class _Action:
    """AT-SPI's Action interface of a button: its action names, and what doAction answers or raises."""

    def __init__(self, names: tuple[str, ...], answer: object) -> None:
        self.nActions, self.names, self.answer, self.done = len(names), names, answer, []

    def getName(self, index: int) -> str:
        return self.names[index]

    def doAction(self, index: int) -> bool:
        self.done.append(index)
        if isinstance(self.answer, Exception):
            raise self.answer
        return bool(self.answer)


class AccessibleReadTests(unittest.TestCase):
    def test_the_window_and_the_fields_the_page_marks_invalid_are_read(self):
        # What the press is judged by: the window the form is in, and AT-SPI's invalid-entry state.
        atspi = types.SimpleNamespace(
            ROLE_PUSH_BUTTON="push button", ROLE_TEXT="text", ROLE_ENTRY="entry", ROLE_PASSWORD_TEXT="password text",
            ROLE_FRAME="frame", ROLE_DIALOG="dialog", ROLE_WINDOW="window", STATE_SHOWING="showing",
            STATE_ACTIVE="active", STATE_EDITABLE="editable", STATE_REQUIRED="required",
            STATE_INVALID_ENTRY="invalid entry",
        )
        shown = {"showing", "editable", "required"}
        page = _Node("document web", "Voice OS form", {"showing"}, [
            _Node("entry", "First name", shown, text="Ada"),
            _Node("entry", "Email", shown | {"invalid entry"}, text="ada@"),
            _Node("push button", "Submit", {"showing"}),
        ])
        # Changed 2026-11-08: the page is in its Firefox window, as a real one is; a form is read only inside the
        # window in front (voice_os.forms._front_window).
        window = _Node("frame", TITLE, {"showing", "active"}, [page])
        atspi.Registry = types.SimpleNamespace(getDesktop=lambda _index: [_Node("application", "Firefox", (), [window],
                                                                                pid=50)])
        desktop = types.SimpleNamespace(active_window=lambda: types.SimpleNamespace(id=7, title=TITLE),
                                        pid=lambda _wid: 50)
        with mock.patch.dict(sys.modules, {"pyatspi": atspi}):
            snapshot = inspect_active(lambda _pid: "firefox", desktop)
        self.assertEqual((snapshot.pid, snapshot.window_id, snapshot.window), (50, "7", TITLE))
        self.assertEqual({item.label: item.invalid for item in snapshot.fields}, {"First name": False, "Email": True})
        self.assertEqual([button.label for button in snapshot.buttons], ["Submit"])

    @with_grant("pointer")
    def test_a_press_that_fails_with_no_answer_may_have_been_pressed(self):
        cases = (
            ((("press",), True), True, [0]),
            ((("focus", "click"), True), True, [1]),
            ((("press",), False), False, [0]),
            # The call over D-Bus timed out or failed: the page may have had it.
            ((("press",), RuntimeError("Timeout was reached")), None, [0]),
            # Nothing to press.
            (((), True), False, []),
        )
        for (names, answer), pressed, done in cases:
            with self.subTest(names=names, answer=answer):
                action = _Action(names, answer)
                node = types.SimpleNamespace(queryAction=lambda action=action: action)
                self.assertIs(_press(node)(), pressed)
                self.assertEqual(action.done, done)

        def no_action():
            raise NotImplementedError("no Action interface")

        self.assertIs(_press(types.SimpleNamespace(queryAction=no_action))(), False)


if __name__ == "__main__":
    unittest.main()
