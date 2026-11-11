"""Per-batch entry files: how a batch writes its decisions, test log and status so that its merge reverts cleanly on
a later main (docs/process/PS2_WORKFLOW.md §6).

Every batch used to append to docs/DECISIONS.md and docs/TESTLOG.md and rewrite docs/STATUS.md, so reverting one
batch's merge on a later main met the next batch's lines there: 0 of 10 S2 merges reverted cleanly onto 2983a55,
7 of them only because of those files (scripts/gate.py --history). With entry files a batch adds only files of its
own:

- docs/log.d/<YYYY-MM-DD>-<batch>.decisions.md and docs/log.d/<YYYY-MM-DD>-<batch>.testlog.md, each a "## " entry;
- docs/status.d/<batch>.md, the batch's status.

A docs/log.d entry file the base has is never changed (a correction is a new file). A status file is the batch's
own: the batch overwrites it while it is open (a rework branch cut from main too), and the integrator removes it when
folding it into STATUS.md. The integrator, in a commit of its own (``scripts/gate.py --collect --integrator``),
appends each entry not yet collected to DECISIONS.md or TESTLOG.md under a marker line, and edits STATUS.md. A
batch's revert then deletes its own files and code and touches no shared line.
"""

from __future__ import annotations

import datetime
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
    LOG_DIR: re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})-(?P<batch>[a-z0-9][a-z0-9._-]*)\.(?P<kind>decisions|testlog)"
                        r"\.md$"),
    STATUS_DIR: re.compile(r"^(?P<batch>[a-z0-9][a-z0-9._-]*)\.md$"),
}
# The entry files that never change once on the base. A status file is overwritten by its batch while it is open.
IMMUTABLE = (LOG_DIR,)
_TARGET = {"decisions": "docs/DECISIONS.md", "testlog": "docs/TESTLOG.md"}
_EXAMPLE = {LOG_DIR: "docs/log.d/2026-11-11-<batch>.testlog.md", STATUS_DIR: "docs/status.d/<batch>.md"}


@dataclass(frozen=True)
class Finding:
    message: str
    fix: str
    path: str
    advice: bool = False  # advisory whatever the mode (--strict-logs does not make it fail)


def changed_entries(base: Tree, trees: list[Tree]) -> dict[str, list[str]]:
    """docs/log.d entry files the base has, and the states in which one differs from the base by a byte or is gone."""
    changed: dict[str, list[str]] = {}
    for folder in IMMUTABLE:
        for path in base.list(folder):
            before = base.read(path)
            where = [tree.name for tree in trees if tree.read(path) != before]
            if where:
                changed[path] = where
    return changed


def _real_date(text: str) -> bool:
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def findings(base: Tree, trees: list[Tree], *, integrator: bool, branch: str | None = None) -> list[Finding]:
    """What the entry-file rule finds: a shared doc edited by a branch that is not the integrator's, and an entry
    file whose name does not follow the pattern or whose date is not a real date. An entry file named for another
    batch than ``branch`` (the last part of the branch name) is advice: a rework branch may have another name. So is
    a docs/status.d file the base has, overwritten or removed by a branch whose name is not that batch's: a status
    file is its batch's own (the integrator, which folds and removes them, gets no such advice)."""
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
                if path in known:
                    continue
                match = None if "/" in name else pattern.match(name)
                if match is None:
                    finding = Finding(f"{path} does not follow the entry-file name pattern (in {tree.name})",
                                      f"name it like {_EXAMPLE[folder]} (lower case, no subfolder)", path)
                elif "date" in match.groupdict() and not _real_date(match["date"]):
                    finding = Finding(f"{path} is named with {match['date']}, which is not a date (in {tree.name})",
                                      "name it with the date of the entry, YYYY-MM-DD (date +%F)", path)
                elif not integrator and branch and match["batch"] != branch:
                    finding = Finding(f"{path} is named for batch {match['batch']!r}, and this branch is "
                                      f"{branch!r} (in {tree.name})", f"name it for this batch ({branch}), unless "
                                      "this branch is that batch's rework", path, advice=True)
                else:
                    continue
                if finding not in found:
                    found.append(finding)
    if not integrator:
        # On a detached HEAD (no branch name) the batch is unknown: every changed status file is advised.
        for path in base.list(STATUS_DIR):
            match = _NAMES[STATUS_DIR].match(path[len(STATUS_DIR) + 1:])
            if match is None or (branch and match["batch"] == branch):
                continue
            before = base.read(path)
            where = [tree.name for tree in trees if tree.read(path) != before]
            if where:
                who = f"this branch ({branch!r})" if branch else "this detached HEAD (no branch names the batch)"
                found.append(Finding(f"{path} is batch {match['batch']!r}'s status, and {who} changes or removes it "
                                     f"(in {', '.join(where)})", f"restore it (git checkout <base> -- {path}) and "
                                     "write docs/status.d/<this batch>.md, unless this is that batch's rework", path,
                                     advice=True))
    return found


_MARKER = "<!-- collected from {path} -->"
# A line of an entry that looks like a marker: escaped when collected, so it can never stand for another entry's.
# A line is what "\n" ends, here (re.MULTILINE's ^ follows only "\n") and in the marker set (str.split("\n")):
# str.splitlines would also split at \r, \v, \f, \x1c-\x1e, \x85, U+2028 and U+2029, and a marker after one of
# those would count without ever having been escaped. A "\r" before the "\n" is dropped, so a CRLF log keeps its
# markers (an entry's "\r" before a marker is mid-line, never at a line's end).
_MARKER_LIKE = re.compile(r"^(\s*)<!--\s*collected from", re.MULTILINE)


def _decoded(data: bytes, path: str) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise GateError(f"{path} is not UTF-8 ({error.reason} at byte {error.start}): fix its encoding in a commit "
                        "of its own, then --collect again") from None


def collect(repo: Path, trailer: str) -> dict[str, object]:
    """Append each committed docs/log.d entry not yet collected to DECISIONS.md or TESTLOG.md, under a marker line
    that names it, and commit the two files in a commit of their own. An entry counts as collected only when a whole
    line of the target is its marker; a marker-shaped line inside an entry is escaped as it is appended, so an entry
    cannot hide another. Refused when either file has uncommitted changes or a file is not UTF-8."""
    targets = sorted(set(_TARGET.values()))
    if git(repo, "diff", "--quiet", "HEAD", "--", *targets, check=False).returncode != 0:
        raise GateError(f"{' and '.join(targets)} have uncommitted changes: commit or restore them before --collect")
    head = RevTree(repo, "HEAD", "HEAD")
    collected: list[str] = []
    escaped: list[str] = []
    texts: dict[str, str] = {}
    markers: dict[str, set[str]] = {}
    for path in head.list(LOG_DIR):
        match = _NAMES[LOG_DIR].match(path[len(LOG_DIR) + 1:])
        if match is None:
            continue
        target = _TARGET[match["kind"]]
        if target not in texts:
            data = head.read(target)
            texts[target] = _decoded(data, target) if data is not None else ""
            markers[target] = {line.removesuffix("\r") for line in texts[target].split("\n")}
        marker = _MARKER.format(path=path)
        if marker in markers[target]:
            continue
        entry, count = _MARKER_LIKE.subn(r"\1&lt;!-- collected from", _decoded(head.read(path) or b"", path))
        if count:
            escaped.append(path)
        text = texts[target]
        if text and not text.endswith("\n"):
            text += "\n"
        texts[target] = text + "\n" + marker + "\n" + entry + ("" if entry.endswith("\n") else "\n")
        markers[target].add(marker)
        collected.append(path)
    if not collected:
        return {"collected": [], "escaped": [], "commit": None}
    for target, text in texts.items():
        file = repo / target
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    changed = [target for target in texts]
    git(repo, "add", "--", *changed)
    listing = "\n".join(f"- {path}" for path in collected)
    message = f"docs(logs): collect {len(collected)} entries from {LOG_DIR}\n\n{listing}\n\n{trailer}\n"
    git(repo, "commit", "-q", "-m", message, "--", *changed)
    return {"collected": collected, "escaped": escaped, "commit": out(repo, "rev-parse", "HEAD")}


def print_collected(report: dict[str, object]) -> None:
    collected = report["collected"]
    assert isinstance(collected, list)
    if not collected:
        print("nothing to collect: every entry in docs/log.d is already in the logs")
        return
    print(f"collected {len(collected)} entries in {str(report['commit'])[:7]}:")
    for path in collected:
        print(f"  {path}")
    escaped = report.get("escaped") or []
    assert isinstance(escaped, list)
    for path in escaped:
        print(f"  (a marker-shaped line in {path} was escaped as &lt;!--)")
