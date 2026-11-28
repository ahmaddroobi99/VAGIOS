"""H-1: the autopilot's private text, on the actor's real path to its model providers (RFC-01 GATE-2).

Ahmad asked for these to be designed on their own, from the requirements: "Create independently designed tests that
exercise the actual autopilot-to-cloud execution path ... Verify: private text is withheld when authorization is absent;
only approved data reaches cloud providers; local-only operations do not transmit data; Stop prevents subsequent provider
attempts; authorization remains bound to the correct request; cancellation and failure states are accurately reported.
Use fake providers and isolated test fixtures. Do not transmit real user data during tests."

What runs is the product's own path: a spoken goal goes to ``Actor.accept``; the autopilot plans, runs its rounds through
the orchestrator and the runtime, and asks its model through the gateway. Only the outside is fake:

- the desktop is the tests' Firefox fake (tests.test_browse), and the project is a temporary folder of synthetic files;
- each cloud provider is a real ``voice_os.llm.CloudModel`` whose transport is a recorder: it keeps the system text and
  the prompt of every request it is given and answers from a script, so no request leaves this computer (the
  providers' hosts are under ``.invalid``, which never resolves, and the transport never opens a socket anyway);
- the local model is a recording stand-in;
- config/agent.txt is a file in a temporary folder (``voice_os.report.load_settings`` reads it there, never the
  repository's); the effect log is an ``EffectLog`` there, read back from its file.

Nothing private is real: every private source holds its own invented words (CANARY), and a test fails when a cloud
request holds any of them, or a five-letter piece of one, so a cut or partial leak shows too. The tests use no private
function of the code under test: what the actor says, what the stand-ins received and what the effect log holds.
"""

from __future__ import annotations

import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from unittest import mock

from tests.test_browse import FIREFOX, BrowserDesk, BrowserScreen, sentence
from voice_os import authz, commands, report, taskplan
from voice_os.assistant import Answer
from voice_os.audit import AuditLog, redact
from voice_os.authgate import UNRECORDED, EffectLog
from voice_os.cancel import CancelToken
from voice_os.files import ApprovedRoot, FileLibrary
from voice_os.llm import CloudModel, ModelChain, Provider
from voice_os.ptt import Actor

# One set of invented words per private source. A request that holds any word, or a five-letter piece of one, leaked it.
CANARY: dict[str, tuple[str, ...]] = {
    "page": ("zorbish", "quillnap", "vextrum"),        # the page's text, read by "read this page" (cloud_page_text)
    "selection": ("marmoxa", "quasilk", "tundrel"),     # the text selected on the page (cloud_page_text)
    "output": ("obsidrun", "pelicor", "mangrix"),       # a command's output, notes.txt (cloud_command_output)
    "files": ("basilux", "crocint", "junipox"),         # a project file's text, plans.txt (cloud_files)
    "screen": ("nebulor", "walrix", "cobaltz"),         # the front window's words as OCR reads them (cloud_screen_text)
}
SWITCHES = ("cloud_page_text", "cloud_command_output", "cloud_screen_text", "cloud_choice_text", "cloud_files")
# The fake providers: no real company, no real host. Alpha has a second model it falls back to; Beta is a second
# provider; both come before the local model, as config/agent.txt's chain does.
ALPHA = Provider("alpha", "https://alpha.invalid/v1", "alpha-large", "ALPHA_TEST_KEY", "Alpha Cloud", ("alpha-small",))
BETA = Provider("beta", "https://beta.invalid/v1", "beta-1", "BETA_TEST_KEY", "Beta Cloud")
LABELS = {"alpha.invalid": "Alpha Cloud", "beta.invalid": "Beta Cloud"}
CHECKED = {"parts": [{"part": 1, "done": True, "why": "the steps were checked"}], "say": "It looks done."}
STOPPED = "Stopped."
# What the autopilot says when every part of a plan was carried out and checked.
EVERY_PART = "Every part of the request was carried out and checked"


def traces(text: str, words: tuple[str, ...]) -> list[str]:
    """The canary ``words`` that ``text`` holds, whole or as any five-letter piece (case folded)."""
    folded = text.casefold()
    return [word for word in words
            if word in folded or any(word[i:i + 5] in folded for i in range(len(word) - 4))]


def _kind(system: str) -> str:
    """Which autopilot request a system text belongs to (the planner's public prompts, voice_os.taskplan)."""
    for text, name in ((taskplan.REPLAN_SYSTEM, "replan"), (taskplan.PLAN_SYSTEM, "plan"),
                       (taskplan.DECIDE_SYSTEM, "decide"), (taskplan.CHECK_SYSTEM, "check")):
        if system == text:
            return name
    return "other"


def plan_of(goal: str, *steps: dict[str, Any]) -> dict[str, Any]:
    """A model's plan for ``goal`` in the planner's JSON shape: one part, the person's own words, and ``steps``."""
    return {"parts": [goal], "steps": [dict(step, id=f"s{number}", part=1) for number, step in enumerate(steps, 1)],
            "say": "Here is the plan."}


def decision(*steps: dict[str, Any]) -> dict[str, Any]:
    return {"steps": [dict(step, id=f"d{number}") for number, step in enumerate(steps, 1)], "say": "Decided."}


@dataclass
class Sent:
    """One request a provider was given: where, which model, which autopilot request, its texts, and the gateway's
    ``attempted`` event that was the newest in the effect log when it arrived (the record that let it go)."""

    host: str
    model: str
    kind: str
    system: str
    prompt: str
    record: dict[str, object] | None

    @property
    def text(self) -> str:
        return f"{self.system}\n{self.prompt}"


class _Reply(io.BytesIO):
    def __enter__(self) -> _Reply:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()


class _Desk(BrowserDesk):
    """The tests' Firefox, whose Ctrl+W closes the tab in front (the next tab comes forward)."""

    def key(self, combo: str) -> None:
        super().key(combo)
        if combo == "ctrl+w" and len(self.tabs_titles) > 1:
            self.tabs_titles.pop(self.tab)
            self.tab = 0
            self._set_title(self.tabs_titles[0] + FIREFOX)


class _Screen(BrowserScreen):
    """OCR of the front tab; the autopilot's look at the front window reads it the same way."""

    def words_private(self, wid: int) -> list[Any]:
        return self.words(wid)


class Rig:
    """One actor with fake providers, a temporary config/agent.txt, a synthetic project and an effect log on disk."""

    def __init__(self, test: unittest.TestCase, *, on: tuple[str, ...] = (), providers: str = "alpha beta",
                 routes: tuple[str, ...] = (), tabs: tuple[str, ...] = ("Install notes",),
                 pages: dict[str, list[Any]] | None = None, selected: str = "", project: bool = False,
                 sync: Callable[[int], None] | None = None) -> None:
        held = tempfile.TemporaryDirectory()
        test.addCleanup(held.cleanup)
        self.folder = Path(held.name)
        self.agent = self.folder / "agent.txt"
        self.configure(on=on, providers=providers, routes=routes)
        real = report.load_settings
        for patcher in (mock.patch("voice_os.report.load_settings", lambda path=None: real(self.agent)),
                        mock.patch("voice_os.ptt.agent_settings", lambda path=None: real(self.agent)),
                        mock.patch.object(commands, "LOGS", self.folder / "command-logs")):
            patcher.start()
            test.addCleanup(patcher.stop)
        self.sent: list[Sent] = []
        self.answers: dict[str, Any] = {"check": CHECKED}
        self.local_answers: dict[str, Any] = {}
        # Called with each cloud request before it is answered: None answers from the script, an HTTPError is raised
        # as the provider's error, a dict is the provider's raw reply.
        self.on_cloud: Callable[[Sent], Any] | None = None
        self.log = EffectLog(self.folder / "effects.jsonl", redact=redact, **({"sync": sync} if sync else {}))
        cloud = [CloudModel(provider, environ={provider.key_env: "test-key-not-real"}, key_file=self.folder / "none",
                            opener=self._transport, usage=None) for provider in (ALPHA, BETA)]
        self.local = _Local(self)
        self.desk = _Desk(list(tabs))
        self.desk.selected = selected
        self.screen = _Screen(self.desk, pages or {})
        library = FileLibrary(())
        if project:
            root = self.folder / "demo"
            root.mkdir()
            (root / "notes.txt").write_text("Shopping list. " + " ".join(CANARY["output"]) + "\n", encoding="utf-8")
            (root / "plans.txt").write_text(" ".join(CANARY["files"]) + " is the plan for the week\n", encoding="utf-8")
            library = FileLibrary((ApprovedRoot("demo", root),))
        self.actor = Actor(self.desk, CancelToken(), audit=AuditLog(self.folder / "audit.jsonl"), effects=self.log,
                           screen=self.screen, agent_model=ModelChain([*cloud, self.local]), files=library,
                           spawn=lambda _argv: None)

    def configure(self, *, on: tuple[str, ...] = (), providers: str = "alpha beta", routes: tuple[str, ...] = ()) -> None:
        """Write config/agent.txt as the person would: every switch named, "yes" only for those in ``on``."""
        lines = ["autonomy auto", f"providers {providers}", *(f"{name} {'yes' if name in on else 'no'}"
                                                             for name in SWITCHES), *routes]
        self.agent.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def say(self, words: str) -> str:
        return self.actor.accept(words)

    def _record_now(self) -> dict[str, object] | None:
        found = [event for event in self.log.read()
                 if event.get("event") == "attempted" and event.get("capability") == "autopilot_round"]
        return found[-1] if found else None

    def _answer(self, table: dict[str, Any], kind: str, prompt: str) -> str:
        answer = table.get(kind, self.answers.get(kind, {"say": "Nothing to add."}))
        answer = answer(prompt) if callable(answer) else answer
        return answer if isinstance(answer, str) else json.dumps(answer)

    def _transport(self, request: Any, _timeout: float) -> _Reply:
        body = json.loads(request.data.decode("utf-8"))
        system = next((item["content"] for item in body["messages"] if item["role"] == "system"), "")
        prompt = next((item["content"] for item in body["messages"] if item["role"] == "user"), "")
        sent = Sent(urllib.parse.urlsplit(request.full_url).hostname or "", body["model"], _kind(system), system,
                    prompt, self._record_now())
        self.sent.append(sent)
        outcome = self.on_cloud(sent) if self.on_cloud is not None else None
        if isinstance(outcome, Exception):
            raise outcome
        reply = outcome if isinstance(outcome, dict) else {
            "model": body["model"], "choices": [{"message": {"content": self._answer({}, sent.kind, prompt)},
                                                 "finish_reason": "stop"}]}
        return _Reply(json.dumps(reply).encode("utf-8"))

    # What the providers and the effect log hold.

    def cloud(self, kind: str | None = None) -> list[Sent]:
        return [sent for sent in self.sent if sent.host != "local" and (kind is None or sent.kind == kind)]

    def locally(self, kind: str | None = None) -> list[Sent]:
        return [sent for sent in self.sent if sent.host == "local" and (kind is None or sent.kind == kind)]

    def rounds(self) -> list[dict[str, object]]:
        """The effect log's events of the autopilot's model requests, in the order written."""
        return [event for event in self.log.read() if event.get("capability") == "autopilot_round"]

    def attempted(self) -> list[dict[str, object]]:
        return [event for event in self.rounds() if event["event"] == "attempted"]

    def requests(self) -> dict[str, list[str]]:
        """Each autopilot model request (its correlation id) and its events, in order."""
        found: dict[str, list[str]] = {}
        for event in self.rounds():
            found.setdefault(str(event["correlation_id"]), []).append(str(event["event"]))
        return found


class _Local:
    """The local model: it runs on this computer, so it may read everything; it records what it was given."""

    label = "the local model"
    cloud = False

    def __init__(self, rig: Rig) -> None:
        self.rig = rig
        self.problem = ""

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: Any) -> Answer:
        rig = self.rig
        rig.sent.append(Sent("local", "local", _kind(system), system, prompt, rig._record_now()))
        if self.problem:
            return Answer(problem=self.problem)
        return Answer(text=rig._answer(rig.local_answers, _kind(system), prompt), model="local")


def page(*lines: str) -> list[Any]:
    """OCR words of a page, one line of text per argument."""
    words: list[Any] = []
    for number, line in enumerate(lines):
        words += sentence(line, 240 + 40 * number, (3 + number, 1, 1))
    return words


PAGE_TEXT = page(f"Install notes for the planner. {' '.join(CANARY['page'])} are the parts to order first.")


class PrivateTextTestCase(unittest.TestCase):
    def assertNoTrace(self, rig: Rig, source: str, *, kinds: tuple[str, ...] | None = None) -> None:
        """No cloud provider was given any word of ``source`` (in a request of ``kinds``, or any)."""
        for sent in rig.cloud():
            if kinds is not None and sent.kind not in kinds:
                continue
            found = traces(sent.text, CANARY[source])
            self.assertEqual(found, [], f"{source} reached {sent.host} {sent.model} in a {sent.kind} request:\n"
                                        f"{sent.prompt}")

    def assertCarries(self, sent: Sent, source: str) -> None:
        self.assertTrue(traces(sent.prompt, CANARY[source]), f"the {sent.kind} request lacks the {source}:\n"
                                                              f"{sent.prompt}")

    def assertDeclares(self, sent: Sent, kind: str, declared: bool = True) -> None:
        self.assertIsNotNone(sent.record, "a provider was asked with no attempted event before it")
        assert sent.record is not None
        sends = str(sent.record.get("sends", "")).split(",")
        if declared:
            self.assertIn(kind, sends, f"the {sent.kind} request carried {kind} but its record declares {sends}")
        else:
            self.assertNotIn(kind, sends)


class WithheldTests(PrivateTextTestCase):
    """Private text is withheld when authorisation is absent: each source with its switch off."""

    def test_the_canaries_are_in_no_fixed_text_the_tests_send(self):
        """Fixture check for every requirement: no canary is in a system prompt, a goal, a title or a fixed answer, so
        a trace in a request can only have come from its private source."""
        fixed = " ".join([taskplan.PLAN_SYSTEM, taskplan.REPLAN_SYSTEM, taskplan.DECIDE_SYSTEM, taskplan.CHECK_SYSTEM,
                          json.dumps(CHECKED), "Install notes Old tab Garden planner release notes", FIREFOX])
        for source, words in CANARY.items():
            with self.subTest(source=source):
                self.assertEqual(traces(fixed, words), [])
                others = " ".join(word for name, group in CANARY.items() if name != source for word in group)
                self.assertEqual(traces(others, words), [])

    def test_page_text_a_round_read_is_withheld_from_the_cloud_check(self):
        """Withheld without consent: with cloud_page_text no, the page text "read this page" read in a round never
        reaches a cloud provider, the request still runs (the check is still asked), and its record declares no page
        text."""
        rig = Rig(self, pages={"Install notes": PAGE_TEXT})
        rig.answers["plan"] = plan_of("read this page", {"do": "read this page"})
        said = rig.say("autopilot read this page")
        self.assertIn(CANARY["page"][0], said)  # the person hears the page: it stays on this computer
        self.assertIn(EVERY_PART, said)
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan", "check"])
        self.assertNoTrace(rig, "page")
        for sent in rig.cloud():
            self.assertDeclares(sent, "page_text", declared=False)

    def test_command_output_is_withheld_from_the_reply_history_and_the_observation(self):
        """Withheld without consent: with cloud_command_output no, a command's output (its reply, and the "last
        command" the next observation would show) never reaches a cloud provider; the plan still finishes."""
        rig = Rig(self, project=True)
        rig.answers["plan"] = plan_of("show my notes", {"run": "cat notes.txt"})
        said = rig.say("autopilot show my notes")
        self.assertIn(CANARY["output"][0], said)
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan", "check"])
        self.assertNoTrace(rig, "output")
        self.assertDeclares(rig.cloud("check")[0], "command_output", declared=False)

    def test_project_file_text_is_withheld_from_the_cloud_check(self):
        """Withheld without consent: with cloud_files no, the text of a project file a step read never reaches a
        cloud provider."""
        rig = Rig(self, project=True)
        rig.answers["plan"] = plan_of("read the file plans dot txt", {"do": "read the file plans dot txt"})
        said = rig.say("autopilot read the file plans dot txt")
        self.assertIn(CANARY["files"][0], said)
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan", "check"])
        self.assertNoTrace(rig, "files")
        self.assertDeclares(rig.cloud("check")[0], "files", declared=False)

    def test_screen_text_stays_out_of_every_cloud_observation(self):
        """Withheld without consent: with cloud_screen_text no, the words OCR reads on the front window are in no
        cloud request (the plan's and the check's look at the screen), and no record declares screen text."""
        rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": page(" ".join(CANARY["screen"]))})
        rig.answers["plan"] = plan_of("what windows are open", {"do": "what windows are open"})
        said = rig.say("autopilot what windows are open")
        self.assertIn(EVERY_PART, said)
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan", "check"])
        self.assertNoTrace(rig, "screen")
        for sent in rig.cloud():
            self.assertDeclares(sent, "screen_text", declared=False)

    def test_a_page_summary_kept_before_the_plan_stays_out_of_its_cloud_observation(self):
        """Withheld without consent, an observation line of page text: "summarize this page" said before the goal keeps
        the page's key sentences on this computer (cloud_page_text no); the plan's and the check's look at the screen
        never show that summary to a cloud model."""
        rig = Rig(self, pages={"Install notes": PAGE_TEXT})
        summary = rig.say("summarize this page")
        self.assertIn(CANARY["page"][0], summary)  # made here, from the page, and said to the person
        self.assertEqual(rig.cloud(), [])
        rig.answers["plan"] = plan_of("what windows are open", {"do": "what windows are open"})
        rig.say("autopilot what windows are open")
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan", "check"])
        self.assertNoTrace(rig, "page")

    def test_a_failed_private_step_is_withheld_from_the_cloud_replan(self):
        """Withheld without consent: a command that failed after printing private output is replanned by a cloud
        model; neither the failure the replan is shown nor the history carries the output."""
        rig = Rig(self, project=True)
        rig.answers["plan"] = plan_of("show my notes", {"run": "cat notes.txt nothere.txt"})
        rig.answers["replan"] = {"steps": [], "say": "No other way."}
        said = rig.say("autopilot show my notes")
        self.assertIn("Failed: run command cat notes.txt nothere.txt", said)
        self.assertTrue(rig.cloud("replan"), "the failed step was not replanned")
        self.assertNoTrace(rig, "output")

    def test_earlier_rounds_are_withheld_from_a_cloud_decision(self):
        """Withheld without consent, the history path: a decision a cloud model makes after a round that read a
        command's output is shown what Voice OS said so far without that output; so is the final check."""
        rig = Rig(self, project=True)
        rig.answers["plan"] = plan_of("show my notes then decide what to read",
                                      {"run": "cat notes.txt"}, {"decide": "choose what to read next", "needs": ["s1"]})
        rig.answers["decide"] = decision({"do": "what windows are open"})
        rig.say("autopilot show my notes then decide what to read")
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan", "decide", "check"])
        self.assertNoTrace(rig, "output")

    def test_a_step_that_runs_after_approve_in_the_middle_of_a_plan_is_withheld(self):
        """Withheld without consent, the approval path: a plan's tier-2 step waits for "approve"; the round that goes
        on after it reads the page's selection; with cloud_page_text no the selection must not reach the cloud check
        that follows."""
        rig = Rig(self, tabs=("Old tab", "Install notes"), selected=" ".join(CANARY["selection"]))
        rig.answers["plan"] = plan_of("close this tab then read the selection",
                                      {"do": "close this tab"}, {"do": "read the selection", "needs": ["s1"]})
        asked = rig.say("autopilot close this tab then read the selection")
        self.assertTrue(asked.startswith("Say approve to Close this tab."), asked)
        said = rig.say("approve")
        self.assertIn(CANARY["selection"][0], said)  # said to the person, on this computer
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan", "check"])
        self.assertNoTrace(rig, "selection")

    def test_a_private_reply_cut_short_by_the_history_window_is_withheld(self):
        """Withheld without consent, a reply cut short: the check is shown only the end of what Voice OS said so far.
        When a later, allowed reply (page text, cloud_page_text yes) is long, the earlier private one (command output,
        cloud_command_output no) is cut where it meets it; whatever is left of it must still be withheld. The later
        reply's length is swept, so the cut falls on every word of the private one."""
        leaks: list[tuple[int, list[str]]] = []
        checked = 0
        for length in range(1100, 1500, 5):
            title = ("Garden planner release notes " * 80)[:length].strip()
            rig = Rig(self, on=("cloud_page_text",), project=True, tabs=(title,),
                      pages={title: page("Water the tomatoes every morning.")})
            rig.answers["plan"] = plan_of("show my notes then read the page", {"run": "cat notes.txt"},
                                          {"decide": "choose what to read next", "needs": ["s1"]})
            rig.answers["decide"] = decision({"do": "read this page"})
            # W5-I S3 (E3): the tab's title is page text, so "cat" (not the person's word) asks first.
            self.assertIn("after reading page text", rig.say("autopilot show my notes then read the page"))
            rig.say("approve")
            for sent in rig.cloud("check"):
                checked += 1
                found = traces(sent.prompt, CANARY["output"])
                if found:
                    leaks.append((length, found))
        self.assertGreater(checked, 70, "the check was not asked")
        self.assertEqual(leaks, [], "command output reached the cloud check, by the later reply's length")

    def test_a_short_private_reply_after_another_private_reply_is_withheld(self):
        """Withheld without consent, overlapping replies: two private replies (a page, then a three-word selection)
        follow each other in what the check is shown; taking the first out must not leave the second in."""
        rig = Rig(self, pages={"Install notes": PAGE_TEXT}, selected=" ".join(CANARY["selection"]))
        rig.answers["plan"] = plan_of("read this page then the selection", {"do": "read this page"},
                                      {"decide": "choose what to read next", "needs": ["s1"]})
        rig.answers["decide"] = decision({"do": "read the selection"})
        said = rig.say("autopilot read this page then the selection")
        self.assertIn(CANARY["selection"][0], said)
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan", "decide", "check"])
        self.assertNoTrace(rig, "page")
        self.assertNoTrace(rig, "selection")

    def test_a_local_models_words_written_from_private_text_do_not_reach_a_cloud_check(self):
        """Withheld without consent, model-written text: plans stay on this computer ("route plan local"), so the local
        model decides from the selection it was shown and writes a step naming a word of it; the check goes to a cloud
        model, which must not get that word (in the step it ran, its reply or anywhere else)."""
        rig = Rig(self, routes=("route plan local",), pages={"Install notes": page(" ".join(CANARY["selection"]))},
                  selected=" ".join(CANARY["selection"]))
        rig.local_answers["plan"] = plan_of("read the selection and find it on the page", {"do": "read the selection"},
                                            {"decide": "choose which word to find on the page", "needs": ["s1"]})

        def decide(prompt: str) -> dict[str, Any]:
            seen = [word for word in CANARY["selection"] if word in prompt]
            return decision({"do": f"find {seen[0]} on the page"} if seen else {"do": "what windows are open"})

        rig.local_answers["decide"] = decide
        said = rig.say("autopilot read the selection and find it on the page")
        self.assertEqual([sent.kind for sent in rig.locally()], ["plan", "decide"])
        self.assertIn(f"Found {CANARY['selection'][0]}", said)  # the local model did write from the selection
        self.assertEqual([sent.kind for sent in rig.cloud()], ["check"])
        self.assertNoTrace(rig, "selection")


class SentWhenAllowedTests(PrivateTextTestCase):
    """Only approved data reaches cloud providers: with a switch on its text is sent and declared; the others are not."""

    def test_page_text_is_sent_and_declared_when_cloud_page_text_is_on(self):
        """Approved data reaches the cloud: with cloud_page_text yes the check carries the page text, its authorized
        and attempted events declare page_text and name the route it went to."""
        rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT})
        rig.answers["plan"] = plan_of("read this page", {"do": "read this page"})
        rig.say("autopilot read this page")
        [check] = rig.cloud("check")
        self.assertCarries(check, "page")
        self.assertDeclares(check, "page_text")
        self.assertIn(f"{check.model} at {LABELS[check.host]}", str(check.record["route"]).split(", "))
        authorized = [event for event in rig.rounds() if event["event"] == "authorized"
                      and event["correlation_id"] == check.record["correlation_id"]]
        self.assertEqual([(event["route"], event["sends"]) for event in authorized],
                         [(check.record["route"], check.record["sends"])])
        # The plan came before the page was read: none of its text, but its title (W5-I S3, E3: a tab's title is the
        # page's own words, so the plan declares page_text for it).
        [plan] = rig.cloud("plan")
        self.assertFalse(traces(plan.prompt, CANARY["page"]), plan.prompt)
        self.assertIn("Install notes", plan.prompt)
        self.assertDeclares(plan, "page_text")

    def test_command_output_is_sent_and_declared_when_cloud_command_output_is_on(self):
        """Approved data reaches the cloud: with cloud_command_output yes the check carries the output, declared as
        command_output. W5-S B2 moved this pin (towards sending less): it was "cat notes.txt", whose output is a
        project file's text and now needs cloud_files too (test_file_text_printed_by_a_command_needs_cloud_files);
        a listing prints no file's text, so "ls" of a project whose file names are the canary words stands for it."""
        rig = Rig(self, on=("cloud_command_output",), project=True)
        (rig.folder / "demo" / f"{CANARY['output'][0]}-{CANARY['output'][1]}.txt").write_text("x\n", encoding="utf-8")
        rig.answers["plan"] = plan_of("list my project", {"run": "ls"})
        rig.say("autopilot list my project")
        [check] = rig.cloud("check")
        self.assertCarries(check, "output")
        self.assertDeclares(check, "command_output")

    def test_file_text_printed_by_a_command_needs_cloud_files(self):
        """W5-S B2: "cat notes.txt" prints a project file, so with cloud_command_output yes and cloud_files no its
        output (the reply and the "last command" line of the next request) reaches no cloud provider, and no record
        declares files; the person still hears it."""
        rig = Rig(self, on=("cloud_command_output",), project=True)
        rig.answers["plan"] = plan_of("show my notes", {"run": "cat notes.txt"})
        said = rig.say("autopilot show my notes")
        self.assertIn(CANARY["output"][0], said)
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan", "check"])
        rig.answers["plan"] = plan_of("what windows are open", {"do": "what windows are open"})
        rig.say("autopilot what windows are open")
        self.assertNoTrace(rig, "output")
        for sent in rig.cloud():
            self.assertDeclares(sent, "files", declared=False)

    def test_project_files_are_sent_and_declared_when_cloud_files_is_on(self):
        """Approved data reaches the cloud: with cloud_files yes the check carries the file's text, declared as files,
        after the approve the step asks first (W5-I S5, docs/log.d/2026-11-28-scrubbed-logs.decisions.md E1)."""
        rig = Rig(self, on=("cloud_files",), project=True)
        rig.answers["plan"] = plan_of("read the file plans dot txt", {"do": "read the file plans dot txt"})
        asked = rig.say("autopilot read the file plans dot txt")
        self.assertIn("it reads project files", asked)
        self.assertEqual(rig.cloud("check"), [])
        rig.say("approve")
        [check] = rig.cloud("check")
        self.assertCarries(check, "files")
        self.assertDeclares(check, "files")

    def test_screen_text_is_sent_and_declared_when_cloud_screen_text_is_on(self):
        """Approved data reaches the cloud: with cloud_screen_text yes the plan's look at the front window carries its
        words, declared as screen_text."""
        rig = Rig(self, on=("cloud_screen_text",), pages={"Install notes": page(" ".join(CANARY["screen"]))})
        rig.answers["plan"] = plan_of("what windows are open", {"do": "what windows are open"})
        rig.say("autopilot what windows are open")
        [first] = rig.cloud("plan")
        self.assertCarries(first, "screen")
        self.assertDeclares(first, "screen_text")

    def test_a_page_summary_kept_before_the_plan_is_shown_and_declared_when_allowed(self):
        """Approved data reaches the cloud, an observation line: with cloud_page_text yes, the summary a cloud model wrote
        after "approve" is in the plan's look at the screen, and the plan's record declares page_text."""
        rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT})
        rig.answers["other"] = f"Order the {CANARY['page'][0]} parts first, then build the frame."
        self.assertTrue(rig.say("summarize this page").startswith("Say approve to send this page's title and text"))
        self.assertIn(CANARY["page"][0], rig.say("approve"))
        rig.answers["plan"] = plan_of("what windows are open", {"do": "what windows are open"})
        rig.say("autopilot what windows are open")
        [first] = rig.cloud("plan")
        self.assertCarries(first, "page")
        self.assertDeclares(first, "page_text")

    def test_a_barred_reply_stays_out_of_a_round_that_mixes_kinds(self):
        """Only approved data: one round reads the page (cloud_page_text yes) and prints a command's output
        (cloud_command_output no); the output never reaches the cloud and no record declares command_output."""
        rig = Rig(self, on=("cloud_page_text",), project=True, pages={"Install notes": PAGE_TEXT})
        rig.answers["plan"] = plan_of("show my notes and read this page", {"run": "cat notes.txt"},
                                      {"do": "read this page"})
        # W5-I S3 (E3): the tab's title is page text, so "cat" (not the person's word) asks first.
        self.assertIn("after reading page text", rig.say("autopilot show my notes and read this page"))
        rig.say("approve")
        self.assertTrue(rig.cloud("check"))
        self.assertNoTrace(rig, "output")
        for sent in rig.cloud():
            self.assertDeclares(sent, "command_output", declared=False)

    def test_an_allowed_reply_still_reaches_the_check_in_a_round_that_mixes_kinds(self):
        """Approved data is still sent (docs/AUTONOMY.md: "A step's result goes only when every kind of content it holds
        is allowed"): in the same mixed round, the page step's result holds only page text, which cloud_page_text yes
        allows, so the check is shown it and declares page_text, while the output stays here."""
        rig = Rig(self, on=("cloud_page_text",), project=True, pages={"Install notes": PAGE_TEXT})
        rig.answers["plan"] = plan_of("show my notes and read this page", {"run": "cat notes.txt"},
                                      {"do": "read this page"})
        # W5-I S3 (E3): the tab's title is page text, so "cat" (not the person's word) asks first.
        self.assertIn("after reading page text", rig.say("autopilot show my notes and read this page"))
        rig.say("approve")
        [check] = rig.cloud("check")
        self.assertCarries(check, "page")
        self.assertDeclares(check, "page_text")

    def test_the_persons_own_words_always_reach_the_check(self):
        """Approved data is still sent: the person's own words are always allowed ("Plans and checks: your goal and
        window titles always", docs/AUTONOMY.md). A private page that happens to repeat them (cloud_page_text no) is
        withheld, but the goal itself still reaches the check whole."""
        goal = "read this page about the solar panel installation guide"
        rig = Rig(self, pages={"Install notes": page(
            f"Welcome to the solar panel installation guide. Order the {' '.join(CANARY['page'])} parts first.")})
        rig.answers["plan"] = plan_of(goal, {"do": "read this page"})
        rig.say(f"autopilot {goal}")
        [check] = rig.cloud("check")
        self.assertNoTrace(rig, "page")
        self.assertIn(goal, check.prompt)


class LocalOnlyTests(PrivateTextTestCase):
    """Local-only operations do not transmit data."""

    def test_providers_local_sends_nothing_to_any_cloud_provider(self):
        """Local only: with "providers local" and every switch on, a plan that reads the page, runs a command and looks
        at the screen asks only the local model (which is shown the private text, on this computer), and every
        record of its requests names the local route."""
        rig = Rig(self, on=SWITCHES, providers="local", project=True,
                  pages={"Install notes": page(" ".join(CANARY["screen"] + CANARY["page"]))})
        rig.local_answers["plan"] = plan_of("show my notes and read this page", {"run": "cat notes.txt"},
                                            {"do": "read this page"})
        rig.local_answers["check"] = CHECKED
        said = rig.say("autopilot show my notes and read this page")
        # W5-S B1: the local model planned the command after reading the screen's words, and "cat" is not the
        # person's word, so it waits for approve first (tests/test_untrusted_steps.py); then the plan runs as before.
        self.assertIn("Say approve to run it", said)
        said = rig.say("approve")
        self.assertIn(EVERY_PART, said)
        self.assertEqual(rig.cloud(), [])
        self.assertEqual([sent.kind for sent in rig.locally()], ["plan", "check"])
        self.assertCarries(rig.locally("check")[0], "output")
        self.assertTrue(rig.attempted())
        self.assertEqual({event["route"] for event in rig.rounds() if event["event"] in {"authorized", "attempted"}},
                         {"local"})

    def test_local_routes_for_plans_and_checks_send_nothing_to_the_cloud(self):
        """Local only: "route plan local" and "route check local" keep the plan, a decision and the check on this
        computer, though the providers line names cloud providers and cloud_page_text is yes."""
        rig = Rig(self, on=("cloud_page_text",), routes=("route plan local", "route check local"),
                  pages={"Install notes": PAGE_TEXT})
        rig.local_answers["plan"] = plan_of("read this page then decide what to read", {"do": "read this page"},
                                            {"decide": "choose what to read next", "needs": ["s1"]})
        rig.local_answers["decide"] = decision({"do": "what windows are open"})
        rig.local_answers["check"] = CHECKED
        rig.say("autopilot read this page then decide what to read")
        self.assertEqual(rig.cloud(), [])
        self.assertEqual([sent.kind for sent in rig.locally()], ["plan", "decide", "check"])

    def test_a_local_plan_route_keeps_every_plan_and_decision_off_the_cloud(self):
        """Local only: with "route plan local" alone, plans and decisions never reach a cloud provider, whatever they
        hold; only the check, which has no route line, may (and it holds no private text)."""
        rig = Rig(self, routes=("route plan local",), pages={"Install notes": PAGE_TEXT})
        rig.local_answers["plan"] = plan_of("read this page then decide what to read", {"do": "read this page"},
                                            {"decide": "choose what to read next", "needs": ["s1"]})
        rig.local_answers["decide"] = decision({"do": "what windows are open"})
        rig.say("autopilot read this page then decide what to read")
        self.assertEqual([sent.kind for sent in rig.cloud()], ["check"])
        self.assertEqual([sent.kind for sent in rig.locally()], ["plan", "decide"])
        self.assertNoTrace(rig, "page")


class StopTests(PrivateTextTestCase):
    """Stop prevents subsequent provider attempts, and cancellation is reported as what it is."""

    def _stop_during(self, rig: Rig, kind: str, goal: str, outcome: Any = None,
                     stop: Callable[[], Any] | None = None) -> str:
        """Say ``goal`` on a thread of its own; while the first cloud request of ``kind`` is being answered, press Stop
        (``stop``, the window's Stop button by default); then the provider answers with ``outcome``."""
        entered, release = threading.Event(), threading.Event()

        def hold(sent: Sent) -> Any:
            if sent.kind == kind and not entered.is_set():
                entered.set()
                release.wait(10)
                return outcome
            return None

        rig.on_cloud = hold
        result: dict[str, str] = {}
        worker = threading.Thread(target=lambda: result.setdefault("said", rig.say(goal)), daemon=True)
        worker.start()
        self.assertTrue(entered.wait(10), f"no {kind} request was sent")
        (stop or rig.actor.halt)()
        release.set()
        worker.join(20)
        self.assertFalse(worker.is_alive(), "the goal did not end after Stop")
        return result["said"]

    def _cases(self) -> list[tuple[str, str, Any, dict[str, Any]]]:
        busy = urllib.error.HTTPError("https://alpha.invalid/v1/chat/completions", 503, "busy", {}, None)  # type: ignore[arg-type]
        thinking = {"model": "alpha-large", "choices": [{"message": {"content": "", "reasoning": "still thinking"},
                                                          "finish_reason": "length"}]}
        one = plan_of("read this page", {"do": "read this page"})
        two = plan_of("read this page then decide what to find", {"do": "read this page"},
                      {"decide": "choose which word to find on the page", "needs": ["s1"]})
        return [
            # (the request Stop comes during, what its provider then answers, the goal's plan)
            ("plan", "busy: the provider's next model would be asked", busy, one),
            ("plan", "reasoning cut short: the same model would be asked again", thinking, one),
            ("plan", "an answer", None, one),
            ("decide", "an answer", None, two),
            ("check", "an answer", None, one),
        ]

    def test_stop_during_a_providers_answer_asks_no_later_provider_model_or_retry(self):
        """Stop prevents subsequent provider attempts: Stop pressed while a provider answers the plan, a decision or the
        check: no later model of that provider, no other provider, no retry and no local model is asked; the effect
        log ends that request cancelled; any later request of the plan is refused, never attempted."""
        for kind, outcome_name, outcome, plan in self._cases():
            with self.subTest(during=kind, then=outcome_name):
                rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT})
                rig.answers["plan"] = plan
                rig.answers["decide"] = decision({"do": "what windows are open"})
                goal = plan["parts"][0]
                self._stop_during(rig, kind, f"autopilot {goal}", outcome)
                kinds = [sent.kind for sent in rig.sent]
                self.assertEqual(kinds[-1], kind, f"a provider was asked after Stop: {kinds}")
                self.assertEqual(kinds.count(kind), 1, kinds)
                self.assertEqual(rig.locally(), [])
                stopped = rig.sent[-1].record
                assert stopped is not None
                events = rig.requests()[str(stopped["correlation_id"])]
                self.assertEqual(events, ["requested", "authorized", "attempted", "cancelled"])
                [end] = [event for event in rig.rounds() if event["event"] == "cancelled"]
                self.assertIn(end["execution"], {"cancelled", "unknown"})  # it had started: never "not started"
                later = [event for event in rig.rounds() if int(event["seq"]) > int(end["seq"])]
                self.assertNotIn("attempted", [event["event"] for event in later])
                self.assertEqual({event["reason"] for event in later if event["event"] == "denied"} - {"stopped"}, set())

    def test_stop_during_a_providers_answer_says_what_stop_says(self):
        """Cancellation is reported as what it is: after Stop during a provider's answer (the plan, a decision or the
        check) the goal's reply says "Stopped.", Stop's own word (voice_os.consent.HALTED), and does not report the
        Stop as a failure of the model or of a step."""
        for kind, _outcome_name, outcome, plan in self._cases():
            if outcome is not None:
                continue
            with self.subTest(during=kind):
                rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT})
                rig.answers["plan"] = plan
                rig.answers["decide"] = decision({"do": "what windows are open"})
                spoken: list[str] = []
                said = self._stop_during(rig, kind, f"autopilot {plan['parts'][0]}",
                                         stop=lambda rig=rig, spoken=spoken: spoken.append(rig.say("stop")))
                self.assertEqual(spoken, [STOPPED])
                self.assertIn(STOPPED, said)
                for failure in ("could not plan", "could not answer", "Failed:"):
                    self.assertNotIn(failure, said)

    def test_after_stop_a_new_goal_is_authorised_afresh(self):
        """Authorisation stays bound to its own request: a Stop ends the plan it came in, not the next one; the next
        goal's requests (under the new token the window gives each utterance) are each authorised and sent."""
        rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT})
        rig.answers["plan"] = plan_of("read this page", {"do": "read this page"})
        self._stop_during(rig, "plan", "autopilot read this page")
        before = len(rig.attempted())
        rig.actor.use_cancel(CancelToken())
        rig.answers["plan"] = plan_of("what windows are open", {"do": "what windows are open"})
        said = rig.say("autopilot what windows are open")
        self.assertIn(EVERY_PART, said)
        fresh = rig.attempted()[before:]
        self.assertEqual(len(fresh), 2)
        self.assertEqual(len({event["correlation_id"] for event in fresh}), 2)
        for event in fresh:
            self.assertEqual(rig.requests()[str(event["correlation_id"])],
                             ["requested", "authorized", "attempted", "completed"])


class BindingTests(PrivateTextTestCase):
    """Authorisation remains bound to the correct request, and what is sent matches what the record declares."""

    def test_every_request_has_its_own_authorisation_and_declares_what_it_carries(self):
        """Bound to the request: in a plan with a decision (cloud_page_text yes) each provider request arrives after an
        attempted event of its own (one per request, each its own correlation and grant, after its own authorized
        with the same route and sends); the route names the model that received it, and it declares page_text exactly
        when it carries the page."""
        rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT})
        rig.answers["plan"] = plan_of("read this page then decide what to read", {"do": "read this page"},
                                      {"decide": "choose what to read next", "needs": ["s1"]})
        rig.answers["decide"] = decision({"do": "what windows are open"})
        rig.say("autopilot read this page then decide what to read")
        sent = rig.cloud()
        self.assertEqual([item.kind for item in sent], ["plan", "decide", "check"])
        records = [item.record for item in sent]
        self.assertTrue(all(record is not None for record in records))
        self.assertEqual(len({str(record["correlation_id"]) for record in records}), 3)  # type: ignore[index]
        self.assertEqual(len({str(record["grant_id"]) for record in records}), 3)  # type: ignore[index]
        self.assertEqual(len(rig.attempted()), 3)
        for item in sent:
            record = item.record
            assert record is not None
            with self.subTest(request=item.kind):
                events = rig.requests()[str(record["correlation_id"])]
                self.assertEqual(events, ["requested", "authorized", "attempted", "completed"])
                [authorized] = [event for event in rig.rounds() if event["event"] == "authorized"
                                and event["correlation_id"] == record["correlation_id"]]
                self.assertEqual((authorized["route"], authorized["sends"]), (record["route"], record["sends"]))
                self.assertIn(f"{item.model} at {LABELS[item.host]}", str(record["route"]).split(", "))
                # The page's title is page text too (W5-I S3, E3): the observation of every request shows it.
                carried = bool(traces(item.prompt, CANARY["page"])) or "Install notes" in item.prompt
                self.assertEqual("page_text" in str(record["sends"]).split(","), carried, item.prompt)
        self.assertFalse(traces(sent[0].prompt, CANARY["page"]))  # the plan came before the page was read

    def test_a_switch_turned_off_during_a_plan_applies_to_its_next_request(self):
        """Bound to the request: consent is decided for each request, never carried from an earlier one. The person
        turns cloud_page_text off while the plan is being made; the page is then read, and the check sends none of it
        and declares none."""
        rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT})
        rig.answers["plan"] = plan_of("read this page", {"do": "read this page"})

        def edit(sent: Sent) -> None:
            if sent.kind == "plan":
                rig.configure(on=())

        rig.on_cloud = edit
        rig.say("autopilot read this page")
        [check] = rig.cloud("check")
        self.assertNoTrace(rig, "page")
        self.assertDeclares(check, "page_text", declared=False)

    def test_providers_local_set_during_a_plan_keeps_the_rest_of_it_here(self):
        """Bound to the request: "providers local" written while the plan is being made applies to the next request at
        once; no cloud provider is asked after it, the check goes to the local model, and its record names the local
        route."""
        rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT})
        rig.answers["plan"] = plan_of("read this page", {"do": "read this page"})
        rig.local_answers["check"] = CHECKED

        def edit(sent: Sent) -> None:
            if sent.kind == "plan":
                rig.configure(on=("cloud_page_text",), providers="local")

        rig.on_cloud = edit
        rig.say("autopilot read this page")
        self.assertEqual([sent.kind for sent in rig.cloud()], ["plan"])
        [check] = rig.locally("check")
        assert check.record is not None
        self.assertEqual(check.record["route"], "local")

    def test_a_check_after_approve_declares_the_page_text_it_carries(self):
        """What is sent matches what the record declares, on the approval path: with cloud_page_text yes the check that
        follows an approved mid-plan step carries the selection the next step read, and its record must declare
        page_text."""
        rig = Rig(self, on=("cloud_page_text",), tabs=("Old tab", "Install notes"),
                  selected=" ".join(CANARY["selection"]))
        rig.answers["plan"] = plan_of("close this tab then read the selection",
                                      {"do": "close this tab"}, {"do": "read the selection", "needs": ["s1"]})
        rig.say("autopilot close this tab then read the selection")
        rig.say("approve")
        [check] = rig.cloud("check")
        self.assertCarries(check, "selection")  # allowed, so it is sent ...
        self.assertDeclares(check, "page_text")  # ... and declared


class FailureTests(PrivateTextTestCase):
    """Failure states read as what they are, in the reply and in the effect log."""

    def _failing(self) -> Rig:
        rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT})
        rig.answers["plan"] = plan_of("read this page", {"do": "read this page"})
        rig.on_cloud = lambda sent: urllib.error.HTTPError(  # type: ignore[arg-type]
            f"https://{sent.host}/v1/chat/completions", 500, "server error", {}, None)
        rig.local.problem = "The local model is not running."
        return rig

    def test_a_provider_error_is_said_as_the_providers_and_nothing_runs(self):
        """Failure reported as what it is, in the reply: every provider errs and the local model is not running; the
        reply says the plan could not be made and why, in each provider's words, and no step runs."""
        rig = self._failing()
        said = rig.say("autopilot read this page")
        self.assertTrue(said.startswith("I could not plan that"), said)
        for words in ("Alpha Cloud had an error, status 500", "Beta Cloud had an error, status 500",
                      "The local model is not running"):
            self.assertIn(words, said)
        self.assertEqual(rig.desk.keys, [])
        self.assertNotIn(CANARY["page"][0], said)  # the page was never read

    def test_a_provider_error_is_recorded_failed_not_completed(self):
        """Failure reported as what it is, in the effect log: the request no provider answered ends "failed" (it may
        have partly happened: it was sent), never "completed", which reads as done (RFC-01 C2: outcomes are what was
        proved)."""
        rig = self._failing()
        rig.say("autopilot read this page")
        [(correlation, events)] = rig.requests().items()
        outcome = authz.outcomes(rig.log.read())[0][correlation]
        self.assertEqual((events, outcome), (["requested", "authorized", "attempted", "failed"], "failed"))

    def test_a_send_that_cannot_be_recorded_is_refused_before_any_provider(self):
        """A refused request reads as what it is: when the attempted event cannot be made durable (the disk fails its
        fsync) no provider and no local model is asked, the reply gives C2's sentence, and the record ends failed,
        not started, for that reason."""

        def failing_sync(_descriptor: int) -> None:
            raise OSError(5, "Input/output error")

        rig = Rig(self, on=("cloud_page_text",), pages={"Install notes": PAGE_TEXT}, sync=failing_sync)
        rig.answers["plan"] = plan_of("read this page", {"do": "read this page"})
        said = rig.say("autopilot read this page")
        self.assertEqual(rig.sent, [])
        self.assertIn(UNRECORDED, said)
        self.assertNotIn(CANARY["page"][0], said)
        [(_correlation, events)] = rig.requests().items()
        self.assertEqual(events, ["requested", "authorized", "attempted", "failed"])
        [end] = [event for event in rig.rounds() if event["event"] == "failed"]
        self.assertEqual((end["reason"], end["execution"]), ("unrecorded", "not_started"))


if __name__ == "__main__":
    unittest.main()
