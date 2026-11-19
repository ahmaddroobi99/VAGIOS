"""GATE-2 step 6, E1 (BC-8, approved by Ahmad on 2026-11-18): the add-on store lookup while planning is a gateway
decision before any network request.

- Read-only mode refuses before any network access, with the install step's own words for the add-on asked for.
- A dry run previews and makes no network request: "I would look up … in the add-on store, then ask before installing
  it."
- Ordinary mode looks it up inside the decision's grant (``("runtime", "addon_lookup")``, tier 1, network), with the
  replies unchanged; an ``attempted`` that cannot be written looks nothing up.

Fakes only: ``amo.search`` and ``urlopen`` are patched; nothing leaves the machine.
"""

from __future__ import annotations

import unittest
from unittest import mock

from tests.test_addon_prompt import listed
from tests.test_authgate import _folder
from tests.test_m1 import Desk
from voice_os import authgate
from voice_os.cancel import CancelToken
from voice_os.installcap import browser_capabilities, browser_planner
from voice_os.ptt import Actor

ASKED = "download the ublock origin add-on"


def _actor(case: unittest.TestCase, **mode: bool):
    planner = browser_planner()
    actor = Actor(Desk(), CancelToken(), capabilities=browser_capabilities(), planner=planner,
                  effects=authgate.EffectLog(_folder(case) / authgate.EFFECTS_FILE), **mode)
    actor.runtime.addon_stash = planner.stash
    return actor


def _lookups(actor) -> list[tuple[str, str]]:
    return [(str(event["event"]), str(event["reason"])) for event in actor.gateway.effects.events
            if event["capability"] == "addon_lookup"]


class LookupTests(unittest.TestCase):
    def test_restricted_modes_send_nothing_and_say_why(self):
        for mode, words, reason in (({"read_only": True}, "Read only mode will not install ublock origin.", "read_only"),
                                    ({"dry_run": True}, "I would look up ublock origin in the add-on store, then ask "
                                                        "before installing it.", "dry_run")):
            with self.subTest(mode=mode):
                actor = _actor(self, **mode)
                with mock.patch("voice_os.amo.search") as search, \
                        mock.patch("urllib.request.urlopen") as urlopen:
                    said = actor.accept(ASKED)
                self.assertEqual(said, words)
                search.assert_not_called()
                urlopen.assert_not_called()
                self.assertEqual(_lookups(actor), [("requested", "ok"), ("denied", reason)])

    def test_ordinary_mode_looks_it_up_inside_its_grant_with_the_reply_unchanged(self):
        actor = _actor(self)
        held: list[object] = []

        def search(query: str, limit: int = 8):
            held.append(authgate.current())
            return [listed()]

        with mock.patch("voice_os.amo.search", side_effect=search):
            said = actor.accept(ASKED)
        self.assertIn("uBlock Origin", said)
        self.assertIn("approve submit", said)
        grant, kinds = held[0]  # type: ignore[misc]
        self.assertEqual((grant.owner, grant.scope.capability, grant.tier, kinds),
                         ("runtime", "addon_lookup", 1, frozenset({"network"})))
        self.assertEqual(_lookups(actor), [("requested", "ok"), ("authorized", "ok"), ("attempted", "ok"),
                                           ("completed", "ok")])

    def test_an_attempted_that_cannot_be_written_looks_nothing_up(self):
        actor = _actor(self)

        def broken(_fd: int) -> None:
            raise OSError("disk full")

        actor.gateway.effects._sync = broken
        with mock.patch("voice_os.amo.search") as search:
            said = actor.accept(ASKED)
        self.assertEqual(said, authgate.UNRECORDED)
        search.assert_not_called()


if __name__ == "__main__":
    unittest.main()
