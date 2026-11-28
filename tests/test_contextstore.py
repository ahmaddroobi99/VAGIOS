"""The task context on disk (voice_os.contextstore): what is kept, what never is, how long, and a damaged file.

Every test works in its own temporary folder with its own clock; nothing touches the repository's state/. Forgotten
and refused values are looked for in the raw bytes of the file, not only through SQLite.
"""

from __future__ import annotations

import json
import os
import sqlite3
import stat
import statistics
import tempfile
import time
import contextlib
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Iterator
from unittest import mock

from tests.test_fileagent import _home
from tests.test_m1 import Desk
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.contextstore import (
    FORGET_CHANGED, OPENED_FILE, OPENED_PAGE, RETENTION_SECONDS, ContextStore, bind_forget_all, clean_link, clean_path,
    clean_text, opened_page, planner_notes, preview_forget_all,
)
from voice_os.fileagent import run_forget_context, verify_forget_context
from voice_os.options import place
from voice_os.ptt import Actor
from voice_os.remember import (
    bind_forget, bind_open_again, preview_forget_last, run_correct_wrong, run_forget_last, run_open_again,
    run_recall_context,
)
from voice_os.report import AgentSettings, add_to_report
from tests.grants import with_grant

WIKI = "https://en.wikipedia.org/wiki/Kalman_filter"


def _bound(bind: Callable[[dict[str, str], Any], str], ctx: Any) -> dict[str, str]:
    """What the runtime binds before a forget's question (I-8): the fingerprint of the items it previewed. A forget
    run without it forgets nothing (tests/test_confirm_forgets.py)."""
    arguments: dict[str, str] = {}
    assert bind(arguments, ctx) == ""
    return arguments


def _forget_context(ctx: Any) -> str:
    return run_forget_context(_bound(bind_forget_all, ctx), ctx)


def _forget_last(ctx: Any) -> str:
    return run_forget_last(_bound(bind_forget, ctx), ctx)


def _correct_wrong(ctx: Any) -> str:
    return run_correct_wrong(_bound(bind_forget, ctx), ctx)


class Clock:
    def __init__(self, now: float = 1_800_000_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.base = Path(tempfile.mkdtemp())
        self.state = self.base / "state"
        self.path = self.state / "context.sqlite3"
        self.clock = Clock()

    def store(self, task: str = "") -> ContextStore:
        # No approved roots: a schema 1 file migrated here never reads this machine's config/approved-roots.txt.
        return ContextStore(self.path, clock=self.clock, task=lambda: task, roots=lambda: ())

    def raw(self) -> bytes:
        """The file's bytes, with any journal beside it: nothing forgotten may be in either."""
        data = self.path.read_bytes()
        for suffix in ("-journal", "-wal"):
            side = self.path.with_name(self.path.name + suffix)
            if side.exists():
                data += side.read_bytes()
        return data


class SanitizerTests(unittest.TestCase):
    def test_text_with_a_secret_shape_is_refused_and_plain_text_kept(self):
        for secret in ("password: hunter2", "my token is abc123", "api_key=sk-abcdefghijklmnopqrstuv",
                       "export GITHUB_TOKEN=ghp_abcdefghijklmnopqrstuvwxyz123456", "Cookie: sessionid=abc",
                       "Authorization: Bearer abcdefghijklmnopqrstuv", "AWS_SECRET_ACCESS_KEY = wJalrXUtnFEMI",
                       "-----BEGIN OPENSSH PRIVATE KEY-----", "see https://ahmad:pw@example.org/x",
                       "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.sig", "AKIAABCDEFGHIJKLMNOP"):
            with self.subTest(secret=secret):
                self.assertEqual(clean_text(secret), "")
        self.assertEqual(clean_text("Kalman filter - Wikipedia"), "Kalman filter - Wikipedia")
        # Longer than allowed is refused, never cut.
        self.assertEqual(clean_text("x" * 301), "")
        self.assertEqual(clean_text("bell\x07"), "")

    def test_an_address_keeps_no_credentials_or_private_query_values(self):
        self.assertEqual(clean_link("https://ahmad:pw@example.org/a?token=SECRET123&q=x"), "https://example.org/a?q=x")
        self.assertEqual(clean_link("javascript:alert(1)"), "")
        self.assertEqual(clean_link("https://example.org/a?q=password:hunter2"), "")
        self.assertEqual(clean_link(WIKI), WIKI)
        # S3 2026-11-11 memory/sanitizer-blocklist-gaps: an address that is a credential is not kept at all.
        for secret in ("https://hooks.slack.com/services/T0000AAAA/B0000BBBB/XXXXxxxxXXXXxxxxXXXXxxxx",
                       "https://example.org/reset-password/0123456789abcdef0123456789abcdef"):
            with self.subTest(secret=secret):
                self.assertEqual(clean_link(secret), "")

    def test_the_named_key_shapes_of_the_shared_secret_predicate_are_refused(self):
        """memory/sanitizer-blocklist-gaps' text part: closed before this batch by the shared predicate
        (voice_os.files.SECRET_SHAPE through llm.scrub); kept here so it stays closed."""
        for secret in ("Your secret key: sk_live_51HxAbCdEfGhIjKlMnOpQr", "Secret key: AbCdEfGh12345678IjKl",
                       "Token glpat-AbCdEfGh1234567890xy", "Use hf_AbCdEfGhIjKlMnOpQrStUvWxYz0123",
                       "npm_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789 is the publish token",
                       "the secret key = rk_live_abcdefghijklmnop1234", "ya29.a0AfH6SMBabcdefghijklmnop"):
            with self.subTest(secret=secret):
                self.assertEqual(clean_text(secret), "")
        for plain in ("How to reset your password - Google Help", "API key management best practices",
                      "Session tokens explained"):
            with self.subTest(plain=plain):
                self.assertEqual(clean_text(plain), plain)

    def test_paths_through_hidden_or_secret_looking_parts_are_refused(self):
        for path in ("/home/a/.ssh/id_rsa", "/home/a/secrets/plan.txt", "/home/a/Documents/passwords.txt",
                     "/home/a/project/.env", "relative/notes.txt", "/home/a/../etc/passwd", "/home/a/server.pem"):
            with self.subTest(path=path):
                self.assertEqual(clean_path(path), "")
        self.assertEqual(clean_path("/home/a/Documents/notes.txt"), "/home/a/Documents/notes.txt")


class StoreTests(Base):
    def test_the_file_and_its_folder_are_private_and_versioned(self):
        self.store()
        self.assertEqual((_mode(self.state), _mode(self.path)), (0o700, 0o600))
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)

    def test_schema_one_rows_migrate_to_scope_keys(self):
        self.state.mkdir(mode=0o700)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE items (item TEXT PRIMARY KEY, task TEXT NOT NULL, value TEXT NOT NULL, "
                       "created REAL NOT NULL, updated REAL NOT NULL, expires REAL NOT NULL)")
            db.execute("INSERT INTO items VALUES ('page', '', '{\"opened_page\": {\"title\": \"Legacy page\", "
                       "\"url\": \"https://example.org/legacy\"}}', "
                       "1, ?, ?)", (self.clock.now, self.clock.now + 60))
            db.execute("PRAGMA user_version = 1")
        store = self.store()
        self.assertEqual(store.restore({}), 1)
        self.assertEqual(store.entries["page"].scope, "session:legacy")
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT scope, item FROM items").fetchone(), ("session:legacy", "page"))

    def test_schema_one_rows_take_the_project_their_path_is_in_and_keep_it_after_a_restart(self):
        # The approved roots are given, as the clock is: the migration never reads config/approved-roots.txt.
        from voice_os.files import ApprovedRoot

        sim = self.base / "Projects" / "Sim"
        sim.mkdir(parents=True)
        asked: list[str] = []

        def roots() -> tuple[ApprovedRoot, ...]:
            asked.append("roots")
            return (ApprovedRoot("sim", sim),)

        self.state.mkdir(mode=0o700)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE items (item TEXT PRIMARY KEY, task TEXT NOT NULL, value TEXT NOT NULL, "
                       "created REAL NOT NULL, updated REAL NOT NULL, expires REAL NOT NULL)")
            rows = [("file", json.dumps({OPENED_FILE: str(sim / "main.py")})),
                    ("place", json.dumps({"place": {"folder": "/home/a/Documents"}})),
                    ("page", json.dumps({OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}}))]
            for item, value in rows:
                db.execute("INSERT INTO items VALUES (?, 'plan-1', ?, 1, ?, ?)",
                           (item, value, self.clock.now, self.clock.now + 60))
            db.execute("PRAGMA user_version = 1")
        store = ContextStore(self.path, clock=self.clock, roots=roots)
        self.assertEqual(asked, ["roots"])
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
            self.assertEqual(sorted(db.execute("SELECT scope, item, task FROM items").fetchall()),
                             [("session:legacy", "page", "plan-1"), ("session:legacy", "place", "plan-1"),
                              ("sim", "file", "plan-1")])
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall(), [("items",)])
        notes: dict[str, object] = {}
        self.assertEqual(store.restore(notes), 2)
        self.assertEqual(set(notes), {OPENED_PAGE, "place"})
        # A restart reads the file as it is: nothing is migrated again, and each row keeps its scope.
        again = ContextStore(self.path, clock=self.clock, roots=roots)
        self.assertEqual(asked, ["roots"])
        self.assertEqual([entry.item for entry in again.ordered(scope="sim")], ["file"])
        self.assertEqual(again.stored(scope="sim"), {"file": ("plan-1", {OPENED_FILE: str(sim / "main.py")})})
        self.assertEqual(sorted(again.stored(scope="session:legacy")), ["page", "place"])

    def test_a_new_file_never_reads_the_approved_roots(self):
        def roots() -> tuple[()]:
            raise AssertionError("the approved roots were read")

        store = ContextStore(self.path, clock=self.clock, roots=roots)
        store.sync({OPENED_FILE: "/home/a/Documents/notes.txt"})
        self.assertEqual(ContextStore(self.path, clock=self.clock, roots=roots).restore({}), 1)

    def test_an_item_written_through_comes_back_after_a_restart_in_its_shape(self):
        notes: dict[str, object] = {
            "place": {"folder": "/home/a/Projects/Sim", "file": "/home/a/Projects/Sim/main.py"},
            "last_search": ("web", "kalman filter"), "results": ["Kalman Filter Tutorial", "Kalman filter - Wikipedia"],
            OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI},
            OPENED_FILE: "/home/a/Documents/notes.txt",
            "summary": "It explains the filter.", "summary_url": WIKI,
            "reports": [("Kalman filter - Wikipedia", "It explains the filter.", WIKI)],
            "made": ("file", "/home/a/Documents/summary.txt", "the text"), "made_folder": "/home/a/aios-test",
            # Never kept: a window id, and the undo of a file move.
            "web_pick": (42, "Kalman filter - Wikipedia", 0), "moved": ("/a", "/b", 1, 2),
        }
        store = self.store()
        self.assertEqual(store.sync(notes), 6)
        # Nothing changed: nothing is written again.
        self.assertEqual(store.sync(notes), 0)
        restored: dict[str, object] = {}
        again = self.store()
        self.assertEqual(again.restore(restored), 6)
        # The search is information only after a restart: kept and said, never back in the session, where it would
        # choose a pick (RestoredSearchTests).
        expected = {key: value for key, value in notes.items() if key not in {"web_pick", "moved", "last_search"}}
        # The text written into a made file is in that file, not here.
        expected["made"] = ("file", "/home/a/Documents/summary.txt", "")
        self.assertEqual(restored, expected)
        self.assertEqual(again.entries["search"].said(),
                         "your web search for kalman filter, with 2 results read, the first Kalman Filter Tutorial")
        self.assertEqual(again.sync(restored), 0)
        self.assertIn(b"kalman filter", self.raw())
        self.assertNotIn(b"the text", self.raw())

    def test_action_and_verification_provenance_survive_a_restart(self):
        notes: dict[str, object] = {OPENED_FILE: "/home/a/Documents/notes.txt"}
        self.store().sync(notes, capability="open_file", action_id="action-1", audit_task_id="task-1",
                          verified=True)

        entry = self.store().entries["file"]
        self.assertEqual((entry.capability, entry.action_id, entry.audit_task_id, entry.verified),
                         ("open_file", "action-1", "task-1", True))

    def test_a_key_the_session_drops_is_deleted_from_the_file(self):
        notes: dict[str, object] = {"summary": "It explains the filter.", "summary_url": WIKI}
        store = self.store()
        store.sync(notes)
        notes.pop("summary")
        notes.pop("summary_url")
        store.sync(notes)
        self.assertEqual(self.store().entries, {})
        self.assertNotIn(b"It explains the filter", self.raw())

    def test_secrets_never_reach_the_file_and_stay_in_the_session_only(self):
        notes: dict[str, object] = {
            OPENED_PAGE: {"title": "Account settings", "url": "https://ahmad:pw@example.org/a?token=SECRET123&q=x"},
            "summary": "Your password is hunter2 and the key is fine.",
            "results": ["How to reset", "password: correcthorsebattery"],
            "place": {"folder": "/home/a/.ssh", "file": "/home/a/.ssh/id_rsa"},
            OPENED_FILE: "/home/a/Documents/passwords.txt",
            "made_folder": "/home/a/secrets",
        }
        store = self.store()
        store.sync(notes)
        data = self.raw()
        for secret in (b"SECRET123", b"pw@", b"hunter2", b"correcthorsebattery", b"id_rsa", b".ssh",
                       b"passwords.txt", b"secrets"):
            with self.subTest(secret=secret):
                self.assertNotIn(secret, data)
        # The page is kept without its user name, password and token.
        self.assertIn(b"https://example.org/a?q=x", data)
        # What was refused is still remembered in this session, and known as not kept.
        self.assertEqual(notes["summary"], "Your password is hunter2 and the key is fine.")
        self.assertEqual({name for name, entry in store.entries.items() if not entry.kept},
                         {"summaries", "search", "place", "file", "made"})
        self.assertEqual(store.entries["summaries"].said(), "the page summaries")

    def test_a_refused_new_value_deletes_the_older_kept_one(self):
        notes: dict[str, object] = {"summary": "It explains the filter."}
        store = self.store()
        store.sync(notes)
        notes["summary"] = "The secret: swordfish"
        store.sync(notes)
        data = self.raw()
        self.assertNotIn(b"It explains the filter", data)
        self.assertNotIn(b"swordfish", data)


class ForgetTests(Base):
    @with_grant("memory")
    def test_forgotten_items_are_gone_from_the_session_and_the_raw_file(self):
        notes: dict[str, object] = {OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI},
                                    "summary": "It explains the filter.", "summary_url": WIKI}
        store = self.store()
        store.sync(notes)
        self.assertIn(WIKI.encode(), self.raw())
        self.assertEqual(store.forget(["page"], notes), ["the page Kalman filter - Wikipedia, at en.wikipedia.org"])
        self.assertNotIn(OPENED_PAGE, notes)
        self.assertNotIn(b"Kalman filter - Wikipedia", self.raw())
        store.forget_all(notes)
        self.assertEqual(notes, {})
        self.assertNotIn(WIKI.encode(), self.raw())
        self.assertNotIn(b"It explains the filter", self.raw())
        self.assertFalse(self.path.with_name("context.sqlite3-journal").exists())

    @with_grant("memory")
    def test_a_forgotten_file_leaves_every_item_that_names_it_and_what_is_left_keeps_its_place(self):
        page = {"title": "Kalman filter - Wikipedia", "url": WIKI}
        notes: dict[str, object] = {"place": {"folder": "/home/a/Documents", "file": "/home/a/Documents/summary.txt"},
                                    "made": ("file", "/home/a/Documents/summary.txt", "the text")}
        store = self.store()
        store.sync(notes)
        self.clock.now += 5
        notes[OPENED_PAGE] = page
        store.sync(notes)
        self.clock.now += 5
        notes[OPENED_FILE] = "/home/a/Documents/summary.txt"
        store.sync(notes)
        self.clock.now += 5
        self.assertEqual(store.forget(["file"], notes),
                         ["the file summary.txt you opened, in Documents", "also summary.txt as the file in use",
                          "also summary.txt as the file you made"])
        self.assertEqual(notes, {"place": {"folder": "/home/a/Documents"}, OPENED_PAGE: page})
        self.assertNotIn(b"summary.txt", self.raw())
        # What is left of the folder in use is not remembered anew: the page is still the newest item.
        self.assertEqual([entry.item for entry in store.ordered()], ["page", "place"])
        restored: dict[str, object] = {}
        self.assertEqual(self.store().restore(restored), 2)
        self.assertEqual(restored, notes)

    @with_grant("memory")
    def test_a_hidden_file_is_named_by_its_role_only_in_the_preview_and_the_reply(self):
        # Review r1 C2: the sanitizer refuses a hidden file (clean_path; it may hold secrets), so it is never kept
        # and no reply says its name; the "also ..." part of a forget's preview and reply say only what it was.
        hidden = "/home/a/proj/.env"
        notes: dict[str, object] = {OPENED_FILE: hidden, "place": {"folder": "/home/a/proj", "file": hidden}}
        store = self.store()
        store.sync(notes)
        shown, ready = preview_forget_last({}, SimpleNamespace(notes=notes, memory=store))
        self.assertTrue(ready)
        self.assertEqual(shown, "I will forget the file I opened last; also the file in use.")
        notes["made"] = ("file", hidden, "the text")
        store.sync(notes)
        preview = store.would_forget(["file"], notes)
        said = store.forget(["file"], notes)
        self.assertEqual(said, preview)
        self.assertNotIn(".env", " ".join(said))
        self.assertEqual(said[1:], ["also the file in use", "also the file you made"])
        self.assertEqual(notes, {"place": {"folder": "/home/a/proj"}})
        self.assertNotIn(b".env", self.raw())

    @with_grant("memory")
    def test_forgetting_a_summary_takes_only_the_newest_one(self):
        first = ("Kalman Filter Tutorial", "Summary of the tutorial.", "https://example.org/tutorial")
        notes: dict[str, object] = {"reports": [first, ("Kalman filter - Wikipedia", "Summary of the article.", WIKI)],
                                    "summary": "Key sentences of a blog.", "summary_url": "https://blog.example.org/k"}
        store = self.store()
        store.sync(notes)
        # Key sentences, said without a model, are newer than the report and not in it: only they go.
        self.assertEqual(store.forget_summary(notes), ["a page summary of blog.example.org"])
        self.assertNotIn(b"Key sentences", self.raw())
        self.assertTrue(store.written("summaries", notes))
        # Then the report's last entry, and the rest stays.
        self.assertEqual(store.forget_summary(notes), ["the summary of Kalman filter - Wikipedia"])
        self.assertEqual(notes, {"reports": [first]})
        self.assertNotIn(b"Summary of the article", self.raw())
        self.assertTrue(store.written("summaries", notes))
        self.assertEqual(self.store().entries["summaries"].said(), "the summary of Kalman Filter Tutorial")
        self.assertEqual(store.forget_summary(notes), ["the summary of Kalman Filter Tutorial"])
        self.assertEqual((notes, store.entries, store.stored()), ({}, {}, {}))

    def test_items_carry_the_task_in_progress_and_this_task_is_the_newest_items_with_none(self):
        task = {"id": "plan-1"}
        store = ContextStore(self.path, clock=self.clock, task=lambda: task["id"])
        notes: dict[str, object] = {"made_folder": "/home/a/aios-test"}
        store.sync(notes)
        task["id"] = ""
        self.clock.now += 5
        notes[OPENED_FILE] = "/home/a/Documents/notes.txt"
        store.sync(notes)
        self.assertEqual((store.entries["made"].task, store.entries["file"].task), ("plan-1", ""))
        self.assertEqual(store.current_task(), "")
        self.assertEqual([entry.item for entry in store.ordered("plan-1")], ["made"])
        task["id"] = "plan-1"
        self.assertEqual(store.current_task(), "plan-1")


class ScopeTests(Base):
    """Project scopes (REQ-P8-005.5): an item remembered while one project is in use is never offered, or written,
    while another is. Found in review of 887215c: a switch wrote the old project's notes into the new scope."""

    ALPHA = {"place": {"folder": "/home/a/alpha"}, OPENED_FILE: "/home/a/alpha/plan.txt",
             OPENED_PAGE: {"title": "Alpha secret plan", "url": "https://alpha.example.org/plan"}}

    def rows(self) -> list[tuple[str, str, str]]:
        with sqlite3.connect(self.path) as db:
            return sorted(db.execute("SELECT scope, item, value FROM items").fetchall())

    def test_a_switch_from_one_project_to_another_copies_nothing_into_the_new_scope(self):
        store = self.store()
        notes: dict[str, object] = {"project": "alpha", **self.ALPHA}
        self.assertEqual(store.sync(notes), 3)
        # The step that brought project beta into use changed nothing else.
        notes["project"] = "beta"
        self.assertEqual(store.sync(notes), 0)
        self.assertEqual(notes, {"project": "beta"})
        self.assertEqual((store.ordered(), store.ordered(scope="beta"), store.stored(scope="beta")), ([], [], {}))
        self.assertEqual({scope for scope, _item, _value in self.rows()}, {"alpha"})
        # What beta's own steps leave is beta's alone.
        notes["place"] = {"folder": "/home/a/beta"}
        self.assertEqual(store.sync(notes), 1)
        beta = [(item, value) for scope, item, value in self.rows() if scope == "beta"]
        self.assertEqual(beta, [("place", json.dumps({"place": {"folder": "/home/a/beta"}}))])
        self.assertEqual(sorted(store.stored(scope="alpha")), ["file", "page", "place"])

    def test_an_item_the_switching_step_changed_is_the_new_projects(self):
        store = self.store()
        notes: dict[str, object] = {"project": "alpha", **self.ALPHA}
        store.sync(notes)
        # "open plan.txt in the beta project" opens a file of beta and brings beta into use in one step.
        notes["project"] = "beta"
        notes[OPENED_FILE] = "/home/a/beta/plan.txt"
        self.assertEqual(store.sync(notes), 1)
        self.assertEqual(notes, {"project": "beta", OPENED_FILE: "/home/a/beta/plan.txt"})
        self.assertEqual(store.stored(scope="beta"), {"file": ("", {OPENED_FILE: "/home/a/beta/plan.txt"})})
        self.assertEqual(store.stored(scope="alpha")["file"], ("", {OPENED_FILE: "/home/a/alpha/plan.txt"}))

    def test_back_in_a_project_its_items_return_and_the_other_ones_leave(self):
        store = self.store()
        notes: dict[str, object] = {"project": "alpha", **self.ALPHA}
        store.sync(notes)
        notes["project"] = "beta"
        store.sync(notes)
        notes["place"] = {"folder": "/home/a/beta"}
        store.sync(notes)
        notes["project"] = "alpha"
        store.enter(notes)
        self.assertEqual(notes, {"project": "alpha", **self.ALPHA})
        # Written in one step, they are said in the order they were written, the last first.
        self.assertEqual([entry.item for entry in store.ordered()], ["file", "page", "place"])
        self.assertEqual(store.sync(notes), 0)

    def test_a_migrated_projects_items_come_back_after_a_restart_once_it_is_in_use(self):
        from voice_os.files import ApprovedRoot

        sim = self.base / "Projects" / "Sim"
        sim.mkdir(parents=True)
        self.state.mkdir(mode=0o700)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE items (item TEXT PRIMARY KEY, task TEXT NOT NULL, value TEXT NOT NULL, "
                       "created REAL NOT NULL, updated REAL NOT NULL, expires REAL NOT NULL)")
            for item, value in (("file", {OPENED_FILE: str(sim / "main.py")}), ("page", {OPENED_PAGE: self.ALPHA[OPENED_PAGE]})):
                db.execute("INSERT INTO items VALUES (?, '', ?, 1, ?, ?)",
                           (item, json.dumps(value), self.clock.now, self.clock.now + 60))
            db.execute("PRAGMA user_version = 1")
        ContextStore(self.path, clock=self.clock, roots=lambda: (ApprovedRoot("sim", sim),))
        # The restart after the upgrade: the window restores before any project is in use.
        again = ContextStore(self.path, clock=self.clock, roots=lambda: ())
        notes: dict[str, object] = {}
        self.assertEqual(again.restore(notes), 1)
        self.assertEqual(notes, {OPENED_PAGE: self.ALPHA[OPENED_PAGE]})
        notes["project"] = "sim"
        again.enter(notes)
        self.assertEqual(notes, {"project": "sim", OPENED_FILE: str(sim / "main.py")})
        self.assertEqual([entry.item for entry in again.ordered()], ["file"])

    def test_an_expired_item_is_named_only_in_its_own_project(self):
        store = self.store()
        notes: dict[str, object] = {"project": "alpha", OPENED_PAGE: self.ALPHA[OPENED_PAGE]}
        store.sync(notes)
        self.clock.now += RETENTION_SECONDS + 1
        again = self.store()
        self.assertEqual(again.expired, {})
        later: dict[str, object] = {"project": "beta"}
        again.enter(later)
        self.assertEqual(again.expired, {})
        later["project"] = "alpha"
        again.enter(later)
        self.assertEqual(again.expired, {"page": "the page Alpha secret plan, at alpha.example.org"})


class ExpiryTests(Base):
    def test_items_older_than_the_retention_are_purged_on_load_and_named_as_expired(self):
        notes: dict[str, object] = {OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}}
        self.store().sync(notes)
        self.clock.now += RETENTION_SECONDS + 1
        store = self.store()
        self.assertEqual(store.entries, {})
        self.assertEqual(store.expired, {"page": "the page Kalman filter - Wikipedia, at en.wikipedia.org"})
        self.assertNotIn(b"Kalman filter", self.raw())

    def test_an_item_that_expires_while_running_leaves_the_session_too(self):
        notes: dict[str, object] = {OPENED_FILE: "/home/a/Documents/notes.txt"}
        store = self.store()
        store.sync(notes)
        self.clock.now += RETENTION_SECONDS
        self.assertEqual(store.expire(notes), ["file"])
        self.assertEqual(notes, {})
        self.assertNotIn(b"notes.txt", self.raw())


class LastUseTests(Base):
    """REQ-P8-005.8 (decisions D5): retention counts from the last use (a step that reads an item to act renews it),
    and expiry never removes an item the running task read."""

    DAY = 24 * 3600.0
    PLACE = {"place": {"folder": "/home/a/Documents/project"}}

    def running(self) -> tuple[ContextStore, list[str]]:
        """A store whose running task is what the list holds ("" for single commands)."""
        task = [""]
        return ContextStore(self.path, clock=self.clock, task=lambda: task[0], roots=lambda: ()), task

    def step(self, store: ContextStore, capability: str, notes: dict[str, object]) -> None:
        store.after(capability, True, "Done.", notes, store.before(notes))

    def test_a_step_that_reads_an_item_renews_its_retention(self):
        notes: dict[str, object] = json.loads(json.dumps(self.PLACE))
        store = self.store()
        store.sync(notes)
        self.clock.now += 6 * self.DAY
        self.step(store, "open_file_here", notes)
        self.assertEqual(store.entries["place"].expires, self.clock.now + RETENTION_SECONDS)
        self.clock.now += 6 * self.DAY
        self.assertEqual(store.expire(notes), [])
        # The renewal is in the file: a restart keeps it too.
        self.assertIn("place", self.store().entries)
        self.clock.now += 1 * self.DAY
        self.assertEqual(store.expire(notes), ["place"])
        self.assertNotIn(b"project", self.raw())

    def test_a_step_that_does_not_read_it_does_not_renew_it(self):
        notes: dict[str, object] = json.loads(json.dumps(self.PLACE))
        store = self.store()
        store.sync(notes)
        expires = store.entries["place"].expires
        self.clock.now += 6 * self.DAY
        for capability in ("recall_context", "open_app", "pick_result"):
            self.step(store, capability, notes)
        self.assertEqual(store.entries["place"].expires, expires)
        self.clock.now += 1 * self.DAY
        self.assertEqual(store.expire(notes), ["place"])

    def test_the_summaries_read_for_the_report_are_renewed_each(self):
        notes: dict[str, object] = {}
        store = self.store()
        add_to_report(notes, "Old page", "Old summary text.", "https://en.wikipedia.org/wiki/Old")
        store.sync(notes)
        self.clock.now += 5 * self.DAY
        add_to_report(notes, "Newer page", "Newer summary text.", "https://en.wikipedia.org/wiki/New")
        store.sync(notes)
        self.clock.now += 1 * self.DAY
        self.step(store, "read_report", notes)
        self.clock.now += 6 * self.DAY
        store.sync(notes)
        self.assertEqual([entry[0] for entry in notes["reports"]], ["Old page", "Newer page"])
        restored: dict[str, object] = {}
        self.store().restore(restored)
        self.assertEqual([entry[0] for entry in restored["reports"]], ["Old page", "Newer page"])
        self.clock.now += 1 * self.DAY
        store.sync(notes)
        self.assertNotIn("reports", notes)
        self.assertNotIn(b"summary text", self.raw())

    def test_expiry_never_removes_what_the_running_task_read(self):
        notes: dict[str, object] = json.loads(json.dumps(self.PLACE))
        store, task = self.running()
        store.sync(notes)
        task[0] = "plan-1"
        self.clock.now += 1 * self.DAY
        self.step(store, "main_file", notes)
        # Past even the renewed time, while the task that read it still runs.
        self.clock.now += RETENTION_SECONDS + 1
        self.assertEqual(store.expire(notes), [])
        self.step(store, "open_app", notes)
        self.assertEqual(notes["place"], self.PLACE["place"])
        self.assertIn("place", store.entries)
        task[0] = ""
        self.assertEqual(store.expire(notes), ["place"])
        self.assertNotIn("place", notes)
        self.assertNotIn(b"project", self.raw())

    def test_what_another_task_read_is_not_spared(self):
        notes: dict[str, object] = json.loads(json.dumps(self.PLACE))
        store, task = self.running()
        store.sync(notes)
        task[0] = "plan-1"
        self.step(store, "main_file", notes)
        task[0] = "plan-2"
        self.clock.now += RETENTION_SECONDS + 1
        self.assertEqual(store.expire(notes), ["place"])

    def test_the_summaries_the_running_task_read_stay_until_it_ends(self):
        notes: dict[str, object] = {}
        store, task = self.running()
        add_to_report(notes, "Old page", "Old summary text.", "https://en.wikipedia.org/wiki/Old")
        store.sync(notes)
        task[0] = "plan-1"
        self.step(store, "save_report", notes)
        self.clock.now += RETENTION_SECONDS + 1
        store.sync(notes)
        self.assertEqual([entry[0] for entry in notes["reports"]], ["Old page"])
        task[0] = ""
        store.sync(notes)
        self.assertNotIn("reports", notes)
        self.assertNotIn(b"Old summary", self.raw())

    def test_open_again_renews_only_what_it_opened(self):
        # The file is there and opens (the editor is the stand-in's: no window, no program): the file is renewed,
        # the page it did not open is not.
        kept = self.base / "Documents" / "kept.txt"
        kept.parent.mkdir(parents=True)
        kept.write_text("notes\n")
        notes: dict[str, object] = {OPENED_FILE: str(kept),
                                    OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}}
        store = self.store()
        store.sync(notes)
        self.clock.now += 6 * self.DAY
        with mock.patch("voice_os.remember._open_file", return_value="kept.txt is open again.") as opened:
            said = run_open_again({"what": "file"}, SimpleNamespace(notes=notes, memory=store))
        self.assertEqual(said, "kept.txt is open again.")
        self.assertEqual(opened.call_count, 1)
        self.assertEqual(store.entries["file"].expires, self.clock.now + RETENTION_SECONDS)
        self.clock.now += 1 * self.DAY
        self.assertEqual(store.expire(notes), ["page"])
        self.assertIn(OPENED_FILE, notes)

    def test_open_again_does_not_renew_a_file_that_is_gone(self):
        # Review r1 C5: a file that is gone was not opened, so it is not a use: it keeps its own time.
        gone = str(self.base / "Documents" / "gone.txt")
        notes: dict[str, object] = {OPENED_FILE: gone}
        store = self.store()
        store.sync(notes)
        expires = store.entries["file"].expires
        self.clock.now += 6 * self.DAY
        said = run_open_again({"what": "file"}, SimpleNamespace(notes=notes, memory=store))
        self.assertEqual(said, "gone.txt is gone, so I did not open it.")
        self.assertEqual(store.entries["file"].expires, expires)
        self.clock.now += 1 * self.DAY
        self.assertEqual(store.expire(notes), ["file"])
        self.assertNotIn(OPENED_FILE, notes)

    def test_a_read_after_the_item_expired_does_not_bring_it_back(self):
        # Review r1 C1: no step at all from day 0 to day 8 (the window left open); the item's time was up at day 7.
        # A step that reads it at day 8 does not renew it: its retention ran out before the use.
        notes: dict[str, object] = json.loads(json.dumps(self.PLACE))
        store = self.store()
        store.sync(notes)
        self.clock.now += 8 * self.DAY
        self.step(store, "open_file_here", notes)
        self.assertNotIn("place", store.entries)
        self.assertNotIn("place", notes)
        self.assertNotIn(b"project", self.raw())

    def test_summaries_past_their_time_are_not_renewed_by_a_read(self):
        # Review r1 C1, the page summaries: the report's item and its one summary are past their time at day 8.
        notes: dict[str, object] = {}
        store = self.store()
        add_to_report(notes, "Old page", "Old summary text.", "https://en.wikipedia.org/wiki/Old")
        store.sync(notes)
        self.clock.now += 8 * self.DAY
        self.step(store, "read_report", notes)
        self.assertNotIn("reports", notes)
        self.assertNotIn(b"Old summary", self.raw())

    def test_a_read_renews_only_the_summaries_whose_own_time_is_not_up(self):
        # Review r1 C1: the report item is renewed by a newer summary (day 6), but the old summary's own time was
        # up at day 7; a read at day 8 renews the newer one and lets the old one go.
        notes: dict[str, object] = {}
        store = self.store()
        add_to_report(notes, "Old page", "Old summary text.", "https://en.wikipedia.org/wiki/Old")
        store.sync(notes)
        self.clock.now += 6 * self.DAY
        add_to_report(notes, "Newer page", "Newer summary text.", "https://en.wikipedia.org/wiki/New")
        store.sync(notes)
        self.clock.now += 2 * self.DAY
        self.step(store, "read_report", notes)
        self.assertEqual([entry[0] for entry in notes["reports"]], ["Newer page"])
        self.assertNotIn(b"Old summary", self.raw())
        # The newer one counts from this read: kept 7 days from day 8, past its own day 13.
        self.clock.now += 6 * self.DAY
        store.sync(notes)
        self.assertEqual([entry[0] for entry in notes["reports"]], ["Newer page"])
        self.clock.now += 1 * self.DAY
        store.sync(notes)
        self.assertNotIn("reports", notes)

    def test_every_capability_in_the_table_is_registered(self):
        from voice_os.contextstore import ITEMS, READS
        from voice_os.registry import CAPABILITIES

        self.assertTrue(READS)
        for item, capabilities in READS.items():
            self.assertIn(item, {known.name for known in ITEMS})
            for capability in capabilities:
                with self.subTest(capability=capability):
                    self.assertIn(capability, CAPABILITIES)


class ReportRetentionTests(Base):
    """S3 2026-11-11 memory/report-summaries-outlive-retention: every page summary was kept 7 days after the newest
    one, because the report is one item whose time renewed with each change."""

    DAY = 24 * 3600.0

    def two_pages(self) -> tuple[ContextStore, dict[str, object]]:
        notes: dict[str, object] = {}
        store = self.store()
        add_to_report(notes, "Old page", "Old summary text.", "https://en.wikipedia.org/wiki/Old")
        store.sync(notes)
        self.clock.now += 6 * self.DAY
        add_to_report(notes, "Newer page", "Newer summary text.", "https://en.wikipedia.org/wiki/New")
        store.sync(notes)
        return store, notes

    def test_each_page_summary_expires_seven_days_after_its_own_time(self):
        store, notes = self.two_pages()
        self.clock.now += 1 * self.DAY - 1
        store.expire(notes)
        self.assertEqual([entry[0] for entry in notes["reports"]], ["Old page", "Newer page"])
        self.clock.now += 1
        store.sync(notes)
        self.assertEqual([entry[0] for entry in notes["reports"]], ["Newer page"])
        self.assertNotIn(b"Old summary", self.raw())
        self.assertEqual(store.entries["summaries"].said(), "the summary of Newer page")
        again = self.store()
        restored: dict[str, object] = {}
        again.restore(restored)
        self.assertEqual([entry[0] for entry in restored["reports"]], ["Newer page"])
        self.clock.now += 6 * self.DAY
        self.assertEqual(self.store().restore({}), 0)
        self.assertNotIn(b"Newer summary", self.raw())

    def test_an_old_summary_is_dropped_at_start_too(self):
        self.two_pages()
        self.clock.now += 1 * self.DAY
        restored: dict[str, object] = {}
        self.store().restore(restored)
        self.assertEqual([entry[0] for entry in restored["reports"]], ["Newer page"])
        self.assertNotIn(b"Old summary", self.raw())

    def test_what_do_you_remember_no_longer_names_an_expired_summary(self):
        store, notes = self.two_pages()
        self.clock.now += 1 * self.DAY
        said = run_recall_context({"scope": "all"}, SimpleNamespace(notes=notes, memory=store))
        self.assertIn("the summary of Newer page", said)
        self.assertNotIn("Old page", said)

    def test_a_row_written_before_summaries_had_times_takes_the_rows_first_time(self):
        store, notes = self.two_pages()
        with sqlite3.connect(self.path) as db:
            value = json.loads(db.execute("SELECT value FROM items WHERE item = 'summaries'").fetchone()[0])
            value.pop("report_times")
            db.execute("UPDATE items SET value = ?", (json.dumps(value),))
        self.clock.now += 1 * self.DAY
        # Both summaries take the row's first time, six days before the newer one was made: both are let go.
        self.assertEqual(self.store().restore({}), 0)
        self.assertNotIn(b"summary text", self.raw())

    def test_a_summary_summarized_again_takes_the_new_time(self):
        store, notes = self.two_pages()
        add_to_report(notes, "Old page", "Old summary, again.", "https://en.wikipedia.org/wiki/Old")
        store.sync(notes)
        self.clock.now += 1 * self.DAY
        store.expire(notes)
        self.assertEqual([entry[0] for entry in notes["reports"]], ["Newer page", "Old page"])


class TwoProjectReportTests(Base):
    """memory/memory-test-gaps (S3 2026-11-11): per-summary retention with two projects in one session."""

    DAY = 24 * 3600.0

    def test_a_projects_old_summary_expires_while_another_project_is_in_use_and_the_other_keeps_its_own(self):
        store = self.store()
        notes: dict[str, object] = {"project": "alpha"}
        add_to_report(notes, "Alpha old", "Alpha old summary.", "https://alpha.example.org/old")
        store.sync(notes)
        self.clock.now += 3 * self.DAY
        add_to_report(notes, "Alpha new", "Alpha new summary.", "https://alpha.example.org/new")
        store.sync(notes)
        notes["project"] = "beta"
        store.sync(notes)
        self.assertNotIn("reports", notes)
        add_to_report(notes, "Beta page", "Beta summary.", "https://beta.example.org/page")
        store.sync(notes)
        self.clock.now += 4 * self.DAY
        # Day 7: alpha's first summary is a week old; beta, in use, is not touched by it.
        store.sync(notes)
        self.assertEqual([entry[0] for entry in notes["reports"]], ["Beta page"])
        notes["project"] = "alpha"
        store.sync(notes)
        self.assertEqual([entry[0] for entry in notes["reports"]], ["Alpha new"])
        self.assertNotIn(b"Alpha old", self.raw())
        self.assertIn(b"Beta summary", self.raw())
        # After a restart each project has what it still keeps, and only its own.
        again = self.store()
        restored: dict[str, object] = {"project": "beta"}
        again.enter(restored)
        self.assertEqual([entry[0] for entry in restored["reports"]], ["Beta page"])


class DamageTests(Base):
    def test_a_garbage_file_is_set_aside_privately_and_an_empty_store_started(self):
        self.state.mkdir(mode=0o700)
        self.path.write_bytes(os.urandom(4096))
        os.chmod(self.path, 0o644)
        store = self.store()
        aside = [path for path in self.state.iterdir() if path.name.startswith("context.sqlite3.corrupt-")]
        self.assertEqual(len(aside), 1)
        self.assertRegex(aside[0].name, r"^context\.sqlite3\.corrupt-\d{8}T\d{6}Z$")
        self.assertEqual(_mode(aside[0]), 0o600)
        self.assertIn("set the file aside as " + aside[0].name, store.problem)
        self.assertEqual(store.entries, {})
        # The new store works.
        notes: dict[str, object] = {OPENED_FILE: "/home/a/Documents/notes.txt"}
        store.sync(notes)
        self.assertEqual(self.store().restore({}), 1)
        self.assertEqual(self.store().problem, "")

    def test_a_file_of_another_schema_is_set_aside_and_a_bad_row_dropped(self):
        self.state.mkdir(mode=0o700)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE other (x)")
        self.assertIn("set the file aside", self.store().problem)
        store = self.store()
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT INTO items VALUES ('session:legacy', 'page', '', 'not json', 1, ?, ?, '', '', '', 0)",
                       (self.clock.now, self.clock.now + 60))
            db.execute("INSERT INTO items VALUES ('session:legacy', 'nonsense', '', '{}', 1, ?, ?, '', '', '', 0)",
                       (self.clock.now, self.clock.now + 60))
        store = self.store()
        self.assertEqual((store.entries, store.problem), ({}, ""))
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM items").fetchone()[0], 0)

    def _damaged_rows(self, *rows: tuple[object, ...]) -> None:
        """A readable file with these rows (scope, item, value, created, updated, expires, verified) beside one good
        row, the file opened."""
        notes: dict[str, object] = {OPENED_FILE: "/home/a/Documents/notes.txt"}
        self.store().sync(notes)
        with sqlite3.connect(self.path) as db:
            for scope, item, value, created, updated, expires, verified in rows:
                db.execute("INSERT INTO items VALUES (?, ?, '', ?, ?, ?, ?, '', '', '', ?)",
                           (scope, item, value, created, updated, expires, verified))

    def test_damaged_rows_in_a_readable_file_are_dropped_and_the_rest_is_remembered(self):
        """S3 2026-11-11 memory/damaged-row-stops-window-start: a row whose value is JSON but not an object, or whose
        times or flag are text, once stopped the store from starting (AttributeError, ValueError)."""
        now = self.clock.now
        self._damaged_rows(("session:legacy", "page", "[1, 2]", 1.0, 1.0, 5.0, 0),
                           ("session:legacy", "made", "{}", 1.0, 1.0, "soon", 0),
                           ("session:legacy", "summaries", '{"summary": "x"}', "then", now, now + 60, 0),
                           ("session:legacy", "search", '{"results": ["A"]}', now, now, now + 60, "yes"),
                           ("p2", "place", '"just text"', now, now, now + 60, 0),
                           ("p3", "place", '{"place": [1]}', now, now, now - 1, 0))
        store = self.store()
        self.assertEqual(store.problem, "")
        self.assertEqual(sorted(store.entries), ["file"])
        notes: dict[str, object] = {}
        self.assertEqual(store.restore(notes), 1)
        self.assertEqual(notes, {OPENED_FILE: "/home/a/Documents/notes.txt"})
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT scope, item FROM items").fetchall(), [("session:legacy", "file")])

    def test_the_window_starts_over_a_damaged_row(self):
        self._damaged_rows(("session:legacy", "page", "[1, 2]", 1.0, 1.0, 5.0, 0),
                           ("session:legacy", "made", "{}", 1.0, 1.0, "soon", 0))
        actor = Actor(Desk(), CancelToken(), spawn=lambda _argv: None, audit=AuditLog(self.state / "audit.jsonl"),
                      tasks=self.state / "tasks.sqlite3", context=self.path, effects=memory_log())
        self.assertEqual(actor.runtime.notes.get(OPENED_FILE), "/home/a/Documents/notes.txt")
        self.assertIn("the file notes.txt you opened", actor.accept("what do you remember"))

    def test_a_file_deleted_while_running_is_made_again_private_and_written(self):
        """S3 2026-11-11 memory/deleted-file-recreated-644: SQLite made the file again with the umask's mode (644) and
        no table, so every later write failed."""
        old = os.umask(0o022)
        try:
            store = self.store()
            store.sync({OPENED_FILE: "/home/a/Documents/old.txt"})
            self.path.unlink()
            notes: dict[str, object] = {OPENED_FILE: "/home/a/Documents/notes.txt"}
            store.sync(notes)
        finally:
            os.umask(old)
        self.assertEqual((store.failed, _mode(self.path)), ("", 0o600))
        again = self.store()
        self.assertEqual(again.problem, "")
        restored: dict[str, object] = {}
        again.restore(restored)
        self.assertEqual(restored, {OPENED_FILE: "/home/a/Documents/notes.txt"})
        # What the file held before it was deleted is not written back.
        self.assertNotIn(b"old.txt", self.raw())

    def _garbage(self) -> None:
        self.state.mkdir(mode=0o700, exist_ok=True)
        self.path.write_bytes(os.urandom(4096))

    def copies(self) -> list[str]:
        return sorted(path.name for path in self.state.iterdir() if ".corrupt-" in path.name)

    def test_a_copy_set_aside_is_kept_as_long_as_what_it_held_and_then_deleted(self):
        """S3 2026-11-11 memory/corrupt-copies-kept-forever: a set-aside copy of the memory file stayed for ever."""
        self._garbage()
        self.store()
        self.assertEqual(len(self.copies()), 1)
        self.clock.now += RETENTION_SECONDS - 1
        self.store()
        self.assertEqual(len(self.copies()), 1)
        self.clock.now += 1
        self.store()
        self.assertEqual(self.copies(), [])

    @with_grant("memory")
    def test_forget_the_context_deletes_the_set_aside_copies_says_so_and_is_verified(self):
        self._garbage()
        store = self.store()
        (self.state / "context-forgets.json.corrupt-20261101T000000Z").write_text("{}", encoding="utf-8")
        self.assertEqual(len(self.copies()), 2)
        ctx = SimpleNamespace(notes={}, memory=store)
        said = _forget_context(ctx)
        self.assertIn("and the damaged copies of the memory file I had set aside", said)
        self.assertEqual(self.copies(), [])
        self.assertEqual(verify_forget_context({}, ctx, said)[0], True)
        # With none left, nothing about them is said.
        self.assertNotIn("set aside", _forget_context(SimpleNamespace(notes={}, memory=self.store())))

    def test_forget_the_context_names_the_set_aside_copies_in_its_question(self):
        # Review r1 S2: the copies hold remembered items and the approval deletes them, so the question says so, in
        # the reply's own words; with none on disk it is word for word as before.
        self._garbage()
        store = self.store()
        self.assertEqual(len(self.copies()), 1)
        ctx = SimpleNamespace(notes={}, memory=store)
        shown, ready = preview_forget_all({}, ctx)
        self.assertTrue(ready)
        self.assertEqual(shown, "I will forget everything I keep about the work in hand: 0 remembered items, and this "
                                "session's folder, file, options and likes, and the damaged copies of the memory file "
                                "I had set aside.")
        for name in self.copies():
            (self.state / name).unlink()
        self.assertEqual(preview_forget_all({}, ctx)[0],
                         "I will forget everything I keep about the work in hand: 0 remembered items, and this "
                         "session's folder, file, options and likes.")

    @with_grant("memory")
    def test_a_copy_set_aside_after_the_question_is_not_deleted_on_that_approve(self):
        # Review r1 S2: the approval covers the copies its question named, and no other.
        store = self.store()
        store.sync({OPENED_FILE: "/home/a/Documents/notes.txt"})
        ctx = SimpleNamespace(notes={}, memory=store)
        arguments = _bound(bind_forget_all, ctx)
        self.assertEqual(self.copies(), [])
        copy = self.state / "context.sqlite3.corrupt-20261101T000000Z"
        copy.write_bytes(b"held")
        self.assertEqual(run_forget_context(arguments, ctx), FORGET_CHANGED)
        self.assertTrue(copy.exists())
        self.assertEqual(len(store.everything()), 1)
        # A copy that changed while the question waited ends the approval too.
        arguments = _bound(bind_forget_all, ctx)
        copy.write_bytes(b"held, and more")
        self.assertEqual(run_forget_context(arguments, ctx), FORGET_CHANGED)
        self.assertTrue(copy.exists())
        # Bound again over the copy as it is, the approval deletes it with the rest.
        self.assertIn("and the damaged copies of the memory file I had set aside", _forget_context(ctx))
        self.assertFalse(copy.exists())
        self.assertEqual(store.everything(), [])

    @with_grant("memory")
    def test_a_copy_that_could_not_be_deleted_fails_the_check_of_forget_the_context(self):
        self._garbage()
        store = self.store()
        ctx = SimpleNamespace(notes={}, memory=store)
        with mock.patch("voice_os.paths.Path.unlink", side_effect=PermissionError("read-only")):
            said = _forget_context(ctx)
        self.assertEqual(len(self.copies()), 1)
        self.assertEqual(verify_forget_context({}, ctx, said), (False, said))
        # Review 2026-11-11: the reply does not say "Forgotten" while a copy is left, and names it.
        self.assertFalse(said.startswith("Forgotten"), said)
        self.assertIn(f"but I could not delete {self.copies()[0]}", said)
        self.assertNotIn("file_done", ctx.notes)

    @with_grant("memory")
    def test_the_reply_of_forget_the_context_with_an_undeletable_copy(self):
        """Review round 2: the whole reply, word for word: no "Forgotten" while a copy is left."""
        self._garbage()
        ctx = SimpleNamespace(notes={}, memory=self.store())
        with mock.patch("voice_os.paths.Path.unlink", side_effect=PermissionError("read-only")):
            said = _forget_context(ctx)
        self.assertEqual(said, "I forgot the folder, file, options and likes I was keeping for this task, and the "
                               "pages, summaries and files I remembered in the memory file, but I could not delete "
                               f"{self.copies()[0]}: delete it yourself to forget what it holds. The log of past "
                               "actions is kept.")
        self.assertNotIn("Forgotten", said)

    @with_grant("memory")
    def test_a_file_set_aside_while_a_forget_waited_is_deleted_and_said(self):
        """Review 2026-11-11 (Kalman probe): the copy of a damaged file still held the item the person had asked to
        forget, and the waiting forget was then dropped as done."""
        notes: dict[str, object] = {OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}}
        store = self.store()
        store.sync(notes)
        with _locked(self.path):
            store.forget(["page"], notes)
        self.assertTrue(store.forgets_kept)
        with open(self.path, "r+b") as handle:
            handle.write(b"garbage!" * 16)
        again = self.store()
        self.assertIn("I could not read what I remembered in context.sqlite3, and it still held something you asked "
                      "me to forget, so I deleted it and started with nothing remembered.", again.problem)
        self.assertEqual(self.copies(), [])
        for path in self.state.iterdir():
            self.assertNotIn(b"Kalman", path.read_bytes(), path.name)

    def test_an_error_that_is_not_damage_leaves_the_file_and_remembers_for_this_session_only(self):
        """Review 2026-11-11: an OSError (EMFILE, EACCES, ENOSPC) or an unforeseen error at start set a good file
        aside; now it is left as it is, as a locked one is."""
        self.store().sync({OPENED_FILE: "/home/a/Documents/notes.txt"})
        good = self.path.read_bytes()
        real = ContextStore._read
        calls: list[int] = []

        def once(store: ContextStore) -> object:
            calls.append(1)
            if len(calls) == 1:
                raise OSError(24, "Too many open files")
            return real(store)

        for patch in (mock.patch.object(ContextStore, "_read", once),
                      mock.patch.object(ContextStore, "_take", side_effect=RuntimeError("unexpected"))):
            calls.clear()
            with self.subTest(patch=patch), patch:
                store = self.store()
            self.assertIn("so what I remember now is kept for this session only", store.problem)
            self.assertTrue(store.run_only())
            self.assertEqual((self.copies(), self.path.read_bytes()), ([], good))
        with mock.patch("voice_os.contextstore.open_private", side_effect=PermissionError(13, "Permission denied")):
            store = self.store()
        self.assertIn("I could not open context.sqlite3 ([Errno 13] Permission denied)", store.problem)
        self.assertEqual((store.run_only(), self.copies()), (True, []))
        self.assertEqual(self.store().restore({}), 1)

    def test_a_row_shape_error_at_start_leaves_the_file_and_says_so(self):
        """Review round 2: only damage SQLite reports sets the file aside; a ValueError, TypeError, KeyError or
        AttributeError at start leaves the file as it is and remembers for this session only, said once."""
        self.store().sync({OPENED_FILE: "/home/a/Documents/notes.txt"})
        good = self.path.read_bytes()
        for error in (ValueError("x"), TypeError("x"), KeyError("x"), AttributeError("x")):
            with self.subTest(error=type(error).__name__):
                with mock.patch.object(ContextStore, "_take", side_effect=error):
                    store = self.store()
                self.assertIn("so what I remember now is kept for this session only", store.problem)
                self.assertTrue(store.run_only())
                self.assertEqual((self.copies(), self.path.read_bytes()), ([], good))
        self.assertEqual(self.store().restore({}), 1)

    @with_grant("memory")
    def test_a_copy_that_cannot_be_deleted_after_a_waiting_forget_is_named_and_the_store_still_starts(self):
        """Review round 2: an unlink that fails (PermissionError) on the copy that held a waiting forget never stops
        ContextStore() and the copy left is named."""
        notes: dict[str, object] = {OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}}
        store = self.store()
        store.sync(notes)
        with _locked(self.path):
            store.forget(["page"], notes)
        with open(self.path, "r+b") as handle:
            handle.write(b"garbage!" * 16)
        with mock.patch("voice_os.contextstore.Path.unlink", side_effect=PermissionError(13, "Permission denied")):
            again = self.store()
        left = [name for name in self.copies() if not name.endswith(("-journal", "-wal", "-shm"))]
        self.assertEqual(len(left), 1)
        self.assertIn(f"it still held something you asked me to forget, and I could not delete it: {left[0]} is left "
                      "([Errno 13] Permission denied). Delete it yourself to forget what it holds.", again.problem)
        self.assertEqual(again.entries, {})
        again.sync({OPENED_FILE: "/home/a/Documents/notes.txt"})
        self.assertEqual(again.failed, "")

    def test_a_damaged_file_that_cannot_be_moved_leaves_the_store_in_memory_and_says_why(self):
        self._garbage()
        with mock.patch("voice_os.contextstore.set_aside", side_effect=PermissionError(13, "Permission denied")):
            store = self.store()
        self.assertIn("I could not open context.sqlite3 ([Errno 13] Permission denied), so what I remember now is "
                      "kept for this session only.", store.problem)
        self.assertTrue(store.run_only())


class SaidTests(unittest.TestCase):
    def test_items_are_said_by_name_and_place_never_by_their_text(self):
        from voice_os.contextstore import BY_NAME

        home = Path.home()
        self.assertEqual(BY_NAME["made"].said({"made": ["folder", str(home / "aios-test")]}),
                         "the folder aios-test you made in your home folder")
        self.assertEqual(BY_NAME["file"].said({OPENED_FILE: str(home / "Documents" / "notes.txt")}),
                         "the file notes.txt you opened, in Documents")
        self.assertEqual(BY_NAME["summaries"].said({"summary": "It explains the filter.", "summary_url": WIKI}),
                         "a page summary of en.wikipedia.org")
        self.assertEqual(BY_NAME["search"].said({"last_search": ["youtube", "kalman filter"], "results": ["A", "B"]}),
                         "your YouTube search for kalman filter, with 2 results read, the first A")


class OpenedPageTests(unittest.TestCase):
    def test_only_a_verified_pick_of_a_result_is_a_page_with_its_confirmed_address(self):
        notes: dict[str, object] = {"pick": "Kalman filter - Wikipedia", "pick_address": WIKI, "pick_kind": "video"}
        page = opened_page("pick_result", True, f"Opened Kalman filter - Wikipedia, at {WIKI}.", notes, {})
        self.assertEqual(page, {"title": "Kalman filter - Wikipedia", "url": WIKI})
        self.assertIsNone(opened_page("pick_result", False, "Opened x.", notes, {}))
        self.assertIsNone(opened_page("pick_result", True, "A different page opened: Ads.", notes, {}))
        self.assertIsNone(opened_page("pick_result", True, "Opened x.", {**notes, "pick_kind": "repository"}, {}))
        # A list item pressed by open_option leaves the earlier pick as it was: no page.
        self.assertIsNone(opened_page("open_option", True, "Opened Dark Theme.", notes,
                                      {"pick": "Kalman filter - Wikipedia"}))

    def test_a_site_result_address_counts_only_with_the_fetched_result_it_came_from(self):
        class Found:
            title, url = "Robot kinematics course", "https://www.youtube.com/watch?v=abc"

        notes: dict[str, object] = {"pick": Found.title, "pick_url": Found.url, "fetched": (("youtube", "q"), (Found,))}
        self.assertEqual(opened_page("pick_result", True, "Playing Robot kinematics course.", notes, {}),
                         {"title": Found.title, "url": Found.url})
        stale = {"pick": "Another video", "pick_url": Found.url, "fetched": (("youtube", "q"), (Found,))}
        self.assertEqual(opened_page("pick_result", True, "Playing Another video.", stale, {}),
                         {"title": "Another video", "url": ""})


class ActorTests(unittest.TestCase):
    """The window's actor over a state folder: what it remembers comes back in a new actor, as after a restart."""

    def setUp(self) -> None:
        self.state = Path(tempfile.mkdtemp()) / "state"
        self.home = _home()
        self.spawned: list[tuple[str, ...]] = []

    def actor(self) -> Actor:
        desk = Desk()

        def spawn(argv: tuple[str, ...]) -> None:
            self.spawned.append(tuple(argv))
            desk.add("code", f"{Path(argv[-1]).name} - Visual Studio Code")

        actor = Actor(desk, CancelToken(), spawn=spawn, audit=AuditLog(self.state / "audit.jsonl"),
                      tasks=self.state / "tasks.sqlite3", context=self.state / "context.sqlite3", effects=memory_log())
        actor.runtime.home = self.home
        return actor

    def test_the_file_in_use_comes_back_after_a_restart(self):
        sim = self.home / "Desktop" / "Projects" / "Robotics-Sim"
        actor = self.actor()
        actor.accept("which folder has my robotics simulation project")
        self.assertTrue(actor.accept("find the main python file").startswith("The main python file of Robotics-Sim"))
        again = self.actor()
        self.assertEqual(place(again.runtime.notes), (sim, sim / "src" / "sim" / "cli.py"))
        self.assertEqual(again.accept("open it in vs code"), "cli.py is open.")
        self.assertEqual(self.spawned, [("code", "--reuse-window", str(sim / "src" / "sim" / "cli.py"))])
        self.assertEqual(again.runtime.notes[OPENED_FILE], str(sim / "src" / "sim" / "cli.py"))
        self.assertIn(b"cli.py", (self.state / "context.sqlite3").read_bytes())

    def test_forget_the_context_clears_the_file_too(self):
        actor = self.actor()
        actor.accept("which folder has my robotics simulation project")
        actor.accept("find the main python file")
        # It asks first (I-8): nothing leaves the file before "approve".
        self.assertIn("Say approve to Forget the task's context.", actor.accept("forget the context"))
        self.assertIn(b"Robotics-Sim", (self.state / "context.sqlite3").read_bytes())
        self.assertTrue(actor.accept("approve").startswith("Forgotten: "))
        self.assertNotIn(b"Robotics-Sim", (self.state / "context.sqlite3").read_bytes())
        again = self.actor()
        self.assertEqual(place(again.runtime.notes), (None, None))
        # With no file in use, "open it in vs code" is not about a file any more, and nothing opens.
        self.assertNotIn("cli.py", again.accept("open it in vs code"))
        self.assertEqual(self.spawned, [])

    def test_garbage_state_files_are_set_aside_said_once_and_the_actor_starts(self):
        self.state.mkdir(mode=0o700)
        for name in ("context.sqlite3", "tasks.sqlite3"):
            (self.state / name).write_bytes(os.urandom(2048))
        actor = self.actor()
        aside = sorted(path for path in self.state.iterdir() if ".corrupt-" in path.name)
        self.assertEqual([path.name.split(".corrupt-")[0] for path in aside], ["context.sqlite3", "tasks.sqlite3"])
        self.assertEqual([_mode(path) for path in aside], [0o600, 0o600])
        first = actor.accept("what was i doing")
        self.assertTrue(first.startswith("I could not read my task history in tasks.sqlite3, so I set the file aside "
                                         "as tasks.sqlite3.corrupt-"), first)
        self.assertIn("I could not read what I remembered in context.sqlite3, so I set the file aside as "
                      "context.sqlite3.corrupt-", first)
        self.assertTrue(first.endswith("I have no finished actions on record."), first)
        self.assertEqual(actor.accept("what was i doing"), "I have no finished actions on record.")
        # Remembering works again at once, and across the next restart.
        actor.accept("which folder has my robotics simulation project")
        self.assertIn("Robotics-Sim", str(place(self.actor().runtime.notes)[0]))


class RestoredSearchTests(unittest.TestCase):
    """A search remembered from an earlier run is information only (docs/phase7/memory.md): after a restart it never
    chooses what "play the second video" or "read the results" opens, whatever Firefox shows; the page in front is
    read instead."""

    TITLES = {"https://www.youtube.com/watch?v=BBBBBBBBBBB": "Robot kinematics course - YouTube",
              "https://www.youtube.com/watch?v=AAAAAAAAAAA": "Isaac Sim full guide - YouTube"}

    def setUp(self) -> None:
        from voice_os import pagecontrol

        old = pagecontrol.PICK_SECONDS
        pagecontrol.PICK_SECONDS = 0.3
        self.addCleanup(setattr, pagecontrol, "PICK_SECONDS", old)
        self.state = Path(tempfile.mkdtemp()) / "state"
        self.asked: list[str] = []
        self.opened: list[tuple[str, ...]] = []

    def actor(self, front: str) -> Actor:
        from tests.test_browse import BrowserDesk, BrowserScreen
        from tests.test_webresults import YT_PAGE

        desk = BrowserDesk([front])

        def spawn(argv: tuple[str, ...]) -> None:
            self.opened.append(tuple(argv))
            desk._show(self.TITLES.get(argv[-1], "Something else - YouTube"))

        def fetch(url: str) -> str:
            self.asked.append(url)
            return YT_PAGE

        actor = Actor(desk, CancelToken(), screen=BrowserScreen(desk, {}), spawn=spawn,
                      audit=AuditLog(self.state / "audit.jsonl"), tasks=self.state / "tasks.sqlite3",
                      context=self.state / "context.sqlite3", effects=memory_log())
        actor.runtime.fetch = fetch
        return actor

    def test_a_youtube_search_from_before_a_restart_never_chooses_the_video_or_the_list(self):
        first = self.actor("robot sim - YouTube")
        first.runtime.notes["last_search"] = ("youtube", "robot sim")
        # In the run that searched, the site's own results choose (and the search is written through).
        self.assertEqual(first.accept("list the results"), "I can see 2 videos. 1: Isaac Sim full guide. 2: Robot "
                                                           "kinematics course. Say open the first one, or another number.")
        self.assertEqual(self.asked, ["https://www.youtube.com/results?search_query=robot+sim"])
        # A restart; the person then searched YouTube by hand for something else.
        again = self.actor("cooking pasta - YouTube")
        said = again.accept("play the second video")
        self.assertNotIn("Robot kinematics", said)
        self.assertEqual(self.opened, [])
        listed = again.accept("list the results")
        self.assertNotIn("Robot kinematics", listed)
        # The old query was never asked of the site again.
        self.assertEqual(self.asked, ["https://www.youtube.com/results?search_query=robot+sim"])
        self.assertFalse(any(record.get("verified") and record.get("capability") == "pick_result"
                             for record in again.runtime.audit.records))
        # It is still remembered, as information.
        self.assertIn("your YouTube search for robot sim", again.accept("what do you remember"))


class CostTests(Base):
    def test_write_through_of_a_changed_item_is_cheap(self):
        """Measured, not assumed: the median of 40 syncs that each change one item, and of 40 that change none."""
        store = self.store()
        notes: dict[str, object] = {"place": {"folder": "/home/a/Projects/Sim"},
                                    "results": [f"Result number {n}" for n in range(10)],
                                    "summary": "word " * 120}
        store.sync(notes)
        changed, unchanged = [], []
        for number in range(40):
            notes[OPENED_FILE] = f"/home/a/Documents/notes-{number}.txt"
            start = time.perf_counter()
            store.sync(notes)
            changed.append(time.perf_counter() - start)
            start = time.perf_counter()
            store.sync(notes)
            unchanged.append(time.perf_counter() - start)
        self.changed_ms = statistics.median(changed) * 1000
        self.unchanged_ms = statistics.median(unchanged) * 1000
        # Bounds far above what was measured (docs/phase7/memory.md), so a slow disk does not fail the test.
        self.assertLess(self.changed_ms, 100.0)
        self.assertLess(self.unchanged_ms, 5.0)


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Another connection holds the file exclusively, and the store waits 0.2 s instead of 5 s before it gives up."""
    real = sqlite3.connect

    def connect(target: object, timeout: float = 5.0, **kwargs: object) -> sqlite3.Connection:
        return real(target, timeout=0.2, **kwargs)  # type: ignore[arg-type]

    holder = sqlite3.connect(path, isolation_level=None)
    holder.execute("BEGIN EXCLUSIVE")
    try:
        with mock.patch("voice_os.contextstore.sqlite3.connect", connect):
            yield
    finally:
        holder.rollback()
        holder.close()


class WriteFailureTests(Base):
    """A write or a forget the file refused (S2 2026-11-11, memory/failed-write-not-retried-forget-claims-success): it
    is tried again with the next step's write-through, and no reply says "Forgotten" while the rows are still there."""

    PAGE = {"title": "Kalman filter - Wikipedia", "url": WIKI}

    def test_a_write_the_file_refused_is_written_by_the_next_sync(self):
        notes: dict[str, object] = {OPENED_PAGE: dict(self.PAGE)}
        store = self.store()
        with _locked(self.path):
            store.sync(notes)
        self.assertIn("database is locked", store.failed)
        self.assertEqual(store.stored(), {})
        # Nothing changed in the session since: the next step's write-through still writes it.
        store.sync(notes)
        self.assertEqual((store.failed, list(store.stored())), ("", ["page"]))
        self.assertEqual(self.store().restore({}), 1)

    @with_grant("memory")
    def test_a_forget_the_file_refused_is_done_by_the_next_sync(self):
        notes: dict[str, object] = {OPENED_PAGE: dict(self.PAGE), OPENED_FILE: "/home/a/Documents/notes.txt"}
        store = self.store()
        store.sync(notes)
        with _locked(self.path):
            store.forget(["page"], notes)
        self.assertIn("page", store.stored())
        store.sync(notes)
        self.assertEqual(list(store.stored()), ["file"])
        self.assertNotIn(b"Kalman filter - Wikipedia", self.raw())
        with _locked(self.path):
            store.forget_all(notes)
        self.assertIn("file", store.stored())
        store.sync(notes)
        self.assertEqual((store.failed, store.stored()), ("", {}))

    @with_grant("memory")
    def test_forget_the_context_under_a_lock_says_the_file_kept_it_and_is_not_verified(self):
        notes: dict[str, object] = {OPENED_PAGE: dict(self.PAGE)}
        store = self.store()
        store.sync(notes)
        ctx = SimpleNamespace(notes=notes, memory=store)
        with _locked(self.path):
            said = _forget_context(ctx)
            verified, _detail = verify_forget_context({}, ctx, said)
        self.assertIn("page", store.stored())
        self.assertFalse(said.startswith("Forgotten"), said)
        self.assertIn("could not remove them from context.sqlite3", said)
        self.assertIn("database is locked", said)
        self.assertFalse(verified)
        # The next step's write-through finishes the forget.
        store.sync(notes)
        self.assertEqual(store.stored(), {})

    def test_changes_the_file_refuses_are_merged_to_one_per_item(self):
        # Review should-fix 3: twenty refused syncs wait as one write, not twenty.
        notes: dict[str, object] = {}
        store = self.store()
        with _locked(self.path):
            for number in range(20):
                notes[OPENED_FILE] = f"/home/a/Documents/notes-{number}.txt"
                store.sync(notes)
            self.assertEqual(store.waiting(), 1)
        store.sync(notes)
        self.assertEqual((store.waiting(), store.stored()["file"][1]), (0, {OPENED_FILE: "/home/a/Documents/notes-19.txt"}))

    @with_grant("memory")
    def test_a_refused_forget_is_done_at_the_next_start_after_a_crash(self):
        # Review should-fix 3: the forget is kept in a private file (keys only) and made before the file is read.
        notes: dict[str, object] = {OPENED_PAGE: dict(self.PAGE), OPENED_FILE: "/home/a/Documents/notes.txt"}
        self.store().sync(notes)
        store = self.store()
        store.restore(notes)
        forgets = self.path.with_name("context-forgets.json")
        with _locked(self.path):
            said = _forget_context(SimpleNamespace(notes=notes, memory=store))
            self.assertEqual(_mode(forgets), 0o600)
            kept = forgets.read_text()
        self.assertNotIn("Kalman", kept)
        self.assertNotIn("notes.txt", kept)
        self.assertIn("I will remove them after your next command, or when I start again.", said)
        self.assertNotIn("may come back", said)
        # The window is killed before the next command: the next start makes the forget first.
        del store
        again: dict[str, object] = {}
        self.assertEqual(self.store().restore(again), 0)
        self.assertEqual((again, forgets.exists()), ({}, False))
        self.assertNotIn(b"Kalman filter - Wikipedia", self.raw())

    @with_grant("memory")
    def test_a_forget_with_a_newer_write_behind_it_is_still_done_after_a_crash(self):
        # Round-2 review must-fix 1: the new page's write waits behind the forget; the forget stays in the file.
        notes: dict[str, object] = {OPENED_PAGE: dict(self.PAGE)}
        store = self.store()
        store.sync(notes)
        with _locked(self.path):
            store.forget(["page"], notes)
            notes[OPENED_PAGE] = {"title": "Particle filter - Wikipedia",
                                  "url": "https://en.wikipedia.org/wiki/Particle_filter"}
            store.sync(notes)
            self.assertIn('"page"', self.path.with_name("context-forgets.json").read_text())
        del store
        again: dict[str, object] = {}
        self.store().restore(again)
        self.assertNotIn(OPENED_PAGE, again)
        self.assertNotIn(b"Kalman filter - Wikipedia", self.raw())

    @with_grant("memory")
    def test_a_forget_that_rewrote_other_items_is_done_after_a_crash_and_says_what_goes_with_it(self):
        # Round-2 review must-fix 2: the file in use (here and in project b) named the forgotten file.
        resume = "/home/a/Documents/Resume_2026.pdf"
        other: dict[str, object] = {"project": "b", "place": {"folder": "/home/a/Documents", "file": resume}}
        self.store().sync(other)
        self.clock.now += 5
        notes: dict[str, object] = {OPENED_FILE: resume, "place": {"folder": "/home/a/Documents", "file": resume}}
        store = self.store()
        store.restore(notes)
        store.sync(notes)
        store.enter({"project": "b"})
        store.enter(notes)
        with _locked(self.path):
            said = _forget_last(SimpleNamespace(notes=notes, memory=store))
        del store
        restored: dict[str, object] = {}
        self.store().restore(restored)
        self.assertEqual(restored, {})
        self.assertNotIn(b"Resume_2026", self.raw())
        self.assertIn("also Resume_2026.pdf as the file in use", said)
        self.assertIn("I will remove it after your next command, or when I start again. If that has to wait for the "
                      "start, I will forget all of the folder and file in use and the folder and file in use in "
                      "project b then.", said)

    @with_grant("memory")
    def test_a_rewrite_in_another_project_is_named_in_the_reply(self):
        # Round-3 review should-fix 2: only project b's file in use names the file; project a has no folder in use.
        resume = "/home/a/Documents/Resume_2026.pdf"
        self.store().sync({"project": "b", "place": {"folder": "/home/a/Documents", "file": resume}})
        self.clock.now += 5
        notes: dict[str, object] = {"project": "a", OPENED_FILE: resume}
        store = self.store()
        store.restore(notes)
        store.sync(notes)
        with _locked(self.path):
            said = _forget_last(SimpleNamespace(notes=notes, memory=store))
        self.assertIn("If that has to wait for the start, I will forget all of the folder and file in use in project "
                      "b then.", said)

    @with_grant("memory")
    def test_a_stale_forgets_file_is_removed_by_the_next_transaction_that_succeeds(self):
        # Round-3 review should-fix 1: the forgets file could not be rewritten once, then a transaction succeeds.
        notes: dict[str, object] = {OPENED_PAGE: dict(self.PAGE)}
        store = self.store()
        store.sync(notes)
        forgets = self.path.with_name("context-forgets.json")
        newer = {"title": "Particle filter - Wikipedia", "url": "https://en.wikipedia.org/wiki/Particle_filter"}
        with _locked(self.path):
            store.forget(["page"], notes)
            self.assertTrue(forgets.exists())
            notes[OPENED_PAGE] = newer
            with mock.patch("voice_os.contextstore.write_private", side_effect=OSError("disk full")):
                store.sync(notes)
        store.sync(notes)
        self.assertEqual(list(store.stored()), ["page"])
        self.assertFalse(forgets.exists())
        again: dict[str, object] = {}
        self.assertEqual(self.store().restore(again), 1)
        self.assertEqual(again[OPENED_PAGE], newer)

    @with_grant("memory")
    def test_forget_the_context_is_verified_from_the_file_itself(self):
        notes: dict[str, object] = {OPENED_PAGE: dict(self.PAGE)}
        store = self.store()
        store.sync(notes)
        ctx = SimpleNamespace(notes=notes, memory=store)
        said = _forget_context(ctx)
        self.assertEqual(verify_forget_context({}, ctx, said), (True, "nothing remembered in the session or the file"))
        # A row the file still holds (another scope's, written behind the store's back) fails the check.
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT INTO items VALUES ('two', 'page', '', '{}', 0, 0, 9e12, '', '', '', 0)")
        self.assertFalse(verify_forget_context({}, ctx, said)[0])


class LockTests(Base):
    """PR #34's LockTests (tag archive/wt-merge-pr34-2026-11-21), ported to today's seam: another program holds the
    file (_locked, in place of PR #34's ``busy_seconds`` and ``hold``, which today's store does not have). A change, a
    forget and a forget-all that could not be written are finished by the next sync, and ``failed`` says why until
    then."""

    def test_a_change_that_could_not_be_written_is_written_by_the_next_sync(self):
        store = self.store()
        notes: dict[str, object] = {"place": {"folder": "/home/a/Projects/A"}}
        store.sync(notes)
        notes["place"] = {"folder": "/home/a/Projects/B"}
        with _locked(self.path):
            store.sync(notes)
        self.assertIn("locked", store.failed)
        # Nothing changed in the session since: the write that failed is made now.
        store.sync(notes)
        self.assertEqual(store.failed, "")
        restored: dict[str, object] = {}
        self.store().restore(restored)
        self.assertEqual(restored, {"place": {"folder": "/home/a/Projects/B"}})

    @with_grant("memory")
    def test_a_forget_that_could_not_reach_the_file_is_deleted_by_the_next_sync(self):
        store = self.store()
        notes: dict[str, object] = {OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}}
        store.sync(notes)
        with _locked(self.path):
            store.forget(["page"], notes)
        self.assertIn("locked", store.failed)
        store.sync(notes)
        self.assertEqual(store.failed, "")
        self.assertNotIn(b"Kalman filter", self.raw())
        self.assertEqual(self.store().entries, {})

    @with_grant("memory")
    def test_forget_all_that_could_not_reach_the_file_is_done_by_the_next_sync(self):
        store = self.store()
        notes: dict[str, object] = {OPENED_FILE: "/home/a/Documents/notes.txt", "made_folder": "/home/a/aios-test"}
        store.sync(notes)
        with _locked(self.path):
            store.forget_all(notes)
        self.assertIn("locked", store.failed)
        store.sync(notes)
        self.assertEqual((store.failed, self.store().entries), ("", {}))
        self.assertNotIn(b"notes.txt", self.raw())


class ForgetsFileTests(Base):
    """Round-2 review should-fix: a damaged context-forgets.json is set aside, never guessed at; memory stays and the
    store is made."""

    def test_a_damaged_forgets_file_is_set_aside_and_memory_stays(self):
        forgets = self.path.with_name("context-forgets.json")
        for name, text in (("scopes not a list", '{"all": true, "scopes": 5, "items": []}'),
                           ("all not a bool", '{"all": "no", "scopes": [], "items": []}'),
                           ("unknown item", '{"all": false, "scopes": [], "items": [["session:legacy", "x"]]}'),
                           ("deep nesting", "[" * 200000 + "]" * 200000),
                           ("too long", '{"all": false, "scopes": [], "items": []' + " " * 70000 + "}")):
            with self.subTest(name=name):
                self.path.unlink(missing_ok=True)
                self.store().sync({OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}})
                forgets.write_text(text)
                store = self.store()
                restored: dict[str, object] = {}
                self.assertEqual(store.restore(restored), 1)
                self.assertFalse(forgets.exists())
                self.assertIn("context-forgets.json", store.problem)

    def test_the_forgets_notice_is_kept_when_the_database_fails_at_the_same_start(self):
        # Round-3 review should-fix 3.
        self.store().sync({OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}})
        self.path.with_name("context-forgets.json").write_text("junk")
        with _locked(self.path):
            store = self.store()
        self.assertIn("I could not read context-forgets.json", store.problem)
        self.assertIn("I could not open context.sqlite3", store.problem)


class ExpiredNameTests(Base):
    """S2 2026-11-11, memory/expired-names-survive-forget: "forget the context" also forgets the names of what expired,
    so "open it again" no longer speaks a forgotten page's title."""

    @with_grant("memory")
    def test_forget_all_and_forget_let_go_of_the_names_of_expired_items(self):
        for forget in ("all", "page"):
            with self.subTest(forget=forget):
                self.path.unlink(missing_ok=True)
                self.store().sync({OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}})
                self.clock.now += RETENTION_SECONDS + 1
                store = self.store()
                self.assertIn("page", store.expired)
                notes: dict[str, object] = {}
                if forget == "all":
                    store.forget_all(notes)
                else:
                    store.forget(["page"], notes)
                self.assertEqual(store.expired, {})
                said = bind_open_again({"what": "it"}, SimpleNamespace(notes=notes, memory=store))
                self.assertNotIn("Kalman", said)
                self.assertEqual(said, "I remember no page or file that I opened, so there is nothing to open again.")


class ExpiredElsewhereTests(Base):
    @with_grant("memory")
    def test_a_forgotten_file_leaves_the_expired_names_of_other_projects(self):
        # Review should-fix 1: notes.txt was opened in project b (now expired) and in project a; "forget that" in a.
        notes: dict[str, object] = {"project": "b", OPENED_FILE: "/home/a/Documents/notes.txt"}
        self.store().sync(notes)
        self.clock.now += RETENTION_SECONDS - 100
        store = self.store()
        notes = {"project": "a"}
        store.restore(notes)
        notes[OPENED_FILE] = "/home/a/Documents/notes.txt"
        store.sync(notes)
        self.clock.now += 200
        store = self.store()
        notes = {"project": "a"}
        store.restore(notes)
        self.assertIn("file", store._expired["b"])
        self.assertEqual(store.forget(["file"], notes), ["the file notes.txt you opened, in Documents"])
        self.assertEqual(store._expired.get("b", {}), {})
        other: dict[str, object] = {"project": "b"}
        store.enter(other)
        self.assertEqual(bind_open_again({"what": "file"}, SimpleNamespace(notes=other, memory=store)),
                         "I remember no file that I opened, so there is nothing to open again.")


class RefusedReasonTests(Base):
    @with_grant("memory")
    def test_that_is_wrong_without_a_file_still_asks_what_to_remember(self):
        # Review should-fix 4: the command line's reply starts "Forgotten for this run only".
        notes: dict[str, object] = {OPENED_PAGE: {"title": "Kalman filter - Wikipedia", "url": WIKI}}
        store = ContextStore(None, clock=self.clock, roots=lambda: ())
        store.sync(notes)
        said = _correct_wrong(SimpleNamespace(notes=notes, memory=store))
        self.assertEqual(said, "Forgotten for this run only: the page Kalman filter - Wikipedia, at en.wikipedia.org. "
                               "What should I remember instead? The log of past actions is kept.")

    def test_a_page_without_its_address_is_said_to_lack_it_not_to_hold_a_secret(self):
        # S2 2026-11-11, memory/address-less-page-said-secret.
        notes: dict[str, object] = {OPENED_PAGE: {"title": "Robot kinematics course", "url": ""}}
        store = self.store()
        store.sync(notes)
        said = run_recall_context({"scope": "all"}, SimpleNamespace(notes=notes, memory=store))
        self.assertEqual(said, "I remember, newest first: the page I opened last (for this session only: I did not "
                               "read its address, so it could not be opened again after a restart).")


class Cloud:
    cloud = True


class PlannerNoteTests(unittest.TestCase):
    """S2 2026-11-11, memory/stale-memory-to-planner: what the window restored from the file is not told to the
    autopilot as on the screen, and a page summary reaches a cloud planner only while cloud_page_text allows."""

    setUp = ActorTests.setUp
    actor = ActorTests.actor

    def _restarted(self) -> Actor:
        first = self.actor()
        first.runtime.notes.update({"results": ["Kalman Filter Tutorial", "Kalman filter - Wikipedia"],
                                    "last_search": ("web", "kalman filter"),
                                    "summary": "It explains how the filter estimates a state.", "summary_url": WIKI})
        first.memory.sync(first.runtime.notes)
        return self.actor()

    def test_restored_results_and_summary_are_labelled_remembered_not_on_the_screen(self):
        again = self._restarted()
        self.assertIn("results", again.runtime.notes)
        seen = again._observe()
        self.assertNotIn("Video results seen", seen)
        self.assertNotIn("Last page summary", seen)
        # Restored at once, so under a minute old (REQ-P8-005.2: each with its age).
        self.assertIn("Results remembered from earlier (under a minute old), not on the screen: 1. Kalman Filter "
                      "Tutorial | 2. Kalman filter - Wikipedia", seen)
        self.assertIn("Page summary remembered from earlier (under a minute old), not on the screen: It explains how "
                      "the filter estimates a state.", seen)
        # Seen anew in this session, they are what was just seen.
        again.runtime.notes["results"] = ["Kalman filter talk"]
        self.assertIn("Video results seen: 1. Kalman filter talk", again._observe())

    @with_grant("memory")
    def test_each_remembered_item_reaches_the_planner_with_its_age(self):
        # REQ-P8-005.2: what the planner is given from memory says how old it is (since it was last changed), so a
        # week-old result list is not taken for this morning's. Its own clock: no real time.
        clock = Clock()
        path = self.state / "ages.sqlite3"
        kept = {"results": ["Kalman Filter Tutorial"], "last_search": ("web", "kalman filter"),
                "summary": "It explains how the filter estimates a state.", "summary_url": WIKI}
        ContextStore(path, clock=clock, task=lambda: "", roots=lambda: ()).sync(dict(kept))
        saved = clock.now
        for later, age in ((30, "under a minute old"), (5 * 60, "5 minutes old"), (3 * 3600 + 59, "3 hours old"),
                           (24 * 3600 + 60, "1 day old"), (3 * 24 * 3600, "3 days old")):
            with self.subTest(age=age):
                clock.now = saved + later
                store = ContextStore(path, clock=clock, task=lambda: "", roots=lambda: ())
                notes: dict[str, Any] = {}
                self.assertEqual(store.restore(notes), 2)
                self.assertEqual(planner_notes(notes, store, cloud=False, settings=AgentSettings()), [
                    f"Results remembered from earlier ({age}), not on the screen: 1. Kalman Filter Tutorial",
                    f"Page summary remembered from earlier ({age}), not on the screen: It explains how the filter "
                    "estimates a state.",
                ])

    def test_the_summary_reaches_a_cloud_planner_only_with_cloud_page_text(self):
        again = self._restarted()
        again.runtime.agent_model = Cloud()
        again.runtime.notes["summary"] = "A summary made in this session."
        with mock.patch("voice_os.report.load_settings", lambda: AgentSettings(cloud_page_text=False)):
            self.assertNotIn("summary", again._observe())
        with mock.patch("voice_os.report.load_settings", lambda: AgentSettings(cloud_page_text=True)):
            self.assertIn("Last page summary: A summary made in this session.", again._observe())

    def test_result_titles_reach_a_cloud_planner_as_choose_gives_them(self):
        # Review should-fix 2: search results are page text (voice_os.choose._shares_options).
        again = self._restarted()
        again.runtime.agent_model = Cloud()
        for page_text, choice_text, shown in ((False, False, False), (True, False, True), (False, True, True)):
            settings = AgentSettings(cloud_page_text=page_text, cloud_choice_text=choice_text)
            with self.subTest(page_text=page_text, choice_text=choice_text), \
                    mock.patch("voice_os.report.load_settings", lambda settings=settings: settings):
                self.assertEqual("Kalman Filter Tutorial" in again._observe(), shown)


if __name__ == "__main__":
    unittest.main()
