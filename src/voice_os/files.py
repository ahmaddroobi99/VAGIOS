"""Read and search only the roots listed in config.

Search is a conjunctive token scan: every whitespace-separated token must occur
in the relative path or in the file's UTF-8 text. It is not a ranked retriever.
File text is quoted data. It cannot add a capability, change a tier, or approve
an action. A path is kept only when it has no ``..`` segment and its resolved
path stays inside one configured root.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from voice_os.paths import ROOT
from voice_os.controls import control_command
from voice_os.sites import reserved_search

CONFIG = ROOT / "config" / "approved-roots.txt"
SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        ".grok",
        "__pycache__",
        "models",
        "state",
        "node_modules",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
    }
)
_BANNED = frozenset({"/", "/home", "/tmp", "/etc", "/usr", "/var", "/proc", "/sys", "/dev", "/root"})
_THIS = frozenset(
    {
        "explain this project",
        "explain the project",
        "describe this project",
        "describe the project",
        "what is this project",
    }
)
_NAMED = re.compile(r"^(?:explain|describe)\s+(?:the\s+)?(.+?)\s+project$")
_REFUSE = re.compile(
    r"^(?:edit|change|modify|delete|remove|move|rename)\b.*\b(?:files|file|code|project)\b"
)
_FIND = re.compile(r"^(?:find|search)(?:\s+files)?(?:\s+for)?\s+(.+)$")
_READ = re.compile(r"^(?:read|summarize)\s+(?:the\s+)?(?:file|document)\s+(.+)$")
_PLAN = re.compile(r"^plan\s+(?:a\s+)?change(?:\s+to\s+(.+))?$")
_IN_ROOT = re.compile(r"^(?P<body>.+?)\s+in\s+(?:the\s+)?(?P<root>.+)$")
# Names of files that hold keys, passwords or tokens (secret_name; voice_os.fileplan protects the same names).
_SECRET_WORDS = re.compile(r"password|secret|credential", re.IGNORECASE)
# Names that hold a secret unless the file is source code or a document (token.py, id_generator.py, passwd.c).
_SECRET_DATA_WORDS = re.compile(r"passwd|service[_-]?account", re.IGNORECASE)
_CODE_SUFFIXES = (".py", ".pyi", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".kts",
                  ".scala", ".c", ".h", ".cc", ".cpp", ".hpp", ".cs", ".rb", ".php", ".swift", ".sh", ".bash", ".zsh",
                  ".lua", ".pl", ".ex", ".exs", ".dart", ".vue", ".svelte", ".html", ".css", ".md", ".rst", ".adoc")
_SECRET_FILES = frozenset({".netrc", ".pgpass", ".npmrc", ".pypirc", "cookies.sqlite", "logins.json", "logins.db",
                           "key3.db", "key4.db", "cert9.db"})
SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".kdbx", ".kdb", ".gpg", ".asc", ".age", ".ovpn", ".jks",
                   ".keystore", ".ppk", ".p8", ".wallet", ".keytab", ".token")
# Folders whose files are all secret, wherever they are (is_secret); a source file or document in one that is not
# hidden (keys/__init__.py, app/credentials/views.py) is not.
SECRET_FOLDERS = frozenset({"keys", "keyring", "keyrings", "wallet", "wallets", "secrets", "credentials", ".ssh",
                            ".gnupg", ".password-store", ".aws", ".kube", ".docker"})
# A secret's name before ":" or "=", with or without a value: a line that has one is withheld (_withhold).
_SECRET_TEXT = re.compile(
    r"(api[_-]?key|password|secret|token|authorization)\s*[:=]",
    re.IGNORECASE,
)
# One pattern for text shaped like a secret. files._withhold withholds every line it finds in (each line of a
# project file, page or screen a model is shown), scrub_text cuts it from every cloud prompt (voice_os.llm.scrub for
# the cloud chain, voice_os.assistant.Assistant.ask for Claude), and the filters built on them (voice_os.commands,
# voice_os.contextstore) refuse it. What it covers, and why, is in docs/DECISIONS.md (2026-11-10,
# sec-s0-cloud-secret-withholding).
_LABEL = (
    r"(?:api|access|secret|private|account|signing|encryption|master|client|auth)[_ -]?key|secret|token|password"
    r"|passwd|passphrase|pwd|authorization|session[_ -]?(?:id|key|token)"
)
_LABEL_END = r"(?:[_.-]?(?:hash|value|b64|base64|id|v?\d+))?"
# A quoted value, and a value that is not quoted (to the next space). Both stop before a private key block's first
# line, so the block rule cuts all of the block (PRIVATE_KEY="-----BEGIN ...).
_QUOTED = r"""[bBrRuU]{0,2}(?:"(?:(?!-----BEGIN)[^"\n])*"?|'(?:(?!-----BEGIN)[^'\n])*'?)"""
_BARE = r"(?:(?!-----BEGIN)\S)+"
_SEPARATOR = r"[ \t]*(?:=>|:=|[:=])[ \t]*"
# A plural name (api_keys, passwords, secrets, tokens). Its value counts only when quoted, a list or map with a quoted
# item, or a plain word after ":" (YAML) that is not a type name, so "tokens = line.split()" and "input_tokens: int"
# stay.
_PLURAL = rf"(?:{_LABEL})s{_LABEL_END}"
_TYPES = r"(?:int|str|float|bool|bytes|list|dict|tuple|set|frozenset|object|Any|None|Optional|Sequence|Mapping)\b"
# The shapes of keys and tokens themselves, with no name before them: what the development gate looks for inside
# any added line, including the value of a name (voice_os.devgate). SECRET_SHAPE is these and the named forms, in
# the same order as before (the compiled pattern is unchanged).
_PRIVATE_KEY_BLOCK = (
    # A private key block, to its end line, or to the end of the text when that is missing.
    r"(?s:-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----|\Z))"
)
_PREFIXED_KEYS = (
    # Keys and tokens by their prefixes: OpenAI and Anthropic (not inside a word such as vosk-model), Cerebras (csk-,
    # which the sk- rule's look-behind lets through; W5-I B5, E5), Groq, Google, GitHub, AWS, Slack, GitLab, Stripe,
    # Hugging Face, npm, PyPI, SendGrid, DigitalOcean, Shopify. tests/test_scrubbed_logs.py walks every configured
    # provider's key shape.
    r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{8,}|(?<![A-Za-z0-9])csk-[A-Za-z0-9]{20,}"
    r"|gsk_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{30,}|\bya29\.[A-Za-z0-9_-]{20,}"
    r"|gh[oprsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|\bASIA[0-9A-Z]{16}\b"
    r"|xox[abeprs][.-][A-Za-z0-9.-]{10,}|\bxapp-[A-Za-z0-9-]{10,}|\bgl(?:pat|ptt|dt|rt)-[A-Za-z0-9_-]{16,}"
    r"|\b[rs]k_(?:live|test)_[A-Za-z0-9]{16,}|\bhf_[A-Za-z0-9]{30,}|\bnpm_[A-Za-z0-9]{30,}"
    r"|\bpypi-AgE[A-Za-z0-9_-]{16,}|\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}|\bdo[opr]_v1_[A-Za-z0-9]{32,}"
    r"|\bshp(?:at|ca|pa|ss)_[A-Za-z0-9]{32,}"
)
_JSON_WEB_TOKEN = (
    # A JSON web token.
    r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"
)
_BEARER = (
    # A bearer token alone.
    r"(?i:\bbearer\s+[A-Za-z0-9._~+/=-]{12,})"
)
KEY_SHAPE = re.compile("|".join((_PRIVATE_KEY_BLOCK, _PREFIXED_KEYS, _JSON_WEB_TOKEN, _BEARER)))
SECRET_SHAPE = re.compile(
    _PRIVATE_KEY_BLOCK + "|" + _PREFIXED_KEYS + "|" + _JSON_WEB_TOKEN + (
    # A user name with a password inside an address ("git remote -v" can show one).
    r"|[A-Za-z][A-Za-z0-9+.-]*://[^\s/@]*:[^\s/@]*@"
    # A variable named for a secret, with its value ("AWS_SECRET_ACCESS_KEY=…"), and a cookie header to its line's end.
    r"|\b(?:[A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD|COOKIE|CREDENTIALS?)|TOKEN|SECRET|PASSWORD|PASSWD|PWD|CREDENTIALS?)S?(?:_[A-Z0-9_]*)?\b"
    rf"[ \t]*=[ \t]*{_BARE}"
    r"|(?i:\b(?:set-)?cookie\s*:[^\n]*)"
    # A named secret with its value, however it is written: password: …, client_secret = '…', "api_key": "…",
    # 'token' => '…', <password>…; the name may have a prefix (client_, AWS_SECRET_ACCESS_) and a short ending
    # (_hash, _v2). A quoted name needs a quoted value, so code such as "Authorization": f"Bearer {key}" stays.
    rf"|(?i:(?:{_LABEL}){_LABEL_END}{_SEPARATOR}(?:(?:bearer|basic)\s+)?(?:{_QUOTED}|{_BARE}))"
    rf"|(?i:(?:{_LABEL}){_LABEL_END}[\"']{_SEPARATOR}{_QUOTED})"
    rf"|(?i:<(?:{_LABEL}){_LABEL_END}>[^<\n]+)"
    # The same names in the plural, with the stricter values above.
    rf"|(?i:{_PLURAL}[\"']?{_SEPARATOR}(?:{_QUOTED}|[\[{{(][ \t]*[\"'][^\n]*))"
    rf"|(?i:{_PLURAL}[ \t]*:[ \t]+(?!{_TYPES})[^\s()\[\]{{}}=,;#\"']+(?=[ \t]*(?:#[^\n]*)?(?:\r?\n|\Z)))"
    # A docker registry login ("auth": base64 of user:password).
    r"|(?i:[\"']auth[\"'][ \t]*:[ \t]*[\"'][A-Za-z0-9+/=]{8,}[\"'])"
    ) + "|" + _BEARER
)
# A named secret whose value is on the lines after it (_value_lines): nothing after the separator, or only an opening
# bracket, a backslash, a YAML block indicator or an opening quote ('SECRET_KEY = (', 'password: |', '"token":'), or
# a triple quote whose string goes on past the line. A plural name opens one only after ":" with a list, a map or a
# YAML block ('"passwords": [', 'tokens:'), or as an upper-case variable ('SECRETS = {').
_OPEN_LABEL = re.compile(
    # A shell variable may follow export, readonly, local, declare or typeset (W5-I E7: 'export DB_PASSWORD=\\').
    rf"^(?:.*[{{\[(,][ \t]*)?[ \t]*(?:(?:export|readonly|local|declare|typeset)(?:[ \t]+-[A-Za-z]+)*[ \t]+)?"
    rf"(?:(?:[\"']?[\w.$-]*?(?:{_LABEL}){_LABEL_END}[\"']?"
    r"|[\w.]*?(?-i:\b(?:[A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD|CREDENTIALS?)|TOKEN|SECRET|PASSWORD|PASSWD|PWD|CREDENTIALS?)S?(?:_[A-Z0-9_]*)?\b))"
    r"[ \t]*(?:=>|:=|[:=])[ \t]*(?:(?P<open>[(\[{]|\\|[|>][-+0-9]*|[\"'])"
    r"|(?P<triple>\"\"\"|''')(?:(?!\"\"\"|''')[^\r\n])*)?"
    rf"|[\"']?[\w.$-]*?{_PLURAL}[\"']?[ \t]*:[ \t]*(?P<plural>[\[{{]|[|>][-+0-9]*)?)"
    r"[ \t]*(?:#[^\r\n]*|//[^\r\n]*)?\r?$",
    re.IGNORECASE,
)
# A matched name and value (_harmless): what is before the first separator, and what is after it.
_NAME_VALUE = re.compile(r"^(?P<name>[^:=<>]*?)[\"']?[ \t]*(?:=>|:=|[:=])[ \t]*(?P<value>.*)$", re.DOTALL)
# The first and last lines of a private key block: _withhold withholds every line from one to the other.
_KEY_BEGIN = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
_KEY_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,40}")
# A line "<project>: <spoken name>, <spoken name>" (load_library); no project line can have the colon.
_SPOKEN_LINE = re.compile(r"(?P<root>[A-Za-z0-9][A-Za-z0-9_-]{0,40}):[ \t]*(?P<names>.*)")
_SPOKEN_NAME = re.compile(r"[a-z0-9]+(?: [a-z0-9]+){0,3}")
_SPOKEN_LIMIT = 8
_SCAN_LIMIT = 4000
_TEXT_LIMIT = 64 * 1024
_QUOTE_LIMIT = 160


@dataclass(frozen=True)
class ApprovedRoot:
    name: str
    path: Path
    # Other names the owner says for it ("voice-os: my voice project" in config/approved-roots.txt; load_library).
    spoken_names: tuple[str, ...] = ()


@dataclass(frozen=True)
class FileLibrary:
    roots: tuple[ApprovedRoot, ...]

    def named(self, name: str) -> ApprovedRoot | None:
        key = _key(name)
        if not key:
            return None
        for root in self.roots:
            if _key(root.name) == key:
                return root
        return None

    def spoken(self, name: str) -> tuple[ApprovedRoot, ...]:
        """Every root a spoken name means, compared whole (case, spaces and hyphens aside): the roots it is the listed
        name of, else those whose folder has that name. Never by a part of a name; more than one is a question, not a
        guess (projects.resolve)."""
        key = _key(name)
        if not key:
            return ()
        listed = tuple(root for root in self.roots
                       if _key(root.name) == key or any(_key(spoken) == key for spoken in root.spoken_names))
        return listed or tuple(root for root in self.roots if _key(root.path.name) == key)

    def by_folder(self, folder: str) -> ApprovedRoot | None:
        """The root whose folder has this name, as VS Code titles and GitHub show it."""
        key = _key(folder)
        if not key:
            return None
        for root in self.roots:
            if _key(root.path.name) == key:
                return root
        return None


@dataclass(frozen=True)
class FileIntent:
    kind: str
    root: str = ""
    query: str = ""
    path: str = ""
    message: str = ""


def load_library(path: Path | None = None, base: Path | None = None) -> FileLibrary:
    """Load the allowlist. A missing default file means this repository only."""
    source = CONFIG if path is None else path
    root_base = ROOT if base is None else base
    if not source.is_file():
        if path is None:
            return FileLibrary((ApprovedRoot("voice-os", ROOT.resolve()),))
        return FileLibrary(())
    found: list[ApprovedRoot] = []
    seen: set[str] = set()
    spoken: dict[str, list[str]] = {}
    for line in source.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        names = _SPOKEN_LINE.fullmatch(stripped)
        if names is not None:
            # "voice-os: my voice project, lab two": other spoken names of a listed project (DIRECTIVE_10 Phase D).
            given = spoken.setdefault(_key(names.group("root")), [])
            for raw in names.group("names").split(","):
                name = " ".join(raw.lower().replace("-", " ").split())
                if _SPOKEN_NAME.fullmatch(name) and name not in given and len(given) < _SPOKEN_LIMIT:
                    given.append(name)
            continue
        parts = stripped.split(None, 1)
        if len(parts) != 2 or not _NAME.fullmatch(parts[0]):
            continue
        if _key(parts[0]) in seen:
            continue
        resolved = _allow_root(root_base, parts[1])
        if resolved is None:
            continue
        seen.add(_key(parts[0]))
        found.append(ApprovedRoot(parts[0], resolved))
    return FileLibrary(tuple(replace(root, spoken_names=tuple(spoken.get(_key(root.name), ()))) for root in found))


def file_command(text: str) -> tuple[str, str]:
    """Return a file-command kind and its remainder, or ('', '')."""
    norm = re.sub(r"^please\s+", "", text.strip(" ?.!"))
    # These open a page or act on one. They are not a scan of approved files.
    if reserved_search(norm) or control_command(norm) is not None:
        return "", ""
    if norm in _THIS:
        return "explain_project", ""
    named = _NAMED.match(norm)
    if named:
        return "explain_project", named.group(1).strip()
    if _REFUSE.match(norm):
        return "refuse_edit", ""
    found = _FIND.match(norm)
    if found:
        return "search_approved_files", found.group(1).strip()
    reading = _READ.match(norm)
    if reading:
        return "read_document", reading.group(1).strip()
    planning = _PLAN.match(norm)
    if planning:
        return "plan_change", (planning.group(1) or "").strip()
    return "", ""


def interpret(text: str, library: FileLibrary, here: Callable[[], str] | None = None) -> FileIntent | None:
    """A file request, or None. ``here`` names the project in view when none is spoken."""
    kind, rest = file_command(text)
    if not kind:
        return None
    if kind == "refuse_edit":
        return FileIntent("message", message="I can read this project. I do not edit files.")
    if kind == "explain_project":
        return _rooted(library, "explain_project", rest, here)
    if kind == "plan_change":
        intent = _rooted(library, "plan_change", "", here)
        if intent.kind == "message":
            return intent
        return FileIntent("plan_change", root=intent.root, query=rest or "unspecified")
    if kind == "search_approved_files":
        query, spoken = _split_root(library, rest)
        intent = _rooted(library, "search_approved_files", spoken, here)
        if intent.kind == "message":
            return intent
        return FileIntent("search_approved_files", root=intent.root, query=query)
    path_text, spoken = _split_root(library, spoken_path(rest))
    intent = _rooted(library, "read_document", spoken, here)
    if intent.kind == "message":
        return intent
    return FileIntent("read_document", root=intent.root, path=path_text)


def explain_report(library: FileLibrary, root_name: str) -> tuple[str, str]:
    root = library.named(root_name)
    if root is None:
        return "I do not have an approved project by that name.", "unknown root"
    base = root.path
    evidence: list[str] = []
    title = root.name
    readme = safe_text(base, "README.md")
    if readme is not None:
        evidence.append("README.md")
        heading = _heading(readme)
        if heading:
            title = heading
    entry = _entry(base)
    if entry != "no entry point I can see":
        evidence.append(entry)
    tests = "no test directory I can see"
    if _inside_dir(base, "tests"):
        tests = "tests"
        evidence.append("tests")
    deps, dep_file = _dependencies(base)
    if dep_file:
        evidence.append(dep_file)
    # The test command the project declares (as "run the tests" would run it, said as typed) and its framework
    # markers; each sentence only when there is something to say, with the files it came from as evidence.
    command = declared_tests(base)
    declared = declared_in(base, command) if command is not None else ""
    test_line = f"The test command is {command.said()}. " if command is not None and declared else ""
    named, sources = frameworks(base)
    framework_line = f"Frameworks: {', '.join(named)}. " if named else ""
    for name in ([declared] if test_line else []) + sources:
        if name not in evidence:
            evidence.append(name)
    kind = "a Python" if _looks_python(base) else "an unspecified"
    shown = ", ".join(evidence) if evidence else "no project files I could read"
    speech = (
        f"{title} is {kind} project. "
        f"Entry point {entry}. "
        f"Tests are in {tests}. "
        f"{test_line}{framework_line}"
        f"Dependencies: {_format_deps(deps)}. "
        f"Evidence: {shown}."
    )
    return speech, shown


def search_report(library: FileLibrary, root_name: str, query: str) -> tuple[str, str]:
    root = library.named(root_name)
    if root is None:
        return "I do not have an approved project by that name.", "unknown root"
    if len(query) > 80:
        return "That query is too long.", "refused"
    tokens = [part for part in query.lower().split() if part]
    if not tokens:
        return "Say what to find.", "refused"
    hits = _scan(root.path, tokens)
    if not hits:
        return f"I found no files in {root.name} for {query}.", "0 files"
    shown = hits[:5]
    listed = ", ".join(shown)
    evidence = f"{len(hits)} files: {listed}"
    if len(hits) > 5:
        return f"I found {len(hits)} files in {root.name}. First five: {listed}.", evidence
    noun = "file" if len(hits) == 1 else "files"
    return f"I found {len(hits)} {noun} in {root.name}. {listed}.", evidence


def read_report(library: FileLibrary, root_name: str, relative: str) -> tuple[str, str]:
    root = library.named(root_name)
    if root is None:
        return "I do not have an approved project by that name.", "unknown root"
    if _blocked(relative) or len(relative) > 200:
        return f"I cannot read that path in {root.name}.", "refused"
    located = _locate(root.path, relative)
    if located is None:
        return f"I cannot find {relative} in {root.name}.", "refused"
    if isinstance(located, str):
        return f"More than one file matches {relative} in {root.name}.", "refused"
    path = located
    display = path.resolve().relative_to(root.path.resolve()).as_posix()
    if is_secret(path) or _blocked(display):
        return f"I will not read {display}.", "refused"
    if path.is_dir():
        return f"{display} is a directory in {root.name}.", "refused"
    if not path.is_file():
        return f"I cannot find {relative} in {root.name}.", "refused"
    try:
        data = path.read_bytes()[:_TEXT_LIMIT]
    except OSError:
        return f"I could not read {display}.", "refused"
    if b"\0" in data:
        return f"{display} is not a text file. I did not read it.", display
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        return f"{display} is not a text file. I did not read it.", display
    count = len(text.splitlines())
    quote = _excerpt(display, text)
    if quote and secret_line(quote):
        return f"{display}, {count} lines. It contains a secret-looking line, which I will not read.", display
    if not quote:
        return f"{display}, {count} lines. It has no text.", display
    if len(quote) > _QUOTE_LIMIT:
        quote = quote[: _QUOTE_LIMIT - 3] + "..."
    return f"{display}, {count} lines. It says: {quote}", display


def plan_report(library: FileLibrary, root_name: str, topic: str) -> tuple[str, str]:
    """Speak a plan. This does not read file text and does not write."""
    root = library.named(root_name)
    if root is None:
        return "I do not have an approved project by that name.", "unknown root"
    about = topic.strip() or "unspecified"
    if len(about) > 80:
        return "That request is too long.", "refused"
    return (
        f"I would plan a change about {about} in {root.name}. I have not edited a file.",
        "not edited",
    )


def spoken_path(text: str) -> str:
    """Turn 'docs slash status dot md' into docs/status.md."""
    out: list[str] = []
    for part in text.split():
        if part == "slash":
            out.append("/")
        elif part == "dot":
            out.append(".")
        else:
            if out and out[-1] not in {"/", "."}:
                out.append(" ")
            out.append(part)
    return "".join(out).strip()


# What "explain the architecture" may send: whole guide files, then the first
# lines of each source file. Sizes are stated in the request, never cut silently.
_GUIDES = ("README.md", "docs/architecture/system-overview.md", "pyproject.toml", "package.json", "requirements.txt")
_SOURCE = frozenset({".py", ".ts", ".js", ".go", ".rs", ".java", ".sh"})
_HEAD_LINES = 40
_TREE_LIMIT = 400
BUNDLE_LIMIT = 90_000
WITHHELD = "[a line that may hold a secret was withheld]"


# The words a label is made of, and the words of a name that say it holds a secret (_harmless).
_LABEL_WORDS = frozenset({"password", "passwd", "passphrase", "pwd", "secret", "token", "tokens", "key", "auth"})
_STRONG_WORDS = frozenset({"password", "passwords", "passwd", "passphrase", "pwd", "secret", "secrets", "token",
                           "tokens", "api", "access", "private", "signing", "encryption", "master", "client", "auth",
                           "authorization", "session", "credential", "credentials", "cookie"})


def _harmless(found: str) -> bool:
    """A SECRET_SHAPE match that is not a secret: a token count of up to seven digits (FIX_CONTEXT_TOKENS = 6144), a
    value that is its own label word ("password": "Password", a form's label), or a value that is one of its name's
    words when no word of the name says secret (UI_KEY = "ui"; DB_PASSWORD = "db" is not harmless)."""
    parts = _NAME_VALUE.match(found)
    if parts is None:
        return False
    words = [word for word in re.split(r"[^a-z0-9]+", parts["name"].casefold()) if word]
    value = parts["value"].strip().rstrip(",;").strip().strip("\"'").strip().casefold()
    if re.fullmatch(r"\d[\d_]*", value):
        return "tokens" in words and len(value) <= 7
    if not value or value not in words:
        return False
    return value in _LABEL_WORDS or not any(word in _STRONG_WORDS for word in words)


# Every shape SECRET_SHAPE, _SECRET_TEXT and _OPEN_LABEL know has one of these in it, case folded: a line with none
# is not searched (the patterns cost about a millisecond a kilobyte; most lines have none of these).
_NEEDLES = ("-----begin", "sk-", "gsk_", "aiza", "ya29.", "gho_", "ghp_", "ghr_", "ghs_", "ghu_", "github_pat_", "akia",
            "asia", "xox", "xapp-", "glpat-", "glptt-", "gldt-", "glrt-", "k_live_", "k_test_", "hf_", "npm_",
            "pypi-age", "sg.", "_v1_", "shp", "eyj", "://", "key", "token", "secret", "passw", "pwd", "cookie",
            "credential", "passphrase", "auth", "session", "bearer")


def _may_hold(text: str) -> bool:
    low = text.casefold()
    return any(needle in low for needle in _NEEDLES)


def secret_line(text: str) -> bool:
    """True when ``text`` may hold a secret: a shape SECRET_SHAPE knows (not a _harmless one), or a secret's name
    before ":" or "="."""
    return _may_hold(text) and (any(not _harmless(found.group()) for found in SECRET_SHAPE.finditer(text))
                                or _SECRET_TEXT.search(text) is not None)


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _deeper(line: str, indent: int) -> bool:
    """A line under a name at ``indent``: indented deeper, or a YAML list item at the same indent."""
    return _indent(line) > indent or (_indent(line) == indent and line.lstrip().startswith("- "))


def _nested(lines: list[str], after: int, indent: int, found: set[int]) -> int:
    """Add to ``found`` the lines from ``after`` on that are indented deeper than ``indent`` (or are YAML list items at
    it), blank lines included when the value goes on after them; the index of the first line after them."""
    while after < len(lines):
        ahead = after
        while ahead < len(lines) and not lines[ahead].strip():
            ahead += 1
        if ahead == len(lines) or not _deeper(lines[ahead], indent):
            break
        found.update(range(after, ahead + 1))
        after = ahead + 1
    return after


def _bracket_ends(lines: list[str]) -> list[int]:
    """For each line index i, the end of a value whose opening bracket is the last thing on line i - 1: one past the
    first line from i on after which more brackets have closed than opened since line i, or -1 when there is none (the
    bracket never closes). Found for every line in one pass from the end (the next smaller running total), so a text
    with many brackets that never close is not walked to its end once for each."""
    totals = [0]
    for line in lines:
        totals.append(totals[-1] + sum(line.count(mark) for mark in "([{") - sum(line.count(mark) for mark in ")]}"))
    ends = [-1] * len(totals)
    smaller: list[int] = []
    for index in range(len(totals) - 1, -1, -1):
        while smaller and totals[smaller[-1]] >= totals[index]:
            smaller.pop()
        ends[index] = smaller[-1] if smaller else -1
        smaller.append(index)
    return ends


def _value_lines(lines: list[str]) -> set[int]:
    """The indexes of the lines that hold the value of a name _OPEN_LABEL finds with no value on its own line: to the
    bracket that closes the opening one, the end of a backslash continuation (comment lines in it included), the
    closing quote, or, for a YAML block or an empty value, while the lines are indented deeper than the name's (or are
    YAML list items at its indent), blank lines included when the value goes on after them. A bracket that never
    closes (the first lines of a file, output cut short) is taken as an empty value is, while the lines are indented
    deeper: where its value ends cannot be told, and taking every later line hid the rest of a test run (N-run-15)."""
    found: set[int] = set()
    ends: list[int] | None = None
    index = 0
    while index < len(lines):
        named = _OPEN_LABEL.match(lines[index]) if _may_hold(lines[index]) else None
        if named is None:
            index += 1
            continue
        opener = named["open"] or named["triple"] or named["plural"] or ""
        indent, after = _indent(lines[index]), index + 1
        if opener and opener in "([{":
            ends = _bracket_ends(lines) if ends is None else ends
            if ends[after] < 0:
                after = _nested(lines, after, indent, found)
            else:
                found.update(range(after, ends[after]))
                after = ends[after]
        elif opener == "\\":
            while after < len(lines):
                found.add(after)
                after += 1
                line = lines[after - 1].strip()
                if not (line.endswith("\\") or line.startswith(("#", "//")) or not line):
                    break
        elif opener and opener[0] in "\"'":
            while after < len(lines):
                found.add(after)
                after += 1
                if opener in lines[after - 1]:
                    break
        else:
            after = _nested(lines, after, indent, found)
        index = after
    return found


def scrub_text(text: str) -> str:
    """``text`` with anything shaped like a key or password replaced by "[withheld]", and the lines that hold a named
    secret's value (_value_lines) too; applied to every cloud prompt. It finds what _withhold finds, so a line a model
    is shown is never cut differently by the two."""
    if not _may_hold(text):
        return text
    lines = text.split("\n")
    for index in _value_lines(lines):
        lines[index] = "[withheld]\r" if lines[index].endswith("\r") else "[withheld]"
    return SECRET_SHAPE.sub(lambda found: found.group() if _harmless(found.group()) else "[withheld]",
                            "\n".join(lines))


def _withhold(text: str, mark: str = WITHHELD) -> tuple[str, int]:
    """The text with every line that may hold a secret replaced by ``mark``, and how many were: each line secret_line
    flags, the lines that hold a named secret's value when its name has none on its own line (_value_lines), and
    every line of a private key block, from its first line to its last (or to the end of the text)."""
    lines = text.splitlines()
    values = _value_lines(lines)
    count = 0
    inside = False
    for index, line in enumerate(lines):
        begin = _KEY_BEGIN.search(line)
        if (begin is not None or inside or index in values or secret_line(line)
                or (_may_hold(line) and _OPEN_LABEL.match(line) is not None)):
            lines[index] = mark
            count += 1
        if begin is not None:
            inside = True
        if inside and _KEY_END.search(line, begin.end() if begin is not None else 0):
            inside = False
    return "\n".join(lines), count


@dataclass(frozen=True)
class Bundle:
    root: str
    tree: tuple[str, ...]
    files: tuple[tuple[str, str], ...]
    heads: tuple[tuple[str, str], ...]
    skipped: int
    left_out: int
    head_lines: int = _HEAD_LINES

    @property
    def chars(self) -> int:
        return sum(len(text) for _name, text in self.files + self.heads) + sum(len(name) + 1 for name in self.tree)

    def summary(self) -> str:
        parts = [", ".join(name for name, _text in self.files) or "no guide files", "the file list"]
        if self.heads:
            parts.append(f"the first {self.head_lines} lines of {len(self.heads)} source files")
        return " and ".join(parts)


def project_bundle(
    library: FileLibrary,
    root_name: str,
    limit: int = BUNDLE_LIMIT,
    head_lines: int = _HEAD_LINES,
    guides: tuple[str, ...] = _GUIDES,
    tree_limit: int = _TREE_LIMIT,
) -> Bundle | None:
    """Files from one approved root for a read-only explanation; None for an unknown root.

    Secret-looking files are never listed; every line that may hold a key or
    password is replaced and counted. A guide file too long for what is left of
    the limit is cut, and its name then says how much was kept.
    """
    root = library.named(root_name)
    if root is None:
        return None
    base = root.path.resolve()
    tree: list[str] = []
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        dirnames[:] = sorted(name for name in dirnames if name not in SKIP_DIRS and not name.startswith("."))
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if filename.startswith(".") or is_secret(path) or confined_file(base, path) is None:
                continue
            tree.append(path.relative_to(base).as_posix())
            if len(tree) >= tree_limit:
                break
        if len(tree) >= tree_limit:
            break
    files: list[tuple[str, str]] = []
    heads: list[tuple[str, str]] = []
    skipped = left_out = 0
    used = sum(len(name) + 1 for name in tree)
    for relative in guides:
        raw = safe_text(base, relative)
        if raw is None:
            continue
        text, withheld = _withhold(raw)
        skipped += withheld
        room = limit - used
        if len(text) <= room:
            files.append((relative, text))
            used += len(text)
        elif room >= 1500:
            kept = text[: room // 2]
            files.append((f"{relative} (first {len(kept)} of {len(text)} characters)", kept))
            used += len(kept)
        else:
            left_out += 1
    for relative in tree:
        if Path(relative).suffix not in _SOURCE or relative in guides:
            continue
        source = safe_text(base, relative)
        if source is None:
            continue
        head, withheld = _withhold("\n".join(source.splitlines()[:head_lines]))
        skipped += withheld
        if used + len(head) > limit:
            left_out += 1
        else:
            heads.append((relative, head))
            used += len(head)
    return Bundle(root.name, tuple(tree), tuple(files), tuple(heads), skipped, left_out, head_lines)


def secret_name(name: str, *, strict: bool = False) -> bool:
    """A file or folder name that looks like it holds a key, password or token: the one name test of is_secret and
    of voice_os.fileplan (which protects such files from moves and renames). Private keys (id_* but not .pub),
    tokens (token.json, github_token), kubeconfig, service accounts, key, certificate, password-store, encrypted
    and VPN files, browser login stores, .env files, and names with password, passwd, secret or credential in them.
    Source code and documents (token.py, id_generator.py, passwd.c, service_account.py) are not secret by the id_,
    token, kubeconfig, passwd and service-account rules unless ``strict`` (voice_os.fileplan) is set."""
    low = name.casefold()
    stem = low.split(".", 1)[0]
    if (low.startswith(".env") or low.endswith(".env") or low in _SECRET_FILES or low.endswith(SECRET_SUFFIXES)
            or _SECRET_WORDS.search(low) is not None):
        return True
    if not strict and low.endswith(_CODE_SUFFIXES):
        return False
    return (
        low.startswith("kubeconfig")
        or (low.startswith("id_") and not low.endswith(".pub"))
        or stem == "token"
        or stem.endswith(("_token", "-token"))
        or _SECRET_DATA_WORDS.search(low) is not None
    )


def is_secret(path: Path, *, strict: bool = False) -> bool:
    """A file Voice OS never reads, lists, searches or sends: its name looks secret (secret_name), or it is inside a
    folder that holds keys or passwords (SECRET_FOLDERS), unless it is source code or a document in a folder that is
    not hidden. ``strict`` (voice_os.fileplan) makes no exception for source code."""
    code = (not strict and path.name.casefold().endswith(_CODE_SUFFIXES)
            and not secret_name(path.name, strict=True))
    return secret_name(path.name, strict=strict) or any(
        part.casefold() in SECRET_FOLDERS and (part.startswith(".") or not code) for part in path.parts[:-1])


def _allow_root(base: Path, raw: str) -> Path | None:
    text = raw.strip()
    if not text or text.startswith("~") or ".." in Path(text).parts:
        return None
    path = Path(text)
    if not path.is_absolute():
        path = base / path
    try:
        resolved = path.resolve()
    except OSError:
        return None
    if not resolved.is_dir():
        return None
    if resolved.as_posix() in _BANNED or resolved == Path.home().resolve():
        return None
    return resolved


def _rooted(library: FileLibrary, kind: str, spoken: str, here: Callable[[], str] | None = None) -> FileIntent:
    if not library.roots:
        return FileIntent("message", message="No approved project is configured.")
    if spoken:
        root = library.named(spoken)
        if root is None:
            if _label(spoken):
                return FileIntent(kind, root=spoken)
            return FileIntent("message", message="I do not have an approved project by that name.")
        return FileIntent(kind, root=root.name)
    if len(library.roots) == 1:
        return FileIntent(kind, root=library.roots[0].name)
    shown = here() if here is not None else ""
    if shown and library.named(shown) is not None:
        return FileIntent(kind, root=shown)
    names = ", ".join(root.name for root in library.roots)
    return FileIntent("message", message=f"Name the project. Approved roots are {names}.")


def _split_root(library: FileLibrary, phrase: str) -> tuple[str, str]:
    match = _IN_ROOT.match(phrase)
    if match and library.named(match.group("root")) is not None:
        return match.group("body").strip(), match.group("root").strip()
    return phrase, ""


def _label(name: str) -> bool:
    if not name or len(name) > 40:
        return False
    return not any(mark in name for mark in ("\n", ";", "|", "&", "$", "`"))


def _key(name: str) -> str:
    return "".join(char for char in name.lower() if char.isalnum())


def _looks_python(base: Path) -> bool:
    for name in ("pyproject.toml", "requirements.txt", "setup.py"):
        if _inside_file(base, name) is not None:
            return True
    return _inside_dir(base, "src") is not None


def _entry(base: Path) -> str:
    src = _inside_dir(base, "src")
    if src is not None:
        try:
            children = sorted(src.iterdir(), key=lambda item: item.name)
        except OSError:
            children = []
        for child in children:
            if not child.is_dir() or child.is_symlink() or child.name.startswith(".") or child.name in SKIP_DIRS:
                continue
            relative = f"src/{child.name}/__main__.py"
            if _inside_file(base, relative) is not None:
                return relative
    for name in ("main.py", "__main__.py"):
        if _inside_file(base, name) is not None:
            return name
    return "no entry point I can see"


def _dependencies(base: Path) -> tuple[list[str], str]:
    path = _inside_file(base, "requirements.txt")
    if path is None:
        if _inside_file(base, "pyproject.toml") is not None:
            return [], "pyproject.toml"
        return [], ""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return [], ""
    names: list[str] = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        name = re.split(r"[<>=~!;\[]", line, maxsplit=1)[0].strip()
        if name and name not in names:
            names.append(name)
    return names, "requirements.txt"


# What a project declares, read from its own manifests: its test command and its frameworks. Said by "explain
# this project"; voice_os.devtools runs the command (and only this one: never a command from a model, a page or a
# README).
# Each test command as a person types it (never the project's own interpreter path), and the files that can declare it.
_SAID = {"pytest": "python -m pytest", "npm": "npm test", "cargo": "cargo test", "go": "go test"}
_DECLARED_IN = {"pytest": ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini", "setup.py"), "npm": ("package.json",),
                "cargo": ("Cargo.toml",), "go": ("go.mod",)}
# Framework markers: a dependency a manifest declares (Python names lower case with "_" and "." read as "-"), said as
# named. Only names from these tables are ever said, so nothing a manifest holds is read aloud as it is written.
PYTHON_FRAMEWORKS = {"django": "Django", "flask": "Flask", "fastapi": "FastAPI", "pytest": "pytest",
                     "streamlit": "Streamlit", "torch": "PyTorch", "tensorflow": "TensorFlow", "pygobject": "GTK"}
JS_FRAMEWORKS = {"react": "React", "next": "Next.js", "vue": "Vue", "@angular/core": "Angular", "svelte": "Svelte",
                 "express": "Express", "electron": "Electron", "jest": "Jest", "vitest": "Vitest", "mocha": "Mocha",
                 "@playwright/test": "Playwright"}


@dataclass
class TestCommand:
    argv: list[str]
    kind: str

    def shown(self) -> str:
        return " ".join(self.argv)

    def said(self) -> str:
        """The command as a person types it: "python -m pytest", "npm test", "cargo test" or "go test"."""
        return _SAID.get(self.kind, self.kind)


def declared_in(root: Path, command: TestCommand) -> str:
    """The project file that declares ``command`` (inside the project, not a secret file); "" when none is."""
    return next((name for name in _DECLARED_IN.get(command.kind, ()) if _inside_file(root, name) is not None), "")


def _python_name(requirement: str) -> str:
    found = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
    return re.sub(r"[-_.]+", "-", found.group(1)).lower() if found else ""


def _pyproject_names(data: dict[str, Any]) -> set[str]:
    """Dependency names a pyproject.toml declares: PEP 621 (and its optional groups), PEP 735 groups and Poetry."""
    def table(parent: Any, key: str) -> dict[str, Any]:
        value = parent.get(key) if isinstance(parent, dict) else None
        return value if isinstance(value, dict) else {}

    project = table(data, "project")
    dependencies = project.get("dependencies")
    listed: list[Any] = list(dependencies) if isinstance(dependencies, list) else []
    for groups in (table(project, "optional-dependencies"), table(data, "dependency-groups")):
        for group in groups.values():
            listed.extend(group if isinstance(group, list) else [])
    names = {_python_name(item) for item in listed if isinstance(item, str)}
    poetry = table(table(data, "tool"), "poetry")
    tables = [table(poetry, "dependencies"), table(poetry, "dev-dependencies"),
              *(table(group, "dependencies") for group in table(poetry, "group").values())]
    names.update(_python_name(str(name)) for named in tables for name in named)
    if "ini_options" in table(table(data, "tool"), "pytest"):
        names.add("pytest")
    return names


def frameworks(root: Path) -> tuple[list[str], list[str]]:
    """The framework markers a Python or JavaScript project declares, as said, and the files they were read from
    (both in a fixed order).

    Read only, inside the project and never a secret file (safe_text): requirements.txt and
    pyproject.toml (dependencies, and pytest's [tool.pytest.ini_options]), package.json (dependencies,
    devDependencies, peerDependencies); manage.py marks Django, pytest.ini or conftest.py pytest. A manifest that
    does not parse adds nothing."""
    found: dict[str, set[str]] = {}
    requirements, source = _dependencies(root)
    if source == "requirements.txt":
        found["requirements.txt"] = {_python_name(name) for name in requirements}
    for name in ("pyproject.toml", "package.json"):
        text = safe_text(root, name)
        if text is None:
            continue
        try:
            data = tomllib.loads(text) if name == "pyproject.toml" else json.loads(text)
        except (ValueError, RecursionError):
            continue
        if not isinstance(data, dict):
            continue
        if name == "pyproject.toml":
            found[name] = _pyproject_names(data)
        else:
            found[name] = {str(key) for table in ("dependencies", "devDependencies", "peerDependencies")
                           if isinstance(data.get(table), dict) for key in data[table]}
    for marker, framework in (("manage.py", "django"), ("pytest.ini", "pytest"), ("conftest.py", "pytest")):
        if _inside_file(root, marker) is not None:
            found[marker] = {framework}
    said: list[str] = []
    sources: list[str] = []
    # Each table is read against its own language's files only.
    for table, places in ((PYTHON_FRAMEWORKS, ("requirements.txt", "pyproject.toml", "manage.py", "pytest.ini",
                                               "conftest.py")),
                          (JS_FRAMEWORKS, ("package.json",))):
        for key, label in table.items():
            files = [name for name in places if key in found.get(name, set())]
            if files and label not in said:
                said.append(label)
                sources.extend(name for name in files if name not in sources)
    return said, sources


def declared_tests(root: Path) -> TestCommand | None:
    """The project's own test command, when it declares one Voice OS knows; None otherwise."""
    if (root / "pyproject.toml").is_file() or (root / "pytest.ini").is_file() or (root / "setup.cfg").is_file() \
            or (root / "setup.py").is_file() or (root / "tox.ini").is_file():
        if (root / "tests").is_dir() or (root / "test").is_dir() or (root / "pytest.ini").is_file():
            python = "python3"
            for candidate in (root / ".venv" / "bin" / "python", root / "venv" / "bin" / "python"):
                if candidate.is_file():
                    if candidate.is_symlink() and not (candidate.parent.parent / "pyvenv.cfg").is_file():
                        python = sys.executable
                    else:
                        python = str(candidate)
                    break
            return TestCommand([python, "-m", "pytest", "-q"], "pytest")
    package = root / "package.json"
    if package.is_file():
        try:
            scripts = json.loads(package.read_text(encoding="utf-8")).get("scripts") or {}
        except (OSError, ValueError, AttributeError):
            scripts = {}
        test = str(scripts.get("test") or "") if isinstance(scripts, dict) else ""
        if test and "no test specified" not in test:
            return TestCommand(["npm", "test", "--silent"], "npm")
    if (root / "Cargo.toml").is_file():
        return TestCommand(["cargo", "test", "--quiet"], "cargo")
    if (root / "go.mod").is_file():
        return TestCommand(["go", "test", "./..."], "go")
    return None


def _format_deps(names: list[str]) -> str:
    if not names:
        return "none listed"
    if len(names) <= 6:
        return ", ".join(names)
    return ", ".join(names[:6]) + f", and {len(names) - 6} more"


def _heading(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return ""


def _scan(root: Path, tokens: list[str]) -> list[str]:
    hits: list[str] = []
    root_real = root.resolve()
    seen = 0
    for dirpath, dirnames, filenames in os.walk(root_real, followlinks=False):
        dirnames[:] = sorted(
            name for name in dirnames if name not in SKIP_DIRS and not name.startswith(".")
        )
        for filename in sorted(filenames):
            if filename.startswith("."):
                continue
            seen += 1
            if seen > _SCAN_LIMIT:
                return hits
            path = Path(dirpath) / filename
            resolved = confined_file(root_real, path)
            if resolved is None or is_secret(resolved):
                continue
            relative = resolved.relative_to(root_real).as_posix()
            if _matches(resolved, relative, tokens):
                hits.append(relative)
    return sorted(hits, key=lambda relative: _rank(root_real / relative, relative, tokens))


def _rank(path: Path, relative: str, tokens: list[str]) -> tuple[int, str]:
    """Where a spoken search lists a file: its definition, then source, tests, the rest.

    Only the first five are spoken, so a plain alphabetical list put docs and
    scripts ahead of the file that defines the word.
    """
    text = (safe_text_from_file(path) or "").lower() if path.stat().st_size <= 256 * 1024 else ""
    if any(f"class {token}" in text or f"def {token}" in text for token in tokens):
        return 0, relative
    if relative.startswith("src/"):
        return 1, relative
    if relative.startswith("tests/"):
        return 2, relative
    return 3, relative


def _matches(path: Path, relative: str, tokens: list[str]) -> bool:
    hay = relative.lower()
    if all(token in hay for token in tokens):
        return True
    try:
        size = path.stat().st_size
    except OSError:
        return False
    if size > 256 * 1024:
        return False
    text = safe_text_from_file(path)
    if text is None:
        return False
    if not all(token in hay + "\n" + text.lower() for token in tokens):
        return False
    # Lines that may hold a secret are left out, so a search never confirms which file holds a given token. (Only
    # for a file that matches as it is: withholding every file searched is too slow for a whole tree.)
    hay = hay + "\n" + _withhold(text, "")[0].lower()
    return all(token in hay for token in tokens)


def _locate(root: Path, relative: str) -> Path | str | None:
    direct = resolve_inside(root, relative)
    if direct is not None and direct.exists():
        return direct
    target = relative.lower()
    found: list[Path] = []
    root_real = root.resolve()
    seen = 0
    for dirpath, dirnames, filenames in os.walk(root_real, followlinks=False):
        dirnames[:] = sorted(
            name for name in dirnames if name not in SKIP_DIRS and not name.startswith(".")
        )
        for filename in sorted(filenames):
            if filename.startswith("."):
                continue
            seen += 1
            if seen > _SCAN_LIMIT:
                break
            path = Path(dirpath) / filename
            resolved = confined_file(root_real, path)
            if resolved is None:
                continue
            if resolved.relative_to(root_real).as_posix().lower() == target:
                found.append(resolved)
                if len(found) > 1:
                    return "ambiguous"
    if len(found) == 1:
        return found[0]
    return None


def resolve_inside(root: Path, relative: str) -> Path | None:
    if not relative or len(relative) > 200 or "\x00" in relative:
        return None
    raw = Path(relative)
    if raw.is_absolute() or ".." in raw.parts:
        return None
    try:
        root_real = root.resolve()
        candidate = (root_real / raw).resolve()
    except OSError:
        return None
    if not candidate.is_relative_to(root_real):
        return None
    return candidate


def _blocked(relative: str) -> bool:
    raw = Path(relative)
    if raw.is_absolute() or ".." in raw.parts:
        return True
    return any(part in SKIP_DIRS or part.startswith(".") for part in raw.parts)


def _inside_file(base: Path, relative: str) -> Path | None:
    path = resolve_inside(base, relative)
    if path is None or not path.is_file() or is_secret(path):
        return None
    return path


def _inside_dir(base: Path, relative: str) -> Path | None:
    path = resolve_inside(base, relative)
    if path is None or not path.is_dir():
        return None
    return path


def confined_file(root_real: Path, path: Path) -> Path | None:
    try:
        if not path.is_file():
            return None
        resolved = path.resolve()
    except OSError:
        return None
    if not resolved.is_relative_to(root_real) or not resolved.is_file():
        return None
    return resolved


def safe_text(base: Path, relative: str) -> str | None:
    path = _inside_file(base, relative)
    if path is None:
        return None
    return safe_text_from_file(path)


def safe_text_from_file(path: Path) -> str | None:
    """The start of a text file, _TEXT_LIMIT bytes at most; None for one that cannot be read or is not text. Only
    that much is read, however large the file is."""
    try:
        with path.open("rb") as handle:
            data = handle.read(_TEXT_LIMIT)
    except OSError:
        return None
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeError:
        return None


def _excerpt(relative: str, text: str) -> str:
    if relative.endswith(".py"):
        doc = _docstring(text)
        if doc:
            return doc
    if relative.endswith(".md"):
        return _markdown_excerpt(text)
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _markdown_excerpt(text: str) -> str:
    heading = ""
    paragraph = ""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            if paragraph:
                break
            continue
        if stripped.startswith("#") and not heading:
            heading = stripped.lstrip("#").strip()
            continue
        if stripped.startswith("#"):
            break
        paragraph = stripped
        break
    if heading and paragraph:
        return f"{heading}. {paragraph}"
    return heading or paragraph


def _docstring(text: str) -> str:
    stripped = text.lstrip()
    if stripped.startswith('"""'):
        quote = '"""'
    elif stripped.startswith("'''"):
        quote = "'''"
    else:
        return ""
    rest = stripped[3:]
    end = rest.find(quote)
    body = rest if end < 0 else rest[:end]
    body = body.strip()
    if not body:
        return ""
    return body.splitlines()[0].strip()
