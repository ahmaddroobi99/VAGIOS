"""GATE-2 step 7 (E9, E10; Ahmad, 2026-11-18: "dormant code is not automatically safe"): disabled, and shown
unbypassable.

- E9: ``ExtensionInstaller.install(query)``, an unchecked lookup-and-install with no caller, is gone and stays gone;
  ``install_addon`` is called only from voice_os.installcap's approved tier-3 ``install_extension`` step, and refuses
  outside that step's grant even with the effect guard off, before anything is opened.
- E10: ``stt._download_with_python``, a model download with no caller, is gone; ``stt`` imports no network module, and
  ``ensure_model`` refuses (tests/test_readiness.py).

Fakes only: nothing is opened, downloaded or installed.
"""

from __future__ import annotations

import ast
import unittest
from unittest import mock

from tests.test_authgate import SRC
from voice_os import authgate, stt
from voice_os.amo import Addon
from voice_os.approvals import Broker
from voice_os.authz import AuthorisationRequest
from voice_os.extension import ExtensionInstaller

NETWORK = frozenset({"urllib", "http", "socket", "ssl", "ftplib", "requests", "httpx", "aiohttp", "smtplib"})
ADDON = Addon("uBlock Origin", "ublock-origin", "uBlock0@raymondhill.net", "https://example/addon",
              "https://example/file.xpi")


class Reached(Exception):
    """Raised by a stand-in for the install's first step: the gateway's check let it through."""


def _tree(name: str) -> ast.Module:
    return ast.parse((SRC / f"{name}.py").read_text(encoding="utf-8"))


class GoneTests(unittest.TestCase):
    def test_the_unchecked_install_and_the_downloader_are_gone_and_stt_imports_no_network_module(self):
        installer = next(node for node in ast.walk(_tree("extension"))
                         if isinstance(node, ast.ClassDef) and node.name == "ExtensionInstaller")
        methods = {node.name for node in installer.body if isinstance(node, ast.FunctionDef)}
        self.assertNotIn("install", methods)
        self.assertIn("install_addon", methods)
        functions = {node.name for node in ast.walk(_tree("stt")) if isinstance(node, ast.FunctionDef)}
        self.assertNotIn("_download_with_python", functions)
        imported = {alias.name.split(".")[0] for node in ast.walk(_tree("stt")) if isinstance(node, ast.Import)
                    for alias in node.names}
        imported |= {(node.module or "").split(".")[0] for node in ast.walk(_tree("stt"))
                     if isinstance(node, ast.ImportFrom)}
        self.assertFalse(imported & NETWORK, imported)
        self.assertFalse(hasattr(stt, "_download_with_python"))

    def test_install_addon_is_called_only_from_the_approved_install_step(self):
        callers = []
        for path in sorted(SRC.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for function in ast.walk(tree):
                if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for node in ast.walk(function):
                    if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "install_addon":
                        callers.append(f"{path.stem}:{function.name}")
        self.assertTrue(callers)
        self.assertEqual({caller.split(":")[0] for caller in callers}, {"installcap"}, callers)


class GrantCheckTests(unittest.TestCase):
    def _installer(self) -> ExtensionInstaller:
        installer = ExtensionInstaller(object(), object(), lambda _text: None)
        installer._check = mock.Mock(side_effect=Reached())  # type: ignore[method-assign]
        return installer

    def test_a_direct_call_is_refused_before_anything_is_opened(self):
        installer = self._installer()
        with self.assertRaises(authgate.Unauthorised):
            installer.install_addon(ADDON)
        installer._check.assert_not_called()  # type: ignore[attr-defined]

    def test_only_the_approved_install_step_s_grant_lets_it_go_on(self):
        gateway = authgate.Gateway(Broker(), registry_tier=lambda name: {"install_extension": 3, "open_app": 1}.get(name),
                                   effects=authgate.EffectLog.memory())

        def granted(capability: str, tier: int):
            request = AuthorisationRequest(owner="runtime", capability=capability, tier=tier, tier_source="registry",
                                           arguments={}, summary="", seconds=15.0, read_only=False, dry_run=False)
            decision = gateway.authorise(request)
            if decision.grant is not None:
                return decision.grant
            return gateway.confirm(decision, "approve submit", {}, tier, capability)

        installer = self._installer()
        other = granted("open_app", 1)
        with self.assertRaises(authgate.Unauthorised), gateway.executing(other):
            installer.install_addon(ADDON)
        install = granted("install_extension", 3)
        with self.assertRaises(Reached), gateway.executing(install):
            installer.install_addon(ADDON)


if __name__ == "__main__":
    unittest.main()
