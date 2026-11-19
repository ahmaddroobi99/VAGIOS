"""Fixture projects for the studio tests (tests/test_studio*.py): files written under a test's tmp_path, and a git
history made there with a fixed identity and dates, HOME pointed at tmp_path so no user configuration is read."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

EVIL = 'Evil <script>alert(1)</script> & "quotes" \x01 ]]> </svg>'

PROJECT = {
    "pyproject.toml": '[project]\nname = "demo"\ndependencies = ["requests==2.31.0"]\n\n'
                      '[project.scripts]\ndemo = "demo.cli:main"\n',
    "src/demo/__init__.py": '"""Demo package."""\n',
    "src/demo/cli.py": '"""Command line of the demo."""\nfrom demo import core\nfrom demo.store import Store\n\n\n'
                       'def main() -> int:\n    store = Store()\n    core.run(store)\n    return 0\n\n\n'
                       'if __name__ == "__main__":\n    main()\n',
    "src/demo/core.py": '"""Core logic."""\nfrom demo import util\nfrom demo.store import Store\n\n\n'
                        'def run(store: Store) -> None:\n    store.save(util.clean("x"))\n',
    "src/demo/store.py": '"""Storage."""\nfrom dataclasses import dataclass\n\n\nclass Base:\n'
                         '    def save(self, value: str) -> None:\n        self.flush()\n\n'
                         '    def flush(self) -> None:\n        pass\n\n\n@dataclass\nclass Store(Base):\n'
                         '    path: str = ""\n\n    def load(self) -> str:\n        return self.path\n',
    "src/demo/util.py": f'"""{EVIL}"""\n\n\nclass Weird:\n    """{EVIL}"""\n\n\n'
                        'def clean(text: str) -> str:\n    from demo import cycle_b\n    return text.strip()\n',
    "src/demo/cycle_a.py": "from demo import cycle_b\n",
    "src/demo/cycle_b.py": "from demo import cycle_a\n",
    "web/app.js": "import { helper } from './helper.js';\nconst _ = require('lodash');\n",
    "web/helper.js": "export function helper() { return 1; }\n",
    "web/index.html": "<!doctype html><title>demo</title>\n",
    "web/app.css": "body { color: red; }\n",
    "scripts/tool.py": 'from demo.core import run\n\nif __name__ == "__main__":\n    run(None)\n',
    "tests/test_core.py": "from demo.core import run\n\n\ndef test_run():\n    assert run\n",
    "README.md": "# Demo\n",
    "docs/guide.md": "# Guide <script>alert(1)</script>\n",
}


def write(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def git_env(home: Path, when: str) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update({"HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_AUTHOR_NAME": "Ada Tester", "GIT_AUTHOR_EMAIL": "ada@example.invalid",
                "GIT_COMMITTER_NAME": "Ada Tester", "GIT_COMMITTER_EMAIL": "ada@example.invalid",
                "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when})
    return env


def git(root: Path, home: Path, *args: str, when: str = "2026-01-01T10:00:00+00:00") -> str:
    command = ["git", "-c", "user.name=Ada Tester", "-c", "user.email=ada@example.invalid",
               "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", "-C", str(root), *args]
    done = subprocess.run(command, capture_output=True, text=True, env=git_env(home, when), check=False)
    if done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout.strip()


def commit(root: Path, home: Path, subject: str, when: str) -> str:
    git(root, home, "add", "-A", when=when)
    git(root, home, "commit", "-q", "-m", subject, when=when)
    return git(root, home, "rev-parse", "HEAD", when=when)
