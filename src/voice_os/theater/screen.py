"""The movie OS's screen geometry, shared by the episode generator (where the pointer goes) and the player (where
things are drawn): one logical 1280×800 screen, scaled as a whole by the player, so a pointer target computed here
lands on the element drawn there. The metrics travel inside each episode (``episode["screen"]``)."""

from __future__ import annotations

from typing import Any

WIDTH, HEIGHT = 1280, 800
TOP_BAR = 28
TITLE = 30
DOCK_APPS = ("files", "browser", "editor", "terminal", "chat", "settings", "dashboard")
DOCK_ICON, DOCK_GAP, DOCK_Y = 46, 14, 742
WINDOWS: dict[str, tuple[int, int, int, int]] = {
    "files": (60, 64, 640, 520), "browser": (150, 46, 960, 650), "editor": (70, 40, 1140, 680),
    "terminal": (600, 404, 640, 300), "chat": (884, 56, 360, 600), "settings": (240, 80, 780, 540),
    "dashboard": (100, 50, 1080, 664),
}
METRICS: dict[str, int] = {
    "top_bar": TOP_BAR, "title": TITLE, "dock_icon": DOCK_ICON, "dock_gap": DOCK_GAP, "dock_y": DOCK_Y,
    "files_path": 34, "files_tree": 210, "files_row": 24, "files_list_row": 26, "files_indent": 14,
    "tab_h": 34, "tab_w": 176, "address": 36,
    "activity": 44, "side": 250, "editor_tab_h": 32, "editor_tab_w": 160, "gutter": 52, "line": 19, "status": 22,
    "side_row": 24, "term_line": 18, "chat_header": 38, "chat_input": 52,
    "settings_side": 196, "settings_row": 38, "control_row": 58,
    "dash_left": 170, "dash_top": 120, "dash_row": 54,
}


def screen_json() -> dict[str, Any]:
    return {"width": WIDTH, "height": HEIGHT, "dock": list(DOCK_APPS), "windows": {key: list(value) for key, value
                                                                                 in WINDOWS.items()},
            "metrics": dict(METRICS)}


def dock_icon(app: str) -> tuple[float, float]:
    """Centre of ``app``'s dock icon."""
    total = len(DOCK_APPS) * DOCK_ICON + (len(DOCK_APPS) - 1) * DOCK_GAP
    left = (WIDTH - total) / 2
    index = DOCK_APPS.index(app)
    return left + DOCK_ICON / 2 + index * (DOCK_ICON + DOCK_GAP), DOCK_Y + DOCK_ICON / 2


def title_bar(rect: tuple[int, int, int, int]) -> tuple[float, float]:
    x, y, w, _ = rect
    return x + w * 0.45, y + TITLE / 2


def at(rect: tuple[int, int, int, int], dx: float, dy: float) -> tuple[float, float]:
    """A point inside ``rect``: offsets from its top-left corner, kept on the screen."""
    x, y, w, h = rect
    return min(WIDTH - 4, max(4, x + min(dx, w - 6))), min(HEIGHT - 4, max(4, y + min(dy, h - 6)))
