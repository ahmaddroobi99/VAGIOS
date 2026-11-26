"""scripts/gate.py, the development gate (docs/process/PS2_WORKFLOW.md): the control-invariant layer every agent runs
before a commit. Each test builds a throwaway git repository, makes a change, runs the gate as an agent would and
checks what it reports: its exit code and the violations in its --json output, each with the fix it names.

Strings the gate itself looks for (a key-shaped value, an acceptance step marked passed) are put together at run time
so that this file holds none of them.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "gate.py"
TRAILER = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
OTHER_MODEL = "Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
GIT_CHECKS = "append_only,categories,commits,revert,secrets,mic,size,logs"

REPORT = '''CATEGORIES = {
    "unit": """alpha size_budget""",
    "integration": """beta""",
}
'''
BUDGET = '''BUDGET = {"ptt.py": 12, "autopilot.py": 10}
'''


# The tests' git reads no user or system configuration (rerere, hooks, signing would change what they see).
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def _git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False, env=GIT_ENV)
    if check and done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout.strip()


def _write(repo: Path, name: str, text: str) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _commit(repo: Path, subject: str, *, trailer: bool = True) -> str:
    _git(repo, "add", "-A")
    message = f"{subject}\n\n{TRAILER}\n" if trailer else f"{subject}\n"
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _temp(case: unittest.TestCase, prefix: str) -> Path:
    """A temporary folder the test removes when it ends."""
    folder = Path(tempfile.mkdtemp(prefix=prefix))
    case.addCleanup(shutil.rmtree, folder, ignore_errors=True)
    return folder


def _repo(case: unittest.TestCase) -> Path:
    """A repository with the files the gate judges, committed on main and tagged base, with branch feature checked
    out. The repository is root/repo; the lock and other files go in root."""
    repo = _temp(case, "gate-test-") / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "gate@example.invalid")
    _git(repo, "config", "user.name", "Gate Test")
    _git(repo, "config", "commit.gpgsign", "false")
    _write(repo, "docs/DECISIONS.md", "# Decisions\n\n## one\n\n- first decision\n")
    _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n\n- first run\n")
    _write(repo, "docs/STATUS.md", "# Status\n\n- base\n")
    _write(repo, "scripts/test_report.py", REPORT)
    _write(repo, "tests/test_size_budget.py", BUDGET)
    _write(repo, "tests/test_alpha.py", "def test_alpha():\n    assert True\n")
    _write(repo, "tests/test_beta.py", "def test_beta():\n    assert True\n")
    _write(repo, "src/voice_os/ptt.py", "".join(f"x{n} = {n}\n" for n in range(10)))
    _write(repo, "src/voice_os/autopilot.py", "".join(f"y{n} = {n}\n" for n in range(8)))
    _commit(repo, "chore: base")
    _git(repo, "tag", "base")
    _git(repo, "checkout", "-q", "-b", "feature")
    return repo


def _gate(repo: Path, *args: str) -> tuple[int, dict[str, object], str]:
    lock = repo.parent / "pytest.lock"
    command = [sys.executable, str(GATE), "--repo", str(repo), "--lock", str(lock), "--json", *args]
    done = subprocess.run(command, capture_output=True, text=True, check=False, timeout=300,
                          env=GIT_ENV)
    try:
        report = json.loads(done.stdout)
    except json.JSONDecodeError:
        report = {}
    return done.returncode, report, done.stdout + done.stderr


def _violations(report: dict[str, object], check: str) -> list[dict[str, object]]:
    found = report.get("violations", [])
    assert isinstance(found, list)
    return [item for item in found if isinstance(item, dict) and item.get("check") == check]


class CleanChangeTests(unittest.TestCase):
    def test_an_entry_file_with_the_trailer_passes_every_check(self):
        repo = _repo(self)
        _write(repo, "docs/log.d/2026-11-11-feature.testlog.md", "## 2026-11-11 — feature\n\n- second run\n")
        _commit(repo, "docs(testlog): second run")
        code, report, out = _gate(repo, "--base", "base", "--checks", GIT_CHECKS)
        self.assertEqual(code, 0, out)
        self.assertTrue(report["ok"])
        self.assertEqual(report["violations"], [])
        statuses = {check["name"]: check["status"] for check in report["checks"]}  # type: ignore[union-attr]
        self.assertEqual(set(statuses.values()), {"pass"}, statuses)

    def test_the_checks_not_asked_for_are_reported_as_not_run_not_as_passed(self):
        repo = _repo(self)
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 0, out)
        self.assertIn("secrets", report["not_run"])  # type: ignore[operator]
        self.assertNotIn("secrets", [check["name"] for check in report["checks"]])  # type: ignore[union-attr]

    def test_an_unknown_check_or_base_is_a_usage_error(self):
        repo = _repo(self)
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "nonsense")[0], 2)
        self.assertEqual(_gate(repo, "--base", "no-such-ref", "--checks", "append_only")[0], 2)

    def test_without_json_each_violation_is_printed_with_its_fix(self):
        repo = _repo(self)
        _write(repo, "docs/DECISIONS.md", "# Decisions\n\n## one\n\n- a rewritten decision\n")
        lock = repo.parent / "pytest.lock"
        done = subprocess.run([sys.executable, str(GATE), "--repo", str(repo), "--lock", str(lock), "--base", "base",
                               "--checks", "append_only"], capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 1)
        self.assertIn("docs/DECISIONS.md:5", done.stdout)
        self.assertIn("append", done.stdout)


class BaseCertificationTests(unittest.TestCase):
    def test_a_green_whole_run_recorded_for_the_base_or_before_a_docs_only_commit_certifies_it(self):
        repo = _repo(self)
        _git(repo, "checkout", "-q", "main")
        run_at = _git(repo, "rev-parse", "--short=7", "HEAD")
        with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
            log.write(f"\n## gate run at {run_at}\n\n- pytest -q: 12 passed, 0 failed, 0 errors.\n")
        _commit(repo, "docs(testlog): the run")
        _git(repo, "tag", "-f", "base")
        _git(repo, "checkout", "-q", "feature")
        _git(repo, "reset", "-q", "--hard", "base")
        code, report, out = _gate(repo, "--base", "base", "--checks", "base", "--require-certified")
        self.assertEqual(code, 0, out)
        [certification] = [c["detail"] for c in report["checks"] if c["name"] == "base"]  # type: ignore[union-attr]
        self.assertTrue(certification["certified"], certification)
        self.assertEqual(certification["run_at"], run_at)

    def test_a_targeted_run_or_a_failing_one_does_not_certify(self):
        repo = _repo(self)
        _git(repo, "checkout", "-q", "main")
        run_at = _git(repo, "rev-parse", "--short=7", "HEAD")
        with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
            log.write(f"\n## run at {run_at}\n\n- pytest tests/test_alpha.py: 3 passed, 0 failed.\n"
                      "- whole suite: 9 passed, 10 failed.\n")
        _commit(repo, "docs(testlog): the run")
        _git(repo, "tag", "-f", "base")
        code, report, out = _gate(repo, "--base", "base", "--checks", "base", "--require-certified")
        self.assertEqual(code, 1, out)
        [certification] = [c["detail"] for c in report["checks"] if c["name"] == "base"]  # type: ignore[union-attr]
        self.assertFalse(certification["certified"])


class AppendOnlyTests(unittest.TestCase):
    def test_an_edited_line_is_reported_with_its_number_and_the_fix(self):
        repo = _repo(self)
        _write(repo, "docs/DECISIONS.md", "# Decisions\n\n## one\n\n- a rewritten decision\n\n## two\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "append_only")
        self.assertEqual(found["path"], "docs/DECISIONS.md")
        self.assertEqual(found["line"], 5)
        self.assertIn("append", str(found["fix"]))

    def test_a_removed_line_is_a_violation(self):
        repo = _repo(self)
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "append_only")
        self.assertEqual(found["path"], "docs/TESTLOG.md")
        self.assertEqual(found["line"], 4)

    def test_an_entry_inserted_above_the_end_is_a_violation(self):
        repo = _repo(self)
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## zero\n\n## one\n\n- first run\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        self.assertEqual(_violations(report, "append_only")[0]["line"], 3)

    def test_the_base_decides_what_counts_as_already_there(self):
        repo = _repo(self)
        _write(repo, "docs/DECISIONS.md", "# Decisions\n\n## one\n\n- a rewritten decision\n")
        edited = _commit(repo, "docs: rewrite")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "append_only")[0], 1)
        code, _, out = _gate(repo, "--base", edited, "--checks", "append_only")
        self.assertEqual(code, 0, out)

    def test_fix_never_rewrites_an_append_only_file(self):
        repo = _repo(self)
        changed = "# Decisions\n\n## one\n\n- a rewritten decision\n"
        _write(repo, "docs/DECISIONS.md", changed)
        code, _, out = _gate(repo, "--base", "base", "--checks", "append_only", "--fix")
        self.assertEqual(code, 1, out)
        self.assertEqual((repo / "docs/DECISIONS.md").read_text(encoding="utf-8"), changed)


class CategoryTests(unittest.TestCase):
    def test_a_new_test_file_in_no_category_is_reported(self):
        repo = _repo(self)
        _write(repo, "tests/test_gamma.py", "def test_gamma():\n    assert True\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "categories")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "categories")
        self.assertEqual(found["path"], "tests/test_gamma.py")
        self.assertIn("scripts/test_report.py", str(found["fix"]))
        self.assertIn("gamma", str(found["fix"]))

    def test_a_file_in_two_categories_is_reported(self):
        repo = _repo(self)
        _write(repo, "scripts/test_report.py", REPORT.replace('"""beta"""', '"""beta alpha"""'))
        code, report, out = _gate(repo, "--base", "base", "--checks", "categories")
        self.assertEqual(code, 1, out)
        self.assertIn("alpha", str(_violations(report, "categories")[0]["message"]))

    def test_categorized_new_file_passes(self):
        repo = _repo(self)
        _write(repo, "tests/test_gamma.py", "def test_gamma():\n    assert True\n")
        _write(repo, "scripts/test_report.py", REPORT.replace('"""beta"""', '"""beta gamma"""'))
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "categories")[0], 0)


class CommitMessageTests(unittest.TestCase):
    def test_a_commit_without_the_trailer_is_named(self):
        repo = _repo(self)
        _write(repo, "notes.txt", "one\n")
        bare = _commit(repo, "docs: notes", trailer=False)
        _write(repo, "notes.txt", "one\ntwo\n")
        _commit(repo, "docs: more notes")
        code, report, out = _gate(repo, "--base", "base", "--checks", "commits")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "commits")
        self.assertIn(bare[:7], str(found["message"]))
        self.assertIn(TRAILER, str(found["fix"]))

    def test_a_pending_message_file_is_checked_too(self):
        repo = _repo(self)
        message = repo.parent / "message.txt"
        message.write_text("feat: thing\n", encoding="utf-8")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "commits", "--message-file", str(message))[0], 1)
        message.write_text(f"feat: thing\n\n{TRAILER}\n", encoding="utf-8")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "commits", "--message-file", str(message))[0], 0)

    def _commit_ending(self, repo: Path, name: str, last_line: str) -> str:
        _write(repo, name, "text\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", f"docs: {name}\n\n{last_line}\n")
        return _git(repo, "rev-parse", "HEAD")

    def test_a_commit_made_under_another_claude_model_passes_beside_an_older_one(self):
        # The line names the model that made the commit, so a branch made under two models holds two lines.
        repo = _repo(self)
        self._commit_ending(repo, "one.txt", TRAILER)
        self._commit_ending(repo, "two.txt", OTHER_MODEL)
        code, report, out = _gate(repo, "--base", "base", "--checks", "commits")
        self.assertEqual(code, 0, out)
        self.assertEqual(_violations(report, "commits"), [])
        message = repo.parent / "message.txt"
        message.write_text(f"feat: thing\n\n{OTHER_MODEL}\n", encoding="utf-8")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "commits", "--message-file", str(message))[0], 0)

    def test_a_last_line_that_names_no_claude_model_is_still_named(self):
        repo = _repo(self)
        for number, last_line in enumerate((
                "Co-Authored-By: Someone Else <someone@example.invalid>",
                "Co-Authored-By: Claude <noreply@anthropic.com>",
                "Co-Authored-By: Claude Opus 5.5 <claude@example.invalid>",
                "co-authored-by: claude opus 5.5 <noreply@anthropic.com>",
                f"{OTHER_MODEL} and more")):
            with self.subTest(last_line=last_line):
                made = self._commit_ending(repo, f"note{number}.txt", last_line)
                code, report, out = _gate(repo, "--base", "base", "--checks", "commits")
                self.assertEqual(code, 1, out)
                self.assertIn(made[:7], " ".join(str(found["message"]) for found in _violations(report, "commits")))
                _git(repo, "reset", "-q", "--hard", "HEAD~1")

    def test_a_trailer_that_is_passed_is_the_only_line_taken(self):
        repo = _repo(self)
        other = self._commit_ending(repo, "two.txt", OTHER_MODEL)
        code, report, out = _gate(repo, "--base", "base", "--checks", "commits", "--trailer", TRAILER)
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "commits")
        self.assertIn(other[:7], str(found["message"]))
        self.assertIn(TRAILER, str(found["fix"]))
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "commits", "--trailer", OTHER_MODEL)[0], 0)


class RevertTests(unittest.TestCase):
    def test_a_linear_branch_reverts_back_to_the_base(self):
        repo = _repo(self)
        for n in range(3):
            with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
                log.write(f"\n- run {n}\n")
            _commit(repo, f"docs: run {n}")
        code, report, out = _gate(repo, "--base", "base", "--checks", "revert")
        self.assertEqual(code, 0, out)
        [check] = [c for c in report["checks"] if c["name"] == "revert"]  # type: ignore[union-attr]
        self.assertTrue(check["detail"]["arrives_at_base"])
        self.assertEqual(check["detail"]["commits"], 3)
        # Each later append sits on the earlier one's lines: only the newest reverts alone.
        self.assertEqual(check["detail"]["revert_alone"], 1)

    def test_a_base_that_is_not_an_ancestor_is_a_violation(self):
        repo = _repo(self)
        _write(repo, "a.txt", "feature\n")
        _commit(repo, "feat: a")
        _git(repo, "checkout", "-q", "main")
        _write(repo, "b.txt", "main\n")
        other = _commit(repo, "feat: b")
        _git(repo, "checkout", "-q", "feature")
        code, report, out = _gate(repo, "--base", other, "--checks", "revert")
        self.assertEqual(code, 1, out)
        self.assertIn("merge-base", str(_violations(report, "revert")[0]["fix"]))

    def test_a_branch_with_a_merge_commit_reverts_back_to_the_base(self):
        repo = _repo(self)
        _write(repo, "shared.txt", "line\n")
        _commit(repo, "feat: shared")
        _git(repo, "checkout", "-q", "-b", "side")
        _write(repo, "shared.txt", "line from side\n")
        _commit(repo, "feat: side")
        _git(repo, "checkout", "-q", "feature")
        _write(repo, "shared.txt", "line from feature\n")
        _commit(repo, "feat: feature")
        _git(repo, "merge", "-q", "side", "-m", "merge side", check=False)
        _write(repo, "shared.txt", "line from both\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "--no-edit")
        _write(repo, "shared.txt", "line from both, edited again\n")
        _commit(repo, "feat: edit after merge")
        code, report, out = _gate(repo, "--base", "base", "--checks", "revert")
        # Sequential revert newest first undoes the edit, then the merge (onto its first parent), then the rest.
        self.assertEqual(code, 0, out)
        [check] = [c for c in report["checks"] if c["name"] == "revert"]  # type: ignore[union-attr]
        self.assertTrue(check["detail"]["arrives_at_base"])


class SecretTests(unittest.TestCase):
    def test_an_added_key_shaped_value_is_reported(self):
        repo = _repo(self)
        key = "AKIA" + "Q" * 16
        _write(repo, "src/voice_os/conf.py", f"first = 1\nREGION = 'x'\nvalue = '{key}'\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "secrets")
        self.assertEqual((found["path"], found["line"]), ("src/voice_os/conf.py", 3))
        self.assertNotIn(key, out, "the gate must not print the secret it found")

    def test_code_that_only_names_a_token_is_not_a_secret(self):
        repo = _repo(self)
        _write(repo, "src/voice_os/conf.py", "token = CancelToken()\npassword_field = form.password\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "secrets")[0], 0)

    def test_a_key_already_in_the_base_is_not_reported_again(self):
        repo = _repo(self)
        _write(repo, "old.txt", "sk-" + "a" * 30 + "\n")
        _commit(repo, "chore: old")
        _git(repo, "tag", "-f", "base")
        _write(repo, "old.txt", "sk-" + "a" * 30 + "\nmore\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "secrets")[0], 0)


class AcceptanceMarkTests(unittest.TestCase):
    def test_a_microphone_step_marked_passed_is_reported(self):
        repo = _repo(self)
        _write(repo, "docs/ACCEPT.md", "| MIC-" + "09 | Approve a risky step | **PASS** |\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "mic")
        self.assertEqual(code, 1, out)
        self.assertEqual(_violations(report, "mic")[0]["path"], "docs/ACCEPT.md")

    def test_a_range_marked_passed_is_reported(self):
        repo = _repo(self)
        _write(repo, "docs/ACCEPT.md", "MIC-" + "01–12 passed today.\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "mic")[0], 1)

    def test_pending_and_other_steps_are_not_reported(self):
        repo = _repo(self)
        _write(repo, "docs/ACCEPT.md", "MIC-" + "06–12 remain MANUAL-PENDING.\nMIC-" + "03 passed.\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "mic")[0], 0)


class SizeTests(unittest.TestCase):
    def test_growth_past_the_size_at_the_base_is_reported_with_the_numbers(self):
        repo = _repo(self)
        with (repo / "src/voice_os/ptt.py").open("a", encoding="utf-8") as source:
            source.write("extra = 1\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "size")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "size")
        self.assertIn("ptt.py is 11 lines; budget 10", str(found["message"]))

    def test_the_test_budget_caps_a_file_that_was_already_over_it(self):
        repo = _repo(self)
        _write(repo, "src/voice_os/autopilot.py", "".join(f"y{n} = {n}\n" for n in range(12)))
        _commit(repo, "feat: over the budget at the base")
        _git(repo, "tag", "-f", "base")
        _write(repo, "src/voice_os/autopilot.py", "".join(f"y{n} = {n}\n" for n in range(11)))
        code, report, out = _gate(repo, "--base", "base", "--checks", "size")
        self.assertEqual(code, 1, out)
        messages = [str(found["message"]) for found in _violations(report, "size")]
        self.assertTrue(any("autopilot.py is 11 lines; budget 10" in message for message in messages), messages)

    def test_shrinking_passes(self):
        repo = _repo(self)
        _write(repo, "src/voice_os/ptt.py", "x = 1\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "size")[0], 0)


class ToolCheckTests(unittest.TestCase):
    def test_fix_applies_ruffs_safe_fixes_and_then_passes(self):
        repo = _repo(self)
        _write(repo, "src/voice_os/extra.py", "import os\n\nvalue = 1\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "ruff")
        self.assertEqual(code, 1, out)
        self.assertEqual(_violations(report, "ruff")[0]["path"], "src/voice_os/extra.py")
        code, report, out = _gate(repo, "--base", "base", "--checks", "ruff", "--fix")
        self.assertEqual(code, 0, out)
        self.assertIn("ruff", report["fixed"])  # type: ignore[operator]
        self.assertNotIn("import os", (repo / "src/voice_os/extra.py").read_text(encoding="utf-8"))

    def test_a_mypy_error_is_reported_with_its_place(self):
        repo = _repo(self)
        _write(repo, "src/voice_os/__init__.py", "")
        _write(repo, "src/voice_os/typed.py", "def f(x: int) -> str:\n    return x\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "mypy")
        self.assertEqual(code, 1, out)
        found = [v for v in _violations(report, "mypy") if v["path"] == "src/voice_os/typed.py"]
        self.assertEqual(found[0]["line"], 2, out)

    def test_targeted_runs_only_the_tests_that_import_a_changed_module(self):
        repo = _repo(self)
        _write(repo, "pyproject.toml", '[tool.pytest.ini_options]\npythonpath = ["src"]\n')
        _write(repo, "src/voice_os/__init__.py", "")
        _write(repo, "src/voice_os/thing.py", "def answer() -> int:\n    return 42\n")
        _write(repo, "tests/__init__.py", "")
        _write(repo, "tests/test_alpha.py", textwrap.dedent("""\
            from voice_os.thing import answer


            def test_answer():
                assert answer() == 42
            """))
        _commit(repo, "test: alpha")
        _git(repo, "tag", "-f", "base")
        _write(repo, "src/voice_os/thing.py", "def answer() -> int:\n    return 41\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "targeted")
        self.assertEqual(code, 1, out)
        [check] = [c for c in report["checks"] if c["name"] == "targeted"]  # type: ignore[union-attr]
        self.assertEqual(check["detail"]["files"], ["tests/test_alpha.py"])
        _write(repo, "src/voice_os/thing.py", "def answer() -> int:\n    return 42\n")
        self.assertEqual(_gate(repo, "--base", "base", "--targeted", "--checks", "targeted")[0], 0)


class HistoryTests(unittest.TestCase):
    def test_rounds_to_approve_and_the_arrival_score_come_from_the_review_files(self):
        repo = _repo(self)
        reviews = _temp(self, "gate-reviews-")
        (reviews / "batch-a.review.json").write_text(json.dumps({"round": 2, "verdict": "approve"}), "utf-8")
        (reviews / "batch-b.review.json").write_text(json.dumps({"verdict": "approve"}), "utf-8")
        (reviews / "batch-c.review.json").write_text(json.dumps({"verdict": "request_changes"}), "utf-8")
        code, report, out = _gate(repo, "--history", "--reviews", str(reviews), "--beta", "0.5")
        self.assertEqual(code, 0, out)
        batches = {row["batch"]: row for row in report["batches"]}  # type: ignore[union-attr]
        self.assertEqual((batches["batch-a"]["rounds"], batches["batch-a"]["score"]), (2, 0.25))
        self.assertEqual(batches["batch-a"]["rounds_source"], "recorded")
        self.assertEqual((batches["batch-b"]["rounds"], batches["batch-b"]["rounds_source"]), (1, "assumed"))
        self.assertFalse(batches["batch-c"]["approved"])
        self.assertEqual(batches["batch-c"]["score"], 0.0)
        self.assertEqual(report["summary"]["approved"], 2)  # type: ignore[index]
        self.assertEqual(report["summary"]["batches"], 3)  # type: ignore[index]


# Review round 1 (state/backups/program/s2-2026-11-11/ps2-dev-gate.review.json): each test below passed wrongly, or
# could not run, on a8abe30.

OPENAI = "sk-" + "proj-" + "Q7" * 12
GITHUB = "gh" + "p_" + "Zx9" * 8
STEP = "MIC" + "-"


def _statuses(report: dict[str, object]) -> dict[str, str]:
    checks = report.get("checks", [])
    assert isinstance(checks, list)
    return {check["name"]: check["status"] for check in checks}


def _all(report: dict[str, object], key: str, check: str) -> list[dict[str, object]]:
    found = report.get(key, [])
    assert isinstance(found, list)
    return [item for item in found if isinstance(item, dict) and item.get("check") == check]


class SecretValueTests(unittest.TestCase):
    def test_a_key_inside_a_named_value_a_header_or_an_address_is_reported(self):
        forms = [f"OPENAI_API_KEY={OPENAI}", f"export ANTHROPIC_API_KEY={OPENAI}", f'api_key = "{OPENAI}"',
                 f'"api_key": "{OPENAI}"', f"GITHUB_TOKEN={GITHUB}", f'token = "{GITHUB}"',
                 "Authorization: Bear" + "er " + "a1B2c3D4e5F6g7H8i9", f"https://user:{OPENAI}@git.example.invalid/x"]
        for form in forms:
            with self.subTest(form=form[:16]):
                repo = _repo(self)
                _write(repo, "conf.env", f"# settings\n{form}\n")
                code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
                self.assertEqual(code, 1, out)
                self.assertEqual(_violations(report, "secrets")[0]["line"], 2)
                self.assertNotIn(OPENAI, out)

    def test_a_key_committed_then_removed_is_still_reported(self):
        repo = _repo(self)
        _write(repo, "conf.env", f"KEY={OPENAI}\n")
        _commit(repo, "chore: conf")
        _write(repo, "conf.env", "KEY=\n")
        _commit(repo, "chore: drop the key")
        code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "secrets")
        self.assertIn("commit", str(found["message"]))
        self.assertIn("rewritten", str(found["fix"]))

    def test_a_key_removed_only_in_the_working_tree_is_still_reported(self):
        repo = _repo(self)
        _write(repo, "conf.env", f"KEY={OPENAI}\n")
        _commit(repo, "chore: conf")
        (repo / "conf.env").write_text("KEY=\n", encoding="utf-8")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "secrets")[0], 1)

    def test_a_key_in_a_commit_message_is_reported(self):
        repo = _repo(self)
        _write(repo, "notes.txt", "one\n")
        _commit(repo, f"chore: notes\n\nused {OPENAI} to test")
        code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
        self.assertEqual(code, 1, out)
        self.assertEqual(_violations(report, "secrets")[0]["path"], "(commit message)")



class DiffParsingTests(unittest.TestCase):
    def test_an_added_line_that_starts_with_two_plus_signs_is_content_not_a_header(self):
        repo = _repo(self)
        _write(repo, "notes.md", "a\n")
        _commit(repo, "docs: notes")
        _write(repo, "notes.md", f"a\n++ counter\n{OPENAI}\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
        self.assertEqual(code, 1, out)
        self.assertEqual(_violations(report, "secrets")[0]["path"], "notes.md")
        self.assertEqual(_violations(report, "secrets")[0]["line"], 3)

    def test_a_plus_plus_b_line_does_not_move_later_lines_to_another_file(self):
        repo = _repo(self)
        _write(repo, "notes.md", "a\n")
        _commit(repo, "docs: notes")
        _write(repo, "notes.md", f"a\n++ b/elsewhere\n{OPENAI}\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
        self.assertEqual(_violations(report, "secrets")[0]["path"], "notes.md", out)

    def test_a_step_line_after_a_plus_plus_line_is_judged(self):
        repo = _repo(self)
        _write(repo, "notes.md", "a\n")
        _commit(repo, "docs: notes")
        _write(repo, "notes.md", f"a\n++ x\n{STEP}07 passed\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "mic")[0], 1)


class RemovedInputTests(unittest.TestCase):
    def test_a_deleted_budget_test_is_a_violation_and_its_budget_still_holds(self):
        repo = _repo(self)
        (repo / "tests/test_size_budget.py").unlink()
        _write(repo, "src/voice_os/ptt.py", "".join(f"x{n} = {n}\n" for n in range(40)))
        code, report, out = _gate(repo, "--base", "base", "--checks", "size")
        self.assertEqual(code, 1, out)
        messages = " ".join(str(found["message"]) for found in _violations(report, "size"))
        self.assertIn("gone", messages)
        self.assertIn("ptt.py is 40 lines; budget 10", messages)

    def test_a_name_dropped_from_the_budget_or_made_not_a_number_is_a_violation(self):
        for budget in ('BUDGET = {"autopilot.py": 10}\n', 'BUDGET = {"ptt.py": "lots", "autopilot.py": 10}\n'):
            with self.subTest(budget=budget):
                repo = _repo(self)
                _write(repo, "tests/test_size_budget.py", budget)
                self.assertEqual(_gate(repo, "--base", "base", "--checks", "size")[0], 1)

    def test_a_budgeted_file_that_is_gone_is_a_violation(self):
        repo = _repo(self)
        (repo / "src/voice_os/ptt.py").unlink()
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "size")[0], 1)

    def test_a_deleted_catalog_script_that_was_at_the_base_is_a_violation(self):
        repo = _repo(self)
        _write(repo, "scripts/capability_catalog.py", "raise SystemExit(0)\n")
        _commit(repo, "chore: catalog")
        _git(repo, "tag", "-f", "base")
        (repo / "scripts/capability_catalog.py").unlink()
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "catalog")[0], 1)


class ContractCheckTests(unittest.TestCase):
    """C1.5: the default gate runs the contract tests (voice_os.devgate.CONTRACT_TESTS) and fails when they fail."""

    def test_no_contract_tests_is_no_violation(self):
        repo = _repo(self)
        code, report, out = _gate(repo, "--base", "base", "--checks", "contracts")
        self.assertEqual((code, _violations(report, "contracts")), (0, []), out)

    def test_passing_contract_tests_pass_and_a_failing_one_is_a_violation(self):
        repo = _repo(self)
        _write(repo, "tests/test_c1_contracts.py", "def test_conformance():\n    assert True\n")
        _write(repo, "tests/test_c1_owners.py", "def test_owner_table():\n    assert True\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "contracts")[0], 0)
        _write(repo, "tests/test_c1_owners.py", "def test_owner_table():\n    assert False, 'a new path'\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "contracts")
        self.assertEqual(code, 1, out)
        self.assertEqual(len(_violations(report, "contracts")), 1)

    def test_a_contract_test_that_was_at_the_base_and_is_gone_is_a_violation(self):
        repo = _repo(self)
        _write(repo, "tests/test_c1_contracts.py", "def test_conformance():\n    assert True\n")
        _commit(repo, "test: contracts")
        _git(repo, "tag", "-f", "base")
        (repo / "tests/test_c1_contracts.py").unlink()
        code, report, out = _gate(repo, "--base", "base", "--checks", "contracts")
        self.assertEqual(code, 1, out)
        self.assertIn("was at the base and is gone", json.dumps(_violations(report, "contracts")))

    def test_the_contracts_check_runs_by_default(self):
        from voice_os import devgate

        self.assertIn("contracts", devgate.DEFAULT_CHECKS)
        self.assertEqual(devgate.CONTRACT_TESTS, ("tests/test_c1_contracts.py", "tests/test_c1_owners.py",
                                                  "tests/test_c0_ratchets.py"))
        self.assertTrue(all((ROOT / name).is_file() for name in devgate.CONTRACT_TESTS))


class StateTests(unittest.TestCase):
    def test_a_committed_edit_with_the_working_tree_restored_is_a_violation(self):
        repo = _repo(self)
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one, rewritten\n\n- first run\n")
        _commit(repo, "docs: rewrite")
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n\n- first run\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        self.assertIn("index", str(_violations(report, "append_only")[0]["message"]))

    def test_a_committed_edit_whose_restoration_is_staged_is_a_warning_until_it_is_committed(self):
        repo = _repo(self)
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one, rewritten\n\n- first run\n")
        _commit(repo, "docs: rewrite")
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n\n- first run\n")
        _git(repo, "add", "docs/TESTLOG.md")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 0, out)
        self.assertTrue(any("only HEAD has it" in str(item) for item in report["warnings"]), out)  # type: ignore[union-attr]

    def test_a_staged_edit_with_the_working_tree_restored_is_a_violation(self):
        repo = _repo(self)
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one, rewritten\n\n- first run\n")
        _git(repo, "add", "docs/TESTLOG.md")
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n\n- first run\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        self.assertIn("index", str(_violations(report, "append_only")[0]["message"]))

    def test_a_line_ending_rewrite_of_a_log_is_a_violation(self):
        repo = _repo(self)
        (repo / "docs/TESTLOG.md").write_bytes(b"# Test log\r\n\r\n## one\r\n\r\n- first run\r\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        self.assertIn("line endings", str(_violations(report, "append_only")[0]["message"]))


class DefaultBaseTests(unittest.TestCase):
    def test_the_newer_fork_point_of_main_and_origin_main_is_the_base(self):
        repo = _repo(self)
        _git(repo, "update-ref", "refs/remotes/origin/main", "base")
        _git(repo, "checkout", "-q", "main")
        with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
            log.write("\n## two\n\n- a local entry\n")
        _commit(repo, "docs: local entry")
        _git(repo, "checkout", "-q", "-B", "feature", "main")
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n\n- first run\n\n## two\n\n- rewritten\n")
        code, report, out = _gate(repo, "--checks", "append_only")
        self.assertEqual(code, 1, out)
        self.assertIn("main", str(report["base_ref"]))
        self.assertEqual(report["base"], _git(repo, "rev-parse", "main"))

    def test_diverged_main_and_origin_main_are_a_usage_error_that_says_why(self):
        repo = _repo(self)
        _git(repo, "checkout", "-q", "main")
        _write(repo, "a.txt", "a\n")
        _commit(repo, "feat: a")
        _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        _git(repo, "reset", "-q", "--hard", "base")
        _write(repo, "b.txt", "b\n")
        _commit(repo, "feat: b")
        _git(repo, "checkout", "-q", "feature")
        _git(repo, "merge", "-q", "--no-edit", "main")
        _git(repo, "merge", "-q", "--no-edit", "origin/main")
        code, _, out = _gate(repo, "--checks", "append_only")
        self.assertEqual(code, 2, out)
        self.assertIn("diverged", out)


class CategoryRoundOneTests(unittest.TestCase):
    def test_a_test_file_below_a_subfolder_is_a_violation(self):
        repo = _repo(self)
        _write(repo, "tests/sub/test_hidden.py", "def test_hidden():\n    assert True\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "categories")
        self.assertEqual(code, 1, out)
        self.assertEqual(_violations(report, "categories")[0]["path"], "tests/sub/test_hidden.py")

    def test_a_category_name_with_no_file_is_a_violation(self):
        repo = _repo(self)
        (repo / "tests/test_beta.py").unlink()
        code, report, out = _gate(repo, "--base", "base", "--checks", "categories")
        self.assertEqual(code, 1, out)
        self.assertIn('"beta"', str(_violations(report, "categories")[0]["message"]))

    def test_an_unreadable_category_list_is_reported_not_a_traceback(self):
        repo = _repo(self)
        _write(repo, "scripts/test_report.py", "CATEGORIES = {\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "categories")
        self.assertEqual(code, 1, out)
        self.assertIn("cannot be read", str(_violations(report, "categories")[0]["message"]))


class StepWordingTests(unittest.TestCase):
    def test_more_ways_of_marking_a_step_are_reported(self):
        for line in (f"{STEP}07 verified by Ahmad", f"{STEP}11 green", "MIC" + " 06 passed", f"{STEP}08 passed, no issues",
                     f"{STEP}09 passed; nothing remains", "MIC" + "_10: done"):
            with self.subTest(line=line):
                repo = _repo(self)
                _write(repo, "docs/ACCEPT.md", line + "\n")
                self.assertEqual(_gate(repo, "--base", "base", "--checks", "mic")[0], 1)

    def test_a_negated_mark_is_not_reported(self):
        for line in (f"{STEP}07 is not yet verified", f"{STEP}06–12 remain MANUAL-PENDING",
                     f"{STEP}09 is never marked done by an agent"):
            with self.subTest(line=line):
                repo = _repo(self)
                _write(repo, "docs/ACCEPT.md", line + "\n")
                self.assertEqual(_gate(repo, "--base", "base", "--checks", "mic")[0], 0)


class CrashTests(unittest.TestCase):
    def test_a_check_that_crashes_fails_in_the_json_and_the_others_still_run(self):
        repo = _repo(self)
        code, report, out = _gate(repo, "--base", "base", "--checks", "ruff,append_only",
                                  "--python", str(repo.parent / "no-such-python"))
        self.assertEqual(code, 1, out)
        self.assertIn("crashed", str(_violations(report, "ruff")[0]["message"]))
        self.assertEqual(_statuses(report)["append_only"], "pass")


class HistoryRoundOneTests(unittest.TestCase):
    def test_round_zero_is_assumed_and_a_batch_name_matches_only_its_own_branch(self):
        repo = _repo(self)
        _git(repo, "checkout", "-q", "-b", "fix/sec-s2-file-effects", "main")
        _write(repo, "effects.txt", "x\n")
        _commit(repo, "fix: effects")
        _git(repo, "checkout", "-q", "main")
        _git(repo, "merge", "-q", "--no-ff", "-m", "Merge branch 'fix/sec-s2-file-effects'", "fix/sec-s2-file-effects")
        reviews = _temp(self, "gate-reviews-")
        (reviews / "effects.review.json").write_text(json.dumps({"round": 0, "verdict": "approve"}), "utf-8")
        (reviews / "sec-s2-file-effects.review.json").write_text(json.dumps({"round": True, "verdict": "approve"}),
                                                                   "utf-8")
        code, report, out = _gate(repo, "--history", "--reviews", str(reviews), "--ref", "main")
        self.assertEqual(code, 0, out)
        rows = {row["batch"]: row for row in report["batches"]}  # type: ignore[union-attr]
        self.assertEqual(rows["effects"]["rounds_source"], "assumed")
        self.assertFalse(rows["effects"]["merged"])
        self.assertTrue(rows["sec-s2-file-effects"]["merged"])
        self.assertEqual(rows["sec-s2-file-effects"]["rounds_source"], "assumed")


class BaseCheckTests(unittest.TestCase):
    def test_an_uncertified_base_is_advised_and_fails_only_when_required(self):
        repo = _repo(self)
        code, report, out = _gate(repo, "--base", "base", "--checks", "base")
        self.assertEqual(code, 0, out)
        self.assertEqual(_statuses(report)["base"], "advisory")
        self.assertEqual(len(_all(report, "advisories", "base")), 1)
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "base", "--require-certified")[0], 1)


class EntryFileTests(unittest.TestCase):
    def test_a_batch_that_edits_a_shared_log_is_advised_and_fails_with_strict_logs(self):
        repo = _repo(self)
        with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
            log.write("\n## two\n\n- second run\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--advisory-logs")
        self.assertEqual(code, 0, out)
        [advice] = _all(report, "advisories", "logs")
        self.assertIn("docs/log.d", str(advice["fix"]))
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "logs", "--strict-logs")[0], 1)
        code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--strict-logs", "--integrator")
        self.assertEqual(code, 0, out)
        self.assertEqual(report["advisories"], [])

    def test_a_badly_named_entry_file_is_advised(self):
        repo = _repo(self)
        _write(repo, "docs/log.d/notes.md", "## x\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--advisory-logs")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(_all(report, "advisories", "logs")), 1)

    def test_an_entry_file_from_the_base_never_changes(self):
        repo = _repo(self)
        _write(repo, "docs/log.d/2026-11-10-old.testlog.md", "## old\n\n- run\n")
        _commit(repo, "docs: old entry")
        _git(repo, "tag", "-f", "base")
        _write(repo, "docs/log.d/2026-11-10-old.testlog.md", "## old\n\n- run, corrected\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        self.assertIn("new entry file", str(_violations(report, "append_only")[0]["fix"]))

    def test_collect_is_the_integrators_and_appends_each_entry_once_in_its_own_commit(self):
        repo = _repo(self)
        _write(repo, "docs/log.d/2026-11-11-feature.testlog.md", "## 2026-11-11 — feature\n\n- ran it\n")
        _write(repo, "docs/log.d/2026-11-11-feature.decisions.md", "## 2026-11-11 — feature\n\n- chose it\n")
        _commit(repo, "docs: entries")
        self.assertEqual(_gate(repo, "--collect")[0], 2)
        code, report, out = _gate(repo, "--collect", "--integrator")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(report["collected"]), 2)  # type: ignore[arg-type]
        log = (repo / "docs/TESTLOG.md").read_text(encoding="utf-8")
        self.assertTrue(log.startswith("# Test log\n\n## one\n\n- first run\n"))
        self.assertIn("<!-- collected from docs/log.d/2026-11-11-feature.testlog.md -->\n## 2026-11-11", log)
        self.assertIn("chose it", (repo / "docs/DECISIONS.md").read_text(encoding="utf-8"))
        self.assertEqual(_git(repo, "log", "-1", "--format=%s"), "docs(logs): collect 2 entries from docs/log.d")
        self.assertEqual(_git(repo, "status", "--porcelain", "--untracked-files=no"), "")
        code, report, out = _gate(repo, "--collect", "--integrator")
        self.assertEqual((code, report["collected"]), (0, []), out)
        code, _, out = _gate(repo, "--base", "base", "--checks", "append_only,logs,commits", "--integrator",
                             "--strict-logs")
        self.assertEqual(code, 0, out)


def _batch(repo: Path, name: str, *, shared: bool) -> None:
    """A batch branch from main with its own code file and its log entry: in an entry file, or appended to the
    shared TESTLOG (the old way)."""
    _git(repo, "checkout", "-q", "-b", f"fix/{name}", "main")
    _write(repo, f"src/{name}.py", f"NAME = {name!r}\n")
    if shared:
        with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
            log.write(f"\n## {name}\n\n- ran {name}\n")
    else:
        _write(repo, f"docs/log.d/2026-11-11-{name}.testlog.md", f"## {name}\n\n- ran {name}\n")
    _commit(repo, f"feat: {name}")


def _integrate(case: unittest.TestCase, *, shared: bool) -> tuple[Path, str]:
    """Two batches merged into integrate (the second after the first), logs collected when they are entry files;
    the first batch's merge commit."""
    repo = _repo(case)
    for name in ("batch-a", "batch-b"):
        _batch(repo, name, shared=shared)
    _git(repo, "checkout", "-q", "-b", "integrate", "main")
    _git(repo, "merge", "-q", "--no-ff", "-m", "Merge branch 'fix/batch-a' into integrate", "fix/batch-a")
    first = _git(repo, "rev-parse", "HEAD")
    _git(repo, "merge", "-q", "--no-ff", "-m", "Merge branch 'fix/batch-b' into integrate", "fix/batch-b",
         check=False)
    if not shared:
        case.assertEqual(_git(repo, "diff", "--name-only", "--diff-filter=U"), "", "entry files never conflict")
    if shared and _git(repo, "diff", "--name-only", "--diff-filter=U"):
        # Both appended at the end: the integrator keeps both entries, as the S2 integration did.
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n\n- first run\n\n## batch-a\n\n- ran batch-a\n"
               "\n## batch-b\n\n- ran batch-b\n")
        _git(repo, "add", "docs/TESTLOG.md")
        _git(repo, "commit", "-q", "--no-edit")
    if not shared:
        code, _, out = _gate(repo, "--collect", "--integrator")
        case.assertEqual(code, 0, out)
    return repo, first


class EntryFileRevertTests(unittest.TestCase):
    def test_a_batch_merge_with_entry_files_reverts_cleanly_after_a_later_batch_and_the_collection(self):
        repo, first = _integrate(self, shared=False)
        done = subprocess.run(["git", "-C", str(repo), "revert", "--no-edit", "-m", "1", first], capture_output=True,
                              text=True, check=False, env=GIT_ENV)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertFalse((repo / "src/batch-a.py").exists())
        self.assertTrue((repo / "src/batch-b.py").exists())
        self.assertIn("ran batch-a", (repo / "docs/TESTLOG.md").read_text(encoding="utf-8"),
                      "the collected record stays; the revert removes the batch, not the history of it")

    def test_the_same_batches_appending_to_the_shared_log_do_not_revert_cleanly(self):
        repo, first = _integrate(self, shared=True)
        done = subprocess.run(["git", "-C", str(repo), "revert", "--no-edit", "-m", "1", first], capture_output=True,
                              text=True, check=False, env=GIT_ENV)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("docs/TESTLOG.md", done.stdout + done.stderr)
        subprocess.run(["git", "-C", str(repo), "revert", "--abort"], capture_output=True, check=False, env=GIT_ENV)

    def test_history_measures_the_difference(self):
        reviews = _temp(self, "gate-reviews-")
        for name in ("batch-a", "batch-b"):
            (reviews / f"{name}.review.json").write_text(json.dumps({"round": 1, "verdict": "approve"}), "utf-8")
        for shared, clean in ((False, True), (True, False)):
            with self.subTest(shared=shared):
                repo, _ = _integrate(self, shared=shared)
                code, report, out = _gate(repo, "--history", "--reviews", str(reviews), "--ref", "integrate")
                self.assertEqual(code, 0, out)
                rows = {row["batch"]: row for row in report["batches"]}  # type: ignore[union-attr]
                self.assertEqual(rows["batch-a"]["revert_clean"], clean)



# Review round 2 (state/backups/program/s2-2026-11-11/ps2-dev-gate.review.json, round 2): each test below passed
# wrongly, or failed, on cb94a21.


def _merge_main_with(repo: Path, name: str, text: str) -> None:
    """A branch commit, a new commit on main, then main merged into the branch with ``name`` added in the merge
    commit's own resolution (git merge --no-commit --no-ff main)."""
    _write(repo, "feature.txt", "feature\n")
    _commit(repo, "feat: feature")
    _git(repo, "checkout", "-q", "main")
    _write(repo, "main.txt", "main\n")
    _commit(repo, "feat: main")
    _git(repo, "checkout", "-q", "feature")
    _git(repo, "merge", "-q", "--no-commit", "--no-ff", "main")
    _write(repo, name, text)
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", f"Merge branch 'main' into feature\n\n{TRAILER}\n")


class MergeResolutionSecretTests(unittest.TestCase):
    def test_a_key_added_in_a_merge_commits_own_resolution_is_reported(self):
        repo = _repo(self)
        _merge_main_with(repo, "conf.env", f"KEY={OPENAI}\n")
        for args in ((), ("--base", "base")):
            with self.subTest(base=args or "default"):
                code, report, out = _gate(repo, *args, "--checks", "secrets")
                self.assertEqual(code, 1, out)
                [found] = _violations(report, "secrets")
                self.assertEqual((found["path"], found["line"]), ("conf.env", 1))
                self.assertIn("rewritten", str(found["fix"]))
                self.assertNotIn(OPENAI, out)


def _advice(report: dict[str, object], check: str) -> list[dict[str, object]]:
    return _all(report, "advisories", check)


class BinarySecretTests(unittest.TestCase):
    def test_a_key_in_a_file_git_treats_as_binary_is_reported(self):
        cases = {
            "attribute": [(".gitattributes", b"*.cfg -diff\n"), ("app.cfg", f"OPENAI_API_KEY={OPENAI}\n".encode())],
            "nul byte": [("notes.txt", b"a\0b\n" + f"OPENAI_API_KEY={OPENAI}\n".encode())],
        }
        for name, files in cases.items():
            for committed in (True, False):
                with self.subTest(case=name, committed=committed):
                    repo = _repo(self)
                    for path, data in files:
                        (repo / path).write_bytes(data)
                    if committed:
                        _commit(repo, "chore: config")
                    code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
                    self.assertEqual(code, 1, out)
                    self.assertEqual(_violations(report, "secrets")[0]["path"], files[-1][0])

    def test_a_file_too_large_to_scan_is_an_advisory_that_names_it(self):
        for committed in (True, False):
            with self.subTest(committed=committed):
                repo = _repo(self)
                (repo / "large.txt").write_bytes(b"x" * 2_100_000 + b"\n")
                if committed:
                    _commit(repo, "chore: large")
                code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
                self.assertEqual(code, 0, out)
                self.assertTrue(any(found["path"] == "large.txt" for found in _advice(report, "secrets")), out)


class StatusFileTests(unittest.TestCase):
    def test_a_batch_may_overwrite_or_remove_its_status_file_from_the_base(self):
        repo = _repo(self)
        _write(repo, "docs/status.d/feature.md", "# feature\n\n- open\n")
        _commit(repo, "docs(status): feature")
        _git(repo, "tag", "-f", "base")
        _write(repo, "docs/status.d/feature.md", "# feature\n\n- in review\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only,logs", "--strict-logs")
        self.assertEqual(code, 0, out)
        _commit(repo, "docs(status): in review")
        (repo / "docs/status.d/feature.md").unlink()
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only,logs", "--strict-logs",
                                  "--integrator")
        self.assertEqual(code, 0, out)

    def test_a_log_entry_from_the_base_stays_immutable(self):
        repo = _repo(self)
        _write(repo, "docs/log.d/2026-11-10-feature.decisions.md", "## old\n\n- chose\n")
        _commit(repo, "docs: old entry")
        _git(repo, "tag", "-f", "base")
        (repo / "docs/log.d/2026-11-10-feature.decisions.md").unlink()
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "append_only", "--integrator")[0], 1)


class CollectRoundTwoTests(unittest.TestCase):
    def test_an_entry_that_quotes_another_entrys_marker_does_not_hide_it(self):
        repo = _repo(self)
        quoted = "<!-- collected from docs/log.d/2026-11-11-z.testlog.md -->"
        _write(repo, "docs/log.d/2026-11-11-a.testlog.md", f"## a\n\n{quoted}\n- a quotes it\n")
        _write(repo, "docs/log.d/2026-11-11-z.testlog.md", "## z\n\n- z ran\n")
        _commit(repo, "docs: entries")
        code, report, out = _gate(repo, "--collect", "--integrator")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(report["collected"]), 2, out)  # type: ignore[arg-type]
        log = (repo / "docs/TESTLOG.md").read_text(encoding="utf-8")
        self.assertIn("- z ran", log)
        self.assertEqual(log.splitlines().count(quoted), 1, log)
        code, report, out = _gate(repo, "--collect", "--integrator")
        self.assertEqual((code, report["collected"]), (0, []), out)

    def test_a_marker_named_inside_a_sentence_does_not_count(self):
        repo = _repo(self)
        _write(repo, "docs/log.d/2026-11-11-a.testlog.md",
               "## a\n\n- the marker <!-- collected from docs/log.d/2026-11-11-z.testlog.md --> is written\n")
        _write(repo, "docs/log.d/2026-11-11-z.testlog.md", "## z\n\n- z ran\n")
        _commit(repo, "docs: entries")
        code, report, out = _gate(repo, "--collect", "--integrator")
        self.assertEqual(code, 0, out)
        self.assertIn("- z ran", (repo / "docs/TESTLOG.md").read_text(encoding="utf-8"))

    def test_an_entry_that_is_not_utf8_is_a_usage_error_with_a_message(self):
        repo = _repo(self)
        (repo / "docs/log.d").mkdir(parents=True)
        (repo / "docs/log.d/2026-11-11-feature.testlog.md").write_bytes(b"## x\n\n- \xff\n")
        _commit(repo, "docs: entry")
        code, _, out = _gate(repo, "--collect", "--integrator")
        self.assertEqual(code, 2, out)
        self.assertIn("UTF-8", out)
        self.assertNotIn("Traceback", out)


class StepClauseTests(unittest.TestCase):
    def test_a_negation_in_an_earlier_clause_does_not_excuse_a_mark(self):
        for line in (f"No regressions; {STEP}07 passed", f"No issues, {STEP}08 passed",
                     f"Nothing pending — {STEP}10 passed", f"No blockers: {STEP}11 done",
                     f"Not flaky. {STEP}12 verified", f"No regressions - {STEP}09 passed"):
            with self.subTest(line=line):
                repo = _repo(self)
                _write(repo, "docs/ACCEPT.md", line + "\n")
                self.assertEqual(_gate(repo, "--base", "base", "--checks", "mic")[0], 1)

    def test_a_negation_in_the_marks_own_clause_still_excuses_it(self):
        for line in (f"{STEP}07 not yet passed", f"{STEP}09: pending, not passed", f"Until {STEP}11 passes",
                     f"{STEP}06–12 are not passed"):
            with self.subTest(line=line):
                repo = _repo(self)
                _write(repo, "docs/ACCEPT.md", line + "\n")
                self.assertEqual(_gate(repo, "--base", "base", "--checks", "mic")[0], 0)


class EntryNameRoundTwoTests(unittest.TestCase):
    def test_an_entry_file_with_an_impossible_date_is_advised(self):
        for name in ("2026-99-99-feature.testlog.md", "2026-02-30-feature.decisions.md"):
            with self.subTest(name=name):
                repo = _repo(self)
                _write(repo, f"docs/log.d/{name}", "## x\n")
                code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--advisory-logs")
                self.assertEqual(code, 0, out)
                [advice] = _advice(report, "logs")
                self.assertIn("date", str(advice["message"]))
                self.assertEqual(_gate(repo, "--base", "base", "--checks", "logs", "--strict-logs")[0], 1)

    def test_an_entry_file_named_for_another_batch_is_advised(self):
        repo = _repo(self)
        _write(repo, "docs/log.d/2026-11-11-other.testlog.md", "## x\n")
        _write(repo, "docs/status.d/other.md", "# other\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--strict-logs")
        self.assertEqual(code, 0, out)
        advice = _advice(report, "logs")
        self.assertEqual({found["path"] for found in advice},
                         {"docs/log.d/2026-11-11-other.testlog.md", "docs/status.d/other.md"}, out)
        self.assertTrue(all("feature" in str(found["message"]) for found in advice), out)
        code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--strict-logs", "--integrator")
        self.assertEqual((code, report["advisories"]), (0, []), out)


class PathTests(unittest.TestCase):
    def test_a_path_with_a_space_is_reported_without_gits_trailing_tab(self):
        repo = _repo(self)
        _write(repo, "new name.txt", f"KEY={OPENAI}\n")
        _commit(repo, "chore: spaced")
        code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
        self.assertEqual(code, 1, out)
        self.assertEqual({found["path"] for found in _violations(report, "secrets")}, {"new name.txt"}, out)

    def test_the_header_parser_strips_the_tab(self):
        from voice_os.devgit import _path

        self.assertEqual(_path("+++ b/new name.txt\t"), "new name.txt")
        self.assertEqual(_path('+++ "b/tab\\there"'), "tab\there")


class CommittedModeTests(unittest.TestCase):
    def test_committed_judges_head_alone_and_fails_on_a_violation_the_index_fixes(self):
        repo = _repo(self)
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one, rewritten\n\n- first run\n")
        _commit(repo, "docs: rewrite")
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n\n- first run\n")
        _git(repo, "add", "docs/TESTLOG.md")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "append_only")[0], 0)
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only", "--committed")
        self.assertEqual(code, 1, out)
        self.assertIn("HEAD", str(_violations(report, "append_only")[0]["message"]))

    def test_committed_does_not_judge_what_is_not_committed(self):
        repo = _repo(self)
        _write(repo, "conf.env", f"KEY={OPENAI}\n")
        _write(repo, "docs/ACCEPT.md", f"{STEP}07 passed\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "secrets,mic")[0], 1)
        code, _, out = _gate(repo, "--base", "base", "--checks", "secrets,mic", "--committed")
        self.assertEqual(code, 0, out)

    def test_committed_fails_the_tool_checks_on_a_changed_working_tree(self):
        repo = _repo(self)
        _write(repo, "src/voice_os/ptt.py", "x = 1\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "ruff", "--committed")
        self.assertEqual(code, 1, out)
        self.assertIn("HEAD", str(_violations(report, "ruff")[0]["message"]))

    def test_committed_refuses_a_pending_message_or_fix(self):
        repo = _repo(self)
        message = repo.parent / "MSG"
        message.write_text(f"x\n\n{TRAILER}\n", encoding="utf-8")
        self.assertEqual(_gate(repo, "--base", "base", "--committed", "--message-file", str(message))[0], 2)
        self.assertEqual(_gate(repo, "--base", "base", "--committed", "--fix")[0], 2)


class LogEntryCertificationTests(unittest.TestCase):
    def test_a_whole_suite_run_in_a_testlog_entry_file_at_the_base_certifies_it(self):
        repo = _repo(self)
        _git(repo, "checkout", "-q", "main")
        run_at = _git(repo, "rev-parse", "--short=7", "HEAD")
        _write(repo, "docs/log.d/2026-11-11-integrate.testlog.md",
               f"## gate run at {run_at}\n\n- pytest -q: 12 passed, 0 failed, 0 errors.\n")
        _commit(repo, "docs(testlog): the run")
        _git(repo, "tag", "-f", "base")
        _git(repo, "checkout", "-q", "feature")
        _git(repo, "reset", "-q", "--hard", "base")
        code, report, out = _gate(repo, "--base", "base", "--checks", "base", "--require-certified")
        self.assertEqual(code, 0, out)
        [certification] = [c["detail"] for c in report["checks"] if c["name"] == "base"]  # type: ignore[union-attr]
        self.assertEqual(certification["run_at"], run_at)



# Review round 3 (state/backups/program/s2-2026-11-11/ps2-dev-gate.review.json, round 3): each test below passed
# wrongly on 2de2685.


class MergeThenRemovedSecretTests(unittest.TestCase):
    def test_a_key_added_in_a_merge_resolution_and_removed_later_is_reported(self):
        repo = _repo(self)
        _merge_main_with(repo, "f.txt", f"OPENAI_API_KEY={OPENAI}\n")
        _write(repo, "f.txt", "nothing here\n")
        _commit(repo, "chore: drop the key")
        for args in ((), ("--base", "base")):
            with self.subTest(base=args or "default"):
                code, report, out = _gate(repo, *args, "--checks", "secrets")
                self.assertEqual(code, 1, out)
                [found] = _violations(report, "secrets")
                self.assertEqual(found["path"], "f.txt")
                self.assertIn("rewritten", str(found["fix"]))
                self.assertNotIn(OPENAI, out)


class CommittedUntrackedTests(unittest.TestCase):
    def test_committed_fails_the_tool_checks_when_an_untracked_file_could_be_read(self):
        repo = _repo(self)
        _write(repo, "tests/test_alpha.py", "from helper import VALUE\n\n\ndef test_alpha():\n    assert VALUE\n")
        _commit(repo, "test: alpha uses a helper")
        _write(repo, "tests/helper.py", "VALUE = 1\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "targeted", "--committed")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "targeted")
        self.assertIn("untracked", str(found["message"]))
        self.assertIn("tests/helper.py", str(found["message"]))


class CollectSeparatorTests(unittest.TestCase):
    def test_a_marker_after_another_line_separator_does_not_hide_a_later_entry(self):
        quoted = "<!-- collected from docs/log.d/2026-11-11-z.testlog.md -->"
        for separator in ("\r", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"):
            with self.subTest(separator=repr(separator)):
                repo = _repo(self)
                _write(repo, "docs/log.d/2026-11-11-a.testlog.md", f"## a\n\n- quoting{separator}{quoted}\n")
                _commit(repo, "docs: entry a")
                self.assertEqual(_gate(repo, "--collect", "--integrator")[0], 0)
                _write(repo, "docs/log.d/2026-11-11-z.testlog.md", "## z\n\n- z ran\n")
                _commit(repo, "docs: entry z")
                code, report, out = _gate(repo, "--collect", "--integrator")
                self.assertEqual((code, report["collected"]), (0, ["docs/log.d/2026-11-11-z.testlog.md"]), out)
                self.assertIn("- z ran", (repo / "docs/TESTLOG.md").read_text(encoding="utf-8"))


class StatusOwnerTests(unittest.TestCase):
    def test_changing_another_batchs_status_file_is_advised(self):
        repo = _repo(self)
        _write(repo, "docs/status.d/other.md", "# other\n")
        _write(repo, "docs/status.d/feature.md", "# feature\n")
        _commit(repo, "docs(status): two batches")
        _git(repo, "tag", "-f", "base")
        _write(repo, "docs/status.d/feature.md", "# feature, in review\n")
        for change in ("overwrite", "delete"):
            with self.subTest(change=change):
                if change == "overwrite":
                    _write(repo, "docs/status.d/other.md", "# other, rewritten\n")
                else:
                    (repo / "docs/status.d/other.md").unlink()
                code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--strict-logs")
                self.assertEqual(code, 0, out)
                advice = _advice(report, "logs")
                self.assertEqual([found["path"] for found in advice], ["docs/status.d/other.md"], out)
                self.assertIn("other", str(advice[0]["message"]))
                code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--integrator")
                self.assertEqual((code, report["advisories"]), (0, []), out)


class LargePathWordingTests(unittest.TestCase):
    def test_the_advisory_says_no_version_of_a_large_path_was_scanned(self):
        repo = _repo(self)
        (repo / "big.txt").write_bytes(b"x" * 2_100_000 + b"\n")
        _commit(repo, "chore: big")
        _write(repo, "big.txt", f"KEY={OPENAI}\n")
        _commit(repo, "chore: small")
        code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
        [advice] = [found for found in _advice(report, "secrets") if found["path"] == "big.txt"]
        self.assertIn("no version", str(advice["message"]), out)



# Review round 4 (state/backups/program/s2-2026-11-11/ps2-dev-gate.review.json, round 4, approved with should-fixes):
# each test below passed wrongly on 591028c.


class OctopusMergeSecretTests(unittest.TestCase):
    def test_a_key_added_in_an_octopus_merge_and_removed_later_is_reported(self):
        repo = _repo(self)
        for side in ("b1", "b2"):
            _git(repo, "checkout", "-q", "-b", side, "base")
            _write(repo, f"{side}.txt", f"{side}\n")
            _commit(repo, f"feat: {side}")
        _git(repo, "checkout", "-q", "feature")
        _write(repo, "feature.txt", "feature\n")
        _commit(repo, "feat: feature")
        _git(repo, "merge", "-q", "--no-commit", "--no-ff", "b1", "b2")
        _write(repo, "f.txt", f"OPENAI_API_KEY={OPENAI}\n")
        _git(repo, "add", "f.txt")
        _git(repo, "commit", "-q", "-m", f"Merge branches 'b1' and 'b2' into feature\n\n{TRAILER}\n")
        _write(repo, "f.txt", "nothing here\n")
        _commit(repo, "chore: drop the key")
        for args in ((), ("--base", "base")):
            with self.subTest(base=args or "default"):
                code, report, out = _gate(repo, *args, "--checks", "secrets")
                self.assertEqual(code, 1, out)
                self.assertEqual(_violations(report, "secrets")[0]["path"], "f.txt")
                self.assertNotIn(OPENAI, out)


class CollectCrlfTests(unittest.TestCase):
    def test_a_marker_in_a_crlf_log_still_counts(self):
        repo = _repo(self)
        entry = "docs/log.d/2026-11-11-feature.testlog.md"
        (repo / "docs/TESTLOG.md").write_bytes(b"# Test log\r\n\r\n<!-- collected from " + entry.encode()
                                               + b" -->\r\n## feature\r\n")
        _write(repo, entry, "## feature\n\n- ran\n")
        _commit(repo, "docs: a CRLF log that holds the entry")
        code, report, out = _gate(repo, "--collect", "--integrator")
        self.assertEqual((code, report["collected"]), (0, []), out)


class DetachedStatusTests(unittest.TestCase):
    def test_changing_another_batchs_status_file_on_a_detached_head_is_advised(self):
        repo = _repo(self)
        _write(repo, "docs/status.d/other.md", "# other\n")
        _commit(repo, "docs(status): other")
        _git(repo, "tag", "-f", "base")
        _git(repo, "checkout", "-q", "--detach")
        _write(repo, "docs/status.d/other.md", "# other, rewritten\n")
        _commit(repo, "docs(status): rewrite other")
        code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--committed")
        self.assertEqual(code, 0, out)
        self.assertEqual([found["path"] for found in _advice(report, "logs")], ["docs/status.d/other.md"], out)



# Bringing the branch up to date (main merged into it after 59 commits): the revert check took the merge against its
# first parent and arrived at the old fork point, not the new base. Fails on 8884b48.


class MainMergedInRevertTests(unittest.TestCase):
    def test_a_branch_that_merged_main_reverts_to_the_new_and_the_old_base(self):
        repo = _repo(self)
        _write(repo, "feature.txt", "feature\n")
        _commit(repo, "feat: feature")
        _git(repo, "checkout", "-q", "main")
        _write(repo, "main.txt", "main\n")
        _commit(repo, "feat: main")
        _git(repo, "checkout", "-q", "feature")
        _git(repo, "merge", "-q", "--no-ff", "-m", f"Merge branch 'main' into feature\n\n{TRAILER}\n", "main")
        _write(repo, "later.txt", "later\n")
        _commit(repo, "feat: later")
        for args in ((), ("--base", "base")):
            with self.subTest(base=args or "default"):
                code, report, out = _gate(repo, *args, "--checks", "revert")
                self.assertEqual(code, 0, out)



# Ahmad approved the per-batch entry files (2026-11-11): the logs check enforces by default, and --advisory-logs is
# the explicit opt-out. Fails on e470c09.


class StrictLogsDefaultTests(unittest.TestCase):
    def test_a_batch_that_edits_a_shared_log_fails_by_default(self):
        repo = _repo(self)
        with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
            log.write("\n## two\n\n- second run\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "logs")
        self.assertEqual(code, 1, out)
        self.assertIn("docs/log.d", str(_violations(report, "logs")[0]["fix"]))
        self.assertEqual(_statuses(report)["logs"], "fail")

    def test_advisory_logs_opts_out_and_the_integrator_may_edit(self):
        repo = _repo(self)
        _write(repo, "docs/STATUS.md", "# Status\n\n- rewritten\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--advisory-logs")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(_all(report, "advisories", "logs")), 1, out)
        code, report, out = _gate(repo, "--base", "base", "--checks", "logs", "--integrator")
        self.assertEqual((code, report["advisories"]), (0, []), out)

    def test_strict_and_advisory_logs_together_are_a_usage_error(self):
        repo = _repo(self)
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "logs", "--strict-logs", "--advisory-logs")[0], 2)

    def test_a_badly_named_entry_file_fails_by_default(self):
        repo = _repo(self)
        _write(repo, "docs/log.d/2026-99-99-feature.testlog.md", "## x\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "logs")[0], 1)



# Review round 5 (approved; nits). Each test below passed wrongly, or failed, on af3822a.


class RoundFiveTests(unittest.TestCase):
    def test_a_merge_of_main_whose_revert_does_not_reach_the_base_fails(self):
        repo = _repo(self)
        _git(repo, "checkout", "-q", "main")
        _write(repo, "main.txt", "main\n")
        _commit(repo, "feat: main")
        _git(repo, "tag", "-f", "base")
        _git(repo, "checkout", "-q", "-B", "feature", "base")
        _write(repo, "feature.txt", "feature\n")
        _commit(repo, "feat: feature")
        # A merge of main whose second parent is older than the base: reverted against it, the walk arrives at that
        # older tree, not the base's.
        merge = _git(repo, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-p", "base^", "-m",
                     f"Merge an older main into feature\n\n{TRAILER}\n")
        _git(repo, "reset", "-q", "--hard", merge)
        _write(repo, "later.txt", "later\n")
        _commit(repo, "feat: later")
        code, report, out = _gate(repo, "--base", "base", "--checks", "revert")
        self.assertEqual(code, 1, out)
        self.assertIn("does not give the base's tree", str(_violations(report, "revert")[0]["message"]))

    def test_the_logs_flag_conflict_is_refused_before_collect_or_history(self):
        repo = _repo(self)
        _write(repo, "docs/log.d/2026-11-11-feature.testlog.md", "## feature\n\n- ran\n")
        _commit(repo, "docs: entry")
        head = _git(repo, "rev-parse", "HEAD")
        code, _, out = _gate(repo, "--collect", "--integrator", "--strict-logs", "--advisory-logs")
        self.assertEqual(code, 2, out)
        self.assertIn("contradict", out)
        self.assertEqual(_git(repo, "rev-parse", "HEAD"), head, "nothing collected")
        reviews = _temp(self, "gate-reviews-")
        code, _, out = _gate(repo, "--history", "--reviews", str(reviews), "--strict-logs", "--advisory-logs")
        self.assertEqual(code, 2, out)


if __name__ == "__main__":
    unittest.main()
