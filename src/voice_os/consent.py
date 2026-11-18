"""A model request's authorisation: the person's configured consent, scoped and checked by the gateway (GATE-2 step 4).

Ahmad, 2026-11-18, on E2–E6 (conditionally approved): "Route all of them through the gateway and preserve the
configured chain, but require an existing, valid, scoped authorisation for the transmission"; "Recording a transmission
in the audit log is not a substitute for authorizing it." What authorises them is the person's own configuration in
config/agent.txt (voice_os.report): the providers line (with "providers local" nothing leaves), the purpose's route
line, which may only narrow it, the provider's key, and the switches for anything beyond the person's own words
(cloud_page_text, cloud_screen_text, cloud_command_output, cloud_choice_text, cloud_files); window titles are always
shared. Free questions keep the configured chain (Ahmad, 2026-11-11).

``decide`` is the one policy function (Ahmad's open I-2 decision, whether to ask every time, may replace it): from that
configuration, at decision time, the consent for one request: its purpose, the concrete route it may reach
(voice_os.llm.route_label: "local" when nothing leaves this computer, else every cloud model it may reach), the kinds of
content it sends, and, when one of them may not leave, why not. ``authz.Consent`` is made only here (a static test pins
it), so no other code can claim one.

``Gated`` wraps the model a sender asks: the free question, compose, "write … here", the plan request and the
autopilot's rounds (owner "actor", the pairs of authz.CONSENT_PAIRS, tier 2 from the code). Each ``ask`` is a gateway
decision on the consent (recorded in C2; never asked, in every mode, since the configuration decides and Ahmad's
2026-11-14 read-only rule concerns persistent changes), sent only inside ``Gateway.executing`` with its grant, and only to
a model bound to the grant's route (voice_os.llm.bound_model): a route that changed since the decision sends nothing
(ROUTE_CHANGED, as I-1's D5). A task Stop ended (the autopilot's plan) has its later requests refused. With no consent
the request fails closed and says why (BC-11); with nothing configured to leave, it runs on the local model, as before.
The reply is the model's answer, or one whose ``problem`` says why nothing was sent, which each sender already says.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from voice_os.authz import AuthorisationRequest, Consent, Decision, owner_tier

WORDS, TITLE, SCREEN, OUTPUT, RESULTS, PAGE, FILES = ("words", "title", "screen_text", "command_output", "results",
                                                     "page_text", "files")
# The switches of config/agent.txt that let each kind of content go to a cloud model (any one of them; the results'
# titles as voice_os.contextstore.planner_notes gives them); the person's words and window titles need none.
SWITCHES: dict[str, tuple[str, ...]] = {SCREEN: ("cloud_screen_text",), OUTPUT: ("cloud_command_output",),
                                        RESULTS: ("cloud_choice_text", "cloud_page_text"), PAGE: ("cloud_page_text",),
                                        FILES: ("cloud_files",)}
SPOKEN = {SCREEN: "screen text", OUTPUT: "command output", RESULTS: "search results", PAGE: "page text",
          FILES: "project files"}
FREE = frozenset({WORDS, TITLE})
# BC-11: why a request sent nothing, as each sender's reply goes on after its colon ("The model could not answer: …").
REFUSED = "config/agent.txt does not let {what} go to cloud models, so I sent nothing."
STOPPED = "it was stopped, so I sent nothing."


def decide(model: Any, purpose: str, kinds: Iterable[str], settings: Any = None) -> Consent:
    """The consent for one request of ``purpose`` that sends ``kinds`` to ``model`` (the policy; see the module)."""
    from voice_os.llm import LOCAL_ROUTE, route_label
    from voice_os.report import load_settings

    sent = frozenset(kinds)
    route = route_label(model, purpose)
    if route == LOCAL_ROUTE:
        return Consent(purpose, LOCAL_ROUTE, sent)
    settings = settings if settings is not None else load_settings()
    barred = sorted(kind for kind in sent - FREE
                    if not any(getattr(settings, switch, False) for switch in SWITCHES.get(kind, ())))
    return Consent(purpose, route, sent, refused=barred[0] if barred else "")


def gated(actor: Any, model: Any, action: str, kinds: Iterable[str] | None = (WORDS,)) -> Any:
    """``model`` with each request decided by ``actor``'s gateway on the consent (None stays None). ``kinds``: what its
    requests send; None for the autopilot's, whose observation says (``observe``)."""
    return None if model is None else Gated(actor, model, action, "", None if kinds is None else frozenset(kinds))


class Gated:
    """A sender's model whose every request is a gateway decision on the person's consent (the module says how)."""

    takes_purpose = True  # voice_os.llm.for_purpose hands a purpose to it, as to a chain

    def __init__(self, actor: Any, inner: Any, action: str, purpose: str, kinds: frozenset[str] | None) -> None:
        self.actor, self.inner, self.action, self.purpose, self.kinds = actor, inner, action, purpose, kinds

    def for_purpose(self, purpose: str) -> Gated:
        return Gated(self.actor, self.inner, self.action, purpose, self.kinds)

    def _model(self) -> Any:
        from voice_os.llm import for_purpose

        return for_purpose(self.inner, self.purpose) if self.purpose else self.inner

    def ready(self) -> str:
        return str(self._model().ready() or "")

    def __getattr__(self, name: str) -> Any:
        # What a sender reads of its model besides ready and ask (its label, whether it is cloud): the model's own.
        if name.startswith("__"):
            raise AttributeError(name)
        return getattr(self._model(), name)

    def ask(self, prompt: str, system: str = "", **options: Any) -> Any:
        from voice_os.assistant import Answer
        from voice_os.authgate import Refused
        from voice_os.llm import ROUTE_CHANGED, bound_model

        actor = self.actor
        kinds = self.kinds if self.kinds is not None else FREE | frozenset(getattr(actor, "observed", ()))
        consent = decide(self.inner, self.purpose, kinds)
        decision: Decision = actor.gateway.authorise(AuthorisationRequest(
            owner="actor", capability=self.action, tier=owner_tier("actor", self.action), tier_source="code",
            arguments={"route": consent.route, "sends": ",".join(sorted(kinds)), "purpose": self.purpose},
            summary=self.action, seconds=15.0, read_only=actor.runtime.read_only, dry_run=actor.dry_run,
            consent=consent, task_id=_task(actor) if self.kinds is None else ""))
        if decision.grant is None:
            return Answer(problem=refusal(decision, consent))
        bound, problem = bound_model(self.inner, {"route": consent.route}, self.purpose)
        if bound is None:
            actor.gateway.release(decision.grant, "changed")
            return Answer(problem=problem or ROUTE_CHANGED)
        cancel = actor.cancel
        try:
            with actor.gateway.executing(decision.grant, stopped=lambda: bool(cancel.cancelled)):
                return bound.ask(prompt, system=system, **options)
        except Refused as error:
            if error.part_way:
                raise
            return Answer(problem=_refused_words(error))


def refusal(decision: Decision, consent: Consent) -> str:
    """Why a request the gateway refused sent nothing: the switch that does not let its content go (BC-11), C2's
    sentence when no record can be kept, Stop's when its task was stopped, else UNLISTED."""
    from voice_os.authgate import UNRECORDED
    from voice_os.policy import UNLISTED

    if decision.reason == "no_consent" and consent.refused:
        return REFUSED.format(what=SPOKEN.get(consent.refused, consent.refused.replace("_", " ")))
    if decision.reason == "unrecorded":
        return UNRECORDED
    return STOPPED if decision.reason == "stopped" else UNLISTED


def _refused_words(error: Exception) -> str:
    from voice_os.authgate import UNRECORDED, Stopped, Unrecorded

    if isinstance(error, Unrecorded):
        return UNRECORDED
    return STOPPED if isinstance(error, Stopped) else "That approval is no longer valid. Nothing ran."


def _task(actor: Any) -> str:
    """The autopilot's plan the round belongs to (Session.task_id), so Stop ends its later requests."""
    last = getattr(getattr(actor, "autopilot", None), "last", None)
    return str(getattr(last, "task_id", "") or "")


def observe(actor: Any) -> str:
    """What the autopilot may see now (Actor._observe): window titles always; the rest as config/agent.txt allows
    (contextstore.planner_notes, the command output and the screen text switches). The kinds of content it holds are
    kept on the actor (``observed``), so the round's requests name them to the gateway."""
    from voice_os.awareness import open_windows
    from voice_os.contextstore import planner_notes
    from voice_os.report import is_cloud, load_settings

    settings = load_settings()
    cloud = is_cloud(actor.runtime.agent_model)
    kinds: set[str] = set()
    lines: list[str] = []
    front = actor._screen_note()
    lines.append(f"Front window: {front or 'unknown'}")
    try:
        listed = open_windows(actor.desktop)
    except Exception:
        listed = []
    if listed:
        lines.append("Open windows: " + ", ".join(listed[:12]))
    notes = actor.runtime.notes
    noted = planner_notes(notes, actor.memory, cloud=cloud, settings=settings)
    lines += noted
    if noted and isinstance(notes.get("results"), list) and notes.get("results") and (
            not cloud or settings.cloud_choice_text or settings.cloud_page_text):
        kinds.add(RESULTS)
    if noted and isinstance(notes.get("summary"), str) and notes.get("summary") and (
            not cloud or settings.cloud_page_text):
        kinds.add(PAGE)
    command = notes.get("command")
    if command is not None and hasattr(command, "observed") and (not cloud or settings.cloud_command_output):
        lines.append(f"Last command, {command.command}, exit code {command.exit_code}:\n{command.observed()}")
        kinds.add(OUTPUT)
    if (not cloud or settings.cloud_screen_text) and actor.runtime.screen is not None:
        text = _screen_text(actor)
        if text:
            lines.append(text)
            kinds.add(SCREEN)
    actor.observed = frozenset(kinds)
    return "\n".join(line for line in lines if line)


def _screen_text(actor: Any) -> str:
    from voice_os.awareness import window_text
    from voice_os.dictation import window_in_use

    try:
        target = window_in_use(actor.desktop)
        if target is None:
            return ""
        text = window_text(actor.runtime.screen, target.wid)
    except Exception:
        return ""
    return f"Text read on the front window: {text[:2500]}" if text else ""
