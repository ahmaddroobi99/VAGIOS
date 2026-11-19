"""A project's versions from git, analysed without a checkout: one DesignSnapshot per sampled commit.

The versions are ``git rev-list --first-parent HEAD`` (the mainline as it was merged), sampled to at most ``count``
commits spread evenly from the first to HEAD (index ``round(k (M - 1) / (count - 1))``), oldest first, plus the
working tree as the version ``WORKTREE`` when it differs from HEAD (a file added, removed or changed, untracked files
that are not ignored included). A commit's files are listed with ``git ls-tree -r -l -z <commit>:<prefix>`` and read
with one ``git cat-file --batch`` per version: nothing is checked out and the working tree is never written
(voice_os.studio.gitcmd). Each file's facts are cached by (blob id, path), so a version re-parses only what changed
since the versions before it. A folder that is not in a git repository (or has no commit) has one version, the
working tree.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from voice_os.studio import gitcmd, scan
from voice_os.studio.analyze import WORKTREE, ProjectRef, VersionRef, snapshot
from voice_os.studio.pyfacts import FileFacts, file_facts

DEFAULT_COUNT = 8
MOST = 40
_SYMLINK = "120000"
_GITLINK = "160000"


@dataclass(frozen=True)
class Commit:
    commit: str
    short: str
    date: str
    author: str
    subject: str


@dataclass
class FactsCache:
    """Facts by (blob id, path): a file seen in an earlier version is not read or parsed again."""

    facts: dict[tuple[str, str], FileFacts] = field(default_factory=dict)
    hits: int = 0
    misses: int = 0

    def get(self, oid: str, path: str, data: bytes) -> FileFacts:
        """The facts of the file ``path`` with blob id ``oid``; ``data`` is read only on a miss."""
        key = (oid, path)
        found = self.facts.get(key)
        if found is not None:
            self.hits += 1
            return found
        self.misses += 1
        found = file_facts(path, data)
        self.facts[key] = found
        return found


def sample(commits: list[str], count: int) -> list[str]:
    """At most ``count`` of ``commits`` (oldest first), spread evenly, the first and the last always kept."""
    if count <= 0 or not commits:
        return []
    if len(commits) <= count:
        return list(commits)
    if count == 1:
        return [commits[-1]]
    picked = sorted({round(k * (len(commits) - 1) / (count - 1)) for k in range(count)})
    return [commits[index] for index in picked]


def mainline(root: Path) -> list[str]:
    """First-parent commits of HEAD that touch ``root`` (the whole repository when ``root`` is its top), oldest
    first."""
    raw = gitcmd.run(root, "rev-list", "--first-parent", "--reverse", "HEAD", "--", ".")
    return raw.decode("ascii", "replace").split()


def describe(root: Path, commits: Iterable[str]) -> dict[str, Commit]:
    wanted = list(commits)
    if not wanted:
        return {}
    raw = gitcmd.run(root, "log", "--no-walk=unsorted", "--format=%H%x1f%h%x1f%cI%x1f%an%x1f%s%x1e", *wanted)
    found: dict[str, Commit] = {}
    for record in raw.decode("utf-8", "replace").split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) == 5:
            found[parts[0]] = Commit(*parts)
    return found


@dataclass(frozen=True)
class Entry:
    path: str
    oid: str
    size: int


def tree_entries(top: Path, commit: str, prefix: str, limits: scan.Limits) -> tuple[list[Entry], dict[str, int]]:
    """The blobs of ``commit`` under ``prefix`` that the studio reads, and what it left out (by reason)."""
    spec = f"{commit}:{prefix.rstrip('/')}" if prefix else commit
    raw = gitcmd.run(top, "ls-tree", "-r", "-l", "-z", spec)
    entries: list[Entry] = []
    skipped: dict[str, int] = {}
    total = 0

    def skip(reason: str) -> None:
        skipped[reason] = skipped.get(reason, 0) + 1

    for record in raw.split(b"\0"):
        if not record:
            continue
        head, _, name = record.partition(b"\t")
        fields = head.split()
        path = name.decode("utf-8", "surrogateescape")
        if len(fields) < 4 or scan.skipped_path(path):
            continue
        mode, kind, oid, size = fields[0].decode(), fields[1].decode(), fields[2].decode(), fields[3].decode()
        if mode == _SYMLINK:
            skip("symlink")
            continue
        if mode == _GITLINK or kind != "blob":
            skip("not a regular file")
            continue
        number = int(size) if size.isdigit() else 0
        if number > limits.file_bytes:
            skip("over the size limit")
            continue
        if len(entries) >= limits.files or total + number > limits.total_bytes:
            skip("over the file count" if len(entries) >= limits.files else "over the total size")
            continue
        total += number
        entries.append(Entry(path, oid, number))
    return entries, skipped


def read_blobs(top: Path, oids: list[str]) -> dict[str, bytes]:
    """The contents of ``oids`` from one ``git cat-file --batch``."""
    if not oids:
        return {}
    raw = gitcmd.run(top, "cat-file", "--batch", stdin="".join(f"{oid}\n" for oid in oids).encode("ascii"))
    found: dict[str, bytes] = {}
    at = 0
    while at < len(raw):
        end = raw.index(b"\n", at)
        header = raw[at:end].split()
        at = end + 1
        if len(header) == 2 and header[1] == b"missing":
            continue
        size = int(header[2])
        found[header[0].decode("ascii")] = raw[at:at + size]
        at += size + 1
    return found


def commit_facts(top: Path, commit: str, prefix: str, cache: FactsCache,
                 limits: scan.Limits) -> tuple[dict[str, FileFacts], dict[str, int], dict[str, str]]:
    """The facts of every file of one commit (path → facts), what was skipped, and path → blob id."""
    entries, skipped = tree_entries(top, commit, prefix, limits)
    missing = sorted({entry.oid for entry in entries if (entry.oid, entry.path) not in cache.facts})
    blobs = read_blobs(top, missing)
    facts = {entry.path: cache.get(entry.oid, entry.path, blobs.get(entry.oid, b"")) for entry in entries}
    return facts, skipped, {entry.path: entry.oid for entry in entries}


def worktree_facts(root: Path, cache: FactsCache,
                   limits: scan.Limits) -> tuple[dict[str, FileFacts], scan.Scan, dict[str, str]]:
    found = scan.read_tree(root, limits)
    ids = {path: scan.blob_id(data) for path, data in found.files.items()}
    facts = {path: cache.get(ids[path], path, data) for path, data in found.files.items()}
    return facts, found, ids


@dataclass
class History:
    snapshots: list[dict[str, Any]]
    seconds: float
    git: bool
    notes: list[str] = field(default_factory=list)


def analyse(root: Path, project: ProjectRef, count: int = DEFAULT_COUNT, *, limits: scan.Limits = scan.DEFAULT_LIMITS,
            on_version: Callable[[dict[str, Any]], None] | None = None) -> History:
    """Snapshots of up to ``count`` sampled commits of the project at ``root`` (oldest first) and of its working
    tree when that differs from HEAD; one snapshot of the working tree when it is not a git repository."""
    started = time.perf_counter()
    count = max(1, min(MOST, count))
    cache = FactsCache()
    root_name = root.name
    located = gitcmd.toplevel(root)
    clock = time.perf_counter()
    tree, read, tree_ids = worktree_facts(root, cache, limits)
    tree_seconds = time.perf_counter() - clock
    notes: list[str] = []
    results: list[dict[str, Any]] = []
    head_ids: dict[str, str] | None = None
    if located is not None:
        top, prefix = located
        chosen = sample(mainline(root), count)
        commits = describe(root, chosen)
        for commit in chosen:
            clock = time.perf_counter()
            misses = cache.misses
            try:
                facts, skipped, ids = commit_facts(top, commit, prefix, cache, limits)
            except gitcmd.GitError as error:
                notes.append(f"{commit[:7]} left out: {error}")
                continue
            head_ids = ids if commit == chosen[-1] else head_ids
            info = commits.get(commit, Commit(commit, commit[:7], "", "", ""))
            results.append({"version": VersionRef(info.commit, info.short, info.date, info.subject, info.author),
                            "facts": facts, "skipped": skipped, "parsed": cache.misses - misses,
                            "seconds": time.perf_counter() - clock, "source": "git"})
    if head_ids is None or head_ids != tree_ids:
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        subject = "Working tree (not committed)" if located else "Working tree"
        results.append({"version": VersionRef(WORKTREE, WORKTREE, stamp, subject, ""), "facts": tree,
                        "skipped": read.skipped, "parsed": len(tree), "seconds": tree_seconds, "source": "worktree",
                        "truncated": read.truncated})
    else:
        notes.append("the working tree is the same as HEAD: no WORKTREE version")
    snapshots: list[dict[str, Any]] = []
    for number, item in enumerate(results):
        found: VersionRef = item["version"]
        version = VersionRef(found.commit, found.short, found.date, found.subject, found.author, number,
                             len(results))
        clock = time.perf_counter()
        made = snapshot(project, version, item["facts"], root_name=root_name)
        made["analysis"] = {"source": item["source"], "parsed_files": item["parsed"],
                            "skipped": item["skipped"], "truncated": bool(item.get("truncated", False)),
                            "seconds": round(item["seconds"] + time.perf_counter() - clock, 3)}
        snapshots.append(made)
        if on_version is not None:
            on_version(made)
    return History(snapshots, round(time.perf_counter() - started, 3), located is not None, notes)
