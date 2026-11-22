"""The console, the Studio and the Theater cannot act on the desktop (docs/aios/GENERAL_OS_DESIGN.md §2, §3, §5).

Ahmad's RC1 plan (2026-11-17): "Ensure Console remains read-only and Theater simulations cannot execute real desktop
actions", "Check that Studio and Theater cannot bypass execution permissions". These tests hold that by construction,
read from the source with ``ast``:

- the Studio and the Theater import nothing of Voice OS but their own package and a short list of readers (no
  registry, runtime, desktop, keys, clicks, dictation, apps, browser or agent module);
- the console imports only its readers: the capability catalogue is read through ``installcap`` and ``packs`` inside
  ``console.catalog``, and ``console.pack`` declares its one capability through ``packs`` like every other pack;
- the only modules that may start a process are the two git readers and the console's browser opener; every git
  command they run is named by a literal subcommand from a read-only list.
"""

from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "voice_os"
STDLIB = frozenset(sys.stdlib_module_names)

# What each package may import from Voice OS outside itself, by module (None: any module of the package).
ALLOWED: dict[str, dict[str | None, frozenset[str]]] = {
    "studio": {None: frozenset({"voice_os.paths"}), "web": frozenset({"voice_os.paths", "voice_os.files"}),
               "gitcmd": frozenset({"voice_os.paths", "voice_os.readgit"})},
    "theater": {None: frozenset({"voice_os.paths"}), "source": frozenset({"voice_os.paths", "voice_os.readgit"})},
    "console": {None: frozenset({"voice_os.paths", "voice_os.contracts"}),
                "catalog": frozenset({"voice_os.paths", "voice_os.contracts", "voice_os.packs",
                                      "voice_os.installcap"}),
                "pack": frozenset({"voice_os.paths", "voice_os.contracts", "voice_os.packs"}),
                # GATE-3 (A8): its browser opener is the open_console capability's spawn primitive, checked by the
                # effect guard (voice_os.authgate.require); the typed `voice-os console` opens through open_own.
                "cli": frozenset({"voice_os.paths", "voice_os.contracts", "voice_os.authgate"})},
}
# The modules that may start a process, and why.
PROCESS_MODULES = {
    "studio/gitcmd.py": "git, read-only, for the Studio's history",
    "theater/source.py": "git, read-only, for file text at a version",
    "console/cli.py": "xdg-open or Firefox, to show the console's own page",
}
READ_ONLY_GIT = frozenset({"rev-parse", "rev-list", "log", "ls-files", "ls-tree", "cat-file", "show"})
PROCESS_NAMES = frozenset({"subprocess", "pty", "multiprocessing"})
OS_ACTIONS = frozenset({"system", "popen", "spawnl", "spawnv", "spawnlp", "spawnvp", "execv", "execvp", "execl",
                        "execlp", "fork", "forkpty", "kill", "killpg"})


def _modules(package: str) -> list[Path]:
    return sorted((SRC / package).rglob("*.py"))


def _imports(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            if node.module == "voice_os":
                found.update(f"voice_os.{alias.name}" for alias in node.names)
            else:
                found.add(node.module)
    return found


class IsolationTests(unittest.TestCase):
    def test_each_package_imports_only_its_own_modules_and_its_readers(self) -> None:
        for package, rules in ALLOWED.items():
            own = f"voice_os.{package}"
            for path in _modules(package):
                stem = path.stem
                allowed = rules.get(stem, rules[None])
                for name in sorted(_imports(ast.parse(path.read_text(encoding="utf-8")))):
                    with self.subTest(module=str(path.relative_to(SRC)), imports=name):
                        if name.split(".")[0] != "voice_os":
                            self.assertIn(name.split(".")[0], STDLIB, "a third-party import")
                            continue
                        self.assertTrue(name == own or name.startswith(own + ".") or name in allowed,
                                        f"{name} is not one of {package}'s readers")

    def test_only_the_named_modules_can_start_a_process(self) -> None:
        for package in ALLOWED:
            for path in _modules(package):
                where = str(path.relative_to(SRC))
                tree = ast.parse(path.read_text(encoding="utf-8"))
                starts = {name.split(".")[0] for name in _imports(tree)} & PROCESS_NAMES
                os_calls = {node.attr for node in ast.walk(tree)
                            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                            and node.value.id == "os" and node.attr in OS_ACTIONS}
                with self.subTest(module=where):
                    if where in PROCESS_MODULES:
                        self.assertEqual(os_calls, set())
                        continue
                    self.assertEqual(starts | os_calls, set(), f"{where} may not start or signal a process")

    def test_every_git_command_is_a_literal_read_only_subcommand(self) -> None:
        calls = 0
        for where in ("studio", "theater"):
            for path in _modules(where):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Call):
                        continue
                    func = node.func
                    name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
                    owner = func.value.id if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) else ""
                    if name == "_git" or (name == "run" and (owner == "gitcmd" or path.name == "gitcmd.py")
                                          and not owner == "subprocess"):
                        index = 0 if name == "_git" else 1
                        if path.name == "gitcmd.py" and name == "run" and len(node.args) <= index:
                            continue
                        argument = node.args[index] if len(node.args) > index else None
                        with self.subTest(module=str(path.relative_to(SRC)), line=node.lineno):
                            self.assertIsInstance(argument, ast.Constant, "the git subcommand must be a literal")
                            assert isinstance(argument, ast.Constant)
                            self.assertIn(argument.value, READ_ONLY_GIT)
                            calls += 1
        self.assertGreaterEqual(calls, 8, "the scan found the Studio's and the Theater's git commands")

    def test_the_git_readers_go_through_the_hardened_reader(self) -> None:
        # Review of fb898c3: a repository's own config ran a program (log.showSignature + gpg.program; a partial
        # clone's lazy fetch through core.sshCommand). Both readers must use voice_os.readgit.prepare.
        from voice_os import readgit

        for where in ("studio/gitcmd.py", "theater/source.py"):
            with self.subTest(module=where):
                text = (SRC / where).read_text(encoding="utf-8")
                self.assertIn("readgit.prepare(", text)
                for verb in ("checkout", "reset", "clean", "stash", "fetch", "pull", "push", "commit", "merge"):
                    self.assertNotIn(f'"{verb}"', text)
        config = dict(readgit.SAFE_CONFIG)
        for key, value in (("protocol.allow", "never"), ("core.fsmonitor", "false"), ("log.showSignature", "false"),
                           ("gpg.program", "false"), ("core.sshCommand", "false"), ("core.hooksPath", "/dev/null")):
            with self.subTest(key=key):
                self.assertEqual(config.get(key), value)
        self.assertEqual(readgit.environment({"GIT_DIR": "/elsewhere"}).get("GIT_NO_LAZY_FETCH"), "1")
        self.assertNotIn("GIT_DIR", readgit.environment({"GIT_DIR": "/elsewhere"}))

    def test_the_console_answers_only_get(self) -> None:
        server = (SRC / "console" / "server.py").read_text(encoding="utf-8")
        tree = ast.parse(server)
        handlers = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
                    and node.name.startswith("do_")}
        self.assertIn("do_GET", handlers)
        for other in handlers - {"do_GET", "do_HEAD"}:
            with self.subTest(handler=other):
                body = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == other)
                self.assertIn("405", ast.unparse(body), f"{other} must refuse with 405")


if __name__ == "__main__":
    unittest.main()
