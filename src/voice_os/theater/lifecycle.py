"""The five-year product lifecycle: 20 quarters on three tracks (software, hardware, operations), extrapolated from the
growth of the design's versions. It is a projection, labelled so wherever it is shown, never a statement of fact.

Method:

1. Growth rate: ordinary least squares of ln(lines) on time (days since the first version) over the versions in the
   project's index (a bootstrap version under 2 % of the largest is left out), in closed form (slope b = Σ(x−x̄)(y−ȳ) / Σ(x−x̄)², R² = 1 − SS_res/SS_tot). The slope is a
   continuous growth rate per day. With one usable version, or versions less than a day apart, there is no fit and a
   prior quarterly rate (PRIOR_QUARTERLY) is used, and the result says so.
2. Quarterly rate g = e^{b·91.31} − 1, clamped to [MIN_QUARTERLY, MAX_QUARTERLY]: a young repository's first weeks
   grow faster than any five-year product, and a shrinking history still ships something.
3. Projection: logistic (Verhulst) growth from the chosen version's size s0, rate ρ = ln(1+g) per quarter, carrying
   capacity K = CAPACITY·s0, so growth slows as the product matures: s(q) = K / (1 + (K/s0 − 1)·e^{−ρ(q−q0)}).
   Modules grow as (s/s0)^0.8 and components as (s/s0)^0.5 (a product adds modules faster than top-level parts).
4. Phases per track come from a fixed plan (PLAN) anchored at the first version's date; staffing per quarter is the
   phase's base headcount scaled by how far the projected size has come towards K.

A quarter that holds a real version is "observed" (its size is that version's); every other quarter is projected.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from voice_os.theater.design import Design, Point, point_of

QUARTER_DAYS = 365.25 / 4
QUARTERS = 20
TRACKS = ("software", "hardware", "operations")
PRIOR_QUARTERLY = 0.18
MIN_QUARTERLY = 0.03
MAX_QUARTERLY = 0.45
CAPACITY = 9.0
SEED_SHARE = 0.02
LABEL = "Projection"

# (first quarter, last quarter, phase, milestone at the phase's first quarter or ""), quarters numbered 1..20.
PLAN: dict[str, tuple[tuple[int, int, str, str], ...]] = {
    "software": ((1, 1, "discovery", "discovery"), (2, 3, "prototype", "prototype"), (4, 5, "MVP", "MVP"),
                 (6, 7, "beta", "beta"), (8, 10, "1.0 release", "1.0"), (11, 16, "scale", "scale"),
                 (17, 20, "maintenance", "maintenance")),
    "hardware": ((1, 4, "concept study", ""), (5, 7, "prototype boards", "hardware prototype"),
                 (8, 10, "pilot run", "hardware pilot"), (11, 13, "certification", "certification"),
                 (14, 17, "production ramp", "production ramp"), (18, 20, "sustaining", "sustaining")),
    "operations": ((1, 5, "internal tools", ""), (6, 8, "beta support", "support desk"),
                   (9, 12, "launch and on-call", "on-call rotation"), (13, 16, "fleet operations", "fleet operations"),
                   (17, 20, "maintenance", "maintenance")),
}
STAFF = {"discovery": 3, "prototype": 5, "MVP": 8, "beta": 10, "1.0 release": 12, "scale": 16, "maintenance": 9,
         "concept study": 1, "prototype boards": 3, "pilot run": 5, "certification": 6, "production ramp": 8,
         "sustaining": 4, "internal tools": 1, "beta support": 3, "launch and on-call": 6, "fleet operations": 10}


@dataclass(frozen=True)
class Fit:
    points: int
    rate_per_day: float | None
    r2: float | None


def least_squares(xs: Sequence[float], ys: Sequence[float]) -> tuple[float, float, float] | None:
    """Slope, intercept and R² of the ordinary least-squares line through (xs, ys); None when x does not vary."""
    count = len(xs)
    if count < 2:
        return None
    mean_x, mean_y = sum(xs) / count, sum(ys) / count
    sxx = sum((x - mean_x) ** 2 for x in xs)
    if sxx < 1.0:  # under a day of spread: no rate can be read from it
        return None
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True)) / sxx
    intercept = mean_y - slope * mean_x
    total = sum((y - mean_y) ** 2 for y in ys)
    residual = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys, strict=True))
    r2 = 1.0 - residual / total if total > 0 else 1.0
    return slope, intercept, r2


def fit(points: Sequence[Point]) -> Fit:
    """The growth fit over the versions that are a real start of the product: a version under SEED_SHARE of the
    largest one (the first commit of an empty repository, say) is a bootstrap, not growth, and is left out."""
    largest = max((point.lines for point in points), default=0)
    usable = [point for point in points if point.lines > 0 and point.lines >= SEED_SHARE * largest]
    if not usable:
        return Fit(0, None, None)
    first = min(point.when for point in usable)
    xs = [(point.when - first).total_seconds() / 86400 for point in usable]
    ys = [math.log(point.lines) for point in usable]
    found = least_squares(xs, ys)
    if found is None:
        return Fit(len(usable), None, None)
    return Fit(len(usable), found[0], found[2])


def quarterly_rate(found: Fit) -> tuple[float, float | None, bool]:
    """The clamped quarterly rate, the unclamped fitted one (None without a fit) and whether the clamp applied."""
    if found.rate_per_day is None:
        return PRIOR_QUARTERLY, None, False
    raw = math.expm1(min(found.rate_per_day * QUARTER_DAYS, 50.0))
    rate = min(MAX_QUARTERLY, max(MIN_QUARTERLY, raw))
    return rate, raw, rate != raw


def _phase(track: str, quarter: int) -> tuple[str, str]:
    for first, last, phase, milestone in PLAN[track]:
        if first <= quarter <= last:
            return phase, milestone if quarter == first else ""
    return PLAN[track][-1][2], ""


def quarter_of(start: datetime, moment: datetime) -> int:
    """1-based quarter of ``moment`` counted from ``start`` (clamped to 1..QUARTERS)."""
    return min(QUARTERS, max(1, int((moment - start).total_seconds() / 86400 // QUARTER_DAYS) + 1))


def project(design: Design, points: Sequence[Point]) -> dict[str, Any]:
    """The lifecycle of ``design`` given the sizes of the versions before it (``points``, oldest first; the design's
    own version is added when missing). JSON-ready, ``"kind": "projection"``."""
    chosen = point_of(design)
    known = sorted(points, key=lambda point: point.when)
    if chosen is not None and all(point.commit != chosen.commit for point in known):
        known = sorted([*known, chosen], key=lambda point: point.when)
    if not known:
        # No dated version at all: the projection starts at an arbitrary fixed date, said so in the label.
        anchor = datetime(2026, 1, 1, tzinfo=timezone.utc)
        known = [Point(design.version.commit, design.version.short, anchor, max(1, design.size()),
                       len(design.modules), len(design.components))]
        chosen = known[0]
    if chosen is None:
        chosen = known[-1]
    start = known[0].when
    found = fit(known)
    rate, raw, clamped = quarterly_rate(found)
    rho = math.log1p(rate)
    s0 = max(1, chosen.lines)
    capacity = CAPACITY * s0
    q0 = quarter_of(start, chosen.when)

    def size(quarter: int) -> float:
        return capacity / (1 + (capacity / s0 - 1) * math.exp(-rho * (quarter - q0)))

    by_quarter: dict[int, Point] = {}
    for point in known:
        by_quarter[quarter_of(start, point.when)] = point  # the newest version in each quarter
    quarters: list[dict[str, Any]] = []
    milestones: list[dict[str, Any]] = []
    for number in range(1, QUARTERS + 1):
        begins = start + timedelta(days=QUARTER_DAYS * (number - 1))
        observed = by_quarter.get(number)
        before = [point for point in known if point.when <= begins + timedelta(days=QUARTER_DAYS)]
        source = before[-1] if before else known[0]
        if observed is not None:
            lines, modules, components = observed.lines, observed.modules, observed.components
        else:
            ratio = size(number) / s0
            lines = round(size(number))
            modules = max(1, round(max(1, chosen.modules) * ratio ** 0.8))
            components = max(1, round(max(1, chosen.components) * ratio ** 0.5))
        progress = min(1.0, max(0.0, (size(number) - s0) / (capacity - s0))) if capacity > s0 else 0.0
        tracks: dict[str, dict[str, str]] = {}
        staff: dict[str, int] = {}
        for track in TRACKS:
            phase, milestone = _phase(track, number)
            tracks[track] = {"phase": phase, "milestone": milestone}
            staff[track] = max(1, round(STAFF.get(phase, 4) * (0.85 + 0.45 * progress)))
            if milestone:
                milestones.append({"track": track, "quarter": number, "name": milestone})
        quarters.append({
            "n": number, "year": (number - 1) // 4 + 1, "quarter": (number - 1) % 4 + 1,
            "label": f"Y{(number - 1) // 4 + 1} Q{(number - 1) % 4 + 1}", "start": begins.date().isoformat(),
            "observed": observed is not None, "version": observed.short if observed else None,
            "from_version": source.short, "size": {"lines": lines, "modules": modules, "components": components},
            "staff": staff, "tracks": tracks})
    return {
        "schema": "aios.lifecycle/1", "kind": "projection", "label": LABEL,
        "note": (f"A projection extrapolated from {found.points or 1} version(s) of {design.name}; quarters without "
                 "a real version are estimates, not facts."),
        "method": ("least squares of ln(lines) on time; quarterly rate clamped to "
                   f"[{MIN_QUARTERLY:.0%}, {MAX_QUARTERLY:.0%}]; logistic growth to {CAPACITY:g}x the chosen "
                   "version's size"),
        "project": design.name, "start": start.date().isoformat(), "current": q0, "tracks": list(TRACKS),
        "fit": {"points": found.points, "rate_per_quarter": round(rate, 4),
                "fitted_rate_per_quarter": round(raw, 4) if raw is not None else None,
                "r2": round(found.r2, 4) if found.r2 is not None else None, "clamped": clamped,
                "prior": raw is None, "capacity_lines": round(capacity)},
        "quarters": quarters, "milestones": milestones}
