"""A per-day spend cap per provider (detailed-b LLM-004, NFR-012 cap part; aios-spec AIOS-G3).

"spend_cap <provider> <amount>" in config/agent.txt caps what a provider may cost in one day, read from the usage log
(state/logs/model-usage.jsonl); no line, no cap. Every model here is a CloudModel with a fake opener and a usage log in
a temporary folder, and the day is a fake clock: nothing reaches a network or a paid model.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from tests.grants import with_grant
from tests.test_autonomy import _Response, Scripted
from tests.test_controls import _actor
from voice_os.llm import PROVIDERS, CloudModel, ModelChain, cap_notices, default_chain, usage_summary
from voice_os.report import CLOSED, load_settings, settings_problem

DAY, NEXT_DAY = "2026-11-26", "2026-11-27"
CAPPED = "OpenRouter reached today's spend cap of 0.5 dollars, so the next model answers until tomorrow."


def _line(provider: str, cost: float = 0.0, day: str = DAY, **more: object) -> str:
    entry = {"ts": f"{day}T09:00:00", "provider": provider, "model": "m", "purpose": "plan", "ok": True,
             "seconds": 1.0, "problem": "", "input_tokens": 1, "output_tokens": 1, "cost_usd": cost, **more}
    return json.dumps(entry) + "\n"


class Day:
    """The fake clock of the day: what ``CloudModel.today`` reads."""

    def __init__(self, day: str = DAY) -> None:
        self.day = day

    def __call__(self) -> str:
        return self.day


def _cloud(name: str, log: Path | None, seen: list[str], cap: float | None = None, cost: float = 0.0,
           today: Day | None = None) -> CloudModel:
    provider = next(provider for provider in PROVIDERS if provider.name == name)

    def opener(request, timeout):
        seen.append(name)
        if provider.style == "prompt":
            return _Response(json.dumps({"text": f"OK from {name}", "model": "economy", "creditsSpent": 1,
                                         "balance": 19}).encode())
        return _Response(json.dumps({"model": "m", "choices": [{"message": {"content": f"OK from {name}"}}],
                                     "usage": {"cost": cost}}).encode())

    return CloudModel(provider, environ={provider.key_env: "k"}, opener=opener, usage=log, spend_cap=cap,
                      today=today or Day())


def _entries(log: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


class CapTests(unittest.TestCase):
    @with_grant("cloud_send")
    def test_a_reached_cap_is_said_once_and_the_chain_moves_on(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            # Today 0.30 + 0.25 dollars at OpenRouter; yesterday's 5 dollars and Groq's cost do not count.
            log.write_text(_line("openrouter", 0.30) + _line("openrouter", 5.0, day="2026-11-25")
                           + _line("groq", 9.0) + _line("openrouter", 0.25), encoding="utf-8")
            seen: list[str] = []
            day = Day()
            capped, groq = _cloud("openrouter", log, seen, cap=0.5, today=day), _cloud("groq", log, seen, today=day)
            chain = ModelChain([capped, groq])
            self.assertEqual(chain.label, groq.label)  # who answers now names the model really asked
            answer = chain.ask("a question")
            self.assertEqual((answer.text, answer.problem), ("OK from groq", ""))
            self.assertEqual(seen, ["groq"])  # OpenRouter was never asked
            self.assertEqual(cap_notices(chain), CAPPED)
            self.assertEqual(cap_notices(chain), "")  # said once
            chain.ask("another question")
            self.assertEqual((seen, cap_notices(chain)), (["groq", "groq"], ""))
            marks = [entry for entry in _entries(log) if entry["problem"] == "spend cap"]
            self.assertEqual([(entry["provider"], str(entry["ts"])[:10]) for entry in marks], [("openrouter", DAY)])
            # A restart on the same day: still capped, and nothing is said again.
            again = _cloud("openrouter", log, seen, cap=0.5, today=Day())
            self.assertIn("spend cap", again.ready())
            self.assertEqual(cap_notices(ModelChain([again])), "")
            # The next day OpenRouter answers again.
            day.day = NEXT_DAY
            self.assertEqual(chain.ask("a third question").text, "OK from openrouter")
            self.assertEqual(cap_notices(chain), "")

    @with_grant("cloud_send")
    def test_no_cap_line_changes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "agent.txt"
            path.write_text("providers openrouter groq\ncloud_files yes\n", encoding="utf-8")
            self.assertEqual((load_settings(path).spend_caps, settings_problem(path)), ((), ""))
            log = Path(folder) / "usage.jsonl"
            log.write_text(_line("openrouter", 500.0), encoding="utf-8")
            seen: list[str] = []
            model = _cloud("openrouter", log, seen)  # no cap: what it spent today does not matter
            chain = ModelChain([model, _cloud("groq", log, seen)])
            self.assertEqual((model.ready(), chain.label), ("", model.label))
            self.assertEqual(chain.ask("a question").text, "OK from openrouter")
            self.assertEqual((seen, cap_notices(chain)), (["openrouter"], ""))
            self.assertNotIn("spend cap", chain.status())
            self.assertFalse(any(entry["problem"] == "spend cap" for entry in _entries(log)))
            # The chain the app builds with no caps has none.
            built = default_chain(environ={"OPENROUTER_API_KEY": "k"}, order=["openrouter"], overrides={},
                                  usage=log)
            self.assertEqual([member.spend_cap for member in built.models], [None])

    @with_grant("cloud_send")
    def test_the_cap_is_reached_by_its_own_answers(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            seen: list[str] = []
            chain = ModelChain([_cloud("openrouter", log, seen, cap=0.5, cost=0.3), _cloud("groq", log, seen)])
            said = [chain.ask("a question").text for _ in range(3)]
            # 0 and 0.3 are under the cap; after 0.6 the next model answers. One request may go past the cap.
            self.assertEqual(said, ["OK from openrouter", "OK from openrouter", "OK from groq"])
            self.assertEqual(cap_notices(chain), CAPPED)

    @with_grant("cloud_send")
    def test_a_credit_priced_provider_is_capped_in_credits(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            log.write_text(_line("devdigest", credits=1, balance=19) + _line("devdigest", credits=1, balance=18),
                           encoding="utf-8")
            seen: list[str] = []
            chain = ModelChain([_cloud("devdigest", log, seen, cap=2), _cloud("groq", log, seen)])
            self.assertEqual(chain.ask("a question").text, "OK from groq")
            self.assertEqual(cap_notices(chain), "Developers Digest reached today's spend cap of 2 credits, so the "
                                                 "next model answers until tomorrow.")

    @with_grant("cloud_send")
    def test_with_telemetry_off_there_is_no_cap_and_no_notice(self):
        seen: list[str] = []
        model = _cloud("openrouter", None, seen, cap=0.0)  # restricted.quiet: usage is None
        self.assertEqual(model.ready(), "")
        self.assertEqual(model.ask("a question").text, "OK from openrouter")
        self.assertEqual(cap_notices(model), "")

    def test_status_and_the_chain_s_problem_say_it(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            log.write_text(_line("openrouter", 1.0), encoding="utf-8")
            alone = ModelChain([_cloud("openrouter", log, [], cap=0.5)])
            answer = alone.ask("a question")
            self.assertIn("OpenRouter reached today's spend cap of 0.5 dollars", answer.problem)
            self.assertFalse(answer.sent)
            local = Scripted(problem="The local model is not running.")
            chain = ModelChain([_cloud("openrouter", log, [], cap=0.5), local])
            self.assertIn("spend cap", chain.ask("a question").problem)
            self.assertIn("Spend cap reached today: OpenRouter.", chain.status())
            # The day's mark is not a request: the fake day's use still counts the one request. Read on that day, not
            # through status(), whose usage line counts the machine's date (the test failed when the date moved on).
            self.assertIn("Today: 1 cloud request,", usage_summary(log, day=DAY))

    def test_the_log_is_read_once_then_only_what_was_added(self):
        """ready() is asked several times a turn: the log is read once, then only from where the last read ended."""
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            log.write_text(_line("openrouter", 0.3), encoding="utf-8")
            model = _cloud("openrouter", log, [], cap=0.5)
            with _reads() as reads:
                for _ in range(5):
                    self.assertEqual(model.ready(), "")
            # The first ready() read the turned-over file (absent) and the log from its start; the others nothing.
            self.assertEqual(reads, [(log.name + ".1", 0), (log.name, 0)])
            ended = log.stat().st_size
            with log.open("a", encoding="utf-8") as handle:  # another process's request
                handle.write(_line("openrouter", 0.3))
            with _reads() as reads:
                self.assertIn("spend cap", model.ready())
            self.assertEqual(reads, [(log.name, ended)])

    def test_the_turned_over_log_still_counts_today(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            log.with_name(log.name + ".1").write_text(_line("openrouter", 0.4), encoding="utf-8")
            log.write_text(_line("openrouter", 0.2), encoding="utf-8")
            self.assertIn("spend cap", _cloud("openrouter", log, [], cap=0.5).ready())


class SettingsTests(unittest.TestCase):
    def test_spend_cap_lines_are_read_and_a_bad_one_sends_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "agent.txt"
            path.write_text("providers openrouter devdigest\nspend_cap openrouter 0.50   # dollars a day\n"
                            "spend-cap: devdigest 20\nspend_cap openrouter 1\n", encoding="utf-8")
            self.assertEqual(settings_problem(path), "")
            # A later line for the same provider replaces an earlier one, like every other setting.
            self.assertEqual(dict(load_settings(path).spend_caps), {"openrouter": 1.0, "devdigest": 20.0})
            # The other spellings every setting takes (fix round 3, R2-2) read like the plain line.
            for spelled in ("spend-cap: openrouter 0.5", "spend_cap=openrouter 0.5", "SPEND_CAP openrouter 0.5"):
                with self.subTest(line=spelled):
                    path.write_text(f"providers openrouter\n{spelled}\n", encoding="utf-8")
                    self.assertEqual((dict(load_settings(path).spend_caps), settings_problem(path)),
                                     ({"openrouter": 0.5}, ""))
            # A cap line that cannot be read never means "no cap": the file reads CLOSED, so nothing is spent.
            for bad in ("spend_cap openruter 1", "spend_cap openrouter ten", "spend_cap openrouter -1",
                        "spend_cap openrouter", "spend_cap openrouter 1 dollars", "spend_cap openrouter nan",
                        "spend_cap openrouter inf", "spend_cap local 1", "spend_cap openrouter $1", "spend_cap"):
                with self.subTest(line=bad):
                    path.write_text(f"providers openrouter\n{bad}\n", encoding="utf-8")
                    self.assertEqual(load_settings(path), CLOSED)
                    self.assertIn("line 2", settings_problem(path))

    def test_the_app_s_chain_carries_the_caps(self):
        with tempfile.TemporaryDirectory() as folder:
            chain = default_chain(environ={"OPENROUTER_API_KEY": "k", "GROQ_API_KEY": "k"},
                                  order=["openrouter", "groq"], overrides={}, usage=Path(folder) / "u.jsonl",
                                  spend_caps={"openrouter": 0.5}, routes={"plan": ["groq", "openrouter"]})
            self.assertEqual([member.spend_cap for member in chain.models], [0.5, None])
            self.assertIs(chain.routes["plan"][1], chain.models[0])  # one object per provider on every route


class SpokenTests(unittest.TestCase):
    def test_an_actor_says_the_cap_at_the_start_of_one_reply_and_not_the_next(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            log.write_text(_line("openrouter", 1.0), encoding="utf-8")
            chain = ModelChain([_cloud("openrouter", log, [], cap=0.5), Scripted()])
            actor = _actor(agent_model=chain, local_model=chain)
            first = actor.accept("model status")
            self.assertTrue(first.startswith(CAPPED), first)
            self.assertIn("Spend cap reached today: OpenRouter.", first)
            second = actor.accept("model status")
            self.assertNotIn("so the next model answers until tomorrow", second)
            self.assertIn("Spend cap reached today: OpenRouter.", second)  # status still says it

    def test_an_actor_with_telemetry_off_has_no_cap_to_say(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            log.write_text(_line("openrouter", 1.0), encoding="utf-8")
            chain = ModelChain([_cloud("openrouter", log, [], cap=0.5), Scripted()])
            actor = _actor(agent_model=chain, local_model=chain, read_only=True)  # restricted.quiet: usage None
            said = actor.accept("model status")
            self.assertNotIn("spend cap", said)


@contextmanager
def _reads() -> Iterator[list[tuple[str, int]]]:
    """Each read of a usage log a DaySpend makes, as (file name, the offset it read from)."""
    from voice_os import llm

    original = llm.DaySpend._take
    reads: list[tuple[str, int]] = []

    def counted(spend: llm.DaySpend, path: Path, start: int) -> int:
        reads.append((path.name, start))
        return original(spend, path, start)

    with mock.patch.object(llm.DaySpend, "_take", counted):
        yield reads


if __name__ == "__main__":
    unittest.main()
