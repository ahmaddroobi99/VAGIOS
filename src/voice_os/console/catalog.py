"""The capability catalogue the console shows: every capability the runtime knows, with its tier and contract.

Read from the code, as scripts/capability_catalog.py reads it for docs/CAPABILITIES.md: the capabilities of
voice_os.installcap.browser_capabilities (the registry, packs included, and install_extension), the pack each comes
from (voice_os.packs), and the contract fields. The C1 fields (``effects``, ``category``, ``reversible``,
``rollback``) are shown when the Capability has them, so the page shows effects once the registry declares them.

The registry is imported the first time the catalogue is asked for, not when the console starts, and kept.
"""

from __future__ import annotations

import threading
from typing import Any

_lock = threading.Lock()
_cached: dict[str, Any] | None = None
# The contract fields copied as they are, and the C1 fields copied when a Capability has them.
_FIELDS = ("tier", "timeout_s", "retry_limit", "idempotent", "verify_level", "method", "target_kind", "expects",
           "private")
_C1_FIELDS = ("category", "reversible", "rollback")


def entry(capability: Any, pack: str) -> dict[str, Any]:
    """One capability as the page shows it."""
    item: dict[str, Any] = {"name": str(capability.name), "pack": pack,
                            "arguments": sorted(str(name) for name in capability.arguments)}
    for name in _FIELDS:
        item[name] = getattr(capability, name, None)
    effects = getattr(capability, "effects", None)
    if effects is not None:
        item["effects"] = sorted(str(getattr(kind, "value", kind)) for kind in effects)
    for name in _C1_FIELDS:
        value = getattr(capability, name, None)
        if value is not None:
            item[name] = str(getattr(value, "value", value))
    stores = getattr(capability, "stores", None)
    if isinstance(stores, bool):
        item["stores"] = stores
    return item


def build() -> dict[str, Any]:
    """The catalogue from the code now; ``error`` says why there is none."""
    try:
        from voice_os import packs
        from voice_os.installcap import browser_capabilities

        capabilities = browser_capabilities()
        owner = {capability.name: pack.name for pack in packs.packs() for capability in pack.capabilities}
    except Exception as exc:  # noqa: BLE001 - the page says why, the console keeps running
        return {"capabilities": [], "count": 0, "error": f"{type(exc).__name__}: {exc}"[:400]}
    items = [entry(capability, owner.get(name, "")) for name, capability in capabilities.items()]
    items.sort(key=lambda item: (item["tier"] if isinstance(item["tier"], int) else 9, item["name"]))
    return {"capabilities": items, "count": len(items), "packs": len(set(owner.values())),
            "with_effects": sum("effects" in item for item in items), "error": ""}


def catalog() -> dict[str, Any]:
    """The catalogue, built once."""
    global _cached
    with _lock:
        if _cached is None or _cached.get("error"):
            _cached = build()
        return _cached
