"""Per-task model routes: "route <purpose> <providers...>" in config/agent.txt (voice_os.llm, voice_os.report).

Every model here is scripted or a CloudModel with a fake opener; nothing reaches a network or a paid model.
"""

from __future__ import annotations

import http.client
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_autonomy import _plan, _Response, Scripted
from tests.test_browse import NOTES, BrowserDesk, BrowserScreen
from tests.test_engine import Runs
from voice_os.assistant import LocalModel
from voice_os.autopilot import Autopilot
from voice_os.cancel import CancelToken
from voice_os.codehelp import run_summarize_page
from voice_os.llm import PROVIDERS, CloudModel, ModelChain, agent_chain, default_chain, for_purpose, purpose_word
from voice_os.report import PURPOSES, AgentSettings, load_settings
from tests.grants import with_grant

GOAL = "open youtube and play the second kalman filter tutorial"
FULL = _plan(["open youtube", "play the second kalman filter tutorial"],
             {"part": 1, "do": "open you tube"},
             {"part": 2, "do": "search you tube for kalman filter tutorials", "needs": ["s1"]},
             {"part": 2, "do": "play the second video", "needs": ["s2"]})
ROOT = Path(__file__).resolve().parents[1]


class Labeled(Scripted):
    def __init__(self, label: str, *answers: object) -> None:
        super().__init__(*answers)
        self.label = label


def _cloud(name: str, log: Path, seen: list[str]) -> CloudModel:
    provider = next(provider for provider in PROVIDERS if provider.name == name)

    def opener(request, timeout):
        seen.append(name)
        if provider.style == "prompt":
            return _Response(json.dumps({"text": "OK", "model": "economy", "creditsSpent": 1, "balance": 19}).encode())
        return _Response(json.dumps({"model": "m", "choices": [{"message": {"content": "OK"}}], "usage": {}}).encode())

    return CloudModel(provider, environ={provider.key_env: "k"}, opener=opener, usage=log)


class SettingsTests(unittest.TestCase):
    def test_route_lines_are_read_per_purpose_and_odd_ones_send_nothing(self):
        from voice_os.report import CLOSED, settings_problem

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "agent.txt"
            path.write_text("providers groq gemini openrouter\n"
                            "route plan groq gemini   # fast first\n"
                            "route Code OpenRouter groq\n"
                            "route plan gemini\n", encoding="utf-8")
            settings = load_settings(path)
            # A later line for a purpose wins.
            self.assertEqual(settings.routes, (("plan", ("gemini",)), ("code", ("openrouter", "groq"))))
            self.assertEqual(settings.providers, ("groq", "gemini", "openrouter"))
            # GATE-2 fix round 3 (the consent re-check 2's R2-2): an unknown purpose and a route with no provider were
            # passed over; they now make the file send nothing, and say which line.
            for odd in ("route secrets groq", "route check"):
                with self.subTest(line=odd):
                    path.write_text(f"providers groq gemini openrouter\n{odd}\n", encoding="utf-8")
                    self.assertEqual(load_settings(path), CLOSED)
                    self.assertIn(f"line 2 ('{odd}') is not a setting I can read", settings_problem(path))
        self.assertEqual(load_settings(Path(folder) / "none").routes, ())

    def test_the_shipped_routes_name_only_providers_on_the_providers_line(self):
        settings = load_settings(ROOT / "config" / "agent.txt")
        self.assertEqual([purpose for purpose, _names in settings.routes], list(PURPOSES))
        for purpose, names in settings.routes:
            with self.subTest(purpose=purpose):
                self.assertTrue(set(names) <= set(settings.providers) | {"local"}, names)


class ChainTests(unittest.TestCase):
    def test_each_route_has_its_own_order_shares_the_models_and_ends_with_the_local_model(self):
        local = Scripted()
        chain = default_chain(environ={}, key_file=Path("/nonexistent"), local=local, order=["openrouter", "groq", "gemini"],
                              overrides={}, routes={"plan": ["groq", "gemini"], "code": ["openrouter", "groq"],
                                                    "summary": ["local"], "check": ["cerebras"], "bogus": ["groq"]})
        names = {purpose: [model.provider.name if isinstance(model, CloudModel) else "local"
                           for model in models] for purpose, models in chain.routes.items()}
        # Cerebras is not on the providers line, so the check route has nothing and the providers order applies.
        self.assertEqual(names, {"plan": ["groq", "gemini", "local"], "code": ["openrouter", "groq", "local"],
                                 "summary": ["local"]})
        self.assertIs(chain.routes["plan"][0], chain.models[1])
        self.assertEqual([m.provider.name for m in chain.for_purpose("check").models[:3]], ["openrouter", "groq", "gemini"])
        self.assertEqual(chain.for_purpose("plan").purpose, "plan")
        self.assertEqual(chain.for_purpose("whatever you like").purpose, "other")

    def test_for_purpose_leaves_a_model_that_is_not_a_chain_alone(self):
        local = Scripted()
        self.assertIs(for_purpose(local, "code"), local)
        self.assertIsNone(for_purpose(None, "plan"))

    def test_providers_local_keeps_every_route_local(self):
        settings = AgentSettings(providers=("local",), routes=(("plan", ("groq",)), ("code", ("openrouter",))))
        with mock.patch("voice_os.report.load_settings", return_value=settings):
            for purpose in ("", *PURPOSES):
                with self.subTest(purpose=purpose):
                    self.assertEqual([type(model).__name__ for model in agent_chain(purpose).models], ["LocalModel"])

    def test_agent_chain_gives_the_route_for_a_purpose(self):
        settings = AgentSettings(providers=("groq", "gemini"), routes=(("check", ("gemini",)),))
        with mock.patch("voice_os.report.load_settings", return_value=settings):
            check = agent_chain("check")
            whole = agent_chain()
        self.assertEqual([type(model).__name__ for model in check.models], ["CloudModel", "LocalModel"])
        self.assertEqual(check.models[0].provider.name, "gemini")
        self.assertEqual(check.purpose, "check")
        self.assertEqual([m.provider.name for m in whole.models[:2]], ["groq", "gemini"])

    def test_a_route_that_reaches_a_cloud_model_makes_the_whole_chain_count_as_cloud(self):
        with tempfile.TemporaryDirectory() as folder:
            seen: list[str] = []
            groq = _cloud("groq", Path(folder) / "u.jsonl", seen)
            local = Scripted()
            chain = ModelChain([local], routes={"plan": [groq, local]})
            # What may be shown to the planner is decided on the whole chain (voice_os.ptt), so it must say cloud.
            self.assertTrue(chain.cloud)
            self.assertFalse(ModelChain([local]).cloud)
            self.assertIn("Routes: plan Groq openai/gpt-oss-120b.", chain.status())


class PurposeTests(unittest.TestCase):
    def test_each_purpose_reaches_its_route_through_the_real_callers(self):
        planner, checker, other = Labeled("planner", FULL), Labeled("checker", {"parts": []}), Labeled("other")
        chain = ModelChain([other], routes={"plan": [planner], "check": [checker]})
        runs = Runs()
        said = Autopilot(chain, runs.hooks()).start(GOAL)
        self.assertTrue(said.endswith("checked: 2 parts, 3 steps."), said)
        self.assertEqual(len(planner.prompts), 1)
        self.assertEqual(len(checker.prompts), 1)
        self.assertEqual(other.prompts, [])
        # A page summary goes to the summary route.
        summarizer = Labeled("summarizer", "The page explains how to run the installer once.")
        desk = BrowserDesk(["Notes - Mozilla Firefox"])
        ctx = SimpleNamespace(agent_model=ModelChain([other], routes={"summary": [summarizer]}), local_model=None,
                              screen=BrowserScreen(desk, {"Notes - Mozilla Firefox": NOTES}), desktop=desk, notes={},
                              cancel=CancelToken())
        self.assertTrue(run_summarize_page({}, ctx).endswith("run the installer once."))
        self.assertEqual((len(summarizer.prompts), other.prompts), (1, []))

    def test_the_summary_route_decides_whether_page_text_may_leave_this_computer(self):
        with tempfile.TemporaryDirectory() as folder:
            seen: list[str] = []
            groq = _cloud("groq", Path(folder) / "u.jsonl", seen)
            local = Labeled("local", "A local summary.")
            desk = BrowserDesk(["Notes - Mozilla Firefox"])
            ctx = SimpleNamespace(agent_model=ModelChain([local], routes={"summary": [groq, local]}), local_model=None,
                                  screen=BrowserScreen(desk, {"Notes - Mozilla Firefox": NOTES}), desktop=desk, notes={},
                                  cancel=CancelToken())
            with mock.patch("voice_os.report.load_settings", return_value=AgentSettings(cloud_page_text=False)):
                said = run_summarize_page({}, ctx)
            self.assertIn("sending page text to a cloud model is off", said)
            self.assertEqual((seen, local.prompts), ([], []))

    @with_grant("cloud_send")
    def test_the_usage_log_names_the_purpose_as_one_word_and_never_the_prompt(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            seen: list[str] = []
            groq, digest = _cloud("groq", log, seen), _cloud("devdigest", log, seen)
            chain = ModelChain([groq], routes={"code": [digest]})
            chain.for_purpose("plan").ask("plan this: secret words", system="be brief")
            chain.for_purpose("code").ask("explain this file")
            chain.ask("a question")
            groq.ask("direct", purpose="rm -rf /")
            entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(entry["provider"], entry["purpose"]) for entry in entries],
                         [("groq", "plan"), ("devdigest", "code"), ("groq", "other"), ("groq", "other")])
        self.assertNotIn("secret words", log.name + json.dumps(entries))
        self.assertEqual(seen, ["groq", "devdigest", "groq", "groq"])
        self.assertEqual((purpose_word("summary"), purpose_word("Summary of my bank"), purpose_word("")),
                         ("summary", "other", "other"))


class _CutReply(_Response):
    """A reply whose body ends before it is whole: http.client's read() raises IncompleteRead."""

    def read(self, *_args: object) -> bytes:
        raise http.client.IncompleteRead(b'{"choices": [{"mess', 200)


# What a connection lost part way through an answer, or a captive portal, raises: each is an
# http.client.HTTPException and no OSError (None: the reply's read() raises it).
CUTS: dict[str, BaseException | None] = {
    "a bad status line": http.client.BadStatusLine("<html>"),
    "a header line too long": http.client.LineTooLong("header line"),
    "a body cut short": None,
}


def _cut(name: str, log: Path, seen: list[str], error: BaseException | None) -> CloudModel:
    """Provider ``name`` behind a stand-in opener whose reply is cut (``error`` raised, or a body that ends early)."""
    provider = next(provider for provider in PROVIDERS if provider.name == name)

    def opener(request, timeout):
        seen.append(name)
        if error is not None:
            raise error
        return _CutReply()

    return CloudModel(provider, environ={provider.key_env: "k"}, key_file=Path("/nonexistent"), opener=opener,
                      usage=log)


# What the local model's fetch (voice_os.models.http_fetch, over http.client) raises for the same cuts.
LOCAL_CUTS: dict[str, BaseException] = {
    "a bad status line": http.client.BadStatusLine("<html>"),
    "a body cut short": http.client.IncompleteRead(b'{"message": {"cont', 200),
}


def _local_cut(error: BaseException) -> LocalModel:
    """The local model over a stand-in Ollama (no server) that lists one small model and whose chat reply is cut."""

    def fetch(_url, path, _body, _timeout):
        if path == "/api/tags":
            return {"models": [{"name": "qwen3:0.6b", "size": 522_000_000, "capabilities": ["completion"]}]}
        if path in {"/api/ps", "/api/show"}:
            return {"models": []}
        raise error

    return LocalModel(settings=lambda: ("qwen3:0.6b", "http://127.0.0.1:11434"), available_mib=lambda: 4000,
                      fetch=fetch, metrics=None)


class CutAnswerTests(unittest.TestCase):
    """The architecture and reliability review's R2 (2026-11-25): a reply cut short, or a status line that is no HTTP,
    raised out of ModelChain.ask (http.client.HTTPException is no OSError), so the spoken question ended in an
    exception and the next provider was never asked. It is a provider that could not be reached, whose request may
    have left, and the chain moves on."""

    @with_grant("cloud_send")
    def test_a_cut_reply_is_unreachable_in_the_usage_log_and_the_next_provider_answers(self):
        for first in ("groq", "devdigest"):  # an OpenAI-style provider (_ask_model) and the prompt-only one (_ask_prompt)
            for what, error in CUTS.items():
                with self.subTest(provider=first, cut=what), tempfile.TemporaryDirectory() as folder:
                    log = Path(folder) / "usage.jsonl"
                    seen: list[str] = []
                    broken, gemini = _cut(first, log, seen, error), _cloud("gemini", log, seen)
                    chain = ModelChain([broken, gemini])
                    answer = chain.ask("a question")
                    self.assertEqual((answer.text, answer.problem), ("OK", ""))
                    self.assertEqual(seen, [first, "gemini"])
                    self.assertEqual(chain.attempts, [(broken.label, True, False), (gemini.label, True, True)])
                    entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
                    self.assertEqual([(entry["provider"], entry["ok"], entry["problem"]) for entry in entries],
                                     [(first, False, "unreachable"), ("gemini", True, "")])

    @with_grant("cloud_send")
    def test_alone_it_is_a_problem_whose_request_may_have_reached_the_provider(self):
        for first in ("groq", "devdigest"):
            for what, error in CUTS.items():
                with self.subTest(provider=first, cut=what), tempfile.TemporaryDirectory() as folder:
                    model = _cut(first, Path(folder) / "usage.jsonl", [], error)
                    answer = model.ask("a question")
                    self.assertEqual((answer.text, answer.problem),
                                     ("", f"I could not reach {model.provider.label}. Check the network."))
                    self.assertTrue(answer.sent)
                    said = ModelChain([model]).ask("a question")
                    self.assertEqual((said.problem, said.sent), (answer.problem, True))

    def test_the_local_model_alone_answers_with_the_problem_and_the_chain_moves_on(self):
        """The bare LocalModel (what llm.files_model hands the window when cloud_files is "no") contains the cut
        itself, as every member of a chain does; asked through a chain, the next model answers."""
        for what, error in LOCAL_CUTS.items():
            with self.subTest(cut=what):
                alone = _local_cut(error).ask("a question")
                self.assertEqual((alone.text, alone.problem, alone.sent),
                                 ("", "The local model server stopped answering.", True))
                after = Labeled("after", "From the next model.")
                chain = ModelChain([_local_cut(error), after])
                answer = chain.ask("a question")
                self.assertEqual((answer.text, answer.problem), ("From the next model.", ""))
                self.assertEqual(chain.attempts, [("the local model", False, False), ("after", False, True)])

if __name__ == "__main__":
    unittest.main()
