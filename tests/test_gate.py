"""scripts/gate.py, the development gate (docs/process/PS2_WORKFLOW.md): the control-invariant layer every agent runs
before a commit. Each test builds a throwaway git repository, makes a change, runs the gate as an agent would and
checks what it reports: its exit code and the violations in its --json output, each with the fix it names.

Strings the gate itself looks for (a key-shaped value, an acceptance step marked passed) are put together at run time
so that this file holds none of them.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "gate.py"
TRAILER = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
GIT_CHECKS = "append_only,categories,commits,revert,secrets,mic,size"

REPORT = '''CATEGORIES = {
    "unit": """alpha size_budget""",
    "integration": """beta""",
}
'''
BUDGET = '''BUDGET = {"ptt.py": 12, "autopilot.py": 10}
'''


def _git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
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


def _repo() -> Path:
    repo = Path(tempfile.mkdtemp(prefix="gate-test-"))
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "gate@example.invalid")
    _git(repo, "config", "user.name", "Gate Test")
    _git(repo, "config", "commit.gpgsign", "false")
    _write(repo, "docs/DECISIONS.md", "# Decisions\n\n## one\n\n- first decision\n")
    _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n\n- first run\n")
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
    lock = repo.parent / f"{repo.name}.lock"
    command = [sys.executable, str(GATE), "--repo", str(repo), "--lock", str(lock), "--json", *args]
    done = subprocess.run(command, capture_output=True, text=True, check=False, timeout=300,
                          env={**os.environ, "GIT_CONFIG_NOSYSTEM": "1"})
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
    def test_an_appended_entry_with_the_trailer_passes_every_check(self):
        repo = _repo()
        with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
            log.write("\n## two\n\n- second run\n")
        _commit(repo, "docs(testlog): second run")
        code, report, out = _gate(repo, "--base", "base", "--checks", GIT_CHECKS)
        self.assertEqual(code, 0, out)
        self.assertTrue(report["ok"])
        self.assertEqual(report["violations"], [])
        statuses = {check["name"]: check["status"] for check in report["checks"]}  # type: ignore[union-attr]
        self.assertEqual(set(statuses.values()), {"pass"}, statuses)

    def test_the_checks_not_asked_for_are_reported_as_not_run_not_as_passed(self):
        repo = _repo()
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 0, out)
        self.assertIn("secrets", report["not_run"])  # type: ignore[operator]
        self.assertNotIn("secrets", [check["name"] for check in report["checks"]])  # type: ignore[union-attr]

    def test_an_unknown_check_or_base_is_a_usage_error(self):
        repo = _repo()
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "nonsense")[0], 2)
        self.assertEqual(_gate(repo, "--base", "no-such-ref", "--checks", "append_only")[0], 2)

    def test_without_json_each_violation_is_printed_with_its_fix(self):
        repo = _repo()
        _write(repo, "docs/DECISIONS.md", "# Decisions\n\n## one\n\n- a rewritten decision\n")
        lock = repo.parent / f"{repo.name}.lock"
        done = subprocess.run([sys.executable, str(GATE), "--repo", str(repo), "--lock", str(lock), "--base", "base",
                               "--checks", "append_only"], capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 1)
        self.assertIn("docs/DECISIONS.md:5", done.stdout)
        self.assertIn("append", done.stdout)


class BaseCertificationTests(unittest.TestCase):
    def test_a_green_whole_run_recorded_for_the_base_or_before_a_docs_only_commit_certifies_it(self):
        repo = _repo()
        _git(repo, "checkout", "-q", "main")
        run_at = _git(repo, "rev-parse", "--short=7", "HEAD")
        with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
            log.write(f"\n## gate run at {run_at}\n\n- pytest -q: 12 passed, 0 failed, 0 errors.\n")
        _commit(repo, "docs(testlog): the run")
        _git(repo, "tag", "-f", "base")
        _git(repo, "checkout", "-q", "feature")
        _git(repo, "reset", "-q", "--hard", "base")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 0, out)
        certification = report["base_certification"]
        self.assertTrue(certification["certified"], certification)  # type: ignore[index]
        self.assertEqual(certification["run_at"], run_at)  # type: ignore[index]

    def test_a_targeted_run_or_a_failing_one_does_not_certify(self):
        repo = _repo()
        _git(repo, "checkout", "-q", "main")
        run_at = _git(repo, "rev-parse", "--short=7", "HEAD")
        with (repo / "docs/TESTLOG.md").open("a", encoding="utf-8") as log:
            log.write(f"\n## run at {run_at}\n\n- pytest tests/test_alpha.py: 3 passed, 0 failed.\n"
                      "- whole suite: 9 passed, 10 failed.\n")
        _commit(repo, "docs(testlog): the run")
        _git(repo, "tag", "-f", "base")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 0, out)
        self.assertFalse(report["base_certification"]["certified"])  # type: ignore[index]


class AppendOnlyTests(unittest.TestCase):
    def test_an_edited_line_is_reported_with_its_number_and_the_fix(self):
        repo = _repo()
        _write(repo, "docs/DECISIONS.md", "# Decisions\n\n## one\n\n- a rewritten decision\n\n## two\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "append_only")
        self.assertEqual(found["path"], "docs/DECISIONS.md")
        self.assertEqual(found["line"], 5)
        self.assertIn("append", str(found["fix"]))

    def test_a_removed_line_is_a_violation(self):
        repo = _repo()
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## one\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "append_only")
        self.assertEqual(found["path"], "docs/TESTLOG.md")
        self.assertEqual(found["line"], 4)

    def test_an_entry_inserted_above_the_end_is_a_violation(self):
        repo = _repo()
        _write(repo, "docs/TESTLOG.md", "# Test log\n\n## zero\n\n## one\n\n- first run\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "append_only")
        self.assertEqual(code, 1, out)
        self.assertEqual(_violations(report, "append_only")[0]["line"], 3)

    def test_the_base_decides_what_counts_as_already_there(self):
        repo = _repo()
        _write(repo, "docs/DECISIONS.md", "# Decisions\n\n## one\n\n- a rewritten decision\n")
        edited = _commit(repo, "docs: rewrite")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "append_only")[0], 1)
        code, _, out = _gate(repo, "--base", edited, "--checks", "append_only")
        self.assertEqual(code, 0, out)

    def test_fix_never_rewrites_an_append_only_file(self):
        repo = _repo()
        changed = "# Decisions\n\n## one\n\n- a rewritten decision\n"
        _write(repo, "docs/DECISIONS.md", changed)
        code, _, out = _gate(repo, "--base", "base", "--checks", "append_only", "--fix")
        self.assertEqual(code, 1, out)
        self.assertEqual((repo / "docs/DECISIONS.md").read_text(encoding="utf-8"), changed)


class CategoryTests(unittest.TestCase):
    def test_a_new_test_file_in_no_category_is_reported(self):
        repo = _repo()
        _write(repo, "tests/test_gamma.py", "def test_gamma():\n    assert True\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "categories")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "categories")
        self.assertEqual(found["path"], "tests/test_gamma.py")
        self.assertIn("scripts/test_report.py", str(found["fix"]))
        self.assertIn("gamma", str(found["fix"]))

    def test_a_file_in_two_categories_is_reported(self):
        repo = _repo()
        _write(repo, "scripts/test_report.py", REPORT.replace('"""beta"""', '"""beta alpha"""'))
        code, report, out = _gate(repo, "--base", "base", "--checks", "categories")
        self.assertEqual(code, 1, out)
        self.assertIn("alpha", str(_violations(report, "categories")[0]["message"]))

    def test_categorized_new_file_passes(self):
        repo = _repo()
        _write(repo, "tests/test_gamma.py", "def test_gamma():\n    assert True\n")
        _write(repo, "scripts/test_report.py", REPORT.replace('"""beta"""', '"""beta gamma"""'))
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "categories")[0], 0)


class CommitMessageTests(unittest.TestCase):
    def test_a_commit_without_the_trailer_is_named(self):
        repo = _repo()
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
        repo = _repo()
        message = repo.parent / f"{repo.name}.msg"
        message.write_text("feat: thing\n", encoding="utf-8")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "commits", "--message-file", str(message))[0], 1)
        message.write_text(f"feat: thing\n\n{TRAILER}\n", encoding="utf-8")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "commits", "--message-file", str(message))[0], 0)


class RevertTests(unittest.TestCase):
    def test_a_linear_branch_reverts_back_to_the_base(self):
        repo = _repo()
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
        repo = _repo()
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
        repo = _repo()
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
        repo = _repo()
        key = "AKIA" + "Q" * 16
        _write(repo, "src/voice_os/conf.py", f"first = 1\nREGION = 'x'\nvalue = '{key}'\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "secrets")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "secrets")
        self.assertEqual((found["path"], found["line"]), ("src/voice_os/conf.py", 3))
        self.assertNotIn(key, out, "the gate must not print the secret it found")

    def test_code_that_only_names_a_token_is_not_a_secret(self):
        repo = _repo()
        _write(repo, "src/voice_os/conf.py", "token = CancelToken()\npassword_field = form.password\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "secrets")[0], 0)

    def test_a_key_already_in_the_base_is_not_reported_again(self):
        repo = _repo()
        _write(repo, "old.txt", "sk-" + "a" * 30 + "\n")
        _commit(repo, "chore: old")
        _git(repo, "tag", "-f", "base")
        _write(repo, "old.txt", "sk-" + "a" * 30 + "\nmore\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "secrets")[0], 0)


class AcceptanceMarkTests(unittest.TestCase):
    def test_a_microphone_step_marked_passed_is_reported(self):
        repo = _repo()
        _write(repo, "docs/ACCEPT.md", "| MIC-" + "09 | Approve a risky step | **PASS** |\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "mic")
        self.assertEqual(code, 1, out)
        self.assertEqual(_violations(report, "mic")[0]["path"], "docs/ACCEPT.md")

    def test_a_range_marked_passed_is_reported(self):
        repo = _repo()
        _write(repo, "docs/ACCEPT.md", "MIC-" + "01–12 passed today.\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "mic")[0], 1)

    def test_pending_and_other_steps_are_not_reported(self):
        repo = _repo()
        _write(repo, "docs/ACCEPT.md", "MIC-" + "06–12 remain MANUAL-PENDING.\nMIC-" + "03 passed.\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "mic")[0], 0)


class SizeTests(unittest.TestCase):
    def test_growth_past_the_size_at_the_base_is_reported_with_the_numbers(self):
        repo = _repo()
        with (repo / "src/voice_os/ptt.py").open("a", encoding="utf-8") as source:
            source.write("extra = 1\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "size")
        self.assertEqual(code, 1, out)
        [found] = _violations(report, "size")
        self.assertIn("ptt.py is 11 lines; budget 10", str(found["message"]))

    def test_the_test_budget_caps_a_file_that_was_already_over_it(self):
        repo = _repo()
        _write(repo, "src/voice_os/autopilot.py", "".join(f"y{n} = {n}\n" for n in range(12)))
        _commit(repo, "feat: over the budget at the base")
        _git(repo, "tag", "-f", "base")
        _write(repo, "src/voice_os/autopilot.py", "".join(f"y{n} = {n}\n" for n in range(11)))
        code, report, out = _gate(repo, "--base", "base", "--checks", "size")
        self.assertEqual(code, 1, out)
        self.assertIn("autopilot.py is 11 lines; budget 10", str(_violations(report, "size")[0]["message"]))

    def test_shrinking_passes(self):
        repo = _repo()
        _write(repo, "src/voice_os/ptt.py", "x = 1\n")
        self.assertEqual(_gate(repo, "--base", "base", "--checks", "size")[0], 0)


class ToolCheckTests(unittest.TestCase):
    def test_fix_applies_ruffs_safe_fixes_and_then_passes(self):
        repo = _repo()
        _write(repo, "src/voice_os/extra.py", "import os\n\nvalue = 1\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "ruff")
        self.assertEqual(code, 1, out)
        self.assertEqual(_violations(report, "ruff")[0]["path"], "src/voice_os/extra.py")
        code, report, out = _gate(repo, "--base", "base", "--checks", "ruff", "--fix")
        self.assertEqual(code, 0, out)
        self.assertIn("ruff", report["fixed"])  # type: ignore[operator]
        self.assertNotIn("import os", (repo / "src/voice_os/extra.py").read_text(encoding="utf-8"))

    def test_a_mypy_error_is_reported_with_its_place(self):
        repo = _repo()
        _write(repo, "src/voice_os/__init__.py", "")
        _write(repo, "src/voice_os/typed.py", "def f(x: int) -> str:\n    return x\n")
        code, report, out = _gate(repo, "--base", "base", "--checks", "mypy")
        self.assertEqual(code, 1, out)
        found = [v for v in _violations(report, "mypy") if v["path"] == "src/voice_os/typed.py"]
        self.assertEqual(found[0]["line"], 2, out)

    def test_targeted_runs_only_the_tests_that_import_a_changed_module(self):
        repo = _repo()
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
        repo = _repo()
        reviews = Path(tempfile.mkdtemp(prefix="gate-reviews-"))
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


if __name__ == "__main__":
    unittest.main()
