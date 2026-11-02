"""Capability packs (voice_os.packs): each pack reaches the registry, the grammar and the planner, and none can
create an import cycle with controls. No desktop here."""

from __future__ import annotations

import ast
import importlib
import subprocess
import sys
import unittest
from pathlib import Path

from voice_os import packs
from voice_os.parse import command_phrases
from voice_os.registry import CAPABILITIES, tier_for, validate

# Modules a pack may not import at module level: controls imports voice_os.packs while it is still loading.
_LATE = {"voice_os.controls", "voice_os.registry", "voice_os.runtime", "voice_os.parse", "voice_os.sites",
         "voice_os.ptt", "voice_os.agent", "voice_os.autopilot", "voice_os.panel", "voice_os.taskplan"}
SRC = Path(__file__).resolve().parents[1] / "src"


class PackTests(unittest.TestCase):
    def test_every_pack_module_imports_only_leaf_modules_at_module_level(self):
        for name in packs.MODULES:
            with self.subTest(pack=name):
                tree = ast.parse(Path(importlib.import_module(name).__file__ or "").read_text(encoding="utf-8"))
                top = set()
                for node in tree.body:
                    if isinstance(node, ast.ImportFrom) and node.module:
                        top.add(node.module)
                        top.update(f"{node.module}.{alias.name}" for alias in node.names)
                    elif isinstance(node, ast.Import):
                        top.update(alias.name for alias in node.names)
                self.assertEqual(sorted(top & _LATE), [])

    def test_a_fresh_interpreter_loads_the_packs_and_the_controls_without_a_cycle(self):
        for first in ("voice_os.packs", "voice_os.controls", "voice_os.ptt"):
            with self.subTest(first=first):
                code = f"import {first}\nfrom voice_os import packs\nprint(len(packs.packs()))"
                done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                      env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"}, timeout=120)
                self.assertEqual(done.returncode, 0, done.stderr[-800:])

    def test_pack_capabilities_are_registered_checked_planned_and_heard(self):
        grammar = set(command_phrases())
        from voice_os.taskplan import COMMANDS

        for pack in packs.packs():
            with self.subTest(pack=pack.name):
                for packed in pack.capabilities:
                    self.assertIn(packed.name, CAPABILITIES)
                    self.assertEqual(CAPABILITIES[packed.name].tier, packed.tier)
                    # An unknown argument never passes a pack's own check.
                    self.assertIsNotNone(validate(CAPABILITIES[packed.name], {"no_such_argument": "x"}))
                for phrase in pack.phrases():
                    self.assertIn(" ".join(phrase.split()), grammar)
                if pack.commands:
                    self.assertIn(pack.commands, COMMANDS)

    def test_a_pack_phrase_is_a_control_and_its_tier_comes_from_the_pack(self):
        from voice_os.controls import control_command, goal_line

        found = control_command("open the lab projects folder on my desktop")
        assert found is not None
        self.assertEqual((found.capability, found.arguments), ("open_desktop_folder", {"name": "lab projects"}))
        self.assertEqual(tier_for(found.capability, found.arguments, CAPABILITIES), 1)
        self.assertEqual(goal_line(found.capability, found.arguments),
                         "Open the folder lab projects on your desktop in the file manager.")


if __name__ == "__main__":
    unittest.main()
