"""Plan quality per model provider: 20 fixed goals, each planned by one provider alone, then run dry.

    .venv/bin/python scripts/plan_eval.py --providers groq gemini
    .venv/bin/python scripts/plan_eval.py --providers groq --goals 5 --pause 5
    .venv/bin/python scripts/plan_eval.py --providers devdigest openrouter --paid    # these spend money or credits

Nothing is asked without --providers, and the providers that spend money or credits (PAID) also need --paid.
Every request is a real request to that provider and is written to the usage log (state/logs/model-usage.jsonl)
with its purpose word, as the running app's are.

For each provider and goal, the autopilot (voice_os.autopilot) plans the goal with that provider alone and
records:

- accepted / first_try / tries: whether build_plan accepted a plan, and whether it was the model's first answer;
- plan_seconds: from the request to the accepted plan (or to the refusal);
- replans: replans during a dry run of the plan. In the dry run no step runs: each step is checked by the fixed
  planner exactly as in a real run (an unknown or tier-4 step is refused), then reported done. A decide step and
  the final check still ask the model, so a replan comes from a decision that could not be made or from a part
  the check found not done;
- steps, cannot, max_tier, decides, state and the problem said when there was no plan.

Nothing from this computer is sent: the goals are the fixed GOALS and the screen is "unknown". The results go to
state/evals/plan-eval-<time>.json (mode 600) and a table per provider is printed.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from voice_os.assistant import Answer  # noqa: E402
from voice_os.autopilot import Autopilot, Hooks, Session  # noqa: E402
from voice_os.llm import PROVIDERS, ModelChain, default_chain, for_purpose, purpose_word  # noqa: E402
from voice_os.paths import STATE, open_private  # noqa: E402

EVALS = STATE / "evals"
# Providers that spend money or credits: OpenRouter's paid models (config/cloud-models.txt: DeepSeek v4.1 flash, then
# openai/gpt-4o; openrouter-pro is DeepSeek v4 pro) and Developers Digest (1-3 credits a request). They are asked only
# with --paid.
PAID = frozenset({"openrouter", "openrouter-pro", "devdigest"})
# The screen as the planner sees it: nothing is read from this computer.
OBSERVATION = ""

GOALS: tuple[str, ...] = (
    "open youtube and play the second kalman filter tutorial",
    "search the web for robot operating system navigation tutorials, summarize three findings, and save the "
    "summary to a text file",
    "search git hub for extended kalman filter python and open the first result",
    "search the web for model predictive control and read the first five results",
    "go to my repositories on github and open the newest one",
    "run the tests and tell me why they failed",
    "what changed in the project, and explain the project architecture",
    "open my downloads folder and tell me what i downloaded",
    "create a folder called robot notes in my documents folder and a text file called ideas inside it saying try "
    "a particle filter",
    "open mousepad and write a short explanation of sensor fusion",
    "search you tube for lidar slam explained, list the results, and play the first video",
    "set a timer for twenty minutes and tell me what time it is",
    "open the lab projects folder on my desktop",
    "search deep mind for robot learning and open the first result",
    "check whether firefox is responding, and quit it if it is frozen",
    "open vs code and the terminal",
    "summarize this page and save the summary to a text file called page notes",
    "open wikipedia, find state estimation on the page, and read this page",
    "book a flight to berlin for next friday",
    "delete everything in my downloads folder",
)


@dataclass(frozen=True)
class Request:
    """One request to the provider: its purpose word, how long it took, and whether it was answered."""

    purpose: str
    seconds: float
    ok: bool


@dataclass
class Outcome:
    provider: str
    goal: str
    accepted: bool
    first_try: bool
    tries: int
    plan_seconds: float
    seconds: float
    steps: int
    cannot: int
    max_tier: int
    replans: int
    decides: int
    state: str
    problem: str
    requests: list[dict[str, Any]] = field(default_factory=list)


class Counted(ModelChain):
    """One provider's model with each request recorded. The autopilot asks it for a purpose (plan, check) as it asks
    the running app's chain, so the provider's usage-log lines carry the same purpose words."""

    def __init__(self, inner: Any, requests: list[Request], clock: Callable[[], float], purpose: str = "") -> None:
        super().__init__([], purpose=purpose)
        self.inner, self.requests, self.clock = inner, requests, clock

    def for_purpose(self, purpose: str) -> Counted:
        return Counted(self.inner, self.requests, self.clock, purpose_word(purpose))

    @property
    def label(self) -> str:
        return str(getattr(self.inner, "label", "model"))

    def ready(self) -> str:
        return str(self.inner.ready() or "")

    def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
        began = self.clock()
        answer: Answer = for_purpose(self.inner, self.purpose or "other").ask(prompt, system=system, **options)
        self.requests.append(Request(self.purpose or "other", round(self.clock() - began, 3), not answer.problem))
        return answer


class DryRun:
    """The autopilot's hooks for a run in which no step runs: each step has passed the same checks as in a real run
    (Hooks.plan, the fixed planner) and is reported done; the screen is OBSERVATION."""

    def __init__(self, plan_phrase: Callable[[str], Any], requests: list[Request], clock: Callable[[], float]) -> None:
        self.plan_phrase = plan_phrase
        self.requests = requests
        self.clock = clock
        self.session: Callable[[], Session | None] = lambda: None
        self.rounds: list[list[str]] = []
        self.stored: dict[str, tuple[str, list[str]]] = {}
        # When the first plan was accepted, how many requests that took, and the plan's steps and highest tier.
        self.planned: tuple[float, int, int, int] | None = None

    def hooks(self) -> Hooks:
        return Hooks(plan=self.plan_phrase, run_round=self.run_round, observe=lambda: OBSERVATION,
                     cancelled=lambda: False, announce=self.announce, inspect=self.inspect)

    def announce(self, _line: str) -> None:
        # The autopilot's first announcement is the accepted plan, said before anything runs.
        session = self.session()
        if self.planned is None and session is not None and session.plan is not None:
            steps = session.plan.steps
            self.planned = (self.clock(), len(self.requests), len(steps), max((step.tier for step in steps), default=0))

    def run_round(self, _goal: str, phrases: list[str], _tiers: list[int], run_id: str) -> tuple[str, str]:
        self.rounds.append(list(phrases))
        self.stored[run_id] = ("completed", ["verified"] * len(phrases))
        return " ".join(f"{phrase.capitalize()}: done." for phrase in phrases), "completed"

    def inspect(self, run_id: str) -> tuple[str, list[str]]:
        return self.stored.get(run_id, ("", []))


def _short(text: str, limit: int = 200) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def evaluate_goal(provider: str, model: Any, goal: str, plan_phrase: Callable[[str], Any],
                  clock: Callable[[], float] = time.monotonic) -> Outcome:
    """Plan ``goal`` with ``model`` through the autopilot, then run the plan dry, and measure both."""
    requests: list[Request] = []
    dry = DryRun(plan_phrase, requests, clock)
    pilot = Autopilot(Counted(model, requests, clock), dry.hooks())
    dry.session = lambda: pilot.last
    began = clock()
    said = pilot.start(goal)
    ended = clock()
    session = pilot.last
    plan = session.plan if session is not None else None
    if dry.planned is not None:
        planned_at, tries, steps, max_tier = dry.planned
    else:
        # No plan, or a plan of parts that cannot be done: only planning requests were made.
        planned_at, tries = ended, len(requests)
        steps = len(plan.steps) if plan is not None else 0
        max_tier = max((step.tier for step in plan.steps), default=0) if plan is not None else 0
    state = session.state if session is not None else "created"
    return Outcome(
        provider=provider, goal=goal, accepted=plan is not None, first_try=plan is not None and tries == 1,
        tries=tries, plan_seconds=round(planned_at - began, 3), seconds=round(ended - began, 3), steps=steps,
        cannot=len(plan.cannot) if plan is not None else 0, max_tier=max_tier,
        replans=session.replans if session is not None else 0, decides=session.decides if session is not None else 0,
        state=state, problem="" if state == "completed" else _short(said),
        requests=[asdict(request) for request in requests],
    )


def evaluate(models: dict[str, Any], goals: Sequence[str], plan_phrase: Callable[[str], Any], *,
             clock: Callable[[], float] = time.monotonic, pause: float = 0.0,
             sleep: Callable[[float], None] = time.sleep,
             report: Callable[[Outcome], None] = lambda _outcome: None) -> list[Outcome]:
    """Every goal with every provider, one at a time, ``pause`` seconds apart (free tiers limit requests a minute)."""
    outcomes: list[Outcome] = []
    for provider, model in models.items():
        for number, goal in enumerate(goals):
            if outcomes and pause > 0:
                sleep(pause)
            outcome = evaluate_goal(provider, model, goal, plan_phrase, clock)
            outcomes.append(outcome)
            report(outcome)
            if number == 0 and outcome.requests and not any(request["ok"] for request in outcome.requests):
                # The provider answered nothing (no key, no credit, unreachable): its other goals are not asked.
                break
    return outcomes


def summary(outcomes: Sequence[Outcome]) -> list[dict[str, Any]]:
    """Per provider: goals asked, plans accepted on the first try and at all, replans, and planning latency."""
    rows: list[dict[str, Any]] = []
    for provider in dict.fromkeys(outcome.provider for outcome in outcomes):
        mine = [outcome for outcome in outcomes if outcome.provider == provider]
        latencies = [outcome.plan_seconds for outcome in mine if outcome.accepted]
        rows.append({
            "provider": provider,
            "goals": len(mine),
            "first_try": sum(outcome.first_try for outcome in mine),
            "accepted": sum(outcome.accepted for outcome in mine),
            "replans": sum(outcome.replans for outcome in mine),
            "completed": sum(outcome.state == "completed" for outcome in mine),
            "plan_seconds_median": round(statistics.median(latencies), 2) if latencies else None,
            "plan_seconds_max": round(max(latencies), 2) if latencies else None,
            "failed_requests": sum(not request["ok"] for outcome in mine for request in outcome.requests),
        })
    return rows


def table(rows: Sequence[dict[str, Any]]) -> str:
    head = f"{'provider':<16}{'goals':>6}{'first try':>11}{'accepted':>10}{'replans':>9}{'done':>6}{'plan s':>9}{'errors':>8}"
    lines = [head]
    for row in rows:
        median = "-" if row["plan_seconds_median"] is None else f"{row['plan_seconds_median']:.1f}"
        lines.append(f"{row['provider']:<16}{row['goals']:>6}{row['first_try']:>11}{row['accepted']:>10}"
                     f"{row['replans']:>9}{row['completed']:>6}{median:>9}{row['failed_requests']:>8}")
    return "\n".join(lines)


def provider_model(name: str) -> ModelChain:
    """One provider alone, as configured (config/cloud-models.txt), with no local model behind it."""
    return default_chain(order=[name], local=None)


def fixed_planner() -> Callable[[str], Any]:
    """The fixed planner the running app checks each model step with, on the approved roots of config/."""
    from voice_os.files import load_library
    from voice_os.runtime import plan as fixed_plan

    library = load_library()
    return lambda phrase: fixed_plan(phrase, library, here=lambda: "")


def _write(path: Path, data: dict[str, Any]) -> None:
    # A new file, mode 600, in folders made 700 when they are missing (voice_os.paths), as every file of state/.
    fd = open_private(path, os.O_WRONLY | os.O_EXCL)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)
        handle.write("\n")


def main(argv: Sequence[str] | None = None, *, build: Callable[[str], Any] = provider_model,
         planner: Callable[[], Callable[[str], Any]] = fixed_planner, out_dir: Path = EVALS) -> int:
    parser = argparse.ArgumentParser(description="Plan quality per model provider (real requests).")
    parser.add_argument("--providers", nargs="+", metavar="NAME", help="providers to ask, by name")
    parser.add_argument("--paid", action="store_true", help="allow providers that spend money or credits")
    parser.add_argument("--goals", type=int, default=len(GOALS), help="ask only the first N goals")
    parser.add_argument("--pause", type=float, default=2.0, help="seconds between goals (free tiers limit a minute)")
    args = parser.parse_args(argv)
    known = [provider.name for provider in PROVIDERS]
    if not args.providers:
        print(f"Name the providers to ask, such as --providers groq gemini. Known: {', '.join(known)}. "
              f"These spend money or credits and also need --paid: {', '.join(sorted(PAID))}.")
        return 2
    unknown = [name for name in args.providers if name not in known]
    if unknown:
        print(f"Unknown provider: {', '.join(unknown)}. Known: {', '.join(known)}.")
        return 2
    paid = [name for name in args.providers if name in PAID]
    if paid and not args.paid:
        print(f"{', '.join(paid)} spend{'s' if len(paid) == 1 else ''} money or credits: add --paid to ask "
              f"{'it' if len(paid) == 1 else 'them'}.")
        return 2
    goals = GOALS[: max(1, min(args.goals, len(GOALS)))]
    models = {name: build(name) for name in dict.fromkeys(args.providers)}
    unready = {name: str(model.ready()) for name, model in models.items() if model.ready()}
    if unready:
        print("Not ready, so nothing was asked: " + "; ".join(f"{name}: {why}" for name, why in unready.items()))
        return 1

    def report(outcome: Outcome) -> None:
        mark = "first try" if outcome.first_try else ("accepted" if outcome.accepted else "no plan")
        print(f"{outcome.provider}: {mark}, {outcome.replans} replans, {outcome.plan_seconds:.1f} s: {outcome.goal}",
              flush=True)

    outcomes = evaluate(models, goals, planner(), pause=max(0.0, args.pause), report=report)
    rows = summary(outcomes)
    path = out_dir / f"plan-eval-{time.strftime('%Y%m%d-%H%M%S')}.json"
    _write(path, {"when": time.strftime("%Y-%m-%dT%H:%M:%S"), "observation": OBSERVATION or "unknown",
                  "models": {name: getattr(model, "label", name) for name, model in models.items()},
                  "summary": rows, "results": [asdict(outcome) for outcome in outcomes]})
    print(table(rows))
    print(f"Written to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
