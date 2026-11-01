"""Free-tier cloud language models behind one small interface, with the local model as the last resort.

Every provider here speaks the OpenAI-compatible ``/chat/completions`` API,
so one client covers all of them. Each has a free tier that needs a personal
key; Voice OS cannot get a key for you, and it never ships or borrows one.
Get one yourself (all are free sign-ups as of 2026; see docs/AUTONOMY.md):

- Groq        GROQ_API_KEY        https://console.groq.com/keys
- Google AI   GEMINI_API_KEY      https://aistudio.google.com/apikey
- OpenRouter  OPENROUTER_API_KEY  https://openrouter.ai/keys (models ending in ":free")
- Cerebras    CEREBRAS_API_KEY    https://cloud.cerebras.ai

Keys come from the environment or ``~/.config/voice-os/.env`` (mode 600),
never from code, logs or prompts. Model names change; ``config/cloud-models.txt``
overrides the defaults below ("<provider> <model>"). The default names were
correct when written and are unverified against the live services from this
repository's test machine.

A :class:`ModelChain` tries the providers in order and uses the first one that
is ready, so a rate-limited or missing provider falls through to the next and,
finally, to the local Ollama model. Text sent to a cloud provider leaves this
computer; the agent decides what may be sent (voice_os.autopilot).
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from voice_os.assistant import KEY_FILE, Answer, key_from_file, speakable
from voice_os.paths import ROOT

MODELS_FILE = ROOT / "config" / "cloud-models.txt"
CLOUD_TIMEOUT = 40.0
CLOUD_ANSWER_TOKENS = 2000
# Lines that look like keys are cut from anything sent to a cloud model.
_KEY_SHAPE = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|gsk_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{30,}|ghp_[A-Za-z0-9]{30,}|"
    r"(?i:(?:api[_-]?key|token|secret|password)\s*[:=]\s*\S+))"
)


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    model: str
    key_env: str
    label: str


PROVIDERS: tuple[Provider, ...] = (
    Provider("groq", "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile", "GROQ_API_KEY", "Groq"),
    Provider(
        "gemini",
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "gemini-2.5-flash",
        "GEMINI_API_KEY",
        "Google Gemini",
    ),
    Provider(
        "openrouter",
        "https://openrouter.ai/api/v1",
        "meta-llama/llama-3.3-70b-instruct:free",
        "OPENROUTER_API_KEY",
        "OpenRouter",
    ),
    Provider("cerebras", "https://api.cerebras.ai/v1", "llama-3.3-70b", "CEREBRAS_API_KEY", "Cerebras"),
)


class ChatModel(Protocol):
    label: str

    def ready(self) -> str: ...

    def ask(self, prompt: str, system: str = ...) -> Answer: ...


def scrub(text: str) -> str:
    """``text`` with anything shaped like a key or password replaced; applied to every cloud prompt."""
    return _KEY_SHAPE.sub("[withheld]", text)


def model_overrides(path: Path = MODELS_FILE) -> dict[str, str]:
    """Provider → model from ``config/cloud-models.txt``; comments and blank lines are ignored."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    found: dict[str, str] = {}
    for line in lines:
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 2:
            found[parts[0].casefold()] = parts[1]
    return found


Opener = Callable[[urllib.request.Request, float], Any]


def _open(request: urllib.request.Request, timeout: float) -> Any:
    return urllib.request.urlopen(request, timeout=timeout)


class CloudModel:
    """One OpenAI-compatible provider. Answers are text only: a model here never gets tools."""

    def __init__(
        self,
        provider: Provider,
        environ: Mapping[str, str] = os.environ,
        key_file: Path = KEY_FILE,
        opener: Opener = _open,
        timeout: float = CLOUD_TIMEOUT,
        max_tokens: int = CLOUD_ANSWER_TOKENS,
    ) -> None:
        self.provider = provider
        self.environ = environ
        self.key_file = key_file
        self.opener = opener
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.label = provider.label

    def _key(self) -> tuple[str, str]:
        key = self.environ.get(self.provider.key_env, "").strip()
        return (key, "") if key else key_from_file(self.key_file, self.provider.key_env)

    def ready(self) -> str:
        key, problem = self._key()
        if problem:
            return problem
        if not key:
            return f"{self.provider.key_env} is not set."
        if not self.provider.base_url.startswith("https://"):
            return f"{self.provider.label} must be reached over https."
        return ""

    def ask(self, prompt: str, system: str = "") -> Answer:
        problem = self.ready()
        if problem:
            return Answer(problem=problem)
        key = self._key()[0]
        messages = ([{"role": "system", "content": scrub(system)}] if system else []) + [
            {"role": "user", "content": scrub(prompt)}
        ]
        body = {
            "model": self.provider.model,
            "messages": messages,
            "temperature": 0.1,
            "max_tokens": self.max_tokens,
        }
        request = urllib.request.Request(
            self.provider.base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
                "User-Agent": "voice-os/0.1",
            },
        )
        try:
            with self.opener(request, self.timeout) as response:
                reply: dict[str, Any] = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code in {401, 403}:
                return Answer(problem=f"{self.label} refused the key in {self.provider.key_env}.")
            if error.code == 429:
                return Answer(problem=f"{self.label} is rate limited right now.")
            return Answer(problem=f"{self.label} had an error, status {error.code}.")
        except TimeoutError:
            return Answer(problem=f"{self.label} did not answer in time.")
        except (OSError, ValueError):
            return Answer(problem=f"I could not reach {self.label}. Check the network.")
        choices = reply.get("choices") or []
        first = choices[0] if choices and isinstance(choices[0], dict) else {}
        message = first.get("message") or {}
        raw = str(message.get("content") or "")
        usage = reply.get("usage") or {}
        meta = Answer(
            model=f"{self.provider.name}:{reply.get('model') or self.provider.model}",
            stop_reason=str(first.get("finish_reason") or ""),
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
        )
        if not raw.strip():
            return Answer(meta.text, meta.model, meta.stop_reason, meta.input_tokens, meta.output_tokens,
                          f"{self.label} returned no answer.")
        # JSON plans keep their braces; speakable() would only strip markdown marks.
        text = re.sub(r"<think>.*?</think>", " ", raw, flags=re.DOTALL).strip()
        return Answer(text, meta.model, meta.stop_reason, meta.input_tokens, meta.output_tokens)


class ModelChain:
    """The first ready model answers; a failure (rate limit, network) falls through to the next one."""

    def __init__(self, models: Sequence[ChatModel]) -> None:
        self.models = list(models)
        self.last_used = ""

    @property
    def label(self) -> str:
        for model in self.models:
            if not model.ready():
                return model.label
        return "no model"

    @property
    def cloud(self) -> bool:
        """True when the model that would answer now sends text off this computer."""
        for model in self.models:
            if not model.ready():
                return isinstance(model, CloudModel)
        return False

    def ready(self) -> str:
        problems = []
        for model in self.models:
            problem = model.ready()
            if not problem:
                return ""
            problems.append(f"{model.label}: {problem}")
        if not problems:
            return "No model is configured."
        return "No model is ready. " + " ".join(problems[:3])

    def ask(self, prompt: str, system: str = "") -> Answer:
        problems: list[str] = []
        for model in self.models:
            if model.ready():
                continue
            answer = model.ask(prompt, system=system) if system else model.ask(prompt)
            if not answer.problem:
                self.last_used = model.label
                return answer
            problems.append(answer.problem)
        return Answer(problem=" ".join(problems) or self.ready() or "No model answered.")


def default_chain(
    environ: Mapping[str, str] = os.environ,
    key_file: Path = KEY_FILE,
    local: ChatModel | None = None,
    order: Sequence[str] | None = None,
    overrides: Mapping[str, str] | None = None,
) -> ModelChain:
    """Every free cloud provider with a key, in ``order`` (default: Groq, Gemini, OpenRouter, Cerebras), then local."""
    chosen = overrides if overrides is not None else model_overrides()
    by_name = {provider.name: provider for provider in PROVIDERS}
    names = [name for name in (order or [p.name for p in PROVIDERS]) if name in by_name]
    models: list[ChatModel] = []
    for name in names:
        provider = by_name[name]
        if name in chosen:
            provider = Provider(provider.name, provider.base_url, chosen[name], provider.key_env, provider.label)
        models.append(CloudModel(provider, environ=environ, key_file=key_file))
    if local is not None:
        models.append(local)
    return ModelChain(models)


def agent_chain() -> ModelChain:
    """The agent model of the running app: the free providers named in config/agent.txt, then the local model."""
    from voice_os.assistant import LocalModel
    from voice_os.report import load_settings

    return default_chain(local=LocalModel(), order=load_settings().providers)


__all__ = ["PROVIDERS", "CloudModel", "ModelChain", "Provider", "agent_chain", "default_chain", "scrub", "speakable"]
