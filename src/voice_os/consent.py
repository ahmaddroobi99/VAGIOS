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

from collections.abc import Iterable
from dataclasses import replace
from typing import Any, Self, TypeVar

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
# W5-I S3 (E3): the kinds of window (voice_os.dictation.classify) whose title may be a page's own <title>: Firefox, and
# a program Voice OS does not know (it may draw a page: Chromium, an Electron app). Their titles are page text too.
PAGE_WINDOWS = frozenset({"browser", "other"})
# What a step's spoken reply may reveal beyond the person's words and window titles, by its capability (GATE-2 fix
# round 1, H-1): the autopilot puts earlier replies into its next requests, so each reply goes with its kinds. A
# capability this table does not name counts as revealing every kind (fail closed); a pin keeps every registered and
# pack capability named. Fix round 3 (the consent re-check 2's R2-1): a capability is in _CONFIRMS ("reveals nothing")
# only when its reply was shown, where it is built, to hold nothing but fixed text, the person's words, window or tab
# titles and numbers code computes; tests/test_consent_fixes.py's REVEALS_NOTHING keeps that evidence for each, so a new
# one needs a reviewed reason. Every other capability names what its replies were found to quote: a window's class name
# (WM_CLASS, which is not its title) counts as screen text; process names, version output and system errors as command
# output; folder, project, app, extension and setting names as choices (fail closed). Fix round 4 (the consent
# re-check 3's R3-1): summarize_it is summarize_page on the page opened last, so page text; a pin
# (tests/test_consent_fixes.DelegationTests) keeps every capability whose handler runs another's at least as wide.
_CONFIRMS = """focus_application hide_details hide_hints media_seek nudge_pointer open_coding_agent open_editor_settings
open_library open_readme open_section open_site page_control search_github search_maps search_research search_site
search_web search_web_site set_volume show_details volume_status""".split()
REPLY_KINDS: dict[str, frozenset[str]] = {name: frozenset() for name in _CONFIRMS}
for _kind, _names in ((SCREEN, """copy_selection describe_screen inspect_active_window list_controls locate_control
read_explorer read_options read_status_bar read_window_tabs screen_report where_am_i click_control click_hint
click_pointer close_window install_option key_action launch_application list_windows media_control media_status
menu_key move_pointer open_own_repository open_repository open_web_place press_keys scroll_pointer send_message
show_hints submit_form use_option window_control"""),
                      # switch_tab says a tab's title back, a page's own words (W5-I E8).
                      (PAGE, "find_on_page read_page read_selection summarize_page summarize_it click_control open_again "
                             "open_web_place switch_tab"),
                      (OUTPUT, """cli_answer run_command run_tests test_results app_status force_stop_app restart_app
stop_app system_status open_console install_extension forget_context set_editor_setting set_os_setting start_agent_job
start_agent_pipeline undo_editor_setting undo_os_setting power_off"""),
                      (RESULTS, """choose_option find_repository list_first_results list_results open_best open_option
pick_result search_here install_extension launch_application open_again open_own_repository open_repository
open_web_place"""),
                      (CHOICES, """agent_board create_file create_folder describe_editor_extension
editor_extension_commands editor_extension_settings file_changes find_folder find_home_file latest_file list_desktop
list_editor_extensions list_files list_here list_key_actions list_os_settings list_subfolders main_file move_back
move_download move_files open_desktop_folder open_file open_file_here open_folder open_folder_for open_here
organize_files read_editor_setting read_os_setting recall_activity recall_context recent_downloads rename_files
save_report save_summary_file undo_files cancel_agent_job cancel_agent_pipeline correct_remembered_place forget_context
install_option key_action launch_application open_again open_extension_page open_installed_app open_own_repositories
open_own_repository open_project open_web_place press_keys set_editor_setting set_os_setting start_agent_job
start_agent_pipeline theme_status undo_editor_setting undo_os_setting use_option"""),
                      (FILES, """agent_answer apply_change compare_agent_answers explain_architecture explain_file
explain_project explain_with_claude find_in_files pipeline_answer plan_change project_changes project_summary
project_tech propose_change propose_fix propose_tests read_document read_report search_approved_files show_change
discard_change search_docs undo_change""")):
    for _name in _names.split():
        REPLY_KINDS[_name] = REPLY_KINDS.get(_name, frozenset()) | {_kind}
# What is remembered, said back when it is forgotten: file and folder names, results, page addresses, errors.
for _name in "clear_task_context correct_wrong_memory forget_last forget_project_context".split():
    REPLY_KINDS[_name] = ALL_KINDS
REPLY_KINDS["explain_failures"] = frozenset({OUTPUT, FILES})
REPLY_KINDS["export_task_history"] = frozenset({CHOICES})  # the file's name and a count (voice_os.taskexport)
Planned = TypeVar("Planned")
# What stands in a request for a reply whose content the switches keep on this computer (never spoken).
PRIVATE = "[checked on this computer; the details stay private]"
WINDOW = 4


class Part(str):
    """A text kept with the kinds of content it may reveal (GATE-2 fix round 2, H-1 redesigned): the autopilot keeps every
    text that enters its state this way, from where it enters: a round's reply and what a round says after approve
    (``run_round``, ``resumed``), each observation line (``observe``), the person's own words (WORDS), a model's answer
    (the kinds of the request it answered, ``answer_kinds``), and its own words (no kinds). Its requests are built from
    such parts (``Prompt``). Joined or cut with other text it is a plain string again, whose kinds are unknown."""

    kinds: frozenset[str]

    def __new__(cls, text: object, kinds: Iterable[str]) -> Self:
        made = super().__new__(cls, str(text))
        made.kinds = frozenset(kinds)
        return made


class Prompt(Part):
    """An autopilot request built from parts: as a string, the whole of it (what a model on this computer reads);
    ``parts``, for ``Gated.ask``, which builds what leaves this computer from them (``compose``)."""

    parts: tuple[Part, ...]

    def __new__(cls, parts: Iterable[object]) -> Self:
        flat = tuple(flatten(parts))
        made = super().__new__(cls, "".join(flat), frozenset().union(*(part.kinds for part in flat)))
        made.parts = flat
        return made


def flatten(parts: Iterable[object]) -> list[Part]:
    """``parts`` as Parts, a Prompt's own parts in its place; a text that is not a Part counts as revealing every kind."""
    found: list[Part] = []
    for part in parts:
        if isinstance(part, Prompt):
            found.extend(part.parts)
        elif isinstance(part, Part):
            found.append(part)
        elif str(part):
            found.append(Part(part, ALL_KINDS))
    return found


def own(text: str) -> Part:
    """Voice OS's own words in a request (a heading, a separator): they reveal nothing."""
    return Part(text, ())


def kinds_of(text: object) -> frozenset[str]:
    """What ``text`` may reveal: a Part's own kinds; every kind for any other text but an empty one (fail closed)."""
    if isinstance(text, Part):
        return text.kinds
    return ALL_KINDS if str(text) else frozenset()


def answer_kinds(answer: object) -> frozenset[str]:
    """What a model's answer may reveal: the kinds of the request it answered, which ``Gated.ask`` puts on it, on a local
    route too (N-3); every kind when the answer does not say (a model asked directly)."""
    kinds = getattr(answer, "kinds", None)
    return frozenset(kinds) if isinstance(kinds, frozenset) else ALL_KINDS


# A request is built from parts (voice_os.consent.Part): each text with the kinds of content it may reveal, from where it
# entered: the person's own words (WORDS), Voice OS's own (none), each observation line and each round's reply (theirs),
# and a model's answer (the kinds of the request it answered). consent.Gated builds what leaves this computer from
# them, leaving out whole each part a switch keeps here (GATE-2 fix round 2, H-1 redesigned).
Line = list[Part] | Part  # a request's line: its parts, or one


def block(texts: list[Any], limit: int, latest: bool = False, sep: str = " ") -> list[Part]:
    """Texts in a <data> block, joined by ``sep`` and cut to ``limit`` characters (its start, or with ``latest`` its
    end) as voice_os.autopilot's ``_data`` cuts them; each piece keeps its own text's kinds, so what a cut leaves of a text stays in that
    text's part and goes or is withheld with it (the consent re-check's N-2)."""
    pieces: list[Part] = []
    for number, text in enumerate(texts):
        if number:
            pieces.append(own(sep))
        for part in flatten([text]):
            cleaned = _scrub(str(part)).replace("</data>", "< /data>")
            if cleaned:
                pieces.append(Part(cleaned, part.kinds))
    if sum(len(piece) for piece in pieces) > limit:
        kept: list[Part] = []
        left = limit
        for piece in (reversed(pieces) if latest else pieces):
            if left <= 0:
                break
            if len(piece) > left:
                piece = Part(str(piece)[-left:] if latest else str(piece)[:left], piece.kinds)
            kept.append(piece)
            left -= len(piece)
        pieces = [own("[cut] "), *reversed(kept)] if latest else [*kept, own(" [cut]")]
    return [own("<data>\n"), *pieces, own("\n</data>")]


def request(lines: list[Line]) -> Prompt:
    """A request whose lines are joined by new lines, each kept as its parts."""
    parts: list[Part] = []
    for number, line in enumerate(lines):
        if number:
            parts.append(own("\n"))
        parts.extend(line if isinstance(line, list) else [line])
    return Prompt(parts)


def joined(texts: list[Any], sep: str) -> list[Part]:
    parts: list[Part] = []
    for number, text in enumerate(texts):
        if number:
            parts.append(own(sep))
        parts.extend(flatten([text]))
    return parts


def goal_words(goal: str) -> list[Part]:
    return [own("Request (the person's own words): "), Part(goal, {WORDS})]


def observed_lines(observation: Any, limit: int) -> list[Part]:
    return [own("Now on the screen:\n"), *block([observation or own("unknown")], limit)]


def step_kinds(step: Any) -> frozenset[str]:
    """What a step's own words may reveal: the kinds of the model answer that wrote them; every kind when unknown."""
    return step.kinds if step.kinds is not None else ALL_KINDS


def steps_kinds(steps: list[Any]) -> frozenset[str]:
    return frozenset().union(*(step_kinds(step) for step in steps))


def label_plan(plan: Planned, kinds: frozenset[str]) -> Planned:
    """A plan whose parts and steps a model (or code, from the person's words) wrote: each with ``kinds``."""
    plan.kinds = kinds  # type: ignore[attr-defined]
    labelled(plan.steps, kinds)  # type: ignore[attr-defined]
    return plan


def labelled(steps: list[Any], kinds: frozenset[str]) -> list[Any]:
    for step in steps:
        step.kinds = kinds
    return steps


def saved_kinds(kinds: frozenset[str] | None) -> list[str] | None:
    """The kinds kept in the plan file: their names only (never what they named)."""
    return None if kinds is None else sorted(kinds)


def restored_kinds(saved: Any) -> frozenset[str] | None:
    """Kinds read back from the plan file; None (every kind) when absent (a file written before them) or not all
    known."""
    if not isinstance(saved, list) or not saved or not all(isinstance(kind, str) and kind in FREE | ALL_KINDS
                                                           for kind in saved):
        return None  # an empty list too: no step Voice OS writes reveals nothing (B1 sweep's D2)
    return frozenset(saved)


def plan_request(goal: str, observation: Any, problems: list[str], limit: int) -> Prompt:
    """The autopilot's plan request (voice_os.autopilot.plan_prompt) from its parts."""
    lines: list[Line] = [goal_words(goal)]
    if problems:
        lines.append([own("Your last plan was not accepted. Fix every one of these and answer again: "),
                      *joined(problems[:8], " | ")])
    lines.append(observed_lines(observation, limit))
    lines.append(own("Answer with the JSON object only."))
    return request(lines)


def progress_lines(plan: Any, done: Any, results: list[Any], part_done: Any, limit: int) -> list[Line]:
    """The autopilot's progress lines (voice_os.autopilot._progress) from their parts: the plan's parts (its answer's
    kinds), the steps done (each with its own), and the latest replies (each with its own)."""
    from voice_os.packs import private

    lines: list[Line] = [own("Parts of the request:")]
    for number, part in enumerate(plan.parts, 1):
        lines.append([own(f"{number}. "), Part(part, plan.kinds if plan.kinds is not None else ALL_KINDS),
                      own(f" ({'done' if part_done(number) else 'not done'})")])
    # A private step's words stay on this computer (its reply names folders, files or what a screen shows): the
    # check is told it was checked here, so it does not refute a part for lack of what it may not see (live Test F,
    # 2026-11-03, refuted "find my robotics project" that way).
    steps: list[Part] = []
    for step in plan.steps:
        if step.id in done:
            steps += [own("; ")] if steps else []
            steps.append(Part(step.phrase or step.text, step_kinds(step)))
            steps += [own(" (checked on this computer; details private)")] if private(step.capability) else []
    lines.append([own("Steps done and checked: "), *(steps or [own("none")])])
    if results:
        # The latest replies count most: cutting their end hid "Made the file …" from the final check (live,
        # 2026-11-01), which then judged a saved file not saved.
        lines.append([own("What Voice OS said so far:\n"), *block(results[-4:], limit, latest=True)])
    return lines


def _scrub(text: str) -> str:
    from voice_os.llm import scrub

    return scrub(text)


def compose(parts: Iterable[object], cloud: bool, settings: Any, held: Iterable[tuple[str, frozenset[str]]] = ()
            ) -> tuple[str, frozenset[str]]:
    """What leaves this computer for a request built from ``parts``, and the kinds it carries. On a cloud route a part
    whose kinds a switch keeps here is replaced whole by PRIVATE, so nothing of it is sent and its kinds are not
    declared (N-1, N-2); the request declares FREE and the kinds of every part it includes. A second check, which never
    decides what is included: a part that holds a kept text (``disclose``) of kinds it does not claim declares them
    too, so the gateway refuses it (BC-11). Not a part that claims only the person's own words or window titles (the
    goal, the plan's parts, a step a model wrote from those): it is sent whole, as docs/AUTONOMY.md promises, since what
    it shares with a private text is the person's words, never the private text (B1's D5)."""
    kept = [(text, kinds) for text, kinds in held if kinds and len(text.split()) >= WINDOW]
    declared: set[str] = set(FREE)
    out: list[str] = []
    for part in flatten(parts):
        if cloud and not all(_allowed(kind, settings) for kind in part.kinds):
            if not (out and out[-1] == PRIVATE):
                out.append(PRIVATE)
            continue
        if out and out[-1] == PRIVATE and not str(part).strip() and "\n" not in str(part) and part.kinds <= FREE:
            continue  # the space between two withheld parts: one placeholder stands for both (a new line stays, I-a)
        out.append(str(part))
        declared |= part.kinds
        for text, kinds in kept if part.kinds - FREE or not part.kinds else ():
            if kinds - part.kinds and _carries(str(part), text):
                declared |= kinds
    return "".join(out), frozenset(declared)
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


def halted(answer: object) -> bool:
    """Whether Stop ended the send that ``answer`` answers (``Gated.ask`` says HALTED then, and only then)."""
    return getattr(answer, "problem", "") == HALTED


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
    """What the replies of steps of these capabilities may reveal (REPLY_KINDS; every kind for one it does not name,
    and for none at all: a round with no record of what ran, fail closed, fix round 2)."""
    names = [name for name in capabilities if name]
    if not names:
        return ALL_KINDS
    found: frozenset[str] = frozenset()
    for name in names:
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
    """One round of autopilot steps through the orchestrator (Actor._autopilot_round): its spoken summary, a Part with
    what its steps' replies reveal (the round's audit records name their capabilities; none named, every kind), and the
    task's final state. Where the round began is kept, so what it says after approve is labelled from there
    (``resumed``)."""
    before = actor.runtime.audit.mark()
    actor.round_mark = before
    said = actor._orchestrated(lambda: actor.orchestrator.start(
        goal, phrases, tiers, source="autopilot", task_id=task_id, specs=actor.autopilot.specs(task_id)), phrases)
    said = _labelled(actor, said, before)
    stored = actor.tasks.get(task_id)
    if stored is None:
        return said, "cancelled" if actor.cancel.cancelled else "failed"
    return said, stored.status


def resumed(actor: Any, said: str) -> Part:
    """What a round says after "approve" (Actor._resume_autopilot; the approval path, the consent re-check's N-1), as a
    Part with what it reveals: the audit records since the waiting round began, as ``run_round`` labels a round; with no
    such round, every kind."""
    mark = getattr(actor, "round_mark", None)
    return _labelled(actor, said, mark) if isinstance(mark, int) else Part(said, ALL_KINDS)


def _labelled(actor: Any, said: str, mark: int) -> Part:
    """``said`` step by step (``by_step``), each step's reply kept with what it reveals; when its steps cannot be told
    apart, as one text with every kind its records reveal (fail closed)."""
    pieces = by_step(said, getattr(getattr(actor, "orchestrator", None), "replies", None))
    if pieces is None:
        kinds = reply_kinds(str(record.get("capability", "")) for record in actor.runtime.audit.since(mark))
        disclose(actor, said, kinds)
        return Part(said, kinds)
    for piece in pieces:
        disclose(actor, piece, piece.kinds)
    return Prompt(pieces)


def by_step(said: str, replies: Any) -> list[Part] | None:
    """A round's reply as its steps' replies (voice_os.orchestrator's ``replies``), each with the kinds its own records
    reveal, and the orchestrator's words between them (none here; the autopilot adds its steps' own, ``widened``):
    docs/AUTONOMY.md's rule applies to each step's result, so one barred step keeps only its own reply here (B1's D6).
    None when a step's reply is not in ``said`` exactly once, after the one before it: then nothing tells the steps
    apart."""
    if not isinstance(replies, list) or not replies:
        return None
    pieces: list[Part] = []
    at = 0
    for text, capabilities in replies:
        text = str(text)
        if not text.strip():
            continue
        found = said.find(text, at)
        if found < 0 or said.count(text) != 1:
            return None
        pieces += [own(said[at:found]), Part(text, reply_kinds(capabilities))]
        at = found + len(text)
    pieces.append(own(said[at:]))
    return [piece for piece in pieces if str(piece)]


def widened(text: Any, kinds: frozenset[str]) -> Part:
    """``text`` with ``kinds`` added to each of its parts (a round's reply with its steps' own words' kinds, N-3)."""
    if isinstance(text, Prompt):
        return Prompt([Part(part, part.kinds | kinds) for part in text.parts])
    return Part(text, kinds_of(text) | kinds)


def _allowed(kind: str, settings: Any) -> bool:
    return kind in FREE or any(getattr(settings, switch, False) is True for switch in SWITCHES.get(kind, ()))


def _screened(actor: Any, prompt: str, cloud: bool, settings: Any) -> tuple[str, frozenset[str]]:
    """An autopilot request as it may leave this computer, and the kinds it carries (``compose``): a Prompt by its
    parts; any other text as one part whose kinds are unknown, so every kind (fail closed: on a cloud route with any
    switch off it is withheld whole). Fix round 2: string matching no longer decides what is included."""
    held = getattr(actor, "disclosed", None)
    parts = prompt.parts if isinstance(prompt, Prompt) else (Part(prompt, kinds_of(prompt)),)
    return compose(parts, cloud, settings, held if isinstance(held, list) else [])


def bind_files(session: Any, routes: Iterable[str]) -> None:
    """W5-I R5 (docs/log.d/2026-11-28-scrubbed-logs.decisions.md E2): an approve of voice_os.stepcheck's destination
    question names the cloud models a step's project files may reach; the plan (``session``, in memory only) keeps
    them, and with two such approves the models both named."""
    from voice_os.llm import ROUTE_SEPARATOR

    named = frozenset(entry for route in routes for entry in route.split(ROUTE_SEPARATOR) if entry)
    before = getattr(session, "files_bound", None)
    session.files_bound = named if not isinstance(before, frozenset) else before & named


def _files_bound(actor: Any, route: str, settings: Any) -> Any:
    """``settings`` for an autopilot request on ``route``: project files go to a cloud route only when an approve of the
    plan named every model of it (``bind_files``); otherwise cloud_files reads no for that request (E2)."""
    from voice_os.llm import LOCAL_ROUTE, ROUTE_SEPARATOR

    if route == LOCAL_ROUTE or not getattr(settings, "cloud_files", False):
        return settings
    bound = getattr(getattr(getattr(actor, "autopilot", None), "last", None), "files_bound", None)
    if isinstance(bound, frozenset) and set(route.split(ROUTE_SEPARATOR)) <= bound:
        return settings
    return replace(settings, cloud_files=False)


def _grams(text: str) -> set[tuple[str, ...]]:
    words = text.split()
    return {tuple(words[i:i + WINDOW]) for i in range(max(0, len(words) - WINDOW + 1))}


def _carries(prompt: str, text: str) -> bool:
    words = prompt.split()
    if len(text.split()) < WINDOW:
        return text.strip() in prompt
    grams = _grams(text)
    return any(tuple(words[i:i + WINDOW]) in grams for i in range(max(0, len(words) - WINDOW + 1)))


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
        screened = ""  # the route an autopilot request was screened for (W5-I E9)
        if kinds is None:
            # The autopilot's: what the prompt really carries (H-1), with what the switches keep here taken out.
            from voice_os.llm import LOCAL_ROUTE, route_label
            from voice_os.report import load_settings

            # The autopilot's (fix round 2): a request built from parts, each with the kinds of where its text came
            # from; on a cloud route a part a switch keeps here is left out whole, and what it carries is declared.
            screened = route = route_label(self.inner, self.purpose)
            cloud = route != LOCAL_ROUTE
            prompt, kinds = _screened(actor, prompt, cloud, _files_bound(actor, route, load_settings()))
        # The gateway computes the consent with the policy it was given, and accepts only that one (M-1).
        consent = actor.gateway.consent(self.inner, self.purpose, kinds, owner="actor", capability=self.action)
        decision: Decision = actor.gateway.authorise(AuthorisationRequest(
            owner="actor", capability=self.action, tier=owner_tier("actor", self.action), tier_source="code",
            arguments={"route": consent.route if consent is not None else "", "sends": ",".join(sorted(kinds)),
                       "purpose": self.purpose},
            summary=self.action, seconds=15.0, read_only=actor.runtime.read_only, dry_run=actor.dry_run,
            consent=consent, task_id=_task(actor) if self.kinds is None else ""))
        if decision.grant is None:
            return Answer(problem=refusal(decision, consent))
        if screened and consent.route != screened:
            # Screened for one route, decided on another (review r1 S4): it was never screened for this one.
            actor.gateway.release(decision.grant, "changed")
            return Answer(problem=ROUTE_CHANGED)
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
                if isinstance(answer, Answer) and answer.problem and not answer.text:
                    raise _Unanswered(answer)  # no model answered: the send ends failed, not completed (B1's D8)
                # The model that answered goes on the send's ``completed`` event, in every mode (fix round 2).
                # The model the chain asked, by its configured name; never the provider's own words (fix round 4).
                actor.gateway.answered(decision.grant, str(getattr(answer, "asked", "") or ""))
                # The answer carries the kinds of the request it answered, on a local route too (N-3).
                return replace(answer, kinds=kinds) if isinstance(answer, Answer) else answer
        except Cancelled:
            return Answer(problem=HALTED)
        except _Unanswered as error:
            return error.answer  # its problem names each provider's error, which the sender says
        except Refused as error:
            if error.part_way:
                raise
            return Answer(problem=_refused_words(error))


class _Unanswered(Exception):
    """Raised inside a send's grant when no model answered it, so the gateway records it ``failed`` with the error its
    senders say (RFC-01 C2: outcomes are what was proved), and a reason that says whether it may have left: ``unreached``
    only when no request provably left (the answer's ``sent`` False), else ``sent_no_answer`` (an HTTP error, a
    time-out after connecting: its content may have reached the provider; the C2 re-check 2's N5)."""

    def __init__(self, answer: Any) -> None:
        super().__init__(str(getattr(answer, "problem", "")))
        self.answer = answer
        self.failed_reason = "sent_no_answer" if getattr(answer, "sent", True) is not False else "unreached"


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


def observe(actor: Any) -> Prompt:
    """What the autopilot may see now (Actor._observe): window titles always (a page's, page text too: W5-I S3, E3); the
    rest as config/agent.txt allows
    (contextstore.planner_notes, the command output and the screen text switches). Each line is a Part with the kinds it
    reveals (fix round 2), and is kept for the second check (``disclose``); the kinds are on the actor too
    (``observed``)."""
    from voice_os.awareness import open_window_labels
    from voice_os.commands import prints_content
    from voice_os.contextstore import planner_notes
    from voice_os.report import is_cloud, load_settings

    settings = load_settings()
    cloud = is_cloud(actor.runtime.agent_model)
    lines: list[Part] = []
    front = actor._screen_note()
    # W5-I S3 (docs/log.d/2026-11-28-scrubbed-logs.decisions.md E3): the title of a window that may show a page is the
    # page's own words (its <title>), so it is page text as well as a title; its kind word stays free.
    kind, _colon, title = (front or "").partition(": ")
    if kind in PAGE_WINDOWS and title:
        lines.append(Prompt([own(f"Front window: {kind}: "), Part(title, {TITLE, PAGE})]))
    else:
        lines.append(Part(f"Front window: {front or 'unknown'}", {TITLE}))
    try:
        listed = open_window_labels(actor.desktop)[:12]
    except Exception:
        listed = []
    fixed = _fixed_labels()
    if listed:
        # E3: a name taken from the title of a program Voice OS does not know may be a page's title: page text too.
        # A window named by its class name (WM_CLASS), not its title, is screen text, as round 3 counts it (fix round
        # 4, B1 sweep's D1): its part is withheld whole while cloud_screen_text is off.
        named: list[Part] = [own("Open windows: ")]
        for number, (name, by_class) in enumerate(listed):
            named += [own(", ")] if number else []
            named.append(Part(name, {TITLE, SCREEN} if by_class else {TITLE} if name in fixed else {TITLE, PAGE}))
        lines.append(Prompt(named))
    notes = actor.runtime.notes
    for line in planner_notes(notes, actor.memory, cloud=cloud, settings=settings):
        lines.append(Part(line, {PAGE} if "summary" in line.split(":")[0].lower() else {RESULTS}))
    command = notes.get("command")
    # W5-S B2 (docs/log.d/2026-11-27-untrusted-steps.decisions.md D2): a line that printed project content is project
    # files too, and on a cloud route it is left out (an approve that let its text go covered only that plan's rounds).
    printed = command is not None and prints_content(str(getattr(command, "command", "")))
    if command is not None and hasattr(command, "observed") and (not cloud or settings.cloud_command_output) and not (
            cloud and printed):
        lines.append(Part(f"Last command, {command.command}, exit code {command.exit_code}:\n{command.observed()}",
                          {OUTPUT, FILES} if printed else {OUTPUT}))
    if (not cloud or settings.cloud_screen_text) and actor.runtime.screen is not None:
        text = _screen_text(actor)
        if text:
            lines.append(Part(text, {SCREEN}))
    actor.observed = frozenset().union(*(line.kinds - FREE for line in lines))
    for line in lines:
        for piece in flatten([line]):
            if piece.kinds - FREE:
                disclose(actor, piece, piece.kinds)
    parts: list[Part] = []
    for number, line in enumerate(lines):
        parts += [own("\n"), line] if number else [line]
    return Prompt(parts)


def _fixed_labels() -> frozenset[str]:
    """The names voice_os.dictation.classify gives the windows of programs Voice OS knows (the terminal, VS Code,
    Firefox, the editors): fixed words, never a window's title."""
    from voice_os.dictation import _EDITORS, classify

    return frozenset(classify(name)[1] for name in ("xterm", "code", "firefox", *_EDITORS))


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
