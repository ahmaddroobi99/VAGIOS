"""Permission check. The tier is computed by the caller, never read from a model."""

from __future__ import annotations


def gate(tier: int, *, read_only: bool, dry_run: bool) -> str:
    """Return allow, preview, confirm, confirm_echo, or block."""
    if tier >= 4:
        return "block"
    if dry_run:
        return "preview"
    if read_only and tier > 0:
        return "block"
    if tier >= 3:
        return "confirm_echo"
    if tier >= 2:
        return "confirm"
    return "allow"
