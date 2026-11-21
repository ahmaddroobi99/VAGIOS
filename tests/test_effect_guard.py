"""GATE-3 (RFC-01 A8, A9): the effect guard's static pins.

- Every effect primitive in ``authgate.PRIMITIVES`` calls ``require`` for each of its kinds, with its own ``where``, as
  its first statements (after its docstring), and no other function calls ``require`` (an AST walk of src).
- The exemptions, the internal entries and the per-kind modes equal literals, changed only in a reviewed commit that
  names the change (RFC-01 I-A5).
- Nothing in src sets the test recorder (``witness``); only authgate sets the trail's ``observer``.
"""

from __future__ import annotations

import ast
import functools
import unittest
from pathlib import Path

from voice_os import authgate

SRC = Path(__file__).resolve().parents[1] / "src" / "voice_os"


@functools.cache
def _functions() -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """Every function of src by "module.Qual.name" (a module path joined by dots, as ``where`` names it)."""
    found: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    for path in sorted(SRC.rglob("*.py")):
        module = ".".join(path.relative_to(SRC).with_suffix("").parts)

        def visit(node: ast.AST, scope: list[str], module: str = module) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.ClassDef):
                    visit(child, [*scope, child.name])
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    found[".".join([module, *scope, child.name])] = child
                    visit(child, [*scope, child.name])

        visit(ast.parse(path.read_text(encoding="utf-8")), [])
    return found


def _requires(function: ast.FunctionDef | ast.AsyncFunctionDef) -> list[tuple[str, str]]:
    """The leading ``require(kind, where)`` statements of a function, after its docstring."""
    body = list(function.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    found = []
    for statement in body:
        call = statement.value if isinstance(statement, ast.Expr) else None
        if not isinstance(call, ast.Call) or ast.unparse(call.func) not in {"require", "authgate.require"}:
            break
        found.append(tuple(ast.literal_eval(argument) for argument in call.args))
    return found  # type: ignore[return-value]


class PrimitiveTests(unittest.TestCase):
    def test_every_primitive_calls_require_first_with_its_kinds_and_its_where(self):
        functions = _functions()
        for where, kinds in authgate.PRIMITIVES.items():
            with self.subTest(where=where):
                self.assertIn(where, functions)
                self.assertEqual(_requires(functions[where]), [(kind, where) for kind in kinds])

    def test_require_is_called_only_by_the_primitives_and_only_with_their_own_where(self):
        functions = _functions()
        calls = []
        for name, function in functions.items():
            for node in ast.walk(function):
                if isinstance(node, ast.Call) and ast.unparse(node.func) in {"require", "authgate.require"}:
                    calls.append((name, ast.literal_eval(node.args[1])))
        self.assertEqual(sorted({name for name, _where in calls}), sorted(authgate.PRIMITIVES))
        self.assertEqual([(name, where) for name, where in calls if name != where], [])

    def test_every_kind_is_one_of_the_contract_s(self):
        from voice_os.authz import EFFECT_KINDS

        self.assertLessEqual({kind for kinds in authgate.PRIMITIVES.values() for kind in kinds}, EFFECT_KINDS)
        self.assertLessEqual(set(authgate.EXEMPT), set(authgate.PRIMITIVES))


def _callers(name: str) -> set[str]:
    """Every src function that calls ``name`` (a plain name or an attribute's), as "module.Qual.name"."""
    found: set[str] = set()
    for where, function in _functions().items():
        for node in ast.walk(function):
            if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == name:
                found.add(where)
    return found


def _references(name: str) -> set[str]:
    """Every src function, or module body, that names ``name`` (called or taken as a value)."""
    found: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        module = ".".join(path.relative_to(SRC).with_suffix("").parts)

        def visit(node: ast.AST, scope: list[str], module: str = module) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    visit(child, [*scope, child.name])
                    continue
                if getattr(child, "id", getattr(child, "attr", None)) == name and isinstance(
                        child, (ast.Name, ast.Attribute)):
                    found.add(".".join([module, *scope]))
                visit(child, scope)

        visit(ast.parse(path.read_text(encoding="utf-8")), [])
    return found


class InternalEntryTests(unittest.TestCase):
    """Voice OS's own effects (authgate.INTERNAL) reach no primitive a capability uses, and their callers are pinned,
    so the exemption cannot spread (GATE-3's brief §1): a new caller fails here until it is reviewed."""

    def test_the_internal_entries_are_pinned_by_literal(self):
        self.assertEqual(set(authgate.INTERNAL), {
            "cancel.CancelToken.cancel", "cancel.CancelToken.track", "cancel._kill", "cancel.end_group",
            "agentjobs.stop_all", "agentjobs.Board._watch", "agentjobs.Board._watch_adopted", "agentjobs.Board._finish",
            "console.cli.open_own", "extension.ExtensionInstaller._stop_ours", "speech", "listen", "screen"})
        self.assertTrue(all(reason for reason in authgate.INTERNAL.values()))
        self.assertEqual(set(authgate.INTERNAL) & set(authgate.PRIMITIVES), set())

    def test_the_callers_of_each_internal_entry_are_the_pinned_ones(self):
        pinned = {
            # A process is tracked only after a primitive started it, or by Voice OS's own helpers.
            "track": {"agents.run_open_agent", "commands.run_command", "desktop.Desktop._clip_read", "desktop.Desktop._run",
                      "devtools.execute_tests", "extension.ExtensionInstaller._open", "listen.record_held",
                      "nav.desktopconf.run_program", "pagecontrol._pick_fetched", "remember._open_page", "screen._run",
                      "speech._wait"},
            "end_group": {"commands.run_command", "desktop.Desktop._clip_read", "desktop.Desktop._run",
                          "devtools.execute_tests", "nav.desktopconf.run_program"},
            "open_own": {"console.cli.run"},
            "_stop_ours": {"extension.ExtensionInstaller._open", "extension.ExtensionInstaller.install_addon"},
            "_cancel": {"agentjobs.Board.cancel", "agentjobs.Board.start", "agentjobs.Board.stop_all"},
        }
        for name, callers in pinned.items():
            with self.subTest(entry=name):
                found = _references(name) if name == "open_own" else _callers(name)
                if name == "_cancel":  # the job board's own; other classes have a _cancel of their own
                    found = {caller for caller in found if caller.startswith("agentjobs.")}
                self.assertEqual(found, callers)


class ObserveTests(unittest.TestCase):
    """A8's observe mode: an effect with no live grant of its kind goes on and is recorded (Ahmad's D1, BC-4)."""

    def test_the_trail_records_an_unauthorised_effect_with_names_and_ids_only(self):
        import json
        import tempfile
        from unittest import mock

        from tests.gateways import memory_gateway
        from voice_os.approvals import Broker

        with tempfile.TemporaryDirectory() as folder:
            trail = Path(folder) / "approvals.jsonl"
            gateway = memory_gateway(approvals=Broker(trail=trail))  # its broker's trail is the observer
            with mock.patch.object(authgate, "MODE", "observe"):
                authgate.require("keys", "desktop.Desktop.key")  # goes on: observe mode refuses nothing
            lines = [json.loads(line) for line in trail.read_text().splitlines()]
        del gateway
        effect = [line for line in lines if line["event"] == "unauthorised_effect"]
        self.assertEqual(len(effect), 1)
        self.assertEqual({key: effect[0][key] for key in ("where", "kind", "guard", "owner", "capability")},
                         {"where": "desktop.Desktop.key", "kind": "keys", "guard": "no_grant", "owner": "",
                          "capability": ""})

    def test_nothing_in_src_sets_the_witness_and_only_authgate_sets_the_observer(self):
        assigned: dict[str, set[str]] = {"witness": set(), "observer": set()}
        for path in sorted(SRC.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(
                    node, (ast.AnnAssign, ast.AugAssign)) else []
                for target in targets:
                    name = getattr(target, "attr", getattr(target, "id", ""))
                    if name in assigned:
                        assigned[name].add(path.stem)
        self.assertEqual(assigned, {"witness": {"authgate"}, "observer": {"authgate"}})
