"""Which local model to use: chosen from what is installed and what fits in free memory now.

Ollama on this computer lists its models (/api/tags), what it has loaded
(/api/ps), and each model's shape (/api/show). A model's memory need is its
file, plus its attention cache for the context window, plus a runner
allowance and a safety margin that keeps the machine above earlyoom's
threshold. The attention cache is 2 (keys and values) × layers × KV heads ×
head width × 2 bytes (f16) per token, read from the model's own metadata
(the KV-cache size formula of grouped-query attention, Ainslie et al. 2023);
a model without that metadata is charged 15% of its file. A model that is
already loaded needs nothing more, so it is never loaded twice.

The order of choice: the configured model (config/local-model.txt) when it
is installed and fits; else a chat model that is already loaded; else the
largest installed chat model that fits; else none, with the reason spoken.
Embedding-only models are never chosen. Nothing is downloaded or installed.
Metrics (model, timings, token counts, memory) go to state/logs/models.jsonl,
mode 600; prompts and answers never do.
"""

from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voice_os.paths import STATE, private_dir

# Runner process and compute buffers beyond weights and cache (llama.cpp graph, measured order of magnitude).
RUNNER_MIB = 200
# What must stay free after loading; earlyoom here acts near 480 MiB available.
SAFETY_MIB = 600
# Installed and loaded lists are read again after this many seconds.
CACHE_SECONDS = 30.0
METRICS = STATE / "logs" / "models.jsonl"
METRICS_LIMIT = 256_000
LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})

Fetch = Callable[[str, str, dict[str, Any] | None, float], dict[str, Any]]


def http_fetch(url: str, path: str, body: dict[str, Any] | None, timeout: float) -> dict[str, Any]:
    """GET (no body) or POST JSON to the Ollama server; the parsed reply."""
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url.rstrip("/") + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - loopback only, checked by callers
        result: dict[str, Any] = json.loads(response.read().decode("utf-8"))
    return result


def available_mib(meminfo: Path = Path("/proc/meminfo")) -> int:
    """MemAvailable in MiB; swap is not counted, because a model in swap stalls the desktop."""
    try:
        for line in meminfo.read_text(encoding="ascii").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        return 0
    return 0


@dataclass(frozen=True)
class Installed:
    name: str
    size_bytes: int
    parameter_size: str = ""
    quantization: str = ""
    chat: bool = True
    # Served from Ollama's cloud (a "-cloud" or ":cloud" name, or a remote host in /api/tags), not run here: never the
    # local route's model (GATE-2 fix round 1, I-3).
    remote: bool = False

    @property
    def size_mib(self) -> int:
        return self.size_bytes // (1024 * 1024)


@dataclass(frozen=True)
class Choice:
    """The model to use now, or none ("" model) and why."""

    model: str
    url: str
    need_mib: int
    free_mib: int
    loaded: bool
    reason: str
    installed: tuple[Installed, ...] = ()

    @property
    def ready(self) -> bool:
        return bool(self.model)


def _is_remote(item: dict[str, Any]) -> bool:
    """True for an Ollama model served from ollama.com rather than run on this computer (I-3)."""
    name = str(item.get("name") or item.get("model") or "")
    return name.endswith(("-cloud", ":cloud")) or bool(item.get("remote_host") or item.get("remote_model"))


def _is_chat(item: dict[str, Any]) -> bool:
    capabilities = item.get("capabilities")
    if isinstance(capabilities, list) and capabilities:
        return "completion" in capabilities
    details = item.get("details") or {}
    family = str(details.get("family") or "") if isinstance(details, dict) else ""
    return "embed" not in str(item.get("name") or "") and "bert" not in family


def _gib(mib: int) -> str:
    return f"{mib / 1024:.1f} GB"


class ModelManager:
    """Discovers local models and picks one that fits; all I/O is passed in, so tests need no server."""

    def __init__(
        self,
        settings: Callable[[], tuple[str, str]],
        free_mib: Callable[[], int] = available_mib,
        fetch: Fetch = http_fetch,
        *,
        context_tokens: int = 3072,
        clock: Callable[[], float] = time.monotonic,
        metrics: Path | None = METRICS,
    ) -> None:
        self.settings = settings
        self.free_mib = free_mib
        self.fetch = fetch
        self.context_tokens = context_tokens
        self.clock = clock
        self.metrics = metrics
        self._installed: tuple[float, str, tuple[Installed, ...]] | None = None
        # Attention-cache bytes per token of context, by model; 0 when the model's metadata did not say.
        self._per_token: dict[str, int] = {}

    def _get(self, url: str, path: str, body: dict[str, Any] | None = None, timeout: float = 3.0) -> dict[str, Any]:
        if urllib.parse.urlparse(url).hostname not in LOOPBACK:
            raise PermissionError("not loopback")
        return self.fetch(url, path, body, timeout)

    def installed(self, url: str) -> tuple[Installed, ...] | str:
        """The installed models, or why the server could not be asked."""
        now = self.clock()
        if self._installed is not None and self._installed[1] == url and now - self._installed[0] < CACHE_SECONDS:
            return self._installed[2]
        try:
            tags = self._get(url, "/api/tags")
        except PermissionError:
            return "The local model address must be on this computer."
        except (OSError, ValueError):
            return "The local model server is not running. Start Ollama first."
        found: list[Installed] = []
        for item in tags.get("models") or []:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            raw = item.get("details")
            details: dict[str, Any] = raw if isinstance(raw, dict) else {}
            found.append(Installed(
                name=str(item["name"]),
                size_bytes=int(item.get("size") or 0),
                parameter_size=str(details.get("parameter_size") or ""),
                quantization=str(details.get("quantization_level") or ""),
                chat=_is_chat(item),
                remote=_is_remote(item),
            ))
        result = tuple(sorted(found, key=lambda model: model.size_bytes))
        self._installed = (now, url, result)
        return result

    def loaded(self, url: str) -> frozenset[str]:
        """Models Ollama holds in memory now; empty when it cannot say."""
        try:
            running = self._get(url, "/api/ps")
        except (OSError, ValueError, PermissionError):
            return frozenset()
        return frozenset(str(item.get("name")) for item in running.get("models") or [] if isinstance(item, dict))

    def cache_mib(self, url: str, model: Installed, context_tokens: int | None = None) -> int:
        """The attention cache for the context window, from the model's metadata; 15% of the file without it."""
        tokens = context_tokens or self.context_tokens
        if model.name not in self._per_token:
            per_token = 0
            try:
                shown = self._get(url, "/api/show", {"model": model.name}, 5.0)
                info = shown.get("model_info") or {}
                family = str(info.get("general.architecture") or (shown.get("details") or {}).get("family") or "")
                layers = int(info.get(f"{family}.block_count") or 0)
                heads = int(info.get(f"{family}.attention.head_count_kv") or info.get(f"{family}.attention.head_count") or 0)
                width = int(info.get(f"{family}.attention.key_length") or 0)
                if not width and info.get(f"{family}.embedding_length") and info.get(f"{family}.attention.head_count"):
                    width = int(info[f"{family}.embedding_length"]) // int(info[f"{family}.attention.head_count"])
                per_token = 2 * layers * heads * width * 2
            except (OSError, ValueError, TypeError, PermissionError, ZeroDivisionError):
                per_token = 0
            self._per_token[model.name] = max(per_token, 0)
        per_token = self._per_token[model.name]
        if per_token:
            return per_token * tokens // (1024 * 1024)
        return int(model.size_bytes * 0.15 * tokens / self.context_tokens) // (1024 * 1024)

    def need_mib(self, url: str, model: Installed, context_tokens: int | None = None) -> int:
        """Free memory needed before loading ``model`` with a window of ``context_tokens``."""
        return model.size_mib + self.cache_mib(url, model, context_tokens) + RUNNER_MIB + SAFETY_MIB

    def choose(self, context_tokens: int | None = None) -> Choice:
        """The model to use for the next request, decided from what is true now."""
        wanted, url = self.settings()
        found = self.installed(url)
        if isinstance(found, str):
            return Choice("", url, 0, 0, False, found)
        chats = [model for model in found if model.chat and not model.remote]
        if not chats:
            return Choice("", url, 0, self.free_mib(), False,
                          "No local chat model is installed. Installing one is your decision; nothing was downloaded.", found)
        free = self.free_mib()
        loaded = self.loaded(url)
        named = next((model for model in chats if model.name == wanted), None)
        if named is not None and named.name in loaded:
            return Choice(named.name, url, 0, free, True, f"{named.name} is configured and already loaded.", found)
        if named is not None:
            need = self.need_mib(url, named, context_tokens)
            if free >= need:
                return Choice(named.name, url, need, free, False, f"{named.name} is configured and fits.", found)
        resident = [model for model in chats if model.name in loaded]
        if resident:
            pick = max(resident, key=lambda model: model.size_bytes)
            why = f"{wanted} is not installed" if named is None else f"{wanted} does not fit now"
            return Choice(pick.name, url, 0, free, True, f"Using {pick.name}, already loaded; {why}.", found)
        fitting = [(model, self.need_mib(url, model, context_tokens)) for model in chats]
        fits = [(model, need) for model, need in fitting if need <= free]
        if fits:
            pick, need = max(fits, key=lambda pair: pair[0].size_bytes)
            if named is None:
                why = f"{wanted} is not installed" if wanted else "no model is configured"
            else:
                why = f"{wanted} needs {_gib(self.need_mib(url, named, context_tokens))} and {_gib(free)} is free"
            return Choice(pick.name, url, need, free, False, f"Using {pick.name}, the largest model that fits; {why}.", found)
        smallest, need = min(fitting, key=lambda pair: pair[1])
        missing = "" if named is not None or not wanted else f" {wanted} is not installed."
        return Choice(
            "", url, need, free, False,
            f"Memory is too low to load a local model: {free} MiB free, {need} MiB needed for {smallest.name}.{missing}",
            found,
        )

    def release(self, model: str) -> bool:
        """Ask Ollama to unload ``model`` now (keep_alive 0); True when it answered."""
        _wanted, url = self.settings()
        try:
            self._get(url, "/api/generate", {"model": model, "keep_alive": 0}, 10.0)
        except (OSError, ValueError, PermissionError):
            return False
        return True

    def status_line(self) -> str:
        """Spoken: which model would answer now, and why; or why none would."""
        choice = self.choose()
        listed = ", ".join(f"{model.name} ({_gib(model.size_mib)})" for model in choice.installed if model.chat)
        installed = f" Installed: {listed}." if listed else ""
        if choice.ready:
            state = "loaded" if choice.loaded else f"loads when asked, {_gib(choice.need_mib)} of {_gib(choice.free_mib)} free"
            return f"Local model: {choice.model}, {state}. {choice.reason}{installed}"
        return f"No local model can answer now. {choice.reason}{installed} Fixed commands still work."

    def record(self, choice: Choice, reply: dict[str, Any] | None, seconds: float, problem: str = "") -> None:
        """One metrics line: no prompt, no answer, no file names."""
        if self.metrics is None:
            return
        reply = reply or {}
        line = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "model": choice.model,
            "loaded_before": choice.loaded,
            "need_mib": choice.need_mib,
            "free_mib": choice.free_mib,
            "seconds": round(seconds, 3),
            "load_seconds": round(int(reply.get("load_duration") or 0) / 1e9, 3),
            "prompt_tokens": int(reply.get("prompt_eval_count") or 0),
            "output_tokens": int(reply.get("eval_count") or 0),
            "ok": not problem,
            "problem": problem[:80],
        }
        try:
            private_dir(self.metrics.parent)
            if self.metrics.exists() and self.metrics.stat().st_size > METRICS_LIMIT:
                self.metrics.replace(self.metrics.with_suffix(".old.jsonl"))
            fd = os.open(self.metrics, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as stream:
                stream.write(json.dumps(line) + "\n")
        except OSError:
            pass
