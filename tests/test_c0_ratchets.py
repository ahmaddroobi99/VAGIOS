"""Phase C, C0.x: today's policy and approval behaviour as exact tables, and the places that act or decide outside the
central policy as allowlists that may only shrink (docs/gios/phase-c/C0_BASELINE.md §2 and §4, main at d57e031).

No behaviour is changed here. A table test fails when the behaviour it pins changes; change the table only when that
change was meant (and say so in the batch's decisions entry). A ratchet fails in both directions: a new site outside its
allowlist fails (route it through the central place instead), and a site that is gone fails until it is taken off the
allowlist, so the list stays exact and each Phase C increment lowers it for good. Sites are counted with the AST over
src/voice_os/*.py, keyed "module:Class.function" (lambdas count in the function they are in), never by line number.
"""

from __future__ import annotations

import ast
import functools
import unittest
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

from voice_os import approvals, policy
from voice_os.registry import CAPABILITIES

SRC = Path(__file__).resolve().parents[1] / "src" / "voice_os"
MODES = frozenset({"read_only", "dry_run"})
# The central policy functions: a mode handed to one of them is that function's decision, not a check of its own.
POLICY_API = frozenset({"gate", "question_refusal", "persists", "keeps"})
# The Broker methods that change what waits for approval, or a lease.
BROKER_CHANGES = frozenset({"ask", "grant", "reject", "cancel", "open_lease", "use_lease", "end_lease", "heard"})

# ------------------------------------------------------------------------------------------------ pinned at d57e031

# The step gate is decided in one place.
GATE_CALLERS = {"runtime:Runtime._begin_step": 1}

# Calls that change the approval broker (C0_BASELINE §4: 26 in 7 modules). RFC-01 moves them behind one gateway.
BROKER_CALLS = {
    "actorschedules:ActorSchedules._fire:heard": 1,
    "engine:Engine._dispatch:cancel": 1,
    "forms:FormSession._arm_submit:ask": 1,
    "forms:FormSession._ask_fill:ask": 1,
    "forms:FormSession._drop_expired:reject": 1,
    "forms:FormSession.approve_fill:grant": 1,
    "forms:FormSession.clear:reject": 1,
    "forms:FormSession.confirm_submit:grant": 1,
    "forms:FormSession.confirm_submit:reject": 1,
    "panel:Panel._speak:heard": 1,
    "ptt:Actor._answer_confirm:grant": 1,
    "ptt:Actor._answer_confirm:reject": 2,
    "ptt:Actor._ask_confirm:ask": 1,
    "ptt:Actor._offer_fix_loop.job:end_lease": 1,
    "ptt:Actor._offer_fix_loop.job:open_lease": 1,
    "ptt:Actor._refuse:reject": 2,
    "ptt:Actor.halt:cancel": 1,
    "runtime:Runtime._begin_step:ask": 1,
    "runtime:Runtime._begin_step:use_lease": 1,
    "runtime:Runtime.approve:grant": 1,
    "runtime:Runtime.reject:reject": 1,
    "writing:Writer.approve_revision:grant": 1,
    "writing:Writer.propose_revision:ask": 1,
    "writing:Writer.reject_revision:reject": 1,
}

# Where a Broker is made: the actor's shared one, and the defaults of the parts it hands it to.
BROKERS_MADE = {
    "forms:FormSession.__init__": 1,
    "ptt:Actor.__init__": 1,
    "runtime:Runtime.__init__": 1,
    "writing:Writer.__init__": 1,
}

# Audit records: Runtime._log is the canonical writer; the others are written by hand (C0_BASELINE §4: 9).
AUDIT_LOG = "runtime:Runtime._log"
AUDIT_BY_HAND = {
    "actorschedules:ActorSchedules._drop": 1,
    "actorschedules:ActorSchedules._keep": 2,
    "actorschedules:ActorSchedules._record": 1,
    "forms:FormSession._log": 1,
    "ptt:Actor._accept": 2,
    "ptt:Actor._answer": 1,
    "ptt:Actor._logged": 1,
}

# Conditions that read the read-only or dry-run flag themselves, outside voice_os.policy (48 in 15 modules). Not
# counted: a mode handed to a POLICY_API function, plumbing (keyword arguments, attributes stored), and the "dry_run"
# field of a stored record (lifecycle_states reads data, not the session's mode).
MODE_CHECKS = {
    "__main__:main": 2,
    "actorschedules:ActorSchedules._cancel": 2,
    "actorschedules:ActorSchedules._offer": 2,
    "agents:run_open_agent": 1,
    "appcatalog:launch": 1,
    "apps:focus_or_launch": 1,
    "dictate:Dictator._refusal": 1,
    "dictate:Dictator.stop": 1,
    "dictation:FieldDictation._start_terminal": 2,
    "dictation:FieldDictation.start": 4,
    "dictation:FieldDictation.start_agent": 2,
    "engine:Engine.__init__": 1,
    "forms:FormSession._arm_submit": 2,
    "forms:FormSession._propose": 2,
    "forms:FormSession.approve_fill": 2,
    "forms:FormSession.confirm_submit": 2,
    "longtask:LongTasks.offer_forget": 2,
    "panel:Panel._hint": 1,
    "panel:Panel._insert_draft": 1,
    "ptt:Actor._accept": 3,
    "ptt:Actor._apply_notes": 2,
    "ptt:Actor._offer_fix_loop": 1,
    "runtime:Runtime._begin_step": 1,
    "runtime:Runtime.spec_for": 1,
    "sites:open_https": 1,
    "writing:Writer._replace_revision": 1,
    "writing:Writer.insert": 2,
    "writing:Writer.propose_revision": 1,
    "writing:Writer.read_back": 1,
    "writing:Writer.scratch": 2,
}

# Capabilities that can act (base tier >= 1, or a tier computed from the arguments) but are not verified by their
# effect: (base tier, verify_level). C0_BASELINE §4 counts the 24 of base tier >= 1; the 3 of base tier 0 are here
# because their tier_of can raise them.
NOT_EFFECT_VERIFIED = {
    "cli_answer": (0, "self_reported"),
    "click_control": (1, "delivered"),
    "click_hint": (1, "delivered"),
    "click_pointer": (1, "delivered"),
    "describe_screen": (1, "self_reported"),
    "explain_architecture": (1, "self_reported"),
    "explain_failures": (0, "self_reported"),
    "explain_file": (0, "self_reported"),
    "explain_with_claude": (2, "self_reported"),
    "find_on_page": (1, "self_reported"),
    "install_option": (3, "self_reported"),
    "key_action": (1, "delivered"),
    "menu_key": (1, "delivered"),
    "open_best": (1, "self_reported"),
    "open_file_here": (1, "self_reported"),
    "open_folder_for": (1, "self_reported"),
    "open_here": (1, "self_reported"),
    "open_option": (1, "self_reported"),
    "press_keys": (1, "delivered"),
    "propose_change": (1, "self_reported"),
    "propose_fix": (1, "self_reported"),
    "propose_tests": (1, "self_reported"),
    "scroll_pointer": (1, "delivered"),
    "search_here": (1, "self_reported"),
    "start_agent_job": (3, "delivered"),
    "start_agent_pipeline": (3, "delivered"),
    "use_option": (2, "self_reported"),
}

# Actions that are asked about but are not registered capabilities (the actor's own questions).
OUTSIDE_REGISTRY = frozenset(
    {"create_schedule", "forget_tasks", "lease", "resume_plan", "resume_task", "rewrite_draft", "run_plan"}
)

# ------------------------------------------------------------------------------------------------- the AST counts


def _walk(node: ast.AST, scope: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], ast.AST]]:
    """Every node under ``node``, with the names of the classes and functions it is in."""
    for child in ast.iter_child_nodes(node):
        yield scope, child
        named = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        yield from _walk(child, scope + (child.name,) if named else scope)


@functools.cache
def _nodes() -> tuple[tuple[str, str, ast.AST], ...]:
    """Every node of src/voice_os/*.py as (module, "Class.function" or "<module>", node), parsed and walked once."""
    found: list[tuple[str, str, ast.AST]] = []
    for path in sorted(SRC.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        found.extend((path.stem, ".".join(scope) or "<module>", node) for scope, node in _walk(tree))
    return tuple(found)


def _named(node: ast.AST, names: frozenset[str]) -> bool:
    return (isinstance(node, ast.Name) and node.id in names) or (isinstance(node, ast.Attribute) and node.attr in names)


def _reads_mode(node: ast.AST) -> bool:
    """``node`` reads the session's mode itself (``x.read_only``, ``dry_run``, ``getattr(x, "dry_run", …)``), outside
    any call to a central policy function."""
    if isinstance(node, ast.Call) and _named(node.func, POLICY_API):
        return False
    if _named(node, MODES):
        return True
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr"
            and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and node.args[1].value in MODES):
        return True
    return any(_reads_mode(child) for child in ast.iter_child_nodes(node))


def _conditions(node: ast.AST) -> Iterator[ast.expr]:
    """The conditions ``node`` decides on: if/while/assert and conditional-expression tests, comprehension filters,
    and a boolean expression returned or assigned."""
    if isinstance(node, (ast.If, ast.IfExp, ast.While, ast.Assert)):
        yield node.test
    elif isinstance(node, ast.comprehension):
        yield from node.ifs
    elif isinstance(node, (ast.Return, ast.Assign, ast.AnnAssign)) and isinstance(
        node.value, (ast.BoolOp, ast.UnaryOp, ast.Compare)
    ):
        yield node.value


def _count(found: Callable[[str, ast.AST], list[str]]) -> Counter[str]:
    """How many times ``found`` names something, keyed "module:Class.function" plus what it names."""
    counted: Counter[str] = Counter()
    for module, scope, node in _nodes():
        for what in found(module, node):
            counted[":".join(part for part in (module, scope, what) if part)] += 1
    return counted


def _gate_calls(_module: str, node: ast.AST) -> list[str]:
    if not isinstance(node, ast.Call):
        return []
    func = node.func
    direct = isinstance(func, ast.Name) and func.id == "gate"
    through = isinstance(func, ast.Attribute) and func.attr == "gate" and _named(func.value, frozenset({"policy"}))
    return [""] if direct or through else []


def _broker_calls(_module: str, node: ast.AST) -> list[str]:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in BROKER_CHANGES:
        if _named(node.func.value, frozenset({"approvals", "broker"})):
            return [node.func.attr]
    return []


def _brokers_made(module: str, node: ast.AST) -> list[str]:
    return [""] if module != "approvals" and isinstance(node, ast.Call) and _named(node.func, frozenset({"Broker"})) else []


def _audit_writes(module: str, node: ast.AST) -> list[str]:
    if module == "audit" or not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
        return []
    return [""] if node.func.attr == "append" and _named(node.func.value, frozenset({"audit"})) else []


def _mode_checks(module: str, node: ast.AST) -> list[str]:
    if module == "policy":
        return []
    return ["" for condition in _conditions(node) if _reads_mode(condition)]


# ------------------------------------------------------------------------------------------------------- the tests

PLAIN, READ_ONLY, DRY_RUN, BOTH = (False, False), (True, False), (False, True), (True, True)
READ_ONLY_REFUSAL = "I am in read-only mode, so I changed nothing and did not ask."
DRY_RUN_REFUSAL = "This is a dry run, so I changed nothing and did not ask."


class PolicyTableTests(unittest.TestCase):
    """C0_BASELINE §2.1 and §2.2: what the step gate and the actor's questions decide, cell by cell."""

    def test_the_step_gate_decides_every_tier_mode_and_stores_cell_as_at_the_baseline(self):
        # tier: (ordinary, read-only, dry run, both).
        table = {
            False: {
                0: ("allow", "allow", "preview", "preview"),
                1: ("allow", "block", "preview", "preview"),
                2: ("confirm", "block", "preview", "preview"),
                3: ("confirm_echo", "block", "preview", "preview"),
                4: ("block", "block", "block", "block"),
                5: ("block", "block", "block", "block"),
            },
            True: {
                0: ("allow", "block", "preview", "preview"),
                1: ("allow", "block", "preview", "preview"),
                2: ("confirm", "block", "preview", "preview"),
                3: ("confirm_echo", "block", "preview", "preview"),
                4: ("block", "block", "block", "block"),
                5: ("block", "block", "block", "block"),
            },
        }
        for stores, rows in table.items():
            for tier, decisions in rows.items():
                for (read_only, dry_run), decision in zip((PLAIN, READ_ONLY, DRY_RUN, BOTH), decisions, strict=True):
                    with self.subTest(tier=tier, read_only=read_only, dry_run=dry_run, stores=stores):
                        self.assertEqual(policy.gate(tier, read_only=read_only, dry_run=dry_run, stores=stores),
                                         decision)

    def test_only_an_ordinary_session_keeps_changes(self):
        for (read_only, dry_run), kept in zip((PLAIN, READ_ONLY, DRY_RUN, BOTH), (True, False, False, False),
                                              strict=True):
            with self.subTest(read_only=read_only, dry_run=dry_run):
                self.assertIs(policy.persists(read_only=read_only, dry_run=dry_run), kept)
                self.assertIs(policy.keeps(SimpleNamespace(read_only=read_only, dry_run=dry_run)), kept)
        self.assertIs(policy.keeps(object()), True)

    def test_the_audit_sinks_are_the_three_trail_files(self):
        self.assertEqual(policy.AUDIT_SINKS, ("audit.jsonl", "approvals.jsonl", "approvals.old.jsonl"))

    def test_the_actor_questions_and_their_classes_are_as_at_the_baseline(self):
        self.assertEqual(policy.ACTOR_QUESTIONS, {
            "forget_tasks": policy.EFFECT, "create_schedule": policy.EFFECT, "lease": policy.EFFECT,
            "resume_task": policy.EFFECT, "run_plan": policy.DELEGATED, "resume_plan": policy.DELEGATED,
            "rewrite_draft": policy.EFFECT,
        })
        self.assertEqual((policy.EFFECT, policy.DELEGATED), ("effect", "delegated"))

    def test_a_question_is_refused_by_its_class_and_mode_and_an_unknown_one_by_default(self):
        names = [*policy.ACTOR_QUESTIONS, "no_such_question"]
        for name in names:
            effect = policy.ACTOR_QUESTIONS.get(name) != policy.DELEGATED
            expected = {
                PLAIN: "",
                READ_ONLY: READ_ONLY_REFUSAL if effect else "",
                DRY_RUN: DRY_RUN_REFUSAL if effect else "",
                BOTH: READ_ONLY_REFUSAL if effect else "",
            }
            for (read_only, dry_run), said in expected.items():
                with self.subTest(question=name, read_only=read_only, dry_run=dry_run):
                    self.assertEqual(policy.question_refusal(name, read_only=read_only, dry_run=dry_run), said)


class ApprovalConstantTests(unittest.TestCase):
    """C0_BASELINE §2.3: the words, the lease's reach and the trail limit. The broker's rules (one request, spent once,
    bound to the digest, expiry, supersede, Stop) are pinned in tests/test_approvals.py."""

    def test_the_words_that_grant_each_tier(self):
        self.assertEqual(approvals.PHRASES, {2: frozenset({"approve", "approve step"}),
                                             3: frozenset({"approve submit"})})
        for tier in (0, 1, 4, 5):
            with self.subTest(tier=tier), self.assertRaises(ValueError):
                approvals.Broker().ask("c0", capability="x", arguments={}, tier=tier, summary="x", seconds=1.0)

    def test_what_a_lease_may_cover_and_how_long_the_trail_grows(self):
        self.assertEqual(approvals.LEASABLE, frozenset({"run_tests", "apply_change", "undo_change"}))
        self.assertEqual(approvals.TRAIL_LIMIT, 256_000)
        self.assertEqual((approvals.GONE, approvals.EXPIRED, approvals.PHRASE, approvals.CHANGED),
                         ("gone", "expired", "phrase", "changed"))


class RatchetTests(unittest.TestCase):
    """C0_BASELINE §4: the places outside the central policy, each an allowlist that may only shrink."""

    def assertRatchet(self, found: Counter[str], allowed: dict[str, int], what: str, instead: str) -> None:
        added = found - Counter(allowed)
        gone = Counter(allowed) - found
        self.assertFalse(added, f"new {what} outside the allowlist: {dict(added)}; {instead}")
        self.assertFalse(gone, f"{what} gone or fewer: {dict(gone)}; lower the allowlist in this file so it stays "
                               "exact")

    def test_the_step_gate_is_called_only_where_it_is_today(self):
        self.assertRatchet(_count(_gate_calls), GATE_CALLERS, "call of policy.gate",
                           "a step reaches the gate through Runtime._begin_step")

    def test_the_approval_broker_is_changed_only_where_it_is_today(self):
        found = _count(_broker_calls)
        self.assertEqual(sum(BROKER_CALLS.values()), 26)
        self.assertRatchet(found, BROKER_CALLS, "change of the approval broker",
                           "ask, grant, reject and leases go through an existing site until RFC-01's gateway")

    def test_brokers_are_made_only_where_they_are_today(self):
        self.assertRatchet(_count(_brokers_made), BROKERS_MADE, "Broker made",
                           "hand the actor's broker on instead of making another one")

    def test_audit_records_are_written_by_hand_only_where_they_are_today(self):
        found = _count(_audit_writes)
        self.assertEqual(found[AUDIT_LOG], 1, "Runtime._log writes the step records")
        del found[AUDIT_LOG]
        self.assertEqual(sum(AUDIT_BY_HAND.values()), 9)
        self.assertRatchet(found, AUDIT_BY_HAND, "audit record written outside Runtime._log",
                           "write it through Runtime._log (D1: one audit-writing interface)")

    def test_the_mode_is_checked_outside_the_policy_only_where_it_is_today(self):
        found = _count(_mode_checks)
        self.assertEqual(sum(MODE_CHECKS.values()), 48)
        self.assertRatchet(found, MODE_CHECKS, "read-only or dry-run check outside voice_os.policy",
                           "decide it in voice_os.policy (gate, question_refusal, persists, keeps) and use that")

    def test_capabilities_that_act_without_an_effect_check_are_only_the_known_ones(self):
        found = {name: (capability.tier, capability.verify_level) for name, capability in CAPABILITIES.items()
                 if (capability.tier >= 1 or capability.tier_of is not None) and capability.verify_level != "effect"}
        added = {name: found[name] for name in found.keys() - NOT_EFFECT_VERIFIED.keys()}
        changed = {name: (NOT_EFFECT_VERIFIED[name], found[name]) for name in found.keys() & NOT_EFFECT_VERIFIED.keys()
                   if found[name] != NOT_EFFECT_VERIFIED[name]}
        gone = sorted(NOT_EFFECT_VERIFIED.keys() - found.keys())
        self.assertFalse(added, f"new capabilities that act without an effect check: {added}; give them an effect "
                                "check (verify_level 'effect')")
        self.assertFalse(changed, f"tier or check changed (was, now): {changed}; update the pin only if meant")
        self.assertFalse(gone, f"no longer in the list: {gone}; lower NOT_EFFECT_VERIFIED so it stays exact")
        self.assertEqual(sum(1 for tier, _level in NOT_EFFECT_VERIFIED.values() if tier >= 1), 24)

    def test_the_actions_asked_about_outside_the_registry_are_only_the_known_ones(self):
        found = frozenset(policy.ACTOR_QUESTIONS) - frozenset(CAPABILITIES)
        self.assertEqual(found, OUTSIDE_REGISTRY, "an actor question outside the registry was added or removed")


if __name__ == "__main__":
    unittest.main()
