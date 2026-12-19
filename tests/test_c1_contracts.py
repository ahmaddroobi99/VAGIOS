"""C1 (docs/gios/phase-c/C1_ACTION_REGISTRY.md §4.4, §6, §7): every action contract checked against the rules that
decide for it, and today's decisions pinned so that declaring the contracts changes none of them.

- The leaf: voice_os.authz imports the standard library only (ADR-0005), and each effect kind has a producer.
- Contracts: every capability of the runtime's table states ``effects``, ``category``, ``rollback`` and
  ``reversible`` (no default: voice_os.contracts); the three kinds that bear on a decision (memory, signal, cloud_send)
  and the actions that cannot be undone are pinned by name, so a capability that starts or stops declaring one is a
  reviewed change; a rollback names a registered capability.
- Decisions: the step gate's decision for every capability in the four modes at its base tier (DECISIONS: the
  capability count × 4 table of C1 §7.4, at 0733483), and the tier each capability whose tier rises at run time reaches
  over golden arguments (GOLDEN_TIERS, RFC-01's I-A5 extended to the registry: a new tier needs a reviewed change, and
  no tier may fall).
- Hands-free: handsfree.direct's lists against the declared effects, in both directions; each difference is a named
  exception with its reason (EXCEPTIONS), and the phrases that act without her name are the pinned list
  (tests/fixtures/direct-phrases.txt).
- Audit: each record Runtime._log writes for a registered capability's step carries the contract keys (effects,
  category, reversible, rollback, contract_schema, and step_tier once the step's tier is computed), others keep
  today's keys, no contract key holds the person's words, and the audit readers (recall,
  classify, supervise, "what failed") read a file written before C1 and one written after alike.

A table here changes only with the behaviour it pins, named in the batch's decisions entry. Fakes only: nothing runs on
the desktop.

Adding a capability: give it ``effects``, ``category``, ``rollback`` and ``reversible`` (voice_os.authz says what
each means), then add its row to DECISIONS (the failure message gives it), and, when its tier is computed from its
arguments, golden arguments to GOLDEN_TIERS.
"""

from __future__ import annotations

import ast
import hashlib
import json
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from voice_os import authz, policy
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.commands import RUN_COMMAND
from voice_os.contracts import Capability, classify, result_from_records
from voice_os.controls import CLICK
from voice_os.handsfree import _CHANGES_DATA, _CHANGES_DATA_ACTIONS, _CLICKS, _TIER_FROM_WORDS, direct
from voice_os.installcap import browser_capabilities
from voice_os.parse import command_phrases, strip_aios
from voice_os.recall import recent_actions
from voice_os.registry import tier_for
from voice_os.runtime import Runtime, plan
from voice_os.supervise import Supervisor
from voice_os.task import Step, Task
from tests.test_m1 import Desk

ROOT = Path(__file__).resolve().parents[1]
DIRECT_PHRASES = ROOT / "tests" / "fixtures" / "direct-phrases.txt"
# The four modes, in the order of each DECISIONS string: ordinary, read-only, dry run, both.
MODES = ((False, False), (True, False), (False, True), (True, True))
CODE = {"allow": "a", "preview": "p", "block": "b", "confirm": "c", "confirm_echo": "e"}
DECIDING = frozenset({"memory", "signal", "cloud_send"})

# ------------------------------------------------------------------------------------------------ pinned at 0733483

KINDS = frozenset({"keys", "pointer", "type", "clipboard", "spawn", "signal", "file_write", "cloud_send", "memory",
                   "network", "schedule"})
SCHEMA = 2
CATEGORY_NAMES = frozenset({"desktop-app-control", "browser-navigation", "browser-interaction", "filesystem",
                            "clipboard", "email-communication", "search-information", "persistent-memory",
                            "agent-orchestration", "system-configuration", "approval-cancellation", "recovery-rollback"})
# What cannot be undone (reversible "no"): a click or a key whose effect is the app's, a closed window or a stopped
# app, a sent message or form, a forgotten memory, a cancelled job, the test code run.
IRREVERSIBLE = frozenset({
    "cancel_agent_job", "cancel_agent_pipeline", "clear_task_context", "click_control", "click_hint", "click_pointer",
    "close_window", "copy_selection", "correct_wrong_memory", "discard_change", "explain_with_claude",
    "force_stop_app", "forget_context", "forget_last", "forget_project_context", "press_keys", "run_tests",
    "send_message", "submit_form",
    # 2026-12-19: the computer's shutdown, restart and log out (voice_os.power); nothing brings the session back.
    "power_off",
})
# What Voice OS keeps about the person: exactly the six that were Capability.stores before C1.1.
MEMORY = frozenset({"clear_task_context", "correct_remembered_place", "correct_wrong_memory", "forget_context",
                    "forget_last", "forget_project_context"})
# A signal to a process the action did not start.
SIGNAL = frozenset({"cancel_agent_job", "cancel_agent_pipeline", "force_stop_app", "restart_app", "stop_app"})
# Content that may go to a model provider: the routed seven (registry.ROUTED), the I-1 six (cloudsend.SENDS), the
# Claude API, the read-only coding agents and the chat sites send_message types into.
CLOUD_SEND = frozenset({
    "choose_option", "describe_screen", "explain_architecture", "explain_failures", "explain_file",
    "explain_with_claude", "find_folder", "open_best", "open_folder_for", "propose_change", "propose_fix",
    "propose_tests", "send_message", "start_agent_job", "start_agent_pipeline", "summarize_it", "summarize_page",
})

# Differences between the declared effects and handsfree.direct's lists (C1 §4.4), each with its reason. I-1's fix
# removed the four that were here at 8fbc3bb (choose_option, open_best, find_folder, open_folder_for: their tier is now
# bound at run time). Each stays until its fix or Ahmad's decision removes it, and the test fails when it is no longer a
# difference, so it is taken off.
EXCEPTIONS = {
    "copy_selection": "standing exception (C1 §4.4, §9): it replaces the clipboard, which the clipboard kind cannot "
                      "tell from a passing use (most typing pastes and puts the clipboard back); excluded by name until "
                      "Ahmad decides it",
    "discard_change": "I-8 (C1 §5.3) is fixed (2026-11-26): it asks first, tier 2. It stays on hands-free's list while "
                      "what it declares, file_write (a history line), is not a deciding effect, which is the "
                      "difference this table records; it needs her name as before",
    "page_control close_tab": "a per-action rule (_CHANGES_DATA_ACTIONS): closing a tab can close the window and "
                              "loses the page; page_control's other actions act without the name",
}

DECISIONS = {
    # I-8 (C1 §5.3, fixed 2026-11-26): the five memory forgets ask first, so ordinary mode is "c" where it was "a"
    # (clear_task_context, correct_wrong_memory, forget_context, forget_last, forget_project_context: "abpp" until then).
    # discard_change asks first too, and its tier now blocks it in read-only mode ("aapp" until then).
    # feat/aios-general-os: the console, editor-extension and desktop-settings packs, reviewed at integration.
    "open_console": "abpp", "list_editor_extensions": "aapp", "describe_editor_extension": "aapp",
    "editor_extension_settings": "aapp", "editor_extension_commands": "aapp", "read_editor_setting": "aapp",
    "open_extension_page": "abpp", "open_editor_settings": "abpp", "set_editor_setting": "cbpp",
    "undo_editor_setting": "cbpp", "list_os_settings": "aapp", "read_os_setting": "aapp", "set_os_setting": "cbpp",
    "undo_os_setting": "cbpp",
    # 2026-12-19 (Ahmad: "AIOS, shut down" asks first): the computer's power, tier 2 with the spawn effect.
    "power_off": "cbpp",
    "agent_answer": "aapp", "agent_board": "aapp", "app_status": "aapp", "apply_change": "cbpp",
    "cancel_agent_job": "abpp", "cancel_agent_pipeline": "abpp", "choose_option": "aapp",
    "clear_task_context": "cbpp", "cli_answer": "aapp", "click_control": "abpp", "click_hint": "abpp",
    "click_pointer": "abpp", "close_window": "cbpp", "compare_agent_answers": "aapp", "copy_selection": "abpp",
    "correct_remembered_place": "abpp", "correct_wrong_memory": "cbpp", "create_file": "abpp",
    "create_folder": "abpp", "describe_screen": "abpp", "discard_change": "cbpp", "explain_architecture": "abpp",
    "explain_failures": "aapp", "explain_file": "aapp", "export_task_history": "abpp", "explain_project": "aapp", "explain_with_claude": "cbpp",
    "file_changes": "aapp", "find_folder": "aapp", "find_home_file": "aapp", "find_in_files": "aapp",
    "find_on_page": "abpp", "find_repository": "abpp", "focus_application": "abpp", "force_stop_app": "ebpp",
    "forget_context": "cbpp", "forget_last": "cbpp", "forget_project_context": "cbpp", "hide_details": "aapp",
    "hide_hints": "aapp", "inspect_active_window": "aapp", "install_extension": "ebpp", "install_option": "ebpp",
    "key_action": "abpp", "latest_file": "aapp", "launch_application": "abpp", "list_controls": "aapp",
    "list_desktop": "aapp", "list_files": "aapp", "list_first_results": "aapp", "list_here": "aapp",
    "list_key_actions": "aapp", "list_results": "aapp", "list_subfolders": "aapp", "list_windows": "aapp",
    "locate_control": "aapp", "main_file": "aapp", "media_control": "abpp", "media_seek": "abpp",
    "media_status": "aapp", "menu_key": "abpp", "move_back": "cbpp", "move_download": "cbpp", "move_files": "cbpp",
    "move_pointer": "abpp", "nudge_pointer": "abpp", "open_again": "abpp", "open_best": "abpp",
    "open_coding_agent": "abpp", "open_desktop_folder": "abpp", "open_file": "abpp", "open_file_here": "abpp",
    "open_folder": "abpp", "open_folder_for": "abpp", "open_here": "abpp", "open_installed_app": "abpp",
    "open_library": "abpp", "open_option": "abpp", "open_own_repositories": "abpp", "open_own_repository": "abpp",
    "open_project": "abpp", "open_readme": "abpp", "open_repository": "abpp", "open_section": "abpp",
    "open_site": "abpp", "open_web_place": "abpp", "organize_files": "cbpp", "page_control": "abpp",
    "pick_result": "abpp", "pipeline_answer": "aapp", "plan_change": "aapp", "press_keys": "abpp",
    "project_changes": "aapp", "project_summary": "abpp", "project_tech": "aapp", "propose_change": "abpp",
    "propose_fix": "abpp", "propose_tests": "abpp", "read_document": "aapp", "read_explorer": "aapp",
    "read_options": "aapp", "read_page": "aapp", "read_report": "aapp", "read_selection": "aapp",
    "read_status_bar": "aapp", "read_window_tabs": "aapp", "recall_activity": "aapp", "recall_context": "aapp",
    "recent_downloads": "aapp", "rename_files": "cbpp", "restart_app": "cbpp", "run_command": "aapp",
    "run_tests": "cbpp", "save_report": "abpp", "save_summary_file": "cbpp", "screen_report": "aapp",
    "scroll_pointer": "abpp", "search_approved_files": "aapp", "search_docs": "abpp", "search_github": "abpp",
    "search_here": "abpp", "search_maps": "abpp", "search_research": "abpp", "search_site": "abpp",
    "search_web": "abpp", "search_web_site": "abpp", "send_message": "ebpp", "set_volume": "abpp",
    "show_change": "aapp", "show_details": "aapp", "show_hints": "aapp", "start_agent_job": "ebpp",
    "start_agent_pipeline": "ebpp", "stop_app": "cbpp", "submit_form": "ebpp", "summarize_it": "aapp",
    "summarize_page": "aapp", "switch_tab": "abpp", "system_status": "aapp", "test_results": "aapp",
    "theme_status": "aapp", "undo_change": "cbpp", "undo_files": "cbpp", "use_option": "cbpp",
    "volume_status": "aapp", "where_am_i": "aapp", "window_control": "abpp",
}
GOLDEN_TIERS = {
    "choose_option": (
        ({"want": "robots", "route": "local", "sends": "words"}, 0, "aapp"),
        ({"want": "robots", "route": "openrouter/test-model", "sends": "words"}, 2, "cbpp"),
    ),
    "cli_answer": (
        ({"line": "nproc"}, 0, "aapp"),
        ({"line": "git branch --show-current"}, 0, "aapp"),
        ({"line": "rm -rf x"}, 4, "bbbb"),
    ),
    "click_control": (
        # I-3 (feat/aios-general-os): clicking Close asks, as alt+f4 does; raised from 1, never lowered.
        ({"label": "close"}, 2, "cbpp"),
        ({"label": "next", "context": "", "control": ""}, 1, "abpp"),
        ({"label": "save", "context": "dialog"}, 2, "cbpp"),
        ({"label": "accept"}, 3, "ebpp"),
        ({"label": "next", "control": "Delete"}, 3, "ebpp"),
    ),
    "click_hint": (
        ({"label": "-"}, 1, "abpp"),
        ({"label": "next"}, 1, "abpp"),
        ({"label": "ok … in a dialog"}, 2, "cbpp"),
        ({"label": "accept"}, 3, "ebpp"),
    ),
    "click_pointer": (
        ({"button": "right", "mode": ""}, 1, "abpp"),
        ({"button": "left", "mode": "word"}, 1, "abpp"),
        ({"button": "double", "mode": ""}, 2, "cbpp"),
        ({"button": "left", "mode": ""}, 3, "ebpp"),
        ({"button": "middle", "mode": ""}, 4, "bbbb"),
    ),
    "describe_screen": (
        ({"route": "local"}, 1, "abpp"),
        ({"route": "openrouter/test-model"}, 2, "cbpp"),
    ),
    "explain_architecture": (
        ({"route": "local"}, 1, "abpp"),
        ({"route": "openrouter/test-model"}, 2, "cbpp"),
    ),
    "explain_failures": (
        ({"route": "local"}, 0, "aapp"),
        ({"route": "openrouter/test-model"}, 2, "cbpp"),
    ),
    "explain_file": (
        ({"route": "local"}, 0, "aapp"),
        ({"route": "openrouter/test-model"}, 2, "cbpp"),
    ),
    "find_folder": (
        ({"want": "robots", "route": "local", "sends": "words"}, 0, "aapp"),
        ({"want": "robots", "route": "openrouter/test-model", "sends": "words"}, 2, "cbpp"),
    ),
    "key_action": (
        ({"action": "command_palette"}, 1, "abpp"),
        ({"action": "save"}, 2, "cbpp"),
        ({"action": "no_such_action"}, 4, "bbbb"),
    ),
    "page_control": (
        # I-3 (feat/aios-general-os): closing a tab presses ctrl+w, as "close the window" asks; the rest stay tier 1.
        ({"action": "next_tab"}, 1, "abpp"),
        ({"action": "close_tab"}, 2, "cbpp"),
    ),
    "open_best": (
        ({"want": "robots", "route": "local", "sends": "words"}, 1, "abpp"),
        ({"want": "robots", "route": "openrouter/test-model", "sends": "words"}, 2, "cbpp"),
    ),
    "open_folder_for": (
        ({"want": "robots", "route": "local", "sends": "words"}, 1, "abpp"),
        ({"want": "robots", "route": "openrouter/test-model", "sends": "words"}, 2, "cbpp"),
    ),
    "open_option": (
        ({"kind": "file", "name": "x"}, 1, "abpp"),
        ({"kind": "result", "name": "x"}, 1, "abpp"),
        ({"kind": "", "name": "Settings"}, 2, "cbpp"),
        ({"kind": "", "name": "Delete all"}, 3, "ebpp"),
    ),
    "pick_result": (
        ({"destination": "https://example.com/page"}, 1, "abpp"),
        ({"destination": "https://example.com/app.deb"}, 3, "ebpp"),
        ({"destination": "example.com › releases › app.deb"}, 3, "ebpp"),
    ),
    "press_keys": (
        ({"keys": "ctrl+shift+p"}, 1, "abpp"),
        ({"keys": "ctrl+s"}, 2, "cbpp"),
        ({"keys": "bogus key"}, 4, "bbbb"),
    ),
    "propose_change": (
        ({"route": "local"}, 1, "abpp"),
        ({"route": "openrouter/test-model"}, 2, "cbpp"),
    ),
    "propose_fix": (
        ({"route": "local"}, 1, "abpp"),
        ({"route": "openrouter/test-model"}, 2, "cbpp"),
    ),
    "propose_tests": (
        ({"route": "local"}, 1, "abpp"),
        ({"route": "openrouter/test-model"}, 2, "cbpp"),
    ),
    "run_command": (
        ({"line": "git status"}, 0, "aapp"),
        ({"line": "git fetch"}, 1, "abpp"),
        ({"line": "pytest"}, 2, "cbpp"),
        ({"line": "rm -rf x"}, 4, "bbbb"),
    ),
    "summarize_it": (
        ({"route": "local", "sends": "page"}, 0, "aapp"),
        ({"route": "openrouter/test-model", "sends": "page"}, 2, "cbpp"),
    ),
    "summarize_page": (
        ({"route": "local", "sends": "page"}, 0, "aapp"),
        ({"route": "openrouter/test-model", "sends": "page"}, 2, "cbpp"),
    ),
    "undo_change": (
        ({"removes": ""}, 2, "cbpp"),
        ({"removes": "a.py"}, 3, "ebpp"),
    ),
}

# ------------------------------------------------------------------------------------------------------- helpers


def _table() -> dict[str, Capability]:
    return browser_capabilities()


def _decisions(capability: Capability, tier: int) -> str:
    """The step gate's four decisions for ``capability`` at ``tier``, as Runtime._begin_step asks for them."""
    keeps = "memory" in capability.effects
    return "".join(CODE[policy.gate(tier, read_only=read_only, dry_run=dry_run, stores=keeps)]
                   for read_only, dry_run in MODES)


def _rising(table: dict[str, Capability]) -> frozenset[str]:
    """Capabilities whose tier is computed from their arguments: tier_of, or registry.tier_for's own rule."""
    return frozenset(name for name, capability in table.items()
                     if capability.tier_of is not None or name in {CLICK, RUN_COMMAND})


def _bound_at_run_time(name: str, capability: Capability) -> bool:
    """handsfree.direct's rule: a tier decided from arguments bound when the step starts, keys said excepted."""
    bound = capability.bind is not None or bool(capability.bound_arguments)
    return capability.tier_of is not None and bound and name not in _TIER_FROM_WORDS


def _direct_phrases() -> list[str]:
    return [phrase for phrase in sorted(set(command_phrases())) if direct(phrase)]


def _step(capability: str, arguments: dict[str, str] | None = None) -> Step:
    return Step(id=f"{capability}-1", capability=capability, arguments=dict(arguments or {}), expects="checked",
                timeout_s=2, retry_limit=0, idempotent=True, recovery="Stop.", on_cancel="Stop.")


# ------------------------------------------------------------------------------------------------------- the tests


class LeafTests(unittest.TestCase):
    def test_authz_imports_the_standard_library_only(self):
        tree = ast.parse(Path(authz.__file__).read_text(encoding="utf-8"))
        imported = [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
        imported += [node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        self.assertFalse([name for name in imported if name.split(".")[0] == "voice_os" or not name], imported)

    def test_the_kinds_and_the_schema_are_the_pinned_ones(self):
        self.assertEqual(authz.EFFECT_KINDS, KINDS)
        self.assertEqual(authz.CONTRACT_SCHEMA, SCHEMA)

    def test_every_kind_has_a_capability_that_produces_it(self):
        # ADR-0001: a member nothing produces is not added (settings waits for one: RFC-01 §11). ``schedule`` joined
        # with RFC-01 A6: the actor's schedule questions produce it (authz.OWNER_CONTRACTS), no capability does.
        produced = frozenset().union(*(capability.effects for capability in _table().values()))
        self.assertEqual(produced, KINDS - {"schedule"})
        owned = frozenset().union(*(effects for effects, _category, _reversible in authz.OWNER_CONTRACTS.values()))
        self.assertEqual(produced | owned, KINDS)
        self.assertIn("schedule", owned)


class ContractTests(unittest.TestCase):
    def test_every_capability_states_its_effects_from_the_closed_set(self):
        for name, capability in _table().items():
            with self.subTest(capability=name):
                self.assertIsInstance(capability.effects, frozenset)
                self.assertLessEqual(capability.effects, KINDS)

    def test_the_kinds_that_bear_on_a_decision_are_declared_by_the_pinned_capabilities(self):
        table = _table()
        for kind, pinned in (("memory", MEMORY), ("signal", SIGNAL), ("cloud_send", CLOUD_SEND)):
            with self.subTest(kind=kind):
                found = frozenset(name for name, capability in table.items() if kind in capability.effects)
                self.assertEqual(found, pinned, f"{kind}: added {sorted(found - pinned)}, gone {sorted(pinned - found)};"
                                                " a reviewed change names it in the decisions entry")

    def test_the_routed_and_the_disclosed_sends_declare_cloud_send(self):
        from voice_os.cloudsend import SENDS
        from voice_os.registry import ROUTED

        self.assertLessEqual(set(ROUTED) | set(SENDS), CLOUD_SEND)

    def test_clicks_declare_the_pointer_and_keys_said_declare_keys(self):
        table = _table()
        for name in _CLICKS:
            with self.subTest(capability=name):
                self.assertIn("pointer", table[name].effects)
        # What a key does inside the app (Ctrl+C copies, Ctrl+W closes) is the app's doing; the tier comes from the
        # keys said (handsfree._TIER_FROM_WORDS, keyactions).
        for name in _TIER_FROM_WORDS:
            with self.subTest(capability=name):
                self.assertIn("keys", table[name].effects)


class UndoContractTests(unittest.TestCase):
    """C1.2: the category, the reversibility and the rollback of every capability."""

    def test_every_capability_states_a_category_a_reversibility_and_a_registered_rollback(self):
        table = _table()
        for name, capability in table.items():
            with self.subTest(capability=name):
                self.assertIn(capability.category, CATEGORY_NAMES)
                self.assertIn(capability.reversible, {"yes", "partial", "no"})
                self.assertTrue(capability.rollback == "" or capability.rollback in table, capability.rollback)

    def test_the_categories_are_the_pinned_twelve_and_each_has_a_capability(self):
        self.assertEqual(authz.CATEGORIES, CATEGORY_NAMES)
        self.assertEqual(authz.REVERSIBLE, frozenset({"yes", "partial", "no"}))
        self.assertEqual(frozenset(capability.category for capability in _table().values()), CATEGORY_NAMES)

    def test_what_cannot_be_undone_is_the_pinned_set(self):
        found = frozenset(name for name, capability in _table().items() if capability.reversible == "no")
        self.assertEqual(found, IRREVERSIBLE, f"added {sorted(found - IRREVERSIBLE)}, gone {sorted(IRREVERSIBLE - found)}")

    def test_what_may_be_sent_away_is_not_wholly_undone(self):
        # Content a model provider was sent, or a request that left the machine, cannot be taken back.
        for name, capability in _table().items():
            if "cloud_send" in capability.effects:
                with self.subTest(capability=name):
                    self.assertNotEqual(capability.reversible, "yes")


class DecisionTableTests(unittest.TestCase):
    """C1 §7.4: the decision for every capability and the four modes is today's."""

    def test_every_capability_decides_in_the_four_modes_as_at_the_base(self):
        table = _table()
        for name in sorted(table.keys() - DECISIONS.keys()):
            with self.subTest(new=name):
                self.fail(f"{name} is not in DECISIONS: review its tier and effects, then add "
                          f'"{name}": "{_decisions(table[name], table[name].tier)}"')
        for name in sorted(DECISIONS.keys() - table.keys()):
            with self.subTest(gone=name):
                self.fail(f"{name} is no longer in the runtime's table: take it off DECISIONS")
        for name in sorted(table.keys() & DECISIONS.keys()):
            with self.subTest(capability=name):
                self.assertEqual(_decisions(table[name], table[name].tier), DECISIONS[name])

    def test_each_rising_capability_reaches_only_its_pinned_tiers(self):
        table = _table()
        self.assertEqual(_rising(table), frozenset(GOLDEN_TIERS),
                         "a capability whose tier is computed from its arguments needs golden arguments here")
        for name, rows in GOLDEN_TIERS.items():
            for arguments, tier, decisions in rows:
                with self.subTest(capability=name, arguments=arguments):
                    found = tier_for(name, dict(arguments), table)
                    self.assertEqual(found, tier, "a tier never falls; a new one is a reviewed change")
                    self.assertEqual(_decisions(table[name], tier), decisions)

    def test_the_plan_time_read_only_check_is_the_gate_s(self):
        # Runtime.spec_for refuses a step above tier 0 or one with the memory effect while a plan is made in
        # read-only mode: the same cells policy.gate blocks there.
        for name, capability in _table().items():
            keeps = "memory" in capability.effects
            for tier in range(4):
                with self.subTest(capability=name, tier=tier):
                    refused = tier >= 1 or keeps
                    self.assertEqual(refused, policy.gate(tier, read_only=True, dry_run=False, stores=keeps) == "block")


class HandsFreeConformanceTests(unittest.TestCase):
    """C1 §4.4: handsfree.direct's lists against the declared effects, both ways."""

    def test_the_phrases_that_act_without_her_name_are_the_pinned_ones(self):
        found = _direct_phrases()
        pinned = DIRECT_PHRASES.read_text(encoding="utf-8").splitlines()
        added, gone = sorted(set(found) - set(pinned)), sorted(set(pinned) - set(found))
        self.assertEqual((added, gone), ([], []), "a change to what acts without her name is a reviewed change: update "
                                                  "tests/fixtures/direct-phrases.txt only when it was meant")
        # 406 at the base; 429 with the 23 tier 0 and 1 phrases of the editor-extension, desktop-settings and console
        # packs (feat/aios-general-os), each reviewed at integration: reads and opens, none above tier 1. 434 with the
        # five phrases of "export my task history" (feat/task-history-controls, MEM-006 a): tier 1, one new private
        # file in Documents, nothing that exists changed, deleted or sent. 441 with the seven tier 0 reads of the
        # directive's own wordings (feat/asked-skills): "check the git status" and "show the git status of my current
        # repository" (project_changes), five "summarize the …" (test_results). 452 with eleven more tier 0 reads of
        # project_changes by a project's spoken name (DIRECTIVE_10 Phase D): "what changed in", "is my … repository
        # clean", "what branch is … on", "show the git status of" for voice os and classroom os, and three "what
        # changed since the last commit".
        self.assertEqual(len(found), 452)
        self.assertEqual(hashlib.sha256("\n".join(found).encode()).hexdigest()[:16], "7ae02434469f6ba7")

    def test_a_capability_that_acts_without_her_name_declares_no_deciding_effect(self):
        table = _table()
        wrong: dict[str, tuple[str, list[str]]] = {}
        for phrase in _direct_phrases():
            task = plan(strip_aios(phrase), library=None)
            for step in task.steps if isinstance(task, Task) else []:
                deciding = table[step.capability].effects & DECIDING
                if deciding:
                    wrong[phrase] = (step.capability, sorted(deciding))
        self.assertEqual(wrong, {})

    def test_what_the_lists_keep_from_acting_without_her_name_declares_why_or_is_a_named_exception(self):
        table = _table()
        differences: dict[str, list[str]] = {}
        for name in sorted(_CHANGES_DATA | _CLICKS):
            capability = table[name]
            if not (capability.effects & DECIDING or name in _CLICKS or _bound_at_run_time(name, capability)):
                differences[name] = sorted(capability.effects)
        for name, action in sorted(_CHANGES_DATA_ACTIONS):
            # A rule for one action of a capability: the capability's effects cannot say it.
            if not table[name].effects & DECIDING:
                differences[f"{name} {action}"] = sorted(table[name].effects)
        self.assertEqual(sorted(differences), sorted(EXCEPTIONS), differences)

    def test_every_capability_with_a_deciding_effect_needs_her_name(self):
        for name, capability in sorted(_table().items()):
            if capability.effects & DECIDING:
                with self.subTest(capability=name):
                    kept = (name in _CHANGES_DATA or "memory" in capability.effects or capability.tier >= 2
                            or _bound_at_run_time(name, capability))
                    self.assertTrue(kept, f"{name} declares {sorted(capability.effects & DECIDING)} but "
                                          "handsfree.direct would let it act without her name")


def _fake(effects: frozenset[authz.EffectKind], ran: list[str]) -> Capability:
    return Capability("c1_fake", 0, 2.0, 0, True, frozenset({"text"}), lambda arguments, _ctx: ran.append(
        arguments["text"]) or "Done.", lambda _a, _c, said: (said == "Done.", "done"), verify_level="effect",
                      method="read", target_kind="none", expects="It is done.", effects=effects,
                      category="filesystem", rollback="undo_files" if effects else "",
                      reversible="partial" if effects else "yes")


# A record as Runtime._log wrote it before C1 (its keys at 0733483), and the same step's record after.
PRE_C1 = [
    {"ts": "2026-11-16T20:00:00Z", "task_id": "t1", "goal": "Open Firefox.", "step_id": "launch_application-1",
     "capability": "launch_application", "arguments": {"app": "firefox"}, "tier": 1, "approval": "not_required",
     "outcome": "Firefox is open.", "verified": True, "evidence": "window", "dry_run": False, "read_only": False},
    {"ts": "2026-11-16T20:01:00Z", "task_id": "t2", "goal": "Close this window.", "step_id": "close_window-1",
     "capability": "close_window", "arguments": {"window": "this"}, "tier": 2, "approval": "spoken",
     "outcome": "The window is still open.", "verified": False, "evidence": "still open", "dry_run": False,
     "read_only": False},
    {"ts": "2026-11-16T20:02:00Z", "task_id": "t3", "goal": "Say approve to save.", "step_id": "key_action-1",
     "capability": "key_action", "arguments": {"action": "save"}, "tier": 2, "approval": "pending",
     "outcome": "Say approve to save.", "verified": False, "evidence": "waiting", "dry_run": False, "read_only": False},
]
CONTRACT_KEYS = frozenset({"effects", "category", "reversible", "rollback", "contract_schema", "step_tier"})


def _with_keys(record: dict[str, object]) -> dict[str, object]:
    capability = _table()[str(record["capability"])]
    return {**record, "effects": sorted(capability.effects), "category": capability.category,
            "reversible": capability.reversible, "rollback": capability.rollback, "contract_schema": SCHEMA,
            "step_tier": record["tier"]}


class AuditKeyTests(unittest.TestCase):
    """C1 §7.9: the contract keys of each record of a registered capability's step, and the readers of older files."""

    def runtime(self, ran: list[str], effects: frozenset[authz.EffectKind]) -> Runtime:
        return Runtime(Desk(), CancelToken(), capabilities={**_table(), "c1_fake": _fake(effects, ran)}, gateway=memory_gateway())

    def test_a_registered_step_s_record_carries_its_effects_and_the_schema(self):
        ran: list[str] = []
        runtime = self.runtime(ran, frozenset({"file_write", "clipboard"}))
        said = runtime.execute(Task("t1", "Keep the words hunter seven.", 0, [_step("c1_fake", {"text": "hunter"})]))
        self.assertEqual((said, ran), ("Done.", ["hunter"]))
        record = runtime.audit.records[-1]
        self.assertEqual((record["effects"], record["contract_schema"]), (["clipboard", "file_write"], SCHEMA))
        self.assertEqual((record["category"], record["reversible"], record["rollback"], record["step_tier"]),
                         ("filesystem", "partial", "undo_files", 0))
        before = {key for item in PRE_C1 for key in item}
        self.assertEqual(set(record) - before, CONTRACT_KEYS)
        # Contract data only: never the goal's or the arguments' words.
        kept = json.dumps({key: record[key] for key in CONTRACT_KEYS})
        self.assertNotIn("hunter", kept)
        self.assertNotIn("seven", kept)

    def test_every_record_of_a_registered_step_carries_the_keys_a_blocked_and_a_previewed_one_too(self):
        for read_only, dry_run in ((True, False), (False, True)):
            with self.subTest(read_only=read_only, dry_run=dry_run):
                runtime = Runtime(Desk(), CancelToken(), read_only=read_only, dry_run=dry_run, gateway=memory_gateway())
                runtime.execute(Task("t1", "Forget that.", 0, [_step("forget_last")]))
                record = runtime.audit.records[-1]
                self.assertEqual(record["approval"], "rejected" if read_only else "not_required")
                self.assertEqual((record["effects"], record["contract_schema"]), (["memory"], SCHEMA))
                # Tier 2 since I-8's fix (it was 0): a forget asks first in ordinary mode.
                self.assertEqual((record["category"], record["reversible"], record["rollback"], record["step_tier"]),
                                 ("persistent-memory", "no", "", 2))

    def test_the_step_tier_is_the_computed_one_and_is_left_out_before_it_is_computed(self):
        import dataclasses

        from voice_os.contracts import ActionSpec

        runtime = Runtime(Desk(), CancelToken(), dry_run=True, gateway=memory_gateway())
        keys = {"keys": "ctrl+s", "times": "1", "wid": "-", "class": "-", "title": "-"}
        runtime.execute(Task("t1", "Press control s.", 0, [_step("press_keys", keys)]))
        record = runtime.audit.records[-1]
        # The task said tier 0; the step's tier is the one registry.tier_for computed from the keys.
        self.assertEqual((record["evidence"], record["step_tier"], record["tier"]), ("dry run", 2, 2))
        spec = Runtime(Desk(), CancelToken(), gateway=memory_gateway()).spec_for("what windows are open")
        assert isinstance(spec, ActionSpec)
        raised = dataclasses.replace(_table()["list_windows"], tier=2)
        stale = Runtime(Desk(), CancelToken(), capabilities={**_table(), "list_windows": raised}, gateway=memory_gateway())
        self.assertIn("is tier 2 now", stale.run_spec(spec))
        record = stale.audit.records[-1]
        self.assertEqual((record["capability"], record["effects"]), ("list_windows", []))
        self.assertNotIn("step_tier", record)

    def test_a_record_with_no_step_or_an_unknown_capability_keeps_today_s_keys(self):
        ran: list[str] = []
        runtime = self.runtime(ran, frozenset())
        self.assertEqual(runtime.execute(Task("t1", "Do it.", 0, [_step("no_such_capability")])), "I cannot do that.")
        stopped = self.runtime(ran, frozenset())
        stopped.cancel.cancel()
        self.assertEqual(stopped.execute(Task("t2", "Do it.", 0, [_step("c1_fake", {"text": "x"})])), "Stopped.")
        for record in (runtime.audit.records[-1], stopped.audit.records[-1]):
            with self.subTest(record=record["evidence"]):
                self.assertFalse(CONTRACT_KEYS & set(record))
        self.assertEqual(ran, [])

    def test_the_audit_readers_read_a_file_from_before_c1_and_one_from_after_alike(self):
        new = [_with_keys(record) for record in PRE_C1]
        now = datetime(2026, 11, 16, 21, 0, tzinfo=timezone.utc)
        said: list[tuple[object, ...]] = []
        with tempfile.TemporaryDirectory() as home:
            for records in (PRE_C1, new):
                path = Path(home) / f"audit-{len(said)}.jsonl"
                path.write_text("".join(json.dumps(item) + "\n" for item in records), encoding="utf-8")
                loaded = AuditLog(path)
                log = AuditLog(None)
                log.records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
                actor = SimpleNamespace(orchestrator=SimpleNamespace(running=None, waiting_task=None),
                                        runtime=SimpleNamespace(audit=log))
                single = Supervisor(actor).single_failure(SimpleNamespace(task_id="t9"))
                log.records = log.records[:2]
                failed = Supervisor(actor).single_failure(SimpleNamespace(task_id="t9"))
                said.append((loaded.latest(), [classify(item) for item in records], result_from_records(records, "x"),
                             recent_actions(list(records), now), log.last_failure(), single, failed))
        self.assertEqual(said[0], said[1])
        self.assertEqual(said[0][4], "The window is still open.")
        # The one verified action; its "when" is said in the local time zone.
        self.assertEqual([line.split(", ")[-1] for line in said[0][3]], ["open Firefox"])


if __name__ == "__main__":
    unittest.main()
