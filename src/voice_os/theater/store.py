"""Episodes kept as memories: ``<state>/theater/memories/<id>.json`` and ``index.json`` beside them.

The store only ever names its own files: an id must match ``ep-`` and twelve hexadecimal digits (ID) before it
becomes a path, a file is read or removed only when it is a regular file directly inside the memories folder (no
symlink), and the index is rebuilt from those files when it is missing or unreadable. Writes go through
:func:`voice_os.paths.write_private` (mode 600, atomic rename). A lock keeps the console's threads from interleaving
index updates, and a file lock other processes (review of fb898c3); a memory on disk that the index misses is listed
after a rebuild.
"""

from __future__ import annotations

import builtins
import fcntl
import json
import os
import re
import threading
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from voice_os.paths import write_private

ID = re.compile(r"^ep-[0-9a-f]{12}$")
INDEX_SCHEMA = "aios.theater-memories/1"
MAX_BYTES = 32 * 1024 * 1024
_LOCK = threading.Lock()


class StoreError(ValueError):
    """An id that is not a memory id, or a memory that is not there."""


def valid_id(memory_id: str) -> bool:
    return isinstance(memory_id, str) and bool(ID.match(memory_id))


def entry_of(episode: dict[str, Any], created: str) -> dict[str, Any]:
    company = episode.get("company", {})
    persona = episode.get("persona", {})
    version = episode.get("version", {})
    project = episode.get("project", {})
    quarter = episode.get("quarter")
    label = next((row.get("label") for row in episode.get("lifecycle", {}).get("quarters", [])
                  if row.get("n") == quarter), "")
    return {"id": episode["id"], "title": episode.get("title", ""), "subtitle": episode.get("subtitle", ""),
            "persona": persona.get("kind", ""), "persona_name": persona.get("name", ""),
            "persona_title": persona.get("title", ""), "project": project.get("name", ""),
            "slug": project.get("slug", ""), "version": version.get("short", ""), "commit": version.get("commit", ""),
            "company": company.get("name", ""), "city": company.get("office", {}).get("city", ""),
            "quarter": quarter, "quarter_label": label, "seed": episode.get("seed"),
            "events": len(episode.get("events", [])), "duration": episode.get("duration"), "created": created}


class Memories:
    def __init__(self, state: Path) -> None:
        self.folder = state / "theater" / "memories"

    def path_of(self, memory_id: str) -> Path:
        if not valid_id(memory_id):
            raise StoreError("not a memory id (ep- and twelve hexadecimal digits)")
        return self.folder / f"{memory_id}.json"

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """This process's threads and every other process (the command line, the console) one at a time on the
        index (review of fb898c3: two writers at once lost an entry)."""
        with _LOCK:
            self.folder.mkdir(parents=True, exist_ok=True)
            descriptor = os.open(self.folder / ".lock", os.O_CREAT | os.O_RDWR, 0o600)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX)
                yield
            finally:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
                os.close(descriptor)

    def _own(self, path: Path) -> bool:
        return path.parent == self.folder and not path.is_symlink() and path.is_file()

    def _write_index(self, entries: list[dict[str, Any]], skipped: Iterable[str] = ()) -> None:
        # "skipped": memory files a rebuild could not read, so a listing does not rebuild for them every time
        # (review re-check of 0139db7).
        write_private(self.folder / "index.json", json.dumps(
            {"schema": INDEX_SCHEMA, "memories": entries, "skipped": sorted(skipped)}, ensure_ascii=False,
            indent=1) + "\n")

    def _read_index(self) -> list[dict[str, Any]] | None:
        path = self.folder / "index.json"
        try:
            if not self._own(path):
                return None
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict) or data.get("schema") != INDEX_SCHEMA or not isinstance(data.get("memories"),
                                                                                              list):
            return None
        return [entry for entry in data["memories"] if isinstance(entry, dict) and valid_id(str(entry.get("id")))]

    def _skipped(self) -> set[str]:
        """The ids the last rebuild could not read, as the index records them."""
        try:
            data = json.loads((self.folder / "index.json").read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return set()
        listed = data.get("skipped") if isinstance(data, dict) else None
        return {item for item in listed if isinstance(item, str) and valid_id(item)} if isinstance(listed, list) else set()

    def _rebuild(self) -> list[dict[str, Any]]:
        return self._rebuilt()[0]

    def _rebuilt(self) -> tuple[list[dict[str, Any]], set[str]]:
        """The entries of every readable memory file, and the ids of those that could not be read."""
        entries = []
        skipped: set[str] = set()
        if self.folder.is_dir():
            for path in sorted(self.folder.glob("ep-*.json")):
                if not valid_id(path.stem) or not self._own(path):
                    continue
                try:
                    episode = self._load_path(path)
                except StoreError:
                    skipped.add(path.stem)
                    continue
                created = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
                entries.append(entry_of(episode, created))
        return entries, skipped

    def list(self) -> builtins.list[dict[str, Any]]:  # builtins: the method's own name hides list
        """The memories, newest first."""
        if not self.folder.is_dir():
            return []  # a listing creates nothing
        with self._locked():
            entries = self._read_index()
            on_disk = {path.stem for path in self.folder.glob("ep-*.json") if valid_id(path.stem)}
            known = {str(entry["id"]) for entry in entries or ()} | self._skipped()
            if entries is None or not on_disk <= known:
                # No index, or a memory the index misses (written by another process at the same moment): rebuilt.
                entries, skipped = self._rebuilt()
                if entries or skipped:
                    self._write_index(entries, skipped)
        return sorted(entries, key=lambda entry: (str(entry.get("created", "")), str(entry["id"])), reverse=True)

    def keep(self, episode: dict[str, Any], created: datetime | None = None) -> dict[str, Any]:
        """Write ``episode`` as a memory (replacing one with the same id) and return its index entry."""
        path = self.path_of(str(episode.get("id", "")))
        moment = (created or datetime.now(timezone.utc)).isoformat(timespec="seconds")
        with self._locked():
            write_private(path, json.dumps(episode, ensure_ascii=False, separators=(",", ":")) + "\n")
            entries = [entry for entry in (self._read_index() or self._rebuild()) if entry["id"] != episode["id"]]
            entry = entry_of(episode, moment)
            entries.append(entry)
            self._write_index(entries, self._skipped())
        return entry

    def _load_path(self, path: Path) -> dict[str, Any]:
        try:
            if path.stat().st_size > MAX_BYTES:
                raise StoreError("the memory is too large to load")
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise StoreError(f"the memory cannot be read: {error}") from error
        if not isinstance(data, dict) or data.get("schema") != "aios.episode/1":
            raise StoreError("the memory is not an aios.episode/1 episode")
        # Every episode is generated (voice_os.theater.episode): one kept before the field existed, or a file that
        # says otherwise, still reads as simulated (WS09-D3).
        data["simulated"] = True
        return data

    def load(self, memory_id: str) -> dict[str, Any]:
        path = self.path_of(memory_id)
        if not self._own(path):
            raise StoreError(f"no memory {memory_id}")
        return self._load_path(path)

    def delete(self, memory_id: str) -> bool:
        """Remove memory ``memory_id`` (its file and its index entry); False when there was none."""
        path = self.path_of(memory_id)
        with self._locked():
            existed = self._own(path)
            if existed:
                path.unlink()
            entries = self._read_index()
            if entries is not None and any(entry["id"] == memory_id for entry in entries):
                self._write_index([entry for entry in entries if entry["id"] != memory_id], self._skipped())
        return existed
