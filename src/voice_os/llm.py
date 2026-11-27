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
computer; the agent decides what may be sent (voice_os.autopilot), and
config/agent.txt says whether project files may be sent (``cloud_files``).
OpenRouter also serves paid models with the same key: DeepSeek v4.1 flash first since 2026-11-10, then
``openai/gpt-4o`` (config/cloud-models.txt), and DeepSeek v4 pro as its own provider ("openrouter-pro") for code
changes, where deeper reasoning pays. A reasoning model that spends its whole budget thinking answers with empty
content: it is asked once more with more room, and its reasoning is never taken as the answer. Each cloud request appends one
line to state/logs/model-usage.jsonl: provider, model, purpose, seconds, tokens
and the cost the provider reports; never the prompt or the answer.

Per-task routes: a "route <purpose> <provider> ..." line in config/agent.txt
gives one kind of request its own provider order (voice_os.report.PURPOSES:
plan, check, summary, code, change; a chain with no "change" route uses its "code" route). ``agent_chain()`` builds the chain of the
providers line with those routes attached, and each caller asks
``for_purpose(model, "plan")`` and so on for its own. A route may only reorder
or narrow the providers line, so it never sends text to a provider that line
leaves out; the routes share one model object per provider, so a provider out
of credit is skipped on every route at once.

A spend cap (detailed-b LLM-004): a "spend_cap <provider> <amount>" line in config/agent.txt caps what one provider
may cost in a day, in dollars of its own reported cost (credits for Developers Digest), read from the usage log
(DaySpend). A provider that reached it is not ready, so the chain asks the next one, and the person hears it once
(cap_notices). No line, no cap.
"""

from __future__ import annotations

import http.client
import json
import math
import os
import re
import statistics
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Protocol

from voice_os.assistant import KEY_FILE, Answer, key_from_file, speakable
from voice_os.cancel import CancelToken
from voice_os.files import scrub_text
from voice_os.paths import ROOT, STATE
from voice_os.report import PURPOSES, is_cloud
from voice_os.authgate import require

MODELS_FILE = ROOT / "config" / "cloud-models.txt"
USAGE_LOG = STATE / "logs" / "model-usage.jsonl"
USAGE_LIMIT = 512_000
CLOUD_TIMEOUT = 40.0
CLOUD_ANSWER_TOKENS = 2000
# A reasoning model thinks before it answers: room for both, more time, and one more try with twice the room (up to
# REASONING_TOKENS_MAX) when the thinking used up the budget. DeepSeek v4 pro with max_tokens 20 returned content None
# (2026-11-10).
REASONING_TOKENS = 8000
REASONING_TOKENS_MAX = 16000
REASONING_TIMEOUT = 120.0
# One ask through a chain may have a total deadline (ModelChain.within): no request starts with less than this left,
# and each request's socket timeout is cut to the time left. A step keeps STEP_RESERVE of its time limit for the rest
# of its work (writing the diff, saying the result).
MIN_REQUEST_SECONDS = 5.0
STEP_RESERVE = 15.0
NO_TIME = "no time was left in this step to ask another model."


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    model: str
    key_env: str
    label: str
    # Models of the same provider tried in order when this one has no credit (402), is gone (404) or is busy (429).
    fallbacks: tuple[str, ...] = ()
    # "openai": /chat/completions with messages. "prompt": one prompt string to <base_url>/text, answered with
    # {text, model, creditsSpent, balance} (Developers Digest).
    style: str = "openai"
    # A reasoning model's effort ("low", "medium", "high"), sent as OpenRouter's "reasoning" field; "" sends none.
    reasoning: str = ""


PROVIDERS: tuple[Provider, ...] = (
    # Groq's chat models on 2026-11-01 (its /models list): gpt-oss-120b, qwen3.8-27b, gpt-oss-20b; the Llama models are gone.
    Provider("groq", "https://api.groq.com/openai/v1", "openai/gpt-oss-120b", "GROQ_API_KEY", "Groq"),
    # gemini-2.5-flash is closed to new keys ("no longer available to new users", 2026-11-01); 3.5 flash answered.
    Provider(
        "gemini",
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "gemini-3.5-flash",
        "GEMINI_API_KEY",
        "Google Gemini",
    ),
    # DeepSeek v4.1 flash (1M context, about $0.05/M in and $0.57/M out; "ready" in 0.56 s, 2026-11-10), then GPT-4o.
    Provider(
        "openrouter",
        "https://openrouter.ai/api/v1",
        "deepseek/deepseek-v4.1-flash",
        "OPENROUTER_API_KEY",
        "OpenRouter",
        ("openai/gpt-4o",),
    ),
    Provider("cerebras", "https://api.cerebras.ai/v1", "llama-3.3-70b", "CEREBRAS_API_KEY", "Cerebras"),
    # GitHub Models is not here: GitHub retired it on 2026-07-30, and models.github.ai answers "OK" to everything.
    # Developers Digest (Ahmad's key, 2026-11-01): one prompt per request, 1-3 credits each by model tier, 20
    # requests per 5 minutes. An empty model is the service's default (economy tier, 1 credit; kimi-k2.6 that day).
    Provider("devdigest", "https://www.developersdigest.tech/api/v1", "", "DEVDIGEST_API_KEY", "Developers Digest",
             style="prompt"),
    # OpenRouter's free models with the same key: no credit needed, but slow (9-115 s a plan, 2026-11-01) and
    # limited per day, so they come after the faster free providers.
    Provider("openrouter-free", "https://openrouter.ai/api/v1", "openrouter/free", "OPENROUTER_API_KEY",
             "OpenRouter free models"),
    # DeepSeek v4 pro, a reasoning model (about $0.96/M in, $1.91/M out), with the same key. First on the "change"
    # route; last of all cloud providers otherwise, so a request with no route reaches it only after every other one.
    Provider("openrouter-pro", "https://openrouter.ai/api/v1", "deepseek/deepseek-v4-pro", "OPENROUTER_API_KEY",
             "OpenRouter", reasoning="medium"),
)


@dataclass(frozen=True)
class Budget:
    """What bounds one ask: a deadline on the chain's clock (0.0: none) and the step's token, which Stop and the step's
    time limit cancel (voice_os.runtime._once). It is checked before every request, so no model is asked after Stop."""

    deadline: float = 0.0
    cancel: CancelToken | None = None

    def left(self, clock: Callable[[], float]) -> float:
        """Seconds left before the deadline; a large number when there is none."""
        return self.deadline - clock() if self.deadline else float("inf")

    def check(self) -> None:
        if self.cancel is not None:
            self.cancel.check()


UNBOUNDED = Budget()


class ChatModel(Protocol):
    label: str

    def ready(self) -> str: ...

    def ask(self, prompt: str, system: str = ...) -> Answer: ...


def purpose_word(purpose: str) -> str:
    """The word the usage log keeps for a request's purpose: one of PURPOSES, else "other"; never caller text."""
    return purpose if purpose in PURPOSES else "other"


def scrub(text: str) -> str:
    """``text`` with anything shaped like a key or password replaced; applied to every cloud prompt.

    This is voice_os.files.scrub_text: the shapes are voice_os.files.SECRET_SHAPE, the one pattern
    voice_os.files._withhold withholds lines by, so a line a model is told was withheld and a span cut here are found
    the same way; a command output line that holds one is withheld too (voice_os.commands), and
    voice_os.contextstore never keeps text this would change.
    """
    return scrub_text(text)


def record_usage(path: Path | None, entry: dict[str, Any]) -> None:
    """One line per cloud request: numbers only, never the prompt or the answer. A failed write loses only the line."""
    if path is None:
        return
    from voice_os.paths import private_dir

    try:
        private_dir(path.parent)
        if path.exists() and path.stat().st_size > USAGE_LIMIT:
            # One older file is kept, like state/logs/memory.log; the log never grows without bound.
            path.replace(path.with_name(path.name + ".1"))
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
    except OSError:
        return


def last_use_line(path: Path = USAGE_LOG) -> str:
    """The model that answered last, how fast and whether it worked, then today's use; "" before any request."""
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - 4096))
            tail = handle.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    for line in reversed(tail):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("problem") != SPEND_CAPPED:  # the day's cap mark is no request
            how = "answered" if entry.get("ok") else f"failed ({entry.get('problem') or 'no answer'})"
            head = f"Model: {entry.get('provider')} {entry.get('model')}, {float(entry.get('seconds') or 0):.1f} s, {how}."
            return f"{head} {usage_summary(path)}".strip()
    return ""


def usage_summary(path: Path = USAGE_LOG, day: str | None = None) -> str:
    """Today's cloud requests, their reported cost and median time, for "model status"; "" when there were none."""
    today = day or time.strftime("%Y-%m-%d")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    entries = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if (isinstance(entry, dict) and str(entry.get("ts", "")).startswith(today)
                and entry.get("problem") != SPEND_CAPPED):  # the day's cap mark is no request
            entries.append(entry)
    if not entries:
        return ""
    cost = sum(float(entry.get("cost_usd") or 0.0) for entry in entries)
    failed = sum(1 for entry in entries if not entry.get("ok"))
    seconds = statistics.median(float(entry.get("seconds") or 0.0) for entry in entries)
    count = len(entries)
    credits = sum(float(entry.get("credits") or 0.0) for entry in entries)
    balances = [entry["balance"] for entry in entries if isinstance(entry.get("balance"), (int, float))]
    spent = f", {credits:g} credit{'s' if credits != 1 else ''} spent ({balances[-1]:g} left)" if balances else ""
    return (f"Today: {count} cloud request{'s' if count != 1 else ''}"
            + (f", {failed} failed" if failed else "") + f", about ${cost:.4f}{spent}, median {seconds:.1f} s.")


def model_fallbacks(path: Path = MODELS_FILE) -> dict[str, tuple[str, ...]]:
    """Provider → the models after the first on its line: "openrouter openai/gpt-4o openrouter/free"."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    found: dict[str, tuple[str, ...]] = {}
    for line in lines:
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 3:
            found[parts[0].casefold()] = tuple(parts[2:6])
    return found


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


# The usage log's problem word for the one line a day that says a provider reached its spend cap (no request).
SPEND_CAPPED = "spend cap"


def _today() -> str:
    """The day the usage log stamps a line with (``CloudModel._record``'s local time)."""
    return time.strftime("%Y-%m-%d")


class DaySpend:
    """What one provider spent today by the usage log: the sum of its own reported cost (``unit`` "cost_usd") or of
    its credits ("credits"), and whether today's SPEND_CAPPED line is there. ``ready()`` asks several times a turn, so
    the log is read once a day (the turned-over older file first, record_usage keeps one) and then only the bytes
    added since; a log turned over again is read again."""

    def __init__(self, path: Path, provider: str, unit: str) -> None:
        self.path, self.provider, self.unit = path, provider, unit
        self.day, self.offset, self.file, self.spent, self.capped = "", 0, (0, 0), 0.0, False

    def today(self, day: str) -> float:
        try:
            stat = self.path.stat()
            size, file = stat.st_size, (stat.st_dev, stat.st_ino)
        except OSError:
            size, file = 0, (0, 0)
        if day != self.day or file != self.file or size < self.offset:
            self.day, self.offset, self.file, self.spent, self.capped = day, 0, file, 0.0, False
            self._take(self.path.with_name(self.path.name + ".1"), 0)
        if size > self.offset:
            self.offset += self._take(self.path, self.offset)
        return self.spent

    def _take(self, path: Path, start: int) -> int:
        """Counts this provider's lines of the day in ``path`` from byte ``start``; the bytes of whole lines read."""
        try:
            with path.open("rb") as handle:
                handle.seek(start)
                data = handle.read()
        except OSError:
            return 0
        whole = data[: data.rfind(b"\n") + 1]  # a line still being written is read next time
        for line in whole.splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if (not isinstance(entry, dict) or entry.get("provider") != self.provider
                    or not str(entry.get("ts", "")).startswith(self.day)):
                continue
            self.capped = self.capped or entry.get("problem") == SPEND_CAPPED
            value = entry.get(self.unit)
            if isinstance(value, (int, float)) and math.isfinite(value) and value > 0:
                self.spent += float(value)
        return len(whole)


def _amount(cap: float, unit: str) -> str:
    """A cap as it is said: "0.5 dollars", "1 dollar", "20 credits"."""
    word = "credit" if unit == "credits" else "dollar"
    return f"{cap:g} {word}{'' if cap == 1 else 's'}"


Opener = Callable[[urllib.request.Request, float], Any]


def _open(request: urllib.request.Request, timeout: float) -> Any:
    return urllib.request.urlopen(request, timeout=timeout)


# CUT (the architecture and reliability review's R2, 2026-11-25): a connection lost part way through an answer, or a
# reply that is no HTTP (a captive portal), raises http.client.HTTPException (IncompleteRead from read(), BadStatusLine
# and LineTooLong from the opener), which is no OSError and which urllib does not wrap. It is a provider that could not
# be reached, whose request may have left: logged "unreachable", said as the network, and the chain moves on. The local
# model contains it the same way (assistant.LocalModel.ask), so every member of a ModelChain answers with a problem.


def may_have_left(error: BaseException) -> bool:
    """Whether a request that raised ``error`` may have reached its model (the C2 re-check 2's N5): only a refused
    connection or a name that did not resolve proves it never left; anything else (a reset, a TLS error after
    connecting, a reply that could not be read or that ended early: CUT) may have."""
    import socket

    reason = getattr(error, "reason", error)
    return not isinstance(reason, (ConnectionRefusedError, socket.gaierror)) and not isinstance(
        error, (ConnectionRefusedError, socket.gaierror))


def _json_object(data: bytes) -> dict[str, Any] | None:
    """A provider's reply body as a JSON object; None when it is not one (not UTF-8, not JSON, or JSON of another
    shape: a list, null, a number), an answer that could not be read (WS07-D1, O-7)."""
    try:
        reply = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        return None
    return reply if isinstance(reply, dict) else None


def _object(value: Any) -> dict[str, Any]:
    """A part of a reply that should be a JSON object (a choice's message, the usage); empty when it is not."""
    return value if isinstance(value, dict) else {}


def _count(value: Any) -> int:
    """A token count from a reply; 0 when it is not a whole number, so a count never stops an answer."""
    try:
        return int(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0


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
        usage: Path | None = None,
        clock: Callable[[], float] = time.monotonic,
        spend_cap: float | None = None,
        today: Callable[[], str] = _today,
    ) -> None:
        self.provider = provider
        self.environ = environ
        self.key_file = key_file
        self.opener = opener
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.usage = usage
        self.clock = clock
        # The label names the model ("OpenRouter deepseek/deepseek-v4.1-flash"): two providers share OpenRouter.
        self.label = f"{provider.label} {provider.model}" if provider.model else provider.label
        # After a "no credit" answer the model is skipped for NO_CREDIT_SECONDS, so the chain moves on at once.
        self.no_credit_until = 0.0
        # A model of this provider that answered "no credit" is skipped until then, while the next model answers.
        self.no_credit_models: dict[str, float] = {}
        # The credit balance a credit-priced provider last reported; None until it has answered once.
        self.balance: float | None = None
        # Today's spend cap (config/agent.txt "spend_cap"; None: none), what was spent today by the usage log (read
        # on demand, None until then), and the sentence to say once when the cap is reached (cap_notices).
        self.spend_cap = spend_cap
        self.today = today
        self.spend: DaySpend | None = None
        self.notices: list[str] = []

    def _key(self) -> tuple[str, str]:
        key = self.environ.get(self.provider.key_env, "").strip()
        return (key, "") if key else key_from_file(self.key_file, self.provider.key_env)

    def ready(self) -> str:
        if self.no_credit_until and self.clock() < self.no_credit_until:
            return f"The {self.provider.label} account has no credit for {self.provider.model}; I ask again in a few minutes."
        key, problem = self._key()
        if problem:
            return problem
        if not key:
            return f"{self.provider.key_env} is not set."
        if not self.provider.base_url.startswith("https://"):
            return f"{self.provider.label} must be reached over https."
        return self.capped()

    def capped(self) -> str:
        """Why this provider is not asked today: its spend cap is reached ("" when it is not, and always with no cap
        or no usage log to read: telemetry off, restricted.quiet). The first time on a day it writes the day's
        SPEND_CAPPED line and keeps the sentence cap_notices hands over once; a restart finds the line."""
        if self.spend_cap is None or self.usage is None:
            return ""
        unit = "credits" if self.provider.style == "prompt" else "cost_usd"
        if self.spend is None or self.spend.path != self.usage:
            self.spend = DaySpend(self.usage, self.provider.name, unit)
        if self.spend.today(self.today()) < self.spend_cap:
            return ""
        amount = _amount(self.spend_cap, unit)
        if not self.spend.capped:
            self.spend.capped = True
            self._record(self.provider.model or "default", self.clock(), False, SPEND_CAPPED)
            self.notices.append(f"{self.provider.label} reached today's spend cap of {amount}, so the next model "
                                "answers until tomorrow.")
        return f"{self.provider.label} reached today's spend cap of {amount}; I ask it again tomorrow."

    def models_now(self) -> list[str]:
        """The models one ask would try now, in order: the provider's model, then its fallbacks (each a request of
        its own, possibly to another company: OpenRouter forwards openai/gpt-4o to OpenAI), less those skipped for
        having no credit."""
        now = self.clock() if self.no_credit_models else 0.0
        return [name for name in (self.provider.model, *self.provider.fallbacks)
                if self.no_credit_models.get(name, 0.0) <= now]

    def ask(self, prompt: str, system: str = "", purpose: str = "", budget: Budget | None = None,
            only: Sequence[str] | None = None, **options: int) -> Answer:
        """``purpose`` (voice_os.report.PURPOSES) is only written to the usage log, as one fixed word. ``budget``
        bounds the requests of this ask (ModelChain.within); Stop raises Cancelled before the next request. ``only``
        (a routed send, ModelChain.allowed) keeps the models asked to those it names."""
        problem = self.ready()
        if problem:
            return Answer(problem=problem, sent=False)
        key = self._key()[0]
        messages = ([{"role": "system", "content": scrub(system)}] if system else []) + [
            {"role": "user", "content": scrub(prompt)}
        ]
        tokens = max(self.max_tokens, int(options.get("answer_tokens", 0) or 0))
        budget = budget or UNBOUNDED
        names = [name for name in self.models_now() if only is None or name in only]
        answer = Answer(problem=f"The {self.provider.label} key has no credit left." if not names
                        else f"{self.provider.label} gave no answer.", sent=False)
        word = purpose_word(purpose)
        codes: list[int] = []
        sent = False
        for number, name in enumerate(names):
            budget.check()  # Stop first: no request after it (and none met by the effect guard after its grant ended)
            answer, code = self._ask_model(name, key, messages, tokens, word, budget=budget)
            codes.append(code)
            sent = sent or answer.sent
            if name == "openrouter/free" and answer.problem.endswith("returned no answer."):
                # OpenRouter's free router picks another free model on the next request: one more try.
                budget.check()
                answer, code = self._ask_model(name, key, messages, tokens, word, budget=budget)
                sent = sent or answer.sent
            if code in _FALL_THROUGH and number + 1 < len(names):
                # No credit, gone or busy: the same provider's next model is asked instead.
                continue
            break
        if 402 in codes:
            # A model without credit is skipped for a while, so the next request asks the provider's next model at
            # once; when every model refused, the provider is skipped too, so the chain moves on.
            until = self.clock() + NO_CREDIT_SECONDS
            self.no_credit_models.update({name: until for name, code in zip(names, codes, strict=False) if code == 402})
            if set(codes) == {402}:
                self.no_credit_until = until
        if not answer.problem:
            return replace(answer, asked=f"{self.provider.name}:{name}")  # the configured model asked, not the reply's
        return replace(answer, sent=sent)  # any try may have reached it (N5)

    def _ask_model(self, name: str, key: str, messages: list[dict[str, str]], tokens: int,
                   purpose: str = "other", again: bool = True, budget: Budget = UNBOUNDED) -> tuple[Answer, int]:
        """One request to one model: the answer, and the HTTP error code when there was one (else 0).

        A reply with empty content and a reasoning field, cut at the token limit, is asked once more (``again``) with
        twice the room: the model spent the budget thinking. The reasoning is the model's draft, never its answer. With
        a deadline the retry is sent only when one more ordinary request would still fit after it.
        """
        require("cloud_send", "llm.CloudModel._ask_model")
        budget.check()
        left = budget.left(self.clock)
        if left < MIN_REQUEST_SECONDS:
            return Answer(problem=f"{self.provider.label} was not asked: {NO_TIME}", sent=False), 0
        if self.provider.style == "prompt":
            return self._ask_prompt(name, key, messages, purpose, timeout=min(self.timeout, left))
        body: dict[str, Any] = {
            "model": name,
            "messages": messages,
            "temperature": 0.1,
            # A feature that needs a long answer (a code change) asks for more; the default bounds the cost.
            "max_tokens": tokens,
        }
        if self.provider.name == "gemini":
            # Gemini thinks before answering; low effort keeps a plan quick (OpenAI-compatible reasoning_effort).
            body["reasoning_effort"] = "low"
        if self.provider.name == "groq" and name.startswith("openai/gpt-oss"):
            # Groq's gpt-oss models reason before answering; low effort keeps a plan to about a second and leaves the
            # token budget (and the free tier's daily tokens) for the answer.
            body["reasoning_effort"] = "low"
        if self.provider.base_url.startswith("https://openrouter.ai") and (name.endswith(":free") or name == "openrouter/free"):
            # The free models are mostly reasoning models: thinking spent all 2,000 tokens and left no answer
            # (2026-11-01). Low effort and room for both; they cost nothing.
            body["reasoning"] = {"effort": "low"}
            body["max_tokens"] = max(tokens, 4000)
        timeout = self.timeout
        if self.provider.reasoning:
            body["reasoning"] = {"effort": self.provider.reasoning}
            body["max_tokens"] = max(tokens, REASONING_TOKENS)
            timeout = max(timeout, REASONING_TIMEOUT)
        timeout = min(timeout, left)
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
            "User-Agent": "voice-os/0.1",
        }
        if self.provider.base_url.startswith("https://openrouter.ai"):
            headers["X-Title"] = "Voice OS"
        request = urllib.request.Request(
            self.provider.base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        began = self.clock()
        try:
            with self.opener(request, timeout) as response:
                data = response.read()
        except urllib.error.HTTPError as error:
            self._record(name, began, False, f"status {error.code}", purpose=purpose)
            if error.code in {401, 403}:
                return Answer(problem=f"{self.provider.label} refused the key in {self.provider.key_env}."), error.code
            if error.code == 402:
                return Answer(problem=f"The {self.provider.label} key has no credit left."), error.code
            if error.code == 429:
                return Answer(problem=f"{self.provider.label} is rate limited right now."), error.code
            return Answer(problem=f"{self.provider.label} had an error, status {error.code}."), error.code
        except TimeoutError:
            self._record(name, began, False, "timeout", purpose=purpose)
            return Answer(problem=f"{self.provider.label} did not answer in time."), 0
        except (OSError, ValueError, http.client.HTTPException) as error:  # CUT: a reply that ended early
            self._record(name, began, False, "unreachable", purpose=purpose)
            return Answer(problem=f"I could not reach {self.provider.label}. Check the network.",
                          sent=may_have_left(error)), 0
        reply = _json_object(data)
        if reply is None:
            # It answered, with a body that is no chat completion: no answer, as after a timeout (WS07-D1, O-7).
            self._record(name, began, False, "unreadable", purpose=purpose)
            return Answer(problem=f"{self.provider.label} sent an answer I could not read."), 0
        choices = reply.get("choices")
        first = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
        message = _object(first.get("message"))
        raw = str(message.get("content") or "")
        usage = _object(reply.get("usage"))
        thought = bool(str(message.get("reasoning") or message.get("reasoning_content") or "").strip())
        self._record(name, began, bool(raw.strip()), "" if raw.strip() or not thought else "reasoning only", usage,
                     purpose=purpose)
        cut = str(first.get("finish_reason") or "") == "length"
        if not raw.strip() and thought and cut:
            room = min(max(2 * int(body["max_tokens"]), REASONING_TOKENS), REASONING_TOKENS_MAX)
            # The retry leaves room for one ordinary request after it (the chain's next model).
            later = Budget(budget.deadline - CLOUD_TIMEOUT, budget.cancel) if budget.deadline else budget
            if again and room > int(body["max_tokens"]) and later.left(self.clock) >= MIN_REQUEST_SECONDS:
                budget.check()
                retry, code = self._ask_model(name, key, messages, room, purpose, again=False, budget=later)
                # This request reached the provider (it answered): the send has left, whatever its retry did (the C2
                # re-check 3's N8).
                return (replace(retry, sent=True) if retry.problem else retry), code
            return Answer(model=f"{self.provider.name}:{reply.get('model') or name}", stop_reason="length",
                          problem=f"{self.provider.label} spent its whole answer on reasoning and gave none."), 0
        meta = Answer(
            model=f"{self.provider.name}:{reply.get('model') or name}",
            stop_reason=str(first.get("finish_reason") or ""),
            input_tokens=_count(usage.get("prompt_tokens")),
            output_tokens=_count(usage.get("completion_tokens")),
        )
        if not raw.strip():
            return Answer(meta.text, meta.model, meta.stop_reason, meta.input_tokens, meta.output_tokens,
                          f"{self.provider.label} returned no answer."), 0
        # JSON plans keep their braces; speakable() would only strip markdown marks.
        text = re.sub(r"<think>.*?</think>", " ", raw, flags=re.DOTALL).strip()
        return Answer(text, meta.model, meta.stop_reason, meta.input_tokens, meta.output_tokens), 0

    def _ask_prompt(self, name: str, key: str, messages: list[dict[str, str]],
                    purpose: str = "other", timeout: float = CLOUD_TIMEOUT) -> tuple[Answer, int]:
        """A prompt-only API (Developers Digest): instructions and request as one prompt; credits spent are logged.

        TLS certificates are verified as for every provider: the sample code that came with the key turned that
        off (verify=False), which would let anyone on the network read the key and every prompt.
        """
        require("cloud_send", "llm.CloudModel._ask_prompt")
        prompt = "\n\n".join(message["content"] for message in messages if message.get("content"))
        if len(prompt) > PROMPT_LIMIT:
            return Answer(problem=f"The request is too long for {self.provider.label} ({len(prompt)} characters).",
                          sent=False), 413
        body: dict[str, Any] = {"prompt": prompt}
        if name:
            body["model"] = name
        request = urllib.request.Request(
            self.provider.base_url.rstrip("/") + "/text", data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}", "User-Agent": "voice-os/0.1"},
        )
        began = self.clock()
        try:
            with self.opener(request, timeout) as response:
                data = response.read()
        except urllib.error.HTTPError as error:
            self._record(name or "default", began, False, f"status {error.code}", purpose=purpose)
            if error.code in {401, 403}:
                return Answer(problem=f"{self.provider.label} refused the key in {self.provider.key_env}."), error.code
            if error.code == 402:
                return Answer(problem=f"The {self.provider.label} account has no credits left."), error.code
            if error.code == 429:
                return Answer(problem=f"{self.provider.label} is rate limited right now (20 requests per 5 minutes)."), error.code
            return Answer(problem=f"{self.provider.label} had an error, status {error.code}."), error.code
        except TimeoutError:
            self._record(name or "default", began, False, "timeout", purpose=purpose)
            return Answer(problem=f"{self.provider.label} did not answer in time."), 0
        except (OSError, ValueError, http.client.HTTPException) as error:  # CUT
            self._record(name or "default", began, False, "unreachable", purpose=purpose)
            return Answer(problem=f"I could not reach {self.provider.label}. Check the network.",
                          sent=may_have_left(error)), 0
        reply = _json_object(data)
        if reply is None:
            self._record(name or "default", began, False, "unreadable", purpose=purpose)
            return Answer(problem=f"{self.provider.label} sent an answer I could not read."), 0
        raw = str(reply.get("text") or "")
        used = str(reply.get("model") or name or "default")
        credits, balance = reply.get("creditsSpent"), reply.get("balance")
        self._record(used, began, bool(raw.strip()), "", {}, credits=credits, balance=balance, purpose=purpose)
        if isinstance(balance, (int, float)):
            self.balance = balance
        if not raw.strip():
            return Answer(model=f"{self.provider.name}:{used}", problem=f"{self.provider.label} returned no answer."), 0
        text = re.sub(r"<think>.*?</think>", " ", raw, flags=re.DOTALL).strip()
        return Answer(text, f"{self.provider.name}:{used}", "stop"), 0

    def _record(self, name: str, began: float, ok: bool, problem: str, usage: Mapping[str, Any] | None = None,
                credits: Any = None, balance: Any = None, purpose: str = "other") -> None:
        usage = usage or {}
        cost = usage.get("cost")
        record_usage(self.usage, {
            "ts": f"{self.today()}T{time.strftime('%H:%M:%S')}", "provider": self.provider.name, "model": name,
            # Which kind of request it was, as one fixed word (purpose_word); never any of its text.
            "purpose": purpose_word(purpose), "ok": ok, "seconds": round(self.clock() - began, 3), "problem": problem,
            "input_tokens": _count(usage.get("prompt_tokens")), "output_tokens": _count(usage.get("completion_tokens")),
            # The provider's own figure (OpenRouter reports it); free tiers report none.
            "cost_usd": float(cost) if isinstance(cost, (int, float)) else 0.0,
            # A credit-priced provider (Developers Digest): credits spent and the balance left after the request.
            **({"credits": credits} if isinstance(credits, (int, float)) else {}),
            **({"balance": balance} if isinstance(balance, (int, float)) else {}),
        })


NO_CREDIT_SECONDS = 600.0
# Developers Digest takes prompts of 1 to 24,000 characters.
PROMPT_LIMIT = 24000
# A model with no credit (402), gone (404), busy (429) or overloaded (503, "high demand" at Gemini): the provider's
# next model may still answer.
_FALL_THROUGH = frozenset({402, 404, 429, 503})


# A purpose with no route of its own uses this one's: a code change ("change") asks the "code" route.
_ROUTE_BEFORE = {"change": "code"}


class ModelChain:
    """The first ready model answers; a failure (rate limit, network) falls through to the next one.

    ``routes`` holds a model order per kind of request (the "route" lines of config/agent.txt) and
    ``for_purpose`` gives the chain for one of them; ``purpose`` is the word this chain's cloud requests write to
    the usage log.
    """

    def __init__(self, models: Sequence[ChatModel], purpose: str = "",
                 routes: Mapping[str, Sequence[ChatModel]] | None = None, clock: Callable[[], float] = time.monotonic,
                 budget: Budget = UNBOUNDED, allowed: Mapping[int, Sequence[str]] | None = None) -> None:
        self.models = list(models)
        # For a routed send (llm.routed): the models each cloud provider may ask, by id() of its CloudModel.
        self.allowed = {key: tuple(names) for key, names in (allowed or {}).items()}
        self.purpose = purpose
        self.routes = {name: list(chain) for name, chain in (routes or {}).items()}
        self.last_used = ""
        # Each model the last ask went to, in order: (label, a cloud model, it answered). A model skipped as not
        # ready, or never reached (Stop, the deadline), is not in it: the record of what was sent, not of the plan.
        self.attempts: list[tuple[str, bool, bool]] = []
        self.clock = clock
        self.budget = budget

    def within(self, seconds: float, cancel: CancelToken | None = None) -> ModelChain:
        """This chain with a total deadline ``seconds`` from now (0: none) and the token Stop cancels: no model is
        asked after either, a request's socket timeout is cut to the time left, and a reasoning retry is sent only
        when another request would still fit."""
        deadline = self.clock() + seconds if seconds > 0 else 0.0
        return ModelChain(self.models, self.purpose, self.routes, self.clock, Budget(deadline, cancel), self.allowed)

    def for_purpose(self, purpose: str) -> ModelChain:
        """The chain for one kind of request: its route when config/agent.txt has one, else this chain's own
        order. Its cloud requests are logged under that purpose ("other" for a word not in PURPOSES)."""
        word = purpose_word(purpose)
        models = self.routes.get(word) or self.routes.get(_ROUTE_BEFORE.get(word, ""), self.models)
        return ModelChain(models, purpose=word, clock=self.clock, budget=self.budget, allowed=self.allowed)

    @property
    def label(self) -> str:
        for model in self.models:
            if not model.ready():
                return model.label
        return "no model"

    @property
    def cloud(self) -> bool:
        """True when the model that would answer now sends text off this computer, on this chain or on any of its
        routes: callers that decide what may be sent (voice_os.ptt) hold the whole chain, so a route that reaches a
        cloud provider counts as cloud."""
        return any(_first_is_cloud(models) for models in (self.models, *self.routes.values()))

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

    def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
        problems: list[str] = []
        sent = False
        self.attempts = []
        for model in self.models:
            if model.ready():
                continue
            # Stop (the step's token) ends the chain between models; so does a deadline with too little time left.
            self.budget.check()
            if self.budget.left(self.clock) < MIN_REQUEST_SECONDS:
                problems.append(f"I stopped: {NO_TIME}")
                break
            # Options such as answer_tokens reach models that take them (LocalModel, CloudModel). Only a cloud model
            # takes the purpose, which it writes to the usage log as one word, and the budget.
            asker: Any = model
            extra: dict[str, Any] = ({"purpose": self.purpose, "budget": self.budget} if isinstance(model, CloudModel)
                                     else {})
            if id(model) in self.allowed:
                extra["only"] = self.allowed[id(model)]
            answer: Answer = (asker.ask(prompt, system=system, **options, **extra) if system
                              else asker.ask(prompt, **options, **extra))
            self.attempts.append((str(getattr(model, "label", "")), is_cloud(model), not answer.problem))
            if not answer.problem:
                self.last_used = model.label
                return answer
            problems.append(answer.problem)
            sent = sent or getattr(answer, "sent", True)
        if problems:  # a provider skipped for its spend cap is said too (LLM-004); with none asked, ready() says it
            problems += [capped for model in self.models if isinstance(model, CloudModel) and (capped := model.capped())]
        # Whether any member's request may have reached its model (the C2 re-check 2's N5).
        return Answer(problem=" ".join(problems) or self.ready() or "No model answered.", sent=sent)

    def status(self) -> str:
        """Which model answers now, what follows it, and today's cloud use: for "model status" and voice-os check."""
        if not self.models:
            return "No model is configured."
        first = next((model for model in self.models if not model.ready()), None)
        later = [_named(model) for model in self.models if model is not first and not model.ready()]
        parts = [f"{_named(first)} answers." if first is not None else self.ready()]
        if later:
            parts.append("If it cannot: " + ", then ".join(later) + ".")
        local = next((model for model in self.models if not isinstance(model, CloudModel)), None)
        if local is not None and (first is not local) and hasattr(local, "status"):
            parts.append(str(local.status()))
        if self.routes:
            parts.append("Routes: " + "; ".join(f"{purpose} {_first_label(models)}"
                                                for purpose, models in self.routes.items()) + ".")
        capped = [model.provider.label for model in self.models if isinstance(model, CloudModel) and model.capped()]
        if capped:
            parts.append(f"Spend cap reached today: {', '.join(dict.fromkeys(capped))}.")
        used = usage_summary(self.usage_path)
        if used:
            parts.append(used)
        return " ".join(part for part in parts if part)

    @property
    def usage_path(self) -> Path:
        cloud = next((model for model in self.models if isinstance(model, CloudModel) and model.usage), None)
        return cloud.usage if cloud is not None and cloud.usage is not None else USAGE_LOG

    def release(self) -> bool:
        """Unload a local model that answered; cloud models hold no memory here."""
        released = False
        for model in self.models:
            release = getattr(model, "release", None)
            if callable(release) and not isinstance(model, CloudModel):
                released = bool(release()) or released
        return released


def _first_is_cloud(models: Sequence[ChatModel]) -> bool:
    for model in models:
        if not model.ready():
            return isinstance(model, CloudModel)
    return False


def _first_label(models: Sequence[ChatModel]) -> str:
    return next((model.label for model in models if not model.ready()), "no model ready")


def _named(model: Any) -> str:
    """A model's label with the model name for a cloud provider: "OpenRouter openai/gpt-4o (then openrouter/free)"."""
    if not isinstance(model, CloudModel):
        return str(model.label)
    later = f" (then {', '.join(model.provider.fallbacks)})" if model.provider.fallbacks else ""
    return f"{model.label if model.provider.model else model.label + ' default model'}{later}"


def default_chain(
    environ: Mapping[str, str] = os.environ,
    key_file: Path = KEY_FILE,
    local: ChatModel | None = None,
    order: Sequence[str] | None = None,
    overrides: Mapping[str, str] | None = None,
    usage: Path | None = USAGE_LOG,
    routes: Mapping[str, Sequence[str]] | None = None,
    spend_caps: Mapping[str, float] | None = None,
) -> ModelChain:
    """Every free cloud provider with a key, in ``order`` (default: Groq, Gemini, OpenRouter, Cerebras), then local.

    ``routes`` (purpose → provider names) gives a kind of request its own order. Only providers in ``order`` are
    used, so a route never reaches a provider the providers line leaves out; "local" alone means the local model
    only. Every route shares the chain's model objects, so a provider skipped for having no credit is skipped on
    all of them. ``spend_caps`` (provider → amount, config/agent.txt "spend_cap") caps a provider per day.
    """
    chosen = overrides if overrides is not None else model_overrides()
    spares = model_fallbacks() if overrides is None else {}
    by_name = {provider.name: provider for provider in PROVIDERS}
    names = [name for name in (order or [p.name for p in PROVIDERS]) if name in by_name]
    pool: dict[str, CloudModel] = {}
    for name in dict.fromkeys(names):
        provider = by_name[name]
        if name in chosen:
            # replace() keeps the provider's request style (Developers Digest takes one prompt).
            provider = replace(provider, model=chosen[name], fallbacks=spares.get(name, ()))
        pool[name] = CloudModel(provider, environ=environ, key_file=key_file, usage=usage,
                                spend_cap=(spend_caps or {}).get(name))
    tail: list[ChatModel] = [local] if local is not None else []
    routed: dict[str, list[ChatModel]] = {}
    for purpose, wanted in (routes or {}).items():
        picked: list[ChatModel] = [pool[name] for name in dict.fromkeys(wanted) if name in pool]
        if purpose in PURPOSES and (picked or "local" in wanted):
            routed[purpose] = [*picked, *tail]
    return ModelChain([*pool.values(), *tail], routes=routed)


def agent_chain(purpose: str = "") -> ModelChain:
    """The model of the running app: the providers named in config/agent.txt, in order, then the local model, with
    that file's "route" lines for plans, checks, summaries and code attached; ``purpose`` gives that one route.

    "providers local" keeps everything on this computer, whatever the routes say.
    """
    from voice_os.assistant import LocalModel
    from voice_os.report import load_settings

    settings = load_settings()
    if tuple(settings.providers) == ("local",):
        chain = ModelChain([LocalModel()])
    else:
        chain = default_chain(local=LocalModel(), order=settings.providers, routes=dict(settings.routes),
                              spend_caps=dict(settings.spend_caps))
    return chain.for_purpose(purpose) if purpose else chain


def cap_notices(model: Any) -> str:
    """The spend-cap sentences the cloud models of ``model`` hold (a model, or a chain: its members and its routes, the
    shape restricted.quiet walks), taken: the sentence the first time, "" after. The actor says it once, before its
    reply (voice_os.ptt.Actor.accept)."""
    seen: set[int] = set()
    said: list[str] = []

    def walk(item: Any) -> None:
        if item is None or id(item) in seen:
            return
        seen.add(id(item))
        if isinstance(item, CloudModel):
            said.extend(item.notices)
            item.notices.clear()
        for inner in list(getattr(item, "models", None) or []):
            walk(inner)
        for chain in dict(getattr(item, "routes", None) or {}).values():
            for inner in chain:
                walk(inner)

    walk(model)
    return " ".join(dict.fromkeys(said))


def within_step(model: Any, ctx: Any, capability: str) -> Any:
    """``model`` bounded by the running step: its capability's time limit less STEP_RESERVE, and the step's token
    (``ctx.cancel``, which Stop and the time limit cancel). A model that is not a chain is returned as it is."""
    if not isinstance(model, ModelChain):
        return model
    capabilities = getattr(ctx, "capabilities", None)
    spec = capabilities.get(capability) if isinstance(capabilities, Mapping) else None
    limit = float(getattr(spec, "timeout_s", 0.0) or 0.0)
    cancel = getattr(ctx, "cancel", None)
    seconds = max(limit - STEP_RESERVE, MIN_REQUEST_SECONDS) if limit else 0.0
    return model.within(seconds, cancel if isinstance(cancel, CancelToken) else None)


def for_purpose(model: Any, purpose: str) -> Any:
    """The model for one kind of request (voice_os.report.PURPOSES): a chain's route from config/agent.txt, or the
    model itself when it is not a chain (the local model alone, a test's stand-in)."""
    # A sender's gated model (voice_os.consent.Gated) takes the purpose too, and keeps deciding each request.
    takes = isinstance(model, ModelChain) or getattr(type(model), "takes_purpose", False) is True
    return model.for_purpose(purpose) if takes else model


def files_model(chain: Any) -> Any:
    """The model that may read project files (explanations, code changes): the chain, or the local model alone
    when config/agent.txt says ``cloud_files no``."""
    from voice_os.assistant import LocalModel
    from voice_os.report import load_settings

    return chain if load_settings().cloud_files else LocalModel()


# The bound "route" of a capability that sends project files or screen words (voice_os.registry ROUTED), or the
# person's words and a page's text (voice_os.cloudsend), to a model:
# LOCAL_ROUTE, or every concrete cloud model the run may ask, in the order asked ("<model> at <provider>": a
# provider's fallback models are named too, since OpenRouter forwards each to its own company), joined by
# ROUTE_SEPARATOR. The full list is bound, audited and shown with the plan; the question groups it by company
# (voice_os.controls.route_phrase).
LOCAL_ROUTE = "local"
ROUTE_SEPARATOR = ", "
ROUTE_CHANGED = "The cloud models changed since I asked, so I sent nothing. Say it again."
# Model ids that let the service pick any model (OpenRouter's free and auto routers); "" is a service's own default
# (Developers Digest). A routed send never goes to them: nobody could say who reads it.
ROUTER_MODELS = frozenset({"", "openrouter/free", "openrouter/auto"})
_LABEL_CHARACTERS = re.compile(r"[^A-Za-z0-9 ./:_-]")


def _clean(text: str) -> str:
    return _LABEL_CHARACTERS.sub("", text).strip()[:80]


def route_name(model: Any) -> str:
    """A model's label as a route names it: no separator or other character a step argument may not hold."""
    label = _clean(str(getattr(model, "label", "")))
    return label if label and label != LOCAL_ROUTE else "a cloud model"


def route_entries(model: Any) -> list[str]:
    """What a route names for one cloud member: each model a CloudModel would try now, as "<model> at
    <provider>", less the router ids (ROUTER_MODELS); another cloud stand-in by its label."""
    if not isinstance(model, CloudModel):
        return [route_name(model)]
    host = _clean(model.provider.label) or "a cloud provider"
    return [f"{_clean(name)} at {host}" for name in model.models_now() if name not in ROUTER_MODELS and _clean(name)]


def _members(model: Any, purpose: str) -> tuple[Any, list[Any]]:
    """The chain for ``purpose`` and the members a request may reach now: its local models, and the cloud models that
    config/agent.txt lists now (``listed``), read when the request is decided (GATE-2 fix round 1, H-3)."""
    from voice_os.report import load_settings

    chain = for_purpose(model, purpose) if purpose else model
    members = chain.models if isinstance(chain, ModelChain) else [chain] if chain is not None else []
    settings = load_settings()
    return chain, [member for member in members if listed(member, purpose, settings)]


def listed(member: Any, purpose: str, settings: Any) -> bool:
    """Whether ``member`` may be asked now under ``settings`` (config/agent.txt as it reads now): a local model always;
    a cloud model only while the providers line lists its provider, and the purpose's route line (the "code" line for
    "change" when it has none) does too, when there is one. "providers local", or a route line naming only "local",
    keeps the request on this computer. Narrowing only: a provider added while Voice OS runs waits for a restart
    (the chain is built at start)."""
    if not is_cloud(member):
        return True
    providers = tuple(settings.providers)
    if providers == ("local",):
        return False
    provider = getattr(getattr(member, "provider", None), "name", None)
    if provider is None:
        return True  # a stand-in with no provider (the tests'): the providers line names real providers only
    routes = dict(settings.routes)
    word = purpose_word(purpose) if purpose else ""
    wanted = routes.get(word) or routes.get(_ROUTE_BEFORE.get(word, ""))
    return provider in providers and (wanted is None or provider in wanted)


def reachable(model: Any, purpose: str = "") -> Any:
    """The model for ``purpose`` with only the members config/agent.txt lets a request reach now (``listed``): the model
    itself when nothing is left out, None when nothing is left (GATE-2 fix round 1, H-3 and I-5)."""
    chain, members = _members(model, purpose)
    every = chain.models if isinstance(chain, ModelChain) else [chain] if chain is not None else []
    if len(members) == len(every):
        return chain
    if not members:
        return None
    return ModelChain(members, chain.purpose, clock=chain.clock, budget=chain.budget, allowed=chain.allowed)


def local_only(model: Any) -> Any:
    """``model`` without its cloud providers: the local models of a chain (None when it has none), the model
    itself when it runs here, None for a cloud model."""
    return _kept(model, ())


def _kept(model: Any, names: Sequence[str]) -> Any:
    """``model`` with only its local models and the cloud models ``names`` names, in its own order; each CloudModel
    kept may ask only its named models (ModelChain.allowed)."""
    members = model.models if isinstance(model, ModelChain) else [model] if model is not None else []
    kept: list[Any] = []
    allowed: dict[int, list[str]] = {}
    for member in members:
        if not is_cloud(member):
            kept.append(member)
        elif isinstance(member, CloudModel):
            host = _clean(member.provider.label) or "a cloud provider"
            mine = [name for name in member.models_now() if f"{_clean(name)} at {host}" in names
                    and name not in ROUTER_MODELS]
            if mine:
                kept.append(member)
                allowed[id(member)] = mine
        elif route_name(member) in names:
            kept.append(member)
    if not kept:
        return None
    if isinstance(model, ModelChain):
        return ModelChain(kept, model.purpose, clock=model.clock, budget=model.budget, allowed=allowed)
    return model if not allowed else ModelChain(kept, allowed=allowed)


def route_label(model: Any, purpose: str = "", cloud_allowed: bool = True) -> str:
    """Where a request of ``purpose`` may go now: LOCAL_ROUTE when the first ready model of that route that may
    get routed text runs on this computer (or none is ready, or ``cloud_allowed`` is False), else every concrete
    cloud model of the route it may reach, in order (a failing one falls through to the next). Computed in code
    from the configured chain, never from a model's answer."""
    _chain, members = _members(model, purpose)
    ready = [member for member in members if not member.ready()]
    usable = [member for member in ready if not is_cloud(member) or route_entries(member)]
    if not cloud_allowed or not usable or not is_cloud(usable[0]):
        return LOCAL_ROUTE
    names = [name for member in usable if is_cloud(member) for name in route_entries(member)]
    return ROUTE_SEPARATOR.join(dict.fromkeys(names))


def model_words(arguments: Mapping[str, str]) -> str:
    """How a reply names the model a routed step asked: "the local model" only on a local route."""
    return "the local model" if arguments.get("route") == LOCAL_ROUTE else "a language model"


def routed(model: Any, arguments: Mapping[str, str], purpose: str = "", cloud_allowed: bool = True) -> tuple[Any, str]:
    """The model a routed capability asks, or None and what to say. The step's bound route decides: local keeps
    the chain's local models only (what was asked, if anything, was "on this computer"), as ``cloud_allowed``
    False does; a cloud route is computed again first, and when it is not the one approved nothing is sent
    (ROUTE_CHANGED); else the chain keeps only the cloud models the question named, and its local models. A step run
    without the runtime's binder (a direct call) has no route and keeps the chain."""
    chain, _members_now = _members(model, purpose)
    route = arguments.get("route")
    if route is None:
        return (chain if cloud_allowed else local_only(chain)), ""
    if not cloud_allowed or route == LOCAL_ROUTE:
        return local_only(chain), ""
    if route_label(model, purpose, cloud_allowed) != route:
        return None, ROUTE_CHANGED
    return _kept(chain, route.split(ROUTE_SEPARATOR)), ""


def bound_model(model: Any, arguments: Mapping[str, str], purpose: str, cloud_allowed: bool = True) -> tuple[Any, str]:
    """The model a step that sends the person's words or a page's text asks (I-1, cloudsend.SENDS): as ``routed``,
    except that a run with no bound route asks only the local models. No question named a cloud model, so none may
    get the text (fail closed; Ahmad, 2026-11-16, D5)."""
    if "route" not in arguments:
        chain, _members_now = _members(model, purpose)
        return local_only(chain), ""
    return routed(model, arguments, purpose, cloud_allowed)


__all__ = ["LOCAL_ROUTE", "PROVIDERS", "ROUTER_MODELS", "ROUTE_CHANGED", "ROUTE_SEPARATOR", "Budget", "CloudModel",
           "DaySpend", "ModelChain", "Provider", "agent_chain", "bound_model", "cap_notices", "default_chain",
           "files_model", "for_purpose", "local_only", "model_words", "purpose_word", "reachable", "record_usage",
           "route_entries", "route_label", "route_name", "routed", "scrub", "speakable", "usage_summary", "within_step"]
