"""RFC-01 unit A1 (docs/gios/rfcs/RFC-01-unified-authorization-gateway.md §6): the gate's decision in the leaf contract.

- voice_os.authz is a leaf (ADR-0005): it imports the standard library only.
- ``authz.verdict_for`` is ``policy.gate``'s body: for every tier from -1 to 6, both modes and both values of
  ``stores``, it decides what the gate decided before A1 (the old body is copied below as the oracle), and
  ``policy.gate`` returns the same strings through it.
- ``Verdict``'s values are the gate's strings.
- The owner table (RFC-01 §11, C1.3) is pinned by literal: its pairs and tiers, each at least 1 and below NEVER.
"""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from voice_os import authz, policy

# policy.gate's body before A1 (at 3651fb2), copied as the oracle.
def _old_gate(tier: int, *, read_only: bool, dry_run: bool, stores: bool = False) -> str:
    if tier >= 4:
        return "block"
    if dry_run:
        return "preview"
    if read_only and (tier > 0 or stores):
        return "block"
    if tier >= 3:
        return "confirm_echo"
    if tier >= 2:
        return "confirm"
    return "allow"


OWNER_TABLE = {
    ("actor", "forget_tasks"): 3, ("actor", "create_schedule"): 2, ("actor", "lease"): 2,
    ("actor", "resume_task"): 2, ("actor", "run_plan"): 2, ("actor", "resume_plan"): 2,
    ("actor", "rewrite_draft"): 2,
    ("forms", "fill_form"): 2, ("forms", "submit_form"): 3,
    ("writer", "replace_text"): 2,
    # RFC-01 A7 and GATE-2's A7+ (2026-11-18): the typing parts' phrases, tier 1, raised from nothing (new pairs).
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


class LeafTests(unittest.TestCase):
    def test_authz_imports_the_standard_library_only(self):
        tree = ast.parse(Path(authz.__file__).read_text(encoding="utf-8"))
        imported = [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
        imported += [node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        self.assertFalse([name for name in imported if name.split(".")[0] == "voice_os" or not name], imported)


class VerdictTests(unittest.TestCase):
    def test_verdict_for_decides_every_cell_as_the_old_gate_did(self):
        for tier in range(-1, 7):
            for read_only in (False, True):
                for dry_run in (False, True):
                    for stores in (False, True):
                        with self.subTest(tier=tier, read_only=read_only, dry_run=dry_run, stores=stores):
                            old = _old_gate(tier, read_only=read_only, dry_run=dry_run, stores=stores)
                            verdict = authz.verdict_for(tier, read_only=read_only, dry_run=dry_run, stores=stores)
                            self.assertIsInstance(verdict, authz.Verdict)
                            self.assertEqual(verdict.value, old)
                            gated = policy.gate(tier, read_only=read_only, dry_run=dry_run, stores=stores)
                            self.assertEqual(gated, old)
                            self.assertIs(type(gated), str)

    def test_stores_defaults_to_false_as_the_gate_s(self):
        self.assertEqual(authz.verdict_for(0, read_only=True, dry_run=False), authz.Verdict.ALLOW)
        self.assertEqual(policy.gate(0, read_only=True, dry_run=False), "allow")

    def test_the_verdicts_are_the_gate_s_strings(self):
        self.assertEqual({verdict.name: verdict.value for verdict in authz.Verdict}, {
            "ALLOW": "allow", "PREVIEW": "preview", "ASK": "confirm", "ASK_NAMED": "confirm_echo", "BLOCK": "block"})


class OwnerTableTests(unittest.TestCase):
    def test_the_owner_table_is_pinned_by_literal(self):
        self.assertEqual(dict(authz.OWNER_TIERS), OWNER_TABLE)
        self.assertTrue(all(1 <= tier < authz.NEVER for tier in authz.OWNER_TIERS.values()))


if __name__ == "__main__":
    unittest.main()
