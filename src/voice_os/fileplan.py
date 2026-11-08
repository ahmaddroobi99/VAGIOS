"""File plans: what a spoken file goal would change, worked out as data before anything changes (Phase 7, stage 4).

"organize my robotics notes", "move these documents into a folder called reports" and "rename these files
consistently" each become a Plan: operations (a source, a destination, and the source's identity: device, inode,
size and modification time), the files skipped and why, and the files that hold the same content. Nothing on disk
changes here; voice_os.filejournal carries a plan out after approve, and voice_os.fileops is the spoken side.

Scope. Only visible files inside the home folder take part (voice_os.fileagent.walk): never a hidden folder, a tool
folder, a link, or a path that leaves home. Every path is looked up through directory descriptors opened one level
at a time with O_NOFOLLOW (as voice_os.patchfiles._parent does), so a link anywhere on the way fails instead of
being followed out of home. Protected, whatever is asked (``protection``): hidden files and folders, secret-looking
files and folders (voice_os.files.is_secret, private keys, password stores, encrypted files, folders called keys or
secrets), Voice OS's own folder and its state, the files of a project (a .git on the way), and the five Phase 6 test
files ~/Documents/robotics-notes*.txt, kept as they are until Ahmad decides about them. A new name is checked the same
way, so a rename never makes a protected name. A file beside a partial download of its name is left alone.

Collisions are found for the whole batch before anything runs: a destination name that exists, two files that would
get one name, and a name that differs only in letter case from one there. Such a file is skipped and listed, never
written over. Duplicates (the same size, then the same SHA-256) are reported; every copy is kept.

Consistent names (``consistent_name``): lower-case words joined by hyphens, a leading date first as 2024-03-05, the
extension kept in lower case. "Robotics Notes (Final).TXT" becomes robotics-notes-final.txt and
"20240305_MeetingNotes.md" becomes 2024-03-05-meeting-notes.md. Deterministic: no model names a file.
"""

from __future__ import annotations

import errno
import fnmatch
import hashlib
import json
import os
import re
import stat
import time
import uuid
from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from voice_os import fileagent
from voice_os.paths import ROOT

# The most operations one plan may hold; a larger goal is refused and asked again more narrowly.
MAX_OPERATIONS = 200
# How deep "organize my … notes" looks below the home folder.
DEPTH = 4
NOTES = (".txt", ".md", ".org", ".rst", ".odt", ".docx", ".doc", ".rtf", ".tex")
DOCUMENTS = tuple(sorted(fileagent._DOCUMENTS))
PARTIAL = (".part", ".crdownload", ".partial", ".download")
# Ahmad's Phase 6 test files, in Documents: never moved or renamed until he decides about them.
KEPT = "robotics-notes*.txt"
# What duplicate detection may read: bytes in all, and seconds.
DUPLICATE_BYTES = 512 * 1024 * 1024
DUPLICATE_SECONDS = 4.0
_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_ODD = re.compile(r"[\x00-\x1f\x7f]")
_DATE = re.compile(r"^(?P<y>(?:19|20)\d\d)[-_. ]?(?P<m>0[1-9]|1[0-2])[-_. ]?(?P<d>0[1-9]|[12]\d|3[01])(?![0-9])")
_COMPOUND = (".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst")
# Secret-looking files beyond voice_os.files.is_secret: private keys, password stores, encrypted files, wallets.
_SECRET_SUFFIXES = (".kdbx", ".kdb", ".gpg", ".asc", ".age", ".ovpn", ".jks", ".keystore", ".ppk", ".p8", ".wallet")
_SECRET_FOLDERS = frozenset({"keys", "keyring", "keyrings", "wallet", "wallets", "secrets", "credentials"})
_SAID_KINDS = {"note": "notes", "document": "documents", "docs": "documents", "file": "files", "pdfs": "pdf",
               "all": "files", "all files": "files", "all the files": "files"}

# Why a file is skipped, as said and listed.
TAKEN = "name taken"
SAME_NEW_NAME = "two files would get the same name"
CASE_TAKEN = "name taken in other letter case"
ANOTHER_DISK = "on another disk"
LINK = "a link"
NOT_PLAIN = "not a plain file"
ODD_NAME = "odd characters in the name"
DOWNLOADING = "still downloading"
UNREACHABLE = "could not be reached safely"
HIDDEN = "protected: hidden"
TOOL = "protected: a tool folder"
SECRET = "protected: looks like a secret file"
KEPT_FILE = "protected: kept until you decide"
OWN = "protected: Voice OS's own files"
PROJECT = "protected: part of a project"


def spoken_kind(raw: str) -> str | None:
    """The kind a spoken word means: "notes", "documents", "files", or a kind of voice_os.fileagent.KINDS; None for
    words that are no kind ("code" is refused here: moving "all code" is not a plain request)."""
    said = " ".join(raw.split())
    said = _SAID_KINDS.get(said, said)
    if said.endswith(" files") and said != "all files":
        said = said[: -len(" files")]
    if said in {"notes", "documents", "files"}:
        return said
    if said in {"", "the", "my", "code", "source", "all"}:
        return None
    kind = fileagent._kind(said)
    if kind is None or kind == "all":
        return None
    return kind


def suffixes(kind: str) -> tuple[str, ...]:
    """The endings of a kind; () for every file."""
    if kind == "notes":
        return NOTES
    if kind == "documents":
        return DOCUMENTS
    if kind == "files":
        return ()
    return fileagent.KINDS.get(kind, ("\0",))


def of_kind(name: str, kind: str) -> bool:
    endings = suffixes(kind)
    return not endings or name.casefold().endswith(endings)


def plain_name(name: str) -> bool:
    """A name that can be shown, said and written: no slash, no leading dot, no control characters, valid UTF-8."""
    if not name or name in {".", ".."} or "/" in name or name.startswith(".") or _ODD.search(name):
        return False
    try:
        return len(name.encode("utf-8")) <= 255
    except UnicodeEncodeError:
        return False


def split_extension(name: str) -> tuple[str, str]:
    """The stem and the extension in lower case ("" when there is none); .tar.gz and the like count as one."""
    low = name.casefold()
    for compound in _COMPOUND:
        if low.endswith(compound) and len(name) > len(compound):
            return name[: -len(compound)], compound
    stem, dot, extension = name.rpartition(".")
    if not dot or not stem or not re.fullmatch(r"[A-Za-z0-9]{1,10}", extension):
        return name, ""
    return stem, "." + extension.lower()


def consistent_name(name: str) -> str:
    """The name in the one scheme: lower-case words joined by hyphens, a leading date first as YYYY-MM-DD, the
    extension kept in lower case. A name with no letters or digits stays as it is."""
    stem, extension = split_extension(name)
    date = ""
    found = _DATE.match(stem)
    if found:
        date = f"{found.group('y')}-{found.group('m')}-{found.group('d')}"
        stem = stem[found.end():]
    # camelCase and PDFReport words apart: "MeetingNotes" is meeting notes.
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", stem)
    words = [word.lower() for word in re.findall(r"[^\W_]+", spaced)]
    parts = ([date] if date else []) + words
    if not parts:
        return name
    return "-".join(parts) + extension


def folder_title(words: str) -> str:
    """The folder "organize my robotics notes" gathers into: the topic's words, each capitalized ("Robotics")."""
    return " ".join(word.capitalize() for word in words.split())


def topic_words(said: str) -> list[str]:
    return [word for word in re.findall(r"[a-z0-9]+", said.casefold())
            if word not in {"my", "the", "a", "an", "all", "of", "and", "some"}]


def _name_words(name: str) -> frozenset[str]:
    """The words of a file name, lower case: each run of letters and digits, and its parts where a capital starts a
    word or letters meet digits ("MyAINotes", "ros2": myainotes, my, ai, notes, ros2, ros, 2)."""
    words: set[str] = set()
    for run in re.findall(r"[A-Za-z0-9]+", name):
        words.add(run.casefold())
        words.update(part.casefold() for part in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+", run))
    return frozenset(words)


def _has_word(word: str, words: frozenset[str]) -> bool:
    """``word`` is one of ``words`` as a whole, or with a plural "s" added or taken away ("paper", "papers"): a topic
    word is never found inside another word ("ai" in "email", "ros" in "across")."""
    return word in words or f"{word}s" in words or (len(word) > 1 and word.endswith("s") and word[:-1] in words)


@contextmanager
def opened(home: Path, folder: PurePosixPath) -> Iterator[int]:
    """A descriptor of the folder home/folder. Each level is opened from the one before with O_NOFOLLOW, so a link
    anywhere on the way fails (ELOOP or ENOTDIR) instead of being followed out of home. The caller must not close it."""
    if folder.is_absolute() or any(part in {"", ".", ".."} for part in folder.parts):
        raise OSError(errno.EINVAL, "not a folder inside home")
    descriptors: list[int] = []
    try:
        descriptors.append(os.open(home, _DIRECTORY))
        for part in folder.parts:
            descriptors.append(os.open(part, _DIRECTORY, dir_fd=descriptors[-1]))
        yield descriptors[-1]
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def lookup(home: Path, relative: PurePosixPath) -> os.stat_result:
    """The entry at home/relative itself (a link is a link, never its target), reached through ``opened``."""
    with opened(home, relative.parent) as parent:
        return os.stat(relative.name, dir_fd=parent, follow_symlinks=False)


def identity(info: os.stat_result) -> tuple[int, int, int, int]:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


@dataclass(frozen=True)
class Operation:
    """One change: "folder" makes ``destination``; "move" and "rename" give the file at ``source`` (with this identity)
    the name ``destination``; "unfolder" (undo only) removes the empty folder ``source`` a batch made. Paths are
    relative to the plan's home. ``index`` is, in an undo plan, the operation of the batch it reverses."""

    kind: str
    source: str
    destination: str
    device: int = 0
    inode: int = 0
    size: int = 0
    mtime_ns: int = 0
    index: int = -1


@dataclass(frozen=True)
class Plan:
    plan_id: str
    action: str
    goal: str
    home: str
    operations: tuple[Operation, ...]
    skipped: tuple[tuple[str, str], ...] = ()
    duplicates: tuple[tuple[str, ...], ...] = ()
    # Destination folders that exist already, with the identity they had: (folder, device, inode).
    folders: tuple[tuple[str, int, int], ...] = ()
    made_at: float = 0.0
    # An undo plan: the batch it puts back.
    batch: str = ""
    # Files that already have the wanted name (rename), counted only.
    unchanged: int = 0
    # An undo plan: the batch's operations it accounts for (done and not yet put back when it was made).
    covers: tuple[int, ...] = ()

    def digest(self) -> str:
        """A fingerprint of everything the plan holds: an approval covers this plan and no other."""
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode("utf-8")).hexdigest()[:24]

    def to_record(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_record(record: dict[str, Any]) -> Plan:
        return Plan(
            plan_id=str(record["plan_id"]), action=str(record["action"]), goal=str(record["goal"]),
            home=str(record["home"]),
            operations=tuple(Operation(**operation) for operation in record["operations"]),
            skipped=tuple((str(path), str(why)) for path, why in record.get("skipped", ())),
            duplicates=tuple(tuple(str(path) for path in group) for group in record.get("duplicates", ())),
            folders=tuple((str(folder), int(device), int(inode)) for folder, device, inode in record.get("folders", ())),
            made_at=float(record.get("made_at", 0.0)), batch=str(record.get("batch", "")),
            unchanged=int(record.get("unchanged", 0)),
            covers=tuple(int(index) for index in record.get("covers", ())),
        )

    def moves(self) -> list[Operation]:
        return [operation for operation in self.operations if operation.kind in {"move", "rename"}]


@dataclass
class Wanted:
    """A change asked for, before it is checked: ``kind`` "move" or "rename"."""

    kind: str
    source: PurePosixPath
    destination: PurePosixPath


@dataclass
class _Checks:
    home: Path
    guarded: tuple[Path, ...]
    projects: dict[PurePosixPath, bool] = field(default_factory=dict)


def guarded_paths(journal: Path) -> tuple[Path, ...]:
    """Voice OS's own folder and its file journal: never a source or a destination."""
    return ROOT.resolve(), journal.resolve()


def _secretish(name: str) -> bool:
    from voice_os.files import is_secret

    low = name.casefold()
    return (is_secret(Path(name)) or low.endswith(_SECRET_SUFFIXES)
            or (low.startswith("id_") and not low.endswith(".pub")))


def _in_project(checks: _Checks, folder: PurePosixPath) -> bool:
    """A folder of a project: a .git in it or in a folder above it, below home (a home kept in git is not a project)."""
    for depth in range(1, len(folder.parts) + 1):
        prefix = PurePosixPath(*folder.parts[:depth])
        if prefix not in checks.projects:
            checks.projects[prefix] = os.path.lexists(checks.home.joinpath(*prefix.parts, ".git"))
        if checks.projects[prefix]:
            return True
    return False


def protection(checks: _Checks, relative: PurePosixPath, *, folder: bool = False) -> str:
    """Why this file (or, with ``folder``, this folder) may not be moved, renamed or written into; "" when it may."""
    parts = relative.parts
    if not parts:
        return OWN if any(checks.home == guard for guard in checks.guarded) else ""
    if any(part.startswith(".") for part in parts):
        return HIDDEN
    if any(part in fileagent._SKIP for part in parts):
        return TOOL
    if any(_secretish(part) for part in parts) or any(part.casefold() in _SECRET_FOLDERS for part in parts[:-1]):
        return SECRET
    if len(parts) == 2 and parts[0] == "Documents" and fnmatch.fnmatchcase(parts[1].casefold(), KEPT):
        return KEPT_FILE
    full = checks.home.joinpath(*parts)
    if any(full == guard or full.is_relative_to(guard) for guard in checks.guarded):
        return OWN
    if _in_project(checks, relative if folder else relative.parent):
        return PROJECT
    return ""


def relative_to_home(home: Path, path: Path) -> PurePosixPath | None:
    """``path`` relative to home (home given resolved; home itself is "."), or None when it is not inside it."""
    for base in (home, home.resolve()):
        try:
            relative = Path(os.path.abspath(path)).relative_to(base)
        except ValueError:
            continue
        return PurePosixPath(relative.as_posix())
    return None


def organize_sources(home: Path, words: list[str], kind: str, inside: PurePosixPath) -> list[PurePosixPath]:
    """Visible files below home whose names hold every word as a whole word (_has_word), of the kind, not already
    inside ``inside``."""
    found: list[PurePosixPath] = []
    for path in fileagent.walk(home, depth=DEPTH):
        relative = relative_to_home(home, path)
        if relative is None or relative.parts[: len(inside.parts)] == inside.parts:
            continue
        name = _name_words(path.name)
        if all(_has_word(word, name) for word in words) and of_kind(path.name, kind):
            found.append(relative)
    return found


def folder_sources(home: Path, folder: PurePosixPath, kind: str) -> list[PurePosixPath]:
    """The plain files directly in a folder, of the kind, hidden ones left out; links are left for the checks."""
    found: list[PurePosixPath] = []
    with opened(home, folder) as descriptor:
        for name in sorted(os.listdir(descriptor), key=str.casefold):
            if name.startswith("."):
                continue
            try:
                info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
            except OSError:
                continue
            if (stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)) and of_kind(name, kind):
                found.append(folder / name)
    return found


def _entries(home: Path, folder: PurePosixPath) -> list[str]:
    with opened(home, folder) as descriptor:
        return os.listdir(descriptor)


def _hash(home: Path, relative: PurePosixPath, budget: list[float]) -> str:
    """SHA-256 of a file reached safely (O_NOFOLLOW everywhere); "" when it cannot be read within the budget."""
    with opened(home, relative.parent) as parent:
        descriptor = os.open(relative.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
        with os.fdopen(descriptor, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return ""
            digest = hashlib.sha256()
            while chunk := stream.read(1 << 20):
                budget[0] -= len(chunk)
                if budget[0] < 0 or time.monotonic() > budget[1]:
                    return ""
                digest.update(chunk)
    return digest.hexdigest()


def duplicates(home: Path, files: Sequence[tuple[PurePosixPath, int]], wanted: set[PurePosixPath]) -> list[tuple[str, ...]]:
    """Groups of files with the same content (same size first, then the same SHA-256) that hold a file of the plan."""
    by_size: dict[int, list[PurePosixPath]] = {}
    for relative, size in dict.fromkeys(files):
        if size > 0:
            by_size.setdefault(size, []).append(relative)
    budget = [float(DUPLICATE_BYTES), time.monotonic() + DUPLICATE_SECONDS]
    groups: list[tuple[str, ...]] = []
    for _size, same in sorted(by_size.items()):
        if len(same) < 2 or not wanted.intersection(same):
            continue
        by_digest: dict[str, list[PurePosixPath]] = {}
        for relative in same:
            try:
                digest = _hash(home, relative, budget)
            except OSError:
                continue
            if digest:
                by_digest.setdefault(digest, []).append(relative)
        for group in by_digest.values():
            if len(group) > 1 and wanted.intersection(group):
                groups.append(tuple(sorted(str(relative) for relative in group)))
    return sorted(groups)


def _downloading(home: Path, source: PurePosixPath) -> bool:
    """A file a browser still writes: Firefox keeps an empty file at the final name beside name.part."""
    for suffix in PARTIAL:
        try:
            lookup(home, source.parent / (source.name + suffix))
            return True
        except OSError:
            continue
    return False


def build(home: Path, action: str, goal: str, wanted: Sequence[Wanted], guarded: tuple[Path, ...], *,
          make: PurePosixPath | None = None, skipped: Sequence[tuple[str, str]] = ()) -> Plan | str:
    """Check every wanted change and settle collisions for the whole batch; the plan, or why there can be none."""
    checks = _Checks(home, guarded)
    left: list[tuple[str, str]] = list(skipped)
    folders: dict[PurePosixPath, tuple[int, int]] = {}
    for folder in dict.fromkeys(item.destination.parent for item in wanted):
        if folder == make:
            continue
        reason = protection(checks, folder, folder=True)
        if reason:
            return f"I will not put files in {_shown(folder)}: {reason}."
        try:
            info = lookup(home, folder) if folder.parts else os.stat(home, follow_symlinks=False)
        except OSError:
            return f"{_shown(folder)} is not a folder I can reach safely."
        if not stat.S_ISDIR(info.st_mode):
            return f"{_shown(folder)} is not a plain folder."
        folders[folder] = (info.st_dev, info.st_ino)
    make_device = 0
    if make is not None:
        reason = protection(checks, make, folder=True)
        if reason:
            return f"I will not make the folder {make}: {reason}."
        try:
            lookup(home, make)
            return f"{make} exists already."
        except FileNotFoundError:
            pass
        except OSError:
            return f"{make.parent} is not a folder I can reach safely."
        try:
            make_device = lookup(home, make.parent).st_dev if make.parent.parts else os.stat(home).st_dev
        except OSError:
            return f"{make.parent} is not a folder I can reach safely."
    candidates: list[tuple[Wanted, os.stat_result]] = []
    unchanged = 0
    for item in wanted:
        source = str(item.source)
        reason = protection(checks, item.source)
        if reason:
            left.append((source, reason))
            continue
        if not plain_name(item.source.name):
            left.append((source, ODD_NAME))
            continue
        if item.source.name.casefold().endswith(PARTIAL) or _downloading(home, item.source):
            left.append((source, DOWNLOADING))
            continue
        try:
            info = lookup(home, item.source)
        except OSError:
            left.append((source, UNREACHABLE))
            continue
        if stat.S_ISLNK(info.st_mode):
            left.append((source, LINK))
            continue
        if not stat.S_ISREG(info.st_mode):
            left.append((source, NOT_PLAIN))
            continue
        if item.destination == item.source:
            unchanged += 1
            continue
        if not plain_name(item.destination.name):
            left.append((source, ODD_NAME))
            continue
        reason = protection(checks, item.destination)
        if reason:
            left.append((source, f"the new name is {reason}"))
            continue
        device = make_device if item.destination.parent == make else folders[item.destination.parent][0]
        if info.st_dev != device:
            left.append((source, ANOTHER_DISK))
            continue
        candidates.append((item, info))
    # Collisions, for the whole batch at once: nothing depends on the order the changes would run in.
    targets = Counter((item.destination.parent, item.destination.name.casefold()) for item, _info in candidates)
    listed = {folder: _entries(home, folder) for folder in folders}
    settled: list[tuple[Wanted, os.stat_result]] = []
    for item, info in candidates:
        folder, name = item.destination.parent, item.destination.name
        if targets[(folder, name.casefold())] > 1:
            left.append((str(item.source), SAME_NEW_NAME))
            continue
        there = listed.get(folder, [])
        own = item.source.name if item.source.parent == folder else None
        if name in there:
            left.append((str(item.source), TAKEN))
            continue
        if any(entry.casefold() == name.casefold() and entry != own for entry in there):
            left.append((str(item.source), CASE_TAKEN))
            continue
        settled.append((item, info))
    if len(settled) > MAX_OPERATIONS:
        return f"That is {len(settled)} files; I change at most {MAX_OPERATIONS} at once. Ask for a smaller set."
    operations: list[Operation] = []
    if make is not None and any(item.destination.parent == make for item, _info in settled):
        operations.append(Operation("folder", "", str(make)))
    for item, info in sorted(settled, key=lambda pair: str(pair[0].source).casefold()):
        operations.append(Operation(item.kind, str(item.source), str(item.destination), info.st_dev, info.st_ino,
                                    info.st_size, info.st_mtime_ns))
    files = [(item.source, info.st_size) for item, info in candidates]
    for folder, names in listed.items():
        for name in names:
            relative = folder / name
            try:
                info = lookup(home, relative)
            except OSError:
                continue
            if stat.S_ISREG(info.st_mode) and not name.startswith("."):
                files.append((relative, info.st_size))
    same = duplicates(home, files, {item.source for item, _info in candidates})
    return Plan(uuid.uuid4().hex[:12], action, goal, str(home), tuple(operations), tuple(sorted(left)), tuple(same),
                tuple(sorted((str(folder), device, inode) for folder, (device, inode) in folders.items())),
                time.time(), unchanged=unchanged)


def _shown(folder: PurePosixPath) -> str:
    return str(folder) if folder.parts else "your home folder"


def place_name(folder: str) -> str:
    """A folder as said: its path below home, or "your home folder"."""
    return _shown(PurePosixPath(folder))


def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def skipped_line(skipped: Sequence[tuple[str, str]]) -> str:
    """"1 skipped: name taken." or "3 skipped: 2 name taken, 1 protected: hidden." ("" for none)."""
    if not skipped:
        return ""
    reasons = Counter(why for _path, why in skipped)
    if len(reasons) == 1:
        return f"{len(skipped)} skipped: {next(iter(reasons))}."
    return f"{len(skipped)} skipped: " + ", ".join(f"{count} {why}" for why, count in reasons.most_common()) + "."


def summary(plan: Plan) -> str:
    """What the plan does, in one short sentence that reads after "Say approve to"; then what it leaves out."""
    moves = plan.moves()
    places = sorted({str(PurePosixPath(operation.destination).parent) for operation in moves})
    made = [operation.destination for operation in plan.operations if operation.kind == "folder"]
    renamed = [operation for operation in moves if operation.kind == "rename"]
    moved = [operation for operation in moves if operation.kind == "move"]
    parts: list[str] = []
    if plan.action == "undo":
        removed = [operation.source for operation in plan.operations if operation.kind == "unfolder"]
        folders = (f"the folder {removed[0]} if it is empty" if len(removed) == 1 else
                   f"the {len(removed)} folders it made if they are empty")
        if not moves:
            parts.append(f"remove {folders}")
        else:
            line = f"put {_plural(len(moves), 'file')} back where {'it was' if len(moves) == 1 else 'they were'}"
            parts.append(line + (f", and remove {folders}" if removed else ""))
    else:
        if moved:
            where = place_name(places[0]) if len(places) == 1 else f"{len(places)} folders"
            parts.append(f"move {_plural(len(moved), 'file')} into {where}" + (", a new folder" if made else ""))
        if renamed:
            folder = {str(PurePosixPath(operation.source).parent) for operation in renamed}
            where = f" in {place_name(next(iter(folder)))}" if len(folder) == 1 else ""
            parts.append(f"rename {_plural(len(renamed), 'file')}{where}")
    line = " and ".join(parts) + "."
    left = skipped_line(plan.skipped)
    if plan.action == "undo" and left:
        left = left.replace(" skipped:", " staying where they are:" if len(plan.skipped) > 1 else " staying where it is:")
    extra = [left] if left else []
    if plan.unchanged:
        extra.append(f"{_plural(plan.unchanged, 'file')} already {'has' if plan.unchanged == 1 else 'have'} "
                     "a consistent name.")
    if plan.duplicates:
        count = sum(len(group) for group in plan.duplicates)
        extra.append(f"{count} files hold the same content as another; every copy is kept.")
    return " ".join([line, *extra])


def shown(text: str) -> str:
    """Text safe to print on one line: undecodable bytes and control characters written as escapes, so a file's name
    can never add or fake a line of the list."""
    text = text.encode("utf-8", "backslashreplace").decode("utf-8")
    return _ODD.sub(lambda found: f"\\x{ord(found.group()):02x}", text)


def listing(plan: Plan, made_for: str) -> str:
    """The full plan as text: every change, every skipped file and why, and the duplicates. Every name is escaped."""
    lines = [f"Voice OS file plan {plan.plan_id}, made {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(plan.made_at))}",
             f"Asked: {shown(made_for)}", f"Home folder: {shown(plan.home)}",
             "Nothing changes before you say approve." + (
                 "" if plan.action == "undo" else " Afterwards, say put everything back to undo it."), ""]
    for kind, title in (("folder", "Make folder"), ("move", "Move"), ("rename", "Rename"),
                        ("unfolder", "Remove folder if empty")):
        chosen = [operation for operation in plan.operations if operation.kind == kind]
        if not chosen:
            continue
        lines.append(f"{title} ({len(chosen)}):")
        for operation in chosen:
            if kind == "folder":
                lines.append(f"  {shown(operation.destination)}")
            elif kind == "unfolder":
                lines.append(f"  {shown(operation.source)}")
            else:
                lines.append(f"  {shown(operation.source)}  ->  {shown(operation.destination)}")
        lines.append("")
    if plan.skipped:
        lines.append(f"{'Staying where they are' if plan.action == 'undo' else 'Skipped'} ({len(plan.skipped)}):")
        lines += [f"  {shown(path)}: {shown(why)}" for path, why in plan.skipped]
        lines.append("")
    if plan.duplicates:
        lines.append("Same content (every copy is kept):")
        lines += [f"  {' = '.join(shown(path) for path in group)}" for group in plan.duplicates]
        lines.append("")
    if not plan.operations:
        lines.append("Nothing to change.")
    return "\n".join(lines) + "\n"
