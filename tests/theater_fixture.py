"""Shared fixture for the Theater tests: three hand-made DesignSnapshots of this repository (tests/fixtures/theater/),
copied into a state folder under the test's temporary directory, and a scratch git repository with hostile file text.

The snapshots' project root does not exist, so the editor scenes use lines synthesised from the design; the scratch
repository is the case where excerpts come from ``git show`` (git runs for real, on files the test made)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "theater" / "os-fixture"
SLUG = "os-fixture"
NEWEST = "0733483fbee00ea58eff3578734723e01eea60e0"
OLDEST = "508143d0d07bd9e6ee932f5059b449581cd9bf39"
HOSTILE = '</script><script>alert("x")</script><img src=x onerror=alert(1)> & \u2028 end'

# Well-known brands, companies, products and people the fictional parts must never name (word match, any case).
BRANDS = ("google", "alphabet", "apple", "microsoft", "amazon", "meta platforms", "facebook", "instagram", "netflix",
          "slack", "github", "gitlab", "bitbucket", "jira", "confluence", "atlassian", "notion", "figma", "zoom",
          "microsoft teams", "visual studio", "vs code", "vscode", "chrome", "chromium", "firefox", "mozilla", "safari",
          "macos", "ubuntu", "android", "intel", "nvidia", "tesla", "spacex", "ibm", "oracle", "salesforce",
          "openai", "chatgpt", "anthropic", "claude", "gemini", "copilot", "jetbrains", "intellij", "pycharm",
          "sublime text", "xcode", "docker", "kubernetes", "aws", "azure", "twitter", "linkedin", "discord", "dropbox",
          "trello", "asana", "vercel", "netlify", "stripe", "shopify", "samsung", "sony", "nintendo", "siemens", "bosch",
          "toyota", "honda", "boeing", "palantir", "uber", "airbnb", "spotify", "adobe", "photoshop", "xfce", "gnome",
          "mousepad", "elon musk", "bill gates", "steve jobs", "tim cook", "satya nadella", "sundar pichai",
          "mark zuckerberg", "jeff bezos")


def make_state(root: Path, project_root: str | None = None) -> Path:
    """A state folder holding the fixture under studio/<SLUG>/ (the project root replaced when given)."""
    state = root / "state"
    target = state / "studio" / SLUG
    target.mkdir(parents=True)
    for source in FIXTURE.glob("*.json"):
        if project_root is None:
            shutil.copy(source, target / source.name)
            continue
        data = json.loads(source.read_text(encoding="utf-8"))
        data["project"]["root"] = project_root
        (target / source.name).write_text(json.dumps(data), encoding="utf-8")
    return state


def scratch_repo(root: Path) -> tuple[Path, str]:
    """A git repository with src/voice_os/runtime.py holding hostile text; returns (path, commit)."""
    repo = root / "repo"
    (repo / "src" / "voice_os").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "src" / "voice_os" / "runtime.py").write_text(
        f'"""Runtime: {HOSTILE}"""\n\n\ndef plan(words: str) -> str:\n    return words\n\n\n'
        'def command_task(words: str) -> str:\n    return plan(words)\n', encoding="utf-8")
    (repo / "tests" / "test_runtime.py").write_text("def test_plan() -> None:\n    assert True\n", encoding="utf-8")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run([*git, "add", "src", "tests"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "feat: first plan"], check=True)
    commit = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    return repo, commit


def repo_snapshot(root: Path, repo: Path, commit: str) -> Path:
    """A one-version snapshot of the scratch repository (focus: its runtime module)."""
    data = json.loads((FIXTURE / f"{NEWEST}.json").read_text(encoding="utf-8"))
    data["project"] = {"name": "Scratch", "slug": "scratch", "root": str(repo)}
    data["version"].update({"commit": commit, "short": commit[:7], "index": 0, "of": 1})
    data["modules"] = [module for module in data["modules"] if module["id"] == "voice_os.runtime"]
    data["components"] = [item for item in data["components"] if item["id"] in ("voice_os.runtime", "tests")]
    path = root / "snapshot.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path
