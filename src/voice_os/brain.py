"""Which language model answers: the local Ollama model, or a cloud model through OpenRouter (config/brain.txt).

    local                        the local model only; nothing leaves this computer (the default)
    openrouter openai/gpt-4o     OpenRouter, with your key; the local model answers when OpenRouter cannot

With a cloud brain, everything the model is given goes to OpenRouter and the
model's provider: your requests, window titles, page text for summaries,
source files for explanations and code changes, test output. Lines that may
hold a secret are replaced before anything is sent (files._withhold), on top
of what each feature already withholds. The key comes from
``OPENROUTER_API_KEY`` in the environment or in ``~/.config/voice-os/.env``
(mode 600; a file others can read is not used); it is never written to code,
logs or prompts. Model text stays data: the same checks, tiers and approvals
apply whichever model answers.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from voice_os.assistant import KEY_FILE, LOCAL_ANSWER_TOKENS, LOCAL_CONTEXT, SYSTEM, Answer, LocalModel, speakable
from voice_os.files import _withhold
from voice_os.paths import ROOT

BRAIN_FILE = ROOT / "config" / "brain.txt"
OPENROUTER = "https://openrouter.ai/api/v1"
CLOUD_TIMEOUT = 40.0
# A cloud model may answer at more length than the local one (code changes ask for more); it bounds the cost too.
CLOUD_ANSWER_TOKENS = 1000
Post = Callable[[str, dict[str, Any], str, float], dict[str, Any]]


def read_key(name: str, environ: Mapping[str, str] = os.environ, key_file: Path = KEY_FILE) -> tuple[str, str]:
    """(key, problem): the environment first, then ``NAME=value`` in the key file, which must be mode 600."""
    key = environ.get(name, "").strip()
    if key:
        return key, ""
    try:
        mode = key_file.stat().st_mode
    except OSError:
        return "", ""
    if mode & 0o077:
        return "", f"{key_file} can be read by other users, so I do not use it. Run: chmod 600 {key_file}"
    try:
        lines = key_file.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return "", f"I could not read {key_file}."
    for line in lines:
        found, _sep, value = line.strip().removeprefix("export ").partition("=")
        if found.strip() == name:
            return value.strip().strip("'\""), ""
    return "", ""


def brain_setting(path: Path = BRAIN_FILE) -> tuple[str, str]:
    """("local", "") or ("openrouter", model) from the first line that is not a comment; local when unset or unclear."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return "local", ""
    for line in lines:
        words = line.split("#", 1)[0].split()
        if not words:
            continue
        if words[0] == "openrouter" and len(words) == 2 and "/" in words[1]:
            return "openrouter", words[1]
        return "local", ""
    return "local", ""


def _post(url: str, body: dict[str, Any], key: str, timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "X-Title": "Voice OS"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed https address
        result: dict[str, Any] = json.loads(response.read().decode("utf-8"))
    return result


_HTTP = {
    401: "OpenRouter refused the key. Check OPENROUTER_API_KEY in ~/.config/voice-os/.env.",
    402: "The OpenRouter key has no credit left.",
    429: "OpenRouter is rate limiting this key; try again in a minute.",
}


class CloudModel:
    """An OpenAI-compatible chat model on OpenRouter, with the same interface as LocalModel."""

    def __init__(self, model: str, *, environ: Mapping[str, str] = os.environ, key_file: Path = KEY_FILE,
                 post: Post = _post, timeout: float = CLOUD_TIMEOUT) -> None:
        self.model = model
        self.label = f"OpenRouter {model}"
        self.environ = environ
        self.key_file = key_file
        self.post = post
        self.timeout = timeout

    def _key(self) -> tuple[str, str]:
        key, problem = read_key("OPENROUTER_API_KEY", self.environ, self.key_file)
        if not key and not problem:
            problem = "The OpenRouter key is not set. Put OPENROUTER_API_KEY in ~/.config/voice-os/.env with mode 600."
        return key, problem

    def ready(self) -> str:
        return self._key()[1]

    def status(self) -> str:
        problem = self.ready()
        return f"Cloud model: {self.model} on OpenRouter." if not problem else f"Cloud model {self.model}: {problem}"

    def release(self) -> bool:
        return False

    def ask(self, prompt: str, system: str = SYSTEM, *, context_tokens: int = LOCAL_CONTEXT,
            answer_tokens: int = LOCAL_ANSWER_TOKENS) -> Answer:
        del context_tokens  # the cloud model's window is large; what is sent is already bounded by each feature
        key, problem = self._key()
        if problem:
            return Answer(problem=problem)
        sent_prompt, _withheld = _withhold(prompt)
        sent_system, _ = _withhold(system)
        body = {
            "model": self.model,
            "max_tokens": max(answer_tokens, CLOUD_ANSWER_TOKENS),
            "temperature": 0.2,
            "messages": [{"role": "system", "content": sent_system}, {"role": "user", "content": sent_prompt}],
        }
        try:
            reply = self.post(f"{OPENROUTER}/chat/completions", body, key, self.timeout)
        except urllib.error.HTTPError as error:
            return Answer(problem=_HTTP.get(error.code, f"OpenRouter had an error, status {error.code}."))
        except TimeoutError:
            return Answer(problem="OpenRouter did not answer in time.")
        except (OSError, ValueError):
            return Answer(problem="OpenRouter could not be reached.")
        choices = reply.get("choices") or [{}]
        message = (choices[0] or {}).get("message") or {}
        text = speakable(str(message.get("content") or ""))
        usage = reply.get("usage") or {}
        meta = Answer(
            model=str(reply.get("model") or self.model),
            stop_reason="end_turn" if (choices[0] or {}).get("finish_reason") == "stop" else str((choices[0] or {}).get("finish_reason") or ""),
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
        )
        if not text:
            return Answer(model=meta.model, problem="OpenRouter returned no answer.")
        return Answer(text=text, model=meta.model, stop_reason=meta.stop_reason,
                      input_tokens=meta.input_tokens, output_tokens=meta.output_tokens)


class Brain:
    """The cloud model when it is set up, else the local model: one interface for every feature that asks a model."""

    def __init__(self, cloud: CloudModel | None, local: Any) -> None:
        self.cloud = cloud
        self.local = local

    @property
    def label(self) -> str:
        return str(self._active().label)

    def _active(self) -> Any:
        if self.cloud is not None and not self.cloud.ready():
            return self.cloud
        return self.local

    def ready(self) -> str:
        if self.cloud is not None and not self.cloud.ready():
            return ""
        problem = str(self.local.ready() or "")
        if self.cloud is not None and problem:
            return f"{self.cloud.ready()} {problem}"
        return problem

    def status(self) -> str:
        if self.cloud is None:
            return str(self.local.status())
        return f"{self.cloud.status()} If it cannot answer: {self.local.status()}"

    def release(self) -> bool:
        return bool(self.local.release())

    def ask(self, prompt: str, system: str = SYSTEM, **options: int) -> Answer:
        if self.cloud is not None and not self.cloud.ready():
            cloud = self.cloud.ask(prompt, system, **options)
            # When OpenRouter fails (rate limit, outage, no credit) and a local model fits, the local model answers.
            if not cloud.problem or self.local.ready():
                return cloud
        local: Answer = self.local.ask(prompt, system, **options)
        return local


def make_brain(setting: tuple[str, str] | None = None, local: Any = None) -> Brain:
    kind, model = setting or brain_setting()
    return Brain(CloudModel(model) if kind == "openrouter" else None, local if local is not None else LocalModel())
