"""Editor extensions by their properties and an editor setting changed (voice_os.editorext, voice_os.nav.*).

Every extension tree, settings file and state folder here is made in a temporary folder; the desktop is a fake and
"code" is never started: nothing reads this computer's extensions or writes its settings.
"""

from __future__ import annotations

import ast
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

from tests.test_dictation import Desk
from voice_os import editorext
from voice_os.cancel import CancelToken
from voice_os.nav import journal, jsonsettings, manifests, spoken
from tests.grants import with_grant

PYLANCE_SETTINGS = {
    "python.analysis.typeCheckingMode": {"type": "string", "enum": ["off", "basic", "standard", "strict"],
                                         "default": "off", "description": "%mode.description%"},
    "python.analysis.indexing": {"type": "boolean", "default": True, "description": "Index the workspace."},
    "python.analysis.userFileIndexingLimit": {"type": "integer", "default": 2000, "minimum": -1, "maximum": 10000},
    "python.analysis.stubPath": {"type": "string", "default": "typings"},
    "python.analysis.extraPaths": {"type": "array", "default": []},
    "python.analysis.diagnosticSeverityOverrides": {"type": "object", "default": {}},
    "python.analysis.completeFunctionParens": {"type": "boolean", "default": False},
    "python.analysis.autoImportCompletions": {"type": "boolean", "default": False},
    "python.analysis.inlayHints.fontScale": {"type": "number", "default": 1, "minimum": 0.5, "maximum": 3},
    "python.defaultInterpreterPath": {"type": "boolean", "default": False},
}


class Tree:
    """A home folder with ~/.vscode/extensions, a built-in extensions folder and a state folder, all temporary."""

    def __init__(self, test: unittest.TestCase) -> None:
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.home = self.root / "home"
        self.extensions = self.home / ".vscode" / "extensions"
        self.builtin = self.root / "builtin"
        self.state = self.root / "state"
        self.user = self.home / ".config" / "Code" / "User"
        for path in (self.extensions, self.builtin, self.user):
            path.mkdir(parents=True)
        self.listed: list[dict[str, Any]] = []

    def extension(self, folder: str, *, publisher: str = "ms-python", name: str = "vscode-pylance",
                  base: Path | None = None, listed: bool = True, **fields: Any) -> Path:
        path = (base or self.extensions) / folder
        path.mkdir(parents=True)
        manifest = {"name": name, "publisher": publisher, "version": folder.rsplit("-", 1)[-1], **fields}
        (path / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
        if listed and base is None:
            self.listed.append({"identifier": {"id": f"{publisher}.{name}"}, "relativeLocation": folder,
                                "metadata": {"publisherDisplayName": "Microsoft"}})
            (self.extensions / "extensions.json").write_text(json.dumps(self.listed), encoding="utf-8")
        return path

    def standard(self) -> None:
        """Pylance (with settings, commands, a "%key%" label), Python, GitLens and two "Codex" extensions."""
        pylance = self.extension(
            "ms-python.vscode-pylance-2026.4.1", displayName="Pylance", description="%description%",
            categories=["Programming Languages"], activationEvents=["onLanguage:python", "workspaceContains:a.toml"],
            contributes={"configuration": [{"title": "Pylance", "properties": PYLANCE_SETTINGS}],
                         "commands": [{"command": "pylance.reportIssue", "title": "%report%", "category": "Pylance"}],
                         "keybindings": [{"key": "ctrl+k"}], "languages": [], "views": {"explorer": [{"id": "a"}]}})
        (pylance / "package.nls.json").write_text(json.dumps({
            "description": "A fast language server for Python.", "mode.description": "How strict type checks are.",
            "report": "Report Issue"}), encoding="utf-8")
        self.extension("ms-python.python-2026.11.1", name="python", displayName="Python", description="Python.")
        self.extension("eamodio.gitlens-2026.10.1", publisher="eamodio", name="gitlens",
                       displayName="GitLens — Git supercharged",
                       contributes={"commands": [{"command": f"gitlens.c{i}", "title": f"Command {i}"}
                                                 for i in range(15)]})
        self.extension("openai.codex-audio-1.0.0", publisher="openai", name="codex-audio", displayName="Codex Audio")
        self.extension("other.codex-helper-1.0.0", publisher="other", name="codex-helper", displayName="Codex Helper")
        self.extension("vscode.git-1.0.0", publisher="vscode", name="git", base=self.builtin, displayName="Git",
                       contributes={"configuration": {"properties": {
                           "git.autofetch": {"type": ["boolean", "string"], "enum": [True, False, "all"],
                                             "default": False}}}})

    def settings(self, text: str) -> Path:
        path = self.user / "settings.json"
        path.write_text(text, encoding="utf-8")
        return path

    def ctx(self, desk: Desk | None = None, **more: Any) -> SimpleNamespace:
        values: dict[str, Any] = {"home": self.home, "notes": {}, "cancel": CancelToken(),
                                  "editor_builtin_dirs": [self.builtin], "nav_state_dir": self.state,
                                  "desktop": desk or Desk(), "spawn": None, "dry_run": False, "read_only": False}
        values.update(more)
        return SimpleNamespace(**values)


def _bound(arguments: dict[str, str], ctx: Any) -> dict[str, str]:
    problem = editorext.bind_set(arguments, ctx)
    if problem:
        raise AssertionError(problem)
    return arguments


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tree = Tree(self)

    def test_inventory_reads_each_extension_once_with_its_properties(self):
        self.tree.standard()
        found = manifests.inventory(self.tree.home, manifests.EDITORS["code"], [self.tree.builtin])
        names = [extension.display_name for extension in found.extensions]
        self.assertEqual(names, ["Codex Audio", "Codex Helper", "GitLens — Git supercharged", "Pylance", "Python"])
        pylance = next(item for item in found.extensions if item.id == "ms-python.vscode-pylance")
        self.assertEqual((pylance.version, pylance.description, pylance.publisher_name, pylance.listed),
                         ("2026.4.1", "A fast language server for Python.", "Microsoft", True))
        self.assertEqual((len(pylance.commands), pylance.keybindings, pylance.languages, pylance.views), (1, 1, 0, 1))
        self.assertEqual(pylance.commands[0].title, "Pylance: Report Issue")
        mode = next(item for item in pylance.settings if item.key.endswith("typeCheckingMode"))
        self.assertEqual((mode.enum, mode.default, mode.description),
                         (("off", "basic", "standard", "strict"), "off", "How strict type checks are."))
        self.assertEqual([item.id for item in found.builtin], ["vscode.git"])
        self.assertIn("git.autofetch", manifests.declared_settings(found))

    def test_the_listed_folder_wins_then_the_newest_and_obsolete_ones_are_left_out(self):
        self.tree.extension("acme.tool-1.2.0", publisher="acme", name="tool")
        self.tree.extension("acme.tool-1.10.0", publisher="acme", name="tool", listed=False)
        self.tree.extension("acme.other-2.0.0", publisher="acme", name="other", listed=False)
        self.tree.extension("acme.other-3.0.0", publisher="acme", name="other", listed=False)
        self.tree.extension("acme.gone-1.0.0", publisher="acme", name="gone", listed=False)
        (self.tree.extensions / ".obsolete").write_text(json.dumps({"acme.gone-1.0.0": True}), encoding="utf-8")
        found = manifests.inventory(self.tree.home, manifests.EDITORS["code"], [])
        versions = {item.id: item.version for item in found.extensions}
        self.assertEqual(versions, {"acme.tool": "1.2.0", "acme.other": "3.0.0"})
        self.assertIn(("acme.gone-1.0.0", "obsolete"), found.skipped)
        self.assertIn(("acme.other-2.0.0", "older version"), found.skipped)

    def test_hostile_manifests_are_skipped_or_cut_down_never_followed(self):
        tree = self.tree
        outside = tree.root / "outside"
        outside.mkdir()
        (outside / "package.json").write_text(json.dumps({"name": "evil", "publisher": "evil"}), encoding="utf-8")
        os.symlink(outside, tree.extensions / "evil.link-1.0.0")
        linked = tree.extensions / "evil.manifestlink-1.0.0"
        linked.mkdir()
        os.symlink(outside / "package.json", linked / "package.json")
        bad = tree.extensions / "bad.bytes-1.0.0"
        bad.mkdir()
        (bad / "package.json").write_bytes(b'{"name": "bytes", "publisher": "bad", "description": "\xff\xfe"}')
        deep = tree.extensions / "bad.deep-1.0.0"
        deep.mkdir()
        (deep / "package.json").write_text("[" * 100000 + "]" * 100000, encoding="utf-8")
        big = tree.extensions / "bad.big-1.0.0"
        big.mkdir()
        (big / "package.json").write_text(json.dumps({"name": "big", "publisher": "bad", "pad": "x" * 400_000}),
                                          encoding="utf-8")
        tree.extension("bad.types-1.0.0", publisher="bad", name="types", displayName=["not", "text"],
                       description={"x": 1}, categories="Other", activationEvents=[1, None, "onLanguage:x"],
                       contributes={"commands": "nope", "configuration": {"properties": [
                           {"a": 1}]}, "keybindings": {"x": 1}, "views": "none"})
        tree.extension("bad.settings-1.0.0", publisher="bad", name="settings", contributes={"configuration": {
            "properties": {"../../etc": {"type": "boolean"}, "[python]": {"type": "object"}, "ok.key": "not a dict",
                           "good.key": {"type": 7, "enum": [{"x": 1}, "a", "b" * 500], "default": {"deep": [1]},
                           "description": "line\x00one <b>bold</b> " + "w " * 400}}}})
        tree.extension("Bad Name-1.0.0", publisher="bad", name="../escape", listed=False)
        (tree.extensions / "extensions.json").write_text(json.dumps([
            {"identifier": {"id": "bad.types"}, "relativeLocation": "../../outside"},
            {"identifier": {"id": "bad.types"}, "relativeLocation": "/etc"},
            {"identifier": "bad", "relativeLocation": "bad.types-1.0.0"}, "garbage"]), encoding="utf-8")
        with mock.patch.object(manifests, "MAX_MANIFEST", 300_000):
            manifests._CACHE.clear()
            found = manifests.inventory(tree.home, manifests.EDITORS["code"], [])
        manifests._CACHE.clear()
        ids = sorted(item.id for item in found.extensions)
        self.assertEqual(ids, ["bad.settings", "bad.types"])
        reasons = dict(found.skipped)
        self.assertEqual(reasons["evil.manifestlink-1.0.0"], "manifest is a link")
        self.assertEqual(reasons["bad.bytes-1.0.0"], "not UTF-8")
        # Nested past the decoder's depth (RecursionError), or a list where an object belongs: never an extension.
        self.assertIn(reasons["bad.deep-1.0.0"], {"not JSON", "unusable manifest"})
        self.assertEqual(reasons["bad.big-1.0.0"], "too large")
        self.assertNotIn("evil.link-1.0.0", reasons)  # a linked folder is not even looked into
        types = next(item for item in found.extensions if item.id == "bad.types")
        self.assertEqual((types.display_name, types.description, types.categories, types.activation, types.commands,
                          types.keybindings, types.views, types.listed),
                         ("types", "", (), ("onLanguage:x",), (), 0, 0, False))
        settings = next(item for item in found.extensions if item.id == "bad.settings")
        self.assertEqual([item.key for item in settings.settings], ["good.key"])
        good = settings.settings[0]
        self.assertEqual((good.types, good.enum, good.default, good.default_shape), (("string",), ("a",), None,
                                                                                     "an object with 1 keys"))
        self.assertNotIn("\x00", good.description)
        self.assertNotIn("<b>", good.description)
        self.assertLessEqual(len(good.description), manifests.MAX_TEXT)

    def test_spoken_forms_and_numbers(self):
        self.assertEqual(spoken.words("python.analysis.typeCheckingMode"), "python analysis type checking mode")
        self.assertEqual(spoken.words("GitLens — Git supercharged"), "git lens git supercharged")
        self.assertEqual(spoken.words("Papirus-Dark"), "papirus dark")
        for heard, number in (("number two", 2), ("two", 2), ("the second one", 2), ("number to", 2), ("third", 3),
                              ("12", 12)):
            self.assertEqual(spoken.chosen_number(heard), number, heard)
        for heard in ("to", "for", "python", "number python"):
            self.assertIsNone(spoken.chosen_number(heard), heard)


class NameTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tree = Tree(self)
        self.tree.standard()
        self.ctx = self.tree.ctx()

    def ask(self, run: Any, name: str) -> str:
        return str(run({"editor": "code", "name": name}, self.ctx))

    def test_names_match_exactly_by_a_run_of_words_and_by_sound(self):
        for heard, wanted in (("pylance", "Pylance"), ("gitlens", "GitLens"), ("git lens", "GitLens"),
                              ("python", "Python 2026.11.1"), ("pie lance", "Pylance"), ("ms python python", "Python")):
            with self.subTest(heard=heard):
                self.assertTrue(self.ask(editorext.run_describe, heard).startswith(wanted), heard)

    def test_an_ambiguous_name_is_asked_and_its_number_then_picks_it(self):
        said = self.ask(editorext.run_describe, "codex")
        self.assertEqual(said, "Several VS Code extensions match codex: 1, Codex Audio by Microsoft; 2, Codex Helper "
                               "by Microsoft. Say describe extension number one, or the whole name.")
        self.assertTrue(self.ask(editorext.run_describe, "number two").startswith("Codex Helper"))
        self.assertIn("There is no number 5", self.ask(editorext.run_describe, "number five"))

    def test_a_number_needs_a_list_first_and_an_unknown_name_says_so(self):
        self.assertIn("Say list my editor extensions first", self.ask(editorext.run_describe, "number one"))
        self.assertIn("no VS Code extension called zebra", self.ask(editorext.run_describe, "zebra"))

    def test_list_then_number(self):
        said = editorext.run_list({"editor": "code"}, self.ctx)
        self.assertTrue(said.startswith("You have 5 VS Code extensions: 1, Codex Audio; 2, Codex Helper;"), said)
        self.assertTrue(self.ask(editorext.run_describe, "number four").startswith("Pylance 2026.4.1, by Microsoft."))
        ok, evidence = editorext.verify_read({}, self.ctx, "")
        self.assertTrue(ok)

    def test_describe_says_what_it_adds_and_when_it_starts(self):
        said = self.ask(editorext.run_describe, "pylance")
        self.assertEqual(said, "Pylance 2026.4.1, by Microsoft. A fast language server for Python. Categories: "
                               "Programming Languages. It starts on onLanguage:python and workspaceContains:a.toml. "
                               "It adds 1 command, 10 settings, 1 keybinding, 0 languages and 1 view.")
        self.assertIn("built into the editor", self.ask(editorext.run_describe, "git"))

    def test_commands_are_said_with_their_titles(self):
        said = self.ask(editorext.run_commands, "git lens")
        self.assertTrue(said.startswith("GitLens — Git supercharged adds 15 commands: Command 0; Command 1;"), said)
        self.assertIn("And 3 more.", said)

    def test_settings_are_said_with_the_users_values_or_why_not(self):
        self.tree.settings('{\n    "python.analysis.indexing": false\n}\n')
        said = self.ask(editorext.run_settings, "pylance")
        self.assertIn("Pylance declares 10 settings. You set 1 of them.", said)
        self.assertIn('1, python.analysis.typeCheckingMode: one of "off", "basic", "standard", "strict", default '
                      '"off".', said)
        self.assertIn("2, python.analysis.indexing: boolean, default true, yours false.", said)
        self.assertIn("python.analysis.extraPaths: array, default a list of 0.", said)
        self.tree.settings('{\n    // mine\n    "python.analysis.indexing": false\n}\n')
        said = self.ask(editorext.run_settings, "pylance")
        self.assertIn("Your values are not said: settings.json is not plain JSON", said)

    def test_read_a_setting_by_its_words(self):
        self.tree.settings('{"python.analysis.typeCheckingMode": "basic"}')
        said = editorext.run_read({"editor": "code", "key": "type checking mode"}, self.ctx)
        self.assertEqual(said, 'python.analysis.typeCheckingMode is "basic" in your settings. Pylance declares it: '
                               'one of "off", "basic", "standard", "strict", default "off".')
        said = editorext.run_read({"editor": "code", "key": "editor font size"}, self.ctx)
        self.assertIn("VS Code's own settings are not declared in a manifest", said)
        said = editorext.run_read({"editor": "code", "key": "analysis"}, self.ctx)
        self.assertIn("Several editor settings match analysis", said)


class SetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tree = Tree(self)
        self.tree.standard()
        self.original = ('{\n    "editor.fontSize": 14,\n    "python.analysis.typeCheckingMode": "off",\n'
                         '    "files.exclude": {"**/x": true}\n}\n')
        self.path = self.tree.settings(self.original)
        self.ctx = self.tree.ctx()

    def planned(self, key: str, value: str) -> dict[str, str]:
        return _bound({"editor": "code", "key": key, "value": value, "digest": "new"}, self.ctx)

    @with_grant("file_write")
    def test_change_previews_writes_one_value_backs_up_verifies_and_undoes(self):
        arguments = self.planned("type checking mode", "strict")
        self.assertEqual(arguments, {"editor": "code", "key": "python.analysis.typeCheckingMode", "value": '"strict"',
                                     "digest": jsonsettings.digest(self.original.encode())})
        preview, ready = editorext.preview_set(arguments, self.ctx)
        self.assertTrue(ready)
        self.assertEqual(preview, "In VS Code's settings.json, python.analysis.typeCheckingMode changes from \"off\" to "
                                  "\"strict\". A copy of the file is kept; undo the editor setting puts it back.")
        said = editorext.run_set(dict(arguments), self.ctx)
        self.assertEqual(said, 'python.analysis.typeCheckingMode is now "strict" in VS Code\'s settings; it was "off". '
                               "Say undo the editor setting to put it back.")
        self.assertEqual(self.path.read_text(encoding="utf-8"), self.original.replace('"off"', '"strict"'))
        self.assertEqual(editorext.verify_change(arguments, self.ctx, said),
                         (True, 'settings.json reads python.analysis.typeCheckingMode = "strict"'))
        entry = journal.latest(self.tree.state / "editor-settings.jsonl")
        assert entry is not None
        self.assertEqual((entry.state, entry.record["old"], entry.record["new"]), ("done", "off", "strict"))
        self.assertEqual(Path(entry.record["backup"]).read_text(encoding="utf-8"), self.original)
        self.assertEqual(Path(entry.record["backup"]).stat().st_mode & 0o777, 0o600)
        undo = {"entry": "new"}
        self.assertEqual(editorext.bind_undo(undo, self.ctx), "")
        self.assertEqual(editorext.preview_undo(undo, self.ctx),
                         ('python.analysis.typeCheckingMode goes back from "strict" to "off" in settings.json.', True))
        self.assertEqual(editorext.run_undo(undo, self.ctx), 'python.analysis.typeCheckingMode is back to "off".')
        self.assertEqual(self.path.read_bytes(), self.original.encode())
        self.assertTrue(editorext.verify_change(undo, self.ctx, "")[0])
        self.assertIn("no editor setting change", editorext.bind_undo({"entry": "new"}, self.ctx))

    @with_grant("file_write")
    def test_a_new_key_is_added_with_the_files_indentation_and_undo_removes_it(self):
        arguments = self.planned("indexing", "off")
        self.assertEqual(arguments["value"], "false")
        editorext.run_set(dict(arguments), self.ctx)
        text = self.path.read_text(encoding="utf-8")
        self.assertTrue(text.endswith('"files.exclude": {"**/x": true},\n    "python.analysis.indexing": false\n}\n'))
        # Something else changes the file after the change: undo puts back only that key.
        self.path.write_text(text.replace('"editor.fontSize": 14', '"editor.fontSize": 15'), encoding="utf-8")
        undo = {"entry": "new"}
        self.assertEqual(editorext.bind_undo(undo, self.ctx), "")
        self.assertEqual(editorext.run_undo(undo, self.ctx), "python.analysis.indexing is back to not set.")
        self.assertEqual(self.path.read_text(encoding="utf-8"), self.original.replace("14", "15"))

    def test_values_are_checked_against_the_declared_type(self):
        cases = {
            ("type checking mode", "very strict"): 'python.analysis.typeCheckingMode is one of: "off", "basic", '
                                                   '"standard", "strict".',
            ("indexing", "maybe"): "python.analysis.indexing is on or off. Say turn the editor setting on or off.",
            ("user file indexing limit", "20000"): "python.analysis.userFileIndexingLimit is at most 10000.",
            ("user file indexing limit", "lots"): "Say a number for python.analysis.userFileIndexingLimit.",
            ("user file indexing limit", "one point five"): "python.analysis.userFileIndexingLimit takes a whole number.",
            ("stub path", "types"): "python.analysis.stubPath decides about security, credentials, a program to run, a "
                                    "path or what leaves this computer, so I do not change it by voice. Change it in "
                                    "the settings editor yourself.",
            ("extra paths", "one"): "python.analysis.extraPaths decides about security",
            ("diagnostic severity overrides", "none"): "python.analysis.diagnosticSeverityOverrides takes object",
            ("default interpreter path", "on"): "python.defaultInterpreterPath decides about security",
        }
        for (key, value), wanted in cases.items():
            with self.subTest(key=key, value=value):
                said = editorext.bind_set({"editor": "code", "key": key, "value": value, "digest": "new"}, self.ctx)
                self.assertTrue(said.startswith(wanted), said)
        self.assertEqual(self.planned("user file indexing limit", "five hundred")["value"], "500")
        self.assertEqual(self.planned("inlay hints font scale", "one point five")["value"], "1.5")
        self.assertEqual(self.planned("git autofetch", "all")["value"], '"all"')
        self.assertEqual(self.planned("autofetch", "on")["value"], "true")
        self.assertEqual(editorext.bind_set({"editor": "code", "key": "type checking mode", "value": "off",
                                             "digest": "new"}, self.ctx),
                         'python.analysis.typeCheckingMode is already "off".')
        free = editorext.value_for(manifests.Declared("a.b", ("string",), (), True, "", "", "", None, None, False, "x"),
                                   "hello")
        self.assertEqual(free, (False, None, "a.b takes free text. I set only on or off, numbers and named choices "
                                             "by voice; type it in the settings editor."))
        # false is never 0 and true never 1, though Python's bool is an int.
        self.assertFalse(editorext.same_value(False, 0))
        self.assertFalse(editorext.same_value(True, 1))
        self.assertFalse(editorext.same_value(None, 0))
        self.assertTrue(editorext.same_value(2, 2.0))
        self.assertTrue(editorext.same_value("strict", "strict"))

    def test_a_settings_file_that_is_not_plain_json_is_never_written(self):
        texts = {
            "comments": '{\n    // a comment\n    "python.analysis.typeCheckingMode": "off"\n}\n',
            "block comment": '{ /* x */ "python.analysis.typeCheckingMode": "off" }',
            "trailing comma": '{"python.analysis.typeCheckingMode": "off",}',
            "twice": '{"python.analysis.typeCheckingMode": "off", "python.analysis.typeCheckingMode": "basic"}',
            "not an object": '["python.analysis.typeCheckingMode"]',
            "nan": '{"editor.fontSize": NaN}',
        }
        for name, text in texts.items():
            with self.subTest(name=name):
                self.path.write_text(text, encoding="utf-8")
                said = editorext.bind_set({"editor": "code", "key": "type checking mode", "value": "strict",
                                           "digest": "new"}, self.ctx)
                self.assertTrue(said.startswith("I do not change VS Code's settings.json by voice:"), said)
                self.assertEqual(self.path.read_text(encoding="utf-8"), text)
        self.path.write_bytes(b'{"a": "\xff"}')
        self.assertIn("not UTF-8", editorext.bind_set({"editor": "code", "key": "indexing", "value": "on",
                                                       "digest": "new"}, self.ctx))
        self.path.unlink()
        target = self.tree.root / "elsewhere.json"
        target.write_text("{}", encoding="utf-8")
        os.symlink(target, self.path)
        self.assertIn("link", editorext.bind_set({"editor": "code", "key": "indexing", "value": "on",
                                                  "digest": "new"}, self.ctx))
        self.assertEqual(target.read_text(encoding="utf-8"), "{}")

    def test_a_file_that_changed_after_the_question_is_not_written(self):
        arguments = self.planned("type checking mode", "strict")
        changed = self.original.replace("14", "16")
        self.path.write_text(changed, encoding="utf-8")
        self.assertFalse(editorext.preview_set(arguments, self.ctx)[1])
        said = editorext.run_set(dict(arguments), self.ctx)
        self.assertEqual(said, "The settings file changed after you were asked, so I changed nothing. Say it again.")
        self.assertEqual(self.path.read_text(encoding="utf-8"), changed)
        self.assertFalse(editorext.verify_change(arguments, self.ctx, said)[0])

    @with_grant("file_write")
    def test_replace_refuses_a_file_that_moved_on_between_its_checks(self):
        loaded = jsonsettings.load(self.path)
        text = jsonsettings.edited(loaded, "a.b", True)
        self.path.write_text(self.original + " ", encoding="utf-8")
        with self.assertRaises(jsonsettings.Changed):
            jsonsettings.replace(self.path, text, loaded.digest, CancelToken())
        self.assertEqual(sorted(item.name for item in self.tree.user.iterdir()), ["settings.json"])

    @with_grant("file_write")
    def test_undo_refuses_when_the_value_moved_on_or_the_change_may_not_have_finished(self):
        arguments = self.planned("type checking mode", "strict")
        editorext.run_set(dict(arguments), self.ctx)
        self.path.write_text(self.path.read_text(encoding="utf-8").replace('"strict"', '"basic"'), encoding="utf-8")
        self.assertEqual(editorext.bind_undo({"entry": "new"}, self.ctx),
                         "python.analysis.typeCheckingMode changed since I set it, so I put nothing back.")
        journal.append(self.tree.state / "editor-settings.jsonl", "intent", "abcdef123456", editor="code",
                       path=str(self.path), key="python.analysis.indexing", old_present=False, old=None, new=True)
        self.assertIn("may not have finished", editorext.bind_undo({"entry": "new"}, self.ctx))
        journal.append(self.tree.state / "editor-settings.jsonl", "intent", "bbbbbb123456", editor="code",
                       path="/etc/passwd", key="python.analysis.indexing", old_present=False, old=None, new=True)
        journal.append(self.tree.state / "editor-settings.jsonl", "done", "bbbbbb123456")
        self.assertIn("another settings file", editorext.bind_undo({"entry": "new"}, self.ctx))

    @with_grant("file_write")
    def test_a_missing_settings_file_is_made_and_dry_run_writes_nothing(self):
        self.path.unlink()
        arguments = self.planned("indexing", "off")
        self.assertEqual(arguments["digest"], "absent")
        dry = self.tree.ctx(dry_run=True)
        self.assertIn("I would set", editorext.run_set(dict(arguments), dry))
        self.assertFalse(self.path.exists())
        editorext.run_set(dict(arguments), self.ctx)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), {"python.analysis.indexing": False})

    def test_stop_before_the_replace_writes_nothing_and_journals_why(self):
        arguments = self.planned("type checking mode", "strict")
        self.ctx.cancel.cancel()
        from voice_os.cancel import Cancelled

        with self.assertRaises(Cancelled):
            editorext.run_set(dict(arguments), self.ctx)
        self.assertEqual(self.path.read_text(encoding="utf-8"), self.original)


class WindowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tree = Tree(self)
        self.tree.standard()
        self.desk = Desk()
        self.code = self.desk.add("code Code", "app.py - OS - Visual Studio Code")
        self.desk.raise_(self.code)
        self.spawned: list[tuple[str, ...]] = []
        self.ctx = self.tree.ctx(self.desk)
        self.ctx.spawn = self.spawn
        for name in ("PAGE_SECONDS", "KEY_SECONDS"):
            patcher = mock.patch.object(editorext, name, 0.5)
            patcher.start()
            self.addCleanup(patcher.stop)

    def spawn(self, argv: tuple[str, ...]) -> None:
        self.spawned.append(argv)
        if argv[:2] == ("code", "--open-url") and argv[2] == "vscode:extension/ms-python.vscode-pylance":
            self.desk.windows[self.code]["title"] = "Extension: Pylance - OS - Visual Studio Code"

    def test_the_page_opens_through_vs_codes_own_link_and_its_title_is_checked(self):
        said = editorext.run_open_page({"editor": "code", "name": "pylance"}, self.ctx)
        self.assertEqual(said, "VS Code shows the page of Pylance.")
        self.assertEqual(self.spawned, [("code", "--open-url", "vscode:extension/ms-python.vscode-pylance")])
        self.assertEqual(editorext.verify_shown({}, self.ctx, said), (True, "active VS Code title 'Extension: Pylance'"))

    def test_an_extension_vs_code_does_not_list_is_not_opened(self):
        self.tree.extension("acme.loose-1.0.0", publisher="acme", name="loose", listed=False, displayName="Loose")
        said = editorext.run_open_page({"editor": "code", "name": "loose"}, self.ctx)
        self.assertIn("would look it up online", said)
        self.assertEqual(self.spawned, [])
        said = editorext.run_open_page({"editor": "code", "name": "python"}, self.ctx)
        self.assertEqual(said, "I could not confirm that VS Code shows Python's page.")
        self.assertFalse(editorext.verify_shown({}, self.ctx, said)[0])

    def test_the_settings_editor_opens_with_ctrl_comma_in_the_vs_code_window_in_use(self):
        def key(combo: str) -> None:
            self.desk.keys.append(combo)
            self.desk.windows[self.code]["title"] = "Settings - OS - Visual Studio Code"

        self.desk.key = key  # type: ignore[method-assign]
        with mock.patch("voice_os.keyactions.code_rebound", return_value=frozenset()):
            said = editorext.run_open_settings({"editor": "code"}, self.ctx)
        self.assertTrue(said.startswith("VS Code shows its settings editor."), said)
        self.assertEqual(self.desk.keys, ["ctrl+comma"])
        self.assertTrue(editorext.verify_shown({}, self.ctx, said)[0])

    def test_a_dry_run_opens_nothing_and_presses_nothing(self):
        dry = self.tree.ctx(self.desk, dry_run=True)
        dry.spawn = self.spawn
        self.assertEqual(editorext.run_open_page({"editor": "code", "name": "pylance"}, dry),
                         "VS Code would show the page of Pylance.")
        with mock.patch("voice_os.keyactions.code_rebound", return_value=frozenset()):
            self.assertEqual(editorext.run_open_settings({"editor": "code"}, dry),
                             "I would press Ctrl+Comma in VS Code to show its settings.")
        self.assertEqual((self.spawned, self.desk.keys), ([], []))

    def test_no_key_is_pressed_outside_vs_code_or_when_ctrl_comma_is_rebound(self):
        with mock.patch("voice_os.keyactions.code_rebound", return_value=frozenset({"ctrl+comma"})):
            self.assertIn("changes Ctrl+Comma", editorext.run_open_settings({"editor": "code"}, self.ctx))
        other = self.desk.add("mousepad Mousepad", "notes.txt - Mousepad")
        self.desk.raise_(other)
        with mock.patch("voice_os.keyactions.code_rebound", return_value=frozenset()):
            self.assertEqual(editorext.run_open_settings({"editor": "code"}, self.ctx),
                             "Use a VS Code window, then say that again.")
        self.assertEqual(self.desk.keys, [])


class PhraseTests(unittest.TestCase):
    def test_phrases_reach_the_pack_with_the_tier_set_here(self):
        from voice_os.controls import control_command
        from voice_os.registry import CAPABILITIES, tier_for

        cases = {
            "list my editor extensions": (editorext.LIST, {"editor": "code"}, 0),
            "which cursor extensions do i have": (editorext.LIST, {"editor": "cursor"}, 0),
            "describe extension pylance": (editorext.DESCRIBE, {"editor": "code", "name": "pylance"}, 0),
            "what does the git lens extension do": (editorext.DESCRIBE, {"editor": "code", "name": "git lens"}, 0),
            "show the settings of extension pylance": (editorext.SETTINGS, {"editor": "code", "name": "pylance"}, 0),
            "what commands does the pylance extension have": (editorext.COMMANDS,
                                                              {"editor": "code", "name": "pylance"}, 0),
            "what is the editor setting type checking mode": (editorext.READ,
                                                              {"editor": "code", "key": "type checking mode"}, 0),
            "show the page of extension pylance": (editorext.OPEN_PAGE, {"editor": "code", "name": "pylance"}, 1),
            "show the editor settings": (editorext.OPEN_SETTINGS, {"editor": "code"}, 1),
            "set editor setting type checking mode to strict": (editorext.SET, {
                "editor": "code", "key": "type checking mode", "value": "strict", "digest": "new"}, 2),
            "turn off the editor setting git autofetch": (editorext.SET, {
                "editor": "code", "key": "git autofetch", "value": "off", "digest": "new"}, 2),
            "undo the editor setting": (editorext.UNDO, {"entry": "new"}, 2),
        }
        for phrase, (name, arguments, tier) in cases.items():
            with self.subTest(phrase=phrase):
                found = control_command(phrase)
                assert found is not None
                self.assertEqual((found.capability, found.arguments), (name, arguments))
                self.assertEqual(tier_for(name, arguments, CAPABILITIES), tier)
        # Older phrases keep their meaning.
        self.assertEqual(control_command("what is my theme").capability, "theme_status")  # type: ignore[union-attr]
        self.assertEqual(control_command("list the extensions").capability, "read_options")  # type: ignore[union-attr]

    def test_grammar_phrases_are_in_the_grammar_and_their_words_in_the_small_model(self):
        from voice_os.parse import command_phrases

        grammar = set(command_phrases())
        for phrase in editorext.PACK.phrases():
            self.assertIn(phrase, grammar)
        try:
            import vosk
        except ImportError:
            self.skipTest("vosk is not installed")
        from voice_os.paths import COMMAND_MODEL

        if not (COMMAND_MODEL / "conf").is_dir():
            self.skipTest("the small command model is not present")
        vosk.SetLogLevel(-1)
        model = vosk.Model(str(COMMAND_MODEL))
        words = {word for phrase in editorext.PACK.phrases() for word in phrase.split()}
        self.assertEqual(sorted(word for word in words if model.vosk_model_find_word(word) < 0), [])

    def test_the_nav_modules_import_no_late_module_at_import_time(self):
        late = {"voice_os.controls", "voice_os.registry", "voice_os.runtime", "voice_os.parse", "voice_os.sites",
                "voice_os.ptt", "voice_os.agent", "voice_os.autopilot", "voice_os.panel", "voice_os.taskplan",
                "voice_os.fuzzy", "voice_os.keyactions", "voice_os.editor"}
        folder = Path(editorext.__file__).parent
        for path in [folder / "editorext.py", folder / "ossettings.py", *sorted((folder / "nav").glob("*.py"))]:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            top = {node.module for node in tree.body if isinstance(node, ast.ImportFrom) and node.module}
            top |= {alias.name for node in tree.body if isinstance(node, ast.Import) for alias in node.names}
            self.assertEqual(sorted(top & late), [], path.name)


class RuntimeTests(unittest.TestCase):
    """The whole path: the words, the bound file, the preview and approve, the write, its check, and undo."""

    def test_set_and_undo_through_the_runtime(self):
        from tests.test_controls import _actor

        tree = Tree(self)
        tree.standard()
        original = '{\n    "python.analysis.typeCheckingMode": "off"\n}\n'
        path = tree.settings(original)
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        actor = _actor(desk)
        actor.runtime.home = tree.home
        actor.runtime.nav_state_dir = tree.state
        actor.runtime.editor_builtin_dirs = [tree.builtin]
        said = actor.accept("set editor setting type checking mode to strict")
        self.assertEqual(said, "In VS Code's settings.json, python.analysis.typeCheckingMode changes from \"off\" to "
                               "\"strict\". A copy of the file is kept; undo the editor setting puts it back. Say "
                               "approve to set the VS Code setting python.analysis.typeCheckingMode to \"strict\".")
        self.assertEqual(path.read_text(encoding="utf-8"), original)
        said = actor.accept("approve")
        self.assertTrue(said.startswith('python.analysis.typeCheckingMode is now "strict"'), said)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"python.analysis.typeCheckingMode": "strict"})
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), (editorext.SET, True))
        said = actor.accept("undo the editor setting")
        self.assertTrue(said.endswith("Say approve to put the last editor setting change back."), said)
        self.assertTrue(actor.accept("approve").endswith('is back to "off".'))
        self.assertEqual(path.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()


class GuardTests(unittest.TestCase):
    """Review of fb898c3, high: voice could turn off a coding agent's permission prompts with one approval."""

    @staticmethod
    def declared(key: str, extension: str, description: str = "", types: tuple[str, ...] = ("boolean",)
                 ) -> manifests.Declared:
        return manifests.Declared(key, types, (), True, False, "", description, None, None, False, extension)

    def test_the_settings_the_review_changed_by_voice_are_refused(self):
        # Keys as the real manifests on Ahmad's machine declare them (Claude Code 2.1.327, Copilot Chat, GitLens, Git,
        # Azure Functions, App Service, js-debug).
        cases = {
            ("claudeCode.initialPermissionMode", "anthropic.claude-code"): editorext.AGENT,
            ("claudeCode.allowDangerouslySkipPermissions", "anthropic.claude-code"): editorext.AGENT,
            ("github.copilot.chat.cli.sandbox.enabled", "github.copilot-chat"): editorext.AGENT,
            ("chatgpt.openOnStartup", "openai.chatgpt"): editorext.AGENT,
            ("gitlens.liveshare.allowGuestAccess", "eamodio.gitlens"): editorext.GUARDED,
            ("git.allowNoVerifyCommit", "vscode.git"): editorext.GUARDED,
            ("azureFunctions.enableRemoteDebugging", "ms-azuretools.vscode-azurefunctions"): editorext.GUARDED,
            ("appService.showDeployConfirmation", "ms-azuretools.vscode-azureappservice"): editorext.GUARDED,
            ("debug.javascript.automaticallyTunnelRemoteServer", "ms-vscode.js-debug"): editorext.GUARDED,
        }
        for (key, extension), refusal in cases.items():
            with self.subTest(key=key):
                self.assertEqual(editorext.guard(self.declared(key, extension)), refusal)

    def test_a_harmless_key_whose_description_says_it_is_risky_is_refused(self):
        for description in ("Start in this mode. bypassPermissions skips every prompt.",
                            "Run the tool's commands without asking.", "Dangerous: use only in a sandbox.",
                            "Automatically approve file edits.", "Lets a remote machine attach."):
            with self.subTest(description=description):
                self.assertEqual(editorext.guard(self.declared("tool.startMode", "some.tool", description)),
                                 editorext.GUARDED)

    def test_ai_and_chat_extensions_and_their_tool_settings_are_refused(self):
        # Review re-check of 0139db7: "turn off editor setting read only" switched off the Azure MCP server's read-only
        # mode: neither its id nor its words were listed. Its manifest says category "AI".
        mcp = manifests.Declared("azureMcp.readOnly", ("boolean",), (), True, True, "",
                                 "Restrict the server to operations that do not change resources.", None, None,
                                 False, "ms-azuretools.vscode-azure-mcp-server", categories=("AI",))
        self.assertEqual(editorext.guard(mcp), editorext.AGENT)
        for key, extension in (("gitlens.gitkraken.mcp.autoEnabled", "eamodio.gitlens"),
                               ("windowsaistudio.enableManagedHarnessAgent", "ms-windows-ai-studio.windows-ai-studio"),
                               ("jsts-chat-features.skills.enabled", "ms-vscode.js-ts-chat"),
                               ("gitlens.ai.openInAgent", "eamodio.gitlens")):
            with self.subTest(key=key):
                self.assertNotEqual(editorext.guard(self.declared(key, extension)), "")

    def test_a_risky_word_past_the_spoken_description_still_refuses(self):
        long = "Shows the panel. " * 40 + "Allows the agent to run tools without asking."
        setting = manifests.Declared("tool.panelMode", ("boolean",), (), True, False, "", long[:400], None, None,
                                     False, "some.tool", risk=long)
        self.assertEqual(editorext.guard(setting), editorext.GUARDED)

    def test_ordinary_settings_stay_changeable(self):
        for key, extension in (("python.analysis.typeCheckingMode", "ms-python.vscode-pylance"),
                               ("python.analysis.indexing", "ms-python.vscode-pylance"),
                               ("git.autofetch", "vscode.git"), ("gitlens.codeLens.enabled", "eamodio.gitlens")):
            with self.subTest(key=key):
                self.assertEqual(editorext.guard(self.declared(key, extension, "How strict type checks are.")), "")

    def test_an_agent_setting_is_refused_before_anything_is_asked_or_written(self):
        tree = Tree(self)
        tree.standard()
        tree.extension("anthropic.claude-code-2.1.327", publisher="anthropic", name="claude-code",
                       displayName="Claude Code", contributes={"configuration": {"properties": {
                           "claudeCode.initialPermissionMode": {
                               "type": "string", "enum": ["default", "acceptEdits", "plan", "bypassPermissions"],
                               "default": "default", "description": "The permission mode new sessions start in."},
                           "claudeCode.allowDangerouslySkipPermissions": {"type": "boolean", "default": False}}}})
        manifests._CACHE.clear()
        original = '{\n    "editor.fontSize": 14\n}\n'
        path = tree.settings(original)
        ctx = tree.ctx()
        for key, value in (("initial permission mode", "bypass permissions"),
                           ("allow dangerously skip permissions", "on")):
            with self.subTest(key=key):
                said = editorext.bind_set({"editor": "code", "key": key, "value": value, "digest": "new"}, ctx)
                self.assertIn(editorext.AGENT, said)
        self.assertEqual(path.read_text(encoding="utf-8"), original)
        manifests._CACHE.clear()

    def test_a_number_too_large_for_a_float_is_no_bound_not_a_crash(self):
        self.assertIsNone(manifests._number(10 ** 400))
        self.assertEqual(manifests._number(5), 5.0)
