"""Visible motion: the pointer glides to where Voice OS clicks or scrolls, and typing is paced.

Working without a mouse and keyboard, the person still needs to see where
Voice OS is acting. Before a click or a scroll the pointer travels along a
minimum-jerk path (Flash & Hogan, 1985, "The coordination of arm movements:
an experimentally confirmed mathematical model", J. Neurosci. 5(7)): the
position follows s(τ) = 10τ³ − 15τ⁴ + 6τ⁵ for τ in [0, 1], which starts and
ends at rest the way a hand-moved mouse does. Scroll clicks are spaced so
the page visibly rolls, and typed text is paced so each character appears.

All of it is one xdotool call per motion (xdotool chains commands), so a
glide costs one process. Settings live in config/agent.txt:

    animate yes            pointer glides and paced scrolling (no: jump straight there)
    glide_ms 320           duration of a glide
    typing_delay_ms 28     pause between typed characters (xdotool type --delay)
    scroll_delay_ms 70     pause between wheel clicks
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from voice_os.paths import ROOT

AGENT_FILE = ROOT / "config" / "agent.txt"
GLIDE_RATE_HZ = 60
MAX_GLIDE_MS = 1200


@dataclass(frozen=True)
class MotionSettings:
    animate: bool = True
    glide_ms: int = 320
    typing_delay_ms: int = 28
    scroll_delay_ms: int = 70


def load_motion(path: Path = AGENT_FILE) -> MotionSettings:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return MotionSettings()
    from voice_os.report import setting_line

    values: dict[str, str] = {}
    for line in lines:
        parts = setting_line(line)  # "glide-ms 320" and "glide_ms=320" as "glide_ms 320" (fix round 3)
        if len(parts) >= 2:
            values[parts[0]] = parts[1]
    base = MotionSettings()

    def number(name: str, default: int, top: int) -> int:
        raw = values.get(name, "")
        return min(int(raw), top) if raw.isdigit() else default

    animate = values.get("animate", "yes") not in {"no", "off", "false"}
    return MotionSettings(
        animate=animate,
        glide_ms=number("glide_ms", base.glide_ms, MAX_GLIDE_MS),
        typing_delay_ms=number("typing_delay_ms", base.typing_delay_ms, 200),
        scroll_delay_ms=number("scroll_delay_ms", base.scroll_delay_ms, 400),
    )


def minimum_jerk(tau: float) -> float:
    """Normalised position at normalised time ``tau`` (0 → 0, 1 → 1, zero speed and acceleration at both ends)."""
    tau = min(max(tau, 0.0), 1.0)
    return tau**3 * (10 - 15 * tau + 6 * tau**2)


def glide_path(start: tuple[int, int], end: tuple[int, int], duration_ms: int,
               rate_hz: int = GLIDE_RATE_HZ) -> list[tuple[int, int]]:
    """Points from ``start`` to ``end`` (end included, start not), one per frame; short hops are one point."""
    distance = math.dist(start, end)
    frames = max(1, int(duration_ms * rate_hz / 1000))
    if distance < 4 or duration_ms <= 0:
        return [end]
    # Short moves need fewer frames; a frame per 6 pixels is smooth to the eye.
    frames = min(frames, max(2, int(distance / 6)))
    points: list[tuple[int, int]] = []
    for frame in range(1, frames + 1):
        s = minimum_jerk(frame / frames)
        point = (round(start[0] + (end[0] - start[0]) * s), round(start[1] + (end[1] - start[1]) * s))
        if not points or point != points[-1]:
            points.append(point)
    if points[-1] != end:
        points.append(end)
    return points


def glide_args(path: list[tuple[int, int]], duration_ms: int) -> list[str]:
    """xdotool arguments that walk ``path`` in about ``duration_ms`` (absolute screen coordinates)."""
    if not path:
        return []
    pause = max(duration_ms / 1000 / len(path), 0.0)
    args: list[str] = []
    for index, (x, y) in enumerate(path):
        args += ["mousemove", str(x), str(y)]
        if index < len(path) - 1 and pause > 0:
            args += ["sleep", f"{pause:.3f}"]
    return args
