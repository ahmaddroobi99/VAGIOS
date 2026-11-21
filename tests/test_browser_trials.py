"""Twenty simulated browser trials through the real pick path: the verifier's success rate and false successes.

Each trial plays one kind of page Firefox can open after "open the Nth result" (an ordinary page, a document named
by its file, a redirect, a result that moves before the click, an ad instead of the result, a mirror with the
same title, a robot check, a link that disappears, the add-on absent so OCR reads the screen) and knows the truth:
whether the page that opened is the result picked. The trial passes when the reply agrees with the truth; a
false success is a reply of "Opened …" on a wrong page. Latency here is the logic's time on fakes (with its real
polling sleeps), not a browser's: scripts/browser_trials.py --live measures the real thing.
"""

from __future__ import annotations

import statistics
import time
import unittest
from dataclasses import dataclass
from typing import Any

from tests.test_bridge_results import (PDF, TUTORIAL, WIKI, BridgeScreen, ClickDesk, _snapshot, results_page)
from tests.test_controls import _actor, _entries
from tests.test_webresults import DDG
from voice_os import pagecontrol
from voice_os.pagecontrol import find_web_results, web_results_from

ORDINALS = {1: "first", 2: "second", 3: "third"}
TITLES = {TUTORIAL: "Kalman Filter Tutorial", WIKI: "Kalman filter - Wikipedia",
          PDF: "An Introduction to the Kalman Filter"}
ORDER = [TUTORIAL, WIKI, PDF]


@dataclass(frozen=True)
class Trial:
    name: str
    index: int
    # What the click opens: (window title, address, tab history); None: the default for the result.
    opens: tuple[str, str, tuple[str, ...]] | None = None
    truth: bool = True                # the page that opens is the result picked
    shift_before_click: float = 0.0   # the results move between the read and the click
    gone_before_click: bool = False   # the picked link leaves the page before the click
    bridge: bool = True               # the add-on reports the page (else OCR reads the screen)


TRIALS = [
    Trial("ordinary page, first", 1),
    Trial("ordinary page, second", 2),
    Trial("document named by its file", 3, ("kalman_intro.pdf — Mozilla Firefox", PDF, ())),
    Trial("ordinary page, first again", 1),
    Trial("ordinary page, second again", 2),
    Trial("document, second time", 3, ("kalman_intro.pdf — Mozilla Firefox", PDF, ())),
    Trial("redirect to a language page", 1, ("Kalman Filter Tutorial — Mozilla Firefox",
                                             "https://www.kalmanfilter.net/en/default.aspx",
                                             (TUTORIAL, "https://www.kalmanfilter.net/en/default.aspx"))),
    Trial("redirect to the mobile site", 2, ("Kalman filter - Wikipedia — Mozilla Firefox",
                                             "https://en.m.wikipedia.org/wiki/Kalman_filter",
                                             (WIKI, "https://en.m.wikipedia.org/wiki/Kalman_filter"))),
    Trial("http to https, trailing slash", 1, ("Kalman Filter Tutorial — Mozilla Firefox",
                                               "https://kalmanfilter.net/default.aspx/", ())),
    Trial("results move before the click", 2, shift_before_click=150),
    Trial("results move, document", 3, ("kalman_intro.pdf — Mozilla Firefox", PDF, ()), shift_before_click=90),
    Trial("an ad opens instead", 1, ("Sponsored offer — Mozilla Firefox", "https://ads.example.net/landing", ()),
          truth=False),
    Trial("a mirror with the same title", 2, ("Kalman filter - Wikipedia — Mozilla Firefox",
                                              "https://wiki-mirror.example.com/Kalman_filter", ()), truth=False),
    Trial("a robot check", 1, ("Just a moment... — Mozilla Firefox", "https://www.kalmanfilter.net/default.aspx",
                               ()), truth=False),
    Trial("a different document", 3, ("other.pdf — Mozilla Firefox", "https://files.example.org/other.pdf", ()),
          truth=False),
    Trial("the link disappears before the click", 2, gone_before_click=True, truth=False),
    Trial("no add-on: OCR, first", 1, bridge=False),
    Trial("no add-on: OCR, second", 2, bridge=False),
    Trial("no add-on: OCR, third", 3, bridge=False),
    Trial("no add-on: OCR, a wrong page", 1, ("Sponsored offer — Mozilla Firefox", "", ()), bridge=False,
          truth=False),
]

OCR_TITLES = [result.title for result in find_web_results(DDG)]


@dataclass(frozen=True)
class Outcome:
    trial: Trial
    said: str
    claimed: bool        # the reply says the result opened
    verified: bool       # the audit record's verify() result
    seconds: float
    fallback: bool       # OCR read the results
    attempts: int

    @property
    def correct(self) -> bool:
        return self.claimed == self.trial.truth

    @property
    def false_success(self) -> bool:
        return self.claimed and not self.trial.truth


class _OcrScreen(BridgeScreen):
    def words(self, wid: int) -> list[Any]:
        self.ocr_reads += 1
        return list(DDG)

    def page_address(self, wid: int) -> str | None:
        # No add-on: it reports no page, so no address either (bridge.BridgedScreen.page_address).
        return None


class _OcrDesk(ClickDesk):
    """Without the add-on the click lands on a word read by OCR; the page that opens is decided by that word."""

    def __init__(self) -> None:
        super().__init__()
        self.word_opens: dict[str, str] = {}

    def click_word(self, wid: int, word: Any) -> None:
        self.points.append((word.left, word.top))
        self._set_title(self.word_opens.get(word.text, self.title(self.wid)))


def run_trial(trial: Trial) -> Outcome:
    if trial.bridge:
        desk = ClickDesk()
        screen = BridgeScreen(desk)
        desk.screen = screen
        page = results_page()
        places = {result.address: result.screen for result in web_results_from(_snapshot(page))}
        moved = results_page(shift=trial.shift_before_click)
        if trial.gone_before_click:
            moved["elements"] = [item for item in moved["elements"] if item.get("href") != ORDER[trial.index - 1]]
        # Destination binding, target bind/recheck and two settling reads precede the final click observations; the
        # page then stays where it moved (the reads with the pointer on the link see it there too).
        screen.pages = [page, page, page, page, page]
        screen.page = moved
        target = {result.address: result.screen for result in web_results_from(_snapshot(moved))}
        href = ORDER[trial.index - 1]
        title, address, history = trial.opens or (f"{TITLES[href]} — Mozilla Firefox", href, ())
        desk.history = list(history)
        point = target.get(href) or places[href]
        desk.opens[point] = (title, address)
    else:
        desk = _OcrDesk()
        screen = _OcrScreen(desk)
        screen.page = None
        found = find_web_results(DDG)
        chosen = found[trial.index - 1]
        desk.word_opens[chosen.target.text] = (trial.opens[0] if trial.opens
                                              else f"{OCR_TITLES[trial.index - 1]} — Mozilla Firefox")
    actor = _actor(desk, screen=screen)
    start = time.monotonic()
    said = str(actor.accept(f"open the {ORDINALS[trial.index]} result"))
    seconds = time.monotonic() - start
    records = [record for record in _entries(actor.runtime.audit) if record.get("capability") == "pick_result"]
    record = records[-1] if records else {}
    return Outcome(trial, said, said.startswith("Opened "), bool(record.get("verified")), seconds,
                   screen.ocr_reads > 0, int(record.get("attempts", 1) or 1))


def summary(outcomes: list[Outcome]) -> dict[str, Any]:
    supported = [item for item in outcomes if item.trial.truth]
    seconds = sorted(item.seconds for item in outcomes)
    p95 = seconds[min(len(seconds) - 1, round(0.95 * (len(seconds) - 1)))]
    return {
        "trials": len(outcomes),
        "correct": sum(item.correct for item in outcomes),
        "verified_success_rate": sum(item.claimed and item.verified for item in supported) / max(1, len(supported)),
        "false_successes": sum(item.false_success for item in outcomes),
        "median_seconds": round(statistics.median(seconds), 3),
        "p95_seconds": round(p95, 3),
        "max_seconds": round(seconds[-1], 3),
        "fallback_rate": sum(item.fallback for item in outcomes) / len(outcomes),
        "retries": sum(max(0, item.attempts - 1) for item in outcomes),
    }


def run_all() -> list[Outcome]:
    old = pagecontrol.SETTLE_SECONDS
    pagecontrol.SETTLE_SECONDS = 0.2
    try:
        return [run_trial(trial) for trial in TRIALS]
    finally:
        pagecontrol.SETTLE_SECONDS = old


class TrialTests(unittest.TestCase):
    def test_twenty_trials_no_false_success_and_every_supported_page_verified(self):
        outcomes = run_all()
        self.assertEqual(len(outcomes), 20)
        for item in outcomes:
            with self.subTest(item.trial.name):
                self.assertTrue(item.correct, item.said)
                self.assertFalse(item.false_success, item.said)
                if item.claimed:
                    self.assertTrue(item.verified, item.said)
        report = summary(outcomes)
        self.assertEqual(report["false_successes"], 0)
        self.assertGreaterEqual(report["verified_success_rate"], 0.95)


if __name__ == "__main__":
    unittest.main()
