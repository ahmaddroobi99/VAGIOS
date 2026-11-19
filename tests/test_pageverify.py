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
            ("redirect through the destination", _exact(before_history=()),
             _seen(url="https://en.m.wikipedia.org/wiki/Kalman_filter",
                   history=(WIKI, "https://en.m.wikipedia.org/wiki/Kalman_filter")), Verdict.SUCCESS),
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

    def test_an_error_page_or_another_title_at_the_right_address_is_never_a_success(self):
        # Firefox keeps the address it tried on its own error pages (their titles: its en-US strings, Firefox 159),
        # and a site's "not found" page sits at the link's own address: the address agrees, the page is not the
        # result. Disagreeing signals never add up to a success.
        cases = [
            ("Firefox could not find the server", _exact(), _seen(title="Server Not Found — Mozilla Firefox"),
             Verdict.FAILURE),
            ("Firefox could not load it", _exact(), _seen(title="Problem loading page — Mozilla Firefox"),
             Verdict.FAILURE),
            ("a certificate warning", _exact(),
             _seen(title="Warning: Potential Security Risk Ahead — Mozilla Firefox"), Verdict.FAILURE),
            ("HTTPS-Only mode", _exact(), _seen(title="Secure Site Not Available — Mozilla Firefox"),
             Verdict.FAILURE),
            ("Safe Browsing", _exact(), _seen(title="Deceptive site ahead — Mozilla Firefox"), Verdict.FAILURE),
            ("the site's not-found page", _exact(), _seen(title="404 Not Found — Mozilla Firefox"),
             Verdict.FAILURE),
            ("the site's server error", _exact(), _seen(title="500 Internal Server Error — Mozilla Firefox"),
             Verdict.FAILURE),
            ("a not-found page that names the site", _exact(title="Kalman Filter Tutorial"),
             _seen(title="Page not found – Kalman Filter Tutorial — Mozilla Firefox"), Verdict.FAILURE),
            ("another page's title, exact address", _exact(), _seen(title="Sponsored offer — Mozilla Firefox"),
             Verdict.UNCERTAIN),
            ("another page's title, by the shown address line",
             _exact(exact=False, address="en.wikipedia.org › wiki › Kalman_filter"),
             _seen(title="Sponsored offer — Mozilla Firefox", url_source="address bar"), Verdict.UNCERTAIN),
            ("a result about the error itself", _exact(title="404 Not Found - HTTP | MDN"),
             _seen(title="404 Not Found - HTTP | MDN — Mozilla Firefox"), Verdict.SUCCESS),
        ]
        for name, expected, observed, verdict in cases:
            with self.subTest(name):
                check = judge(expected, observed)
                self.assertIs(check.verdict, verdict, check.evidence())

    def test_only_places_reached_after_the_click_and_ending_here_count_as_a_redirect(self):
        # The add-on keeps a tab's last places for the tab's whole life: a visit to the result before the click is
        # no redirect to the page that opened now.
        ddg, mirror = "https://duckduckgo.com/", "https://wiki-mirror.example.com/Kalman_filter"
        mobile = "https://en.m.wikipedia.org/wiki/Kalman_filter"
        cases = [
            ("an earlier visit, a page with the same title", _exact(before_history=(WIKI, ddg)),
             _seen(url=mirror, history=(WIKI, ddg, mirror)), Verdict.UNCERTAIN),
            ("an earlier visit, another page", _exact(before_history=(WIKI, ddg)),
             _seen(url="https://ads.example.net/landing", title="Sponsored offer — Mozilla Firefox",
                   history=(WIKI, ddg, "https://ads.example.net/landing")), Verdict.FAILURE),
            ("a redirect after the click, with an earlier visit", _exact(before_history=(WIKI, ddg)),
             _seen(url=mobile, history=(WIKI, ddg, WIKI, mobile)), Verdict.SUCCESS),
            ("a redirect after the click, the oldest places dropped",
             _exact(before_history=("https://a.example/1", "https://a.example/2", "https://a.example/3",
                                    "https://a.example/4", "https://a.example/5", ddg)),
             _seen(url=mobile, history=("https://a.example/3", "https://a.example/4", "https://a.example/5", ddg,
                                        WIKI, mobile)), Verdict.SUCCESS),
            ("the chain does not end at the page shown", _exact(before_history=(ddg,)),
             _seen(url=mirror, history=(ddg, WIKI, mobile)), Verdict.UNCERTAIN),
            ("the places before the click are unknown", _exact(before_history=None),
             _seen(url=mobile, history=(WIKI, mobile)), Verdict.UNCERTAIN),
        ]
        for name, expected, observed, verdict in cases:
            with self.subTest(name):
                check = judge(expected, observed)
                self.assertIs(check.verdict, verdict, check.evidence())

    def test_another_page_at_the_same_path_is_not_confirmed_by_its_path(self):
        # The add-on sends a link's scheme, host and path only: every video leads to youtube.com/watch. Another
        # video there is not the result when its title is another's.
        watch = "https://www.youtube.com/watch"
        check = judge(_exact(title="Kalman filter explained - YouTube", address=watch),
                      _seen(url=watch + "?v=OTHER", title="Cat video compilation - YouTube — Mozilla Firefox"))
        self.assertIsNot(check.verdict, Verdict.SUCCESS, check.evidence())

    def test_evidence_names_every_signal(self):
        evidence = judge(_exact(), _seen(loading=True)).evidence()
        for word in ("address agrees", "title agrees", "tab agrees", "loading cannot tell"):
            self.assertIn(word, evidence)


if __name__ == "__main__":
    unittest.main()
