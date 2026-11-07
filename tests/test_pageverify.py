"""Multi-signal verification of a browser action: every signal named, and uncertainty never reported as success."""

from __future__ import annotations

import unittest

from voice_os.pageverify import Expected, Observed, Verdict, judge, normalized, same_destination

WIKI = "https://en.wikipedia.org/wiki/Kalman_filter"
RESULTS = "https://duckduckgo.com/?q=kalman+filter"


def _exact(**changes: object) -> Expected:
    base: dict[str, object] = {"title": "Kalman filter - Wikipedia", "address": WIKI, "exact": True,
                               "before_title": "kalman filter at DuckDuckGo — Mozilla Firefox",
                               "before_url": RESULTS, "tab_id": 7}
    base.update(changes)
    return Expected(**base)  # type: ignore[arg-type]


def _seen(**changes: object) -> Observed:
    base: dict[str, object] = {"title": "Kalman filter - Wikipedia — Mozilla Firefox", "url": WIKI, "tab_id": 7,
                               "url_source": "browser bridge"}
    base.update(changes)
    return Observed(**base)  # type: ignore[arg-type]


class AddressTests(unittest.TestCase):
    def test_normalized_ignores_scheme_www_trailing_slash_query_and_fragment(self):
        self.assertEqual(normalized("https://www.Example.org/a/?x=1#y"), ("example.org", "/a"))
        self.assertEqual(normalized("http://example.org"), ("example.org", ""))
        self.assertIsNone(normalized("javascript:alert(1)"))
        self.assertIsNone(normalized("not an address"))
        self.assertTrue(same_destination("http://www.example.org/a/", "https://example.org/a"))
        self.assertFalse(same_destination("https://example.org/a", "https://example.org/b"))
        self.assertFalse(same_destination("https://example.org/a", "https://example.org.evil.net/a"))


class JudgeTests(unittest.TestCase):
    def test_verdicts(self):
        cases = [
            ("exact address and title", _exact(), _seen(), Verdict.SUCCESS),
            ("exact address, a document's own title", _exact(), _seen(title="kalman.pdf — Mozilla Firefox"),
             Verdict.SUCCESS),
            ("redirect through the destination", _exact(),
             _seen(url="https://en.m.wikipedia.org/wiki/Kalman_filter", history=(WIKI,)), Verdict.SUCCESS),
            ("shown address line confirms", _exact(exact=False, address="en.wikipedia.org › wiki › Kalman_filter"),
             _seen(), Verdict.SUCCESS),
            ("title only, address unread", _exact(), _seen(url="", tab_id=None), Verdict.SUCCESS),
            ("wrong host and wrong title", _exact(), _seen(url="https://ads.example.net/x", title="Offer"),
             Verdict.FAILURE),
            ("right title, wrong host", _exact(), _seen(url="https://mirror.example.com/Kalman_filter"),
             Verdict.UNCERTAIN),
            ("right address, another tab in front", _exact(), _seen(tab_id=9), Verdict.UNCERTAIN),
            ("a document, address unread", _exact(), _seen(url="", title="kalman.pdf — Mozilla Firefox"),
             Verdict.UNCERTAIN),
            ("nothing changed", _exact(), _seen(title="kalman filter at DuckDuckGo — Mozilla Firefox", url=RESULTS),
             Verdict.FAILURE),
            ("robot check", _exact(), _seen(title="Just a moment..."), Verdict.FAILURE),
            ("right address, page lacks the expected words", _exact(words=("kalman", "covariance")),
             _seen(text="Page not found"), Verdict.UNCERTAIN),
            ("right address, page has the expected words", _exact(words=("kalman", "covariance")),
             _seen(text="The Kalman filter uses a covariance matrix"), Verdict.SUCCESS),
            ("no title and no address", _exact(), _seen(url="", title="Mozilla Firefox"), Verdict.FAILURE),
        ]
        for name, expected, observed, verdict in cases:
            with self.subTest(name):
                check = judge(expected, observed)
                self.assertIs(check.verdict, verdict, check.evidence())
                self.assertTrue(check.reason)

    def test_success_is_never_reported_against_a_disagreeing_strong_signal(self):
        # Exhaustive over the address, title and tab outcomes: a SUCCESS never has the address or tab disagreeing.
        urls = [WIKI, "https://ads.example.net/x", ""]
        titles = ["Kalman filter - Wikipedia — Mozilla Firefox", "Offer — Mozilla Firefox", "x.pdf — Mozilla Firefox"]
        for url in urls:
            for title in titles:
                for tab in (7, 9, None):
                    check = judge(_exact(), _seen(url=url, title=title, tab_id=tab))
                    if check.verdict is Verdict.SUCCESS:
                        with self.subTest(url=url, title=title, tab=tab):
                            for name in ("address", "tab"):
                                signal = check.signal(name)
                                self.assertFalse(signal is not None and signal.agrees is False, check.evidence())

    def test_evidence_names_every_signal(self):
        evidence = judge(_exact(), _seen(loading=True)).evidence()
        for word in ("address agrees", "title agrees", "tab agrees", "loading cannot tell"):
            self.assertIn(word, evidence)


if __name__ == "__main__":
    unittest.main()
