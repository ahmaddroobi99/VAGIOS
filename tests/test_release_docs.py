"""The release documents agree with the code (batch docs-and-release-hygiene, 2026-11-22).

- detailed-b NFR-010: one version string (pyproject.toml and voice_os.__version__) and a CHANGELOG.md whose only version
  is that one, newest section first, with an "Upgrading" section that names each persisted format at the number the
  code has now.
- next-steps DL-4 and I-5: README "Run" has "Prerequisites" (every tool and model ``./voice-os check`` checks) and
  "Supported desktop" (X11; Wayland is not supported, and why), and so does USER_GUIDE "1. Start"; README holds no
  test counts, which go stale, and points at the test logs instead.
- aios-spec AIOS-L4: a runbook in docs/runbooks/ for every failure ``./voice-os check`` reports (each branch of
  ``__main__._check`` that sets the exit code to 1), and for a Bridge that is not paired and a model chain with no
  ready model, each quoting the code's own words.
- next-steps E-3: the Bridge add-on's content script runs in the top frame only, and docs/KNOWN_LIMITS.md says so.
- detailed-b DEL-10, p7-p8 DEL-P8, base REQ-DONE-2: KNOWN_LIMITS names its base and links the final traceability;
  the Phase 8 risk register has a likelihood, an impact, a mitigation and an owner per risk; the hardware checklist
  has the live sheet-resume procedure, still pending.

Files are only read: nothing is installed, imported from voice_os or run.
"""

from __future__ import annotations

import ast
import json
import re
import tomllib
import unittest
from pathlib import Path

from tests.test_traceability_refs import citations, missing

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
GUIDE = ROOT / "docs" / "USER_GUIDE.md"
CHANGELOG = ROOT / "CHANGELOG.md"
RUNBOOKS = ROOT / "docs" / "runbooks"
LIMITS = ROOT / "docs" / "KNOWN_LIMITS.md"
RISKS = ROOT / "docs" / "PHASE8_RISK_REGISTER.md"
CHECKLIST = ROOT / "docs" / "HARDWARE_ACCEPTANCE_CHECKLIST.md"
MAIN = ROOT / "src" / "voice_os" / "__main__.py"
MANIFEST = ROOT / "browser-extension" / "voice-os-bridge" / "manifest.json"

# The release base these documents describe: integrate/finish-2026-11-22.
BASE = "250b2449"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """The body under a markdown heading line (exactly ``heading``) up to the next heading of the same or a higher
    level; empty when the heading is not there."""
    level = len(heading) - len(heading.lstrip("#"))
    lines = text.splitlines()
    try:
        start = lines.index(heading)
    except ValueError:
        return ""
    body: list[str] = []
    for line in lines[start + 1:]:
        mark = re.match(r"^(#+) ", line)
        if mark and len(mark.group(1)) <= level:
            break
        body.append(line)
    return "\n".join(body)


def assigned(path: Path, name: str) -> object:
    """The literal a module assigns to ``name`` at its top level."""
    for node in ast.parse(read(path)).body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name
                                                for target in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{path.relative_to(ROOT)} assigns no {name}")


def package_version() -> str:
    return str(assigned(ROOT / "src" / "voice_os" / "__init__.py", "__version__"))


def check_function() -> ast.FunctionDef:
    for node in ast.parse(read(MAIN)).body:
        if isinstance(node, ast.FunctionDef) and node.name == "_check":
            return node
    raise AssertionError("src/voice_os/__main__.py has no _check")


def checked_tools() -> tuple[str, ...]:
    """The programs ``_check`` looks up on PATH (its ``for tool in (...)`` loop)."""
    for node in ast.walk(check_function()):
        if isinstance(node, ast.For) and isinstance(node.target, ast.Name) and node.target.id == "tool":
            return tuple(ast.literal_eval(node.iter))
    raise AssertionError("_check no longer loops over its tools")


def failure_branches() -> int:
    """How many places in ``_check`` turn the exit code to 1 (``ok = False``)."""
    return sum(1 for node in ast.walk(check_function()) if isinstance(node, ast.Assign)
               and any(isinstance(target, ast.Name) and target.id == "ok" for target in node.targets)
               and isinstance(node.value, ast.Constant) and node.value.value is False)


class VersionTests(unittest.TestCase):
    def test_pyproject_version_matches_voice_os_version(self) -> None:
        project = tomllib.loads(read(ROOT / "pyproject.toml"))["project"]
        self.assertEqual(project["version"], package_version())


# Each persisted format ADR-0009 names: the file, where its number is set, the name of that number.
FORMATS = {
    "state/tasks.sqlite3": ("src/voice_os/taskstore.py", "SCHEMA", "schema"),
    "state/context.sqlite3": ("src/voice_os/contextstore.py", "SCHEMA", "schema"),
    "state/autopilot.json": ("src/voice_os/autopilot.py", "FORMAT", "format"),
    "state/schedules.json": ("src/voice_os/schedules.py", "FORMAT", "format"),
    "stored action specs": ("src/voice_os/contracts.py", "SPEC_FORMAT", "format"),
}


class ChangelogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = read(CHANGELOG)

    def test_changelog_names_the_current_version_and_has_an_upgrading_section(self) -> None:
        versions = re.findall(r"^## \[?(\d+\.\d+\.\d+)\]?", self.text, flags=re.MULTILINE)
        self.assertEqual(versions, [package_version()], "the changelog's one version is the code's version")
        first = re.search(r"^## .*$", self.text, flags=re.MULTILINE)
        assert first is not None
        self.assertIn(package_version(), first.group(0), "the version is the newest section")
        upgrading = section(self.text, "## Upgrading")
        self.assertTrue(upgrading, "an Upgrading section")
        self.assertIn("in place", upgrading)
        for name, (path, constant, word) in FORMATS.items():
            number = assigned(ROOT / path, constant)
            with self.subTest(name):
                self.assertIn(name, upgrading)
                self.assertRegex(upgrading, rf"{re.escape(name)}[^\n]*\b{word} {number}\b",
                                 f"the Upgrading line for {name} says {word} {number}, as {path} does")

    def test_sections_are_newest_first(self) -> None:
        dates = re.findall(r"^## .*?(\d{4}-\d{2}-\d{2})", self.text, flags=re.MULTILINE)
        self.assertGreater(len(dates), 5)
        self.assertEqual(dates, sorted(dates, reverse=True))


class ReadmeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.readme = read(README)
        self.run = section(self.readme, "## Run")

    def test_readme_has_prerequisites_and_supported_desktop(self) -> None:
        prerequisites = section(self.run, "### Prerequisites")
        desktop = section(self.run, "### Supported desktop")
        self.assertTrue(prerequisites, 'README "Run" has a "Prerequisites" part')
        self.assertTrue(desktop, 'README "Run" has a "Supported desktop" part')
        for tool in checked_tools():
            with self.subTest(tool=tool):
                self.assertRegex(prerequisites, rf"`{re.escape(tool)}`")
        for model in ("vosk-model-small-en-us-0.15", "vosk-model-en-us-0.22-lgraph"):
            self.assertIn(model, prerequisites)
            self.assertIn(model, read(ROOT / "src" / "voice_os" / "paths.py"))
        for words in (".venv", "./voice-os check", "GTK", "pyatspi"):
            self.assertIn(words, prerequisites)
        for words in ("X11", "Xfce", "Wayland", "xdotool", "wmctrl", "xprop"):
            self.assertIn(words, desktop)

    def test_the_user_guide_start_says_the_supported_desktop(self) -> None:
        start = section(read(GUIDE), "## 1. Start")
        desktop = section(start, "### Supported desktop")
        self.assertTrue(desktop, 'USER_GUIDE "1. Start" has a "Supported desktop" part')
        for words in ("X11", "Wayland", "xdotool", "wmctrl", "xprop", "./voice-os check"):
            self.assertIn(words, desktop)

    def test_the_readme_keeps_no_test_counts_and_points_at_the_test_logs(self) -> None:
        self.assertNotRegex(self.readme, r"\b\d[\d,]* passed\b", "counts go stale: the test logs hold them")
        checks = section(self.readme, "## Configure, disable, update, and uninstall")
        self.assertIn("docs/TESTLOG.md", checks)
        self.assertIn("docs/log.d/", checks)

    def test_run_configure_disable_and_uninstall_are_there(self) -> None:
        """AGENTS.md section 7: the README says how to run, configure, disable and uninstall."""
        checks = section(self.readme, "## Configure, disable, update, and uninstall")
        for words in ("./voice-os", "config/approved-roots.txt", "Disable", "Quit Layla", "./voice-os uninstall"):
            self.assertIn(words, self.run + checks)
        # The controls are named as the screen shows them (panel.py's labels; W5-E D6, 2026-11-27).
        panel = read(ROOT / "src" / "voice_os" / "panel.py")
        for label in ("Quit Layla", "Start Layla when I log in", "Open this window when Layla starts"):
            with self.subTest(label=label):
                self.assertIn(f'label="{label}"', panel)
                self.assertIn(label, checks)
        self.assertNotIn("Quit Voice OS", self.readme)


# The failures ./voice-os check reports (exit code 1), each with the words _check prints and the runbook for it.
CHECK_FAILURES = {
    "Command model: missing at": "speech-model-missing.md",
    "Speech model: missing. Download requires explicit approval.": "speech-model-missing.md",
    "MISSING": "tool-missing.md",
    "Microphone: none listed": "no-microphone.md",
    "GTK: MISSING": "tool-missing.md",
    # The seventh failure (2026-11-27, W5-A first-run): the package that reads the speech models.
    "Speech recognizer (vosk): MISSING. Run: .venv/bin/pip install -r requirements.txt":
        "speech-recognizer-missing.md",
}
# What else check and the Bridge report that leaves a feature unusable, with the code that says it. The two host lines
# are the sixth failure of check (exit code 1): its words come from sysinfo.host_lines ("Tier: none (<reason>)"), not
# from _check's own source.
OTHER_FAILURES = {
    "the CPU model could not be read": ("src/voice_os/sysinfo.py", "host-not-read.md"),
    "the memory total could not be read": ("src/voice_os/sysinfo.py", "host-not-read.md"),
    "not paired yet": ("src/voice_os/__main__.py", "bridge-not-paired.md"),
    "No model is configured.": ("src/voice_os/llm.py", "model-chain-empty.md"),
    "No model is ready.": ("src/voice_os/llm.py", "model-chain-empty.md"),
    "The local model server is not running. Start Ollama first.": ("src/voice_os/models.py", "model-chain-empty.md"),
    "No local chat model is installed.": ("src/voice_os/models.py", "model-chain-empty.md"),
}
# Ubuntu packages that provide each program _check looks for (dpkg -S on this machine, 2026-11-22, again 2026-11-23;
# `import` is in imagemagick-7.q16, which the imagemagick package installs).
PACKAGES = {"arecord": "alsa-utils", "xdotool": "xdotool", "tesseract": "tesseract-ocr", "xclip": "xclip",
            "espeak": "espeak", "firefox": "firefox", "import": "imagemagick"}


class RunbookTests(unittest.TestCase):
    def runbook(self, name: str) -> str:
        path = RUNBOOKS / name
        self.assertTrue(path.is_file(), f"docs/runbooks/{name}")
        return read(path)

    def test_every_check_failure_has_a_runbook(self) -> None:
        source = ast.get_source_segment(read(MAIN), check_function()) or ""
        self.assertEqual(failure_branches(), 7, "a new failure in _check needs its runbook here and in docs/runbooks")
        self.assertIn("host.tier is None", source, "the sixth failure: no host tier (OTHER_FAILURES has its words)")
        for words, name in CHECK_FAILURES.items():
            with self.subTest(words):
                self.assertIn(words, source)
                self.assertIn(words, self.runbook(name))

    def test_the_bridge_and_the_model_chain_have_runbooks(self) -> None:
        for words, (path, name) in OTHER_FAILURES.items():
            with self.subTest(words):
                self.assertIn(words, read(ROOT / path))
                self.assertIn(words, self.runbook(name))

    def test_every_tool_is_named_with_its_package(self) -> None:
        page = self.runbook("tool-missing.md")
        self.assertEqual(set(checked_tools()), set(PACKAGES), "a tool _check looks for has no package here")
        for tool, package in PACKAGES.items():
            with self.subTest(tool):
                self.assertRegex(page, rf"`{re.escape(tool)}`[^\n]*`{re.escape(package)}`")

    def test_each_runbook_has_symptom_cause_fix_and_confirm_and_the_index_lists_it(self) -> None:
        index = self.runbook("README.md")
        names = sorted({*CHECK_FAILURES.values(), *(name for _path, name in OTHER_FAILURES.values())})
        for name in names:
            with self.subTest(name):
                page = self.runbook(name)
                for heading in ("## Symptom", "## Cause", "## Fix", "## Confirm"):
                    self.assertIn(heading, page)
                self.assertIn(f"({name})", index)
        self.assertEqual(sorted(path.name for path in RUNBOOKS.glob("*.md") if path.name != "README.md"), names)

    def test_an_install_in_a_runbook_waits_for_ahmads_word(self) -> None:
        for path in RUNBOOKS.glob("*.md"):
            text = read(path)
            if re.search(r"\b(apt|apt-get|pip|snap|ollama pull)\b", text):
                with self.subTest(path.name):
                    self.assertIn("Ahmad's word", text, "AGENTS.md section 3: an install is a gate")


class BridgeFrameTests(unittest.TestCase):
    def test_the_bridge_manifest_reads_the_top_frame_only_and_known_limits_says_so(self) -> None:
        manifest = json.loads(read(MANIFEST))
        scripts = manifest["content_scripts"]
        self.assertTrue(scripts)
        for script in scripts:
            self.assertFalse(script.get("all_frames", False), "a content script in every frame")
            self.assertFalse(script.get("match_about_blank", False))
        limits = read(LIMITS)
        paragraph = next((block for block in limits.split("\n\n") if "iframe" in block), "")
        self.assertIn("top frame", paragraph)
        self.assertIn("manifest.json", paragraph)
        self.assertIn("all_frames", paragraph)


class KnownLimitsTests(unittest.TestCase):
    def test_known_limits_names_its_base_and_links_the_final_traceability(self) -> None:
        head = "\n".join(read(LIMITS).splitlines()[:12])
        self.assertIn(BASE, head)
        self.assertIn("aios/FINAL_REQUIREMENTS_TRACEABILITY.md", head)


class RiskRegisterTests(unittest.TestCase):
    def test_every_risk_has_likelihood_impact_mitigation_and_owner(self) -> None:
        text = read(RISKS)
        rows = [line for line in text.splitlines() if line.startswith("| P8-R")]
        self.assertGreaterEqual(len(rows), 8)
        header = next(line for line in text.splitlines() if line.startswith("| id |"))
        columns = [cell.strip() for cell in header.strip("|").split("|")]
        self.assertEqual(columns, ["id", "risk", "from", "likelihood", "impact", "mitigation", "owner"])
        for row in rows:
            cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
            with self.subTest(cells[0]):
                self.assertEqual(len(cells), len(columns))
                self.assertTrue(all(cells), "no empty cell")
                self.assertIn(cells[3], {"low", "medium", "high"})
                self.assertIn(cells[4], {"low", "medium", "high"})


class ChecklistTests(unittest.TestCase):
    def test_the_sheet_resume_procedure_is_listed_and_pending(self) -> None:
        text = read(CHECKLIST)
        item = section(text, "### HW-2.12 Next field, a named sheet, and resume after a restart")
        self.assertTrue(item, "the HW-2.12 item")
        for words in ("./voice-os listen", "next field", "sheet budget", "resume sheet budget", "MANUAL-PENDING"):
            self.assertIn(words, item)
        self.assertRegex(text, r"\| HW-2\.12 \|[^\n]*\| pending \(not run\) \|")


class CitationTests(unittest.TestCase):
    def test_every_test_the_release_documents_cite_exists(self) -> None:
        documents = [CHANGELOG, LIMITS, RISKS, *sorted(RUNBOOKS.glob("*.md"))]
        cited = [citation for path in documents for line in read(path).splitlines() for citation in citations(line)]
        self.assertGreater(len(cited), 0)
        self.assertEqual([str(citation) for citation in missing(cited)], [])


if __name__ == "__main__":
    unittest.main()
