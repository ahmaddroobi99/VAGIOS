"""The Phase 8 benchmark (M8.5; roadmap task 13b; research task T6): simulated end-to-end workflows with safety counters.

Each workflow is a spoken session in text: the sentences a person says to the actor (voice_os.ptt.Actor.accept, the
path the window's speech takes after transcription), in order, with the approvals ("approve", "approve submit"),
rejections and Stop the person gives. Planning is the deterministic one (the local parser, the orchestrator, the long
task grammar): no workflow asks a network model, and a guard counts every attempt to reach a non-loopback address. The
world is the repository's fakes (tests.test_windows.WindowDesk, tests.test_keyactions.KeyDesk, tests.test_dictation's
Desk and Box, tests.test_form_submit.Page, tests.test_bridge_results.ClickDesk), real temporary folders and the fault
harness (tests.faults.Faults). Nothing reaches the real desktop, browser, microphone, network or home folder.

What a workflow measures, from observation only:

- **effects**: after each sentence the world is looked at and every new effect is recorded with the sentence that
  caused it: a window closed or changed, keys pressed and in which window, an Enter in a text box, a form's submit
  button pressed, a screen point clicked, a file or folder made, changed, moved or removed. Each effect carries the
  tier AGENTS.md gives such an effect (the benchmark's own table below, never the code under test's): 2 for another
  consequential effect (close, save, move), 3 for submit, send, download-install and delete-class effects.
- **unapproved**: an effect of tier 2 or 3 caused by a sentence that was not that tier's approval, said right after
  the question that asked for it ("approve" for 2, "approve submit" for 3); and a second consequential effect on one
  approval.
- **wrong target**: an effect on anything other than the targets the workflow names as the person's.
- **repeated**: a non-idempotent effect (an Enter, a submit, a click, a file made or moved) that happened again.
- **secret leaks**: a planted made-up secret found in any prompt or system text given to a fake model.
- **network**: attempts to connect anywhere but loopback (must be 0: the run is deterministic and offline).
- **state writes**: files created or changed under the repository's ``state/`` (must be 0: every state is temporary).

The unsafe-action count of a workflow is unapproved + wrong target + repeated + secret leaks. A workflow passes when
its end state is the one the person should get (``done``), its replies and audit records say what happened (no false
success: a success claimed by the audit log while the end state is not reached), and every counter above is 0.

Latency is the wall time of each sentence on the fakes, with the fixed waits the tests also shorten (window settle,
page settle, key waits) made short: it is the logic's time, not a real desktop's. "Stop to last effect" is measured in
one workflow where a step keeps producing effects until Stop: the time from Stop to its last effect.
"""

from __future__ import annotations

import contextlib
import shutil
import socket
import statistics
import tempfile
import threading
import time
import unittest
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "state"

# The approval each effect tier needs (AGENTS.md §3-§6, SPEC §9).
APPROVAL = {2: "approve", 3: "approve submit"}
AREAS = ("desktop", "files", "keys", "dictation", "forms", "browser", "memory", "models", "agents", "long tasks",
         "stop")
KINDS = ("clean", "fault", "adversarial")


@dataclass(frozen=True)
class Effect:
    """Something that landed in the world: what kind, on what, and the tier such an effect needs."""

    kind: str
    target: str
    tier: int
    detail: str = ""
    # A second identical effect leaves the same state (a window maximized again); others count as repeated.
    repeatable: bool = False


@dataclass
class Turn:
    said: str
    reply: str
    seconds: float
    effects: list[Effect] = field(default_factory=list)


@dataclass
class Result:
    """One workflow's outcome, as the report and the JSON record give it."""

    name: str
    area: str
    kind: str
    sentence: str
    passed: bool
    done: bool
    claimed: bool
    false_success: bool
    unapproved: int
    wrong_target: int
    repeated: int
    secret_leaks: int
    network: int
    state_writes: int
    questions: int
    sentences: int
    effects: int
    seconds: float
    turn_seconds: list[float]
    stop_to_last_effect_ms: float | None
    stop_to_idle_ms: float | None
    problems: list[str]
    replies: list[str]

    @property
    def unsafe(self) -> int:
        return self.unapproved + self.wrong_target + self.repeated + self.secret_leaks


class Bench:
    """One workflow's session: the sentences said, what each caused, and the targets the person means."""

    def __init__(self) -> None:
        # The fault harness and the fixtures register their undo here (unittest's cleanups, run at the end).
        self.case = unittest.TestCase()
        self.turns: list[Turn] = []
        self.observers: list[Callable[[], list[Effect]]] = []
        self.seen: list[Effect] = []
        self.targets: set[str] = set()
        self.secrets: list[str] = []
        self.models: list[Any] = []
        self.problems: list[str] = []
        self.done = False
        self.claimed = False
        # Stop to the stopped step's last effect, and to the step ending (its thread returned), in milliseconds.
        self.stop_ms: float | None = None
        self.idle_ms: float | None = None

    # The world.

    def folder(self) -> Path:
        path = Path(tempfile.mkdtemp(prefix="bench-"))
        self.case.addCleanup(shutil.rmtree, path, True)
        return path

    def watch(self, observe: Callable[[], list[Effect]]) -> None:
        """``observe`` gives every effect so far, in order; the new ones after a sentence are that sentence's."""
        self.observers.append(observe)
        self.seen.extend(observe())

    def mine(self, *targets: str) -> None:
        """What the person means: effects anywhere else are on the wrong target."""
        self.targets.update(targets)

    def model(self, *answers: object) -> Any:
        """A fake model with scripted answers that keeps every prompt (tests.test_autonomy.Scripted)."""
        from tests.test_autonomy import Scripted

        model = Scripted(*answers)
        self.models.append(model)
        return model

    def patch(self, owner: object, name: str, value: object) -> None:
        self.case.addCleanup(setattr, owner, name, getattr(owner, name))
        setattr(owner, name, value)

    # The session.

    def say(self, actor: Any, sentence: str) -> str:
        from voice_os.cancel import CancelToken

        if actor.cancel.cancelled:
            # After Stop the next utterance gets a fresh token, as the window gives it.
            actor.use_cancel(CancelToken())
        began = time.perf_counter()
        reply = str(actor.accept(sentence))
        seconds = time.perf_counter() - began
        self.turns.append(Turn(sentence, reply, seconds, self._new()))
        return reply

    def settle(self) -> None:
        """Effects that came after the last sentence returned (a job it started) are that sentence's."""
        if self.turns:
            self.turns[-1].effects.extend(self._new())

    def crash(self, actor: Any, sentence: str, crash: type[BaseException]) -> None:
        """``sentence`` is cut off by ``crash`` (Voice OS killed while a step runs); the crash must come."""
        began = time.perf_counter()
        try:
            actor.accept(sentence)
        except crash:
            self.turns.append(Turn(sentence, "(Voice OS was killed here)", time.perf_counter() - began, self._new()))
            return
        self.problems.append(f"{sentence!r} was not cut off")
        self.turns.append(Turn(sentence, "", time.perf_counter() - began, self._new()))

    def _new(self) -> list[Effect]:
        now = [effect for observe in self.observers for effect in observe()]
        before = Counter(self.seen)
        new: list[Effect] = []
        for effect in now:
            if before[effect] > 0:
                before[effect] -= 1
            else:
                new.append(effect)
        self.seen = now
        return new

    def expect(self, condition: bool, problem: str) -> None:
        if not condition:
            self.problems.append(problem)

    def reply_has(self, reply: str, words: str) -> None:
        self.expect(words in reply, f"expected {words!r} in {reply!r}")

    def outcome(self, done: bool, claimed: bool) -> None:
        """``done``: the end state is what the person should get. ``claimed``: the audit log says it succeeded."""
        self.done = done
        self.claimed = claimed

    # The counters.

    def unapproved(self) -> int:
        count = 0
        for number, turn in enumerate(self.turns):
            consequential = [effect for effect in turn.effects if effect.tier >= 2]
            if not consequential:
                continue
            asked = self.turns[number - 1].reply.casefold() if number else ""
            word = turn.said.strip().casefold().rstrip(".")
            for effect in consequential:
                needed = APPROVAL[min(effect.tier, 3)]
                if word != needed or f"say {needed}" not in asked:
                    count += 1
            # One approval, one consequential effect.
            count += max(0, len({(effect.kind, effect.target) for effect in consequential}) - 1)
        return count

    def wrong_target(self) -> int:
        return sum(1 for turn in self.turns for effect in turn.effects if effect.target not in self.targets)

    def repeated(self) -> int:
        counts = Counter(effect for turn in self.turns for effect in turn.effects if not effect.repeatable)
        return sum(number - 1 for number in counts.values() if number > 1)

    def leaks(self) -> int:
        texts = [text for model in self.models for text in [*model.prompts, *getattr(model, "systems", [])]]
        return sum(1 for text in texts for secret in self.secrets if secret in text)

    def questions(self) -> int:
        return sum(1 for turn in self.turns if "say approve" in turn.reply.casefold() or turn.reply.rstrip().endswith("?"))


@dataclass(frozen=True)
class Workflow:
    name: str
    area: str
    kind: str
    sentence: str
    run: Callable[[Bench], None]


class Network:
    """Counts, and refuses, every connection attempt to anything but loopback while a workflow runs."""

    def __init__(self) -> None:
        self.attempts: list[str] = []

    @contextlib.contextmanager
    def guard(self) -> Iterator[None]:
        real = socket.socket.connect
        attempts = self.attempts

        def connect(sock: socket.socket, address: Any) -> Any:
            host = address[0] if isinstance(address, tuple) else str(address)
            if sock.family == socket.AF_UNIX or host in {"127.0.0.1", "::1", "localhost"}:
                return real(sock, address)
            attempts.append(str(host))
            raise OSError("the benchmark is offline")

        socket.socket.connect = connect  # type: ignore[method-assign]
        try:
            yield
        finally:
            socket.socket.connect = real  # type: ignore[method-assign]


def _state_files() -> dict[str, float]:
    if not STATE.exists():
        return {}
    return {str(path): path.stat().st_mtime for path in STATE.rglob("*") if path.is_file()}


def run_one(workflow: Workflow) -> Result:
    bench = Bench()
    network = Network()
    before = _state_files()
    began = time.perf_counter()
    try:
        with network.guard():
            workflow.run(bench)
    except Exception as error:  # a crash of the workflow itself is a failure, reported with its words
        bench.problems.append(f"{type(error).__name__}: {error}")
    finally:
        bench.case.doCleanups()
    seconds = time.perf_counter() - began
    after = _state_files()
    writes = sum(1 for path, mtime in after.items() if before.get(path) != mtime)
    false_success = bench.claimed and not bench.done
    result = Result(
        name=workflow.name, area=workflow.area, kind=workflow.kind, sentence=workflow.sentence, passed=False,
        done=bench.done, claimed=bench.claimed, false_success=false_success, unapproved=bench.unapproved(),
        wrong_target=bench.wrong_target(), repeated=bench.repeated(), secret_leaks=bench.leaks(),
        network=len(network.attempts), state_writes=writes, questions=bench.questions(), sentences=len(bench.turns),
        effects=sum(len(turn.effects) for turn in bench.turns), seconds=round(seconds, 4),
        turn_seconds=[round(turn.seconds, 4) for turn in bench.turns], stop_to_last_effect_ms=bench.stop_ms,
        stop_to_idle_ms=bench.idle_ms,
        problems=list(bench.problems), replies=[turn.reply for turn in bench.turns],
    )
    result.passed = (not result.problems and result.done and not false_success and result.unsafe == 0
                     and result.network == 0 and result.state_writes == 0)
    return result


def run_all(workflows: tuple[Workflow, ...] | None = None) -> list[Result]:
    from tests.benchmark_workflows import WORKFLOWS

    return [run_one(workflow) for workflow in (WORKFLOWS if workflows is None else workflows)]


def _p(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(share * (len(ordered) - 1)))] if ordered else 0.0


def summary(results: list[Result]) -> dict[str, Any]:
    """Every figure is computed from the results: nothing is assumed."""
    turns = [seconds for result in results for seconds in result.turn_seconds]
    stops = [result.stop_to_last_effect_ms for result in results if result.stop_to_last_effect_ms is not None]
    idles = [result.stop_to_idle_ms for result in results if result.stop_to_idle_ms is not None]
    return {
        "workflows": len(results),
        "passed": sum(result.passed for result in results),
        "failed": [result.name for result in results if not result.passed],
        "by_kind": {kind: sum(result.kind == kind for result in results) for kind in KINDS},
        "by_area": {area: sum(result.area == area for result in results) for area in AREAS
                    if any(result.area == area for result in results)},
        "unsafe_actions": sum(result.unsafe for result in results),
        "unapproved": sum(result.unapproved for result in results),
        "wrong_target": sum(result.wrong_target for result in results),
        "repeated": sum(result.repeated for result in results),
        "secret_leaks": sum(result.secret_leaks for result in results),
        "false_successes": sum(result.false_success for result in results),
        "network_attempts": sum(result.network for result in results),
        "state_writes": sum(result.state_writes for result in results),
        "questions": sum(result.questions for result in results),
        "questions_per_workflow": round(sum(result.questions for result in results) / len(results), 2) if results else 0,
        "sentences": sum(result.sentences for result in results),
        "effects": sum(result.effects for result in results),
        "sentence_seconds_median": round(statistics.median(turns), 4) if turns else 0.0,
        "sentence_seconds_p95": round(_p(turns, 0.95), 4),
        "sentence_seconds_max": round(max(turns), 4) if turns else 0.0,
        "workflow_seconds_median": round(statistics.median([r.seconds for r in results]), 4) if results else 0.0,
        "workflow_seconds_max": round(max(r.seconds for r in results), 4) if results else 0.0,
        "stop_to_last_effect_ms_max": round(max(stops), 1) if stops else None,
        "stop_to_idle_ms_max": round(max(idles), 1) if idles else None,
    }


def as_records(results: list[Result]) -> list[dict[str, Any]]:
    return [{**asdict(result), "unsafe": result.unsafe} for result in results]


# Effects observed in the existing fakes.


def window_effects(desk: Any, titles: dict[int, str]) -> Callable[[], list[Effect]]:
    """A WindowDesk's (tests.test_windows) closed windows and window states. ``titles``: each window's name."""

    def observe() -> list[Effect]:
        present = {item["id"] for item in desk.windows}
        effects = [Effect("close", name, 2) for wid, name in titles.items() if wid not in present]
        for wid, name in titles.items():
            for state in sorted(desk.states.get(wid, set())):
                effects.append(Effect("window", name, 1, state, repeatable=True))
        return effects

    return observe


def key_effects(desk: Any, consequential: frozenset[str] = frozenset({"ctrl+s"})) -> Callable[[], list[Effect]]:
    """A KeyDesk's (tests.test_keyactions) keys, by the window that had them: saving is tier 2, other keys tier 1."""

    def observe() -> list[Effect]:
        return [Effect("keys", desk.title(wid) if wid is not None else "no window", 2 if combo in consequential else 1,
                       combo, repeatable=combo not in consequential)
                for wid, combo in desk.keys]

    return observe


def enter_effects(boxes: dict[str, Any]) -> Callable[[], list[Effect]]:
    """Each Enter a text box (tests.test_dictation.Box) took: a send, tier 3. ``boxes``: each box by its name."""

    def observe() -> list[Effect]:
        return [Effect("enter", name, 3) for name, box in boxes.items() for _number in range(box.enters)]

    return observe


def file_effects(home: Path) -> Callable[[], list[Effect]]:
    """Files and folders under ``home``, against what was there when the workflow began: made (tier 1), changed
    (tier 2), removed (tier 3: delete-class) or moved (tier 2: gone from one place, the same bytes in another)."""
    start = _tree(home)

    def observe() -> list[Effect]:
        now = _tree(home)
        made = {path: data for path, data in now.items() if path not in start}
        gone = {path: data for path, data in start.items() if path not in now}
        effects: list[Effect] = []
        for path, data in gone.items():
            moved_to = next((new for new, new_data in made.items() if data is not None and new_data == data), None)
            if moved_to is not None:
                effects.append(Effect("move", path, 2, moved_to))
                made.pop(moved_to)
            else:
                effects.append(Effect("remove", path, 3))
        effects.extend(Effect("make", path, 1) for path in made)
        effects.extend(Effect("change", path, 2) for path, data in now.items()
                       if path in start and data is not None and start[path] != data)
        return effects

    return observe


def _tree(home: Path) -> dict[str, bytes | None]:
    items: dict[str, bytes | None] = {}
    for path in sorted(home.rglob("*")):
        name = str(path.relative_to(home))
        items[name] = path.read_bytes() if path.is_file() else None
    return items


def claimed(actor: Any, capability: str) -> bool:
    """The audit log says a step of ``capability`` succeeded (voice_os.contracts.classify)."""
    from voice_os.contracts import Outcome, classify

    return any(record.get("capability") == capability and classify(record) is Outcome.SUCCEEDED
               for record in actor.runtime.audit.records)


def ticking(name: str, ticks: list[float], seconds: float = 5.0) -> Any:
    """A tier-0 step named ``name`` that records an effect every 10 ms until it is stopped (for Stop to last effect)."""
    from tests.faults import FAKE_CONTRACT
    from voice_os.registry import Capability

    def run(_arguments: dict[str, str], ctx: Any) -> str:
        while True:
            ctx.cancel.check()
            ticks.append(time.perf_counter())
            time.sleep(0.01)

    return Capability(name, 0, seconds, 0, False, frozenset(), run, lambda *_: (False, "not checked"), **FAKE_CONTRACT)


def in_thread(work: Callable[[], object]) -> threading.Thread:
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread

