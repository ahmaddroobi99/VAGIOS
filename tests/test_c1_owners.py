"""C1.3 (docs/gios/phase-c/C1_ACTION_REGISTRY.md §3.3, §7.1, §7.2, §7.5): the actions outside the runtime.

- The owner table in src (voice_os.authz.OWNER_TIERS, RFC-01 §11's one owner table): its ten pairs and tiers, equal to
  the literals the actor, the forms and the writer passed before C1.3, and read where they ask: no literal tier is left
  at an ask or a grant of theirs.
- Fail closed (Ahmad, Q7): a pair the table does not list is refused in every mode before anything is asked or done
  (read-only and dry-run mode keep their own refusal first); Stop, halt and Quit are never refused.
- The test-held table of every acting path outside the runtime (PATHS: the 60 of C1 §2.2), each with its module,
  category, tier, effects, approval, audit writer, rollback and reversibility. Only this test reads it (ADR-0001's
  conformance clause). A path of tier 2 or more that asks nothing is a named exception (EXCEPTIONS).
- Its ratchet: every site of the four C0.x kinds (a broker change, an actor question, a hand-written audit record, a
  mode check outside voice_os.policy; tests/test_c0_ratchets.py counts them) belongs to a path here, to the runtime's
  own step path, to a registered capability's run, or to the named few that are no path (NOT_A_PATH). A new site
  fails the build until its path has an entry.
- RFC-01's T5, brought forward: the modules that call a desktop effect method (keys, the pointer, typing, the
  clipboard, window requests) and the modules that import subprocess are pinned lists, so a new module that presses
  keys, clicks, types or starts a process fails the build until it is reviewed. A new path inside a listed module, or
  a module that acts only through the network, a model request or a file write, is caught by review only (§3.3).

Fakes only: nothing runs on the desktop.
"""

from __future__ import annotations

import ast
import functools
import unittest
from collections import namedtuple
from types import MappingProxyType
from unittest import mock

from tests.test_c0_ratchets import SRC, _audit_writes, _broker_calls, _count, _mode_checks, _modules, _question_sites
from voice_os import authz, policy
from voice_os.installcap import browser_capabilities

# ------------------------------------------------------------------------------------------- the owner table in src

# Today's literals (C1 §4.4): ptt.py's _ask_confirm (2 by default), longtask's forget (3), forms.py's fill (2) and
# submit (3), writing.py's revision (2), with RFC-01 §11's rewrite_draft.
OWNER_TABLE = {
    ("actor", "forget_tasks"): 3, ("actor", "create_schedule"): 2, ("actor", "lease"): 2,
    ("actor", "resume_task"): 2, ("actor", "run_plan"): 2, ("actor", "resume_plan"): 2,
    ("actor", "rewrite_draft"): 2,
    ("forms", "fill_form"): 2, ("forms", "submit_form"): 3,
    ("writer", "replace_text"): 2,
    # RFC-01 A7 (field dictation's typing) and GATE-2's A7+ (the other typing parts), tier 1 from the code.
    ("field", "dictate_text"): 1, ("writer", "type_text"): 1, ("writer", "undo_typing"): 1,
    ("page", "aim_field"): 1, ("page", "type_text"): 1,
    # RFC-01 Q2 (GATE-2): the listen path's prototype dictator, tier 1, new.
    ("engine", "dictate_text"): 1,
    # GATE-2 step 4 (E2–E6): the model requests, tier 2, authorised by the configured consent (authz.CONSENT_PAIRS).
    ("actor", "answer_question"): 2, ("actor", "compose_text"): 2, ("actor", "write_text"): 2,
    ("actor", "plan_request"): 2, ("actor", "autopilot_round"): 2,
    # GATE-2's E7 (the writer's undo, derived, never asked) and E8 (cancel all asks; one named schedule does not).
    ("writer", "restore_text"): 2, ("actor", "cancel_schedules"): 2, ("actor", "cancel_schedule"): 1,
    # GATE-2's E1 (BC-8): the add-on store lookup while planning, tier 1, new.
    ("runtime", "addon_lookup"): 1,
}
# Pairs that wait for their reader: none since A7 gave ("field", "dictate_text") one (voice_os.phrases).
HELD_PAIRS: dict[tuple[str, str], int] = {}
# The functions that read the owner table, and nothing else does: the lookup is where they ask.
READERS = frozenset({
    # RFC-01 A2: the gateway checks a code tier against the table (authgate.Gateway._decide).
    "authgate:Gateway._decide",
    # RFC-01 A6: the actor's question reads its tier where the gateway is asked and confirms it (voice_os.questions).
    "policy:question_refusal", "questions:ask", "questions:answer", "forms:FormSession._ask_fill",
    "forms:FormSession.approve_fill",
    # Fix round 1 (the auth review's M-3): a caller's own mode check has the gateway decide the question it would ask.
    "questions:refused",
    # Fix round 2 (the auth re-check's N-1): "apply the notes" has the gateway decide the typing it refuses.
    "questions:typing_refused",
    # RFC-01 A7, A7+: each typing phrase reads its pair's tier where it asks (voice_os.phrases).
    "phrases:Phrases.run",
    # GATE-2 step 4: each model request reads its consent pair's tier where it asks (voice_os.consent).
    "consent:Gated.ask",
    # GATE-2's E7 and E8: the undo and the one-schedule cancel read their pairs' tiers where they ask.
    "writing:Writer.undo_revision", "actorschedules:ActorSchedules._decided",
    # GATE-2's E1: the add-on lookup reads its pair's tier where the runtime asks for it.
    "runtime:Runtime._addon_lookup",
    "forms:FormSession._arm_submit", "forms:FormSession.confirm_submit", "writing:Writer.propose_revision",
    "writing:Writer.approve_revision",
    # RFC-01 A4: FormSession._propose and _change no longer read the table themselves; the gateway refuses an unlisted
    # pair where they ask (_ask_fill).
})

# ------------------------------------------------------------------------- the paths outside the runtime (test-held)

# ``decides``: a pair a path is also decided with that asks nothing (GATE-2: a model request's consent pair, step 4; the
# single schedule cancel's, step 5), beside the pair it asks with.
OwnerPath = namedtuple("OwnerPath", "module category tier effects approval audit rollback reversible sites asks decides")


def _p(module: str, category: str, tier: int, effects: str, approval: str, audit: str, rollback: str, reversible: str,
       sites: tuple[str, ...] = (), asks: tuple[str, str] | None = None,
       decides: tuple[str, str] | None = None) -> OwnerPath:
    return OwnerPath(module, category, tier, frozenset(effects.split()), approval, audit, rollback, reversible, sites,
                     asks, decides)


LOGGED, FORM_LOG, NONE, TRAIL, STEPS = "ptt:Actor._logged", "forms:FormSession._log", "none", "approvals trail", \
    "runtime:Runtime._log"
# The actor's question and its answer, shared by every path that asks with an actor pair (through the gateway since
# RFC-01 A6, voice_os.questions), and, since fix round 1 (the auth review's M-3), the refusal a caller's own mode check
# has the gateway decide first.
ASKED = ("questions:ask", "questions:answer", "questions:refused")
TYPED = "clipboard keys type"
# Field dictation's pair, and the one place every typing phrase is decided (RFC-01 A7, voice_os.phrases).
FIELD, PHRASE = ("field", "dictate_text"), "phrases:Phrases.run"
# Where every model request of the actor is decided on the configured consent (GATE-2 step 4, voice_os.consent).
SENT = "consent:Gated.ask"
PATHS: dict[str, OwnerPath] = {
    # desktop input
    "draft-insert-button": _p("panel", "text-entry-dictation", 1, TYPED + " pointer", "none", LOGGED, "", "partial",
                              ("panel:Panel._insert_draft",)),
    "field-dictation-edit": _p("dictation", "text-entry-dictation", 1, TYPED, "none", LOGGED, "", "partial",
                               asks=FIELD),
    "field-dictation-start": _p("dictation", "text-entry-dictation", 1, TYPED + " pointer", "none", LOGGED, "",
                                "yes", ("dictation:FieldDictation.start",), FIELD),
    "field-dictation-type": _p("dictation", "text-entry-dictation", 1, TYPED, "none", LOGGED, "field-dictation-edit",
                               "partial", (PHRASE,), FIELD),
    "field-read": _p("dictation", "text-entry-dictation", 0, "clipboard keys", "none", LOGGED, "", "yes"),
    "prototype-dictator": _p("dictate", "text-entry-dictation", 1, "keys pointer type", "none", NONE, "", "partial",
                             ("dictate:Dictator._refusal", "dictate:Dictator.stop"), ("engine", "dictate_text")),
    "second-launch-raise": _p("lifecycle", "desktop-app-control", 1, "pointer", "none", NONE, "", "yes"),
    "terminal-agent-dictation": _p("dictation", "text-entry-dictation", 1, TYPED + " pointer", "none", LOGGED, "",
                                   "partial", ("dictation:FieldDictation._start_terminal",), FIELD),
    "vscode-agent-dictation": _p("dictation", "text-entry-dictation", 1, TYPED + " pointer", "none", LOGGED, "",
                                 "partial", ("dictation:FieldDictation.start_agent", "ptt:Actor._accept"), FIELD),
    "writer-read-back": _p("writing", "text-entry-dictation", 0, "clipboard keys pointer", "none", LOGGED, "", "yes",
                           ("writing:Writer.read_back",)),
    "writer-revision-apply": _p("writing", "text-entry-dictation", 2, TYPED + " pointer", "question", LOGGED,
                                "writer-revision-undo", "yes",
                                ("writing:Writer.approve_revision", "writing:Writer._replace_revision"),
                                ("writer", "replace_text")),
    "writer-revision-undo": _p("writing", "text-entry-dictation", 2, TYPED + " pointer", "none", LOGGED, "",
                               "partial", ("writing:Writer._replace_revision", "writing:Writer.undo_revision"),
                               decides=("writer", "restore_text")),
    "writer-scratch-ctrl-z": _p("writing", "text-entry-dictation", 1, "keys pointer", "none", LOGGED, "", "yes",
                                ("writing:Writer.scratch",), ("writer", "undo_typing")),
    "writer-type-mousepad": _p("writing", "text-entry-dictation", 1, TYPED + " pointer", "none", LOGGED,
                               "writer-scratch-ctrl-z", "yes", ("writing:Writer.insert",), ("writer", "type_text")),
    # browser input
    "brainstorm-apply-notes": _p("ptt", "text-entry-dictation", 1, TYPED, "none", LOGGED, "", "partial",
                                 ("ptt:Actor._apply_notes", "questions:typing_refused")),
    "form-fill-apply": _p("forms", "browser-interaction", 2, "type", "question", FORM_LOG, "", "partial",
                          ("forms:FormSession.approve_fill",), ("forms", "fill_form")),
    "form-submit-forms-path": _p("forms", "browser-interaction", 3, "network pointer", "question", FORM_LOG, "", "no",
                                 ("forms:FormSession._arm_submit", "forms:FormSession.confirm_submit"),
                                 ("forms", "submit_form")),
    "page-aim-click": _p("sites", "browser-interaction", 1, "keys pointer", "none", LOGGED, "", "yes",
                         asks=("page", "aim_field")),
    # GATE-2: its typing aims the field first (PageDraft.insert calls _aim), so pointer is among its effects.
    "page-type": _p("sites", "text-entry-dictation", 1, TYPED + " pointer", "none", LOGGED, "", "partial",
                    asks=("page", "type_text")),
    # network and cloud
    "addon-lookup-at-plan": _p("amo", "search-information", 1, "network", "none", NONE, "", "partial",
                               asks=("runtime", "addon_lookup")),
    "autopilot-goal": _p("autopilot", "agent-orchestration", 2, "cloud_send", "none", NONE, "", "partial",
                         ("ptt:Actor._plan_confirm", *ASKED, SENT), ("actor", "run_plan"), ("actor", "autopilot_round")),
    "compose-into-mousepad": _p("ptt", "text-entry-dictation", 2, TYPED + " cloud_send pointer", "none", LOGGED, "",
                                "partial", (SENT,), decides=("actor", "compose_text")),
    "free-question-answer": _p("ptt", "search-information", 2, "cloud_send", "none", "ptt:Actor._answer", "",
                               "partial", ("ptt:Actor._answer", SENT), decides=("actor", "answer_question")),
    "model-plan-local": _p("ptt", "agent-orchestration", 2, "cloud_send", "question", STEPS, "", "partial",
                           ("ptt:Actor._model_plan", *ASKED, SENT), ("actor", "run_plan"), ("actor", "plan_request")),
    "write-into-field-model": _p("ptt", "text-entry-dictation", 2, TYPED + " cloud_send", "none", LOGGED, "",
                                 "partial", (SENT,), decides=("actor", "write_text")),
    "writer-rewrite-model": _p("rewrite", "text-entry-dictation", 2, "cloud_send", "question", LOGGED, "", "partial",
                               ("ptt:Actor._accept", *ASKED), ("actor", "rewrite_draft")),
    # file writes
    "bridge-start-listener-token": _p("bridge", "system-configuration", 1, "file_write", "none", NONE, "", "yes"),
    "cli-install-autostart": _p("lifecycle", "system-configuration", 2, "file_write", "none", NONE,
                                "cli-install-autostart", "yes"),
    "fileops-bind-plan-and-recovery": _p("fileops", "filesystem", 2, "file_write", "runtime", NONE, "", "partial"),
    "gui-autostart-launcher": _p("panel", "system-configuration", 2, "file_write settings", "none", NONE,
                                 "gui-autostart-launcher", "yes"),
    "memory-watch": _p("panel", "system-configuration", 1, "file_write", "none", NONE, "", "yes"),
    "resume-draft-save": _p("resume", "filesystem", 1, "file_write", "none", "ptt:Actor._accept", "", "yes",
                            ("ptt:Actor._accept",)),
    "window-start-lock-and-log": _p("lifecycle", "system-configuration", 1, "file_write", "none", NONE, "", "yes"),
    # memory
    "context-expiry-after-steps": _p("contextstore", "persistent-memory", 0, "memory", "none", NONE, "", "no"),
    # task state
    "autopilot-continue-plan": _p("autopilot", "agent-orchestration", 2, "memory", "question", STEPS, "", "partial",
                                  ("ptt:Actor.__init__", *ASKED), ("actor", "resume_plan")),
    "multi-step-orchestration": _p("orchestrator", "agent-orchestration", 1, "memory", "runtime", STEPS, "",
                                   "partial"),
    "startup-store-maintenance": _p("ptt", "persistent-memory", 1, "file_write memory", "none", NONE, "", "partial"),
    "task-cancel": _p("ptt", "approval-cancellation", 1, "memory", "none", NONE, "", "no", ("ptt:Actor._refuse",)),
    "task-forget": _p("longtask", "persistent-memory", 3, "memory", "question", TRAIL, "", "no",
                      ("longtask:LongTasks.offer_forget", *ASKED), ("actor", "forget_tasks")),
    "task-pause": _p("supervise", "approval-cancellation", 1, "memory", "none", NONE, "", "yes"),
    "task-resume-or-retry": _p("longtask", "agent-orchestration", 2, "memory", "question", STEPS, "", "partial",
                               ("longtask:LongTasks.ask_go_on", *ASKED), ("actor", "resume_task")),
    # schedules
    "schedule-cancel": _p("actorschedules", "task-scheduling", 2, "schedule", "question",
                          "actorschedules:ActorSchedules._drop", "", "no",
                          ("actorschedules:ActorSchedules._cancel", "actorschedules:ActorSchedules._ask_all",
                           "actorschedules:ActorSchedules._decided", *ASKED),
                          ("actor", "cancel_schedules"), ("actor", "cancel_schedule")),
    "schedule-create": _p("actorschedules", "task-scheduling", 2, "schedule", "question",
                          "actorschedules:ActorSchedules._keep", "schedule-cancel", "yes",
                          ("actorschedules:ActorSchedules._offer", *ASKED), ("actor", "create_schedule")),
    "schedule-fire": _p("actorschedules", "task-scheduling", 1, "schedule", "runtime",
                        "actorschedules:ActorSchedules._record", "", "partial", ("actorschedules:ActorSchedules._fire",)),
    "timers-in-memory": _p("everyday", "task-scheduling", 1, "schedule", "none", NONE, "timers-in-memory", "yes"),
    # settings
    "cli-bridge-settings-pair": _p("__main__", "system-configuration", 1, "file_write settings", "none", NONE,
                                   "cli-bridge-settings-pair", "yes"),
    "gui-hands-free-switch": _p("panel", "system-configuration", 1, "settings", "none", NONE, "gui-hands-free-switch",
                                "yes"),
    "gui-start-window-setting": _p("panel", "system-configuration", 1, "settings", "none", NONE,
                                   "gui-start-window-setting", "yes"),
    "listening-pause-resume": _p("ptt", "system-configuration", 1, "settings", "none", NONE, "listening-pause-resume",
                                 "yes"),
    "spoken-hands-free-switch": _p("layla", "system-configuration", 1, "settings", "none", NONE,
                                   "spoken-hands-free-switch", "yes"),
    "spoken-voice-choice": _p("layla", "system-configuration", 1, "settings", "none", NONE, "spoken-voice-choice",
                              "yes"),
    # processes
    "agent-jobs-watch-adopt-prune": _p("agentjobs", "agent-orchestration", 1, "signal", "runtime", NONE, "",
                                       "partial"),
    "agent-pipeline-later-steps": _p("agentpipes", "agent-orchestration", 3, "cloud_send spawn", "runtime", NONE, "",
                                     "partial"),
    "quit-ends-agent-jobs": _p("panel", "approval-cancellation", 1, "signal", "none", NONE, "", "no"),
    "stop-halt": _p("ptt", "approval-cancellation", 1, "memory signal", "none", NONE, "", "no",
                    ("ptt:Actor.halt", "forms:FormSession.clear")),
    # approval state
    "approval-deadline-heard": _p("approvals", "approval-cancellation", 0, "", "none", TRAIL, "", "yes",
                                  ("panel:Panel._speak", "actorschedules:ActorSchedules._fire")),
    "fix-loop-lease": _p("autofix", "approval-cancellation", 2, "", "question", TRAIL, "", "yes",
                         ("ptt:Actor._offer_fix_loop", "ptt:Actor._offer_fix_loop.job", *ASKED), ("actor", "lease")),
    "form-fill-preview": _p("forms", "browser-interaction", 2, "", "question", FORM_LOG, "", "yes",
                            ("forms:FormSession._ask_fill", "forms:FormSession._drop_expired",
                             "forms:FormSession._propose"), ("forms", "fill_form")),
    "prototype-private-runtime": _p("engine", "desktop-app-control", 1, "pointer spawn", "runtime", STEPS, "",
                                    "partial", ("engine:Engine._dispatch", "engine:Engine.__init__")),
    "writer-revision-preview": _p("writing", "text-entry-dictation", 2, "clipboard keys pointer", "question", LOGGED,
                                  "", "yes", ("writing:Writer.propose_revision", "writing:Writer.reject_revision"),
                                  ("writer", "replace_text")),
}

# Paths of tier 2 or more that ask nothing, each with its reason (C1 §3.3); each stays until its fix lands.
EXCEPTIONS = {
    # GATE-2's E7: unasked only under a single-use grant derived from the approved revision's decision, the same
    # editor holding exactly the revision and the original held; otherwise refused with today's words (BC-9).
    "writer-revision-undo": "I-3 (C1 §5.3): the undo needs no question only as derived from the approved revision",
    # GATE-2 step 4: no question, but each request is a gateway decision on the person's configured consent (its route
    # and the content it sends, config/agent.txt; voice_os.consent); asking every time instead is Ahmad's open I-2.
    "autopilot-goal": "I-2 (C1 §5.3): under 'autonomy auto' each round's request is sent on the configured consent",
    "compose-into-mousepad": "I-2 (C1 §5.3): the request is sent on the configured consent, unasked",
    "free-question-answer": "I-2 (C1 §5.3): the question is sent on the configured consent, unasked",
    "write-into-field-model": "I-2 (C1 §5.3): the request is sent on the configured consent, unasked",
    "cli-install-autostart": "the person's own typed command (voice-os install, autostart on|off); no voice reaches it",
    "gui-autostart-launcher": "the person's own click in the window; an owner-allowed write (policy.py's exceptions)",
}

CATEGORIES = frozenset(authz.CATEGORIES | {"text-entry-dictation", "task-scheduling"})
# Kinds of this table only, until something in src produces them (ADR-0001; RFC-01 §11).
KINDS = frozenset(authz.EFFECT_KINDS | {"settings", "schedule"})
APPROVALS = frozenset({"question", "runtime", "none"})
WRITERS = frozenset({NONE, TRAIL, STEPS})

# Sites of the four kinds that are no owner path: the runtime's own step path, the run functions of registered
# capabilities (gated by the runtime before they run), and two that only choose words.
RUNTIME_MODULE = "runtime"
# RFC-01 A2: the gateway, whose broker calls are the boundary every path goes through, not a path of its own.
BOUNDARY_MODULE = "authgate"
CAPABILITY_RUNS = frozenset({"agents:run_open_agent", "appcatalog:launch", "apps:focus_or_launch", "sites:open_https"})
NOT_A_PATH = {
    "__main__:main": "the command line's own flags: a subcommand that does not take --read-only or --dry-run refuses it",
    "panel:Panel._hint": "chooses the hint's words for the mode; it does nothing",
}

# RFC-01's T5 at 0733483: the modules that call a desktop effect method, and the modules that import subprocess.
# GATE-3 step 0 adds Desktop.paste (the paste that says whether it was attempted; writing alone calls it).
DESKTOP_EFFECTS = frozenset({"key", "key_repeat", "click", "point", "click_word", "press_button", "wheel", "scroll",
                             "glide", "type_text", "paste_text", "paste", "set_clipboard_text", "activate",
                             "maximize", "unmaximize", "minimize", "close_window", "move", "resize",
                             "release_modifiers"})
DESKTOP_MODULES = frozenset({
    "agents", "appcatalog", "apps", "browse", "choose", "clicks", "codehelp", "copying", "desktopitems", "dictate",
    "dictation", "editor", "editorext", "extension", "folderpick", "folders", "hints", "keyactions", "menus", "pagecontrol",
    "projectreport", "projects", "ptt", "registry", "sites", "webplace", "windows", "writing",
})
SUBPROCESS_MODULES = frozenset({
    "agentjobs", "agents", "apps", "cancel", "codehelp", "commands", "desktop", "devgate", "devgit", "devtools",
    "extension", "folders", "keyactions", "lifecycle", "listen", "media", "procctl", "projectreport", "projects",
    "readgit", "screen", "sites", "speech", "sysinfo",
    # feat/aios-general-os, reviewed at integration: the console's browser opener, the desktop-settings tools
    # (xfconf-query, gsettings: argument lists, time limits), and the two read-only git readers
    # (tests/test_aios_isolation.py pins their subcommands).
    "console.cli", "nav.desktopconf", "studio.gitcmd", "theater.source",
})


@functools.cache
def _sites() -> frozenset[str]:
    """Every function with a site of the four C0.x kinds, as "module:Class.function"."""
    found: set[str] = set()
    for counted in (_count(_broker_calls), _count(_question_sites), _count(_audit_writes), _count(_mode_checks)):
        found.update(":".join(key.split(":")[:2]) for key in counted)
    return frozenset(found)


def _desktop_modules() -> frozenset[str]:
    found = set()
    for module, tree in _modules():
        if module == "desktop":
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in DESKTOP_EFFECTS:
                receiver = ast.unparse(node.func.value).lower()
                if "desktop" in receiver or receiver in {"d", "desk"}:
                    found.add(module)
    return frozenset(found)


def _subprocess_modules() -> frozenset[str]:
    return frozenset(module for module, tree in _modules() for node in ast.walk(tree)
                     if (isinstance(node, ast.Import) and any(a.name.split(".")[0] == "subprocess" for a in node.names))
                     or (isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "subprocess"))


# ---------------------------------------------------------------------------------------------------- the tests


class OwnerTableTests(unittest.TestCase):
    def test_the_owner_table_is_the_ten_pairs_at_today_s_tiers_and_read_only(self):
        self.assertEqual(dict(authz.OWNER_TIERS), OWNER_TABLE)
        self.assertIsInstance(authz.OWNER_TIERS, MappingProxyType)
        self.assertTrue(all(1 <= tier < authz.NEVER for tier in authz.OWNER_TIERS.values()))
        self.assertEqual(authz.NEVER, 4)

    def test_the_actor_s_pairs_are_its_classed_questions(self):
        # Besides its questions, the actor's model requests (GATE-2 step 4), which no question asks.
        actor = {action for owner, action in authz.OWNER_TIERS if owner == "actor"
                 and (owner, action) not in authz.CONSENT_PAIRS and action != "cancel_schedule"}
        self.assertEqual(actor, set(policy.ACTOR_QUESTIONS))
        self.assertEqual(policy.UNLISTED, "I cannot do that.")

    def test_an_unlisted_pair_has_the_tier_nothing_is_allowed_at(self):
        self.assertEqual(authz.owner_tier("actor", "made_up"), authz.NEVER)
        self.assertEqual(authz.owner_tier("forms", "run_plan"), authz.NEVER)
        self.assertEqual(policy.gate(authz.owner_tier("writer", "made_up"), read_only=False, dry_run=False), "block")

    def test_only_the_askers_read_the_owner_table_and_no_literal_tier_is_left_where_they_ask(self):
        readers, literals = set(), []
        for module, tree in _modules():
            if module == "authz":
                continue
            for scope, node in _scoped(tree):
                if isinstance(node, (ast.Name, ast.Attribute)) and (getattr(node, "id", "") in {"OWNER_TIERS",
                                                                                                 "owner_tier"}
                                                                    or getattr(node, "attr", "") in {"OWNER_TIERS",
                                                                                                     "owner_tier"}):
                    if not isinstance(getattr(node, "ctx", None), ast.Load):
                        continue
                    readers.add(f"{module}:{scope}")
                if module in {"forms", "writing", "ptt", "longtask", "actorschedules", "rewrite", "questions",
                              "phrases", "dictation", "sites", "consent"} and isinstance(
                        node, ast.Call) and isinstance(node.func, (ast.Attribute, ast.Name)):
                    called = node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id
                    tier = next((k.value for k in node.keywords if k.arg == "tier"), None)
                    if called == "grant" and len(node.args) >= 5:
                        tier = node.args[4]
                    if called == "confirm" and len(node.args) >= 4:
                        tier = node.args[3]
                    # RFC-01 A4–A6: the gateway's request and confirm carry the tier now.
                    if called in {"ask", "grant", "_ask_confirm", "confirm", "AuthorisationRequest"} and isinstance(
                            tier, ast.Constant):
                        literals.append(f"{module}:{scope}:{called}")
        self.assertEqual(readers - {"<module>"} - {r for r in readers if r.endswith(":<module>")}, READERS)
        self.assertEqual(literals, [])


def _scoped(tree: ast.Module):
    def walk(node, scope):
        for child in ast.iter_child_nodes(node):
            yield ".".join(scope) or "<module>", child
            named = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            yield from walk(child, scope + (child.name,) if named else scope)
    yield from walk(tree, ())


class FailClosedTests(unittest.TestCase):
    """C1 §7.2: an owner action the table does not list is refused in every mode before anything is asked or done."""

    def _ask(self, capability: str, table=None, **mode: bool):
        from tests.test_browse import BrowserDesk
        from tests.test_controls import _actor

        ran: list[str] = []
        actor = _actor(BrowserDesk(["GitHub"]), **mode)
        with mock.patch.object(authz, "OWNER_TIERS", MappingProxyType(table if table is not None else OWNER_TABLE)):
            asked = actor._ask_confirm("Say approve to go on, or reject.", lambda: ran.append("ran") or "Ran.",
                                       capability, {})
        return asked, ran, actor

    def test_an_unknown_actor_question_is_refused_in_every_mode_and_nothing_is_asked(self):
        for mode, said in (({}, "I cannot do that."), ({"read_only": True}, "read-only mode"),
                           ({"dry_run": True}, "dry run")):
            with self.subTest(mode=mode):
                asked, ran, actor = self._ask("made_up", **mode)
                self.assertIn(said, asked)
                self.assertIsNone(actor.confirm_ticket)
                self.assertIsNone(actor.approvals.waiting())
                self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
                self.assertEqual(ran, [])

    def test_a_classed_question_whose_pair_leaves_the_owner_table_is_refused_too(self):
        without = {pair: tier for pair, tier in OWNER_TABLE.items() if pair != ("actor", "lease")}
        asked, ran, actor = self._ask("lease", without)
        self.assertEqual((asked, ran, actor.confirm_ticket), ("I cannot do that.", [], None))
        # With the pair, the same question is asked at its table tier.
        asked, _ran, actor = self._ask("forget_tasks")
        self.assertEqual(asked, "Say approve to go on, or reject.")
        self.assertEqual(actor.approvals.waiting().tier, 3)

    def test_a_form_whose_pair_is_not_listed_is_neither_asked_nor_filled_nor_submitted(self):
        from tests.test_form_fill_target import FILL, _session

        for pair, words in ((("forms", "fill_form"), FILL), (("forms", "submit_form"), "submit")):
            with self.subTest(pair=pair):
                session, _current, writes, audit = _session()
                without = MappingProxyType({key: tier for key, tier in OWNER_TABLE.items() if key != pair})
                with mock.patch.object(authz, "OWNER_TIERS", without):
                    self.assertEqual(session.handle(words), "I cannot do that.")
                self.assertEqual((session.fill_ticket, session.submit_ticket, writes), (None, None, []))
                self.assertIsNone(session.approvals.waiting())
        # Listed, the fill is asked as before.
        session, _current, _writes, _audit = _session()
        self.assertIn("approve", session.handle(FILL).lower())
        self.assertEqual(session.approvals.waiting().tier, 2)

    def test_a_revision_whose_pair_is_not_listed_touches_no_editor_and_asks_nothing(self):
        from tests.test_revision import setup

        desk, wid, actor = setup()
        before = (desk.body[wid], list(desk.keys), list(desk.activated))
        without = MappingProxyType({key: tier for key, tier in OWNER_TABLE.items() if key != ("writer", "replace_text")})
        with mock.patch.object(authz, "OWNER_TIERS", without):
            said = actor.accept("proofread that")
        self.assertEqual(said, "I cannot do that.")
        self.assertEqual((desk.body[wid], desk.keys, desk.activated), before)
        self.assertIsNone(actor.approvals.waiting())

    def test_stop_and_halt_are_never_refused_even_with_no_owner_table(self):
        from tests.test_browse import BrowserDesk
        from tests.test_controls import _actor

        said = []
        for table in (OWNER_TABLE, {}):
            actor = _actor(BrowserDesk(["GitHub"]))
            with mock.patch.object(authz, "OWNER_TIERS", MappingProxyType(table)):
                said.append((actor.accept("stop"), actor.accept("cancel everything")))
        self.assertEqual(said[0], said[1])
        self.assertNotIn("I cannot do that.", said[1])


class OwnerPathTableTests(unittest.TestCase):
    """C1 §3.3, §7.1: every acting path outside the runtime, with the contract fields a capability states."""

    def test_the_table_holds_the_sixty_paths_with_well_formed_entries(self):
        self.assertEqual(len(PATHS), 60)
        capabilities = browser_capabilities()
        for name, path in PATHS.items():
            with self.subTest(path=name):
                self.assertTrue((SRC / f"{path.module}.py").is_file(), path.module)
                self.assertIn(path.category, CATEGORIES)
                self.assertIn(path.tier, range(4))
                self.assertLessEqual(path.effects, KINDS)
                self.assertIn(path.approval, APPROVALS)
                self.assertIn(path.reversible, {"yes", "partial", "no"})
                self.assertTrue(path.rollback == "" or path.rollback in PATHS or path.rollback in capabilities)
                self.assertTrue(path.audit in WRITERS or path.audit in _sites(), path.audit)
                if not path.effects:
                    self.assertEqual(path.reversible, "yes")

    def test_a_path_that_asks_names_its_owner_pair_at_the_table_s_tier(self):
        asked = {}
        for name, path in PATHS.items():
            with self.subTest(path=name):
                if path.approval == "question":
                    self.assertIsNotNone(path.asks)
                if path.asks is not None:
                    table = OWNER_TABLE.get(path.asks, HELD_PAIRS.get(path.asks))
                    self.assertEqual(path.tier, table, f"{name} asks {path.asks} at tier {table}")
                    asked[path.asks] = name
                if path.decides is not None:
                    # A pair that asks nothing is never above the path's tier.
                    self.assertLessEqual(OWNER_TABLE[path.decides], path.tier, name)
                    asked[path.decides] = name
        self.assertEqual(set(asked), set(OWNER_TABLE) | set(HELD_PAIRS), "every owner pair is asked by a path")

    def test_each_owner_pair_s_contract_is_its_asking_paths_own(self):
        # RFC-01 A6 (and A4, A5): the gateway's events carry the owner action's contract (authz.OWNER_CONTRACTS); it
        # is the one the paths that ask with the pair declare: their category, effects within theirs, and one of
        # their reversibilities.
        self.assertEqual(set(authz.OWNER_CONTRACTS), set(authz.OWNER_TIERS))
        for pair, (effects, category, reversible) in authz.OWNER_CONTRACTS.items():
            with self.subTest(pair=pair):
                asking = [path for path in PATHS.values() if pair in {path.asks, path.decides}]
                self.assertTrue(asking, pair)
                self.assertEqual({path.category for path in asking}, {category})
                self.assertLessEqual(effects, frozenset().union(*(path.effects for path in asking)))
                self.assertIn(reversible, {path.reversible for path in asking})

    def test_a_path_of_tier_2_or_more_that_asks_nothing_is_a_named_exception(self):
        found = {name for name, path in PATHS.items() if path.tier >= 2 and path.approval == "none"}
        self.assertEqual(found, set(EXCEPTIONS))

    def test_every_site_of_the_four_kinds_belongs_to_a_path_or_is_named(self):
        listed = {site for path in PATHS.values() for site in path.sites}
        listed |= {path.audit for path in PATHS.values()} - WRITERS
        unplaced = sorted(site for site in _sites() if site not in listed and site not in CAPABILITY_RUNS
                          and site not in NOT_A_PATH and site.split(":")[0] not in {RUNTIME_MODULE, BOUNDARY_MODULE})
        self.assertEqual(unplaced, [], "a new broker change, actor question, hand-written audit record or mode check "
                                       "outside voice_os.policy: give its path an entry in PATHS (or route it through "
                                       "the runtime)")
        gone = sorted((listed | CAPABILITY_RUNS | set(NOT_A_PATH)) - _sites())
        self.assertEqual(gone, [], "a listed site is gone: take it off so the table stays exact")


class EffectModuleRatchetTests(unittest.TestCase):
    """RFC-01's T5, brought forward by C1.3: a new module that presses keys, clicks, types or starts a process."""

    def test_the_modules_that_call_a_desktop_effect_are_the_pinned_ones(self):
        found = _desktop_modules()
        self.assertEqual((sorted(found - DESKTOP_MODULES), sorted(DESKTOP_MODULES - found)), ([], []),
                         "(new, gone): a new module that acts on the desktop needs review and an entry here")

    def test_the_modules_that_import_subprocess_are_the_pinned_ones(self):
        found = _subprocess_modules()
        self.assertEqual((sorted(found - SUBPROCESS_MODULES), sorted(SUBPROCESS_MODULES - found)), ([], []),
                         "(new, gone): a new module that starts processes needs review and an entry here")


if __name__ == "__main__":
    unittest.main()
