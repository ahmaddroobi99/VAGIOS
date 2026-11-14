"""The actor's parts in a read-only or dry-run session (voice_os.policy.persists), kept in memory for that session.

- ``SessionOnlyPilot``: the autopilot still reads a plan kept in state/autopilot.json ("continue the plan"), but never
  writes a plan there nor removes the file when a plan ends.
- ``quiet``: a model's telemetry off: no line to state/logs/model-usage.jsonl (voice_os.llm.CloudModel.usage) and none
  to state/logs/models.jsonl (voice_os.models.ModelManager.metrics), for a chain and every model in it.

The stores' own session-only form is voice_os.sessiononly (imported by them, below the autopilot, so not here).
"""

from __future__ import annotations

from typing import Any, TypeVar

from voice_os.autopilot import Autopilot, Session

Model = TypeVar("Model")


class SessionOnlyPilot(Autopilot):
    """The plan in hand lives in memory for the session only."""

    def save(self, session: Session) -> None:
        return

    def _forget(self) -> None:
        return


def quiet(model: Model) -> Model:
    """``model`` with its telemetry off, as given (None stays None)."""
    seen: set[int] = set()

    def walk(item: Any) -> None:
        if item is None or id(item) in seen:
            return
        seen.add(id(item))
        if hasattr(item, "usage"):
            item.usage = None
        manager = getattr(item, "manager", None)
        if manager is not None and hasattr(manager, "metrics"):
            manager.metrics = None
        for inner in list(getattr(item, "models", None) or []):
            walk(inner)
        for chain in dict(getattr(item, "routes", None) or {}).values():
            for inner in chain:
                walk(inner)

    walk(model)
    return model
