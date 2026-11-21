"""GATE-2 step 4 (E2–E6; Ahmad, 2026-11-18, conditionally approved): the actor's model requests through the gateway,
each authorised by the person's configured consent, scoped to its route and its content, and never asked.

- Each sender (the free question, compose, "write … here", the plan request, the autopilot's rounds) asks its pair of
  authz.CONSENT_PAIRS; the request is sent only inside ``Gateway.executing`` with the grant, which carries the route and
  the content kinds, and only to a model bound to that route; every event of it shares one correlation id.
- Every mode: read-only and a dry run send what the configuration allows, as before; nothing new is asked. In
  read-only mode compose and "write … here", whose typing it refuses, send nothing (fix round 1, the consent review's
  I-1; test_consent_fixes).
- No valid consent fails closed and says why (BC-11): content a switch does not let go; a route that changed since the
  decision (ROUTE_CHANGED); an effect log that cannot keep the record; a task Stop ended. "providers local" runs on the
  local model, with nothing sent.
- ``authz.Consent`` is made only by voice_os.consent (the one policy function).

Fakes only: no network; the models are stand-ins, the configuration is patched.
"""

from __future__ import annotations

import ast
import unittest
from unittest import mock

from tests.test_authgate import SRC, _folder
from tests.test_browse import BrowserDesk
from tests.test_controls import _actor
from voice_os import authgate, authz, consent
from voice_os.assistant import Answer
from voice_os.llm import ROUTE_CHANGED
from voice_os.report import AgentSettings


class Model:
    """A stand-in model: ``cloud`` when it would send off this computer; what it was asked, and with which grant."""

    def __init__(self, label: str = "fake-model at Fake Cloud", cloud: bool = True, text: str = "An answer.") -> None:
        self.label, self.cloud, self.text = label, cloud, text
        self.asked: list[tuple[str, object]] = []

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
        self.asked.append((prompt, authgate.current()))
        return Answer(text=self.text, model=self.label)


def _logged_actor(case: unittest.TestCase, **mode: object):
    actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(case) / authgate.EFFECTS_FILE), **mode)
    return actor


def _sends(actor, action: str) -> list[list[str]]:
    found: dict[str, list[str]] = {}
    for event in actor.gateway.effects.events:
        if event["owner"] == "actor" and event["capability"] == action:
            found.setdefault(str(event["correlation_id"]), []).append(str(event["event"]))
    return list(found.values())


def _settings(**switches: bool) -> mock._patch:  # type: ignore[type-arg]
    return mock.patch("voice_os.report.load_settings", return_value=AgentSettings(**switches))


class SendTests(unittest.TestCase):
    def test_a_free_question_is_sent_under_its_consent_s_grant_bound_to_its_route(self):
        for mode in ({}, {"read_only": True}, {"dry_run": True}):
            with self.subTest(mode=mode):
                actor = _logged_actor(self, **mode)
                model = Model()
                actor.runtime.local_model = model
                with _settings():
                    said = actor._answer("what is the population of lyon")
                self.assertEqual(said, "An answer.")
                (_prompt, held), = model.asked
                grant, kinds = held  # type: ignore[misc]
                self.assertEqual((grant.owner, grant.scope.capability, grant.via, grant.route, grant.sends),
                                 ("actor", "answer_question", "consent", "fake-model at Fake Cloud",
                                  frozenset({"words"})))
                self.assertEqual(kinds, frozenset({"cloud_send"}))
                self.assertEqual(_sends(actor, "answer_question"),
                                 [["requested", "authorized", "attempted", "completed"]])
                self.assertIsNone(actor.gateway.waiting())  # nothing was asked

    def test_each_sender_asks_its_own_pair(self):
        actor = _logged_actor(self)
        model = Model(text="A short text about it.")
        actor.runtime.local_model = actor.runtime.agent_model = model
        with _settings():
            actor._answer("why is the sky blue")
            actor._compose("kalman filters")  # its typing goes on through the writer's pair (A7+)
            consent.gated(actor, model, "plan_request", (consent.WORDS, consent.TITLE)).ask("plan", system="")
            consent.gated(actor, model, "write_text").ask("write it", system="")
            consent.gated(actor, model, "autopilot_round", None).for_purpose("plan").ask("round", system="")
        for action in ("answer_question", "compose_text", "plan_request", "write_text", "autopilot_round"):
            with self.subTest(action=action):
                self.assertEqual(_sends(actor, action)[0], ["requested", "authorized", "attempted", "completed"])
        # The autopilot the actor builds asks through the gateway: its model is the gated one, purpose and all.
        built = _actor(BrowserDesk(["GitHub"]), agent_model=Model())
        self.assertIsInstance(built.autopilot.model, consent.Gated)
        self.assertEqual(built.autopilot.model.for_purpose("check").purpose, "check")

    def test_providers_local_runs_on_the_local_model_with_nothing_sent(self):
        actor = _logged_actor(self)
        local = Model(label="local", cloud=False)
        actor.runtime.local_model = local
        with _settings():
            self.assertEqual(actor._answer("what time is it in tokyo"), "An answer.")
        grant = local.asked[0][1][0]  # type: ignore[index]
        self.assertEqual(grant.route, "local")


class RefusalTests(unittest.TestCase):
    def test_content_a_switch_does_not_let_go_is_not_sent_and_says_why(self):
        actor = _logged_actor(self)
        model = Model()
        # Fix round 1 (H-1): what a request declares is what its prompt carries; a kept screen text that could not be
        # taken out is declared, and refused.
        screen = "Text read on the front window: account 1234 5678 at the bank"
        consent.disclose(actor, screen, {consent.SCREEN})
        # Fix round 2: a part claiming no kinds that holds the kept screen text declares it (the second check).
        with _settings(cloud_screen_text=False):
            answer = consent.gated(actor, model, "autopilot_round", None).ask(consent.Prompt([consent.own(screen)]),
                                                                            system="")
        self.assertEqual(answer.problem, "config/agent.txt does not let screen text go to cloud models, so I sent "
                                         "nothing.")
        self.assertEqual(model.asked, [])
        self.assertEqual([event["reason"] for event in actor.gateway.effects.events if event["event"] == "denied"],
                         ["no_consent"])

    def test_a_route_that_changed_since_the_decision_sends_nothing(self):
        actor = _logged_actor(self)
        model = Model()
        actor.runtime.local_model = model
        with _settings(), mock.patch("voice_os.llm.bound_model", return_value=(None, ROUTE_CHANGED)):
            said = actor._answer("what is the capital of peru")
        self.assertIn(ROUTE_CHANGED, said)
        self.assertEqual(model.asked, [])
        self.assertEqual(actor.gateway.effects.events[-1]["reason"], "changed")

    def test_an_unwritable_record_sends_nothing(self):
        actor = _logged_actor(self)
        model = Model()
        actor.runtime.local_model = model

        def broken(_fd: int) -> None:
            raise OSError("disk full")

        actor.gateway.effects._sync = broken
        with _settings():
            said = actor._answer("how far is the moon")
            again = actor._answer("how far is the moon")
        self.assertIn(authgate.UNRECORDED, said)
        self.assertIn(authgate.UNRECORDED, again)
        self.assertEqual(model.asked, [])

    def test_a_stopped_plan_s_next_round_is_refused_and_a_new_request_is_decided_afresh(self):
        actor = _logged_actor(self)
        model = Model()
        pilot = consent.gated(actor, model, "autopilot_round", None)
        with mock.patch.object(consent, "_task", return_value="plan7"), _settings():
            self.assertEqual(pilot.ask("round 1", system="").text, "An answer.")
            actor.gateway.stop("stopped")
            refused = pilot.ask("round 2", system="")
        self.assertEqual(refused.problem, consent.STOPPED)
        self.assertEqual(len(model.asked), 1)
        with mock.patch.object(consent, "_task", return_value="plan8"), _settings():
            self.assertEqual(pilot.ask("a new goal", system="").text, "An answer.")

    def test_a_consent_is_made_only_by_the_policy(self):
        made = []
        for path in sorted(SRC.rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "Consent":
                    made.append(path.stem)
        self.assertEqual(set(made), {"consent"})
        self.assertEqual(authz.CONSENT_PAIRS, frozenset(pair for pair in authz.OWNER_TIERS
                                                        if pair[1] in {"answer_question", "compose_text", "write_text",
                                                                       "plan_request", "autopilot_round"}))

    def test_a_forged_or_mismatched_consent_is_refused(self):
        actor = _logged_actor(self)
        forged = authz.Consent("", "fake-model at Fake Cloud", frozenset({"words"}))
        for arguments, given in (({"route": "another at Elsewhere", "sends": "words"}, forged),
                                 ({"route": "fake-model at Fake Cloud", "sends": "words,screen_text"}, forged),
                                 ({"route": "fake-model at Fake Cloud", "sends": "words"}, None)):
            with self.subTest(arguments=arguments):
                decision = actor.gateway.authorise(authz.AuthorisationRequest(
                    owner="actor", capability="answer_question", tier=2, tier_source="code", arguments=arguments,
                    summary="q", seconds=15.0, read_only=False, dry_run=False, consent=given))
                self.assertEqual((decision.grant, decision.reason), (None, "no_consent"))


if __name__ == "__main__":
    unittest.main()
