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
content it sends, and, when one of them may not leave, why not. The gateway computes each request's consent with it,
given where the gateway is made (``Gateway.consent``), and accepts only a consent it made so, by identity and once
(the consent review's M-1): one made, copied or renamed anywhere else is refused, in every mode. A static test keeps
``authz.Consent`` out of every other module. A model asked directly, not through ``Gated``, is not decided at all
until GATE-3's guard (``require("cloud_send")`` at the send); a pin lists the senders.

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

import re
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
CHOICES = "choices"
SWITCHES[CHOICES] = ("cloud_choice_text",)
SPOKEN[CHOICES] = "lists of your files, folders and choices"
ALL_KINDS = frozenset({SCREEN, OUTPUT, RESULTS, PAGE, FILES, CHOICES})
# What a step's spoken reply may reveal beyond the person's words and window titles, by its capability (GATE-2 fix
# round 1, H-1): the autopilot puts earlier replies into its next requests, so each reply goes with its kinds. A
# capability this table does not name counts as revealing every kind (fail closed); a pin keeps every registered and
# pack capability named.
_CONFIRMS = """app_status cancel_agent_job cancel_agent_pipeline clear_task_context click_control click_hint
click_pointer close_window correct_remembered_place correct_wrong_memory discard_change focus_application
force_stop_app forget_context forget_last forget_project_context hide_details hide_hints install_extension
install_option key_action launch_application list_windows media_control media_seek media_status menu_key
move_pointer nudge_pointer open_again open_coding_agent open_console open_editor_settings open_extension_page
open_installed_app open_library open_own_repositories open_own_repository open_project open_readme open_repository
open_section open_site open_web_place page_control press_keys restart_app scroll_pointer search_docs search_github
search_maps search_research search_site search_web search_web_site send_message set_editor_setting set_os_setting
set_volume show_details show_hints start_agent_job start_agent_pipeline stop_app submit_form switch_tab
system_status theme_status undo_change undo_editor_setting undo_os_setting use_option volume_status
window_control""".split()
REPLY_KINDS: dict[str, frozenset[str]] = {name: frozenset() for name in _CONFIRMS}
for _kind, _names in ((SCREEN, """copy_selection describe_screen inspect_active_window list_controls locate_control
read_explorer read_options read_status_bar read_window_tabs screen_report where_am_i"""),
                      (PAGE, "find_on_page read_page read_selection summarize_page"),
                      (OUTPUT, "cli_answer run_command run_tests test_results"),
                      (RESULTS, "choose_option find_repository list_first_results list_results open_best open_option "
                                "pick_result search_here"),
                      (CHOICES, """agent_board create_file create_folder describe_editor_extension
editor_extension_commands editor_extension_settings file_changes find_folder find_home_file latest_file list_desktop
list_editor_extensions list_files list_here list_key_actions list_os_settings list_subfolders main_file move_back
move_download move_files open_desktop_folder open_file open_file_here open_folder open_folder_for open_here
organize_files read_editor_setting read_os_setting recall_activity recall_context recent_downloads rename_files
save_report save_summary_file undo_files"""),
                      (FILES, """agent_answer apply_change compare_agent_answers explain_architecture explain_file
explain_project explain_with_claude find_in_files pipeline_answer plan_change project_changes project_summary
project_tech propose_change propose_fix propose_tests read_document read_report search_approved_files show_change
summarize_it""")):
    for _name in _names.split():
        REPLY_KINDS[_name] = REPLY_KINDS.get(_name, frozenset()) | {_kind}
REPLY_KINDS["explain_failures"] = frozenset({OUTPUT, FILES})
# What stands in a request for a reply whose content the switches keep on this computer (never spoken).
PRIVATE = "[checked on this computer; the details stay private]"
WINDOW = 4
# BC-11: why a request sent nothing, as each sender's reply goes on after its colon ("The model could not answer: …").
REFUSED = "config/agent.txt does not let {what} go to cloud models, so I sent nothing."
STOPPED = "it was stopped, so I sent nothing."
# Said for a send Stop ended while it went (H-2): what Stop says everywhere.
HALTED = "Stopped."
# Said when nothing may leave this computer and no model on it is ready (I-5; the free question's own words).
NOTHING_READY = "no local model is set up."


# Said when read-only mode refuses a send whose answer would only be typed (authz.TYPED_SENDS, I-1): the typing's own
# refusal (voice_os.phrases.READ_ONLY), said bare, as it was when the typing refused it.
TYPING_REFUSED = "Read only mode will not type."


def unanswered(problem: str) -> str:
    """The free question's reply when no answer came: Stop's word after a Stop, else the model's problem."""
    return HALTED if problem == HALTED else f"The model could not answer: {problem or 'it gave no answer'}"


def wrote_nothing(problem: str) -> str:
    """Compose's and "write here"'s reply when nothing was written: Stop's word after a Stop, else the problem."""
    return problem if problem in {HALTED, TYPING_REFUSED} else f"The model wrote nothing: {problem or 'empty answer'}"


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


def reply_kinds(capabilities: Iterable[str]) -> frozenset[str]:
    """What the replies of steps of these capabilities may reveal (REPLY_KINDS; every kind for one it does not name)."""
    found: frozenset[str] = frozenset()
    for name in capabilities:
        found |= REPLY_KINDS.get(name, ALL_KINDS)
    return found


def disclose(actor: Any, text: str, kinds: Iterable[str]) -> None:
    """Keep ``text`` (a round's reply, a line of the observation) with what it reveals, so a request that carries it
    later declares its kinds, or leaves it out (``_screened``)."""
    if not text or not str(text).strip():
        return
    held = getattr(actor, "disclosed", None)
    if not isinstance(held, list):
        held = []
        actor.disclosed = held
    held.append((str(text), frozenset(kinds)))
    del held[:-64]


def run_round(actor: Any, goal: str, phrases: list[str], tiers: list[int], task_id: str) -> tuple[str, str]:
    """One round of autopilot steps through the orchestrator (Actor._autopilot_round): its spoken summary, kept with
    what its steps' replies reveal (the round's audit records name their capabilities), and the task's final state."""
    before = actor.runtime.audit.mark()
    said = actor._orchestrated(lambda: actor.orchestrator.start(
        goal, phrases, tiers, source="autopilot", task_id=task_id, specs=actor.autopilot.specs(task_id)), phrases)
    ran = [str(record.get("capability", "")) for record in actor.runtime.audit.since(before)]
    disclose(actor, said, reply_kinds(name for name in ran if name))
    stored = actor.tasks.get(task_id)
    if stored is None:
        return said, "cancelled" if actor.cancel.cancelled else "failed"
    return said, stored.status


def _allowed(kind: str, settings: Any) -> bool:
    return kind in FREE or any(getattr(settings, switch, False) is True for switch in SWITCHES.get(kind, ()))


def _screened(actor: Any, prompt: str, cloud: bool, settings: Any) -> tuple[str, frozenset[str]]:
    """``prompt`` with every kept text it carries that the switches keep here replaced by PRIVATE (on a cloud route),
    and the kinds of what it still carries: FREE, and each kept text found in it (by any WINDOW words in a row). A
    text that could not be taken out whole is declared, so the gateway refuses it (BC-11)."""
    declared = set(FREE)
    held = getattr(actor, "disclosed", None)
    for text, kinds in sorted(held if isinstance(held, list) else [], key=lambda item: -len(item[0])):
        if not kinds:
            continue
        if cloud and not all(_allowed(kind, settings) for kind in kinds):
            prompt = _taken_out(prompt, text)
        if _carries(prompt, text):
            declared |= kinds
    return prompt, frozenset(declared)


def _grams(text: str) -> set[tuple[str, ...]]:
    words = text.split()
    return {tuple(words[i:i + WINDOW]) for i in range(max(0, len(words) - WINDOW + 1))}


def _carries(prompt: str, text: str) -> bool:
    words = prompt.split()
    if len(text.split()) < WINDOW:
        return text.strip() in prompt
    grams = _grams(text)
    return any(tuple(words[i:i + WINDOW]) in grams for i in range(max(0, len(words) - WINDOW + 1)))


def _taken_out(prompt: str, text: str) -> str:
    """``prompt`` with each run of ``text``'s words (WINDOW or more in a row, and a cut word at either end) replaced
    by PRIVATE."""
    if len(text.split()) < WINDOW:
        return prompt.replace(text.strip(), PRIVATE) if text.strip() else prompt
    grams, pieces = _grams(text), set(text.split())
    tokens = list(re.finditer(r"\S+", prompt))
    values = [token.group() for token in tokens]
    covered = [False] * len(tokens)
    for i in range(max(0, len(tokens) - WINDOW + 1)):
        if tuple(values[i:i + WINDOW]) in grams:
            covered[i:i + WINDOW] = [True] * WINDOW
    for i in range(len(tokens)):
        # A word cut at the edge of a data block ("[cut] ient record ...") goes with the run it touches.
        if not covered[i] and ((i + 1 < len(tokens) and covered[i + 1] and any(word.endswith(values[i])
                               for word in pieces)) or (i > 0 and covered[i - 1] and any(
                               word.startswith(values[i]) for word in pieces))):
            covered[i] = True
    spans: list[tuple[int, int]] = []
    for i in range(len(tokens)):
        if covered[i]:
            if spans and spans[-1][1] == i - 1:
                spans[-1] = (spans[-1][0], i)
            else:
                spans.append((i, i))
    for first, last in reversed(spans):
        prompt = prompt[:tokens[first].start()] + PRIVATE + prompt[tokens[last].end():]
    return prompt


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
        """What the request would meet now: the members config/agent.txt lets it reach (H-3); with none, the free
        question's own words for no model (I-5)."""
        from voice_os.llm import reachable

        model = reachable(self.inner, self.purpose)
        return NOTHING_READY if model is None else str(model.ready() or "")

    def __getattr__(self, name: str) -> Any:
        # What a sender reads of its model besides ready and ask (its label, whether it is cloud): the model's own.
        if name.startswith("__"):
            raise AttributeError(name)
        return getattr(self._model(), name)

    def ask(self, prompt: str, system: str = "", **options: Any) -> Any:
        from voice_os.assistant import Answer
        from voice_os.authgate import Refused
        from voice_os.llm import LOCAL_ROUTE, ROUTE_CHANGED, bound_model

        actor = self.actor
        kinds = self.kinds
        if kinds is None:
            # The autopilot's: what the prompt really carries (H-1), with what the switches keep here taken out.
            from voice_os.llm import LOCAL_ROUTE, route_label
            from voice_os.report import load_settings

            cloud = route_label(self.inner, self.purpose) != LOCAL_ROUTE
            prompt, kinds = _screened(actor, prompt, cloud, load_settings())
        # The gateway computes the consent with the policy it was given, and accepts only that one (M-1).
        consent = actor.gateway.consent(self.inner, self.purpose, kinds)
        decision: Decision = actor.gateway.authorise(AuthorisationRequest(
            owner="actor", capability=self.action, tier=owner_tier("actor", self.action), tier_source="code",
            arguments={"route": consent.route if consent is not None else "", "sends": ",".join(sorted(kinds)),
                       "purpose": self.purpose},
            summary=self.action, seconds=15.0, read_only=actor.runtime.read_only, dry_run=actor.dry_run,
            consent=consent, task_id=_task(actor) if self.kinds is None else ""))
        if decision.grant is None:
            return Answer(problem=refusal(decision, consent))
        bound, problem = bound_model(self.inner, {"route": consent.route}, self.purpose)
        if bound is None:
            # Nothing ready on this computer when nothing may leave it: the reply and the record say so (I-5).
            nothing = not problem and consent.route == LOCAL_ROUTE
            actor.gateway.release(decision.grant, "released" if nothing else "changed")
            return Answer(problem=NOTHING_READY if nothing else problem or ROUTE_CHANGED)
        cancel = actor.cancel
        from voice_os.cancel import Cancelled, CancelToken
        from voice_os.llm import ModelChain

        # Stop ends the send (H-2): the chain looks at the actor's token before every provider, every model of a
        # provider and every retry, so nothing is asked after Stop; an answer that comes after it is not used.
        chain = bound.within(0.0, cancel if isinstance(cancel, CancelToken) else None) if isinstance(
            bound, ModelChain) else bound  # one model has no next one to ask; its answer is checked after
        try:
            with actor.gateway.executing(decision.grant, stopped=lambda: bool(cancel.cancelled)):
                answer = chain.ask(prompt, system=system, **options)
                if getattr(cancel, "cancelled", False):
                    raise Cancelled()
                return answer
        except Cancelled:
            return Answer(problem=HALTED)
        except Refused as error:
            if error.part_way:
                raise
            return Answer(problem=_refused_words(error))


def refusal(decision: Decision, consent: Consent | None) -> str:
    """Why a request the gateway refused sent nothing: the switch that does not let its content go (BC-11), C2's
    sentence when no record can be kept, Stop's when its task was stopped, else UNLISTED."""
    from voice_os.authgate import UNRECORDED
    from voice_os.policy import UNLISTED

    if decision.reason == "no_consent" and consent is not None and consent.refused:
        return REFUSED.format(what=SPOKEN.get(consent.refused, consent.refused.replace("_", " ")))
    if decision.reason == "unrecorded":
        return UNRECORDED
    if decision.reason == "read_only":
        return TYPING_REFUSED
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
    for line in noted:
        disclose(actor, line, {PAGE} if "summary" in line.split(":")[0].lower() else {RESULTS})
    for line in lines:
        if line.startswith("Last command, "):
            disclose(actor, line, {OUTPUT})
        elif line.startswith("Text read on the front window: "):
            disclose(actor, line, {SCREEN})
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
