"""What the development gate (voice_os.devgate) reads from git: three states of the repository and the lines a branch
added, read so that no content can pass for a header.

A state is HEAD, the index or the working tree (RevTree, IndexTree, WorkTree). The gate judges each, because the
rule is "commit only on exit 0" and what a commit takes is the index, while HEAD already holds the branch's earlier
commits. The added lines are those of every commit of the branch, of the index and of the working tree, and the
lines of each commit message (scan). A patch is parsed by its hunk counts (``@@ -a,b +c,d @@``): a content line that
starts with "++ " shows as "+++ ..." and would read as a file header in a parser that looks only at prefixes.

Every patch is read with --text, so a file git would call binary (a NUL byte, a ``-diff`` attribute) is scanned like
any other. A file over SCAN_LIMIT bytes in any state is left out of every patch and listed in Scan.skipped instead.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

SCAN_LIMIT = 2_000_000
# Settings a user's git configuration could change that the parser relies on.
_CONFIG = ("-c", "core.quotePath=false", "-c", "color.ui=never", "-c", "diff.noprefix=false",
           "-c", "diff.mnemonicPrefix=false")
_PATCH = ("-p", "-U0", "--text", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--src-prefix=a/",
          "--dst-prefix=b/")
_RAW = ("--raw", "-z", "--no-abbrev", "--no-renames", "--no-ext-diff")


class GateError(Exception):
    """git could not answer: a usage error in main (a base that is not a commit), a check failure inside a check."""


def run_git(repo: Path, *args: str, check: bool = True, stdin: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    done = subprocess.run(["git", "-C", str(repo), *_CONFIG, *args], capture_output=True, check=False, input=stdin)
    if check and done.returncode != 0:
        raise GateError(f"git {' '.join(args)}: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    done = run_git(repo, *args, check=check)
    return subprocess.CompletedProcess(done.args, done.returncode, done.stdout.decode("utf-8", "replace"),
                                       done.stderr.decode("utf-8", "replace"))


def out(repo: Path, *args: str) -> str:
    return git(repo, *args).stdout.strip()


def commit_of(repo: Path, ref: str) -> str:
    done = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
    if done.returncode != 0:
        raise GateError(f"{ref} is not a commit in {repo}")
    return done.stdout.strip()


def _names(raw: bytes) -> list[str]:
    return [name.decode("utf-8", "replace") for name in raw.split(b"\0") if name]


class Tree:
    """One state of the repository: read a file's bytes (None when it is not there) and list the files under a
    folder."""

    name = ""

    def __init__(self, repo: Path) -> None:
        self.repo = repo

    def read(self, path: str) -> bytes | None:
        raise NotImplementedError

    def list(self, folder: str) -> list[str]:
        raise NotImplementedError


class RevTree(Tree):
    def __init__(self, repo: Path, rev: str, name: str) -> None:
        super().__init__(repo)
        self.rev = rev
        self.name = name

    def read(self, path: str) -> bytes | None:
        done = run_git(self.repo, "cat-file", "blob", f"{self.rev}:{path}", check=False)
        return done.stdout if done.returncode == 0 else None

    def list(self, folder: str) -> list[str]:
        return _names(run_git(self.repo, "ls-tree", "-r", "-z", "--name-only", self.rev, "--", folder).stdout)


class IndexTree(Tree):
    name = "index"

    def read(self, path: str) -> bytes | None:
        done = run_git(self.repo, "cat-file", "blob", f":{path}", check=False)
        return done.stdout if done.returncode == 0 else None

    def list(self, folder: str) -> list[str]:
        return _names(run_git(self.repo, "ls-files", "-z", "--", folder).stdout)


class WorkTree(Tree):
    name = "working tree"

    def read(self, path: str) -> bytes | None:
        file = self.repo / path
        if file.is_symlink() or not file.is_file():
            return None
        return file.read_bytes()

    def list(self, folder: str) -> list[str]:
        listed = _names(run_git(self.repo, "ls-files", "-z", "-c", "-o", "--exclude-standard", "--", folder).stdout)
        return sorted({name for name in listed if (self.repo / name).is_file() and not (self.repo / name).is_symlink()})


def states(repo: Path) -> list[Tree]:
    """HEAD, the index and the working tree."""
    return [RevTree(repo, "HEAD", "HEAD"), IndexTree(repo), WorkTree(repo)]


@dataclass(frozen=True)
class Added:
    path: str
    line: int
    text: str
    source: str  # "commit abc1234", "index", "working tree", "message of abc1234"


@dataclass
class Scan:
    lines: list[Added] = field(default_factory=list)
    skipped: dict[str, str] = field(default_factory=dict)  # path: why it was not scanned (over SCAN_LIMIT)


_HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


_ESCAPES = {ord("n"): 10, ord("t"): 9, ord('"'): 34, ord("\\"): 92, ord("a"): 7, ord("b"): 8, ord("f"): 12,
            ord("r"): 13, ord("v"): 11}


def _unquote(text: str) -> str:
    """A path git C-quoted (core.quotePath=false still quotes a tab, a newline, a quote or a backslash)."""
    data = text.encode("utf-8")
    raw = bytearray()
    index = 0
    while index < len(data):
        if data[index] == 92 and index + 1 < len(data):
            following = data[index + 1]
            if 48 <= following <= 55:
                raw.append(int(data[index + 1:index + 4], 8))
                index += 4
                continue
            raw.append(_ESCAPES.get(following, following))
            index += 2
            continue
        raw.append(data[index])
        index += 1
    return raw.decode("utf-8", "replace")


def _path(header: str) -> str | None:
    """The path of a "+++ b/path" header (None for /dev/null), C-quoted or not. git ends the header of a path with a
    space in a tab (for GNU patch); a path that really ends in a tab is C-quoted, so the tab is never the path's."""
    name = header[4:].removesuffix("\t")
    if name.startswith('"') and name.endswith('"'):
        name = _unquote(name[1:-1])
    if name == "/dev/null":
        return None
    return name[2:] if name.startswith("b/") else name


def parse_patch(text: str, source: str, scan: Scan) -> None:
    """Add the added lines of a patch (git diff -p -U0, or git log -p with a NUL and the commit before each commit's
    patch) to ``scan``. A hunk's lines are taken by its counts, so no content line is read as a header."""
    lines = text.split("\n")
    index = 0
    where = source
    path: str | None = None
    while index < len(lines):
        line = lines[index]
        index += 1
        if line.startswith("\0"):
            where = f"commit {line[1:8]}"
            path = None
        elif line.startswith("diff --git "):
            path = None
        elif line.startswith("+++ "):
            path = _path(line)
        elif line.startswith("Binary files ") or line.startswith("GIT binary patch"):  # not with --text
            scan.skipped.setdefault(line, where)
        elif (hunk := _HUNK.match(line)) is not None:
            old = int(hunk.group(1)) if hunk.group(1) is not None else 1
            new = int(hunk.group(3)) if hunk.group(3) is not None else 1
            number = int(hunk.group(2))
            while (old > 0 or new > 0) and index < len(lines):
                body = lines[index]
                index += 1
                if body.startswith("\\"):
                    continue
                if body.startswith("+"):
                    if path is not None:
                        scan.lines.append(Added(path, number, body[1:], where))
                    number += 1
                    new -= 1
                elif body.startswith("-"):
                    old -= 1
                else:
                    number += 1
                    old -= 1
                    new -= 1


def _untracked(repo: Path, found: Scan) -> None:
    """Untracked files, whole: binary ones too (decoded with replacement); one over SCAN_LIMIT is listed instead."""
    for name in _names(run_git(repo, "ls-files", "-z", "--others", "--exclude-standard").stdout):
        file = repo / name
        if file.is_symlink() or not file.is_file():
            continue
        if file.stat().st_size > SCAN_LIMIT:
            found.skipped.setdefault(name, f"untracked, over {SCAN_LIMIT} bytes")
            continue
        text = file.read_bytes().decode("utf-8", "replace")
        found.lines.extend(Added(name, number, line, "working tree")
                           for number, line in enumerate(text.splitlines(), start=1))


def _messages(repo: Path, base: str, message_file: Path | None, found: Scan) -> None:
    for commit in out(repo, "rev-list", f"{base}..HEAD").split():
        message = out(repo, "log", "-1", "--format=%B", commit)
        found.lines.extend(Added("(commit message)", number, line, f"message of {commit[:7]}")
                           for number, line in enumerate(message.splitlines(), start=1))
    if message_file is not None:
        text = message_file.read_text(encoding="utf-8", errors="replace")
        found.lines.extend(Added(str(message_file), number, line, "pending message")
                           for number, line in enumerate(text.splitlines(), start=1))


def _has_head(repo: Path) -> bool:
    return git(repo, "rev-parse", "--verify", "--quiet", "HEAD", check=False).returncode == 0


def _raw_blobs(raw: bytes) -> list[tuple[str, str]]:
    """(new blob, path) of each entry of ``git diff/log --raw -z`` output (a deletion has no new blob)."""
    found: list[tuple[str, str]] = []
    tokens = raw.split(b"\0")
    for index, token in enumerate(tokens[:-1]):
        token = token.lstrip(b"\n")
        if token.startswith(b":"):
            fields = token[1:].split()
            if len(fields) >= 4 and fields[3].strip(b"0"):
                found.append((fields[3].decode(), tokens[index + 1].decode("utf-8", "replace")))
    return found


def large_files(repo: Path, base: str, committed: bool) -> dict[str, str]:
    """The paths the branch changes whose content is over SCAN_LIMIT bytes in a commit of base..HEAD, in HEAD, in the
    index or in the working tree, and where: left out of every patch (--text would read them whole)."""
    blobs: list[tuple[str, str, str]] = []
    if _has_head(repo):
        log = run_git(repo, "log", "--no-merges", "--format=", *_RAW, f"{base}..HEAD").stdout
        log += run_git(repo, "log", "--merges", "-m", "--format=", *_RAW, f"{base}..HEAD").stdout
        blobs += [(blob, path, "a commit") for blob, path in _raw_blobs(log)]
        blobs += [(blob, path, "HEAD") for blob, path in _raw_blobs(run_git(repo, "diff", *_RAW, base, "HEAD").stdout)]
    if not committed:
        blobs += [(blob, path, "index") for blob, path in
                  _raw_blobs(run_git(repo, "diff", "--cached", *_RAW, base).stdout)]
    large: dict[str, str] = {}
    if blobs:
        sizes = run_git(repo, "cat-file", "--batch-check=%(objectname) %(objectsize)",
                        stdin="".join(f"{blob}\n" for blob, _, _ in blobs).encode()).stdout.decode().split("\n")
        size_of = {parts[0]: int(parts[1]) for line in sizes if len(parts := line.split()) == 2 and parts[1].isdigit()}
        for blob, path, where in blobs:
            if size_of.get(blob, 0) > SCAN_LIMIT:
                large.setdefault(path, f"over {SCAN_LIMIT} bytes in {where}")
    if not committed:
        for path in _names(run_git(repo, "diff", "--name-only", "-z", "--no-renames", base, "--").stdout):
            file = repo / path
            if not file.is_symlink() and file.is_file() and file.stat().st_size > SCAN_LIMIT:
                large.setdefault(path, f"over {SCAN_LIMIT} bytes in the working tree")
    return large


def _merge_patches(repo: Path, base: str, rest: list[str]) -> str:
    """What each merge commit of base..HEAD changed against git's own merge of its parents (--remerge-diff, git
    2.36): its resolution, as an ordinary patch. An octopus merge (three or more parents), which --remerge-diff
    skips, and every merge with an older git, are read against the first parent: a superset (it also holds what the
    merge brought in)."""
    common = ("log", *_PATCH, "--merges", "--format=%x00%H", f"{base}..HEAD")
    # git skips --remerge-diff for an octopus merge (a warning, exit 0): those are read against their first parent.
    octopus = git(repo, "log", *_PATCH, "--diff-merges=first-parent", "--min-parents=3", "--format=%x00%H",
                  f"{base}..HEAD", *rest).stdout
    done = git(repo, *common[:1], "--remerge-diff", "--max-parents=2", *common[1:], *rest, check=False)
    if done.returncode == 0:
        return done.stdout + octopus
    return git(repo, *common[:1], "--diff-merges=first-parent", *common[1:], *rest).stdout


def _excluding(paths: dict[str, str]) -> list[str]:
    return ["--", *(f":(exclude,literal){path}" for path in paths)]


def scan(repo: Path, base: str, message_file: Path | None, *, committed: bool = False) -> Scan:
    """Every line the branch ever added, for what must never enter the history (a key): in each non-merge commit of
    base..HEAD, in the index, in the working tree (untracked files whole), and in each commit message and the pending
    one, and each merge commit's own resolution (_merge_patches), so a key a merge added and a later commit removed
    still counts. ``committed``: the commits and their messages only."""
    found = Scan()
    found.skipped.update(large_files(repo, base, committed))
    rest = _excluding(found.skipped)
    if _has_head(repo):
        log = git(repo, "log", *_PATCH, "--no-merges", "--format=%x00%H", f"{base}..HEAD", *rest).stdout
        parse_patch(log, "commit", found)
        parse_patch(_merge_patches(repo, base, rest), "commit", found)
    if not committed:
        if _has_head(repo):
            parse_patch(git(repo, "diff", "--cached", *_PATCH, "HEAD", *rest).stdout, "index", found)
        parse_patch(git(repo, "diff", *_PATCH, *rest).stdout, "working tree", found)
        _untracked(repo, found)
    _messages(repo, base, None if committed else message_file, found)
    return found


def net_scan(repo: Path, base: str, message_file: Path | None, *, committed: bool = False) -> Scan:
    """The lines HEAD, the index and the working tree each have that the base does not, and the commit messages: for
    what must not be claimed in the repository as it is (a step marked settled), and for a key a merge's own
    resolution added. A line added and later removed again on the branch is not a claim. ``committed``: HEAD and the
    commit messages only."""
    found = Scan()
    found.skipped.update(large_files(repo, base, committed))
    rest = _excluding(found.skipped)
    if _has_head(repo):
        parse_patch(git(repo, "diff", *_PATCH, base, "HEAD", *rest).stdout, "HEAD", found)
    if not committed:
        parse_patch(git(repo, "diff", "--cached", *_PATCH, base, *rest).stdout, "index", found)
        parse_patch(git(repo, "diff", *_PATCH, base, *rest).stdout, "working tree", found)
        _untracked(repo, found)
    _messages(repo, base, None if committed else message_file, found)
    return found
