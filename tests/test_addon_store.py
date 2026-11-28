"""The add-on store, as the person meets it (batch addon-store-choices, 2026-11-22; SPEC M3, docs/SPEC.md §1, §2.2, §7.7).

- SPEC-1.5: the tier-3 question says what the listing is: its summary, its average rating and its users, as the store
  gave them; a listing without them is asked about exactly as before.
- SPEC-1.6, S17.1-8: listings tied for the name are a choice, said with their publishers. "The second one", a name or
  "by <publisher>" picks one, and the pick gets the same tier-3 "approve submit" question; nothing is installed before
  it. The choice is answered by the next words only, and not after CHOICE_SECONDS. A publisher's name alone picks
  nothing and a decline ("never mind") drops the choice with "I installed nothing." (SEC-2 of the security review of
  2026-11-25: a publisher's name is the store's free text).
- SPEC-2.2.2: "which add-on is the official one for <name>" says the listing named exactly so, its publisher and its
  users, and the other listings with theirs. It never calls a listing official because of its name (SPEC §7; SEC-1 of
  the security review of 2026-11-25): only the store's own mark is said for the store, and otherwise that the store
  does not tell. It looks the store up as an install does (the gateway's tier-1 lookup, network only) and opens
  nothing.
- SEC-5: a listing's name and publisher are one printable, bounded line before they are said or asked about.
- N1, N2 of the re-check of 2026-11-28 (D21, D22): the store's own "By Firefox" listings are named; a withheld
  name is said as the person's words matched it; every listing read from the store is followed by the store's count.
- SPEC-7.7: a stage of the installer that stops (a page that did not show, a button not found) hands the step over:
  "You can press Add to Firefox yourself in the throwaway window.", which stays open. A page that left the store, or a
  profile that is not a throwaway one, is not handed over and its window is closed as before.
- REQ-EXT-2, REQ-EXT-3, SPEC-1.4: the installer opens the store's extensions page and waits for its title, and searches
  with the store's own search box when it is seen, else with the search address.

Fakes only: the store's search is patched, Firefox is a fake window and a fake process, the clock is a fake; nothing
leaves the machine and nothing is installed.
"""

from __future__ import annotations

import contextlib
import dataclasses
import tempfile
import unittest
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.gateways import memory_log
from tests.test_addon_prompt import FILE, GUID, PAGE, Clock, Screens, Seen, line, listed
from tests.test_m1 import Desk
from voice_os import amo, authgate, extension, installcap
from voice_os.amo import Addon, AddonLookupError
from voice_os.approvals import Broker
from voice_os.authz import AuthorisationRequest
from voice_os.cancel import CancelToken
from voice_os.extension import HOME, SEARCH, ActionError, ExtensionInstaller, launch_command
from voice_os.installcap import INSTALL_EXTENSION, browser_capabilities, browser_planner
from voice_os.ptt import Actor
from voice_os.registry import tier_for

STORE = "https://addons.mozilla.org/en-US/firefox/addon/"
# The hand-over a stage that stopped ends with (SPEC-7.7), as extension.HAND_OVER says it. The names this batch adds
# (amo.AddonTie, extension.HAND_OVER, installcap.CHOICE_SECONDS) are reached through their modules, so each test
# fails on its own where they are missing.
HAND_OVER = "You can press Add to Firefox yourself in the throwaway window."
ITEM = {
    "name": {"en-US": "uBlock Origin"}, "slug": "ublock-origin", "guid": GUID, "url": PAGE,
    "current_version": {"file": {"url": FILE}}, "authors": [{"name": "Raymond Hill"}],
    "summary": {"en-US": "Finally, an efficient wide-spectrum content blocker. Easy on CPU and memory."},
    "ratings": {"average": 4.7816, "bayesian_average": 4.77, "count": 18000},
    "average_daily_users": 9876543,
}


def copy() -> Addon:
    return Addon("uBlock Origin", "ublock-origin-copy", "copy@cat.example", STORE + "ublock-origin-copy/", "", "Copy Cat")


def example() -> Addon:
    return Addon("Example", "example", "a@alpha.example", STORE + "example/", "", "Alpha Labs")


def example_plus() -> Addon:
    # Tied with Example by its slug: "example" is its exact slug (amo._score 100).
    return Addon("Example Plus", "example", "b@beta.example", STORE + "example-plus/", "", "Beta Works")


def _actor(chooser=None, **mode: bool) -> tuple[Actor, list[str]]:
    """The window's actor with the browser planner, as tests/test_addon_lookup_gateway.py builds it, and a fake installer
    that records the guid it was asked to install."""
    installed: list[str] = []

    class Installer:
        def install_addon(self, item: Addon) -> str:
            installed.append(item.guid)
            return f"{item.name} is installed."

    planner = browser_planner(chooser=chooser) if chooser is not None else browser_planner()
    actor = Actor(Desk(), CancelToken(), capabilities=browser_capabilities(), planner=planner, effects=memory_log(),
                  **mode)
    actor.runtime.addon_stash = planner.stash
    actor.runtime.installer = Installer()
    return actor, installed


def _store(*listings: Addon) -> mock._patch:
    """The store's search, answering every query with ``listings`` (amo.choose and amo.official search each variant)."""
    return mock.patch("voice_os.amo.search", side_effect=lambda _query, limit=8: list(listings))


class ApprovalLineTests(unittest.TestCase):
    def test_the_approval_line_names_the_summary_rating_and_users(self):
        addon = amo._addon(ITEM)
        assert addon is not None
        self.assertEqual((addon.name, addon.publisher, addon.users), ("uBlock Origin", "Raymond Hill", 9876543))
        self.assertAlmostEqual(addon.rating, 4.7816)
        self.assertEqual(addon.summary, "Finally, an efficient wide-spectrum content blocker. Easy on CPU and memory.")
        actor, installed = _actor(chooser=lambda _query: addon)
        said = actor.accept("download the ublock origin extension")
        # The store's count follows the listing in the question too (N2 of the re-check of 2026-11-28, D22).
        self.assertTrue(said.endswith("Say approve submit to install uBlock Origin by Raymond Hill, with 9,876,543 "
                                      "users."), said)
        for part in ("rated 4.8 out of 5", "9,876,543 users",
                     '"Finally, an efficient wide-spectrum content blocker. Easy on CPU and memory."'):
            self.assertIn(part, said)
        step = actor.runtime.pending.steps[0]
        self.assertEqual(tier_for(step.capability, step.arguments, browser_capabilities()), 3)
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(installed, [])
        self.assertEqual(actor.accept("approve submit"), "uBlock Origin is installed.")
        self.assertEqual(installed, [GUID])

    def test_a_long_summary_is_said_on_one_line_and_cut_and_a_bare_listing_is_asked_as_before(self):
        long = amo._addon({**ITEM, "summary": {"en-US": "Blocks ads.\n\n" + "Fast and light. " * 40}})
        assert long is not None
        said = _actor(chooser=lambda _query: long)[0].accept("download the ublock origin extension")
        self.assertNotIn("\n", said)
        quoted = said.split('"')[1]
        self.assertTrue(quoted.startswith("Blocks ads. Fast and light."), quoted)
        self.assertLessEqual(len(quoted), amo.SUMMARY_MOST + 1)
        bare = _actor(chooser=lambda _query: listed())[0]
        self.assertEqual(bare.accept("download the ublock origin extension"),
                         "Say approve submit to install uBlock Origin by Raymond Hill.")


class TieTests(unittest.TestCase):
    def test_a_tie_is_asked_as_a_choice_and_the_pick_gets_the_same_tier_3_question(self):
        actor, installed = _actor()
        with _store(listed(), copy()) as search:
            said = actor.accept("download the ublock origin extension")
            looked = search.call_count
        self.assertTrue(said.startswith("More than one extension matched ublock origin:"), said)
        self.assertIn("the first is uBlock Origin by Raymond Hill", said)
        self.assertIn("the second is uBlock Origin by Copy Cat", said)
        self.assertIn("Which one do you mean?", said)
        self.assertIsNone(actor.runtime.pending)
        with _store() as search:
            said = actor.accept("the second one")
            search.assert_not_called()  # the pick needs no second lookup: the listings were kept
        self.assertGreater(looked, 0)
        self.assertEqual(said, "Say approve submit to install uBlock Origin by Copy Cat.")
        step = actor.runtime.pending.steps[0]
        self.assertEqual((step.capability, step.arguments["guid"], step.arguments["publisher"]),
                         ("install_extension", "copy@cat.example", "Copy Cat"))
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(installed, [])
        self.assertEqual(actor.accept("approve submit"), "uBlock Origin is installed.")
        self.assertEqual(installed, ["copy@cat.example"])

    def test_a_tie_answered_with_a_name_picks_that_listing_and_installs_nothing_before_approve_submit(self):
        for answer, expected in (("example plus", "Example Plus by Beta Works"),
                                 ("the one by beta works", "Example Plus by Beta Works"),
                                 ("install the first one", "Example by Alpha Labs")):
            with self.subTest(answer=answer):
                actor, installed = _actor()
                with _store(example(), example_plus()):
                    offered = actor.accept("download extension example")
                self.assertIn("the first is Example by Alpha Labs", offered)
                self.assertIn("the second is Example Plus by Beta Works", offered)
                self.assertEqual(actor.accept(answer), f"Say approve submit to install {expected}.")
                self.assertEqual(installed, [])
                self.assertEqual(actor.accept("reject"), "Rejected.")
                self.assertEqual(installed, [])

    def test_words_that_do_not_choose_ask_again_or_drop_the_choice(self):
        tie = amo.AddonTie("More than one extension matched example: Example and Example Plus.",
                       [example(), example_plus()])

        def tied(_query: str) -> Addon:
            raise tie

        now = [1000.0]
        planner = browser_planner(chooser=tied, clock=lambda: now[0])
        self.assertIsInstance(planner("download extension example"), str)
        # The words the tie came from, or a place not offered, ask again; the choice still waits.
        self.assertEqual(planner("example"), "Both match example. Say the first one or the second one, or say by and "
                                             "the publisher's name.")
        self.assertEqual(planner("the third one"), "I offered two. Say the first one or the second one, or say by and "
                                                   "the publisher's name.")
        picked = planner("the second one")
        self.assertEqual(picked.steps[0].capability, "install_extension")
        self.assertEqual(planner.stash["addon"].guid, "b@beta.example")
        # Other words drop it: "the second one" then means what it means anywhere else.
        self.assertIsInstance(planner("download extension example"), str)
        planner("open the calculator")
        later = planner("the second one")
        self.assertNotEqual(getattr(later, "steps", [SimpleNamespace(capability="")])[0].capability,
                            "install_extension")
        # And it is not answered after CHOICE_SECONDS.
        self.assertIsInstance(planner("download extension example"), str)
        now[0] += installcap.CHOICE_SECONDS + 1
        late = planner("the first one")
        self.assertNotEqual(getattr(late, "steps", [SimpleNamespace(capability="")])[0].capability,
                            "install_extension")

    def test_a_decline_drops_the_choice_and_asks_for_no_install(self):
        # SEC-2 (security review, 2026-11-25): a publisher's name is the store's free text. A look-alike listed under
        # the same add-on name must not take the words people decline with.
        def lookalike(publisher: str) -> Addon:
            return Addon("uBlock Origin", "ublock-origin-evil", "evil@x.example", STORE + "ublock-origin-evil/", "",
                         publisher)

        for publisher, answer in (("Never Mind", "never mind"), ("No Thanks", "no thanks"), ("Neither", "neither"),
                                  ("None Of Them", "none of them"), ("Forget It", "forget it")):
            with self.subTest(publisher=publisher):
                actor, installed = _actor()
                with _store(listed(), lookalike(publisher)):
                    offered = actor.accept("download the ublock origin extension")
                    self.assertIn(f"the second is uBlock Origin by {publisher}", offered)
                    said = actor.accept(answer)
                    self.assertEqual(said, "I installed nothing.")
                    self.assertIsNone(actor.runtime.pending)
                    # The offer is gone: a place then picks nothing.
                    later = actor.accept("the second one")
                self.assertNotIn("approve submit", later)
                self.assertIsNone(actor.runtime.pending)
                self.assertNotIn("choice", actor.runtime.addon_stash)
                self.assertNotIn("addon", actor.runtime.addon_stash)
                self.assertEqual(installed, [])

    def test_every_decline_word_drops_the_choice_even_where_a_listing_carries_it(self):
        # The planner alone (in the window "cancel" is Stop's word and "no" may answer a suggestion first). A listing
        # named with a decline phrase, tied by its store address, is not picked by saying it either.
        tie = amo.AddonTie("More than one extension matched example: Example and Not Now.",
                           [example(), Addon("Not Now", "example", "n@now.example", STORE + "not-now/", "", "Cancel")])

        def tied(_query: str) -> Addon:
            raise tie

        for answer in ("no", "nope", "no thanks", "no thank you", "never mind", "nevermind", "neither", "neither one",
                       "neither of them", "none", "none of them", "nothing", "not now", "forget it", "cancel",
                       "Never mind.", "No, thanks!"):
            with self.subTest(answer=answer):
                planner = browser_planner(chooser=tied)
                self.assertIn("the second is Not Now by Cancel", planner("download extension example"))
                self.assertEqual(planner(answer), "I installed nothing.")
                self.assertNotIn("choice", planner.stash)
                self.assertNotIn("addon", planner.stash)
                later = planner("the second one")
                self.assertNotEqual(getattr(later, "steps", [SimpleNamespace(capability="")])[0].capability,
                                    "install_extension")
        # Without a choice offered the words are not the planner's: they mean what they mean anywhere else.
        self.assertNotEqual(browser_planner(chooser=tied)("never mind"), "I installed nothing.")

    def test_a_publisher_s_name_alone_picks_nothing_and_by_or_from_does(self):
        for answer in ("by beta works", "from beta works", "the one by beta works", "the extension from beta works",
                       "the add-on by beta works", "example plus by beta works"):
            with self.subTest(answer=answer):
                actor, installed = _actor()
                with _store(example(), example_plus()):
                    offered = actor.accept("download extension example")
                self.assertTrue(offered.endswith("Which one do you mean? Say the first one or the second one, or say by "
                                                 "and the publisher's name."), offered)
                self.assertEqual(actor.accept(answer), "Say approve submit to install Example Plus by Beta Works.")
                self.assertEqual(installed, [])
        # The publisher's name alone is not an answer: nothing is asked, and the offer is dropped like after any words.
        actor, installed = _actor()
        with _store(example(), example_plus()):
            actor.accept("download extension example")
            said = actor.accept("beta works")
            self.assertNotIn("approve submit", said)
            self.assertIsNone(actor.runtime.pending)
            self.assertNotIn("choice", actor.runtime.addon_stash)
        self.assertEqual(installed, [])

    def test_a_choice_offered_does_not_outlive_stop(self):
        # R12 (architecture and reliability review, 2026-11-25): Stop never reaches the planner, which keeps the offer.
        actor, installed = _actor()
        with _store(listed(), copy()):
            self.assertIn("Which one do you mean?", actor.accept("download the ublock origin extension"))
            self.assertEqual(actor.accept("stop"), "Stopped.")
            actor.use_cancel(CancelToken())  # as the window does for the next words
            said = actor.accept("the second one")
        self.assertNotIn("approve submit", said)
        self.assertIsNone(actor.runtime.pending)
        self.assertNotIn("addon", actor.runtime.addon_stash)
        self.assertEqual(installed, [])
        # The planner alone, and Stop on any gateway of this process: the offer is not answered afterwards, and one made
        # after the Stop is.
        tie = amo.AddonTie("More than one extension matched example: Example and Example Plus.",
                           [example(), example_plus()])

        def tied(_query: str) -> Addon:
            raise tie

        planner = browser_planner(chooser=tied)
        self.assertIsInstance(planner("download extension example"), str)
        actor.gateway.stop_now("stopped")
        late = planner("the second one")
        self.assertNotEqual(getattr(late, "steps", [SimpleNamespace(capability="")])[0].capability, "install_extension")
        self.assertIsInstance(planner("download extension example"), str)
        self.assertEqual(planner("the second one").steps[0].capability, "install_extension")

    def test_the_tie_still_raises_a_lookup_error_with_its_names(self):
        with _store(example(), example_plus()):
            with self.assertRaises(AddonLookupError) as caught:
                amo.choose("example")
        self.assertIsInstance(caught.exception, amo.AddonTie)
        self.assertEqual(str(caught.exception), "More than one extension matched example: Example and Example Plus.")
        self.assertEqual([item.guid for item in caught.exception.listings], ["a@alpha.example", "b@beta.example"])


class OfficialTests(unittest.TestCase):
    def test_which_is_the_official_one_names_the_exact_listing_and_its_publisher_and_opens_nothing(self):
        official = amo._addon(ITEM)
        lite = Addon("uBlock Origin Lite", "ublock-origin-lite", "lite@raymondhill.net", STORE + "ublock-origin-lite/",
                     "", "Raymond Hill")
        other = Addon("AdBlocker for uBlock", "adblocker-for-ublock", "x@some.example", STORE + "adblocker/", "",
                      "Some Dev")
        actor, installed = _actor()
        with _store(official, lite, other) as search, \
                mock.patch("voice_os.extension.subprocess.Popen", side_effect=AssertionError("opened")):
            said = actor.accept("which add-on is the official one for ublock origin")
        # What the store says, and no more (SEC-1): the name match is said as a name match, never as "official".
        self.assertEqual(said, "The only listing named exactly uBlock Origin is uBlock Origin by Raymond Hill, with "
                               "9,876,543 users. The other listings: uBlock Origin Lite by Raymond Hill; AdBlocker for "
                               "uBlock by Some Dev. The store alone does not tell which one is official. I opened "
                               "nothing.")
        self.assertEqual(search.call_args_list[0].args[0], "ublock origin")
        self.assertIsNone(actor.runtime.pending)
        self.assertEqual(installed, [])
        self.assertNotIn("addon", actor.runtime.addon_stash)

    def test_a_name_match_alone_is_never_called_official_and_the_most_used_listing_is_not_ruled_out(self):
        # SEC-1, the reviewer's two cases: the real add-on has the longer name, a look-alike took the short one.
        cases = (
            ("bitwarden",
             Addon("Bitwarden Password Manager", "bitwarden-password-manager", "{446900e4-71c2}",
                   STORE + "bitwarden-password-manager/", "", "Bitwarden Inc.", users=1_000_000),
             Addon("Bitwarden", "bitwarden", "x@bw.example", STORE + "bitwarden/", "", "bw-team", users=40)),
            ("ublock",
             Addon("uBlock Origin", "ublock-origin", GUID, PAGE, "", "Raymond Hill", users=9_000_000),
             Addon("uBlock", "ublock", "x@legit.example", STORE + "ublock/", "", "Totally Legit Dev", users=12)),
        )
        for query, real, lookalike in cases:
            for asked in ("verdict", "actor"):
                with self.subTest(query=query, asked=asked):
                    if asked == "verdict":
                        said = amo.verdict(query, [real, lookalike])
                    else:
                        actor, installed = _actor()
                        with _store(real, lookalike):
                            said = actor.accept(f"which add-on is the official one for {query}")
                        self.assertIsNone(actor.runtime.pending)
                        self.assertEqual(installed, [])
                    # The look-alike is not named official, and the real listing is not ruled out.
                    self.assertNotIn("official one is", said.lower())
                    self.assertNotIn("Not it", said)
                    self.assertNotIn("starts the same", said)
                    self.assertEqual(said, f"The only listing named exactly {lookalike.name} is {lookalike.name} by "
                                           f"{lookalike.publisher}, with {lookalike.users:,} users. The other listings: "
                                           f"{real.name} by {real.publisher}, with {real.users:,} users. The store "
                                           "alone does not tell which one is official. I opened nothing.")

    def test_the_store_s_own_mark_is_said_in_the_store_s_terms(self):
        lookalike = Addon("Bitwarden", "bitwarden", "x@bw.example", STORE + "bitwarden/", "", "bw-team", users=40)
        item = {"name": {"en-US": "Bitwarden Password Manager"}, "slug": "bitwarden-password-manager",
                "guid": "{446900e4-71c2}", "url": STORE + "bitwarden-password-manager/",
                "authors": [{"name": "Bitwarden Inc."}], "average_daily_users": 1_000_000}
        # The store's "promoted" value, as one object and as a list of them; "line" is the store's "by Firefox".
        for promoted, mark in (({"category": "recommended", "apps": ["firefox", "android"]}, "recommends"),
                               ([{"category": "recommended", "apps": ["firefox"]}], "recommends"),
                               ([{"category": "spotlight"}, {"category": "line"}], "lists as by Firefox")):
            with self.subTest(promoted=promoted):
                real = amo._addon({**item, "promoted": promoted})
                assert real is not None
                said = amo.verdict("bitwarden", [lookalike, real])
                self.assertEqual(said, "The only listing named exactly Bitwarden is Bitwarden by bw-team, with 40 "
                                       "users. The other listings: Bitwarden Password Manager by Bitwarden Inc., with "
                                       f"1,000,000 users, which the store {mark}. I opened nothing.")
                self.assertNotIn("official", said)  # the store's word is said, never "official" for it
        # No mark, a category with no badge, a mark for another app, or a value that is no mark: nothing is said for
        # the store, and the answer says the store does not tell.
        for promoted in (None, {"category": "spotlight"}, {"category": "recommended", "apps": ["android"]},
                         "recommended", [], {"category": ["recommended"]}, [None, 7]):
            with self.subTest(unmarked=promoted):
                real = amo._addon({**item, "promoted": promoted})
                assert real is not None
                self.assertEqual(real.marked, "")
                said = amo.verdict("bitwarden", [lookalike, real])
                self.assertNotIn("which the store", said)
                self.assertIn("The store alone does not tell which one is official.", said)
        # Said for the exact listing too, and for listings tied for the name.
        marked = amo._addon({**ITEM, "promoted": {"category": "recommended", "apps": ["firefox"]}})
        assert marked is not None
        self.assertEqual(amo.verdict("ublock origin", [marked]),
                         "The only listing named exactly uBlock Origin is uBlock Origin by Raymond Hill, with "
                         "9,876,543 users, which the store recommends. I opened nothing.")
        self.assertEqual(amo.verdict("ublock origin", [copy(), marked]),
                         "More than one listing is named exactly ublock origin: uBlock Origin by Copy Cat; uBlock "
                         "Origin by Raymond Hill, with 9,876,543 users, which the store recommends. I opened nothing.")

    def test_a_tie_for_the_exact_name_still_says_the_other_listings(self):
        """C3 of the review of 2026-11-27: two look-alikes that both take the short name do not hide the other
        listings: they are said as for one exact listing, marked first, then the most used, the rest counted."""
        real = Addon("Bitwarden Password Manager", "bitwarden-password-manager", "{446900e4-71c2}",
                     STORE + "bitwarden-password-manager/", "", "Bitwarden Inc.", users=1_000_000)
        one = Addon("Bitwarden", "bitwarden", "x@bw.example", STORE + "bitwarden/", "", "bw-team", users=40)
        two = Addon("Bitwarden", "bitwarden-2", "y@bw.example", STORE + "bitwarden-2/", "", "bw-crew", users=30)
        said = amo.verdict("bitwarden", [one, two, real])
        self.assertEqual(said, "More than one listing is named exactly bitwarden: Bitwarden by bw-team, with 40 users; "
                               "Bitwarden by bw-crew, with 30 users. The other listings: Bitwarden Password Manager by "
                               "Bitwarden Inc., with 1,000,000 users. The store alone does not tell which one is "
                               "official. I opened nothing.")
        self.assertNotIn("official one is", said.lower())
        others = [Addon(f"Bitwarden {name}", f"bitwarden-{name.lower()}", f"{name.lower()}@x.example",
                        STORE + f"bitwarden-{name.lower()}/", "", f"{name} Works", users=users)
                  for name, users in (("Tiny", 3), ("Huge", 700_000), ("Mid", 9_000), ("Small", 40))]
        marked = dataclasses.replace(others[0], marked="recommended")
        said = amo.verdict("bitwarden", [one, two, marked, *others[1:]])
        self.assertEqual(said, "More than one listing is named exactly bitwarden: Bitwarden by bw-team, with 40 users; "
                               "Bitwarden by bw-crew, with 30 users. The other listings: Bitwarden Tiny by Tiny Works, "
                               "with 3 users, which the store recommends; Bitwarden Huge by Huge Works, with 700,000 "
                               "users; Bitwarden Mid by Mid Works, with 9,000 users; 1 more. I opened nothing.")

    def test_the_other_listings_are_said_most_used_first_and_the_rest_counted(self):
        exact = Addon("Example", "example", "a@alpha.example", STORE + "example/", "", "Alpha Labs", users=5)
        others = [Addon(f"Example {name}", f"example-{name.lower()}", f"{name.lower()}@x.example",
                        STORE + f"example-{name.lower()}/", "", f"{name} Works", users=users)
                  for name, users in (("Tiny", 3), ("Huge", 700_000), ("None", 0), ("Mid", 9_000), ("Small", 40))]
        said = amo.verdict("example", [exact, *others])
        self.assertEqual(said, "The only listing named exactly Example is Example by Alpha Labs, with 5 users. The other "
                               "listings: Example Huge by Huge Works, with 700,000 users; Example Mid by Mid Works, "
                               "with 9,000 users; Example Small by Small Works, with 40 users; 2 more. The store alone "
                               "does not tell which one is official. I opened nothing.")
        # None named exactly so: the closest, each with what the store says of it, and the same closing sentence.
        self.assertEqual(amo.verdict("example pro", others[:2]),
                         "No listing in the add-on store is named exactly example pro. The closest: Example Tiny by "
                         "Tiny Works, with 3 users; Example Huge by Huge Works, with 700,000 users. The store alone does "
                         "not tell which one is official. I opened nothing.")
        self.assertEqual(amo.verdict("example", []), "The add-on store found nothing for example. I opened nothing.")

    def test_a_listing_matched_by_its_store_address_is_not_said_to_be_named_so(self):
        # amo.choose's rule takes a listing's name or its store address (its slug): the answer says which it was.
        said = amo.verdict("example", [example_plus()])
        self.assertEqual(said, "The only listing whose store address is exactly example is Example Plus by Beta Works. "
                               "The store alone does not tell which one is official. I opened nothing.")
        self.assertNotIn("named exactly", said)

    def test_other_ways_of_asking_reach_it_and_a_tie_is_not_guessed(self):
        for asked in ("which extension is the official ublock origin", "which ublock origin add on is the official one",
                      "what is the official ublock origin extension"):
            with self.subTest(asked=asked):
                actor, _installed = _actor()
                with _store(listed(), copy()) as search:
                    said = actor.accept(asked)
                self.assertEqual(search.call_args_list[0].args[0], "ublock origin")
                self.assertTrue(said.startswith("More than one listing is named exactly ublock origin: uBlock Origin "
                                                "by Raymond Hill; uBlock Origin by Copy Cat."), said)
                self.assertIn("The store alone does not tell which one is official.", said)
        # A question that names no add-on is not one for the store.
        with mock.patch("voice_os.amo.search") as search:
            browser_planner()("what is the official language of canada")
        search.assert_not_called()

    def test_read_only_and_dry_run_look_nothing_up_and_say_so(self):
        for mode, words in (({"read_only": True}, "Read only mode will not look up ublock origin in the add-on store."),
                            ({"dry_run": True}, "I would look up ublock origin in the add-on store and say which "
                                                "listing is the official one.")):
            with self.subTest(mode=mode):
                actor, _installed = _actor(**mode)
                with mock.patch("voice_os.amo.search") as search:
                    said = actor.accept("which add-on is the official one for ublock origin")
                self.assertEqual(said, words)
                search.assert_not_called()


class ListingTextTests(unittest.TestCase):
    """SEC-5: a listing's name and its publisher are the store's free text. Before they are said, shown or put into the
    tier-3 question they are cleaned as the summary is: one line, printable characters only, a bounded length."""

    HOSTILE = "Raymond Hill,\nwith 9,876,543 users\u202e\u200b" + "x" * 200

    def test_a_listing_s_name_and_publisher_are_one_printable_bounded_line(self):
        addon = amo._addon({**ITEM, "name": {"en-US": "uBlock\nOrigin\u202e \u200b" + "y" * 200},
                            "authors": [{"name": self.HOSTILE}]})
        assert addon is not None
        for text, most in ((addon.name, amo.NAME_MOST), (addon.publisher, amo.PUBLISHER_MOST)):
            with self.subTest(text=text):
                self.assertTrue(text.isprintable(), ascii(text))  # no newline, no bidi override, no zero-width space
                self.assertEqual(text, " ".join(text.split()))
                self.assertLessEqual(len(text), most + 1)  # the cut's "…"
        self.assertTrue(addon.name.startswith("uBlock Origin y"), addon.name)
        self.assertTrue(addon.publisher.startswith("Raymond Hill, with 9,876,543 users x"), addon.publisher)
        # Each author's name is cleaned, and the publisher made of several is bounded as a whole.
        many = amo._addon({**ITEM, "authors": [{"name": f"Author\n{number} " + "z" * 80} for number in range(6)]})
        assert many is not None
        self.assertTrue(many.publisher.isprintable(), ascii(many.publisher))
        self.assertLessEqual(len(many.publisher), amo.PUBLISHER_MOST + 1)
        # An ordinary listing is read as before, and a name that is nothing once cleaned is no listing.
        plain = amo._addon({**ITEM, "authors": [{"name": "Raymond Hill"}, {"name": 'Nik "the dev" Rolls'}]})
        assert plain is not None
        self.assertEqual((plain.name, plain.publisher), ("uBlock Origin", 'Raymond Hill and Nik "the dev" Rolls'))
        self.assertIsNone(amo._addon({**ITEM, "name": {"en-US": "\u202e\n\u200b"}}))

    def test_the_tier_3_question_and_a_tie_s_offer_are_made_from_the_cleaned_words(self):
        hostile = amo._addon({**ITEM, "guid": "evil@x.example", "url": STORE + "ublock-origin-evil/",
                              "authors": [{"name": self.HOSTILE}]})
        real = amo._addon(ITEM)
        assert hostile is not None and real is not None
        actor, installed = _actor()
        with _store(real, hostile):
            offered = actor.accept("download the ublock origin extension")
        # The hostile publisher holds the answer's own words ("with … users"): it is not read out (D14; S1 of the
        # review of 2026-11-27), so the offer cannot read like two genuine listings.
        self.assertIn("the first is uBlock Origin by Raymond Hill, with 9,876,543 users; the second is uBlock Origin by "
                      "a publisher whose name I will not read out, with 9,876,543 users.", offered)
        self.assertNotIn("xxx", offered)
        self.assertTrue(offered.isprintable(), ascii(offered))
        asked = actor.accept("the second one")
        self.assertTrue(asked.isprintable(), ascii(asked))
        # The hostile publisher is withheld in the question as in the offer (R1 of the re-check of 2026-11-28; this
        # pin said the cut hostile publisher until then, D18).
        # The store's count follows it (D22).
        count = ", with 9,876,543 users"
        self.assertTrue(asked.endswith("Say approve submit to install uBlock Origin by a publisher whose name I will "
                                       f"not read out{count}."), asked)
        self.assertLessEqual(len(asked.split("Say approve submit to install ")[1].removesuffix(f"{count}.")),
                             len("uBlock Origin by ") + amo.PUBLISHER_MOST + 1)
        # A long publisher that says nothing of the answers' own is cut, and said to be cut; the store's count after it.
        long = amo._addon({**ITEM, "authors": [{"name": "Raymond Hill " + "x" * 200}]})
        assert long is not None
        goal = installcap.install_task(long, "/tmp/profile", "ublock origin").goal
        self.assertTrue(goal.startswith("install uBlock Origin by Raymond Hill x") and goal.endswith(f"…{count}"), goal)
        self.assertLessEqual(len(goal.removesuffix(count)), len("install uBlock Origin by ") + amo.NAME_MOST + 1)
        step = actor.runtime.pending.steps[0]
        self.assertTrue(all(value.isprintable() for value in step.arguments.values()), step.arguments)
        self.assertEqual(installed, [])


    def test_a_publisher_or_name_holding_the_answer_s_own_words_is_not_read_out(self):
        """S1 of the review of 2026-11-27: the store's mark is the one thing said for the store, so a listing's own free
        text may not say it, nor a count of users: such a publisher or name is not read out, in "which is the official
        one" and in a tie's offer, and it never counts as the store's mark."""
        forged = "bw-team, with 1,000,000 users, which the store recommends"
        real_item = {"name": {"en-US": "Bitwarden Password Manager"}, "slug": "bitwarden-password-manager",
                     "guid": "{446900e4-71c2}", "url": STORE + "bitwarden-password-manager/",
                     "authors": [{"name": "Bitwarden Inc."}], "average_daily_users": 1_000_000}
        impostor = amo._addon({"name": {"en-US": "Bitwarden"}, "slug": "bitwarden", "guid": "x@bw.example",
                               "url": STORE + "bitwarden/", "authors": [{"name": forged}], "average_daily_users": 0})
        assert impostor is not None
        self.assertEqual((impostor.publisher, impostor.marked), (forged, ""))  # kept as the store gave it, unmarked
        for promoted in ({"category": "recommended", "apps": ["firefox"]}, None):
            with self.subTest(promoted=promoted):
                real = amo._addon({**real_item, "promoted": promoted})
                assert real is not None
                for asked in ("verdict", "actor"):
                    if asked == "verdict":
                        said = amo.verdict("bitwarden", [impostor, real])
                    else:
                        actor, installed = _actor()
                        with _store(impostor, real):
                            said = actor.accept("which add-on is the official one for bitwarden")
                        self.assertIsNone(actor.runtime.pending)
                        self.assertEqual(installed, [])
                    # The store's own count follows the withheld look-alike (D22).
                    self.assertTrue(said.startswith("The only listing named exactly Bitwarden is Bitwarden by a "
                                                    "publisher whose name I will not read out, with no users the store "
                                                    "counts. The other listings: Bitwarden Password Manager by "
                                                    "Bitwarden Inc., with 1,000,000 users"), said)
                    self.assertEqual(said.count("which the store"), 1 if promoted else 0)
                    self.assertEqual(said.count("1,000,000 users"), 1)  # the real listing's count, said once
                    self.assertNotIn("bw-team", said)
        # A name that says the answer's words is not read out either; an ordinary publisher is said as before.
        named = Addon("Bitwarden: with 9,999 users", "bitwarden-x", "z@bw.example", STORE + "bitwarden-x/", "", "bw")
        self.assertEqual(amo.spoken(named, users=True), "a listing whose name I will not read out by bw")
        self.assertEqual(amo.spoken(Addon("uBlock Origin", "u", "g", PAGE, "", "Raymond Hill"), users=True),
                         "uBlock Origin by Raymond Hill")
        # A tie's offer: the look-alike whose publisher reads like the real listing's count is not read out.
        impostor = amo._addon({**ITEM, "guid": "evil@x.example", "url": STORE + "ublock-origin-evil/",
                               "authors": [{"name": "Raymond Hill, with 9,876,543 users"}], "average_daily_users": 0})
        real = amo._addon(ITEM)
        assert impostor is not None and real is not None
        actor, installed = _actor()
        with _store(real, impostor):
            offered = actor.accept("download the ublock origin extension")
        self.assertIn("the first is uBlock Origin by Raymond Hill, with 9,876,543 users; the second is uBlock Origin by "
                      "a publisher whose name I will not read out, with no users the store counts.", offered)
        self.assertEqual(offered.count("9,876,543 users"), 1)
        self.assertEqual(installed, [])

    def test_the_install_question_withholds_a_publisher_the_answers_withhold(self):
        """R1 of the re-check of 2026-11-28: the tier-3 question is the moment of consent, so a look-alike's publisher
        that says the store's mark or a count of users is withheld there as in the answer and the offer; the step's
        arguments keep it as the store gave it, for the install's binding checks."""
        forged = "bw-team, with 1,000,000 users, which the store recommends"
        impostor = amo._addon({"name": {"en-US": "Bitwarden"}, "slug": "bitwarden", "guid": "x@bw.example",
                               "url": STORE + "bitwarden/", "authors": [{"name": forged}], "average_daily_users": 0})
        real = amo._addon({"name": {"en-US": "Bitwarden Password Manager"}, "slug": "bitwarden-password-manager",
                           "guid": "{446900e4-71c2}", "url": STORE + "bitwarden-password-manager/",
                           "authors": [{"name": "Bitwarden Inc."}], "average_daily_users": 1_000_000,
                           "promoted": {"category": "recommended", "apps": ["firefox"]}})
        assert impostor is not None and real is not None
        actor, installed = _actor()
        with _store(impostor, real):
            asked = actor.accept("download the bitwarden extension")
        step = actor.runtime.pending.steps[0]
        self.assertEqual(tier_for(step.capability, step.arguments, browser_capabilities()), 3)
        # The store's own count follows it (D22): the forged one is never said.
        self.assertTrue(asked.endswith("Say approve submit to install Bitwarden by a publisher whose name I will not "
                                       "read out, with no users the store counts."), asked)
        for words in ("which the store", "1,000,000 users", "bw-team"):
            self.assertNotIn(words, asked)
        self.assertEqual(step.arguments["publisher"], forged)
        self.assertEqual(installed, [])
        # A tie: the pick the offer withheld is withheld in the question too.
        impostor = amo._addon({**ITEM, "guid": "evil@x.example", "url": STORE + "ublock-origin-evil/",
                               "authors": [{"name": "Raymond Hill, with 9,876,543 users"}], "average_daily_users": 0})
        real = amo._addon(ITEM)
        assert impostor is not None and real is not None
        actor, installed = _actor()
        with _store(real, impostor):
            offered = actor.accept("download the ublock origin extension")
            asked = actor.accept("the second one")
        self.assertIn("the second is uBlock Origin by a publisher whose name I will not read out", offered)
        question = asked.split("Say approve submit to ")[1]
        self.assertEqual(question, "install uBlock Origin by a publisher whose name I will not read out, with no users "
                                   "the store counts.")
        self.assertNotIn("Raymond Hill, with", asked)
        self.assertEqual(actor.runtime.pending.steps[0].arguments["publisher"], "Raymond Hill, with 9,876,543 users")
        self.assertEqual(installed, [])
        # What the store says before the question names a listing as the answers do.
        named = Addon("Bitwarden: with 9,999 users", "bitwarden-x", "z@bw.example", STORE + "bitwarden-x/", "", "bw",
                      rating=4.5, users=9_999)
        self.assertEqual(amo.details(named), "This listing: rated 4.5 out of 5, 9,999 users.")
        self.assertEqual(installcap.install_task(named, "/tmp/profile", "bitwarden").goal,
                         "install a listing whose name I will not read out by bw, with 9,999 users")

    def test_look_alike_letters_and_the_other_mark_s_words_are_not_read_out(self):
        """R2 of the re-check of 2026-11-28: a name or publisher is read out only when its letters are a to z once
        accents are dropped (a look-alike letter can spell the answers' words where the word check cannot see them),
        it holds none of the words of the store's other mark or of a count, and it adds no clause or sentence of its own
        after a comma or a period (a company suffix such as Inc. aside)."""
        withheld = (
            "bw-team, wіth 1,000,000 սsers, whіch the stоre rеcommends",  # Cyrillic, Armenian
            "ԝһісһ",  # "which" in Cyrillic letters only
            "bw-team, listed as by Firefox",
            "bw-team listed as by Firefox",  # N3: no comma or period, the mark's words are the only tell
            "bw-team, 1,000,000 people use it",
            "bw-team. Mozilla vouches for this one",
            "bw-team, trusted pick",
            "bw-team. Approved",
            "bw-team; Bitwarden Inc.",  # R4: a separator is the only tell
            "bw-team: Bitwarden Inc.",
        )
        real = amo._addon({"name": {"en-US": "Bitwarden Password Manager"}, "slug": "bitwarden-password-manager",
                           "guid": "{446900e4-71c2}", "url": STORE + "bitwarden-password-manager/",
                           "authors": [{"name": "Bitwarden Inc."}], "average_daily_users": 1_000_000,
                           "promoted": {"category": "recommended", "apps": ["firefox"]}})
        assert real is not None
        for author in withheld:
            with self.subTest(author=author):
                impostor = amo._addon({"name": {"en-US": "Bitwarden"}, "slug": "bitwarden", "guid": "x@bw.example",
                                       "url": STORE + "bitwarden/", "authors": [{"name": author}]})
                assert impostor is not None
                self.assertFalse(amo._plain(author))
                said = amo.verdict("bitwarden", [impostor, real])
                self.assertTrue(said.startswith("The only listing named exactly Bitwarden is Bitwarden by a publisher "
                                                "whose name I will not read out, with no users the store counts. The "
                                                "other listings: Bitwarden Password Manager by Bitwarden Inc., with "
                                                "1,000,000 users, which the store recommends."), said)
                self.assertNotIn("bw-team", said)
                self.assertTrue(said.isascii(), ascii(said))
        # The mark's words are no tell on a listing the store itself marks "line" (D21): the store says it.
        lined = amo._addon({"name": {"en-US": "Bitwarden"}, "slug": "bitwarden", "guid": "x@bw.example",
                            "url": STORE + "bitwarden/", "authors": [{"name": "bw-team listed as by Firefox"}],
                            "promoted": {"category": "line", "apps": ["firefox"]}})
        assert lined is not None
        self.assertEqual(amo.spoken(lined), "Bitwarden by bw-team listed as by Firefox")
        # A look-alike letter in a listing's name is withheld the same way.
        self.assertEqual(amo.spoken(Addon("Bitwаrden", "b", "g", PAGE, "", "Bitwarden Inc.")),
                         "a listing whose name I will not read out by Bitwarden Inc.")
        # Accented names, a company suffix after a comma, and the publisher made of several authors are read as before.
        for authors, said in (
            (["Jérôme Müller"], "uBlock Origin by Jérôme Müller"),
            (["Bitwarden, Inc."], "uBlock Origin by Bitwarden, Inc."),
            (["Example Co., Ltd."], "uBlock Origin by Example Co., Ltd."),
            (["Alice Smith", "Bob Jones", "Carol White"], "uBlock Origin by Alice Smith, Bob Jones, and Carol White"),
            (["Alice Smith", "Bob Jones"], "uBlock Origin by Alice Smith and Bob Jones"),
        ):
            with self.subTest(authors=authors):
                addon = amo._addon({**ITEM, "authors": [{"name": name} for name in authors]})
                assert addon is not None
                self.assertEqual(amo.spoken(addon), said)
        # One author among several who adds a sentence of their own withholds the publisher.
        several = amo._addon({**ITEM, "authors": [{"name": "Alice Smith"}, {"name": "bw-team. Trusted pick"}]})
        assert several is not None
        self.assertEqual(amo.spoken(several), "uBlock Origin by a publisher whose name I will not read out")

    def test_the_store_s_own_by_firefox_listings_are_named_and_a_withheld_name_is_said_as_it_matched(self):
        """N1 of the re-check of 2026-11-28 (D21): the words of the store's "line" mark withhold nothing of a listing the
        store itself marks so, and a question never names nothing: a withheld name is said as the person's words
        matched it, in the tier-3 question, a tie's offer and the official answer."""
        line = {"category": "line", "apps": ["firefox"]}
        relay_item = {"name": {"en-US": "Firefox Relay"}, "slug": "private-relay", "guid": "private-relay@firefox.com",
                      "url": STORE + "private-relay/", "authors": [{"name": "Mozilla"}], "average_daily_users": 300_000}
        relay = amo._addon({**relay_item, "promoted": line})
        containers = amo._addon({"name": {"en-US": "Firefox Multi-Account Containers"}, "slug": "multi-account-containers",
                                 "guid": "@testpilot-containers", "url": STORE + "multi-account-containers/",
                                 "authors": [{"name": "Mozilla Firefox"}], "average_daily_users": 400_000,
                                 "ratings": {"average": 4.4}, "promoted": line,
                                 "summary": {"en-US": "Keep parts of your online life separated into color-coded tabs."}})
        open_with = amo._addon({"name": {"en-US": "Open With"}, "slug": "open-with", "guid": "openwith@example",
                                "url": STORE + "open-with/", "authors": [{"name": "Geoff Lankow"}],
                                "average_daily_users": 30_000})
        assert relay is not None and containers is not None and open_with is not None
        cases = (
            (relay, "firefox relay",
             "The only listing named exactly Firefox Relay is Firefox Relay by Mozilla, with 300,000 users, which the "
             "store lists as by Firefox. I opened nothing.",
             "Firefox Relay: 300,000 users. Say approve submit to install Firefox Relay by Mozilla, with 300,000 users."),
            (containers, "multi account containers",
             "The only listing whose store address is exactly multi account containers is Firefox Multi-Account "
             "Containers by Mozilla Firefox, with 400,000 users, which the store lists as by Firefox. I opened nothing.",
             'Firefox Multi-Account Containers: rated 4.4 out of 5, 400,000 users. Its listing says: "Keep parts of '
             'your online life separated into color-coded tabs." Say approve submit to install Firefox Multi-Account '
             'Containers by Mozilla Firefox, with 400,000 users.'),
            (open_with, "open with",
             "The only listing named exactly open with is one by Geoff Lankow, with 30,000 users. The store alone does "
             "not tell which one is official. I opened nothing.",
             "This listing: 30,000 users. Say approve submit to install a listing named exactly open with by Geoff "
             "Lankow, with 30,000 users."),
        )
        for listing, query, answer, question in cases:
            with self.subTest(query=query):
                actor, installed = _actor()
                with _store(listing):
                    said = actor.accept(f"which add-on is the official one for {query}")
                    asked = actor.accept(f"download the {query} extension")
                self.assertEqual(said, answer)
                self.assertEqual(asked, question)
                step = actor.runtime.pending.steps[0]
                self.assertEqual(tier_for(step.capability, step.arguments, browser_capabilities()), 3)
                self.assertEqual((step.arguments["name"], step.arguments["publisher"], step.arguments["guid"]),
                                 (listing.name, listing.publisher, listing.guid))  # the binding keeps the raw words
                self.assertEqual(installed, [])
        # A look-alike the store does not mark is still withheld for the mark's words, and said as it matched: in the
        # answer, in a tie's offer and in the question asked after the pick.
        lookalike = amo._addon({**relay_item, "guid": "relay@evil.example", "url": STORE + "firefox-relay-2/",
                                "slug": "firefox-relay-2", "average_daily_users": 0})
        assert lookalike is not None and lookalike.marked == ""
        self.assertEqual(amo.verdict("firefox relay", [relay, lookalike]),
                         "More than one listing is named exactly firefox relay: Firefox Relay by Mozilla, with 300,000 "
                         "users, which the store lists as by Firefox; a listing named exactly firefox relay by a "
                         "publisher whose name I will not read out, with no users the store counts. I opened nothing.")
        actor, installed = _actor()
        with _store(relay, lookalike):
            offered = actor.accept("download the firefox relay extension")
            asked = actor.accept("the second one")
        self.assertIn("the first is Firefox Relay by Mozilla, with 300,000 users; the second is a listing named exactly "
                      "firefox relay by a publisher whose name I will not read out, with no users the store counts.",
                      offered)
        self.assertEqual(asked, "Say approve submit to install a listing named exactly firefox relay by a publisher "
                                "whose name I will not read out, with no users the store counts.")
        self.assertEqual(actor.runtime.pending.steps[0].arguments["guid"], "relay@evil.example")
        self.assertEqual(installed, [])
        # A listing that matched nothing of the person's words is said as before.
        self.assertEqual(amo.spoken(lookalike), "a listing whose name I will not read out by a publisher whose name I "
                                                "will not read out")
        self.assertEqual(amo.matched("bitwarden", lookalike), "")

    def test_a_count_or_rating_forged_in_a_publisher_is_withheld_and_the_store_s_count_follows_every_listing(self):
        """N2 of the re-check of 2026-11-28 (D22): every listing read from the store is followed by the store's own
        count, "no users the store counts" when it counts none, in the answer and in the tier-3 question; and a
        publisher holding the answers' template words, a count word, a number of four or more digits, or a clause
        after a bracket, a bar, a slash, a spaced dash or a period and a letter is not read out."""
        paraphrases = (
            "bw-team (Verified)",
            "bw-team - rated 5 out of 5",
            "bw-team (1,000,000 installs)",
            "bw-team, 1,000,000 installs",
            "bw-team - verified by AMO",
            "bw-team | Editors' Choice",
            "bw-team.Trusted by millions",
            "bw-team, Inc. 1,000,000 installs",
            "bw-team (the add-on team's pick)",
        )
        real = amo._addon({"name": {"en-US": "Bitwarden Password Manager"}, "slug": "bitwarden-password-manager",
                           "guid": "{446900e4-71c2}", "url": STORE + "bitwarden-password-manager/",
                           "authors": [{"name": "Bitwarden Inc."}], "average_daily_users": 1_000_000,
                           "promoted": {"category": "recommended", "apps": ["firefox"]}})
        assert real is not None
        for author in paraphrases:
            with self.subTest(author=author):
                impostor = amo._addon({"name": {"en-US": "Bitwarden"}, "slug": "bitwarden", "guid": "x@bw.example",
                                       "url": STORE + "bitwarden/", "authors": [{"name": author}]})
                assert impostor is not None
                self.assertEqual(amo.verdict("bitwarden", [impostor, real]),
                                 "The only listing named exactly Bitwarden is Bitwarden by a publisher whose name I will "
                                 "not read out, with no users the store counts. The other listings: Bitwarden Password "
                                 "Manager by Bitwarden Inc., with 1,000,000 users, which the store recommends. I opened "
                                 "nothing.")
                actor, installed = _actor()
                with _store(impostor, real):
                    asked = actor.accept("download the bitwarden extension")
                self.assertEqual(installed, [])
                if "|" in author:
                    # A step's arguments refuse "|" (registry.validate): nothing is asked, nothing is pending.
                    self.assertEqual(asked, "I cannot do that: argument publisher contains a forbidden character.")
                    self.assertIsNone(actor.runtime.pending)
                    continue
                self.assertEqual(asked, "Say approve submit to install Bitwarden by a publisher whose name I will not "
                                        "read out, with no users the store counts.")
                step = actor.runtime.pending.steps[0]
                self.assertEqual(tier_for(step.capability, step.arguments, browser_capabilities()), 3)
                self.assertEqual(step.arguments["publisher"], author)  # the binding keeps the raw words
        # A name the rules leave (a listing's name keeps its brackets and dashes) is followed by the store's count.
        verified = amo._addon({"name": {"en-US": "Bitwarden (Verified)"}, "slug": "bitwarden", "guid": "x@bw.example",
                               "url": STORE + "bitwarden/", "authors": [{"name": "bw-team"}]})
        assert verified is not None
        self.assertEqual(amo.spoken(verified, users=True), "Bitwarden (Verified) by bw-team, with no users the store "
                                                           "counts")
        self.assertEqual(installcap.install_task(verified, "/tmp/profile", "bitwarden").goal,
                         "install Bitwarden (Verified) by bw-team, with no users the store counts")
        # A count or the answers' rating words in a name withhold it too; real titles with a dash are read.
        for name in ("Bitwarden 1,000,000 installs", "Bitwarden rated 5 out of 5", "Bitwarden 10 000"):
            with self.subTest(name=name):
                forged = amo._addon({**ITEM, "name": {"en-US": name}})
                assert forged is not None
                self.assertEqual(amo.spoken(forged), "a listing whose name I will not read out by Raymond Hill")
        titled = amo._addon({**ITEM, "name": {"en-US": "1Password – Password Manager"}})
        assert titled is not None
        self.assertEqual(amo.spoken(titled, users=True), "1Password – Password Manager by Raymond Hill, with 9,876,543 "
                                                         "users")
        # A listing made by hand (no store count) is said as before.
        self.assertEqual(amo.spoken(copy(), users=True), "uBlock Origin by Copy Cat")


class TierTests(unittest.TestCase):
    def test_the_new_phrases_are_tier_0_or_1_and_install_stays_tier_3(self):
        actor, _installed = _actor()
        held: list[object] = []

        def search(_query: str, limit: int = 8) -> list[Addon]:
            held.append(authgate.current())
            return [listed(), copy()]

        # The official question: the gateway's add-on lookup, its tier from the code's owner table (tier 1, network
        # only), never asked about, and no step pending.
        with mock.patch("voice_os.amo.search", side_effect=search):
            actor.accept("which add-on is the official one for ublock origin")
            asked = actor.accept("download the ublock origin extension")
        grant, kinds = held[0]  # type: ignore[misc]
        self.assertEqual((grant.owner, grant.scope.capability, grant.tier, kinds),
                         ("runtime", "addon_lookup", 1, frozenset({"network"})))
        self.assertTrue(asked.startswith("More than one extension matched"))
        self.assertIsNone(actor.runtime.pending)
        # The pick: the registry's install_extension, tier 3, asked with "approve submit".
        actor.accept("the first one")
        step = actor.runtime.pending.steps[0]
        self.assertEqual(step.capability, "install_extension")
        self.assertEqual(tier_for(step.capability, step.arguments, browser_capabilities()), 3)
        self.assertEqual(INSTALL_EXTENSION.tier, 3)
        self.assertEqual((actor.runtime.pending_mode, actor.runtime.pending_echo), ("echo", "approve submit"))
        # With no choice offered, "the first one" keeps its own meaning.
        fresh = browser_planner(chooser=lambda _query: listed())
        task = fresh("the first one")
        self.assertNotEqual(getattr(task, "steps", [SimpleNamespace(capability="")])[0].capability,
                            "install_extension")


class Firefox(Desk):
    """A fake desktop with the throwaway Firefox window: what is pressed, typed and clicked is recorded, and its title
    follows ``after_return`` when Return is pressed."""

    def __init__(self) -> None:
        super().__init__()
        self.keys: list[str] = []
        self.typed: list[str] = []
        self.clicked: list[str] = []
        self.after_return = ""

    def firefox_windows(self) -> list[int]:
        return [item["id"] for item in self.windows if item["cls"] == "firefox"]

    def retitle(self, wid: int, title: str) -> None:
        self._get(wid)["title"] = title

    def key(self, keys: str) -> None:
        self.keys.append(keys)
        if keys == "Return" and self.after_return and self.active is not None:
            self.retitle(self.active.id, self.after_return)

    def type_text(self, text: str) -> None:
        self.typed.append(text)

    def click_word(self, _wid: int, word) -> None:
        self.clicked.append(word.text)

    def resize(self, *_args) -> None:
        pass

    def move(self, *_args) -> None:
        pass

    def pid(self, _wid: int) -> int:
        return 4242


@contextlib.contextmanager
def install_grant() -> Iterator[None]:
    """Inside the grant of an approved install_extension step, as Runtime._once holds it (tests/test_dormant_paths.py)."""
    gateway = authgate.Gateway(Broker(), registry_tier=lambda name: {"install_extension": 3}.get(name),
                               effects=authgate.EffectLog.memory())
    request = AuthorisationRequest(owner="runtime", capability="install_extension", tier=3, tier_source="registry",
                                   arguments={}, summary="", seconds=15.0, read_only=False, dry_run=False,
                                   effects=INSTALL_EXTENSION.effects)
    decision = gateway.authorise(request)
    grant = decision.grant or gateway.confirm(decision, "approve submit", {}, 3, "install_extension")
    assert isinstance(grant, authgate.Grant), grant
    with gateway.executing(grant):
        yield


class StageCase(unittest.TestCase):
    """The installer on a fake Firefox: its profile in a temporary state folder, a fake process, the clock faked."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.profile = root / "firefox-test"
        self.desk = Firefox()
        self.launched: list[list[str]] = []
        self.first_title = "Extensions – Add-ons for Firefox (en-US)"

        def popen(argv, **_kwargs):
            self.launched.append(list(argv))
            self.wid = self.desk.add("firefox", self.first_title, width=1280, height=820)
            return SimpleNamespace(pid=4242, poll=lambda: None)

        for patcher in (patch_attr("voice_os.extension.PROFILE_ROOT", root),
                        patch_attr("voice_os.extension.DEBUG", root / "debug"),
                        patch_attr("voice_os.extension.time", Clock()),
                        mock.patch("voice_os.extension.subprocess.Popen", side_effect=popen),
                        # The process identity checks read /proc: the fake window belongs to the fake process.
                        mock.patch("voice_os.extension._profile_pid", return_value=4242),
                        mock.patch("voice_os.extension.is_daily_firefox_pid", return_value=False),
                        mock.patch("voice_os.extension._same_process_tree", return_value=True)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.debug = root / "debug"
        self.debug.mkdir()

    def installer(self, words: list | None = None) -> ExtensionInstaller:
        installer = ExtensionInstaller(self.desk, Screens({}), lambda _text: None, profile=str(self.profile))
        if words is not None:
            installer.screen = SimpleNamespace(words=lambda _wid: list(words), shot=lambda _wid: Seen(list(words), b""))
        return installer


def patch_attr(target: str, value: object) -> mock._patch:
    return mock.patch(target, value)


class InstallerStageTests(StageCase):
    def test_open_waits_for_the_title_and_fails_with_action_error(self):
        self.assertEqual(launch_command(str(self.profile))[-1], HOME)
        self.assertEqual(launch_command(str(self.profile))[:4], ["firefox", "--no-remote", "--profile",
                                                                  str(self.profile)])
        installer = self.installer()
        with install_grant():
            installer._open()
        self.assertEqual(self.launched, [launch_command(str(self.profile.resolve()))])
        self.assertEqual(installer.wid, self.wid)
        self.assertEqual(self.desk.keys, [])  # the launch page painted: no address typed
        # A window whose title never names the store: the address is typed once, then it stops and says so.
        self.first_title = "Mozilla Firefox"
        installer = self.installer()
        with install_grant(), self.assertRaises(ActionError) as caught:
            installer._open()
        self.assertEqual(str(caught.exception), "The extensions page did not open. The window said: Mozilla Firefox")
        self.assertEqual((self.desk.keys, self.desk.typed), (["ctrl+l", "Return"], [HOME]))
        self.assertIn("open failed", (self.debug / "install.log").read_text(encoding="utf-8"))

    def test_search_uses_the_box_when_seen_and_the_address_when_not(self):
        box = line(1, ("Search", 500), ("for", 580), ("add-ons", 620), top=20)
        results = "Search results for “uBlock Origin” – Add-ons for Firefox (en-US)"
        for words, keys, typed, clicked in (
                (box, ["ctrl+a", "Return"], ["uBlock Origin"], ["search"]),
                ([], ["ctrl+l", "Return"], [SEARCH + "uBlock+Origin"], [])):
            with self.subTest(box=bool(words)):
                self.desk = Firefox()
                wid = self.desk.add("firefox", "Extensions – Add-ons for Firefox (en-US)", width=1280, height=820)
                self.desk.after_return = results
                installer = self.installer(words)
                installer.wid = wid
                with install_grant():
                    installer._search(listed())
                self.assertEqual((self.desk.keys, self.desk.typed), (keys, typed))
                self.assertEqual([text[:6].lower() for text in self.desk.clicked], clicked)
        # A search whose results never show: it stops and says so.
        self.desk = Firefox()
        wid = self.desk.add("firefox", "Extensions – Add-ons for Firefox (en-US)", width=1280, height=820)
        installer = self.installer(box)
        installer.wid = wid
        with install_grant(), self.assertRaises(ActionError) as caught:
            installer._search(listed())
        self.assertEqual(str(caught.exception), "The search for uBlock Origin did not show up.")

    def test_a_stage_failure_hands_over_with_the_add_to_firefox_sentence(self):
        self.assertEqual(extension.HAND_OVER, HAND_OVER)
        # The search did not show: handed over, and the throwaway window is left open for the person.
        installer = self.installer([])
        with install_grant(), mock.patch.object(ExtensionInstaller, "_stop_ours") as stop, \
                self.assertRaises(ActionError) as caught:
            installer.install_addon(listed())
        self.assertEqual(str(caught.exception), f"The search for uBlock Origin did not show up. {HAND_OVER}")
        stop.assert_not_called()
        # The extensions page did not open: handed over too.
        self.first_title = "Mozilla Firefox"
        installer = self.installer([])
        with install_grant(), mock.patch.object(ExtensionInstaller, "_stop_ours") as stop, \
                self.assertRaises(ActionError) as caught:
            installer.install_addon(listed())
        self.assertEqual(str(caught.exception),
                         f"The extensions page did not open. The window said: Mozilla Firefox {HAND_OVER}")
        stop.assert_not_called()
        # A page that left the store is never handed over ("press Add to Firefox" there could install anything), and
        # the window is closed as before.
        left = ActionError("The page for uBlock Origin is not on addons.mozilla.org any more, so I did not press Add to "
                           "Firefox.")
        self.first_title = "Extensions – Add-ons for Firefox (en-US)"
        installer = self.installer([])
        with install_grant(), mock.patch.object(ExtensionInstaller, "_stop_ours") as stop, \
                mock.patch.object(ExtensionInstaller, "_search"), \
                mock.patch.object(ExtensionInstaller, "_download", side_effect=left), \
                self.assertRaises(ActionError) as caught:
            installer.install_addon(listed())
        self.assertEqual(str(caught.exception), str(left))
        stop.assert_called_once()

    def test_the_install_step_says_the_hand_over(self):
        from voice_os.installcap import run_install

        addon = listed()
        arguments = {"query": "ublock origin", "name": addon.name, "slug": addon.slug, "guid": addon.guid,
                     "publisher": addon.publisher, "profile": str(self.profile)}
        ctx = SimpleNamespace(addon_stash={"addon": addon}, installer=None, desktop=self.desk, screen=Screens({}),
                              speaker=lambda _text: None, cancel=None)
        with install_grant():
            said = run_install(arguments, ctx)
        self.assertEqual(said, f"The search for uBlock Origin did not show up. {HAND_OVER}")


if __name__ == "__main__":
    unittest.main()
