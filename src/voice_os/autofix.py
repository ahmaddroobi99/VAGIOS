"""Fix the failing tests on your behalf: one "approve" for a bounded job, then test, fix, apply, test again.

"fix the failing tests" names the approved project in view, the job, its
bounds and what it will never do, and waits for "approve". That grant opens
a lease (voice_os.approvals): for this job only, the project's tests may run
and its own reviewed changes may be applied or undone without asking again,
at most MAX_ROUNDS rounds within MAX_SECONDS, and Stop ends it. Every step
still goes through the runtime's normal path: tiers, verification and the
audit log (approval "lease <id>"). Each round runs the tests, proposes a fix
across the files the failures name (voice_os.fixes) and applies it, which
runs the tests again. A round that does not reduce the number of failing
tests is undone at once. The job ends when the tests pass, a round does not
help, no fix can be proposed, or a bound is reached; the changes it kept
stay undoable ("undo the change", newest first). No commit, push, install,
new file or file outside the project; nothing of tier 3 is ever leased.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from voice_os.contracts import Outcome, result_from_records


def restricted(actor: Any, name: str) -> str:
    """Read-only mode and a dry run fix nothing: the gateway decides and records the lease question's refusal (the auth
    review's M-3), and the words stay these."""
    from voice_os.questions import refused

    return refused(actor, "lease", {"job": "fix the failing tests", "project": name},
                   f"I would fix the failing tests of {name}. Dry run and read only mode change nothing.")

MAX_ROUNDS = 3
MAX_SECONDS = 600.0
# The lease's uses: the first test run, then an apply and perhaps an undo each round.
LEASE_USES = 1 + 2 * MAX_ROUNDS
LEASED = frozenset({"run_tests", "apply_change", "undo_change"})

Run = Callable[[str], tuple[str, list[dict[str, Any]]]]


def question(project: str) -> str:
    """What "approve" grants, said in full before anything runs."""
    return (
        # W5-I B6 (E6): the tests run the model's unseen edit as the person, so the question says that, and promises
        # only what is enforced: which files are edited, no commit, push or install; only its own changes can be
        # undone (review r1 S7, E10).
        f"I will work on {project} by myself: run its tests, have a model write a fix for what fails, apply it "
        f"without showing it to you first, and run the tests again, for up to {MAX_ROUNDS} rounds or "
        f"{int(MAX_SECONDS // 60)} minutes. The tests run that changed code on this computer as you, so it can do "
        f"what you can. I change only files in {project}, and I will not commit, push, or install. A round that "
        "does not help is undone, and every change I make can be undone. Say approve to let me, or reject."
    )


def _failing(notes: dict[str, Any]) -> int | None:
    """How many tests the last run failed; 0 when it passed; None when there was no usable run."""
    from voice_os.devtools import TestRun

    run = notes.get("tests")
    if not isinstance(run, TestRun) or run.exit_code is None or run.timed_out:
        return None
    if run.exit_code == 0:
        return 0
    return max(len(run.failed), 1)


class FixLoop:
    """The job itself. ``run`` speaks one command through the actor's normal path and returns its audit records."""

    def __init__(self, run: Run, notes: dict[str, Any], cancelled: Callable[[], bool],
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.run = run
        self.notes = notes
        self.cancelled = cancelled
        self.clock = clock
        self.lines: list[str] = []

    def _step(self, phrase: str) -> tuple[bool, str]:
        said, records = self.run(phrase)
        outcome = result_from_records(records, said).outcome
        return outcome is Outcome.SUCCEEDED, said

    def go(self, project: str) -> str:
        began = self.clock()
        ok, said = self._step(f"run the tests of {project}")
        before = _failing(self.notes) if ok else None
        if before is None:
            return f"I could not run the tests of {project}: {said}"
        if before == 0:
            return f"The tests of {project} already pass. I changed nothing."
        self.lines.append(f"At the start, {before} failing.")
        for number in range(1, MAX_ROUNDS + 1):
            if self.cancelled():
                return self._end("Stopped.")
            if self.clock() - began > MAX_SECONDS:
                return self._end(f"My {int(MAX_SECONDS // 60)} minutes for this job are up.")
            ok, said = self._step("propose a fix for the failing tests")
            if not ok:
                return self._end(f"Round {number}: no fix was proposed. {said}")
            ok, said = self._step("apply the change")
            if not ok:
                return self._end(f"Round {number}: the fix was not applied. {said}")
            after = _failing(self.notes)
            if after == 0:
                self.lines.append(f"Round {number}: all tests pass.")
                return self._end(f"The tests of {project} pass now.", fixed=True)
            if after is None or after >= before:
                undone, said = self._step("undo the change")
                result = "I put it back." if undone else f"I could not put it back: {said}"
                failing = "the tests did not finish" if after is None else f"{after} still failing"
                return self._end(f"Round {number} did not help ({failing}). {result}")
            self.lines.append(f"Round {number}: {after} failing, down from {before}.")
            before = after
        return self._end(f"After {MAX_ROUNDS} rounds, {before} tests still fail.")

    def _end(self, last: str, fixed: bool = False) -> str:
        kept = "Say undo the change to put back the newest change." if fixed or len(self.lines) > 1 else ""
        return " ".join([*self.lines, last, kept]).strip()
