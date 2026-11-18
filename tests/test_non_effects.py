"""GATE-2 step 8: proofs that two kinds of code the sink inventory found outside the gateway act on nothing of the
person's (RECONCILIATION §2, M1 and M7).

- M1: binding a step before its question (``start_agent_job``, ``start_agent_pipeline``, move, organise, rename, and
  set or undo a desktop setting) writes nothing outside Voice OS's state folder and starts only read-only probes: every
  process it starts and every file it writes is recorded with the primitives patched, in a temporary home.
- M7: no product module imports the developer gate's modules (``devgate``, ``devgit``, ``devlogs``): only the
  developer's typed ``scripts/gate.py`` reaches them.

Fakes only: the processes are recorded, never run; temporary folders only.
"""

from __future__ import annotations

import ast
import builtins
import os
import shutil
import subprocess
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from unittest import mock

from tests.test_authgate import SRC

DEVELOPER = frozenset({"devgate", "devgit", "devlogs"})
PRODUCT = ("__main__", "ptt", "runtime", "panel", "engine", "listen", "packs", "console", "studio", "theater")
# What a binder may start: a read of a version or a help text, or a settings read (never a set or a reset).
READ_ONLY = ("--version", "--help", "-h", "help", "get", "-v", "list-recursively", "list-keys", "-l")
WRITE_MODES = frozenset("wax+")


def _imports(tree: ast.Module) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name.removeprefix("voice_os.").split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = (node.module or "").removeprefix("voice_os").lstrip(".")
            found.add(module.split(".")[0])
            if module == "":
                found.update(alias.name for alias in node.names)
    return found


class DeveloperGateTests(unittest.TestCase):
    def test_no_product_module_imports_the_developer_gate(self):
        offenders = []
        for path in sorted(SRC.rglob("*.py")):
            module = ".".join(path.relative_to(SRC).with_suffix("").parts)
            if module.split(".")[0] in DEVELOPER:
                continue
            product = module.split(".")[0] in PRODUCT or module.startswith("pack") or module in {"__main__"}
            used = _imports(ast.parse(path.read_text(encoding="utf-8"))) & DEVELOPER
            if used and product:
                offenders.append(f"{module}: {sorted(used)}")
            elif used:
                offenders.append(f"{module} (not a product entry point, but in src): {sorted(used)}")
        self.assertEqual(offenders, [])


class Recorder:
    """The process and file primitives a binder could use, recorded instead of run (a write is kept to the temporary
    home or the state folder, which is all a binder may touch)."""

    def __init__(self, allowed: tuple[Path, ...]) -> None:
        self.allowed = allowed
        self.started: list[list[str]] = []
        self.written: list[str] = []
        self._open = builtins.open

    def _argv(self, args: object) -> list[str]:
        return [str(part) for part in args] if isinstance(args, (list, tuple)) else [str(args)]

    def run(self, args: object, *_a: object, **_k: object) -> subprocess.CompletedProcess[str]:
        self.started.append(self._argv(args))
        return subprocess.CompletedProcess(self._argv(args), 0, "", "")

    def popen(self, args: object, *_a: object, **_k: object) -> object:
        self.started.append(self._argv(args))
        raise OSError("not started in a test")

    def _inside(self, file: object) -> bool:
        return isinstance(file, (str, os.PathLike)) and any(
            Path(file).resolve().is_relative_to(root.resolve()) for root in self.allowed)

    def opened(self, file: object, mode: str = "r", *a: object, **k: object) -> object:
        if WRITE_MODES & set(mode):
            self.written.append(str(file))
            if not self._inside(file):
                raise PermissionError(f"a test refuses a write to {file}")  # recorded, never made
        return self._open(file, mode, *a, **k)  # type: ignore[call-overload]

    def wrote(self, name: str):
        real = getattr(Path, name)

        def write(path: Path, *a: object, **k: object) -> object:
            self.written.append(str(path))
            if not self._inside(path):
                raise PermissionError(f"a test refuses a write to {path}")
            return real(path, *a, **k)
        return write


class BindTests(unittest.TestCase):
    def test_binding_writes_only_voice_os_state_and_starts_only_read_only_probes(self):
        from tests.test_m1 import Desk
        from voice_os import paths
        from voice_os.cancel import CancelToken
        from voice_os.runtime import Runtime

        home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, home, True)
        state = home / "state"
        for folder in ("Downloads", "Documents", "Pictures", "Desktop"):
            (home / folder).mkdir()
        (home / "Downloads" / "report.pdf").write_text("x")
        (home / "Downloads" / "photo.jpg").write_text("x")
        recorder = Recorder((home,))  # the temporary state folder is inside it
        # Each step planned from the person's words, so its binder runs with the arguments it really gets
        # (Runtime.spec_for binds the step before any question, outside Gateway.executing).
        phrases = {
            "start_agent_job": "ask claude code to review the tests of this project",
            "start_agent_pipeline": "ask codex to find why the tests fail, then ask claude code to review that answer",
            "move_files": "move the pdf files from downloads to documents",
            "organize_files": "organize my downloads",
            "rename_files": "rename the photos in downloads",
            "set_os_setting": "turn on dark mode",
            "undo_os_setting": "undo the last setting change",
        }
        bound: dict[str, str] = {}
        # Every module that took the state folder by value is pointed at the temporary one too.
        import sys

        stated = [mock.patch.object(module, "STATE", state) for name, module in list(sys.modules.items())
                  if name.startswith("voice_os") and getattr(module, "STATE", None) == paths.STATE]
        for patch in stated:
            patch.start()
            self.addCleanup(patch.stop)
        with mock.patch.dict(os.environ, {"HOME": str(home)}), mock.patch.object(paths, "STATE", state), \
                mock.patch("subprocess.run", side_effect=recorder.run), \
                mock.patch("subprocess.check_output", side_effect=lambda args, *a, **k: recorder.run(args).stdout), \
                mock.patch("subprocess.Popen", side_effect=recorder.popen), \
                mock.patch("builtins.open", side_effect=recorder.opened), \
                mock.patch.object(Path, "write_text", recorder.wrote("write_text")), \
                mock.patch.object(Path, "write_bytes", recorder.wrote("write_bytes")):
            runtime = Runtime(Desk(), CancelToken(), dry_run=True, gateway=memory_gateway())
            for name, phrase in phrases.items():
                try:
                    spec = runtime.spec_for(phrase)
                    bound[name] = spec if isinstance(spec, str) else f"{getattr(spec, 'capability', spec)} bound"
                except Exception as error:  # a binder that cannot bind here still must not act
                    bound[name] = f"raised {type(error).__name__}"
        self.bound = bound  # what each binder said, for a reader of a failure
        self.assertTrue(any(not said.startswith("raised") for said in bound.values()), bound)
        outside = [path for path in recorder.written
                   if not any(Path(path).resolve().is_relative_to(root.resolve()) for root in (state, home))]
        self.assertEqual(outside, [], "a binder wrote outside the state folder and the temporary home")
        in_home = [path for path in recorder.written if not Path(path).resolve().is_relative_to(state.resolve())]
        self.assertEqual(in_home, [], "a binder wrote one of the person's files")
        acting = [argv for argv in recorder.started if not any(word in argv for word in READ_ONLY)]
        self.assertEqual(acting, [], f"a binder started a process that is not a read-only probe: {bound}")


if __name__ == "__main__":
    unittest.main()
