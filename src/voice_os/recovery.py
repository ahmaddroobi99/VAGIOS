"""Bounded recovery by failure class (Phase 8 M8.3, roadmap task 8; REQ-P8-004).

Every step that did not succeed gets a failure class, from its outcome (voice_os.contracts.Outcome, read from its
audit records) and, for a step that failed, from what it said and the evidence it recorded: the browser was not
running, the page failed to load, the network was down, it timed out, it may have happened unseen, it was not
allowed to run, it was stopped, or its check found the effect missing. The class is kept in the step's checkpoint
(voice_os.taskstore.StepCheckpoint.failure), so "why did it fail" (voice_os.supervise) says it after a restart too.

A few classes pass by themselves: a network that comes back, a page that loads on the next try, a browser that an
open step starts again. For those, the orchestrator tries the failed step once more after a short wait (WAITS: the
wait before each try, and their number is the class's whole budget), at most MAX_RECOVERIES times in one task
(within one session). Only a step that FAILED (its own check found the effect absent, so it did not happen) is tried again, and only
an idempotent step of tier 0 or 1; never one that may have happened (UNKNOWN), was refused, or was stopped. The try
again is the same stored ActionSpec through the same path, with its own checks. The budget can only stop work: it
never approves anything, and when it is used up the step is reported failed with its class. The wait ends at once
when Stop is said (wait).
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable

from voice_os.contracts import ActionResult, ActionSpec, Outcome

BROWSER_DOWN = "browser_not_running"
PAGE_FAILED = "page_failed"
NETWORK_DOWN = "network_down"
TIMED_OUT = "timed_out"
UNCONFIRMED = "may_have_happened"
NOT_RUN = "not_run"
STOPPED = "stopped"
CHECK_FAILED = "check_failed"
# Each class as it is said: "Step 2 failed: <this>."
FAILURES = {
    BROWSER_DOWN: "the browser was not running",
    PAGE_FAILED: "the page failed to load",
    NETWORK_DOWN: "the network was down",
    TIMED_OUT: "it ran past its time limit, so it may have started",
    UNCONFIRMED: "it may have happened, but its effect was not seen",
    NOT_RUN: "it was refused before it acted",
    STOPPED: "it was stopped",
    CHECK_FAILED: "its check found the effect missing",
}
# The seconds to wait before each try again, by class; how many there are is the class's retry budget.
# The network's are REQ-P8-004.6's backoff of 2, 4 and 8 seconds.
WAITS: dict[str, tuple[float, ...]] = {NETWORK_DOWN: (2.0, 4.0, 8.0), PAGE_FAILED: (2.0,), BROWSER_DOWN: (2.0,)}
# Tries again in one task, whatever their classes, kept with the task across its continuations in one session (after
# an approval or a resume; voice_os.orchestrator.Orchestrator.recovered).
MAX_RECOVERIES = 3
# Steps that start Firefox themselves when it is not running (voice_os.sites.open_https): only these are tried again
# when the browser was not running; any other step would meet the same closed browser.
BROWSER_STARTS = frozenset({"open_site", "open_web_place", "search_web", "search_github", "search_maps",
                            "search_web_site", "open_library", "open_section"})
_NETWORK = re.compile(r"could not connect|couldn.t connect|unable to connect|network (?:is |was )?(?:down|unreachable)|"
                      r"\bno (?:internet|network)\b|\boffline\b|connection (?:refused|reset|failed|timed out)|"
                      r"could not resolve|name resolution|server not found|\bdns\b", re.IGNORECASE)
_BROWSER = re.compile(r"firefox (?:is|was) not (?:running|open)|no (?:firefox|browser) window|"
                      r"browser (?:is|was) not (?:running|open)|firefox (?:is|was) closed|firefox did not start",
                      re.IGNORECASE)
_PAGE = re.compile(r"did not open|did not load|failed to load|could not load|still loading|title did not match|"
                   r"unknown page|page (?:is |was )?(?:blank|not found)", re.IGNORECASE)


def classify(result: ActionResult) -> str:
    """The failure class of a step's result (one of FAILURES), or "" for one that succeeded or waits for approval."""
    outcome = result.outcome
    if outcome in {Outcome.SUCCEEDED, Outcome.WAITING}:
        return ""
    if outcome is Outcome.CANCELLED:
        return STOPPED
    if outcome is Outcome.BLOCKED:
        return NOT_RUN
    if outcome is Outcome.UNKNOWN:
        return TIMED_OUT if "timeout" in result.evidence else UNCONFIRMED
    words = " ".join([result.said, *result.evidence])
    if _NETWORK.search(words):
        return NETWORK_DOWN
    if _BROWSER.search(words):
        return BROWSER_DOWN
    if _PAGE.search(words):
        return PAGE_FAILED
    return CHECK_FAILED


def decide(failure: str, spec: ActionSpec | None, tried: int, used: int) -> float | None:
    """The seconds to wait before trying a failed step once more, or None: stop and report it.

    ``tried``: how often this step was tried again already; ``used``: how many tries again this run of the task
    made. Tried again only: a step with a stored spec, idempotent and of tier 0 or 1, of a class that can pass by
    itself (WAITS) with some of its budget left, and, when the browser was not running, a step that starts it."""
    waits = WAITS.get(failure, ())
    if spec is None or spec.tier > 1 or not spec.idempotent or tried >= len(waits) or used >= MAX_RECOVERIES:
        return None
    if failure == BROWSER_DOWN and spec.capability not in BROWSER_STARTS:
        return None
    return waits[tried]


def wait(seconds: float, cancelled: Callable[[], bool], sleep: Callable[[float], None] = time.sleep) -> bool:
    """Wait ``seconds`` in slices of a twentieth of a second; False as soon as ``cancelled`` (Stop) is true."""
    left = seconds
    while left > 0:
        if cancelled():
            return False
        piece = min(0.05, left)
        sleep(piece)
        left -= piece
    return not cancelled()


def spoken(failure: str) -> str:
    """A failure class as it is said; "" for none or one this Voice OS does not know."""
    return FAILURES.get(failure, "")
