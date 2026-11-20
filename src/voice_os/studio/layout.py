"""Layered graph layout (Sugiyama, Tagawa and Toda, "Methods for visual understanding of hierarchical system
structures", IEEE Trans. SMC 1981), pure geometry: positions for boxes and polylines for edges, no drawing.

1. **Layering.** The layers are given (the snapshot's component layers) or computed by longest path after Tarjan's SCC
   condensation (voice_os.studio.graph). Layer 0 is drawn at the bottom (``sinks_on_top`` turns it over, for class
   diagrams whose bases go on top). Nodes with no edge at all are set aside and packed in rows under the drawing.
2. **Proper layering.** An edge spanning more than one layer gets one dummy node per layer it crosses; an edge that
   points up (against the layering: a lazy import) is laid out reversed and drawn with its arrow at the real
   target; an edge inside one layer (an SCC) is drawn as an arc and takes no part in ordering.
3. **Crossing reduction.** Barycentre heuristic (Sugiyama et al. 1981): alternate down and up sweeps, each node
   placed at the mean position of its neighbours in the layer just swept; the order with the fewest crossings wins,
   counted per pair of layers as inversions with a Fenwick tree (as in Barth, Jünger and Mutzel, "Simple and
   efficient bilayer cross counting", JGAA 2004).
4. **Coordinates.** Each node wants the mean x of its neighbours; a left-to-right and a right-to-left pass keep the
   order and the minimum gap, and their mean is taken; a few alternating sweeps straighten long edges.
5. **Edges** run from a port on the bottom of the source to a port on the top of the target, through their dummy
   nodes; ports are spread along a box's side in the order of the other ends, so parallel edges do not overlap.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from voice_os.studio.graph import longest_path_layers

GAP_X = 28.0
GAP_Y = 64.0
MARGIN = 24.0
SWEEPS = 12


@dataclass
class Box:
    id: str
    width: float
    height: float
    layer: int = 0
    order: int = 0
    x: float = 0.0  # centre
    y: float = 0.0  # top
    dummy: bool = False
    alone: bool = False


@dataclass
class Route:
    source: str
    target: str
    weight: float
    points: list[tuple[float, float]] = field(default_factory=list)
    shape: str = "down"  # down, up (drawn against the layering), flat (inside one layer)


@dataclass
class Layout:
    boxes: dict[str, Box]
    routes: list[Route]
    width: float
    height: float
    crossings: int
    layers: int


@dataclass(frozen=True)
class EdgeSpec:
    source: str
    target: str
    weight: float = 1.0


def _crossings(upper: Sequence[str], lower: Sequence[str], links: Sequence[tuple[str, str]]) -> int:
    """Crossings between two adjacent layers: inversions of the lower positions when the edges are sorted by upper
    position (Fenwick tree, O(E log V))."""
    up = {node: index for index, node in enumerate(upper)}
    low = {node: index for index, node in enumerate(lower)}
    pairs = sorted((up[a], low[b]) for a, b in links if a in up and b in low)
    tree = [0] * (len(lower) + 1)
    count = 0
    seen = 0
    for _, position in pairs:
        # how many earlier edges end strictly right of this one
        index = position + 1
        smaller_or_equal = 0
        while index > 0:
            smaller_or_equal += tree[index]
            index -= index & -index
        count += seen - smaller_or_equal
        index = position + 1
        while index <= len(lower):
            tree[index] += 1
            index += index & -index
        seen += 1
    return count


def layered(sizes: Mapping[str, tuple[float, float]], edges: Sequence[EdgeSpec], *,
            layers: Mapping[str, int] | None = None, sinks_on_top: bool = False,
            wrap: float = 1400.0) -> Layout:
    """A layered layout of the boxes ``sizes`` (id → (width, height)) and ``edges``."""
    ids = sorted(sizes)
    real = [edge for edge in edges if edge.source in sizes and edge.target in sizes and edge.source != edge.target]
    linked = {edge.source for edge in real} | {edge.target for edge in real}
    successors: dict[str, set[str]] = {}
    for edge in real:
        successors.setdefault(edge.source, set()).add(edge.target)
    placed = [node for node in ids if node in linked]
    given = dict(layers) if layers is not None else longest_path_layers(placed, successors)
    # Layers without a node of this drawing are closed up.
    steps = {value: index for index, value in enumerate(sorted({given.get(node, 0) for node in placed}))}
    rank = {node: steps[given.get(node, 0)] for node in placed}
    top = max((rank.get(node, 0) for node in placed), default=0)
    # Row 0 is drawn first (at the top).
    row_of = {node: (rank.get(node, 0) if sinks_on_top else top - rank.get(node, 0)) for node in placed}
    boxes: dict[str, Box] = {node: Box(node, *sizes[node], layer=row_of[node]) for node in placed}
    rows: list[list[str]] = [[] for _ in range(top + 1)] if placed else []
    for node in placed:
        rows[row_of[node]].append(node)
    chains: list[tuple[EdgeSpec, list[str], str]] = []
    links: list[list[tuple[str, str]]] = [[] for _ in range(max(len(rows) - 1, 0))]
    for number, edge in enumerate(real):
        a, b = row_of[edge.source], row_of[edge.target]
        if a == b:
            chains.append((edge, [edge.source, edge.target], "flat"))
            continue
        shape = "down" if a < b else "up"
        start, end = (edge.source, edge.target) if a < b else (edge.target, edge.source)
        low, high = min(a, b), max(a, b)
        chain = [start]
        for between in range(low + 1, high):
            dummy = f"\0{number}:{between}"
            boxes[dummy] = Box(dummy, 0.0, 0.0, layer=between, dummy=True)
            rows[between].append(dummy)
            chain.append(dummy)
        chain.append(end)
        for first, second in zip(chain, chain[1:], strict=False):
            links[boxes[first].layer].append((first, second))
        chains.append((edge, chain, shape))
    order = _order(rows, links)
    crossings = sum(_crossings(order[at], order[at + 1], links[at]) for at in range(len(order) - 1))
    for row in order:
        for index, node in enumerate(row):
            boxes[node].order = index
    _coordinates(boxes, order, links)
    heights = [max((boxes[node].height for node in row), default=0.0) for row in order]
    y = MARGIN
    for number, row in enumerate(order):
        for node in row:
            boxes[node].y = y + (heights[number] - boxes[node].height) / 2
        y += heights[number] + GAP_Y
    width = max((box.x + box.width / 2 for box in boxes.values()), default=0.0) + MARGIN
    height = y - GAP_Y + MARGIN if order else MARGIN
    # Nodes with no edge: rows under the drawing.
    alone = [node for node in ids if node not in linked]
    if alone:
        limit = max(width, wrap)
        x, y = MARGIN, height + (GAP_Y / 2 if placed else 0.0)
        line_height = 0.0
        for node in alone:
            w, h = sizes[node]
            if x > MARGIN and x + w > limit - MARGIN:
                x, y = MARGIN, y + line_height + GAP_X
                line_height = 0.0
            boxes[node] = Box(node, w, h, x=x + w / 2, y=y, alone=True)
            x += w + GAP_X
            line_height = max(line_height, h)
        width = max(width, max(box.x + box.width / 2 for box in boxes.values()) + MARGIN)
        height = y + line_height + MARGIN
    routes = _routes(boxes, chains)
    return Layout(boxes, routes, width, height, crossings, len(order))


def _order(rows: list[list[str]], links: list[list[tuple[str, str]]]) -> list[list[str]]:
    below: dict[str, list[str]] = {}
    above: dict[str, list[str]] = {}
    for pairs in links:
        for a, b in pairs:
            below.setdefault(a, []).append(b)
            above.setdefault(b, []).append(a)
    current = [sorted(row) for row in rows]
    # A first order by depth-first discovery from the top row keeps related nodes together.
    seen: set[str] = set()
    discovered: dict[str, int] = {}

    def visit(node: str) -> None:
        stack = [node]
        while stack:
            item = stack.pop()
            if item in seen:
                continue
            seen.add(item)
            discovered[item] = len(discovered)
            stack.extend(sorted(below.get(item, []), reverse=True))

    for row in current:
        for node in row:
            visit(node)
    current = [sorted(row, key=lambda node: discovered.get(node, 0)) for row in current]

    def total(order: list[list[str]]) -> int:
        return sum(_crossings(order[at], order[at + 1], links[at]) for at in range(len(order) - 1))

    best = [list(row) for row in current]
    best_count = total(best)
    for sweep in range(SWEEPS):
        downward = sweep % 2 == 0
        indices = range(1, len(current)) if downward else range(len(current) - 2, -1, -1)
        for number in indices:
            fixed = current[number - 1] if downward else current[number + 1]
            position = {node: index for index, node in enumerate(fixed)}
            neighbours = above if downward else below
            keyed: list[tuple[float, int, str]] = []
            for index, node in enumerate(current[number]):
                around = [position[other] for other in neighbours.get(node, []) if other in position]
                centre = (sum(around) / len(around) if around
                          else index * (len(fixed) / max(len(current[number]), 1)))
                keyed.append((centre, index, node))
            current[number] = [node for _, _, node in sorted(keyed)]
        count = total(current)
        if count < best_count:
            best, best_count = [list(row) for row in current], count
        if best_count == 0:
            break
    return best


def _pack(row: list[str], boxes: Mapping[str, Box], wanted: Mapping[str, float]) -> dict[str, float]:
    """Positions as close to ``wanted`` as the order and the gaps allow: the mean of a left-to-right and a
    right-to-left pass."""

    def gap(a: str, b: str) -> float:
        space = GAP_X if not (boxes[a].dummy and boxes[b].dummy) else GAP_X / 3
        return boxes[a].width / 2 + space + boxes[b].width / 2

    left: list[float] = []
    for index, node in enumerate(row):
        x = wanted[node]
        if index:
            x = max(x, left[-1] + gap(row[index - 1], node))
        left.append(x)
    right: list[float] = [0.0] * len(row)
    for index in range(len(row) - 1, -1, -1):
        node = row[index]
        x = wanted[node]
        if index < len(row) - 1:
            x = min(x, right[index + 1] - gap(node, row[index + 1]))
        right[index] = x
    merged = [(a + b) / 2 for a, b in zip(left, right, strict=False)]
    for index in range(1, len(row)):
        merged[index] = max(merged[index], merged[index - 1] + gap(row[index - 1], row[index]))
    return dict(zip(row, merged, strict=False))


def _coordinates(boxes: dict[str, Box], order: list[list[str]], links: list[list[tuple[str, str]]]) -> None:
    below: dict[str, list[str]] = {}
    above: dict[str, list[str]] = {}
    for pairs in links:
        for a, b in pairs:
            below.setdefault(a, []).append(b)
            above.setdefault(b, []).append(a)
    for row in order:
        x = MARGIN
        for node in row:
            box = boxes[node]
            box.x = x + box.width / 2
            x += box.width + GAP_X
    widest = max((boxes[row[-1]].x + boxes[row[-1]].width / 2 for row in order if row), default=0.0)
    for row in order:
        if row:
            span = boxes[row[-1]].x + boxes[row[-1]].width / 2 - MARGIN
            shift = (widest - MARGIN - span) / 2
            for node in row:
                boxes[node].x += shift
    for sweep in range(8):
        sequence = range(len(order)) if sweep % 2 == 0 else range(len(order) - 1, -1, -1)
        for number in sequence:
            row = order[number]
            wanted: dict[str, float] = {}
            for node in row:
                around = [boxes[other].x for other in above.get(node, []) + below.get(node, [])]
                wanted[node] = sum(around) / len(around) if around else boxes[node].x
            for node, x in _pack(row, boxes, wanted).items():
                boxes[node].x = x
    least = min((box.x - box.width / 2 for box in boxes.values()), default=MARGIN)
    for box in boxes.values():
        box.x += MARGIN - least


def _routes(boxes: Mapping[str, Box], chains: list[tuple[EdgeSpec, list[str], str]]) -> list[Route]:
    """Polylines through the dummies, ports spread along the box sides in the order of the far ends."""
    outgoing: dict[str, list[tuple[float, int]]] = {}
    incoming: dict[str, list[tuple[float, int]]] = {}
    for number, (_, chain, shape) in enumerate(chains):
        if shape == "flat":
            continue
        outgoing.setdefault(chain[0], []).append((boxes[chain[1]].x, number))
        incoming.setdefault(chain[-1], []).append((boxes[chain[-2]].x, number))
    out_port: dict[int, float] = {}
    in_port: dict[int, float] = {}
    for table, ports in ((outgoing, out_port), (incoming, in_port)):
        for node, ends in table.items():
            box = boxes[node]
            ends.sort()
            usable = box.width * 0.7
            for index, (_, number) in enumerate(ends):
                ports[number] = box.x - usable / 2 + usable * (index + 0.5) / len(ends)
    routes: list[Route] = []
    for number, (edge, chain, shape) in enumerate(chains):
        if shape == "flat":
            a, b = boxes[edge.source], boxes[edge.target]
            routes.append(Route(edge.source, edge.target, edge.weight,
                                [(a.x, a.y), (b.x, b.y)], "flat"))
            continue
        first, last = boxes[chain[0]], boxes[chain[-1]]
        points = [(out_port[number], first.y + first.height)]
        points.extend((boxes[node].x, boxes[node].y) for node in chain[1:-1])
        points.append((in_port[number], last.y))
        if shape == "up":
            points.reverse()
        routes.append(Route(edge.source, edge.target, edge.weight, points, shape))
    return routes
