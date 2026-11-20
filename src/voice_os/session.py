"""Writing session. Remembers fields, sheets, and any install still in progress."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from voice_os.paths import SESSION, write_private


@dataclass
class Target:
    kind: str
    field_index: int = 0
    sheet_name: str = ""
    sheet_index: int = 0
    app: str = ""
    window_id: int | None = None
    window_title: str = ""
    typed: str = ""
    chunks: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Target:
        known: dict[str, Any] = {key: data.get(key, default) for key, default in (
            ("kind", "field"),
            ("field_index", 0),
            ("sheet_name", ""),
            ("sheet_index", 0),
            ("app", ""),
            ("window_id", None),
            ("window_title", ""),
            ("typed", ""),
            ("chunks", []),
        )}
        return cls(**known)


@dataclass
class Session:
    mode: str = "idle"
    current: int = -1
    targets: list[Target] = field(default_factory=list)
    pending_extension: dict[str, Any] | None = None
    path: Path = field(default_factory=lambda: SESSION)
    # False for a read-only or dry-run listen session (voice_os.engine): kept in memory, its file never written (the
    # auth review's Info 5).
    persist: bool = True

    @classmethod
    def load(cls, path: Path | None = None) -> Session:
        path = path or SESSION
        session = cls(path=path)
        if not path.exists():
            return session
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return session
        session.mode = data.get("mode") or "idle"
        session.current = int(data.get("current", -1))
        session.targets = [Target.from_dict(item) for item in data.get("targets") or []]
        session.pending_extension = data.get("pending_extension")
        if session.current >= len(session.targets):
            session.current = len(session.targets) - 1
        return session

    def save(self) -> None:
        if not self.persist:
            return
        payload = {
            "mode": self.mode,
            "current": self.current,
            "targets": [asdict(target) for target in self.targets],
            "pending_extension": self.pending_extension,
        }
        # It holds typed words: mode 600, and replaced whole so a crash never leaves half a file.
        write_private(self.path, json.dumps(payload, indent=2))

    @property
    def target(self) -> Target | None:
        if 0 <= self.current < len(self.targets):
            return self.targets[self.current]
        return None

    def begin_writing(self, window_id: int | None, title: str, app: str, fresh: bool = False) -> Target:
        self.mode = "writing"
        current = self.target
        if not fresh and current is not None and current.window_id == window_id:
            self.save()
            return current
        target = Target(kind="field", field_index=0, app=app, window_id=window_id, window_title=title)
        self.targets.append(target)
        self.current = len(self.targets) - 1
        self.save()
        return target

    def append_text(self, text: str) -> None:
        target = self._require()
        target.typed += text
        target.chunks.append(text)
        self.save()

    def pop_chunk(self) -> str | None:
        target = self.target
        if target is None or not target.chunks:
            return None
        chunk = target.chunks.pop()
        target.typed = "".join(target.chunks)
        self.save()
        return chunk

    def move_field(self, index: int) -> Target:
        index = max(0, index)
        window = self.target
        for position, target in enumerate(self.targets):
            if target.kind == "field" and target.field_index == index and _same_window(target, window):
                self.current = position
                self.mode = "writing"
                self.save()
                return target
        created = Target(
            kind="field",
            field_index=index,
            app=window.app if window else "",
            window_id=window.window_id if window else None,
            window_title=window.window_title if window else "",
        )
        self.targets.append(created)
        self.current = len(self.targets) - 1
        self.mode = "writing"
        self.save()
        return created

    def move_sheet(self, name: str = "", delta: int = 0) -> Target:
        window = self.target
        current_index = window.sheet_index if window and window.kind == "sheet" else -1
        sheet_index = current_index + delta
        if name:
            for position, target in enumerate(self.targets):
                if target.kind == "sheet" and target.sheet_name.lower() == name.lower() and _same_window(target, window):
                    self.current = position
                    self.mode = "writing"
                    self.save()
                    return target
        elif delta:
            for position, target in enumerate(self.targets):
                if target.kind == "sheet" and target.sheet_index == sheet_index and _same_window(target, window):
                    self.current = position
                    self.mode = "writing"
                    self.save()
                    return target
        created = Target(
            kind="sheet",
            sheet_name=name,
            sheet_index=max(0, sheet_index if delta else (window.sheet_index if window else 0)),
            app=window.app if window else "",
            window_id=window.window_id if window else None,
            window_title=window.window_title if window else "",
        )
        self.targets.append(created)
        self.current = len(self.targets) - 1
        self.mode = "writing"
        self.save()
        return created

    def select(self, field: int | None = None, sheet: str = "") -> Target | None:
        if field is not None:
            for position, target in enumerate(self.targets):
                if target.kind == "field" and target.field_index == field:
                    self.current = position
                    self.mode = "writing"
                    self.save()
                    return target
            if self.target is not None or self.targets:
                return self.move_field(field)
            return None
        if sheet:
            for position, target in enumerate(self.targets):
                if target.kind == "sheet" and target.sheet_name.lower() == sheet.lower():
                    self.current = position
                    self.mode = "writing"
                    self.save()
                    return target
            return self.move_sheet(name=sheet)
        if self.target is not None:
            self.mode = "writing"
            self.save()
            return self.target
        if self.targets:
            self.current = len(self.targets) - 1
            self.mode = "writing"
            self.save()
            return self.target
        return None

    def _require(self) -> Target:
        target = self.target
        if target is None:
            raise RuntimeError("No writing target.")
        return target


def _same_window(target: Target, window: Target | None) -> bool:
    if window is None or window.window_id is None or target.window_id is None:
        return True
    return target.window_id == window.window_id
