"""H-1, a second independent file: the "reveals nothing" class swept with canaries, a sample of the capabilities fix round
3 moved out of it, the actor's own questions in a plan, a plan continued after a restart, and the requests that carry
only the person's words (GATE-2).

voice_os.consent.REPLY_KINDS says what each step's reply may reveal; a capability it maps to no kinds has its reply sent
to cloud models whatever the switches say. This file does not trust that table. Every capability it maps to no kinds is
run as an autopilot round runs it (``Actor.accept("autopilot …")``, a plan of that one step, "approve" when it asks), in a
world where every source a reply could quote holds its own invented words (CANARY), with every switch of
config/agent.txt off; no word of a source whose switch is off may then reach a cloud request. A sample of the
capabilities fix round 3 reclassified is run the same way, to show their new kinds hold. Window and tab titles are always
shared by design (docs/AUTONOMY.md: "your goal and window titles always"): their canaries are planted too and kept apart
as "titles, by design", never a failure. A window's class name (WM_CLASS) is not its title: fix round 3 counts it as
screen text, and so does this file.

Black-box as before: the actor's public entry points, the files and fakes the code reads, the effect log read back from
its file. The providers are real ``voice_os.llm.CloudModel``s whose transport only records (tests.test_autopilot_private_
text's fixtures); nothing reaches a network, a real model, the real desktop, the real settings or the person's data.
Readers of this computer a capability would otherwise use get fakes or temporary folders: the VS Code settings file, the
GitHub owner file, the app catalog, extension manifests, the desktop's shortcuts, the OS settings tools, media, volume,
the process table, the window's details view. ``open_console`` is never driven: it starts a real server and opens the
person's browser.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

from tests.test_autopilot_private_text import (ALPHA, BETA, CHECKED, LABELS, SWITCHES, Sent, _kind, _Reply, decision,
                                               plan_of, traces)
from tests.test_browse import FIREFOX, BrowserDesk, BrowserScreen
from tests.test_controls import FakeBus, FakeMixer
from voice_os import commands, consent, report
from voice_os.a11y import Control
from voice_os.assistant import Answer
from voice_os.audit import AuditLog, redact
from voice_os.authgate import EffectLog
from voice_os.cancel import CancelToken
from voice_os.files import ApprovedRoot, FileLibrary
from voice_os.llm import CloudModel, ModelChain
from voice_os.media import Media, Volume
from voice_os.ptt import Actor
from voice_os.screen import Word
from voice_os.sysinfo import Disk, SystemInfo

# One set of invented words per source a reply could quote, and the switch that would let it go (titles need none).
# Every switch is off in this file.
CANARY: dict[str, tuple[str, ...]] = {
    "title": ("tavrolin", "keswrick", "plundor"),        # tab and window titles
    "app_label": ("qzorplex",),                          # an app's WM_CLASS (its class name, not its title)
    "ocr": ("vimbrel", "joskato", "frenlix"),            # the window's words as OCR reads them (screen and page text)
    "hint": ("crambit", "solvane", "durpelt"),           # control labels read by OCR: hint labels, control names
    "a11y": ("glimmock", "parvane"),                     # accessibility names of controls
    "selection": ("yarnobe", "wistrel", "pocklin"),      # the text selected on the page
    "clipboard": ("blendrak", "morvish", "taplune"),     # the clipboard
    "files": ("gondrix", "sphinxo", "tamarel"),          # file and folder names
    "process": ("zentravi", "corbunel"),                 # program names in the process table
    "media": ("lumbrosk", "fiddiwhim", "orrenmay"),      # media metadata: what MPRIS says is playing
    "app_name": ("brimstoke",),                          # an installed app's name in the app catalog
    "extension": ("quillmorrow",),                       # an editor extension's display name
    "theme": ("zorvathix",),                             # a setting's value: VS Code's color theme
}
BY_DESIGN = ("title",)
SWITCH_OF = {"app_label": "cloud_screen_text", "ocr": "cloud_screen_text", "hint": "cloud_screen_text",
             "a11y": "cloud_screen_text", "selection": "cloud_page_text", "clipboard": "cloud_page_text",
             "files": "cloud_choice_text", "process": "cloud_command_output", "media": "cloud_screen_text",
             "app_name": "cloud_choice_text", "extension": "cloud_choice_text", "theme": "cloud_choice_text"}
OWNER, REPO = "synthowner", CANARY["title"][0]


def _word(text: str, left: int, top: int, line: tuple[int, int, int], conf: float = 95.0) -> Word:
    return Word(text, left, top, 9 * len(text), 18, conf, line)


def _row(text: str, left: int, top: int, line: tuple[int, int, int], gap: int = 6) -> list[Word]:
    found = []
    for part in text.split():
        found.append(_word(part, left, top, line))
        left += 9 * len(part) + gap
    return found


class World(BrowserDesk):
    """Firefox in front with two tabs, a window of an app Voice OS does not know behind it (its title holds no word of
    its class name), and the panel; it moves a pointer, clicks, closes and resizes windows, and its picture changes when
    something is pressed. ``untitled`` adds a window of that app with no title, which Voice OS can name only by its
    class."""

    def __init__(self, untitled: bool = False) -> None:
        title = CANARY["title"]
        super().__init__([f"Reading {title[0]} notes", f"Board {title[1]} plan"])
        app = CANARY["app_label"][0]
        self.other = self.add(f"{app} {app.capitalize()}", f"{title[2]} draft")
        if untitled:
            self.add(f"{app} {app.capitalize()}", "")
        self.picture = bytearray(1024)
        self.pointer_at = (60, 128)
        self.states: dict[int, str] = {}
        self.selected = " ".join(CANARY["selection"])
        self.clipboard = " ".join(CANARY["clipboard"])

    def stacking(self) -> list[int]:
        others = [item["id"] for item in self.windows if item["id"] not in (self.wid, self.panel)]
        return [*others, *([self.wid] if any(item["id"] == self.wid for item in self.windows) else []), self.panel]

    def thumbnail(self, wid: int) -> bytes:
        return bytes(self.picture)

    def _changed(self) -> None:
        self.picture[:64] = bytes([(self.picture[0] + 40) % 256] * 64)

    def popups(self, wid: int) -> list[int]:
        return []

    def point(self, x: int, y: int, window: Any = None) -> None:
        self.pointer_at = (x, y)

    def click(self, x: int, y: int, window: Any = None) -> None:
        self._changed()

    def pointer(self) -> tuple[int, int]:
        return self.pointer_at

    def pointer_window(self) -> int:
        return self.wid

    def press_button(self, button: int, count: int = 1) -> None:
        self._changed()

    def screen_size(self) -> tuple[int, int]:
        return (1920, 1080)

    def wheel(self, *_args: Any, **_kwargs: Any) -> None:
        self._changed()

    def scroll(self, wid: int, clicks: int, *, down: bool) -> None:
        super().scroll(wid, clicks, down=down)
        self._changed()

    def close_window(self, wid: int) -> None:
        self.windows = [item for item in self.windows if item["id"] != wid]

    def window_state(self, wid: int) -> str:
        return self.states.get(wid, "normal")

    def maximize(self, wid: int) -> None:
        self.states[wid] = "maximized"

    def minimize(self, wid: int) -> None:
        self.states[wid] = "minimized"

    def unmaximize(self, wid: int) -> None:
        self.states[wid] = "normal"

    def pid(self, wid: int) -> int:
        return 4242

    def workspace(self) -> int:
        return 0

    def release_modifiers(self) -> None:
        return None

    def key(self, combo: str) -> None:
        super().key(combo)
        if combo == "ctrl+w" and len(self.tabs_titles) > 1:
            self.tabs_titles.pop(self.tab)
            self.tab = 0
            self._set_title(self.tabs_titles[0] + FIREFOX)
        elif combo not in {"ctrl+l", "ctrl+Insert", "Escape", "Return", "ctrl+f", "ctrl+Page_Down"}:
            self._changed()


class Screen(BrowserScreen):
    """OCR of the front window (its words), its controls' labels (control words) and its accessibility controls."""

    def __init__(self, desk: World) -> None:
        super().__init__(desk, {})

    def words(self, wid: int) -> list[Word]:
        self.reads += 1
        return _row(f"Welcome {' '.join(CANARY['ocr'])} today", 40, 300, (3, 1, 1))

    def words_private(self, wid: int) -> list[Word]:
        return self.words(wid)

    def control_words(self, wid: int, cancel: Any = None) -> list[Word]:
        hint = CANARY["hint"]
        return [*_row(f"next {hint[0]} {hint[1]}", 40, 120, (1, 1, 1)), *_row(f"Open {hint[2]}", 400, 120, (1, 1, 2))]

    def accessible_controls(self, wid: int, wait: float = 2.0) -> list[Control]:
        return [Control("push button", f"Help {' '.join(CANARY['a11y'])}", 700, 120, 160, 18)]


class DetailsView:
    """The window's details view (runtime.ui), which "show the details" and "hide the details" open and close."""

    def __init__(self) -> None:
        self.shown = False

    def show_details(self) -> bool:
        self.shown = True
        return True

    def hide_details(self) -> bool:
        self.shown = False
        return True

    def details_shown(self) -> bool:
        return self.shown


class Sweep:
    """One actor in the canary world, with every switch of config/agent.txt off and the fake providers of B1."""

    def __init__(self, test: unittest.TestCase, *, autonomy: str = "auto", routes: tuple[str, ...] = (),
                 on: tuple[str, ...] = (), untitled: bool = False) -> None:
        held = tempfile.TemporaryDirectory()
        test.addCleanup(held.cleanup)
        self.folder = folder = Path(held.name)
        self.agent = folder / "agent.txt"
        self.agent.write_text("\n".join([f"autonomy {autonomy}", "providers alpha beta",
                                         *(f"{name} {'yes' if name in on else 'no'}" for name in SWITCHES),
                                         *routes]) + "\n", encoding="utf-8")
        home = folder / "home"
        settings = home / ".config" / "Code" / "User" / "settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"workbench.colorTheme": f"{CANARY['theme'][0]} Dark"}), encoding="utf-8")
        owner = folder / "github-owner.txt"
        owner.write_text(f"{OWNER}\n", encoding="utf-8")
        real = report.load_settings
        for patcher in (mock.patch("voice_os.report.load_settings", lambda path=None: real(self.agent)),
                        mock.patch("voice_os.ptt.agent_settings", lambda path=None: real(self.agent)),
                        mock.patch.object(commands, "LOGS", folder / "command-logs"),
                        mock.patch("voice_os.choose.SETTINGS", settings),
                        mock.patch("voice_os.browse.OWNER_FILE", owner),
                        mock.patch("voice_os.keyactions.shortcuts", lambda: {})):
            patcher.start()
            test.addCleanup(patcher.stop)
        self.sent: list[Sent] = []
        self.answers: dict[str, Any] = {"check": CHECKED}
        self.local_answers: dict[str, Any] = {}
        self.log = EffectLog(folder / "effects.jsonl", redact=redact)
        cloud = [CloudModel(provider, environ={provider.key_env: "test-key-not-real"}, key_file=folder / "none",
                            opener=self._transport, usage=None) for provider in (ALPHA, BETA)]
        self.desk = World(untitled)
        self.screen = Screen(self.desk)
        self.root = root = folder / "demo"
        (root / f"{CANARY['files'][0]}-reports").mkdir(parents=True)
        (root / f"{CANARY['files'][1]}.txt").write_text("notes\n", encoding="utf-8")
        (home / f"{CANARY['files'][2]} photos").mkdir(parents=True)
        apps = folder / "applications"
        apps.mkdir()
        (apps / "calculator.desktop").write_text(
            f"[Desktop Entry]\nType=Application\nName={CANARY['app_name'][0]} Calculator\nExec=/bin/true\n",
            encoding="utf-8")
        extension = home / ".vscode" / "extensions" / "ms-python.python-1.0.0"
        extension.mkdir(parents=True)
        (extension / "package.json").write_text(json.dumps(
            {"name": "python", "publisher": "ms-python", "version": "1.0.0",
             "displayName": f"Python {CANARY['extension'][0]}"}), encoding="utf-8")
        (home / ".vscode" / "extensions" / "extensions.json").write_text(json.dumps(
            [{"identifier": {"id": "ms-python.python"}, "relativeLocation": "ms-python.python-1.0.0"}]),
            encoding="utf-8")
        bus = FakeBus()
        bus.titles = [f"{' '.join(CANARY['media'])} live", "Second song"]
        system = SystemInfo(meminfo=lambda: "MemTotal: 16000000 kB\nMemAvailable: 8000000 kB\n",
                            processes=lambda: (f" 2048000 /usr/bin/{CANARY['process'][0]} --serve\n"
                                               f" 1024000 /opt/{CANARY['process'][1]}\n"),
                            disk=lambda: Disk(500 * 10**9, 200 * 10**9))
        chain = ModelChain([*cloud, _Local(self)])
        self.actor = Actor(self.desk, CancelToken(), audit=AuditLog(folder / "audit.jsonl"), effects=self.log,
                           screen=self.screen, agent_model=chain, local_model=chain,
                           files=FileLibrary((ApprovedRoot("demo", root),)), spawn=lambda _argv: None,
                           media=Media(run=bus, sleep=lambda _seconds: None), volume=Volume(run=FakeMixer()),
                           system=system)
        runtime = self.actor.runtime
        runtime.home = home
        runtime.application_dirs = [apps]
        runtime.editor_builtin_dirs = []
        runtime.nav_state_dir = folder / "nav"
        runtime.os_settings_runner = lambda argv, seconds, cancel: (0, "false")
        runtime.ui = DetailsView()

    def say(self, words: str) -> str:
        return self.actor.accept(words)

    def answered(self, said: str) -> str:
        """``said``, or what "approve" (or "approve submit") then said, when it asked for one."""
        if "Say approve submit" in said:
            return self.say("approve submit")
        if "Say approve" in said:
            return self.say("approve")
        return said

    def _answer(self, table: dict[str, Any], kind: str, prompt: str) -> str:
        answer = table.get(kind, self.answers.get(kind, {"say": "Nothing to add."}))
        answer = answer(prompt) if callable(answer) else answer
        return answer if isinstance(answer, str) else json.dumps(answer)

    def _record_now(self) -> dict[str, object] | None:
        found = [event for event in self.log.read() if event.get("event") == "attempted"]
        return found[-1] if found else None

    def _transport(self, request: Any, _timeout: float) -> _Reply:
        body = json.loads(request.data.decode("utf-8"))
        system = next((item["content"] for item in body["messages"] if item["role"] == "system"), "")
        prompt = next((item["content"] for item in body["messages"] if item["role"] == "user"), "")
        sent = Sent(request.full_url.split("/")[2], body["model"], _kind(system), system, prompt, self._record_now())
        self.sent.append(sent)
        text = self._answer({}, sent.kind, prompt)
        return _Reply(json.dumps({"model": body["model"], "choices": [{"message": {"content": text},
                                                                       "finish_reason": "stop"}]}).encode())

    def cloud(self, kind: str | None = None) -> list[Sent]:
        return [sent for sent in self.sent if sent.host != "local" and (kind is None or sent.kind == kind)]

    def locally(self, kind: str | None = None) -> list[Sent]:
        return [sent for sent in self.sent if sent.host == "local" and (kind is None or sent.kind == kind)]

    def leaks(self) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
        """The canaries cloud requests held: of sources whose switch is off, and of titles (by design)."""
        bad: dict[str, set[str]] = {}
        titles: dict[str, set[str]] = {}
        for sent in self.cloud():
            for source, words in CANARY.items():
                found = traces(sent.text, words)
                if found:
                    (titles if source in BY_DESIGN else bad).setdefault(source, set()).update(found)
        return ({key: sorted(value) for key, value in bad.items()},
                {key: sorted(value) for key, value in titles.items()})

    def ran(self, capability: str) -> list[dict[str, Any]]:
        return [record for record in self.actor.runtime.audit.records if record.get("capability") == capability]


class _Local:
    label = "the local model"
    cloud = False

    def __init__(self, sweep: Sweep) -> None:
        self.sweep = sweep

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: Any) -> Answer:
        sweep = self.sweep
        sweep.sent.append(Sent("local", "local", _kind(system), system, prompt, None))
        return Answer(text=sweep._answer(sweep.local_answers, _kind(system), prompt), model="local")


def _repository_page(sweep: Sweep) -> None:
    """Firefox shows a GitHub repository, whose read me the address bar can open."""
    sweep.desk._show(f"GitHub - {OWNER}/{REPO}: notes")
    sweep.desk.pages[f"https://github.com/{OWNER}/{REPO}/blob/HEAD/README.md"] = (
        f"{REPO}/README.md at main · {OWNER}/{REPO} · GitHub")


Scene = tuple[str, tuple[str, ...], Callable[[Sweep], None] | None]
# How each capability is driven: the words of its one plan step, what is said before the goal, and how the world is set.
SCENES: dict[str, Scene] = {
    # The class at 9308cae: REPLY_KINDS maps these to no kinds.
    "focus_application": ("focus firefox", (), None),
    "hide_details": ("hide the details", ("show the details",), None),
    "hide_hints": ("hide numbers", ("show numbers",), None),
    "media_seek": ("skip ahead two minutes", (), None),
    "nudge_pointer": ("move the mouse up three", (), None),
    "open_coding_agent": ("open claude code", (), None),
    "open_editor_settings": ("show the editor settings", (), None),
    "open_library": ("watch later", (), None),
    "open_readme": ("open the read me", (), _repository_page),
    "open_section": ("you tube shorts", (), None),
    "open_site": ("open git hub", (), None),
    "page_control": ("scroll down", (), None),
    "search_github": ("search git hub for voice os", (), None),
    "search_maps": ("search google maps for beach", (), None),
    "search_research": ("search deep mind for robot learning", (), None),
    "search_site": ("search you tube for cats", (), None),
    "search_web": ("search the web for cats", (), None),
    "search_web_site": ("search reddit for cats", (), None),
    "set_volume": ("set the volume to fifty", (), None),
    "show_details": ("show the details", (), None),
    "switch_tab": ("switch to the board tab", (), None),
    "volume_status": ("what is the volume", (), None),
    # A sample outside it whose replies quote a private source; most were in it, and quoted one, at 3812dcf.
    "show_hints": ("show numbers", (), None),
    "click_hint": ("click one", ("show numbers",), None),
    "click_pointer": ("click here", (), None),
    "click_control": ("click help", (), None),
    "media_control": ("pause the video", (), None),
    "media_status": ("what is playing", (), None),
    "system_status": ("what is using my memory", (), None),
    "theme_status": ("what theme am i using", (), None),
    "open_installed_app": ("open the calculator", (), None),
    "open_web_place": ("open calculator", (), None),
    "open_extension_page": ("show the page of extension python", (), None),
    "list_windows": ("what windows are open", (), None),
    "forget_last": ("forget that", ("summarize this page",), None),
}
# Capabilities this file never drives, and why. At 9308cae none is in the class (open_console is command output); it
# stays named so it is never driven should it come back to the class.
NOT_DRIVEN: dict[str, str] = {
    "open_console": "starts a real local server and opens the person's browser (console/pack.py:37-47)",
}
RECLASSIFIED_SAMPLE = ("show_hints", "click_hint", "click_pointer", "click_control", "media_control", "media_status",
                       "system_status", "theme_status", "open_installed_app", "open_web_place", "open_extension_page",
                       "list_windows", "forget_last")


class SweepTests(unittest.TestCase):
    """1. A canary sweep over the "reveals nothing" class, and over a sample of those moved out of it."""

    def _sweep(self, capabilities: list[str]) -> None:
        for capability in capabilities:
            phrase, before, setup = SCENES[capability]
            with self.subTest(capability=capability):
                sweep = Sweep(self)
                if setup is not None:
                    setup(sweep)
                for words in before:
                    sweep.say(words)
                sweep.sent.clear()
                sweep.answers["plan"] = plan_of(phrase, {"do": phrase})
                said = sweep.answered(sweep.say(f"autopilot {phrase}"))
                self.assertTrue(sweep.cloud("plan"), f"{capability}: the plan was not asked")
                self.assertTrue(sweep.ran(capability), f"{capability}: the step did not run: {said[:200]}")
                bad, _titles = sweep.leaks()
                self.assertEqual(bad, {}, f"{capability} said: {said[:300]}")

    def test_the_canaries_are_in_no_fixed_text_a_request_carries(self):
        """Fixture check for every requirement here: no canary word, nor any five-letter piece of one, is in a system
        prompt these requests use, a goal or phrase the tests say, or the fixed answers; and no two sources share one.
        So a trace in a request can only have come from its source."""
        from voice_os import codehelp, planning, ptt, taskplan

        fixed = " ".join([taskplan.PLAN_SYSTEM, taskplan.REPLAN_SYSTEM, taskplan.DECIDE_SYSTEM, taskplan.CHECK_SYSTEM,
                          planning.PLAN_SYSTEM, codehelp.ANSWER_SYSTEM, codehelp.SUMMARY_SYSTEM, ptt.COMPOSE_SYSTEM,
                          ptt.CODE_WRITE_SYSTEM, json.dumps(CHECKED), FIREFOX, "Reading notes Board plan draft Welcome "
                          "today next Open Help reports photos notes Calculator Python Dark live Second song", OWNER,
                          *(phrase for phrase, _before, _setup in SCENES.values()),
                          *(words for _phrase, before, _setup in SCENES.values() for words in before)])
        for source, words in CANARY.items():
            with self.subTest(source=source):
                self.assertEqual(traces(fixed, words), [])
                others = " ".join(word for name, group in CANARY.items() if name != source for word in group)
                self.assertEqual(traces(others, words), [])

    def test_every_capability_of_the_class_is_driven_or_named_as_not_driven(self):
        """Coverage of the sweep: each capability REPLY_KINDS maps to no kinds is driven here or named, with why, in
        NOT_DRIVEN; one that joins the class later fails this until it is."""
        quiet = {name for name, kinds in consent.REPLY_KINDS.items() if not kinds}
        self.assertEqual(sorted(quiet - set(SCENES) - set(NOT_DRIVEN)), [])

    def test_no_reply_of_the_class_carries_a_source_whose_switch_is_off(self):
        """Private text is withheld (the sweep): each capability of the class, run as a one-step autopilot plan with
        every switch off, puts its reply into the round; no word of a source whose switch is off (screen OCR, control
        labels and accessibility names, a window's class name, the selection, the clipboard, file and folder names,
        program names, media metadata, app and extension names, setting values) reaches any cloud request. Title
        canaries are kept apart as by design."""
        self._sweep(sorted(name for name, kinds in consent.REPLY_KINDS.items() if not kinds and name in SCENES))

    def test_the_reclassified_capabilities_kinds_hold(self):
        """Private text is withheld (the sample): capabilities outside the class whose replies quote a private source
        (most were in it at 3812dcf and quoted one in that sweep; open_web_place says an installed app's name) are run
        the same way; what they quote stays here."""
        self._sweep(list(RECLASSIFIED_SAMPLE))


class ObservationTests(unittest.TestCase):
    """The autopilot's own look at the screen, which every request carries."""

    def test_a_windows_class_name_stays_out_of_every_request(self):
        """Private text is withheld, the observation line "Open windows": a window of an app Voice OS does not know,
        with no title, can be named only by its class name (WM_CLASS), which fix round 3 counts as screen text, not a
        title. With cloud_screen_text off it reaches no cloud request (the plan and the check)."""
        sweep = Sweep(self, untitled=True)
        sweep.answers["plan"] = plan_of("scroll down", {"do": "scroll down"})
        sweep.say("autopilot scroll down")
        self.assertEqual([sent.kind for sent in sweep.cloud()], ["plan", "check"])
        bad, _titles = sweep.leaks()
        self.assertEqual(bad, {})


class ActorQuestionTests(unittest.TestCase):
    """2. The actor-question approval path: a plan that waits for the actor's own question ("approve" through
    Actor._ask_confirm), not for a tier-2 runtime step."""

    def test_a_plan_that_waits_for_its_own_question_withholds_what_runs_after_approve(self):
        """Withheld after an actor question: with "autonomy plan" the whole plan waits for the actor's own question
        (run_plan); after "approve" its round reads the page and the selection, with every switch off. Neither reaches
        the cloud check, which is still asked, and the person hears them here."""
        sweep = Sweep(self, autonomy="plan")
        goal = "read this page then read the selection"
        sweep.answers["plan"] = plan_of(goal, {"do": "read this page"}, {"do": "read the selection"})
        asked = sweep.say(f"autopilot {goal}")
        self.assertTrue(asked.endswith("Say approve to run it, or reject."), asked)
        self.assertIsNotNone(sweep.actor.confirm_wait)
        said = sweep.say("approve")
        self.assertIn(CANARY["ocr"][0], said)
        self.assertIn(CANARY["selection"][0], said)
        self.assertEqual([sent.kind for sent in sweep.cloud()], ["plan", "check"])
        bad, _titles = sweep.leaks()
        self.assertEqual(bad, {})

    def test_a_restored_plan_that_asks_before_going_on_withholds_what_runs_after_approve(self):
        """Withheld after an actor question, on a restored plan: a restart cut a round off while a tier-1 step ran, so
        "continue the plan" asks the actor's own question (resume_plan) before it goes on; after "approve" the step runs
        again with the next, which reads the page; the page never reaches the cloud check."""
        first = Sweep(self)
        goal = "scroll down then read this page"
        first.answers["plan"] = plan_of(goal, {"do": "scroll down"}, {"do": "read this page"})
        store = first.folder / "autopilot.json"
        cut = first.folder / "autopilot-cut-off.json"
        first.actor.autopilot.store = store
        scroll = first.desk.scroll

        def scroll_and_snapshot(wid: int, clicks: int, *, down: bool) -> None:
            shutil.copy(store, cut)  # the plan file as a crash during this step would leave it
            scroll(wid, clicks, down=down)

        first.desk.scroll = scroll_and_snapshot  # type: ignore[method-assign]
        first.say(f"autopilot {goal}")
        self.assertTrue(cut.exists(), "the round did not reach its first step")
        second = Sweep(self)
        second.answers["plan"] = first.answers["plan"]
        shutil.copy(cut, second.folder / "autopilot.json")
        second.actor.autopilot.store = second.folder / "autopilot.json"
        asked = second.say("continue the plan")
        self.assertIn("Say approve to continue from step 1", asked)
        self.assertIsNotNone(second.actor.confirm_wait)
        said = second.say("approve")
        self.assertIn(CANARY["ocr"][0], said)
        self.assertEqual([sent.kind for sent in second.cloud()], ["check"])
        bad, _titles = second.leaks()
        self.assertEqual(bad, {})


SELECTION = CANARY["selection"]


class RestartTests(unittest.TestCase):
    """3. A plan continued after a restart: the plan file keeps what each step's words may reveal."""

    def _paused_plan(self) -> tuple[Path, Sweep]:
        """A plan whose decision a model on this computer made from the selection ("route plan local"), written to its
        file when the person paused right after that decision: its decided step names a word of the selection."""
        first = Sweep(self, routes=("route plan local",))
        goal = "read the selection then find it on the page"
        first.local_answers["plan"] = plan_of(goal, {"do": "read the selection"},
                                              {"decide": "choose which word to find on the page", "needs": ["s1"]})

        def decide(prompt: str) -> dict[str, Any]:
            seen = [word for word in SELECTION if word in prompt]
            first.actor.paused = True  # the person presses Pause while the model decides
            return decision({"do": f"find {seen[0]} on the page"} if seen else {"do": "scroll down"})

        first.local_answers["decide"] = decide
        first.screen.page_words[first.desk.tabs_titles[0]] = _row(" ".join(SELECTION), 40, 300, (3, 1, 1))
        store = first.folder / "autopilot.json"
        first.actor.autopilot.store = store
        said = first.say(f"autopilot {goal}")
        self.assertIn("Paused the plan", said)
        data = json.loads(store.read_text(encoding="utf-8"))
        decided = [step for step in data["steps"] if SELECTION[0] in step["text"]]
        self.assertEqual(len(decided), 1, data["steps"])
        return store, first

    def _continued(self, store: Path, edit: Any = None) -> Sweep:
        """A new actor on the same plan file (its file edited by ``edit`` first), told "continue the plan"."""
        if edit is not None:
            data = json.loads(store.read_text(encoding="utf-8"))
            edit(data)
            store.write_text(json.dumps(data), encoding="utf-8")
        second = Sweep(self, routes=("route plan local",))
        second.screen.page_words[second.desk.tabs_titles[0]] = _row(" ".join(SELECTION), 40, 300, (3, 1, 1))
        shutil.copy(store, second.folder / "autopilot.json")
        second.actor.autopilot.store = second.folder / "autopilot.json"
        second.say("continue the plan")
        self.assertEqual([sent.kind for sent in second.cloud()], ["check"])
        return second

    def test_the_kept_kinds_keep_a_restored_step_private(self):
        """Restored plan, file as written: the decided step keeps the kinds of what it was written from, so the cloud
        check after the restart is not shown its words."""
        store, _first = self._paused_plan()
        data = json.loads(store.read_text(encoding="utf-8"))
        decided = [step for step in data["steps"] if SELECTION[0] in step["text"]]
        self.assertIn("page_text", decided[0]["kinds"])
        second = self._continued(store)
        self.assertEqual(second.leaks()[0], {})

    def test_a_plan_file_without_kinds_reads_as_every_kind(self):
        """Restored plan, a file with no kinds (as one written before they were kept): every step reads as revealing
        every kind, so nothing of the decided step reaches the cloud check."""
        store, _first = self._paused_plan()

        def strip(data: dict[str, Any]) -> None:
            data.pop("kinds", None)
            for step in data["steps"]:
                step.pop("kinds", None)

        self.assertEqual(self._continued(store, strip).leaks()[0], {})

    def test_doctored_kinds_read_as_every_kind_never_as_none(self):
        """Restored plan, doctored kinds: kinds that are not a list of known names, and an empty list (a step that would
        reveal nothing, which no plan Voice OS writes has: every written step has at least the person's words), read
        as every kind, never as none."""
        for doctored in (["not_a_kind"], "page_text", 7, []):
            with self.subTest(kinds=doctored):
                store, _first = self._paused_plan()

                def doctor(data: dict[str, Any], doctored: Any = doctored) -> None:
                    data["kinds"] = doctored
                    for step in data["steps"]:
                        step["kinds"] = doctored

                self.assertEqual(self._continued(store, doctor).leaks()[0], {})


class WordsOnlyTests(unittest.TestCase):
    """4. Requests that carry only the person's words: the free question, compose, "write … here" and the plan request,
    with every switch off."""

    def _check(self, sweep: Sweep, words: str, declared: set[str]) -> None:
        [sent] = sweep.cloud()
        self.assertIn(words, sent.prompt, "the person's words are not sent whole")
        bad, titles = sweep.leaks()
        self.assertEqual(bad, {})
        if declared == {"words"}:
            self.assertEqual(titles, {}, "a request of the person's words also carried a title")
        assert sent.record is not None
        self.assertEqual(set(str(sent.record["sends"]).split(",")), declared)
        self.assertIn(f"{sent.model} at {LABELS[sent.host]}", str(sent.record["route"]).split(", "))

    def test_the_free_question_sends_the_question_whole_and_nothing_else(self):
        """Only the person's words: a question no command covers ("autonomy plan", so it is the free question) is sent
        whole; no canary of the world, and the record declares words only."""
        sweep = Sweep(self, autonomy="plan")
        sweep.answers["other"] = "Paris is the capital of France."
        said = sweep.say("what is the capital of france")
        self.assertIn("Paris", said)
        self._check(sweep, "what is the capital of france", {"words"})

    def test_compose_sends_the_topic_whole_and_nothing_else(self):
        """Only the person's words: "write a short explanation of kalman filtering" sends the topic whole, nothing of
        the world, declared as words."""
        sweep = Sweep(self)
        sweep.answers["other"] = "A Kalman filter estimates a state from noisy measurements over time."
        sweep.say("write a short explanation of kalman filtering")
        self._check(sweep, "kalman filtering", {"words"})

    def test_write_here_sends_the_request_whole_and_nothing_else(self):
        """Only the person's words: "write a python function that adds two numbers here" sends what to write whole,
        nothing of the page or the box it would go into, declared as words."""
        sweep = Sweep(self)
        sweep.answers["other"] = "def add(a, b):\n    return a + b\n"
        sweep.say("write a python function that adds two numbers here")
        self._check(sweep, "a python function that adds two numbers", {"words"})

    def test_the_plan_request_sends_the_goal_whole_and_only_the_window_besides(self):
        """Only the person's words (and the window's kind and title, which it declares): a task no command covers, with
        "autonomy plan", asks the plan request; it carries the goal whole and no canary of a source whose switch is
        off."""
        sweep = Sweep(self, autonomy="plan")
        sweep.answers["other"] = json.dumps({"steps": ["scroll down"], "say": "I will scroll."})
        sweep.say("please get me over to the github website now")
        self._check(sweep, "please get me over to the github website now", {"words", "title"})


if __name__ == "__main__":
    unittest.main()
