"""GATE-2 fix round 1 (review-gate2-consent.md): the consented model requests, made to meet Ahmad's conditions on E2-E6.

- H-1: every step's reply goes with what it reveals (consent.REPLY_KINDS, every capability named; an unnamed one counts
  as revealing every kind); an autopilot request leaves out, on a cloud route, each kept text a switch keeps here, and
  declares what it still carries, so the gateway's check sees what is really sent.

Fakes only: stand-in models and settings; no network.
"""

from __future__ import annotations

import unittest
from unittest import mock

from tests.test_authgate import _folder
from tests.test_browse import BrowserDesk
from tests.test_controls import _actor
from voice_os import authgate, authz, consent
from voice_os.assistant import Answer
from voice_os.installcap import browser_capabilities
from voice_os.report import AgentSettings
from tests.grants import with_grant


class Cloud:
    label, cloud = "fake-model at Fake Cloud", True

    def __init__(self) -> None:
        self.sent: list[tuple[str, frozenset[str]]] = []

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
        held = authgate.current()
        self.sent.append((prompt, held[0].sends if held else frozenset()))
        return Answer(text="ok", model=self.label)


def _settings(**switches: bool):
    return mock.patch("voice_os.report.load_settings", return_value=AgentSettings(**switches))


# Fix round 3 (the consent re-check 2's R2-1): each capability classed as revealing nothing, with where its reply is built
# and why it holds only fixed text, the step's own words (whose kinds the autopilot adds, consent.widened), window or tab
# titles and numbers code computes. A capability added to consent._CONFIRMS fails here until its reason is reviewed and
# written down; one whose reply comes to quote anything it read must leave the class.
REVEALS_NOTHING = {
    "focus_application": "registry.py:363-390 run_focus: fixed text; the app's label from the fixed APPS table (apps.py)",
    "hide_details": "orb.py:861-866 run_hide_details: fixed text (NO_WINDOW, orb.py:829)",
    "hide_hints": "hints.py:451-454 run_hide_hints: fixed text",
    "media_seek": "media.py:255-278 run_media_seek: fixed text, the seconds said, the player's position (a number)",
    "nudge_pointer": "keyactions.py:1255-1271 run_nudge_pointer: fixed text, the direction said, pixels computed",
    "open_coding_agent": "agents.py:74-113 run_open_agent: the agent's label from the fixed AGENTS table (agents.py:41-45)",
    "open_editor_settings": "editorext.py:955-984 run_open_settings: fixed text",
    "open_library": "registry.py:564-569 run_open_library: the fixed library_target label (sites.py:735-747); "
                    "open_https (sites.py:1932-1988): fixed text, that label, free memory in MB",
    "open_readme": "browse.py:402-415 run_open_readme: owner and repository parsed from the Firefox window title "
                   "(repo_from_title, browse.py:78-89)",
    "open_section": "registry.py:581-600 run_open_section: label and note from the fixed SECTIONS table (sites.py)",
    "open_site": "registry.py:405-409 run_open_site: site.label from SITES, built in code (sites.py:105-198)",
    "page_control": "pagecontrol.py:128-159 run_page_control: fixed text (_DONE, _STILL, pagecontrol.py:34-60)",
    "search_github": "registry.py:469-488 run_search_github: the kind from _GITHUB_TITLE and the query said",
    "search_maps": "registry.py:491-510 run_search_maps: the query said",
    "search_research": "research.py:106-122 run_search_research: the source label from SOURCES (research.py:32), the "
                       "query said",
    "search_site": "registry.py:513-537 run_search_site: the site's label (sites.py:719-731), the kind and query said",
    "search_web": "registry.py:434-455 run_search_web: the query said",
    "search_web_site": "webcatalog.py:417-439 run_search_web_site: site.label from CATALOG, the query said",
    "set_volume": "media.py:317-353 run_set_volume: fixed text, the percent parsed from wpctl (media.py:169-173)",
    "show_details": "orb.py:843-849 run_show_details: fixed text",
    "switch_tab": "browse.py:245-270 run_switch_tab: tab titles (page_name), the SITES label or the name said",
    "volume_status": "media.py:381-389 run_volume_status: fixed text, the percent from wpctl",
}


class RevealsNothingTests(unittest.TestCase):
    def test_every_capability_said_to_reveal_nothing_has_a_reviewed_reason(self):
        self.assertEqual(sorted(name for name, kinds in consent.REPLY_KINDS.items() if not kinds),
                         sorted(REVEALS_NOTHING))
        # The re-check's two, and others the audit found quoting what they read (fix round 3).
        for name, kind in (("show_hints", consent.SCREEN), ("click_hint", consent.SCREEN),
                           ("click_control", consent.PAGE), ("system_status", consent.OUTPUT),
                           ("open_project", consent.CHOICES), ("undo_change", consent.FILES),
                           ("open_web_place", consent.RESULTS), ("window_control", consent.SCREEN)):
            with self.subTest(capability=name):
                self.assertIn(kind, consent.REPLY_KINDS[name])
        self.assertEqual(consent.REPLY_KINDS["forget_last"], consent.ALL_KINDS)

    def test_the_label_click_number_n_read_off_the_screen_stays_here(self):
        import json

        from tests.test_hints import FakeOverlay, _setup, _words

        goal = "show numbers then click number 2"

        class Planner:
            label, cloud = "fake-model at Fake Cloud", True

            def __init__(self) -> None:
                self.answers = [json.dumps({"parts": [goal], "steps": [
                    {"id": "s1", "part": 1, "do": "show numbers"},
                    {"id": "s2", "part": 1, "do": "click number 2", "needs": ["s1"]}], "say": ""}),
                    json.dumps({"parts": [{"part": 1, "done": True, "why": "ok"}], "say": "Done."})]
                self.sent: list[tuple[frozenset[str], str]] = []

            def ready(self) -> str:
                return ""

            def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
                held = authgate.current()
                self.sent.append((held[0].sends if held else frozenset(), str(prompt)))
                return Answer(text=self.answers.pop(0) if self.answers else "{}", model=self.label)

        model = Planner()
        labels = [*_words("Jane Roe HIV results", 10, 5), *_words("Refill metformin", 300, 5)]
        desk, wid, actor = _setup(labels, overlay=FakeOverlay(), agent_model=model, title="patient-notes.txt - Mousepad")
        desk.on_click = lambda x, y: desk.windows[wid].update(title="Refill - Mousepad")  # the click shows
        with _settings():
            said = actor.accept(f"autopilot {goal}")
            if said.startswith("Say approve"):
                said = actor.accept("approve")
        self.assertIn("clicked number 2, refill metformin", said.casefold())  # said to the person, here
        self.assertEqual(len(model.sent), 2)  # the plan, and the check that follows the click
        leaked = [prompt for sends, prompt in model.sent if "metformin" in prompt.casefold()
                  and consent.SCREEN not in sends]
        self.assertEqual(leaked, [])


class DelegationTests(unittest.TestCase):
    """GATE-2 fix round 4 (the consent re-check 3's R3-1, its p22 sweep): a capability whose handler runs another
    capability's handler, directly or through helpers of its own module, says what that handler's reply says, so it
    carries at least that handler's kinds; capabilities that share one handler carry the same kinds."""

    @staticmethod
    def _runs() -> tuple[dict[str, object], dict[int, list[str]]]:
        import inspect

        from voice_os import packs
        from voice_os.installcap import browser_capabilities

        capabilities = {**packs.capabilities(), **browser_capabilities()}
        runs: dict[int, list[str]] = {}
        for name, capability in capabilities.items():
            run = getattr(capability, "run", None)
            if callable(run):
                runs.setdefault(id(inspect.unwrap(run)), []).append(name)
        return capabilities, runs

    # The delegations the walk finds that cannot run, each with why (GATE-3 step 0, the consent re-check 4's p25): a
    # pair here is excused from the narrower-kinds check only, and its own test shows it never runs.
    UNREACHED = {
        ("focus_application", "open_project"): "run_focus calls _recent_project_window(app, ctx) with may_open False, "
                                               "so open_repo_of_this_command (run_open_project) is never called",
    }
    DEPTH = 4

    @staticmethod
    def _delegates(run: object, runs: dict[int, list[str]], depth: int = 4) -> set[int]:
        """The other capabilities' handlers ``run`` calls, through any voice_os function up to ``depth`` calls deep
        (GATE-3 step 0, the consent re-check 4's R4-1): a name or a local or module import (``import … as`` included),
        a dotted module path, a capability table looked up and then ``.run``, and ``getattr`` or ``__getattribute__``
        with a literal name."""
        import ast
        import importlib
        import inspect
        import textwrap

        def imports(tree: ast.AST) -> dict[str, object]:
            found: dict[str, object] = {}
            for node in ast.walk(tree):
                try:
                    if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                        module = importlib.import_module(node.module)
                        for alias in node.names:
                            value = getattr(module, alias.name, None)
                            if value is None:
                                value = importlib.import_module(f"{node.module}.{alias.name}")
                            found[alias.asname or alias.name] = value
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            if alias.asname:
                                found[alias.asname] = importlib.import_module(alias.name)
                            else:
                                head = alias.name.split(".")[0]
                                importlib.import_module(alias.name)
                                found[head] = importlib.import_module(head)
                except ImportError:
                    continue
            return found

        def resolve(scope: dict[str, object], module: object, node: ast.expr) -> object:
            try:
                if isinstance(node, ast.Name):
                    return scope[node.id] if node.id in scope else getattr(module, node.id, None)
                if isinstance(node, ast.Attribute):
                    base = resolve(scope, module, node.value)
                    return None if base is None else getattr(base, node.attr, None)
                if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
                    base = resolve(scope, module, node.value)
                    return base.get(node.slice.value) if isinstance(base, dict) else None
                if isinstance(node, ast.Call) and len(node.args) >= 1 and isinstance(node.args[-1], ast.Constant) \
                        and isinstance(node.args[-1].value, str):
                    name = node.args[-1].value
                    if getattr(node.func, "id", "") == "getattr" and len(node.args) >= 2:
                        base = resolve(scope, module, node.args[0])
                        return None if base is None else getattr(base, name, None)
                    if isinstance(node.func, ast.Attribute) and node.func.attr == "__getattribute__":
                        base = resolve(scope, module, node.func.value)
                        return None if base is None else getattr(base, name, None)
            except Exception:
                return None
            return None

        first = inspect.unwrap(run)  # type: ignore[arg-type]
        seen, found, todo = {id(first)}, set(), [(first, 0)]
        while todo:
            function, level = todo.pop()
            try:
                tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
            except (OSError, TypeError, SyntaxError):
                continue
            module = inspect.getmodule(function)
            scope = imports(ast.parse(inspect.getsource(module))) if module is not None else {}
            scope.update(imports(tree))
            for call in ast.walk(tree):
                if not isinstance(call, ast.Call):
                    continue
                target = resolve(scope, module, call.func)
                if target is not None and not inspect.isfunction(target) and callable(getattr(target, "run", None)):
                    target = target.run  # a capability looked up, called as a whole
                if not inspect.isfunction(target):
                    continue
                target = inspect.unwrap(target)
                if id(target) in seen or not str(getattr(target, "__module__", "")).startswith("voice_os"):
                    continue
                seen.add(id(target))
                if id(target) in runs:
                    found.add(id(target))
                elif level + 1 < depth:
                    todo.append((target, level + 1))
        return found

    def test_a_capability_that_runs_another_s_handler_carries_at_least_its_kinds(self):
        capabilities, runs = self._runs()
        narrower, seen = [], []
        for name, capability in sorted(capabilities.items()):
            run = getattr(capability, "run", None)
            if not callable(run):
                continue
            mine = consent.REPLY_KINDS.get(name, consent.ALL_KINDS)
            for target in self._delegates(run, runs, self.DEPTH):
                for other in runs[target]:
                    seen.append((name, other))
                    if not consent.REPLY_KINDS.get(other, consent.ALL_KINDS) <= mine \
                            and (name, other) not in self.UNREACHED:
                        narrower.append((name, other))
        self.assertEqual(narrower, [])
        self.assertLessEqual(set(self.UNREACHED), set(seen))  # an excused pair the walk no longer finds is taken off
        self.assertIn(("summarize_it", "summarize_page"), seen)  # the sweep sees the delegation it was made for
        for names in runs.values():
            with self.subTest(shared=names):
                self.assertEqual(len({consent.REPLY_KINDS.get(name, consent.ALL_KINDS) for name in names}), 1)
        self.assertEqual(consent.REPLY_KINDS["summarize_it"], consent.REPLY_KINDS["summarize_page"])

    def test_the_walk_finds_a_delegation_in_every_shape_the_re_check_named(self):
        # GATE-3 step 0 (the consent re-check 4's R4-1, its p24 shapes): a handler that runs read_page's handler is
        # found in each of the eight shapes, the five the walk missed included; and the walk ends at its depth.
        import importlib.util
        import sys
        import tempfile
        import textwrap
        from pathlib import Path

        from voice_os import browse

        _capabilities, runs = self._runs()
        target = id(browse.run_read_page)
        shapes = {
            "local from-import": "from voice_os.browse import run_read_page\n    return run_read_page(arguments, ctx)",
            "module attribute": "from voice_os import browse\n    return browse.run_read_page(arguments, ctx)",
            "same-module helper": "return _helper(arguments, ctx)",
            "import as": "import voice_os.browse as page\n    return page.run_read_page(arguments, ctx)",
            "dotted path": "import voice_os.browse\n    return voice_os.browse.run_read_page(arguments, ctx)",
            "other-module helper": "from voice_os import gate3_mutant_helper\n"
                                   "    return gate3_mutant_helper.read(arguments, ctx)",
            "registry lookup": "from voice_os.registry import CAPABILITIES\n"
                               "    return CAPABILITIES['read_page'].run(arguments, ctx)",
            "getattr": "from voice_os import browse\n    return getattr(browse, 'run_read_page')(arguments, ctx)",
            "__getattribute__": "from voice_os import browse\n"
                                "    return browse.__getattribute__('run_read_page')(arguments, ctx)",
        }
        helper = "def read(arguments, ctx):\n    from voice_os.browse import run_read_page\n" \
                 "    return run_read_page(arguments, ctx)\n"
        source = "".join(f"def shape_{index}(arguments, ctx):\n    {body}\n\n\n" for index, body in
                         enumerate(shapes.values()))
        source += "def _helper(arguments, ctx):\n    from voice_os.browse import run_read_page\n" \
                  "    return run_read_page(arguments, ctx)\n"
        made: list[str] = []
        try:
            with tempfile.TemporaryDirectory() as folder:
                for name, text in (("gate3_mutant_helper", helper), ("gate3_mutants", source)):
                    path = Path(folder) / f"{name}.py"
                    path.write_text(textwrap.dedent(text), encoding="utf-8")
                    spec = importlib.util.spec_from_file_location(f"voice_os.{name}", path)
                    assert spec is not None and spec.loader is not None
                    module = importlib.util.module_from_spec(spec)
                    sys.modules[spec.name] = module
                    made.append(spec.name)
                    spec.loader.exec_module(module)
                    import voice_os

                    setattr(voice_os, name, module)
                mutants = sys.modules["voice_os.gate3_mutants"]
                for index, shape in enumerate(shapes):
                    with self.subTest(shape=shape):
                        self.assertIn(target, self._delegates(getattr(mutants, f"shape_{index}"), runs), shape)
        finally:
            import voice_os

            for name in made:
                sys.modules.pop(name, None)
                if hasattr(voice_os, name.rpartition(".")[2]):
                    delattr(voice_os, name.rpartition(".")[2])

    def test_a_pair_excused_as_unreached_never_runs(self):
        # GATE-3 step 0: the widened walk finds focus_application -> open_project (the re-check 4's p25); run_focus
        # never reaches run_open_project, since _recent_project_window gets may_open False.
        from types import SimpleNamespace

        from voice_os import registry

        self.assertEqual(set(self.UNREACHED), {("focus_application", "open_project")})
        ctx = SimpleNamespace(desktop=None, cancel=None, spawn=None)
        with mock.patch.object(registry, "window_for_recent_repo", return_value=None), \
                mock.patch.object(registry, "open_repo_of_this_command", side_effect=AssertionError("opened")), \
                mock.patch.object(registry, "focus_or_launch", return_value="Visual Studio Code is open."):
            self.assertEqual(registry.run_focus({"app": "vscode"}, ctx), "Visual Studio Code is open.")


class ReplyKindsTests(unittest.TestCase):
    def test_every_registered_and_pack_capability_says_what_its_reply_reveals(self):
        self.assertEqual(sorted(set(browser_capabilities()) - set(consent.REPLY_KINDS)), [])
        self.assertEqual(consent.reply_kinds(["a_capability_nobody_named"]), consent.ALL_KINDS)
        self.assertEqual(consent.reply_kinds(["read_page"]), frozenset({consent.PAGE}))

    def test_a_reply_a_switch_keeps_here_is_left_out_and_one_it_allows_is_declared(self):
        cases = ((consent.PAGE, "cloud_page_text", "The patient record lists a diagnosis of type two diabetes."),
                 (consent.SCREEN, "cloud_screen_text", "It reads: account number 1234 5678 on the bank statement."),
                 (consent.OUTPUT, "cloud_command_output", "ERROR: password rejected for user ahmad on host lab."),
                 (consent.CHOICES, "cloud_choice_text", "Found 3 folders: taxes 2025, medical letters, private notes."))
        for kind, switch, reply in cases:
            for allowed in (False, True):
                with self.subTest(kind=kind, allowed=allowed):
                    actor = _actor(BrowserDesk(["GitHub"]),
                                   effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                    consent.disclose(actor, reply, {kind})
                    model = Cloud()
                    # Fix round 2: the request is built from parts, the reply kept with its kinds.
                    with _settings(**{switch: allowed}):
                        consent.gated(actor, model, "autopilot_round", None).ask(consent.Prompt([
                            consent.own("What Voice OS said so far:\n<data>\n[cut] "), consent.Part(reply[3:], {kind}),
                            consent.own("\n</data>")]))
                    (prompt, sends), = model.sent
                    if allowed:
                        self.assertIn(reply[3:], prompt)
                        self.assertIn(kind, sends)
                    else:
                        self.assertIn(consent.PRIVATE, prompt)
                        for word in reply.split()[2:]:
                            if len(word) > 3:
                                self.assertNotIn(word, prompt.replace(consent.PRIVATE, ""), word)
                        self.assertNotIn(kind, sends)

    def test_a_part_that_holds_a_kept_text_it_does_not_claim_is_declared_and_refused(self):
        # Fix round 2: string matching is only the second check; it never decides what is included, but a part that
        # holds a kept text of kinds it does not claim declares them, so the gateway refuses the request (BC-11).
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        consent.disclose(actor, "It reads: account number 1234 5678 on the bank statement.", {consent.SCREEN})
        model = Cloud()
        with _settings():
            answer = consent.gated(actor, model, "autopilot_round", None).ask(consent.Prompt([
                consent.own("It reads: account number 1234 5678 on the bank statement.")]))
        self.assertEqual(model.sent, [])
        self.assertEqual(answer.problem, "config/agent.txt does not let screen text go to cloud models, so I sent "
                                         "nothing.")


class _Resp:
    def __init__(self, text: str) -> None:
        import json

        self.body = json.dumps({"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}).encode()

    def __enter__(self) -> _Resp:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False

    def read(self) -> bytes:
        return self.body


class StopTests(unittest.TestCase):
    """H-2: after Stop no provider, no provider's next model and no retry is asked; the reply is "Stopped." and the
    action reads cancelled."""

    def _chain(self, actor, first, second):
        from pathlib import Path

        from voice_os.llm import PROVIDERS, CloudModel, ModelChain

        by = {provider.name: provider for provider in PROVIDERS}
        env = {"GROQ_API_KEY": "k1", "GEMINI_API_KEY": "k2"}
        return ModelChain([CloudModel(by["groq"], environ=env, key_file=Path("/nonexistent"), opener=first, usage=None),
                           CloudModel(by["gemini"], environ=env, key_file=Path("/nonexistent"), opener=second,
                                      usage=None)])

    def test_stop_while_a_provider_is_asked_ends_the_chain_for_each_sender(self):
        for sender in ("answer_question", "autopilot_round"):
            with self.subTest(sender=sender):
                actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                after: list[str] = []

                def first(_request: object, timeout: float, actor=actor) -> _Resp:
                    actor.halt()
                    raise TimeoutError("timed out")

                def second(_request: object, timeout: float, after=after) -> _Resp:
                    after.append("gemini")
                    return _Resp("An answer.")

                chain = self._chain(actor, first, second)
                with _settings():
                    if sender == "answer_question":
                        actor.runtime.local_model = chain
                        said = actor._answer("what is the population of lyon")
                    else:
                        said = consent.unanswered(consent.gated(actor, chain, sender, None).ask("open github").problem)
                self.assertEqual((after, said), ([], "Stopped."))
                ends = [event["event"] for event in actor.gateway.effects.events if event["capability"] == sender]
                self.assertEqual(ends[-1], "cancelled")

    @with_grant("cloud_send")
    def test_a_runtime_send_is_bounded_by_its_step_s_token(self):
        from types import SimpleNamespace

        from voice_os import codehelp
        from voice_os.cancel import Cancelled, CancelToken

        token = CancelToken()
        asked: list[str] = []

        def first(_request: object, timeout: float) -> _Resp:
            token.cancel()
            raise TimeoutError("timed out")

        def second(_request: object, timeout: float) -> _Resp:
            asked.append("gemini")
            return _Resp("An answer.")

        model = codehelp._stoppable(self._chain(None, first, second), SimpleNamespace(cancel=token, capabilities={}))
        with self.assertRaises(Cancelled):
            model.ask("summarize this page")
        self.assertEqual(asked, [])



class SettingsNowTests(unittest.TestCase):
    """H-3, L-2, L-4, I-3, I-5: config/agent.txt is the consent, read when each request is decided."""

    def _groq(self, sent: list[str]):
        from pathlib import Path

        from voice_os.llm import PROVIDERS, CloudModel, ModelChain

        by = {provider.name: provider for provider in PROVIDERS}

        def groq(_request: object, timeout: float) -> _Resp:
            sent.append("groq")
            return _Resp("A cloud answer.")

        return ModelChain([CloudModel(by["groq"], environ={"GROQ_API_KEY": "k"}, key_file=Path("/nonexistent"),
                                      opener=groq, usage=None)])

    def test_the_providers_and_route_lines_as_they_read_now_decide_where_a_request_goes(self):
        # The reviewer's P4: the chain built at start reaches Groq; the file now says "providers local" and
        # "route plan local". The free question and the plan request are answered here; nothing leaves.
        from voice_os.llm import ModelChain

        class Local:
            label, cloud = "the local model", False

            def ready(self) -> str:
                return ""

            def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
                return Answer(text="A local answer.")

        for now in (AgentSettings(providers=("local",), routes=(("plan", ("local",)),)),
                    AgentSettings(providers=("gemini", "openrouter"))):
            with self.subTest(now=now):
                sent: list[str] = []
                groq = self._groq(sent).models[0]
                brain = ModelChain([groq, Local()], routes={"plan": [groq, Local()]})
                actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                actor.runtime.local_model = actor.runtime.agent_model = brain
                with mock.patch("voice_os.report.load_settings", return_value=now):
                    self.assertEqual(consent.decide(brain, "", {"words"}).route, "local")
                    said = actor._answer("what is the population of lyon")
                    plan = consent.gated(actor, brain, "plan_request", (consent.WORDS, consent.TITLE)).for_purpose(
                        "plan").ask("Request: x")
                self.assertEqual((said, plan.text, sent), ("A local answer.", "A local answer.", []))
        # A route line that leaves a provider out narrows that purpose only.
        sent = []
        groq = self._groq(sent).models[0]
        brain = ModelChain([groq, Local()], routes={"plan": [groq, Local()]})
        with mock.patch("voice_os.report.load_settings",
                        return_value=AgentSettings(routes=(("plan", ("gemini",)), ("code", ("groq",))))):
            self.assertEqual(consent.decide(brain, "plan", {"words"}).route, "local")
            self.assertEqual(consent.decide(brain, "change", {"words"}).route, "openai/gpt-oss-120b at Groq")

    def test_with_nothing_left_to_ask_the_reply_is_the_one_for_no_model(self):
        for now in (AgentSettings(providers=("local",)), AgentSettings(providers=("gemini",)),
                    AgentSettings(routes=(("plan", ("local",)),))):
            with self.subTest(now=now):
                actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                sent: list[str] = []
                actor.runtime.local_model = self._groq(sent)
                with mock.patch("voice_os.report.load_settings", return_value=now):
                    gated = consent.gated(actor, actor.runtime.local_model, "plan_request").for_purpose("plan")
                    self.assertEqual(gated.ready(), consent.NOTHING_READY)
                    said = gated.ask("x")
                    if now.routes:
                        free = ""
                    else:
                        free = actor._answer("what is the population of lyon")
                self.assertEqual((sent, said.problem), ([], consent.NOTHING_READY))
                if free:
                    self.assertEqual(free, "No command does that, and answering questions needs a language model: "
                                           "no local model is set up.")
                self.assertEqual([(event["event"], event.get("reason")) for event in actor.gateway.effects.events
                                  if event["capability"] == "plan_request"][-1], ("denied", "released"))

    def test_a_send_whose_provider_left_the_file_after_the_decision_sends_nothing(self):
        from voice_os.llm import ROUTE_CHANGED

        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        sent: list[str] = []
        chain = self._groq(sent)
        now = {"settings": AgentSettings(providers=("groq",))}
        decide = actor.gateway.consent

        def edited_after(*args: object, **kwargs: object) -> object:
            decided = decide(*args, **kwargs)  # type: ignore[arg-type]
            now["settings"] = AgentSettings(providers=("local",))  # the file edited between the decision and the send
            return decided

        with mock.patch("voice_os.report.load_settings", side_effect=lambda *_a, **_k: now["settings"]), \
                mock.patch.object(actor.gateway, "consent", side_effect=edited_after):
            said = consent.gated(actor, chain, "answer_question").ask("what is the population of lyon")
        self.assertEqual((sent, said.problem), ([], ROUTE_CHANGED))
        self.assertEqual(actor.gateway.effects.events[-1]["reason"], "changed")

    def test_a_file_that_cannot_stand_as_consent_sends_nothing(self):
        import tempfile
        from pathlib import Path

        from voice_os.report import CLOSED, load_settings

        folder = Path(tempfile.mkdtemp())
        path = folder / "agent.txt"
        # Fix round 2 (for Ahmad to confirm): a missing file consents to nothing, as an unreadable one.
        self.assertEqual(load_settings(folder / "missing.txt"), CLOSED)
        for text, switch in (("cloud_page_text no.\n", "cloud_page_text"), ("cloud_command_output 0\n",
                                                                           "cloud_command_output"),
                             ("cloud_files = no\n", "cloud_files"), ("cloud_page_text\n", "cloud_page_text")):
            with self.subTest(text=text):
                path.write_text(text)
                self.assertFalse(getattr(load_settings(path), switch))
        path.write_text("providers\n")
        self.assertEqual(load_settings(path).providers, ("local",))
        path.write_text("cloud_page_text yes\nproviders groq\n")
        self.assertEqual((load_settings(path).cloud_page_text, load_settings(path).providers), (True, ("groq",)))
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("denied")):
            self.assertEqual(load_settings(path), CLOSED)
        sent: list[str] = []
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        actor.runtime.local_model = self._groq(sent)
        with mock.patch("voice_os.report.load_settings", return_value=CLOSED):
            actor._answer("what is the population of lyon")
        self.assertEqual(sent, [])

    def test_explain_with_claude_and_the_routed_file_capabilities_follow_cloud_files_now(self):
        from types import SimpleNamespace

        from voice_os import assistant, registry

        asked: list[str] = []
        ctx = SimpleNamespace(assistant=SimpleNamespace(ask=lambda *_a, **_k: asked.append("claude")),
                              local_model=self._groq([]))
        for allowed, route in ((False, "local"), (True, "openai/gpt-oss-120b at Groq")):
            with self.subTest(cloud_files=allowed), _settings(cloud_files=allowed):
                arguments: dict[str, str] = {}
                registry._route_binder("explain_file")(arguments, ctx)
                self.assertEqual(arguments["route"], route)
        refused = "config/agent.txt does not let project files go to cloud models, so I sent nothing."  # BC-11
        with _settings(cloud_files=False):
            self.assertEqual(registry.CAPABILITIES["explain_with_claude"].bind({}, ctx), refused)  # before approve
            self.assertEqual(assistant.run_explain_with_claude({}, ctx), refused)  # and when it runs
        with _settings(cloud_files=True):
            self.assertEqual(registry.CAPABILITIES["explain_with_claude"].bind({}, ctx), "")
        self.assertEqual(asked, [])
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        with _settings(cloud_files=False):
            self.assertEqual(actor.accept("ask claude to explain the architecture"), refused)
        self.assertIsNone(actor.gateway.waiting())  # nothing was asked

    def test_the_local_route_never_picks_a_model_ollama_serves_from_its_cloud(self):
        from voice_os.models import ModelManager

        tags = {"models": [
            {"name": "gpt-oss:120b-cloud", "size": 384, "details": {"family": "gptoss"}},
            {"name": "deepseek-v3.1:cloud", "size": 384, "details": {"family": "deepseek"}},
            {"name": "kimi-k2", "size": 400, "remote_host": "https://ollama.com:443", "details": {"family": "kimi"}},
            {"name": "qwen3:4b", "size": 2_500_000_000, "details": {"family": "qwen3"}}]}

        def fetch(_url: str, path: str, _body: object, _timeout: float) -> dict[str, object]:
            return tags if path == "/api/tags" else {"models": []}

        for wanted in ("gpt-oss:120b-cloud", "deepseek-v3.1:cloud", "kimi-k2", ""):
            with self.subTest(wanted=wanted):
                manager = ModelManager(lambda wanted=wanted: (wanted, "http://127.0.0.1:11434"), lambda: 64_000, fetch,
                                       metrics=None)
                self.assertEqual(manager.choose().model, "qwen3:4b")
        alone = {"models": tags["models"][:3]}
        manager = ModelManager(lambda: ("", "http://127.0.0.1:11434"), lambda: 64_000,
                               lambda _u, path, _b, _t: alone if path == "/api/tags" else {"models": []}, metrics=None)
        self.assertEqual(manager.choose().model, "")



ROUTE = "fake-model at Fake Cloud"
# Where a model is asked (``.ask(`` on a model, by module and function), each with what decided the request (the consent
# review's M-1: a model asked directly is decided by nothing until GATE-3's guard, require("cloud_send") at the send).
# Fix round 2 (the consent re-check's N-5): each function's call sites are counted (``ASK_SITES``), so a second ask inside
# a listed function fails too; ``getattr(…, "ask")`` and an ask taken as a value (a bound-method alias) are refused; and
# the sends below ``.ask`` (a cloud model's HTTP request, the Claude SDK's) are pinned by call site (``LOW_SENDS``).
MODEL_ASKS = {
    ("assistant", "_explain"): "routed step (explain_architecture, explain_with_claude): its tier, approve, bound route",
    ("autopilot", "Autopilot.plan"): "the actor's consent.Gated (autopilot_round)",
    ("autopilot", "Autopilot._replan"): "the actor's consent.Gated (autopilot_round)",
    ("autopilot", "Autopilot._check_outcome"): "the actor's consent.Gated (autopilot_round)",
    ("autopilot", "Autopilot._decide"): "the actor's consent.Gated (autopilot_round)",
    ("awareness", "run_describe_screen"): "routed step (describe_screen)",
    ("codehelp", "run_explain_failures"): "routed step (explain_failures)",
    ("codehelp", "run_summarize_page"): "I-1 send (summarize_page): sends_binder's route and approve",
    ("codehelp", "run_explain_file"): "routed step (explain_file)",
    ("consent", "Gated.ask"): "the consent decision itself, inside Gateway.executing",
    ("fixes", "run_propose_fix"): "routed step (propose_fix)",
    ("llm", "ModelChain.ask"): "a chain's members, inside the send its caller decided",
    ("options", "choose"): "I-1 send (choose_option, open_best, find_folder, open_folder_for)",
    ("patches", "run_propose_change"): "routed step (propose_change)",
    ("planning", "plan_request"): "the actor's consent.Gated (plan_request)",
    ("ptt", "Actor._write_into"): "consent.Gated (write_text)",
    ("ptt", "Actor._compose"): "consent.Gated (compose_text)",
    ("ptt", "Actor._answer"): "consent.Gated (answer_question)",
    ("rewrite", "rewriter.rewrite"): "the writer's revision: its route bound and asked (Writer.propose_revision)",
    ("testgen", "run_propose_tests"): "routed step (propose_tests)",
}
# Functions with more than one call site; every other listed function has one.
ASK_SITES = {("assistant", "_explain"): 2,  # Claude with the step's token (N-4), any other model without
             ("llm", "ModelChain.ask"): 2, ("options", "choose"): 2}
# Fix round 3 (N-5's residual): every key is the module's path under src/voice_os ("studio/report", not "report"), and
# these sends are pinned too: the Claude SDK's messages.create and messages.stream, a cloud model's _ask_model and
# _ask_prompt, and every direct urlopen (a model's HTTP request, and the network reads that are no model's).
LOW_SENDS = {
    # the Claude SDK's send, inside the step's decided route: since GATE-3 through the guarded assistant._create
    ("assistant", "_create", "messages.create"): 1,
    ("llm", "CloudModel.ask", "_ask_model"): 2,  # a provider's model, then its fallback model
    ("llm", "CloudModel._ask_model", "_ask_model"): 1,  # its one retry with fewer tokens
    ("llm", "CloudModel._ask_model", "_ask_prompt"): 1,  # the one request a model's ask makes
    ("llm", "_open", "urlopen"): 1,  # a cloud model's HTTP request
    ("amo", "search", "urlopen"): 1,  # the add-on lookup (E1, BC-8: a runtime decision of its own)
    ("models", "http_fetch", "urlopen"): 1,  # a model file's download, asked by the person
    ("webresults", "fetch_text", "urlopen"): 1,  # a results page, unless page_fetch no
    # GATE-3 step 0: the request a cloud model's own two senders make, and the console's loopback client.
    ("llm", "CloudModel._ask_model", "opener"): 1,  # the provider's chat request, inside require("cloud_send")
    ("llm", "CloudModel._ask_prompt", "opener"): 1,  # a prompt-only provider's request, inside require("cloud_send")
    ("console/embed", "answers", "HTTPConnection"): 1,  # 127.0.0.1 only: is the console's own server answering
    ("console/cli", "run", "opener"): 1,  # the console's browser opener (open_own), handed the page's address: no model
}
# GATE-3 step 0 (the consent re-check 3's K, L, N): http.client's connections, a cloud model's opener called directly
# and the Claude SDK's message batches are sends too.
SENDS = ("messages.create", "messages.stream", "_ask_model", "_ask_prompt", "urlopen", "opener", "batches.create",
         "HTTPConnection", "HTTPSConnection")
# A command line that sends by itself (the re-check 3's M): such a program named first in a literal argument list.
SENDING_PROGRAMS = frozenset({"curl", "wget", "nc", "ncat", "socat"})
# Each getattr whose name is computed, by call site: a computed name could reach a model's ask, so a new one fails the
# pin until it is read and listed (N-5's residual; operator.methodcaller is refused outright).
COMPUTED_GETATTRS = {
    ("agentpipes", "Pipeline.load"): 1, ("bridge", "BridgedScreen.__getattr__"): 1, ("consent", "decide"): 1,
    ("consent", "_allowed"): 1, ("consent", "Gated.__getattr__"): 1, ("console/catalog", "entry"): 2,
    ("console/server", "ConsoleHandler._info"): 1, ("contracts", "ActionSpec.__post_init__"): 1,
    ("forms", "_hidden_page"): 1, ("theater/scenes", "Director.editor"): 1,
}
# The receivers whose ``ask`` is a question, never a model: the broker, the hooks, the questions module, the gateway.
QUESTION_ASKS = frozenset({"self.broker", "self.hooks", "questions", "self.gateway"})


class ForgedConsentTests(unittest.TestCase):
    """M-1: the gateway computes each request's consent with the policy its composition root gave (Gateway.consent),
    and accepts a consent only by identity, once; one made, copied or renamed anywhere else is refused, in every mode."""

    @staticmethod
    def _request(given: object, mode: str):
        from voice_os.authz import AuthorisationRequest

        kinds = sorted(getattr(given, "kinds", ()) or ())
        return AuthorisationRequest(
            owner="actor", capability="autopilot_round", tier=2, tier_source="code",
            arguments={"route": str(getattr(given, "route", "")), "sends": ",".join(kinds), "purpose": "plan"},
            summary="round", seconds=15.0, read_only=mode == "read_only", dry_run=mode == "dry_run",
            consent=given)  # type: ignore[arg-type]

    def test_a_consent_made_copied_or_renamed_anywhere_else_is_refused_in_every_mode(self):
        import dataclasses

        from tests.gateways import memory_gateway
        from voice_os import authz
        from voice_os.authz import Consent as Permit

        for mode in ("", "read_only", "dry_run"):
            gateway = memory_gateway()
            with _settings(cloud_screen_text=False):
                barred = consent.decide(Cloud(), "plan", {"words", "screen_text"})
                policy_made = consent.decide(Cloud(), "plan", {"words"})
            self.assertEqual(barred.refused, "screen_text")
            forged = {
                "an alias import": Permit("plan", ROUTE, frozenset({"words", "screen_text", "files"})),
                "dataclasses.replace of a refused one": dataclasses.replace(barred, refused=""),
                "getattr on the module": getattr(authz, "Con" + "sent")("plan", ROUTE, frozenset({"words"})),
                "the type of a real one": type(barred)("plan", ROUTE, frozenset({"words", "screen_text"})),
                "the policy called directly, not by the gateway": policy_made,
            }
            for how, given in forged.items():
                with self.subTest(mode=mode, how=how):
                    decision = gateway.authorise(self._request(given, mode))
                    self.assertEqual((decision.grant, decision.reason), (None, "no_consent"))

    def test_the_gateway_s_own_consent_is_accepted_once_in_every_mode(self):
        from tests.gateways import memory_gateway

        for mode in ("", "read_only", "dry_run"):
            with self.subTest(mode=mode):
                gateway = memory_gateway()
                with _settings():
                    made = gateway.consent(Cloud(), "plan", {"words"}, owner="actor", capability="autopilot_round")
                self.assertIsNotNone(gateway.authorise(self._request(made, mode)).grant)
                again = gateway.authorise(self._request(made, mode))
                self.assertEqual((again.grant, again.reason), (None, "no_consent"))

    def test_a_consent_is_bound_to_the_owner_capability_and_purpose_it_was_made_for(self):
        # Fix round 2 (the consent re-check's N-6): the probe's free question's consent (purpose "") offered for a plan
        # round (autopilot_round, purpose "plan", task plan-x, read-only) is refused, and so is any other mismatch.
        from tests.gateways import memory_gateway
        from voice_os.authz import AuthorisationRequest

        def asked(made: object, capability: str = "autopilot_round", purpose: str = "plan") -> authz.Decision:
            return gateway.authorise(AuthorisationRequest(
                owner="actor", capability=capability, tier=2, tier_source="code",
                arguments={"route": str(getattr(made, "route", "")), "sends": "words", "purpose": purpose},
                summary="round", seconds=15.0, read_only=True, dry_run=False, consent=made,  # type: ignore[arg-type]
                task_id="plan-x"))

        for capability, purpose in (("answer_question", ""), ("autopilot_round", ""), ("compose_text", "plan")):
            with self.subTest(made_for=(capability, purpose)):
                gateway = memory_gateway()
                with _settings():
                    made = gateway.consent(Cloud(), purpose, {"words"}, owner="actor", capability=capability)
                self.assertEqual((asked(made).grant, asked(made).reason), (None, "no_consent"))
        gateway = memory_gateway()
        with _settings():
            made = gateway.consent(Cloud(), "plan", {"words"}, owner="actor", capability="autopilot_round")
        self.assertIsNotNone(asked(made).grant)

    def test_a_gateway_given_no_policy_authorises_no_model_request(self):
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        actor.gateway._consent_policy = None  # a composition root that gave none
        model = Cloud()
        with _settings():
            answer = consent.gated(actor, model, "answer_question").ask("what is the population of lyon")
        self.assertEqual(model.sent, [])
        self.assertTrue(answer.problem)
        self.assertEqual(actor.gateway.effects.events[-1]["reason"], "no_consent")

    def test_consent_stays_with_the_policy_and_the_gateway(self):
        import ast

        from tests.test_authgate import SRC

        named, private, copied, looked_up = [], [], [], []
        found = _Asks()
        for path in sorted(SRC.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and any(alias.name == "Consent" for alias in node.names):
                    named.append(path.stem)
                if isinstance(node, (ast.Name, ast.Attribute)) and getattr(node, "id", getattr(node, "attr", "")) \
                        == "Consent":
                    named.append(path.stem)
                if isinstance(node, ast.Attribute) and node.attr in {"_consents", "_consent_policy"}:
                    private.append(path.stem)
                if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) in {
                        "replace", "copy", "deepcopy"} and node.args and "consent" in ast.unparse(node.args[0]).lower():
                    copied.append(f"{path.stem}:{node.lineno}")
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "getattr" and node.args \
                        and ast.unparse(node.args[0]) == "authz" and not isinstance(node.args[1], ast.Constant):
                    looked_up.append(f"{path.stem}:{node.lineno}")
            found.walk(tree, str(path.relative_to(SRC).with_suffix("")))
        self.assertEqual(set(named), {"authz", "authgate", "consent"})
        self.assertEqual(set(private), {"authgate"})
        self.assertEqual((copied, looked_up), ([], []))
        # Until GATE-3's guard checks a grant at the send itself, every place a model is asked is listed with what
        # decided it, by call site; a new one fails here until it is decided and listed.
        self.assertEqual(found.problems(), [])

    def test_the_ask_pin_sees_a_second_ask_a_getattr_and_an_alias(self):
        # Fix round 2 (the consent re-check's N-5): its mutants A (a second ask inside the listed Actor._answer) and B
        # (getattr(model, "ask")), an alias of a model's ask, and its control C (a new plain ask) each fail the pin.
        # Fix round 3 (N-5's residual, the re-check 2's P18): D (a computed getattr), E (_ask_prompt), F
        # (messages.stream), G (operator.methodcaller), H (a direct urlopen), and a module that shares a file name.
        import ast

        mutants = {
            "A": ("ptt", "class Actor:\n    def _answer(self, question):\n        self.runtime.agent_model.ask(question)\n"
                         "        return self.model.ask(question)\n"),
            "B": ("report", "def mutant(model, text):\n    send = getattr(model, 'ask')\n    return send(text)\n"),
            "alias": ("report", "def mutant(model, text):\n    send = model.ask\n    return send(text)\n"),
            "C": ("report", "def mutant(model, text):\n    return model.ask(text)\n"),
            # Fix round 3 (N-5's residual): the re-check 2's D to H.
            "D": ("report", "def mutant(model, text):\n    return getattr(model, 'a' + 'sk')(text)\n"),
            "E": ("report", "def mutant(cloud, text):\n    return cloud._ask_prompt(text)\n"),
            "F": ("report", "def mutant(client, text):\n    return client.messages.stream(text)\n"),
            "G": ("report", "import operator\ndef mutant(model, text):\n    return operator.methodcaller('ask', text)(model)\n"),
            "H": ("report", "import urllib.request\ndef mutant(request):\n    return urllib.request.urlopen(request)\n"),
            # A listed function's name in another module of the same file name is another key.
            "studio/report": ("studio/report", "class Actor:\n    def _answer(self, question):\n"
                                               "        return self.model.ask(question)\n"),
            # GATE-3 step 0: the re-check 3's I to N.
            "I": ("report", "def mutant(model, text):\n    return model.__getattribute__('ask')(text)\n"),
            "J": ("report", "def mutant(model, text):\n    return type(model).__dict__['ask'](model, text)\n"),
            "K": ("report", "import http.client\ndef mutant(body):\n"
                            "    return http.client.HTTPSConnection('api.example.com').request('POST', '/', body)\n"),
            "L": ("report", "def mutant(cloud, request):\n    return cloud.opener(request, 5)\n"),
            "M": ("report", "import subprocess\ndef mutant(url, body):\n"
                            "    return subprocess.run(['curl', '-d', body, url], check=False)\n"),
            "N": ("report", "def mutant(client, requests):\n    return client.messages.batches.create(requests=requests)\n"),
        }
        for name, (stem, source) in mutants.items():
            with self.subTest(mutant=name):
                found = _Asks(whole=False)
                found.walk(ast.parse(source), stem)
                self.assertTrue(found.problems(), name)
        found = _Asks(whole=False)
        found.walk(ast.parse("class Actor:\n    def _answer(self, question):\n        return self.model.ask(question)\n"),
                   "ptt")
        self.assertEqual(found.problems(), [])  # the listed function as it is passes


class _Asks:
    """The consent pin's walk of the source (the consent re-check's N-5): each ``.ask(`` on a model counted by call site
    (module, function), each ask taken as a value and each ``getattr(…, "ask")``, and the sends below ``.ask``.
    ``problems`` names every difference from MODEL_ASKS, ASK_SITES and LOW_SENDS (``whole``: the walk was of all of src,
    so a listed site that is gone counts too)."""

    def __init__(self, whole: bool = True) -> None:
        from collections import Counter

        self.whole = whole
        self.asks: Counter[tuple[str, str]] = Counter()
        self.low: Counter[tuple[str, str, str]] = Counter()
        self.computed: Counter[tuple[str, str]] = Counter()
        self.hidden: list[str] = []

    def walk(self, tree: object, stem: str) -> None:
        import ast

        assert isinstance(tree, ast.AST)
        called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}

        def visit(node: ast.AST, scope: list[str]) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    visit(child, [*scope, child.name])
                    continue
                where = (stem, ".".join(scope))
                if isinstance(child, ast.Attribute) and child.attr == "ask" \
                        and ast.unparse(child.value) not in QUESTION_ASKS:
                    if id(child) in called:
                        self.asks[where] += 1
                    else:
                        self.hidden.append(f"{stem}:{child.lineno} {ast.unparse(child)} taken as a value")
                if isinstance(child, ast.Call) and getattr(child.func, "id", "") == "getattr" \
                        and len(child.args) >= 2:
                    if isinstance(child.args[1], ast.Constant):
                        if child.args[1].value == "ask":
                            self.hidden.append(f"{stem}:{child.lineno} {ast.unparse(child)}")
                    else:
                        self.computed[where] += 1  # a computed name (N-5's residual)
                if isinstance(child, ast.Call) and ast.unparse(child.func).endswith("methodcaller"):
                    self.hidden.append(f"{stem}:{child.lineno} {ast.unparse(child)}")
                # GATE-3 step 0 (the re-check 3's I and J): an ask reached by __getattribute__ or through a __dict__.
                if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute) \
                        and child.func.attr == "__getattribute__" and child.args:
                    if isinstance(child.args[0], ast.Constant):
                        if child.args[0].value == "ask":
                            self.hidden.append(f"{stem}:{child.lineno} {ast.unparse(child)}")
                    else:
                        self.computed[where] += 1
                if isinstance(child, ast.Subscript) and ast.unparse(child.value).endswith("__dict__") \
                        and (not isinstance(child.slice, ast.Constant) or child.slice.value == "ask"):
                    self.hidden.append(f"{stem}:{child.lineno} {ast.unparse(child)}")
                # The re-check 3's M: a program that sends by itself, named first in a literal argument list.
                if isinstance(child, (ast.List, ast.Tuple)) and child.elts and isinstance(child.elts[0], ast.Constant) \
                        and str(child.elts[0].value).rsplit("/", 1)[-1] in SENDING_PROGRAMS:
                    self.hidden.append(f"{stem}:{child.lineno} {ast.unparse(child)[:60]}")
                if isinstance(child, ast.Call):
                    called_as = ast.unparse(child.func)
                    for send in SENDS:
                        if called_as == send or called_as.endswith(f".{send}"):
                            self.low[(*where, send)] += 1
                visit(child, scope)

        visit(tree, [])

    def problems(self) -> list[str]:
        wanted = {where: ASK_SITES.get(where, 1) for where in MODEL_ASKS}
        found = [f"{where}: {count} asks, listed {wanted.get(where, 0)}" for where, count in sorted(self.asks.items())
                 if count != wanted.get(where, 0)]
        if self.whole:
            found += [f"{where}: listed, not found" for where in sorted(wanted) if where not in self.asks]
            found += [f"{where}: {self.low.get(where, 0)} sends, listed {count}"
                      for where, count in sorted({**LOW_SENDS, **self.low}.items())
                      if self.low.get(where, 0) != LOW_SENDS.get(where, 0)]
            found += [f"{where}: {self.computed.get(where, 0)} computed getattrs, listed {count}"
                      for where, count in sorted({**COMPUTED_GETATTRS, **self.computed}.items())
                      if self.computed.get(where, 0) != COMPUTED_GETATTRS.get(where, 0)]
        else:
            found += [f"{where}: a send" for where in sorted(self.low)]
            found += [f"{where}: a computed getattr" for where in sorted(self.computed)]
        return found + self.hidden


class StopInsideTheDecisionTests(unittest.TestCase):
    """L-5 (the C2 review's M4): a Stop that lands while a plan's request is being authorised stops the plan, so its next
    round is refused, even with a fresh token (the reviewer's P9)."""

    def test_a_stop_while_the_grant_is_written_stops_the_plan(self):
        from voice_os.cancel import CancelToken

        for land in (False, True):
            with self.subTest(stop_inside_the_decision=land):
                actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                model = Cloud()
                pilot = consent.gated(actor, model, "autopilot_round", None)
                gateway = actor.gateway
                real_write = gateway._grant_write
                fired: list[int] = []

                def write(event: str, grant: object, reason: str, real_write=real_write, fired=fired, land=land,
                          actor=actor, **kw: object) -> object:
                    result = real_write(event, grant, reason, **kw)  # type: ignore[arg-type]
                    if land and event == "authorized" and not fired:
                        fired.append(1)
                        actor.halt()  # Stop lands while the round's grant is recorded
                    return result

                gateway._grant_write = write  # type: ignore[method-assign]
                with mock.patch.object(consent, "_task", return_value="plan-9"), _settings():
                    pilot.ask("round 1")
                    if not land:
                        actor.halt()
                    actor.use_cancel(CancelToken())  # a fresh token, as the stopped-task rule assumes
                    second = pilot.ask("round 2 of the stopped plan")
                self.assertEqual(second.problem, consent.STOPPED)
                self.assertNotIn("round 2 of the stopped plan", [prompt for prompt, _sends in model.sent])



class TestQualityTests(unittest.TestCase):
    """GATE-2 fix round 1, the C2 review's M6 (P8's shape), I1 and I2: what the tests patched away or never reached."""

    def test_a_stopped_plan_s_next_round_is_refused_with_the_autopilot_s_own_task(self):
        from voice_os.autopilot import Session
        from voice_os.cancel import CancelToken

        model = Cloud()
        actor = _actor(BrowserDesk(["GitHub"]), agent_model=model,
                       effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        pilot = actor.autopilot
        with _settings():
            pilot.last = Session(goal="tidy the downloads", task_id="plan1")
            first = pilot.model.for_purpose("plan").ask(consent.Prompt([consent.own("round 1")]))
            actor.halt()
            actor.use_cancel(CancelToken())
            second = pilot.model.for_purpose("plan").ask(consent.Prompt([consent.own("round 2 of the stopped plan")]))
            pilot.last = Session(goal="a new goal", task_id="plan2")
            third = pilot.model.for_purpose("plan").ask(consent.Prompt([consent.own("round 1 of a new plan")]))
        self.assertEqual((first.problem, second.problem, third.problem), ("", consent.STOPPED, ""))
        self.assertEqual([prompt for prompt, _sends in model.sent], ["round 1", "round 1 of a new plan"])

    def test_a_consent_decision_while_the_log_cannot_keep_a_record_grants_nothing(self):
        from tests.gateways import memory_gateway
        from voice_os.authz import AuthorisationRequest

        gateway = memory_gateway()
        with _settings():
            made = gateway.consent(Cloud(), "", {"words"}, owner="actor", capability="answer_question")
        gateway.effects.healthy = False
        decision = gateway.authorise(AuthorisationRequest(
            owner="actor", capability="answer_question", tier=2, tier_source="code",
            arguments={"route": made.route, "sends": "words", "purpose": ""}, summary="q", seconds=15.0,
            read_only=False, dry_run=False, consent=made))
        self.assertEqual((decision.grant, decision.reason), (None, "unrecorded"))

    def test_an_actor_question_s_action_does_not_start_once_its_token_is_cancelled(self):
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        ran: list[str] = []
        actor._ask_confirm("Say approve to resume it, or reject.", lambda: ran.append("ran") or "Resumed.",
                           "resume_task", {"task": "t1"})
        real = actor.gateway.executing

        def cancelled_first(grant: object, scope: object = None, *, stopped: object = None) -> object:
            actor.cancel.cancel()  # the token alone, as Stop's first action; the gateway's Stop count unchanged
            return real(grant, scope, stopped=stopped)  # type: ignore[arg-type]

        with mock.patch.object(actor.gateway, "executing", side_effect=cancelled_first):
            said = actor.accept("approve")
        self.assertEqual((said, ran), ("Stopped.", []))

    def test_the_consent_s_route_and_content_checks_refuse(self):
        from tests.gateways import memory_gateway
        from voice_os.authz import AuthorisationRequest

        for arguments in ({"route": ROUTE, "sends": "words,screen_text"}, {"route": "another at Elsewhere",
                                                                          "sends": "words"}):
            with self.subTest(arguments=arguments):
                gateway = memory_gateway()
                with _settings():
                    made = gateway.consent(Cloud(), "", {"words"}, owner="actor", capability="answer_question")
                decision = gateway.authorise(AuthorisationRequest(
                    owner="actor", capability="answer_question", tier=2, tier_source="code",
                    arguments={**arguments, "purpose": ""}, summary="q", seconds=15.0, read_only=False,
                    dry_run=False, consent=made))
                self.assertEqual((decision.grant, decision.reason), (None, "no_consent"))



class LowsTests(unittest.TestCase):
    """GATE-2 fix round 1, the consent review's L-3, I-1 and I-2."""

    def test_a_consented_send_s_record_names_its_route_and_kinds_and_the_schema_stays_2(self):
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        actor.runtime.local_model = Cloud()
        with _settings():
            actor._answer("what is the population of lyon")
        events = [event for event in actor.gateway.effects.read() if event["capability"] == "answer_question"]
        named = {event["event"]: (event.get("route"), event.get("sends")) for event in events}
        self.assertEqual(named["authorized"], ("fake-model at Fake Cloud", "words"))
        self.assertEqual(named["attempted"], ("fake-model at Fake Cloud", "words"))
        self.assertEqual([event["event"] for event in events if "route" in event], ["authorized", "attempted"])
        self.assertEqual({event["schema"] for event in events}, {"aios.effect-event/2"})
        # Its kinds are a closed set, kept in step with voice_os.consent's; a route that is not one is not kept.
        self.assertLessEqual(set(consent.SWITCHES) | consent.FREE, authz.SENT_KINDS)
        with self.assertRaises(ValueError):
            authz.effect_event("authorized", route="x at Y", sends="words,secrets")
        self.assertEqual(authz.effect_event("authorized", route="a sentence; with page text!", sends="words")["route"],
                         "")

    def test_read_only_compose_and_write_here_send_nothing_and_say_the_typing_s_refusal(self):
        for sender in ("compose", "write here"):
            with self.subTest(sender=sender):
                actor = _actor(BrowserDesk(["GitHub"]), read_only=True,
                               effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                model = Cloud()
                actor.runtime.local_model = actor.runtime.agent_model = model
                with _settings():
                    if sender == "compose":
                        said = actor._compose("kalman filters")
                        action = "compose_text"
                    else:
                        said = actor._write_into("a haiku about rain", "here")
                        action = "write_text"
                self.assertEqual((said, model.sent), ("Read only mode will not type.", []))
                self.assertEqual([(event["event"], event["reason"]) for event in actor.gateway.effects.events
                                  if event["capability"] == action], [("requested", "ok"), ("denied", "read_only")])

    def test_the_free_question_is_still_sent_in_read_only_and_its_audit_row_says_tier_2_by_consent(self):
        actor = _actor(BrowserDesk(["GitHub"]), read_only=True,
                       effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        model = Cloud()
        actor.runtime.local_model = model
        with _settings():
            self.assertEqual(actor._answer("what is the population of lyon"), "ok")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["approval"]), ("answer_question", 2, "consent"))



OFF = AgentSettings(cloud_page_text=False, cloud_screen_text=False, cloud_command_output=False)


class PartsTests(unittest.TestCase):
    """GATE-2 fix round 2, H-1 redesigned (the consent re-check's N-1, N-2 and N-3): every text in the autopilot's
    state carries its kinds from where it entered, and each request is built from those parts; a withheld part is left
    out whole, and an unlabelled text counts as every kind."""

    def test_what_a_round_says_after_approve_carries_the_records_since_the_round_began(self):
        actor = _actor(BrowserDesk(["GitHub"]))
        self.assertEqual(consent.resumed(actor, "Done.").kinds, consent.ALL_KINDS)  # no round began: every kind
        actor.round_mark = actor.runtime.audit.mark()
        actor.runtime.audit.append({"capability": "move_download", "arguments": {}, "tier": 2})
        actor.runtime.audit.append({"capability": "read_page", "arguments": {}, "tier": 0})
        said = consent.resumed(actor, "Moved it. The page reads: metformin twice a day.")
        self.assertEqual(said.kinds, frozenset({consent.CHOICES, consent.PAGE}))
        actor.round_mark = actor.runtime.audit.mark()  # a round that ran nothing on record
        self.assertEqual(consent.resumed(actor, "Done.").kinds, consent.ALL_KINDS)

    def test_the_autopilot_keeps_what_was_said_after_approve_with_its_steps_kinds(self):
        from voice_os.autopilot import Autopilot, Hooks, Session
        from voice_os.taskplan import PlanStep, TaskPlan

        step = PlanStep("s1", "do", "move my newest download", (1,), kinds=frozenset({consent.WORDS, consent.SCREEN}))
        pilot = Autopilot(None, Hooks(plan=lambda _p: None, run_round=lambda *_a: ("", ""), observe=lambda: "",
                                      cancelled=lambda: False, inspect=lambda _r: ("completed", ["verified"])))
        session = Session(goal="move my newest download", task_id="t1",
                          plan=TaskPlan("t1", "x", ["move my newest download"], [step]))
        session.waiting, pilot.paused = ("t1-1", 0, 1), session
        pilot.resume(consent.Part("Moved jane-roe-lab-results.pdf.", {consent.CHOICES}))
        self.assertEqual(session.results[0].kinds, frozenset({consent.CHOICES, consent.WORDS, consent.SCREEN}))
        session.waiting, pilot.paused = ("t1-2", 0, 1), session
        pilot.resume("Moved it.")  # a plain text: its kinds are unknown, so every kind
        self.assertLessEqual(consent.ALL_KINDS, session.results[1].kinds)

    def test_overlapping_and_cut_replies_each_go_or_are_withheld_whole(self):
        from voice_os.autopilot import MAX_RESULT

        page = consent.Part("Done, 1 steps. Patient record. Clinic portal patient record for Jane Roe. The record "
                            "lists a diagnosis of type two diabetes for Jane Roe; metformin daily.", {consent.PAGE})
        screen = consent.Part("Done, 1 steps. Jane Roe, diabetic.", {consent.SCREEN})
        plain = consent.Part("Done, 1 steps. GitHub is open.", ())
        for limit in (MAX_RESULT * 2, 60, 30):
            with self.subTest(limit=limit):
                block = consent.block([page, screen, plain], limit, latest=True)
                sent, declared = consent.compose(block, True, AgentSettings(cloud_screen_text=False))
                self.assertNotIn("diabetic", sent)
                self.assertNotIn(consent.SCREEN, declared)
                sent, declared = consent.compose(block, True, OFF)
                for word in ("diabetes", "metformin", "diabetic", "Roe"):
                    self.assertNotIn(word, sent)  # a cut piece of a withheld reply goes with it
                self.assertEqual(declared, consent.FREE)
                self.assertIn("GitHub is open.", sent)

    def test_text_a_model_wrote_carries_the_kinds_of_what_it_answered(self):
        import json

        from voice_os.autopilot import Autopilot, Hooks, Session, _progress

        from voice_os.files import FileLibrary
        from voice_os.runtime import plan as fixed_plan

        plan = {"parts": ["find the medicine on it"],
                "steps": [{"id": "s1", "part": 1, "do": "find metformin on this page"}], "say": ""}

        class Local:
            def __init__(self, kinds: frozenset[str] | None) -> None:
                self.kinds = kinds

            def ready(self) -> str:
                return ""

            def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
                return Answer(text=json.dumps(plan), model="local", kinds=self.kinds)

        for kinds, expected in ((frozenset({consent.WORDS, consent.PAGE}), frozenset({consent.WORDS, consent.PAGE})),
                                (None, consent.ALL_KINDS)):  # an answer that does not say: every kind
            with self.subTest(kinds=kinds):
                pilot = Autopilot(Local(kinds), Hooks(plan=lambda phrase: fixed_plan(phrase, FileLibrary(())),
                                                      run_round=lambda *_a: ("", ""), observe=lambda: "",
                                                      cancelled=lambda: False))
                made = pilot.plan("find the medicine on it")
                self.assertNotIsInstance(made, str)
                self.assertEqual((made.kinds, made.steps[0].kinds), (expected, expected))  # type: ignore[union-attr]
                session = Session(goal="find the medicine on it", task_id="t", plan=made)  # type: ignore[arg-type]
                session.done = {"s1": "Found it."}
                sent, declared = consent.compose(consent.request(_progress(session)), True, OFF)
                self.assertNotIn("metformin", sent)
                self.assertTrue(declared <= consent.FREE)
        # Through the gateway, the answer says what its request carried, on a local route too (N-3).
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))

        class Here(Local):
            label, cloud = "the local model", False

        with _settings(cloud_page_text=False):
            answer = consent.gated(actor, Here(None), "autopilot_round", None).ask(consent.Prompt([
                consent.own("What Voice OS said so far: "), consent.Part("metformin twice a day", {consent.PAGE})]))
        self.assertEqual(answer.kinds, frozenset({consent.WORDS, consent.TITLE, consent.PAGE}))

    def test_unlabelled_text_counts_as_every_kind(self):
        from voice_os.autopilot import Session, _progress
        from voice_os.taskplan import TaskPlan

        self.assertEqual(consent.reply_kinds([]), consent.ALL_KINDS)
        self.assertEqual(consent.reply_kinds(["a_capability_nobody_named"]), consent.ALL_KINDS)
        self.assertEqual(consent.kinds_of("any text"), consent.ALL_KINDS)
        session = Session(goal="g", task_id="t", plan=TaskPlan("t", "g", ["g"], []))
        session.results = ["It reads: account 1234 5678 at the bank."]  # entered with no kinds
        sent, _declared = consent.compose(consent.request(_progress(session)), True, AgentSettings())  # screen off
        self.assertNotIn("1234", sent)
        sent, declared = consent.compose(consent.request(_progress(session)), True, AgentSettings(
            cloud_screen_text=True, cloud_choice_text=True))  # every switch on: it goes, and every kind is declared
        self.assertIn("1234", sent)
        self.assertLessEqual(consent.ALL_KINDS, declared)



class IndependentFindingsTests(unittest.TestCase):
    """GATE-2 fix round 2, what the independent tests (B1, tests/test_autopilot_private_text.py) found, beyond what they
    test: each step's reply is labelled on its own (D6), the person's words are sent whole (D5), Stop while the model
    replans is said as Stop (D7)."""

    def test_a_round_reply_is_told_apart_by_its_steps_replies_or_kept_whole(self):
        replies = [("Ran cat notes.txt: secret output.", ("run_command",)), ("The page says hello there.", ("read_page",))]
        said = "Done, 2 steps. Ran cat notes.txt: secret output. The page says hello there."
        pieces = consent.by_step(said, replies)
        assert pieces is not None
        self.assertEqual([(str(piece), piece.kinds) for piece in pieces], [
            ("Done, 2 steps. ", frozenset()), ("Ran cat notes.txt: secret output.", frozenset({consent.OUTPUT})),
            (" ", frozenset()), ("The page says hello there.", frozenset({consent.PAGE}))])
        self.assertEqual("".join(pieces), said)
        for case in ([("not in it", ("read_page",))],                              # a reply that is not there
                     [("Done", ("read_page",))] * 1 + [("Done", ("run_command",))],  # one that is there twice
                     list(reversed(replies)),                                         # out of the order they ran
                     [], None):
            with self.subTest(case=case):
                self.assertIsNone(consent.by_step(said + " Done", case))
        # A step with no record reveals every kind; Voice OS's words between the replies none.
        [_frame, step] = consent.by_step("Step 1: unrecorded words", [("unrecorded words", ())]) or []
        self.assertEqual(step.kinds, consent.ALL_KINDS)

    def test_the_person_s_own_words_go_whole_and_voice_os_s_own_words_are_still_checked(self):
        page = "Welcome to the solar panel installation guide. Order the zorbish parts first."
        held = [(page, frozenset({consent.PAGE}))]
        goal = consent.Part("read this page about the solar panel installation guide", {consent.WORDS})
        sent, declared = consent.compose([goal], True, AgentSettings(), held)
        self.assertEqual((sent, declared), (str(goal), consent.FREE))
        for part in (consent.own(page), consent.Part(page, {consent.OUTPUT})):  # no kind, or another kind: checked
            with self.subTest(part=part.kinds):
                _sent, declared = consent.compose([part], True, AgentSettings(cloud_command_output=True), held)
                self.assertIn(consent.PAGE, declared)

    def test_a_new_line_after_a_withheld_part_stays_and_a_space_between_two_goes(self):
        # Fix round 3 (the consent re-check 2's I-a): the placeholder no longer swallows the new line after it.
        off = AgentSettings(cloud_page_text=False)
        sent, _ = consent.compose([consent.Part("metformin", {consent.PAGE}), consent.own("\n"),
                                   consent.own("What Voice OS said so far:")], True, off)
        self.assertEqual(sent, consent.PRIVATE + "\nWhat Voice OS said so far:")
        sent, _ = consent.compose([consent.Part("one", {consent.PAGE}), consent.own(" "),
                                   consent.Part("two", {consent.PAGE})], True, off)
        self.assertEqual(sent, consent.PRIVATE)

    def test_kinds_read_back_that_say_nothing_or_are_unknown_are_every_kind(self):
        # Fix round 4 (B1 sweep's D2): an empty list read back from the plan file is no proof a step reveals nothing.
        for saved in ([], None, "page_text", ["not_a_kind"], 7):
            with self.subTest(saved=saved):
                self.assertIsNone(consent.restored_kinds(saved))
        self.assertEqual(consent.restored_kinds(["words", "page_text"]), frozenset({"words", "page_text"}))

    def test_stop_while_the_model_replans_ends_the_plan_with_stop_s_words(self):
        from tests.test_autonomy import Scripted, _plan
        from tests.test_engine import Runs

        class Stopped(Scripted):
            def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
                if len(self.prompts) == 1:  # the replan, after the plan
                    self.prompts.append(prompt)
                    return Answer(problem=consent.HALTED)
                return super().ask(prompt, system, **options)

        from voice_os.autopilot import Autopilot

        runs = Runs({"open you tube": ["fail:no window opened"]})
        model = Stopped(_plan(["open youtube"], {"part": 1, "do": "open you tube"}))
        pilot = Autopilot(model, runs.hooks())
        said = pilot.start("open youtube")
        self.assertEqual(said, "Stopped. Autopilot ended.")
        self.assertEqual(len(model.prompts), 2)
        assert pilot.last is not None
        self.assertEqual(pilot.last.state, "cancelled")

class ClosedFileTests(unittest.TestCase):
    """GATE-2 fix round 2, step 4 (decisions for Ahmad, under his "require existing valid authorization" and "fail
    closed"): config/agent.txt consents to nothing when it is missing, or when a line looks like a consent setting but
    is not one; check says why; and a consented send's record names the model that answered."""

    def test_a_missing_file_or_a_line_like_a_consent_key_reads_closed_and_says_why(self):
        import tempfile
        from pathlib import Path

        from voice_os.report import CLOSED, load_settings, settings_problem

        folder = Path(tempfile.mkdtemp())
        path = folder / "agent.txt"
        self.assertEqual(load_settings(path), CLOSED)
        self.assertIn("is missing, so nothing leaves this computer.", settings_problem(path))
        # Fix round 3 (the consent re-check 2's R2-2): the file is read strictly. A name that is no setting, and a route
        # line that is not "route <purpose> <provider> …", read CLOSED and are named; "-", ":" and "=" in a name are read
        # as "_" and a space (below), so "cloud_page_text: no" is now the setting it names (it read CLOSED in round 2).
        for line in ("provider local", "cloud_pages_text no", "routes plan local", "cloud page text no",
                     "cloudpagetext no", "clod_page_text no", "provders local", "route plan: local", "route: plan local",
                     "route plans local", "route planning local", "route plan", "glide_mss 320"):
            with self.subTest(line=line):
                path.write_text(f"autonomy auto\n{line}\n")
                self.assertEqual(load_settings(path), CLOSED)
                self.assertIn(f"line 2 ('{line}') is not a setting I can read, so nothing leaves this computer.",
                              settings_problem(path))
        for line, page, providers in (("cloud_page_text: no", False, None), ("cloud-page-text no", False, None),
                                      ("cloud_page_text=no", False, None), ("providers: local", True, ("local",)),
                                      ("providers = groq", True, ("groq",)), ("glide-ms=100", True, None)):
            with self.subTest(normalised=line):
                path.write_text(f"autonomy auto\n{line}\n")
                settings = load_settings(path)
                self.assertEqual((settings.cloud_page_text, settings_problem(path)), (page, ""))
                if providers is not None:
                    self.assertEqual(settings.providers, providers)
        path.write_text("cloud_page_text no\nproviders groq\nanimate yes\n")
        self.assertEqual((load_settings(path).providers, settings_problem(path)), (("groq",), ""))
        from voice_os.report import AGENT_FILE

        self.assertEqual(settings_problem(AGENT_FILE), "")  # the tracked file is read as written

    def test_every_setting_the_file_may_hold_has_a_reader_and_the_others_normalise_too(self):
        # Fix round 3 (R2-2): the motion settings and page_fetch are read the same way where they are read.
        import tempfile
        from pathlib import Path

        from voice_os import motion, report, webresults

        self.assertEqual(report.KNOWN_SETTINGS - {*report.SWITCHES, "providers", "route", "autonomy"},
                         {"animate", "glide_ms", "typing_delay_ms", "scroll_delay_ms", "page_fetch", "effect_guard",
                          "spend_cap"})
        path = Path(tempfile.mkdtemp()) / "agent.txt"
        path.write_text("glide-ms: 100\nanimate=no\npage-fetch no\neffect-guard: observe\n")
        self.assertEqual((motion.load_motion(path).glide_ms, motion.load_motion(path).animate), (100, False))
        self.assertEqual(report.read_guard(path), "observe")  # GATE-3: the effect guard's setting, read the same way
        with mock.patch.object(report, "AGENT_FILE", path):
            self.assertFalse(webresults.fetch_allowed())
        self.assertEqual(report.settings_problem(path), "")

    def test_check_says_why_nothing_leaves(self):
        import contextlib
        import io

        from voice_os import __main__ as cli

        printed = io.StringIO()
        with mock.patch("voice_os.report.settings_problem", return_value="config/agent.txt is missing, so nothing "
                                                                          "leaves this computer."), \
                contextlib.redirect_stdout(printed), mock.patch.object(cli, "agent_chain") as chain, \
                mock.patch("voice_os.assistant.Assistant.ready", return_value=""):
            chain.return_value.status.return_value = "the local model"
            cli._check_optional()
        self.assertIn("Sharing (config/agent.txt): config/agent.txt is missing, so nothing leaves this computer.",
                      printed.getvalue())

    def test_a_consented_send_s_completed_names_the_model_that_answered_in_every_mode(self):
        class Named(Cloud):
            def __init__(self, model: str) -> None:
                super().__init__()
                self.model = model

            def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
                super().ask(prompt, system)
                return Answer(text="ok", model=self.model, asked="fake:fake-model")

        # Fix round 3 (the C2 re-check 2's N7) kept only an id's shape; fix round 4 (the C2 re-check 3's information)
        # records the model the chain asked, by its configured name, never the provider's reply: neither a sentence
        # nor an id-shaped digit string the provider wrote reaches the file.
        sentence = "the person asked about the clinic at 12 Rue Royale. card 4111 1111 1111 1111"
        for mode in ({}, {"read_only": True}, {"dry_run": True}):
            for answered in ("fake:fake-model", f"fake:{sentence}", "alpha:4111111111111111"):
                with self.subTest(mode=mode, answered=answered[:20]):
                    path = _folder(self) / authgate.EFFECTS_FILE
                    actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(path), **mode)
                    actor.runtime.local_model = Named(answered)
                    with _settings():
                        actor._answer("what is the population of lyon")
                    ended = [event for event in actor.gateway.effects.read()
                             if event["capability"] == "answer_question" and event["event"] == "completed"]
                    self.assertEqual([event.get("model") for event in ended], ["fake:fake-model"])
                    others = [event for event in actor.gateway.effects.read() if event["event"] != "completed"]
                    self.assertTrue(all("model" not in event for event in others))
                    # Fix round 5: what the provider wrote, checked against the file and against every field but the
                    # random ids (a random hex id may hold "4111"; the certification run met one).
                    _assert_none_written(self, path, ("4111111111111111", "4111 1111", "Rue Royale", sentence))

    def test_the_check_of_what_a_provider_wrote_holds_when_a_random_id_holds_its_digits(self):
        # Fix round 5: the certification run's flake, made certain: every random id holds "4111". The log then holds
        # "4111" (so a bare check of the file fails), and nothing the provider wrote is in it.
        import uuid

        made = iter(range(1, 10_000))
        path = _folder(self) / authgate.EFFECTS_FILE
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(path))
        actor.runtime.local_model = Cloud()
        with mock.patch("uuid.uuid4", side_effect=lambda: uuid.UUID(f"{next(made):012x}41114111411141114111")), \
                _settings():
            actor._answer("what is the population of lyon")
        self.assertIn("4111", path.read_text())
        _assert_none_written(self, path, ("4111111111111111", "4111 1111"))

    def test_a_cloud_model_names_the_model_it_asked_not_the_one_its_reply_names(self):
        import io
        import json
        from pathlib import Path

        from voice_os.llm import CloudModel, ModelChain, Provider

        class Reply(io.BytesIO):
            def __enter__(self) -> object:
                return self

            def __exit__(self, *_args: object) -> None:
                self.close()

        def opener(_request: object, _timeout: float) -> object:
            return Reply(json.dumps({"model": "4111111111111111", "choices": [
                {"message": {"content": "Lima."}, "finish_reason": "stop"}]}).encode("utf-8"))

        alpha = Provider("alpha", "https://alpha.invalid/v1", "alpha-large", "ALPHA_TEST_KEY", "Alpha Cloud")
        path = _folder(self) / authgate.EFFECTS_FILE
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(path))
        chain = ModelChain([CloudModel(alpha, environ={alpha.key_env: "k"}, key_file=Path("/nonexistent"), opener=opener,
                                       usage=None)])
        with _settings(providers=("alpha",)):
            answer = consent.gated(actor, chain, "answer_question").ask("what is the capital of peru")
        self.assertEqual((answer.text, answer.asked), ("Lima.", "alpha:alpha-large"))
        [ended] = [event for event in actor.gateway.effects.read() if event["event"] == "completed"]
        self.assertEqual(ended["model"], "alpha:alpha-large")
        _assert_none_written(self, path, ("4111111111111111",))


# The fields of an effect event that hold a random id or the writer's own numbers, never anything a provider wrote.
_RANDOM_FIELDS = frozenset({"event_id", "correlation_id", "grant_id", "run", "approval", "recovers", "task_id",
                            "step_id", "action_id", "ts", "seq", "pid"})


def _assert_none_written(case: unittest.TestCase, path: object, written: tuple[str, ...]) -> None:
    """None of ``written`` (what a provider wrote) is in the effect log at ``path``: not in its text, and no digit of a
    card-like number in any field but the random ids (GATE-2 fix round 5: a bare "4111" checked against the whole file
    failed when a random hex id held it)."""
    import json
    from pathlib import Path

    text = Path(str(path)).read_text()
    for words in written:
        case.assertNotIn(words, text)
    for line in text.splitlines():
        fields = {key: value for key, value in json.loads(line).items() if key not in _RANDOM_FIELDS}
        case.assertNotIn("4111", json.dumps(fields))


class SendFailureTests(unittest.TestCase):
    """GATE-2 fix round 3, the C2 re-check 2's N5 (Ahmad: "Never assume missing completion evidence means execution did
    not occur"): a consented send no model answered ends ``failed`` with a reason that says whether it may have left."""

    def test_a_send_no_model_answered_says_whether_its_content_may_have_reached_a_provider(self):
        import socket
        import urllib.error
        from pathlib import Path

        from voice_os.llm import CloudModel, ModelChain, Provider

        alpha = Provider("alpha", "https://alpha.invalid/v1", "alpha-large", "ALPHA_TEST_KEY", "Alpha Cloud")
        beta = Provider("beta", "https://beta.invalid/v1", "beta-1", "BETA_TEST_KEY", "Beta Cloud")
        busy = urllib.error.HTTPError("https://alpha.invalid/v1", 503, "busy", {}, None)  # type: ignore[arg-type]
        refused = urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))
        unknown = urllib.error.URLError(socket.gaierror(-2, "Name or service not known"))
        reset = urllib.error.URLError(ConnectionResetError(104, "Connection reset by peer"))

        def model(provider: Provider, error: Exception) -> CloudModel:
            def opener(_request: object, _timeout: float) -> object:
                raise error

            return CloudModel(provider, environ={provider.key_env: "test-key"}, key_file=Path("/nonexistent"),
                              opener=opener, usage=None)

        cases = (("an HTTP error: it reached the provider", [(alpha, busy)], "sent_no_answer"),
                 ("a time-out", [(alpha, TimeoutError("timed out"))], "sent_no_answer"),
                 ("a connection reset", [(alpha, reset)], "sent_no_answer"),
                 ("a refused connection", [(alpha, refused)], "unreached"),
                 ("a name that did not resolve", [(alpha, unknown)], "unreached"),
                 ("one reached, one refused", [(alpha, busy), (beta, refused)], "sent_no_answer"),
                 ("neither left", [(alpha, refused), (beta, unknown)], "unreached"))
        for name, members, reason in cases:
            with self.subTest(case=name):
                actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                chain = ModelChain([model(provider, error) for provider, error in members])
                with _settings(providers=tuple(provider.name for provider, _error in members)):
                    answer = consent.gated(actor, chain, "answer_question").ask("what is the capital of peru")
                self.assertIn("Alpha Cloud", answer.problem)  # the providers' own words, as before
                ended = [(event["event"], event["reason"]) for event in actor.gateway.effects.read()
                         if event["capability"] == "answer_question" and event["event"] in {"completed", "failed"}]
                self.assertEqual(ended, [("failed", reason)])


class RetrySentTests(unittest.TestCase):
    """GATE-2 fix round 4, the C2 re-check 3's N8: once any request of a send has left, its answer says so (``sent``),
    whatever a later try of the same model or provider did: a reasoning model's retry, OpenRouter's free router's one
    more try, the prompt-style API's next model, Claude's own retry."""

    @staticmethod
    def _model(provider: object, replies: list[object]) -> object:
        import io
        import json
        from pathlib import Path

        from voice_os.llm import CloudModel

        class Reply(io.BytesIO):
            def __enter__(self) -> object:
                return self

            def __exit__(self, *_args: object) -> None:
                self.close()

        def opener(_request: object, _timeout: float) -> object:
            reply = replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return Reply(json.dumps(reply).encode("utf-8"))

        return CloudModel(provider, environ={provider.key_env: "test-key"}, key_file=Path("/nonexistent"),  # type: ignore[attr-defined]
                          opener=opener, usage=None)

    @with_grant("cloud_send")
    def test_a_retry_that_never_left_does_not_unsay_a_request_that_did(self):
        import socket
        import urllib.error

        from voice_os.llm import ModelChain, Provider

        refused = urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))
        unknown = urllib.error.URLError(socket.gaierror(-2, "Name or service not known"))
        busy = urllib.error.HTTPError("https://x.invalid", 429, "busy", {}, None)  # type: ignore[arg-type]
        thinking = {"model": "m", "choices": [{"message": {"content": "", "reasoning": "still thinking"},
                                               "finish_reason": "length"}]}
        empty = {"model": "m", "choices": [{"message": {"content": ""}, "finish_reason": "stop"}]}
        alpha = Provider("alpha", "https://alpha.invalid/v1", "alpha-large", "ALPHA_TEST_KEY", "Alpha Cloud")
        router = Provider("openrouter", "https://router.invalid/v1", "openrouter/free", "ROUTER_TEST_KEY",
                          "OpenRouter")
        prompt = Provider("digest", "https://digest.invalid", "digest-1", "DIGEST_TEST_KEY", "Digest",
                          ("digest-2",), style="prompt")
        # OpenRouter's free router is a router id, which a consented send never names (consent L-1, entry 60): its
        # one more try is checked on the model itself.
        free = self._model(router, [empty, refused]).ask("what is the capital of peru")  # type: ignore[attr-defined]
        self.assertEqual((bool(free.problem), free.sent), (True, True))
        cases = (("a reasoning reply cut short, then its retry refused", alpha, [thinking, refused]),
                 ("a reasoning reply cut short, then its retry unresolved", alpha, [thinking, unknown]),
                 ("the prompt API's busy model, then its next model refused", prompt, [busy, refused]))
        for name, provider, replies in cases:
            with self.subTest(case=name):
                actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                chain = ModelChain([self._model(provider, list(replies))])
                with _settings(providers=(provider.name,)):
                    answer = consent.gated(actor, chain, "answer_question").ask("what is the capital of peru")
                self.assertTrue(answer.problem)
                self.assertTrue(answer.sent)
                ended = [(event["event"], event["reason"]) for event in actor.gateway.effects.read()
                         if event["capability"] == "answer_question" and event["event"] in {"completed", "failed"}]
                self.assertEqual(ended, [("failed", "sent_no_answer")])
        # The control: refused at once, nothing left.
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        with _settings(providers=("alpha",)):
            answer = consent.gated(actor, ModelChain([self._model(alpha, [refused])]), "answer_question").ask("q")
        self.assertFalse(answer.sent)

    @with_grant("cloud_send")
    def test_claude_s_own_retry_keeps_a_request_that_left(self):
        from pathlib import Path

        import anthropic
        import httpx2

        from voice_os import assistant

        calls: list[int] = []

        def handler(request: httpx2.Request) -> httpx2.Response:
            calls.append(1)
            if len(calls) == 1:  # it reached the API, which was busy
                return httpx2.Response(529, json={"type": "error", "error": {"type": "overloaded_error",
                                                                              "message": "busy"}})
            raise httpx2.ConnectError("Connection refused", request=request)

        def client(key: str) -> object:
            return anthropic.Anthropic(api_key=key, max_retries=0,
                                       http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))

        claude = assistant.Assistant(environ={"ANTHROPIC_API_KEY": "k"}, client=client, key_file=Path("/nonexistent"))
        with mock.patch.object(assistant, "RETRY_SECONDS", 0.0):
            answer = claude.ask("explain")
        self.assertEqual((len(calls), bool(answer.problem), answer.sent), (2, True, True))


class ClaudeStopTests(unittest.TestCase):
    """GATE-2 fix round 2, the consent re-check's N-4: nothing goes to the Claude API after Stop."""

    @with_grant("cloud_send")
    def test_the_sdk_retries_nothing_and_an_answer_after_stop_is_not_used(self):
        from pathlib import Path
        from types import SimpleNamespace

        from voice_os import assistant
        from voice_os.cancel import CancelToken

        self.assertEqual(assistant._client("k").max_retries, 0)
        token = CancelToken()
        sent: list[str] = []
        response = SimpleNamespace(stop_reason="end_turn", model="claude", content=[SimpleNamespace(
            type="text", text="It turns notes into slides.")], usage=SimpleNamespace(input_tokens=1, output_tokens=1))

        def create(**_kwargs: object) -> object:
            sent.append("sent")
            token.cancel()  # Stop while the request is in flight: its answer comes after Stop
            return response

        client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
        claude = assistant.Assistant(environ={"ANTHROPIC_API_KEY": "k"}, client=lambda _key: client,
                                     key_file=Path("/nonexistent"))
        self.assertEqual(claude.ask("explain", cancel=token).problem, "Stopped.")
        self.assertEqual(claude.ask("explain", cancel=token).problem, "Stopped.")
        self.assertEqual(sent, ["sent"])  # nothing after Stop
        self.assertEqual(claude.ask("explain").text, "It turns notes into slides.")  # no token: as before


if __name__ == "__main__":
    unittest.main()
