"""Where the console reads from: the state files of one state folder (the project's state/ unless told otherwise).

The console only reads these files. Nothing here creates, opens for writing or changes a file.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from voice_os.paths import AUDIT


@dataclass(frozen=True)
class Sources:
    """The state files under ``state`` that the console shows."""

    state: Path

    @property
    def audit(self) -> Path:
        """Every step's record, one JSON object per line (voice_os.audit.AuditLog). The name is the runtime's own
        (voice_os.paths.AUDIT); the console only reads the file."""
        return self.state / AUDIT.name

    @property
    def tasks(self) -> Path:
        """The task store (voice_os.taskstore), SQLite."""
        return self.state / "tasks.sqlite3"

    @property
    def panel_log(self) -> Path:
        """The Voice OS window's own log: starts, stops and what the speech engine warns about."""
        return self.state / "logs" / "panel.log"

    @property
    def memory_log(self) -> Path:
        """A memory sample each minute (voice_os.memwatch): ``<time> rss_kib=… helpers_kib=… available_kib=…``."""
        return self.state / "logs" / "memory.log"

    @property
    def model_usage(self) -> Path:
        """One JSON line per model call: provider, model, ok, seconds, tokens, cost (voice_os.llm)."""
        return self.state / "logs" / "model-usage.jsonl"
