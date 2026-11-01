"""Choosing a local model from what is installed and what fits in memory; no server, no model is loaded."""

from __future__ import annotations

import unittest
from typing import Any

from voice_os.models import RUNNER_MIB, SAFETY_MIB, ModelManager

MIB = 1024 * 1024
URL = "http://127.0.0.1:11434"


def _shape(layers: int, heads: int, width: int) -> dict[str, Any]:
    return {"details": {"family": "qwen3"}, "model_info": {
        "general.architecture": "qwen3", "qwen3.block_count": layers,
        "qwen3.attention.head_count_kv": heads, "qwen3.attention.key_length": width}}


class FakeOllama:
    def __init__(self, models: list[tuple[str, int]], loaded: tuple[str, ...] = (), shapes: dict[str, Any] | None = None,
                 down: bool = False, embed: tuple[str, ...] = ()) -> None:
        self.models = models
        self.loaded = loaded
        self.shapes = shapes or {}
        self.down = down
        self.embed = embed
        self.calls: list[tuple[str, str]] = []

    def __call__(self, url: str, path: str, body: dict[str, Any] | None, timeout: float) -> dict[str, Any]:
        self.calls.append((url, path))
        if self.down:
            raise ConnectionRefusedError("down")
        if path == "/api/tags":
            return {"models": [
                {"name": name, "size": size, "details": {"parameter_size": "x", "quantization_level": "Q4_K_M"},
                 "capabilities": ["embedding"] if name in self.embed else ["completion", "tools"]}
                for name, size in self.models]}
        if path == "/api/ps":
            return {"models": [{"name": name} for name in self.loaded]}
        if path == "/api/show":
            assert body is not None
            if body["model"] not in self.shapes:
                raise ValueError("no metadata")
            return dict(self.shapes[body["model"]])
        if path == "/api/generate":
            return {"done": True}
        raise AssertionError(path)


QWEN_4B = ("qwen3:4b", 2_497_293_931)
QWEN_06 = ("qwen3:0.6b", 522_000_000)
QWEN_17 = ("qwen3:1.7b", 1_400_000_000)
SHAPES = {"qwen3:4b": _shape(36, 8, 128), "qwen3:0.6b": _shape(28, 8, 128), "qwen3:1.7b": _shape(28, 8, 128)}


def _manager(fake: FakeOllama, wanted: str = "qwen3:0.6b", free: int = 8000, url: str = URL,
             clock: list[float] | None = None) -> ModelManager:
    now = clock if clock is not None else [0.0]
    return ModelManager(lambda: (wanted, url), lambda: free, fake, clock=lambda: now[0], metrics=None)


class ModelManagerTests(unittest.TestCase):
    def test_the_cache_estimate_comes_from_the_models_own_shape(self):
        manager = _manager(FakeOllama([QWEN_4B], shapes=SHAPES))
        installed = manager.installed(URL)
        assert not isinstance(installed, str)
        # 2 × 36 layers × 8 heads × 128 wide × 2 bytes × 3,072 tokens = 432 MiB.
        self.assertEqual(manager.cache_mib(URL, installed[0]), 432)
        self.assertEqual(manager.need_mib(URL, installed[0]), 2381 + 432 + RUNNER_MIB + SAFETY_MIB)

    def test_without_metadata_the_cache_is_charged_fifteen_percent_of_the_file(self):
        manager = _manager(FakeOllama([QWEN_4B]))
        installed = manager.installed(URL)
        assert not isinstance(installed, str)
        self.assertEqual(manager.cache_mib(URL, installed[0]), int(2_497_293_931 * 0.15) // MIB)

    def test_the_configured_model_is_used_when_it_fits(self):
        choice = _manager(FakeOllama([QWEN_06, QWEN_4B], shapes=SHAPES), wanted="qwen3:4b", free=4000).choose()
        self.assertEqual((choice.model, choice.loaded, choice.reason), ("qwen3:4b", False, "qwen3:4b is configured and fits."))

    def test_the_largest_model_that_fits_when_the_configured_one_does_not(self):
        fake = FakeOllama([QWEN_06, QWEN_17, QWEN_4B], shapes=SHAPES)
        choice = _manager(fake, wanted="qwen3:4b", free=2600).choose()
        self.assertEqual(choice.model, "qwen3:1.7b")
        self.assertTrue(choice.reason.startswith("Using qwen3:1.7b, the largest model that fits; qwen3:4b needs 3.5 GB"), choice.reason)

    def test_a_missing_configured_model_falls_back_and_says_so(self):
        choice = _manager(FakeOllama([QWEN_4B], shapes=SHAPES), wanted="qwen3:0.6b", free=4000).choose()
        self.assertEqual(choice.model, "qwen3:4b")
        self.assertIn("qwen3:0.6b is not installed", choice.reason)

    def test_nothing_fits_names_the_smallest_need_and_loads_nothing(self):
        fake = FakeOllama([QWEN_4B], shapes=SHAPES)
        choice = _manager(fake, wanted="qwen3:0.6b", free=1024).choose()
        self.assertFalse(choice.ready)
        self.assertEqual(choice.reason, "Memory is too low to load a local model: 1024 MiB free, 3613 MiB needed for qwen3:4b. "
                                        "qwen3:0.6b is not installed.")
        self.assertNotIn((URL, "/api/chat"), fake.calls)

    def test_a_loaded_model_needs_no_more_memory_and_is_not_loaded_twice(self):
        fake = FakeOllama([QWEN_06, QWEN_4B], loaded=("qwen3:4b",), shapes=SHAPES)
        choice = _manager(fake, wanted="qwen3:4b", free=300).choose()
        self.assertEqual((choice.model, choice.loaded, choice.need_mib), ("qwen3:4b", True, 0))
        # The configured model does not fit, another is loaded: use the loaded one rather than load a second.
        choice = _manager(FakeOllama([QWEN_06, QWEN_4B], loaded=("qwen3:0.6b",), shapes=SHAPES), wanted="qwen3:4b", free=1000).choose()
        self.assertEqual((choice.model, choice.loaded), ("qwen3:0.6b", True))

    def test_embedding_models_are_never_chosen(self):
        fake = FakeOllama([("nomic-embed-text:latest", 270_000_000)], embed=("nomic-embed-text:latest",))
        choice = _manager(fake, free=8000).choose()
        self.assertFalse(choice.ready)
        self.assertIn("No local chat model is installed", choice.reason)

    def test_a_stopped_server_or_a_remote_address(self):
        self.assertEqual(_manager(FakeOllama([], down=True)).choose().reason,
                         "The local model server is not running. Start Ollama first.")
        fake = FakeOllama([QWEN_06])
        self.assertEqual(_manager(fake, url="http://example.com:11434").choose().reason,
                         "The local model address must be on this computer.")
        self.assertEqual(fake.calls, [])

    def test_the_installed_list_is_cached_briefly(self):
        fake = FakeOllama([QWEN_06], shapes=SHAPES)
        clock = [0.0]
        manager = _manager(fake, clock=clock)
        manager.choose()
        manager.choose()
        self.assertEqual(sum(1 for _url, path in fake.calls if path == "/api/tags"), 1)
        clock[0] = 31.0
        manager.choose()
        self.assertEqual(sum(1 for _url, path in fake.calls if path == "/api/tags"), 2)

    def test_status_lines(self):
        ready = _manager(FakeOllama([QWEN_06], shapes=SHAPES), free=4000).status_line()
        self.assertEqual(ready, "Local model: qwen3:0.6b, loads when asked, 1.6 GB of 3.9 GB free. "
                                "qwen3:0.6b is configured and fits. Installed: qwen3:0.6b (0.5 GB).")
        short = _manager(FakeOllama([QWEN_4B], shapes=SHAPES), free=1000).status_line()
        self.assertTrue(short.startswith("No local model can answer now. Memory is too low"), short)
        self.assertTrue(short.endswith("Installed: qwen3:4b (2.3 GB). Fixed commands still work."), short)

    def test_release_asks_for_an_unload(self):
        fake = FakeOllama([QWEN_06])
        self.assertTrue(_manager(fake).release("qwen3:0.6b"))
        self.assertIn((URL, "/api/generate"), fake.calls)
        self.assertFalse(_manager(FakeOllama([], down=True)).release("qwen3:0.6b"))


if __name__ == "__main__":
    unittest.main()
