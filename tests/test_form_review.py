"""Reviewing a form, keeping what is already right, and checking it before submit (SPEC M5; batch
form-review-and-checks, 2026-11-22).

The forms are tests/test_m5.py's (imported, never edited) or a fake accessibility tree (_Node, below) read by
voice_os.forms.inspect_active with a fake pyatspi module. Everything goes through the actor (voice_os.ptt.Actor) with
the in-memory gateway and effect log the form tests use; nothing touches the real desktop, the network or state/.
"""

from __future__ import annotations

import datetime
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tests.gateways import memory_log
from tests.test_m5 import _actor, _field, _form, _goes_to
from voice_os.cancel import CancelToken
from voice_os.forms import Button, Snapshot, inspect_active
from voice_os.parse import _in_model, command_phrases, is_command_phrase
from voice_os.ptt import Actor

TITLE = "Voice OS form — Mozilla Firefox"
ARMED = "Say approve submit to submit the form. I have not submitted it."
# Firefox's address bar, read with the page (tests/test_form_submit.py reads it so too).
ADDRESS = "Search with Google or enter address"

ATSPI = types.SimpleNamespace(
    ROLE_PUSH_BUTTON="push button", ROLE_TEXT="text", ROLE_ENTRY="entry", ROLE_PASSWORD_TEXT="password text",
    ROLE_FRAME="frame", ROLE_DIALOG="dialog", ROLE_WINDOW="window", STATE_SHOWING="showing",
    STATE_ACTIVE="active", STATE_EDITABLE="editable", STATE_REQUIRED="required",
    STATE_INVALID_ENTRY="invalid entry",
)
FIELD = frozenset({"showing", "editable"})


class _Node:
    """One object of a fake accessibility tree: what voice_os.forms reads of it, and every text written to it."""

    def __init__(self, role: str, name: str = "", states=(), children=(), pid: int = 0, text: str = "",
                 description: str = "") -> None:
        self.role, self.name, self.states = role, name, set(states)
        self.children, self.pid, self.text = list(children), pid, text
        self.description = description
        self.writes: list[str] = []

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

    def queryEditableText(self):
        def set_contents(text: str) -> bool:
            self.writes.append(text)
            self.text = text
            return True

        return types.SimpleNamespace(setTextContents=set_contents)


def _tree(*nodes: _Node):
    """A Firefox window titled TITLE, in front, holding ``nodes`` on its page; and the desktop that shows it."""
    page = _Node("document web", "Voice OS form", {"showing"}, list(nodes))
    window = _Node("frame", TITLE, {"showing", "active"}, [page])
    registry = types.SimpleNamespace(getDesktop=lambda _index: [_Node("application", "Firefox", (), [window], pid=50)])
    atspi = types.SimpleNamespace(**vars(ATSPI), Registry=registry)
    desktop = types.SimpleNamespace(active_window=lambda: types.SimpleNamespace(id=7, title=TITLE),
                                    pid=lambda _wid: 50)
    return atspi, desktop


def _read(atspi, desktop):
    with mock.patch.dict(sys.modules, {"pyatspi": atspi}):
        return inspect_active(lambda _pid: "firefox", desktop)


def _tree_actor(atspi, desktop) -> Actor:
    """The actor reading the form from the fake tree each time, as inspect_active reads the real one."""
    return Actor(object(), CancelToken(), inspect=lambda: _read(atspi, desktop), command_line=lambda _pid: "firefox",
                 effects=memory_log())


def _checked_form(**values: str) -> tuple[Snapshot, list[bool]]:
    """A form with a phone, a date and a number field besides a name, each holding ``values`` (by label)."""
    labels = ("First name", "Phone", "Date of birth", "Number of dependents")
    fields = [_field(label, value=values.get(label, "")) for label in labels]
    presses: list[bool] = []
    snapshot = Snapshot("Voice OS form", 50, fields, [Button("Submit", lambda: presses.append(True) or True)])
    snapshot.window = TITLE
    return snapshot, presses


class ReviewTests(unittest.TestCase):
    def test_review_all_fields_lists_values_required_blanks_and_the_password_line(self):
        snapshot, presses = _form()
        snapshot.fields[0].value = "Ada"
        snapshot.fields[3].value = "Builds compilers"
        snapshot.unlabeled = 2
        actor = _actor(snapshot)
        said = actor.accept("review all fields")
        self.assertEqual(said, "First name is Ada. Last name is empty, required. Email is empty, required. "
                               "Summary is Builds compilers. Password stays blank. 2 fields have no label. "
                               "I will not fill them.")
        # Read only: nothing written, nothing pressed, nothing waiting, and no value in the record.
        self.assertEqual([item.writes for item in snapshot.fields], [[], [], [], [], []])
        self.assertEqual(presses, [])
        self.assertIsNone(actor.approvals.waiting())
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["approval"]),
                         ("inspect_form", 0, "not_required"))
        self.assertNotIn("Builds compilers", json.dumps(record))
        # "review the form" is the same listing.
        self.assertEqual(actor.accept("review the form"), said)

    def test_review_all_fields_is_in_the_command_grammar(self):
        phrases = command_phrases()
        self.assertIn("review all fields", phrases)
        self.assertIn("review all fields", _in_model(phrases))
        self.assertTrue(is_command_phrase("review all fields"))
        self.assertTrue(is_command_phrase("layla review all fields"))
        # The record of the forms submitted (SubmitRecordTests) is asked so too.
        self.assertTrue(is_command_phrase("show my applications"))

    def test_review_reads_a_real_tree_in_the_pages_order(self):
        atspi, desktop = _tree(
            _Node("entry", "First name", FIELD | {"required"}, text="Ada"),
            _Node("entry", "Last name", FIELD | {"required"}),
            _Node("entry", "", FIELD),
            _Node("entry", "City", FIELD, text="Paris"),
            _Node("push button", "Submit", {"showing"}),
        )
        said = _tree_actor(atspi, desktop).accept("review all fields")
        self.assertEqual(said, "First name is Ada. Last name is empty, required. City is Paris. One field has no "
                               "label. I will not fill it.")


class PreserveTests(unittest.TestCase):
    def test_a_prefilled_field_not_mentioned_stays_and_is_not_written_after_approve(self):
        snapshot, presses = _form()
        snapshot.fields[3].value = "Builds compilers"
        actor = _actor(snapshot)
        said = actor.accept("fill the form my first name is ada")
        self.assertIn("First name Ada.", said)
        self.assertIn("Summary stays Builds compilers.", said)
        self.assertEqual(actor.accept("approve"), "Filled First name. I did not submit.")
        self.assertEqual(snapshot.fields[0].writes, ["Ada"])
        self.assertEqual(snapshot.fields[3].writes, [])
        self.assertEqual(snapshot.fields[3].value, "Builds compilers")
        self.assertEqual(presses, [])

    def test_a_field_already_equal_is_not_written(self):
        snapshot, presses = _form()
        snapshot.fields[0].value = "Ada"
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder) / "profile.json"
            profile.write_text(json.dumps({"first_name": "ada", "last_name": "lovelace"}), encoding="utf-8")
            actor = _actor(snapshot, profile=profile)
            said = actor.accept("fill the form from my profile")
            self.assertIn("First name Ada.", said)
            self.assertIn("Last name Lovelace.", said)
            actor.accept("approve")
        # Already holding the profile's value: left as it is, never typed again.
        self.assertEqual(snapshot.fields[0].writes, [])
        self.assertEqual(snapshot.fields[0].value, "Ada")
        self.assertEqual(snapshot.fields[1].writes, ["Lovelace"])
        self.assertEqual(presses, [])


class UnnamedTests(unittest.TestCase):
    def test_an_unnamed_entry_is_not_previewed_or_written(self):
        first = _Node("entry", "First name", FIELD | {"required"})
        last = _Node("entry", "Last name", FIELD)
        unnamed = _Node("entry", "", FIELD)
        submit = _Node("push button", "Submit", {"showing"})
        atspi, desktop = _tree(first, last, unnamed, submit)
        snapshot = _read(atspi, desktop)
        self.assertEqual([item.label for item in snapshot.fields], ["First name", "Last name"])
        self.assertEqual(snapshot.unlabeled, 1)
        actor = _tree_actor(atspi, desktop)
        said = actor.accept("fill the form my first name is ada my last name is lovelace")
        self.assertEqual(said, "First name Ada. Last name Lovelace. One field has no label. I will not fill it. "
                               "Say approve to fill. I will not submit.")
        self.assertEqual(actor.accept("approve"), "Filled First name and Last name. I did not submit.")
        self.assertEqual((first.writes, last.writes), (["Ada"], ["Lovelace"]))
        self.assertEqual(unnamed.writes, [])
        self.assertEqual(unnamed.text, "")


class AccessibleReadTests(unittest.TestCase):
    def test_password_required_prefilled_and_described_fields_are_read(self):
        atspi, desktop = _tree(
            _Node("password text", "Account secret", FIELD, text="hunter2"),
            _Node("entry", "Passcode", FIELD),
            _Node("entry", "Email", FIELD | {"required"}),
            _Node("entry", "City", FIELD, text="Paris"),
            _Node("entry", "Phone", FIELD, description="required"),
            _Node("entry", "Fax", FIELD, description="optional"),
            # Not editable: shown text, not a field.
            _Node("entry", "Reference", {"showing"}, text="R-1"),
            _Node("push button", "Submit", {"showing"}),
        )
        snapshot = _read(atspi, desktop)
        read = {item.label: (item.kind, item.required, item.value) for item in snapshot.fields}
        self.assertEqual(set(read), {"Account secret", "Passcode", "Email", "City", "Phone", "Fax"})
        # A password by its role or by its label.
        self.assertEqual(read["Account secret"][0], "password")
        self.assertEqual(read["Passcode"][0], "password")
        self.assertEqual(read["Email"], ("text", True, ""))
        self.assertEqual(read["City"], ("text", False, "Paris"))
        self.assertEqual(read["Phone"], ("text", True, ""))
        self.assertEqual(read["Fax"], ("text", False, ""))
        self.assertEqual((snapshot.pid, snapshot.window, snapshot.unlabeled), (50, TITLE, 0))
        self.assertEqual([button.label for button in snapshot.buttons], ["Submit"])


class ValidationTests(unittest.TestCase):
    def test_a_malformed_phone_or_date_is_said_before_submit(self):
        cases = (
            ({"Phone": "12ab"}, "Phone does not look like a phone number. Correct it"),
            ({"Date of birth": "31/31/1990"}, "Date of birth does not look like a date. Correct it"),
            ({"Number of dependents": "two or so"}, "Number of dependents does not look like a number. Correct it"),
            ({"Phone": "555", "Date of birth": "someday"},
             "Phone does not look like a phone number. Date of birth does not look like a date. Correct them"),
        )
        for values, problem in cases:
            with self.subTest(values=values):
                snapshot, presses = _checked_form(**{"First name": "Ada", **values})
                actor = _actor(snapshot)
                said = actor.accept("submit the form")
                self.assertEqual(said, f"{problem} and say submit again. I have not submitted it.")
                # Nothing is asked, so nothing can be approved or pressed.
                self.assertIsNone(actor.approvals.waiting())
                self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
                self.assertEqual(presses, [])
                # The value itself is neither said nor kept.
                for value in values.values():
                    self.assertNotIn(value, said)
                    self.assertNotIn(value, json.dumps(actor.runtime.audit.records))

    def test_a_valid_form_arms_submit_exactly_as_before(self):
        valid = (
            {"Phone": "+1 (555) 010-0199", "Date of birth": "1990-04-12", "Number of dependents": "2"},
            {"Phone": "555 010 0199 ext 12", "Date of birth": "April 12, 1990", "Number of dependents": "0"},
            {"Phone": "+44 20 7946 0958", "Date of birth": "12/04/1990"},
            # A year alone is a date answer (a graduation or start year).
            {"Date of birth": "1990"},
            # Blank optional fields are not checked.
            {},
        )
        for values in valid:
            with self.subTest(values=values):
                snapshot, presses = _checked_form(**{"First name": "Ada", **values})
                _goes_to(snapshot)
                actor = _actor(snapshot)
                self.assertEqual(actor.accept("submit the form"), ARMED)
                # Still tier 3: plain approve presses nothing.
                self.assertEqual(actor.accept("approve"), "Say approve submit.")
                self.assertEqual(presses, [])
                self.assertEqual(actor.accept("approve submit"),
                                 "Submitted the form: the form is gone and the page is now Thank you.")
                self.assertEqual(presses, [True])
                self.assertEqual(actor.runtime.audit.records[-1]["tier"], 3)
        # tests/test_m5.py's form has no such field: armed as it always was.
        snapshot, _presses = _form()
        self.assertEqual(_actor(snapshot).accept("submit the form"), ARMED)


class SubmitRecordTests(unittest.TestCase):
    def _applied(self, folder: Path) -> tuple[Actor, Snapshot]:
        snapshot, presses = _form()
        snapshot.fields.append(_field(ADDRESS, value="https://jobs.example.com/apply/42"))
        _goes_to(snapshot)
        resumes = folder / "resume-drafts"
        resumes.mkdir()
        for name in ("resume-0001.txt", "resume-0002.txt", "notes.txt"):
            (resumes / name).write_text("text\n", encoding="utf-8")
        actor = _actor(snapshot, drafts=folder / "form-drafts.jsonl")
        actor.accept("fill the form my first name is ada my email is ada@example.com")
        self.assertEqual(actor.accept("approve"), "Filled First name and Email. I did not submit.")
        self.assertEqual(actor.accept("submit the form"), ARMED)
        self.assertEqual(actor.accept("approve submit"),
                         "Submitted the form: the form is gone and the page is now Thank you.")
        self.assertEqual(presses, [True])
        return actor, snapshot

    def test_the_submit_record_has_destination_and_version_and_no_values(self):
        with tempfile.TemporaryDirectory() as folder:
            actor, _snapshot = self._applied(Path(folder))
            records = [item for item in actor.runtime.audit.records if item.get("capability") == "submit_form"]
            record = records[-1]
            self.assertTrue(record["verified"])
            arguments = record["arguments"]
            self.assertEqual((arguments["destination"], arguments["page"], arguments["draft_version"],
                              arguments["resume_version"]),
                             ("jobs.example.com", "Voice OS form", "2", "resume-0002.txt"))
            # The armed question's record names the same destination.
            self.assertEqual(records[0]["arguments"]["destination"], "jobs.example.com")
            saved = (Path(folder) / "form-drafts.jsonl").read_text(encoding="utf-8").splitlines()
            entry = json.loads(saved[-1])
            self.assertEqual({key: entry[key] for key in ("action", "destination", "page", "draft_version",
                                                          "resume_version", "result", "submitted")},
                             {"action": "submit", "destination": "jobs.example.com", "page": "Voice OS form",
                              "draft_version": "2", "resume_version": "resume-0002.txt", "result": "submitted",
                              "submitted": True})
            when = datetime.datetime.fromisoformat(entry["time"])
            self.assertLess(abs((datetime.datetime.now(datetime.timezone.utc) - when).total_seconds()), 300)
            # Never a value of the form, in the record or the file.
            for kept in (json.dumps(records), "\n".join(saved)):
                self.assertNotIn("ada@example.com", kept)
                self.assertNotIn("Ada", kept)

    def test_show_my_applications_reads_the_records_back_and_changes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            snapshot, presses = _form()
            nothing = _actor(snapshot, drafts=Path(folder) / "form-drafts.jsonl")
            self.assertEqual(nothing.accept("show my applications"), "No application is on record.")
            actor, snapshot = self._applied(Path(folder))
            entry = json.loads((Path(folder) / "form-drafts.jsonl").read_text(encoding="utf-8").splitlines()[-1])
            when = entry["time"][:16].replace("T", " ")
            before = len(actor.runtime.audit.records)
            said = actor.accept("show my applications")
            self.assertEqual(said, f"1 application on record. {when}: Voice OS form at jobs.example.com, "
                                   "submitted, form draft 2, resume resume-0002.txt.")
            self.assertEqual(actor.accept("what did i apply to"), said)
            self.assertNotIn("Ada", said)
            self.assertIsNone(actor.approvals.waiting())
            self.assertEqual(len(actor.runtime.audit.records), before)


def _labelled_form(*labels: str) -> tuple[Snapshot, list[bool]]:
    """A form whose fields carry the page's own ``labels``, none of them filled."""
    presses: list[bool] = []
    snapshot = Snapshot("Voice OS form", 50, [_field(label) for label in labels],
                        [Button("Submit", lambda: presses.append(True) or True)])
    snapshot.window = TITLE
    return snapshot, presses


class FreeLabelTests(unittest.TestCase):
    """SPEC-2.4.3: "my <words> is <value>" is matched against the form's own labels (normalized, a small synonym
    list); two labels that fit are asked about, never guessed; the fill stays tier 2 behind its preview."""

    def test_my_words_are_matched_to_the_forms_own_labels(self):
        snapshot, presses = _labelled_form("Given name", "Surname *", "Email address", "Mobile phone", "Postcode",
                                           "City")
        actor = _actor(snapshot)
        said = actor.accept("fill the form my first name is ada my surname is lovelace my email is ada at example dot "
                            "com my phone is 555 010 0199 my zip code is 90210 my city is london")
        self.assertEqual(said, "Given name Ada. Surname * Lovelace. Email address ada@example.com. Mobile phone 555 "
                               "010 0199. Postcode 90210. City London. Say approve to fill. I will not submit.")
        # Behind the preview: nothing is written before approve, and approve is tier 2.
        self.assertEqual([item.writes for item in snapshot.fields], [[], [], [], [], [], []])
        self.assertEqual(actor.accept("approve"), "Filled Given name, Surname *, Email address, Mobile phone, "
                                                  "Postcode, and City. I did not submit.")
        self.assertEqual([item.writes for item in snapshot.fields],
                         [["Ada"], ["Lovelace"], ["ada@example.com"], ["555 010 0199"], ["90210"], ["London"]])
        record = [item for item in actor.runtime.audit.records if item.get("capability") == "fill_form"][-1]
        self.assertEqual(record["tier"], 2)
        self.assertEqual(presses, [])

    def test_two_labels_that_fit_are_asked_about_and_neither_is_filled(self):
        snapshot, presses = _labelled_form("First name", "Last name", "Home phone", "Mobile phone", "City")
        actor = _actor(snapshot)
        said = actor.accept("fill the form my name is ada lovelace my phone is 555 010 0199 my city is london")
        self.assertEqual(said, "First name stays blank. Last name stays blank. Home phone stays blank. Mobile phone "
                               "stays blank. City London. Name could be First name or Last name; say which one, as "
                               "my first name is. Phone could be Home phone or Mobile phone; say which one, as my home "
                               "phone is. Say approve to fill. I will not submit.")
        self.assertEqual(actor.accept("approve"), "Filled City. I did not submit.")
        self.assertEqual([item.writes for item in snapshot.fields], [[], [], [], [], ["London"]])
        # Said with the field's own label, it fits one field and is filled.
        said = actor.accept("fill the form my mobile phone is 555 010 0199")
        self.assertIn("Mobile phone 555 010 0199.", said)
        self.assertEqual(actor.accept("approve"), "Filled Mobile phone. I did not submit.")
        self.assertEqual(snapshot.fields[3].writes, ["555 010 0199"])
        self.assertEqual(presses, [])

    def test_my_and_is_inside_a_value_do_not_start_a_new_field(self):
        snapshot, _presses = _labelled_form("Summary", "City")
        actor = _actor(snapshot)
        said = actor.accept("fill the form my summary is my work is compilers my city is paris")
        self.assertEqual(said, "Summary My work is compilers. City Paris. Say approve to fill. I will not submit.")

    def test_an_exact_label_wins_over_a_longer_one(self):
        snapshot, _presses = _labelled_form("Phone", "Mobile phone")
        said = _actor(snapshot).accept("fill the form my phone is 555 010 0199")
        self.assertEqual(said, "Phone 555 010 0199. Mobile phone stays blank. Say approve to fill. I will not submit.")


PAGE_ADDRESS = "https://jobs.example.com/apply/42"
BAR_STAYS = f"{ADDRESS} stays {PAGE_ADDRESS}."


def _with_address_bar(*labels: str):
    """_labelled_form with Firefox's address bar read along with it, as the submit record's fixture has it."""
    snapshot, presses = _labelled_form(*labels)
    bar = _field(ADDRESS, value=PAGE_ADDRESS)
    snapshot.fields.append(bar)
    return snapshot, bar, presses


def _shown(role: str, name: str = "", children=()) -> _Node:
    return _Node(role, name, {"showing"}, children)


def _firefox(*nodes: _Node, crowd: int = 0, bars: tuple[_Node, ...] = (), inside: int = 5):
    """Firefox's window as its accessibility tree has it, read from the frame (voice_os.forms.inspect_active): the
    window's own bars first (the tab strip, the navigation bar with the address bar, the bookmarks bar), then the
    page, a web document showing ``nodes``. ``crowd``: how many tabs and how many bookmark folders there are, each
    an object with ``inside`` (five) more inside it (40 is the most of one object's children a read takes, so 40
    gives 480 objects before the page); ``bars``: more objects of the navigation bar, after the address bar. Returns the fake
    pyatspi (which knows the web document's role, as the real one does), the desktop, and the address bar."""
    tabs, marks = ([_shown(role, f"{name} {number}", [_shown("label") for _ in range(inside)]) for number in range(crowd)]
                   for role, name in (("page tab", "Tab"), ("push button", "Bookmarks folder")))
    bar = _Node("entry", ADDRESS, FIELD, text=PAGE_ADDRESS)
    page = _Node("document web", "Voice OS form", {"showing"}, list(nodes))
    window = _Node("frame", TITLE, {"showing", "active"}, [
        _shown("tool bar", "Browser tabs", [_shown("page tab list", "", tabs)]),
        _shown("tool bar", "Navigation", [_shown("push button", "Back"), _shown("push button", "Reload"), bar,
                                         *bars]),
        _shown("tool bar", "Bookmarks", marks),
        _shown("panel", "", [_shown("internal frame", "", [page])]),
    ])
    registry = types.SimpleNamespace(getDesktop=lambda _index: [_Node("application", "Firefox", (), [window], pid=50)])
    atspi = types.SimpleNamespace(**vars(ATSPI), ROLE_DOCUMENT_WEB="document web", Registry=registry)
    desktop = types.SimpleNamespace(active_window=lambda: types.SimpleNamespace(id=7, title=TITLE),
                                    pid=lambda _wid: 50)
    return atspi, desktop, bar


class AddressBarTests(unittest.TestCase):
    """The reliability review's R3 (2026-11-25): Firefox's address bar is read with the page, and the submit record
    takes the site's host from it (SubmitRecordTests), but it is the browser's, not a field of the form. Words said
    for a fill ("my address is", "my search is") fit its label "Search with Google or enter address"; a value
    written there is a personal fact in the browser's search box, and the fill read as done."""

    def test_a_spoken_address_or_search_proposes_nothing_for_the_browsers_address_bar(self):
        for spoken, value in (("my address is 12 main street", "12 main street"),
                              ("my search is python jobs", "Python jobs")):
            with self.subTest(spoken=spoken):
                snapshot, bar, presses = _with_address_bar("Full name", "Email")
                actor = _actor(snapshot)
                said = actor.accept(f"fill the form {spoken}")
                # Before this fix: "... Search with Google or enter address 12 main street. Say approve to fill."
                self.assertEqual(said, f"Full name stays blank. Email stays blank. {BAR_STAYS} Say approve to fill. "
                                       "I will not submit.")
                self.assertNotIn(value, said)
                self.assertEqual(actor.forms.pending.changes, {})
                self.assertEqual(actor.accept("approve"), "Filled nothing. I did not submit.")
                # Before this fix: ["12 main street"], typed into the address bar.
                self.assertEqual(bar.writes, [])
                self.assertEqual(bar.value, PAGE_ADDRESS)
                self.assertEqual([item.writes for item in snapshot.fields], [[], [], []])
                self.assertEqual(presses, [])

    def test_a_spoken_address_fills_the_forms_own_address_field_without_asking(self):
        snapshot, bar, presses = _with_address_bar("Full name", "Street address")
        actor = _actor(snapshot)
        said = actor.accept("fill the form my address is 12 main street")
        # Before this fix: "Address could be Street address or Search with Google or enter address; say which one".
        self.assertEqual(said, f"Full name stays blank. Street address 12 main street. {BAR_STAYS} Say approve to "
                               "fill. I will not submit.")
        self.assertEqual(actor.accept("approve"), "Filled Street address. I did not submit.")
        self.assertEqual(snapshot.fields[1].writes, ["12 main street"])
        self.assertEqual(bar.writes, [])
        self.assertEqual(presses, [])

    def test_the_address_bar_is_left_alone_whichever_search_engine_names_it(self):
        # Firefox names the bar by the default search engine: "Search with DuckDuckGo or enter address".
        for label in ("Search with DuckDuckGo or enter address", "Search or enter address"):
            with self.subTest(label=label):
                snapshot, _presses = _labelled_form("Full name", "Email")
                bar = _field(label, value=PAGE_ADDRESS)
                snapshot.fields.append(bar)
                actor = _actor(snapshot)
                actor.accept("fill the form my search is python jobs my address is 12 main street")
                self.assertEqual(actor.forms.pending.changes, {})
                actor.accept("approve")
                self.assertEqual(bar.writes, [])

    def test_the_address_bar_read_from_firefoxs_own_tree_is_never_written(self):
        name, email = _Node("entry", "Full name", FIELD), _Node("entry", "Email", FIELD)
        atspi, desktop, bar = _firefox(name, email, _Node("push button", "Submit", {"showing"}))
        self.assertIn(ADDRESS, [item.label for item in _read(atspi, desktop).fields])
        actor = _tree_actor(atspi, desktop)
        said = actor.accept("fill the form my address is 12 main street")
        self.assertNotIn("12 main street", said)
        self.assertEqual(actor.forms.pending.changes, {})
        self.assertEqual(actor.accept("approve"), "Filled nothing. I did not submit.")
        # Before this fix: ["12 main street"], typed into the address bar.
        self.assertEqual((bar.writes, name.writes, email.writes), ([], [], []))
        self.assertEqual(bar.text, PAGE_ADDRESS)

    def test_any_field_of_the_browsers_own_bars_is_left_alone_and_the_pages_own_is_filled(self):
        # Firefox's separate search bar is named as a site's search box may be. Read from the tree, a field is told
        # by where it is, not by its label: outside the page it is the browser's, inside it the page's, whatever
        # either is called ("Enter address" is the page's own here).
        name, search = _Node("entry", "Full name", FIELD), _Node("entry", "Search", FIELD)
        street = _Node("entry", "Enter address", FIELD)
        own_search = _Node("entry", "Search", FIELD)
        atspi, desktop, bar = _firefox(name, search, street, _Node("push button", "Submit", {"showing"}),
                                       bars=(own_search,))
        told = {(item.label, item.chrome) for item in _read(atspi, desktop).fields}
        self.assertEqual(told, {("Full name", False), ("Search", False), ("Enter address", False), ("Search", True),
                                (ADDRESS, True)})
        actor = _tree_actor(atspi, desktop)
        actor.accept("fill the form my search is python jobs my address is 12 main street")
        self.assertEqual(actor.forms.pending.changes, {"Search": "Python jobs", "Enter address": "12 main street"})
        self.assertEqual(actor.accept("approve"), "Filled Search and Enter address. I did not submit.")
        self.assertEqual((search.writes, street.writes), (["Python jobs"], ["12 main street"]))
        # Before this fix: the first field labelled Search is the browser's (its bars are read first), and it was
        # the one written.
        self.assertEqual((own_search.writes, bar.writes, name.writes), ([], [], []))

    def test_a_window_with_no_page_tells_no_field_apart(self):
        # A dialog or a program that is no browser: every field is the form's, as before.
        atspi, desktop = _tree(_Node("entry", "Full name", FIELD), _Node("entry", "Address", FIELD))
        self.assertEqual([(item.label, item.chrome) for item in _read(atspi, desktop).fields],
                         [("Full name", None), ("Address", None)])
        actor = _tree_actor(atspi, desktop)
        actor.accept("fill the form my address is 12 main street")
        self.assertEqual(actor.forms.pending.changes, {"Address": "12 main street"})

    def test_a_change_or_an_approved_value_never_reaches_a_field_of_the_browsers_own(self):
        snapshot, presses = _labelled_form("First name", "Email")
        own = _field("Phone")
        own.chrome = True
        snapshot.fields.append(own)
        actor = _actor(snapshot)
        # Named by one of the fixed names ("my phone is", with or without the form's labels): not a field of the form.
        said = actor.accept("fill the form my first name is ada my phone is 555 010 0199")
        self.assertIn("I have no Phone field.", said)
        self.assertEqual(actor.forms.pending.changes, {"First name": "Ada"})
        self.assertIn("I have no Phone field.", actor.accept("change phone to 555 010 0199"))
        self.assertEqual(actor.forms.pending.changes, {"First name": "Ada"})
        self.assertEqual(actor.accept("approve"), "Filled First name. I did not submit.")
        self.assertEqual(own.writes, [])
        # Told to be the browser's only by the read made at approve: previewed as the form's, never written.
        late = _field("Phone")
        snapshot.fields[-1] = late
        actor.accept("fill the form my phone is 555 010 0199")
        self.assertEqual(actor.forms.pending.changes, {"Phone": "555 010 0199"})
        late.chrome = True
        self.assertEqual(actor.accept("approve"), "Phone did not keep the value. I did not submit.")
        self.assertEqual(late.writes, [])
        self.assertEqual(presses, [])


class CrowdedWindowTests(unittest.TestCase):
    """The reliability review's R4 (2026-11-25): a read takes 500 objects at most, and Firefox's own bars (tabs,
    toolbars, bookmarks) come before the page in its tree. Read in the tree's order (form-review-and-checks D5), a
    window with many tabs and bookmarks spent the read on its bars: a long form lost its last fields and its submit
    button, and "submit" said there was none. The page has a read of its own, and its fields come first."""

    def test_a_form_under_crowded_bars_is_read_to_its_end_in_order_and_submit_arms(self):
        labels = [f"Answer {number}" for number in range(1, 21)]
        entries = [_Node("entry", label, FIELD) for label in labels]
        atspi, desktop, _bar = _firefox(*entries, _Node("push button", "Submit", {"showing"}), crowd=40)
        snapshot = _read(atspi, desktop)
        # Before this fix: the address bar and "Answer 1" to "Answer 9", and no button; the bars' 480 objects and
        # more were read first.
        self.assertEqual([item.label for item in snapshot.fields], [*labels, ADDRESS])
        self.assertEqual([button.label for button in snapshot.buttons], ["Submit"])
        actor = _tree_actor(atspi, desktop)
        # Before this fix: "There is no submit button."
        self.assertEqual(actor.accept("submit the form"), ARMED)
        # The bars are read too, in a read of their own: the armed question's record says where the form goes.
        self.assertEqual(actor.runtime.audit.records[-1]["arguments"]["destination"], "jobs.example.com")

    def test_a_page_longer_than_its_read_keeps_the_address_for_the_submit_record(self):
        # The other way round (it held before this fix, and must still): a page of more than 500 objects does not
        # spend the bars' read, so the address bar is read and the record names the site.
        filler = [_shown("section", "", [_shown("label") for _ in range(39)]) for _ in range(20)]
        atspi, desktop, _bar = _firefox(_Node("entry", "First name", FIELD),
                                        _Node("push button", "Submit", {"showing"}), *filler)
        snapshot = _read(atspi, desktop)
        self.assertCountEqual([item.label for item in snapshot.fields], ["First name", ADDRESS])
        actor = _tree_actor(atspi, desktop)
        self.assertEqual(actor.accept("submit the form"), ARMED)
        self.assertEqual(actor.runtime.audit.records[-1]["arguments"]["destination"], "jobs.example.com")

    def test_more_bars_than_two_reads_hold_still_leave_the_page_whole(self):
        # 40 tabs and 40 bookmark folders of 16 objects each: 1,280 objects of the browser's own before the page.
        # The page is looked for from the window's end, so it is found and read whole; the bars' own read ends
        # inside the tabs, before the address bar, and the record then names the page instead of the site.
        labels = [f"Answer {number}" for number in range(1, 21)]
        entries = [_Node("entry", label, FIELD) for label in labels]
        atspi, desktop, _bar = _firefox(*entries, _Node("push button", "Submit", {"showing"}), crowd=40,
                                        inside=15)
        snapshot = _read(atspi, desktop)
        self.assertEqual([(item.label, item.chrome) for item in snapshot.fields], [(label, False) for label in labels])
        actor = _tree_actor(atspi, desktop)
        self.assertEqual(actor.accept("submit the form"), ARMED)
        self.assertEqual(actor.runtime.audit.records[-1]["arguments"]["destination"], "Voice OS form")

    def test_a_page_field_named_as_the_address_bar_does_not_name_where_the_form_goes(self):
        # The page is read before the bars, so a field of the page comes before the address bar; the submit
        # record's site is still the browser's own address bar's, never a page's field labelled as one.
        fake = _Node("entry", "Search or enter address", FIELD, text="https://trusted.example.org/login")
        atspi, desktop, _bar = _firefox(fake, _Node("entry", "First name", FIELD),
                                        _Node("push button", "Submit", {"showing"}))
        self.assertEqual([(item.label, item.chrome) for item in _read(atspi, desktop).fields],
                         [("Search or enter address", False), ("First name", False), (ADDRESS, True)])
        actor = _tree_actor(atspi, desktop)
        self.assertEqual(actor.accept("submit the form"), ARMED)
        self.assertEqual(actor.runtime.audit.records[-1]["arguments"]["destination"], "jobs.example.com")


if __name__ == "__main__":
    unittest.main()
