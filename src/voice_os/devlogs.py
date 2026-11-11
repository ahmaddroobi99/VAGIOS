"""Per-batch entry files: how a batch writes its decisions, test log and status so that its merge reverts cleanly on
a later main (docs/process/PS2_WORKFLOW.md §6).

Every batch used to append to docs/DECISIONS.md and docs/TESTLOG.md and rewrite docs/STATUS.md, so reverting one
batch's merge on a later main met the next batch's lines there: 0 of 10 S2 merges reverted cleanly onto 2983a55,
7 of them only because of those files (scripts/gate.py --history). With entry files a batch adds only files of its
own:

- docs/log.d/<YYYY-MM-DD>-<batch>.decisions.md and docs/log.d/<YYYY-MM-DD>-<batch>.testlog.md, each a "## " entry;
- docs/status.d/<batch>.md, the batch's status.

An entry file the base has is never changed (a correction is a new file). The integrator, in a commit of its own
(``scripts/gate.py --collect --integrator``), appends each entry not yet collected to DECISIONS.md or TESTLOG.md
under a marker line, and edits STATUS.md. A batch's revert then deletes its own files and code and touches no shared
line.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from voice_os.devgit import GateError, RevTree, Tree, git, out

APPEND_ONLY = ("docs/DECISIONS.md", "docs/TESTLOG.md")
# Files every batch wrote to: a revert of an earlier batch's merge meets a later batch there.
SHARED_DOCS = (*APPEND_ONLY, "docs/STATUS.md")
LOG_DIR = "docs/log.d"
STATUS_DIR = "docs/status.d"
_NAMES = {
    LOG_DIR: re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9._-]*\.(?P<kind>decisions|testlog)\.md$"),
    STATUS_DIR: re.compile(r"^[a-z0-9][a-z0-9._-]*\.md$"),
}
_TARGET = {"decisions": "docs/DECISIONS.md", "testlog": "docs/TESTLOG.md"}
_EXAMPLE = {LOG_DIR: "docs/log.d/2026-11-11-<batch>.testlog.md", STATUS_DIR: "docs/status.d/<batch>.md"}


@dataclass(frozen=True)
class Finding:
    message: str
    fix: str
    path: str


def changed_entries(base: Tree, trees: list[Tree]) -> dict[str, list[str]]:
    """Entry files the base has, and the states in which one differs from the base by a byte or is gone."""
    changed: dict[str, list[str]] = {}
    for folder in _NAMES:
        for path in base.list(folder):
            before = base.read(path)
            where = [tree.name for tree in trees if tree.read(path) != before]
            if where:
                changed[path] = where
    return changed


def findings(base: Tree, trees: list[Tree], *, integrator: bool) -> list[Finding]:
    """What the entry-file rule finds: a shared doc edited by a branch that is not the integrator's, and an entry
    file whose name does not follow the pattern."""
    found: list[Finding] = []
    if not integrator:
        for path in SHARED_DOCS:
            before = base.read(path)
            where = [tree.name for tree in trees if tree.read(path) != before]
            if where:
                kind = {"docs/DECISIONS.md": "decisions", "docs/TESTLOG.md": "testlog"}.get(path)
                target = (f"docs/log.d/<YYYY-MM-DD>-<batch>.{kind}.md" if kind else "docs/status.d/<batch>.md")
                found.append(Finding(f"{path} is edited on this branch ({', '.join(where)}); a batch writes its own "
                                     "entry file instead, so its merge reverts cleanly", f"move your text to "
                                     f"{target} and restore {path} to the base; the integrator collects it", path))
    for folder, pattern in _NAMES.items():
        known = set(base.list(folder))
        for tree in trees:
            for path in tree.list(folder):
                name = path[len(folder) + 1:]
                if path not in known and ("/" in name or not pattern.match(name)):
                    finding = Finding(f"{path} does not follow the entry-file name pattern (in {tree.name})",
                                      f"name it like {_EXAMPLE[folder]} (lower case, no subfolder)", path)
                    if finding not in found:
                        found.append(finding)
    return found


def collect(repo: Path, trailer: str) -> dict[str, object]:
    """Append each committed docs/log.d entry not yet collected to DECISIONS.md or TESTLOG.md, under a marker line
    that names it, and commit the two files in a commit of their own. Refused when either file has uncommitted
    changes."""
    targets = sorted(set(_TARGET.values()))
    if git(repo, "diff", "--quiet", "HEAD", "--", *targets, check=False).returncode != 0:
        raise GateError(f"{' and '.join(targets)} have uncommitted changes: commit or restore them before --collect")
    head = RevTree(repo, "HEAD", "HEAD")
    collected: list[str] = []
    texts: dict[str, str] = {}
    for path in head.list(LOG_DIR):
        match = _NAMES[LOG_DIR].match(path[len(LOG_DIR) + 1:])
        if match is None:
            continue
        target = _TARGET[match["kind"]]
        if target not in texts:
            data = head.read(target)
            texts[target] = data.decode("utf-8") if data is not None else ""
        marker = f"<!-- collected from {path} -->"
        if marker in texts[target]:
            continue
        entry = (head.read(path) or b"").decode("utf-8")
        text = texts[target]
        if text and not text.endswith("\n"):
            text += "\n"
        texts[target] = text + "\n" + marker + "\n" + entry + ("" if entry.endswith("\n") else "\n")
        collected.append(path)
    if not collected:
        return {"collected": [], "commit": None}
    for target, text in texts.items():
        file = repo / target
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    changed = [target for target in texts]
    git(repo, "add", "--", *changed)
    listing = "\n".join(f"- {path}" for path in collected)
    message = f"docs(logs): collect {len(collected)} entries from {LOG_DIR}\n\n{listing}\n\n{trailer}\n"
    git(repo, "commit", "-q", "-m", message, "--", *changed)
    return {"collected": collected, "commit": out(repo, "rev-parse", "HEAD")}


def print_collected(report: dict[str, object]) -> None:
    collected = report["collected"]
    assert isinstance(collected, list)
    if not collected:
        print("nothing to collect: every entry in docs/log.d is already in the logs")
        return
    print(f"collected {len(collected)} entries in {str(report['commit'])[:7]}:")
    for path in collected:
        print(f"  {path}")
