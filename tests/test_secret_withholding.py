"""Secrets stay out of what leaves this computer and out of what is read aloud.

s0-cloud-secret-filter-misses-quoted-and-pem: voice_os.files._withhold (every project file, page and screen text a
model is shown) and voice_os.llm.scrub (every cloud prompt) use one pattern, which knows a labelled value however it
is quoted, a whole private key block, a password inside an address and the usual token prefixes; files.is_secret
knows the key, token and password-store names that voice_os.fileplan protects.

Every secret here is made up, and the token-shaped ones are put together from parts so no whole token sits in the
source (as in tests/test_injection.py).
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from types import SimpleNamespace

import httpx2

from tests.test_assistant import _message, _transport_client
from tests.test_autonomy import GROQ, _opener
from voice_os import fileplan
from voice_os.assistant import Assistant, run_explain_with_claude
from voice_os.cancel import CancelToken
from voice_os.codehelp import run_explain_file
from voice_os.files import ApprovedRoot, FileLibrary, _withhold, is_secret, read_report, search_report
from voice_os.llm import CloudModel, scrub
from tests.grants import with_grant

GITHUB = "ghp_" + "a1B2c3D4e5F6" * 3
# Each line, and what of it must not get through.
LINES = {
    "quoted JSON api key": ('"api_key": "abc123",', ("abc123",)),
    "quoted JSON password": ('"password": "hunter2"', ("hunter2",)),
    "quoted JSON client secret": ('  "client_secret": "zzzzqqqq",', ("zzzzqqqq",)),
    "quoted dict token": ("{'token': 'tok_abcdefgh'}", ("tok_abcdefgh",)),
    "quoted value with spaces": ('password = "correct horse battery"', ("horse battery",)),
    "AWS secret key variable": ("AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI", ("wJalrXUtnFEMI",)),
    "passwd": ("passwd = hunter2", ("hunter2",)),
    "private key value": ('private_key = "MIIEvQIBADAN"', ("MIIEvQIBADAN",)),
    "secret key value": ("secret_key: 'django-insecure-abcdef'", ("django-insecure-abcdef",)),
    "password in an address": ("DATABASE = postgres://user:pa55@db.example/x", ("pa55",)),
    "Slack bot token": ("xoxb-" + "1234-abcdefgh", ("abcdefgh",)),
    "Slack app token": ("app: " + "xapp-" + "1-A0123456789-abcdef", ("A0123456789-abcdef",)),
    "Google API key": ("key AIza" + "SyA0invented" + "inventedinvented00", ("inventedinvented00",)),
    "Google OAuth token": ("ya29." + "a0AfH6SMinventedinvented", ("a0AfH6SMinventedinvented",)),
    "GitHub token": (f"remote uses {GITHUB}", (GITHUB,)),
    "GitHub app token": ("ghs_" + "Z9y8X7w6V5u4" * 3, ("Z9y8X7w6V5u4",)),
    "GitLab token": ("glpat-" + "abcdefghij0123456789", ("abcdefghij0123456789",)),
    "Stripe live key": ("sk_live_" + "51Habcdefghijklmnop", ("51Habcdefghijklmnop",)),
    "Stripe restricted key": ("rk_live_" + "51Habcdefghijklmnop", ("51Habcdefghijklmnop",)),
    "Hugging Face token": ("hf_" + "abcdefghijklmnopqrstuvwxyzABCDEFGH", ("abcdefghijklmnopqrstuvwxyzABCDEFGH",)),
    "npm token": ("npm_" + "abcdefghijklmnopqrstuvwxyz0123456789", ("abcdefghijklmnopqrstuvwxyz0123456789",)),
    "AWS temporary key id": ("ASIA" + "IOSFODNN7EXAMPLE", ("IOSFODNN7EXAMPLE",)),
    "JSON web token": ("eyJ" + "hbGciOiJIUzI1NiJ9" + ".eyJ" + "zdWIiOiIxMjM0NTY3ODkwIn0" + ".dozjgNryP4J3jVmNHl0w5N",
                       ("zdWIiOiIxMjM0NTY3ODkwIn0",)),
}
PRIVATE_KEY = (
    "-----BEGIN OPENSSH PRIVATE KEY-----",
    "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQ",
    "QyNTUxOQAAACBzZWNyZXQtbm90LXJlYWwtc2VjcmV0",
    "-----END OPENSSH PRIVATE KEY-----",
)
# Ordinary lines that pass both filters as they are.
PLAIN = (
    "def add(a, b):",
    "    tokens = line.split()",
    "max_tokens: int = 2000",
    '"key": "ctrl+s",',
    '"name": "demo",',
    "Run the installer once.",
    "models/vosk-model-small-en-us-0.15",
    "https://github.com/ahmad/voice-os.git",
    "Forgot your password? Reset it from the sign-in page.",
)


class SharedPatternTests(unittest.TestCase):
    """files._withhold and llm.scrub catch the same shapes: whatever reaches a model through either is clean."""

    def test_each_shape_is_withheld_counted_and_scrubbed(self):
        for name, (line, leaks) in LINES.items():
            with self.subTest(shape=name):
                text = f"first plain line\n{line}\nlast plain line"
                shown, withheld = _withhold(text)
                self.assertEqual(withheld, 1, shown)
                self.assertEqual(shown.splitlines()[0], "first plain line")
                self.assertEqual(shown.splitlines()[-1], "last plain line")
                for leak in leaks:
                    self.assertNotIn(leak, scrub(shown))
                    # A path that skips _withhold is covered by the cloud model's own scrub.
                    self.assertNotIn(leak, scrub(text))
                self.assertIn("last plain line", scrub(text))

    def test_every_line_of_a_private_key_block_is_withheld(self):
        text = "\n".join(("config = 1", *PRIVATE_KEY, "end = 2"))
        shown, withheld = _withhold(text)
        self.assertEqual(withheld, len(PRIVATE_KEY))
        for line in PRIVATE_KEY:
            self.assertNotIn(line, scrub(shown))
            self.assertNotIn(line, scrub(text))
        self.assertEqual(shown.splitlines()[0], "config = 1")
        self.assertEqual(shown.splitlines()[-1], "end = 2")
        # Cut before its end line (the first lines of a file), the block is withheld to the end.
        shown, withheld = _withhold("\n".join(("config = 1", *PRIVATE_KEY[:3])))
        self.assertEqual((withheld, shown.splitlines()[0]), (3, "config = 1"))
        pgp = "-----BEGIN PGP PRIVATE KEY BLOCK-----\nlQOYBF0invented\n-----END PGP PRIVATE KEY BLOCK-----"
        self.assertEqual(_withhold(pgp)[1], 3)
        self.assertNotIn("lQOYBF0invented", scrub(pgp))

    def test_ordinary_lines_pass_both_filters_unchanged(self):
        text = "\n".join(PLAIN)
        self.assertEqual(_withhold(text), (text, 0))
        self.assertEqual(scrub(text), text)


class ExplainFileTests(unittest.TestCase):
    """'explain the file config.json' (tier 0) with cloud_files yes: what the provider receives."""

    @with_grant("cloud_send")
    def test_a_quoted_credential_in_a_project_file_never_reaches_the_provider(self):
        root = Path(tempfile.mkdtemp())
        (root / "config.json").write_text(
            json.dumps({"name": "demo", "api_key": "abc123", "password": "hunter2", "retries": 3}, indent=2) + "\n",
            encoding="utf-8",
        )
        seen: list = []
        reply = {"model": "llama", "choices": [{"message": {"content": "It holds the demo settings."},
                                                 "finish_reason": "stop"}]}
        model = CloudModel(GROQ, environ={"GROQ_API_KEY": "gsk_test"}, opener=_opener(reply, seen=seen))
        ctx = SimpleNamespace(files=FileLibrary((ApprovedRoot("demo", root),)), notes={}, cancel=CancelToken(),
                              desktop=None, local_model=model)
        said = run_explain_file({"project": "demo", "file": "config.json"}, ctx)
        self.assertEqual(said, "About config.json. It holds the demo settings.")
        sent = json.loads(seen[0].data.decode("utf-8"))["messages"][-1]["content"]
        for leak in ("abc123", "hunter2"):
            self.assertNotIn(leak, sent)
        # The model is told, truly, that lines were replaced, and the rest of the file is there.
        self.assertIn("2 lines that may hold secrets were replaced", sent)
        self.assertIn('"retries": 3', sent)


SECRET_NAMES = (
    "id_rsa", "id_ed25519", "id_ecdsa", "id_ed25519_sk", "token.json", "token.txt", "github_token", "kubeconfig",
    "service-account.json", "vault.kdbx", "notes.gpg", "work.ovpn", "server.ppk", "server.pem", "passwd",
    "my-passwords.txt",
)
SECRET_PATHS = ("secrets/db.txt", "credentials/app.json", "keys/notes.txt", "src/wallet/seed.txt")
PLAIN_NAMES = ("README.md", "app.py", "config.json", "tokenizer.py", "test_step_tokens.py", "keyboard.py",
               "id.txt", "docs/keys.md", "id_rsa.pub")


class SecretNameTests(unittest.TestCase):
    """One name predicate: files.is_secret refuses what voice_os.fileplan protects, and the names below."""

    def test_key_token_and_password_store_files_are_secret(self):
        for name in (*SECRET_NAMES, *SECRET_PATHS, ".env", ".env.local", ".ssh/config"):
            with self.subTest(name=name):
                self.assertTrue(is_secret(Path(name)))
        for name in PLAIN_NAMES:
            with self.subTest(name=name):
                self.assertFalse(is_secret(Path(name)))

    def test_file_plans_and_file_reads_agree(self):
        home = Path(tempfile.mkdtemp())
        checks = fileplan._Checks(home, ())
        for name in (*SECRET_NAMES, *SECRET_PATHS, *PLAIN_NAMES):
            relative = PurePosixPath("Documents", name)
            with self.subTest(name=name):
                protected = fileplan.protection(checks, relative) == fileplan.SECRET
                self.assertEqual(protected, is_secret(Path(*relative.parts)))


class ReadAndSearchTests(unittest.TestCase):
    """s2-read-document-speaks-credential-files: 'read the file …' and 'find …' (tier 0) in an approved project."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "token.txt").write_text(GITHUB + "\n", encoding="utf-8")
        (self.root / "id_ed25519").write_text("\n".join(PRIVATE_KEY) + "\n", encoding="utf-8")
        (self.root / "notes.txt").write_text(f"deploy with {GITHUB}\nthen restart\n", encoding="utf-8")
        (self.root / "settings.json").write_text('{"password": "hunter2"}\n', encoding="utf-8")
        (self.root / "README.md").write_text("# Demo\n\nA demo project.\n", encoding="utf-8")
        self.library = FileLibrary((ApprovedRoot("demo", self.root),))

    def test_credential_files_and_secret_lines_are_not_read_aloud(self):
        for name in ("token.txt", "id_ed25519", "notes.txt", "settings.json"):
            with self.subTest(name=name):
                said, _evidence = read_report(self.library, "demo", name)
                for leak in (GITHUB, PRIVATE_KEY[0], PRIVATE_KEY[1], "hunter2"):
                    self.assertNotIn(leak, said)
        self.assertEqual(read_report(self.library, "demo", "token.txt")[0], "I will not read token.txt.")
        self.assertEqual(read_report(self.library, "demo", "notes.txt")[0],
                         "notes.txt, 2 lines. It contains a secret-looking line, which I will not read.")
        self.assertEqual(read_report(self.library, "demo", "README.md")[0], "README.md, 3 lines. It says: Demo. A demo project.")

    def test_a_search_does_not_confirm_which_file_holds_a_token(self):
        said, evidence = search_report(self.library, "demo", GITHUB)
        self.assertEqual(evidence, "0 files")
        self.assertNotIn("notes.txt", said)
        self.assertNotIn("token.txt", said)
        self.assertEqual(search_report(self.library, "demo", "restart")[1], "1 files: notes.txt")
        # The note put in place of a withheld line is not searched either.
        self.assertEqual(search_report(self.library, "demo", "withheld")[1], "0 files")


# A secret whose value is on the lines after its name: (layout, the value that must not get through, how many lines
# are withheld). The line after each block is "last plain line", which stays.
NEXT_LINE = {
    "parenthesised (Black)": ('SECRET_KEY = (\n    "django-insecure-parenKEYvalue0123456789"\n)', "parenKEYvalue", 3),
    "parenthesised lower case": ('secret_key = (\n    "lowerPARENvalue012"\n)', "lowerPARENvalue", 3),
    "backslash continuation": ('password = \\\n    "contPASSvalue"', "contPASSvalue", 2),
    "YAML literal block": ("password: |\n  blockPASSvalue\n  second part", "blockPASSvalue", 3),
    "YAML folded block": ("token: >-\n  foldTOKENvalue", "foldTOKENvalue", 2),
    "JSON value on the next line": ('  "password":\n      "nextLINEpw",', "nextLINEpw", 2),
    "dict value on the next line": ('  "config": {"token":\n     "pkgNEXTline"}', "pkgNEXTline", 2),
    "keyword argument": ('connect(host="db",\n        password=\n            "kwargPASSvalue")', "kwargPASSvalue", 2),
    "triple-quoted": ('PRIVATE_KEY = """\nMIIEvQtripleQUOTED\n"""', "tripleQUOTED", 3),
}
# Code whose next lines are not a secret's value.
NOT_A_VALUE = (
    "if token:\n    send(token)\nlast plain line",
    "def check(password):\n    return len(password) > 8\nlast plain line",
    "tokens = (\n    line.split()\n)\nlast plain line",
)


class NextLineValueTests(unittest.TestCase):
    """A name with no value of its own: the lines that hold its value are withheld with it, and counted."""

    def test_the_value_lines_are_withheld_and_counted(self):
        for name, (block, leak, lines) in NEXT_LINE.items():
            with self.subTest(layout=name):
                text = f"first plain line\n{block}\nlast plain line"
                shown, withheld = _withhold(text)
                self.assertNotIn(leak, shown)
                self.assertEqual(withheld, lines, shown)
                self.assertEqual(shown.splitlines()[-1], "last plain line")
                # A path that skips _withhold is covered by scrub on its own.
                self.assertNotIn(leak, scrub(text))
                self.assertIn("last plain line", scrub(text))

    def test_code_after_a_name_is_kept(self):
        for text in NOT_A_VALUE:
            with self.subTest(text=text.splitlines()[0]):
                shown, _withheld = _withhold(text)
                self.assertEqual(shown.splitlines()[1:], text.splitlines()[1:])
                self.assertEqual(scrub(text), text)

    @with_grant("cloud_send")
    def test_explain_file_on_the_cloud_chain_sends_no_next_line_value(self):
        root = Path(tempfile.mkdtemp())
        (root / "settings.py").write_text(
            "\n".join(block for block, _leak, _lines in NEXT_LINE.values()) + "\nDEBUG = True\n", encoding="utf-8")
        seen: list = []
        reply = {"model": "llama", "choices": [{"message": {"content": "Settings."}, "finish_reason": "stop"}]}
        model = CloudModel(GROQ, environ={"GROQ_API_KEY": "gsk_test"}, opener=_opener(reply, seen=seen))
        ctx = SimpleNamespace(files=FileLibrary((ApprovedRoot("demo", root),)), notes={}, cancel=CancelToken(),
                              desktop=None, local_model=model)
        self.assertEqual(run_explain_file({"project": "demo", "file": "settings.py"}, ctx), "About settings.py. Settings.")
        sent = json.loads(seen[0].data.decode("utf-8"))["messages"][-1]["content"]
        for _block, leak, _lines in NEXT_LINE.values():
            self.assertNotIn(leak, sent)
        total = sum(lines for _block, _leak, lines in NEXT_LINE.values())
        self.assertIn(f"{total} lines that may hold secrets were replaced", sent)
        self.assertIn("DEBUG = True", sent)


class ClaudePathTests(unittest.TestCase):
    """'explain this project with Claude' (assistant.Assistant.ask, after approve): what the API receives."""

    def _sent(self, ask) -> dict:
        seen: dict = {}

        def handler(request):
            seen["body"] = json.loads(request.content)
            return httpx2.Response(200, json=_message())

        ask(Assistant({"ANTHROPIC_API_KEY": "test-key"}, _transport_client(handler)))
        return seen["body"]

    @with_grant("cloud_send")
    def test_the_prompt_and_system_text_are_scrubbed(self):
        body = self._sent(lambda claude: claude.ask(f"Explain: password: hunter2 and {GITHUB}",
                                                    system=f"Be brief. token = sysTOKENvalue {GITHUB}"))
        sent = body["messages"][0]["content"] + json.dumps(body["system"])
        for leak in ("hunter2", GITHUB, "sysTOKENvalue"):
            self.assertNotIn(leak, sent)
        self.assertIn("Explain:", body["messages"][0]["content"])

    @with_grant("cloud_send")
    def test_a_project_bundle_sends_no_secret_value(self):
        root = Path(tempfile.mkdtemp())
        (root / "README.md").write_text("# Demo\n\nexport GITHUB_TOKEN=envTOKENval\n", encoding="utf-8")
        (root / "settings.py").write_text(
            'DB = {\n    "password":\n        "nextLINEpw",\n}\nAPI_KEY = (\n    "parenKEYvalue"\n)\n', encoding="utf-8")
        (root / "package.json").write_text('{\n  "name": "x",\n  "config": {"token":\n     "pkgNEXTline"}\n}\n',
                                           encoding="utf-8")
        leaks = ("envTOKENval", "nextLINEpw", "parenKEYvalue", "pkgNEXTline")

        def explain(claude):
            ctx = SimpleNamespace(files=FileLibrary((ApprovedRoot("demo", root),)), notes={}, cancel=CancelToken(),
                                  desktop=None, assistant=claude)
            run_explain_with_claude({"project": "demo"}, ctx)

        sent = self._sent(explain)["messages"][0]["content"]
        for leak in leaks:
            self.assertNotIn(leak, sent)


# Labels the first pass missed, and lines that only look like a secret.
MORE_SECRETS = {
    "docker auth": ('{"auths": {"r.example": {"auth": "dXNlcjpwYXNzd29yZA=="}}}', "dXNlcjpwYXNzd29yZA"),
    "service account key id": ('  "private_key_id": "abcdef0123456789abcdef",', "abcdef0123456789abcdef"),
    "numeric password": ("PASSWORD=123456", "123456"),
    "quoted password": ('"password": "hunter2",', "hunter2"),
}
NOT_SECRETS = (
    "FIX_CONTEXT_TOKENS = 6144",
    "TESTGEN_CONTEXT_TOKENS = 6144",
    'UI_KEY = "ui"',
    '    "password": "Password",',
    "CODE_KEYBINDINGS = Path(tempfile.mkdtemp())",
    'KEY_LABELS = frozenset({"enter", "return", "escape"})',
)


class LabelTests(unittest.TestCase):
    def test_more_labels_are_withheld(self):
        for name, (line, leak) in MORE_SECRETS.items():
            with self.subTest(label=name):
                self.assertEqual(_withhold(line)[1], 1)
                self.assertNotIn(leak, scrub(line))

    def test_a_count_or_a_name_for_its_own_label_is_not_a_secret(self):
        for line in NOT_SECRETS:
            with self.subTest(line=line):
                self.assertEqual(_withhold(line), (line, 0))
                self.assertEqual(scrub(line), line)


# Source and documents with such words in their names, and credential files that keep their protection.
SOURCE_NAMES = ("id_generator.py", "id_utils.ts", "token.py", "src/token.rs", "refresh_token.py", "jwt-token.ts",
                "service_account.py", "passwd.c", "keys/__init__.py", "app/credentials/views.py", "docs/token.md")
CREDENTIAL_NAMES = ("id_ed25519", "token.json", "token.txt", "service-account.json", ".pgpass", "keys/server.pem",
                    "keys/notes.txt", "credentials/app.json", "github_token")


class SourceNameTests(unittest.TestCase):
    def test_source_files_named_for_tokens_or_keys_are_read(self):
        for name in SOURCE_NAMES:
            with self.subTest(name=name):
                self.assertFalse(is_secret(Path(name)))
        for name in CREDENTIAL_NAMES:
            with self.subTest(name=name):
                self.assertTrue(is_secret(Path(name)))

    def test_a_source_file_named_for_a_token_is_explained(self):
        root = Path(tempfile.mkdtemp())
        (root / "token.py").write_text('"""Token counting for prompts."""\n\ndef count(text):\n    return len(text)\n',
                                       encoding="utf-8")
        said, _evidence = read_report(FileLibrary((ApprovedRoot("demo", root),)), "demo", "token.py")
        self.assertEqual(said, "token.py, 4 lines. It says: Token counting for prompts.")

    def test_file_plans_still_protect_every_name_reads_refuse(self):
        home = Path(tempfile.mkdtemp())
        checks = fileplan._Checks(home, ())
        for name in (*CREDENTIAL_NAMES, *SECRET_NAMES, *SECRET_PATHS):
            with self.subTest(name=name):
                self.assertIn(fileplan.protection(checks, PurePosixPath("Documents", name)), (fileplan.SECRET, fileplan.HIDDEN))


# Plural names: (text, the value that must not get through).
PLURALS = {
    "quoted api_keys": ('"api_keys": "pluLEAK1",', "pluLEAK1"),
    "YAML passwords": ("passwords: pluLEAK2", "pluLEAK2"),
    "secrets map on one line": ('"secrets": {"db": "pluLEAK3"}', "pluLEAK3"),
    "tokens list on one line": ('tokens = ["pluLEAK4"]', "pluLEAK4"),
    "JSON array under passwords": ('{"passwords": [\n  "arrLEAK1",\n  "arrLEAK2"\n]}', "arrLEAK"),
    "JSON array under api_keys": ('{"api_keys": [\n  "arrLEAK4"\n]}', "arrLEAK4"),
    "YAML list under tokens": ("tokens:\n  - listLEAK1\n  - listLEAK2", "listLEAK"),
    "YAML list at the name's indent": ("tokens:\n- listLEAK5", "listLEAK5"),
    "YAML map under secrets": ("secrets:\n  db: mapLEAK2", "mapLEAK2"),
    "upper-case map": ('SECRETS = {\n  "db": "mapLEAK1",\n}', "mapLEAK1"),
}
# Plural names in ordinary code.
PLURAL_CODE = (
    "max_tokens: 2000",
    "    tokens = line.split()",
    "    input_tokens: int",
    "secrets: dict[str, str] = {}",
    "tokens = [\n    word for word in text.split()\n]",
)
# The rest of the value-continuation gaps (text, leak).
MORE_NEXT_LINE = {
    "JSON value after a blank line": ('{\n  "password":\n\n    "blankLEAK1"\n}', "blankLEAK1"),
    "YAML value after a blank line": ("db:\n  password:\n\n    blankLEAK2\n", "blankLEAK2"),
    "triple quote opening on the name's line": ('PASSWORD = """tripLEAK1\ntripLEAK2\n"""', "tripLEAK2"),
    "comment inside a continuation": ('password = \\\n    # note\n    "cmtLEAK2"', "cmtLEAK2"),
}
# What scrub_text alone (command output, page text, a raw prompt) must also catch.
SCRUB_ONLY = {
    "CRLF parenthesised": ('SECRET_KEY = (\r\n    "crlfLEAK1"\r\n)\r\n', "crlfLEAK1"),
    "CRLF JSON next line": ('{\r\n  "password":\r\n    "crlfLEAK2"\r\n}\r\n', "crlfLEAK2"),
    "CRLF YAML block": ("password: |\r\n  crlfLEAK3\r\n", "crlfLEAK3"),
    "PEM body in a variable": ('PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----\nMIIEenvLEAK\n-----END RSA PRIVATE KEY-----"',
                               "MIIEenvLEAK"),
    "password equal to a word of its name": ('DB_PASSWORD = "db"', '"db"'),
    "admin password": ('ADMIN_PASSWORD = "admin"', '"admin"'),
    "long number under a tokens name": ("GH_TOKENS = 61449876543210", "61449876543210"),
}


def _claude_sent(text: str) -> str:
    seen: dict = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx2.Response(200, json=_message())

    Assistant({"ANTHROPIC_API_KEY": "test-key"}, _transport_client(handler)).ask("Explain:\n" + text)
    return seen["body"]["messages"][0]["content"]


def _explain_sent(text: str) -> str:
    root = Path(tempfile.mkdtemp())
    (root / "settings.txt").write_bytes(text.encode("utf-8"))
    seen: list = []
    reply = {"model": "llama", "choices": [{"message": {"content": "Settings."}, "finish_reason": "stop"}]}
    model = CloudModel(GROQ, environ={"GROQ_API_KEY": "gsk_test"}, opener=_opener(reply, seen=seen))
    ctx = SimpleNamespace(files=FileLibrary((ApprovedRoot("demo", root),)), notes={}, cancel=CancelToken(),
                          desktop=None, local_model=model)
    run_explain_file({"project": "demo", "file": "settings.txt"}, ctx)
    return json.loads(seen[0].data.decode("utf-8"))["messages"][-1]["content"]


class PluralAndGapTests(unittest.TestCase):
    """Second review: plural names, and the last value-continuation gaps, on every route to a cloud model."""

    @with_grant("cloud_send")
    def test_plural_names_never_reach_a_cloud_model(self):
        for name, (text, leak) in PLURALS.items():
            with self.subTest(shape=name):
                self.assertNotIn(leak, _withhold(text)[0])
                self.assertNotIn(leak, scrub(text))
                self.assertNotIn(leak, _explain_sent(text))
                self.assertNotIn(leak, _claude_sent(text))

    def test_plural_names_in_code_are_kept(self):
        for text in PLURAL_CODE:
            with self.subTest(text=text.splitlines()[0]):
                self.assertEqual(_withhold(text), (text, 0))
                self.assertEqual(scrub(text), text)

    @with_grant("cloud_send")
    def test_values_after_blank_lines_comments_and_open_triple_quotes_are_withheld(self):
        for name, (text, leak) in MORE_NEXT_LINE.items():
            with self.subTest(shape=name):
                self.assertNotIn(leak, _withhold(text)[0])
                self.assertNotIn(leak, scrub(text))
                self.assertNotIn(leak, _explain_sent(text))
                self.assertNotIn(leak, _claude_sent(text))
        shown, withheld = _withhold('{\n  "password":\n\n    "blankLEAK1"\n}')
        self.assertEqual((withheld, shown.splitlines()[-1]), (3, "}"))

    @with_grant("cloud_send")
    def test_scrub_alone_agrees_with_withhold(self):
        for name, (text, leak) in SCRUB_ONLY.items():
            with self.subTest(shape=name):
                self.assertNotIn(leak, scrub(text))
                self.assertNotIn(leak, _withhold(text)[0])
                self.assertNotIn(leak, _claude_sent(text))

    def test_more_credential_names(self):
        for name in ("prod.env", "config/staging.env", "secrets/token.py", "keys/id_ed25519"):
            with self.subTest(name=name):
                self.assertTrue(is_secret(Path(name)))
        for name in ("secrets/settings.py", "app/credentials/views.py", "token.py", "environment.py"):
            with self.subTest(name=name):
                self.assertFalse(is_secret(Path(name)))


class PageSummaryTests(unittest.TestCase):
    """p8-benchmark finding (2026-11-11): "summarize this page" gave the page's text to the summary model unwithheld,
    so a token shown on a page reached a local model's prompt (a cloud model's request is scrubbed by llm.scrub)."""

    def test_a_token_on_the_page_reaches_neither_the_model_nor_the_key_sentences(self):
        from tests.test_autonomy import Scripted
        from tests.test_browse import _browser, sentence

        page = sentence("Setup notes for the robot", 200, (2, 1, 1)) + sentence(f"token {GITHUB} keep it safe", 240,
                                                                                (3, 1, 1))
        model = Scripted("The page explains how to set up the robot.")
        _desk, _screen, actor = _browser(["Setup"], {"Setup": page}, agent_model=model)
        self.assertEqual(actor.accept("summarize this page"), "Setup. The page explains how to set up the robot.")
        self.assertIn("Setup notes for the robot", model.prompts[0])
        self.assertNotIn(GITHUB, model.prompts[0])
        # Without a model the page's key sentences are said: the token is not among them.
        _desk, _screen, plain = _browser(["Setup"], {"Setup": page})
        self.assertNotIn(GITHUB, plain.accept("summarize this page"))


if __name__ == "__main__":
    unittest.main()
