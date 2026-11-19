"""Diagrams of a DesignSnapshot: SVG drawn here and Mermaid text, for the architecture, one component's module
dependencies, one component's classes, a call sequence, and the difference between two versions.

The box-and-arrow drawings use the layered layout of voice_os.studio.layout (Sugiyama-style: longest-path layers
after SCC condensation, barycentre crossing reduction, aligned coordinates). The architecture keeps the snapshot's
component layers; arrow width grows with the logarithm of the dependency weight, the weight is written on the
arrow, and a dependency made only of lazy (function-level) imports is dashed. A sequence diagram has one lifeline per
participant and numbered messages, top to bottom.

Every string that comes from the analysed project (names, paths, docstrings, call labels) is escaped for XML and
stripped of characters XML 1.0 cannot hold; the SVG has no script, no style element and no external reference, so it
is safe inline in a page with ``Content-Security-Policy: default-src 'self'``. Element ids are prefixed per drawing so
several drawings can share one page.
"""

from __future__ import annotations

import html
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from voice_os.studio.graph import implied, longest_path_layers, reachable
from voice_os.studio.layout import EdgeSpec, Layout, layered

CHAR = 7.2
LINE = 15.0
FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
BACKGROUND = "#0f141b"
TEXT = "#e6edf3"
MUTED = "#9da7b3"
EDGE = "#7f8ea3"
ADDED = "#3fb950"
REMOVED = "#f85149"
CHANGED = "#d29922"
KIND_COLOURS = {
    "package": ("#16263a", "#4f8cc9"), "module": ("#16263a", "#4f8cc9"), "tests": ("#17291f", "#5bb974"),
    "scripts": ("#2e2516", "#e0a03a"), "app": ("#251d3a", "#a88bf5"), "ui": ("#251d3a", "#a88bf5"),
    "docs": ("#1c2027", "#7d8590"), "config": ("#1c2027", "#7d8590"), "foundation": ("#132b2a", "#45b5aa"),
    "external": ("#161a20", "#59606a"), "class": ("#16263a", "#4f8cc9"),
}
_UNSAFE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff￾￿]")
CODE_KINDS = frozenset({"package", "module", "app", "ui", "scripts"})
MAX_MODULES = 60
MAX_CLASSES = 48
MAX_PARTICIPANTS = 16


def esc(value: object) -> str:
    """Text for an XML text node or attribute value."""
    return html.escape(_UNSAFE.sub("", str(value)), quote=True)


def clip(value: str, most: int) -> str:
    return value if len(value) <= most else value[: most - 1] + "…"


def _width(*lines: str) -> float:
    return max(len(line) for line in lines) * CHAR + 24


def _open(width: float, height: float, title: str, prefix: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" class="studio-diagram" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'width="{width:.0f}" height="{height:.0f}" font-family="{FONT}" font-size="12" role="img" '
        f'aria-label="{esc(title)}">',
        f"<title>{esc(title)}</title>",
        "<defs>"
        f'<marker id="{prefix}-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{EDGE}"/></marker>'
        f'<marker id="{prefix}-added" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{ADDED}"/></marker>'
        f'<marker id="{prefix}-removed" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{REMOVED}"/></marker>'
        f'<marker id="{prefix}-inherit" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" '
        f'orient="auto-start-reverse"><path d="M0,0 L12,6 L0,12 z" fill="{BACKGROUND}" stroke="{EDGE}"/></marker>'
        "</defs>",
        f'<rect class="studio-bg" x="0" y="0" width="{width:.0f}" height="{height:.0f}" fill="{BACKGROUND}"/>',
    ]


def _path(points: Sequence[tuple[float, float]]) -> str:
    """A smooth path through the points: cubic segments with vertical tangents between layers."""
    (x0, y0), *rest = points
    parts = [f"M{x0:.1f},{y0:.1f}"]
    for x1, y1 in rest:
        middle = (y0 + y1) / 2
        parts.append(f"C{x0:.1f},{middle:.1f} {x1:.1f},{middle:.1f} {x1:.1f},{y1:.1f}")
        x0, y0 = x1, y1
    return " ".join(parts)


def _flat(a: tuple[float, float], b: tuple[float, float]) -> str:
    (x0, y0), (x1, y1) = a, b
    lift = 26 + abs(x1 - x0) / 8
    return f"M{x0:.1f},{y0:.1f} C{x0:.1f},{y0 - lift:.1f} {x1:.1f},{y1 - lift:.1f} {x1:.1f},{y1:.1f}"


def _stroke(weight: float) -> float:
    return round(min(4.5, 0.9 + 0.75 * math.log2(max(weight, 1.0))), 2)


def _edges(layout: Layout, prefix: str, styles: Mapping[tuple[str, str], Mapping[str, str]],
           labels: Mapping[tuple[str, str], str], titles: Mapping[tuple[str, str], str]) -> list[str]:
    out = ['<g class="edges" fill="none">']
    texts: list[str] = []
    for route in layout.routes:
        key = (route.source, route.target)
        style = styles.get(key, {})
        colour = style.get("colour", EDGE)
        marker = style.get("marker", f"{prefix}-arrow")
        dash = style.get("dash", "")
        if route.shape == "up" and not dash:
            dash = "6 4"
        d = _flat(route.points[0], route.points[1]) if route.shape == "flat" else _path(route.points)
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        css = style.get("class", "edge")
        out.append(f'<path class="{esc(css)}" d="{d}" stroke="{colour}" stroke-width="{_stroke(route.weight)}" '
                   f'stroke-opacity="{style.get("opacity", "0.7")}" marker-end="url(#{marker})"{extra}>'
                   f"<title>{esc(titles.get(key, f'{route.source} → {route.target}'))}</title></path>")
        label = labels.get(key, "")
        if label:
            middle = route.points[len(route.points) // 2] if route.shape != "flat" else route.points[0]
            if route.shape != "flat" and len(route.points) == 2:
                (x0, y0), (x1, y1) = route.points
                middle = ((x0 + x1) / 2, (y0 + y1) / 2)
            texts.append(f'<text class="edge-label" x="{middle[0] + 4:.1f}" y="{middle[1] - 3:.1f}" '
                         f'fill="{MUTED}" font-size="10">{esc(label)}</text>')
    out.append("</g>")
    out.extend(['<g class="edge-labels">', *texts, "</g>"])
    return out


def _box(box_id: str, x: float, y: float, width: float, height: float, lines: Sequence[str], kind: str,
         title: str, *, stroke: str = "", dash: bool = False, thick: bool = False, data: str = "") -> str:
    fill, edge = KIND_COLOURS.get(kind, KIND_COLOURS["package"])
    edge = stroke or edge
    left = x - width / 2
    extra = ' stroke-dasharray="4 3"' if dash else ""
    parts = [f'<g class="node node-{esc(kind)}" data-id="{esc(data or box_id)}">',
             f"<title>{esc(title)}</title>",
             f'<rect x="{left:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" rx="6" fill="{fill}" '
             f'stroke="{edge}" stroke-width="{2.4 if thick else 1.3}"{extra}/>']
    for number, line in enumerate(lines):
        colour, weight, size = (TEXT, "600", 12) if number == 0 else (MUTED, "400", 11)
        parts.append(f'<text x="{x:.1f}" y="{y + 18 + number * LINE:.1f}" text-anchor="middle" fill="{colour}" '
                     f'font-weight="{weight}" font-size="{size}">{esc(line)}</text>')
    parts.append("</g>")
    return "".join(parts)


def _kind(component: Mapping[str, Any]) -> str:
    return "foundation" if component.get("rule") == "foundation" else str(component.get("kind", "package"))


def _size_line(component: Mapping[str, Any]) -> str:
    modules = int(component.get("modules", 0) or 0)
    lines = int(component.get("lines", 0) or 0)
    if modules:
        return f"{modules} module{'s' if modules != 1 else ''} · {lines:,} lines"
    return f"{int(component.get('files', 0))} files · {lines:,} lines"


# ------------------------------------------------------------------------------------------------- architecture


def architecture_svg(snapshot: Mapping[str, Any], prefix: str = "arch",
                     status: Mapping[str, str] | None = None,
                     edge_status: Mapping[tuple[str, str], str] | None = None, reduce: bool = True) -> str:
    """The components as boxes in their layers and the weighted dependencies between the code components (tests,
    docs and config are drawn without arrows, under the drawing). ``status`` / ``edge_status`` colour a diff.

    With ``reduce`` (the default) a dependency that a path through other components already implies is not drawn
    (transitive reduction, voice_os.studio.graph.implied); a note under the drawing counts them."""
    components = list(snapshot.get("components", []))
    by_id = {str(item["id"]): item for item in components}
    sizes: dict[str, tuple[float, float]] = {}
    for item in components:
        name = clip(str(item["name"]), 30)
        sizes[str(item["id"])] = (max(_width(name, _size_line(item)), 120.0), 44.0)
    edges = []
    labels: dict[tuple[str, str], str] = {}
    styles: dict[tuple[str, str], dict[str, str]] = {}
    titles: dict[tuple[str, str], str] = {}
    drawn = [dep for dep in snapshot.get("dependencies", [])
             if by_id.get(str(dep["from"]), {}).get("kind") in CODE_KINDS
             and by_id.get(str(dep["to"]), {}).get("kind") in CODE_KINDS]
    hidden: set[tuple[str, str]] = set()
    if reduce:
        eager_edges: dict[str, set[str]] = {}
        for dep in drawn:
            if int(dep.get("eager", dep.get("weight", 1))):
                eager_edges.setdefault(str(dep["from"]), set()).add(str(dep["to"]))
        hidden = implied(list(by_id), eager_edges)
        reach = reachable(list(by_id), eager_edges)
        hidden |= {(str(dep["from"]), str(dep["to"])) for dep in drawn if not int(dep.get("eager", 1))
                   and str(dep["to"]) in reach.get(str(dep["from"]), set())}
        hidden -= {key for key, state in (edge_status or {}).items() if state == "removed"}
    for dep in drawn:
        a, b = str(dep["from"]), str(dep["to"])
        if (a, b) in hidden:
            continue
        weight = float(dep.get("weight", 1))
        edges.append(EdgeSpec(a, b, weight))
        labels[(a, b)] = str(int(weight))
        eager = int(dep.get("eager", weight))
        titles[(a, b)] = (f"{by_id[a]['name']} → {by_id[b]['name']}: {int(weight)} module imports"
                          f"{'' if eager else ' (all inside functions)'}")
        style: dict[str, str] = {} if eager else {"dash": "5 4"}
        state = (edge_status or {}).get((a, b), "")
        if state == "added":
            style.update(colour=ADDED, marker=f"{prefix}-added", **{"class": "edge edge-added"})
        elif state == "removed":
            style.update(colour=REMOVED, marker=f"{prefix}-removed", dash="5 4", **{"class": "edge edge-removed"})
        styles[(a, b)] = style
    layers = {str(item["id"]): int(item.get("layer", 0)) for item in components}
    layout = layered(sizes, edges, layers=layers)
    title = f"Architecture of {snapshot.get('project', {}).get('name', '')} at {_version_name(snapshot)}"
    note = (f"{len(hidden)} more dependencies are implied through other components and not drawn"
            if hidden else "")
    out = _open(layout.width, layout.height + (22 if note else 0), title, prefix)
    if note:
        out.append(f'<text class="note" x="24" y="{layout.height + 8:.0f}" fill="{MUTED}" font-size="11">'
                   f"{esc(note)}</text>")
    out.extend(_edges(layout, prefix, styles, labels, titles))
    out.append('<g class="nodes">')
    for key, box in layout.boxes.items():
        if box.dummy:
            continue
        item = by_id[key]
        state = (status or {}).get(key, "")
        stroke = {"added": ADDED, "removed": REMOVED, "changed": CHANGED}.get(state, "")
        lines = [clip(str(item["name"]), 30), _size_line(item)]
        summary = str(item.get("summary", ""))
        members = item.get("members", [])
        tip = f"{item['id']} ({item.get('kind')}, layer {item.get('layer', 0)})"
        if state:
            tip += f" — {state}"
        if summary:
            tip += f"\n{summary}"
        if members:
            shown = ", ".join(str(member).rsplit(".", 1)[-1] for member in members[:16])
            tip += f"\nmodules: {shown}{'…' if len(members) > 16 else ''}"
        out.append(_box(key, box.x, box.y, box.width, box.height, lines, _kind(item), tip, stroke=stroke,
                        dash=state == "removed", thick=bool(item.get("entry")) or bool(state)))
    out.append("</g></svg>")
    return "\n".join(out)


def _version_name(snapshot: Mapping[str, Any]) -> str:
    version = snapshot.get("version", {})
    return str(version.get("short") or version.get("commit") or "")


# ------------------------------------------------------------------------------------------------- dependencies


def dependencies_svg(snapshot: Mapping[str, Any], component: str, prefix: str = "deps") -> str:
    """One component's modules and their imports, with the components they import from and are imported by (tests
    left out) as grey boxes. Layers by longest path over the eager imports; lazy imports are dashed."""
    components = {str(item["id"]): item for item in snapshot.get("components", [])}
    if component not in components:
        raise KeyError(component)
    modules = {str(item["id"]): item for item in snapshot.get("modules", [])}
    owner = {key: str(item["component"]) for key, item in modules.items()}
    members = [member for member in components[component].get("members", []) if member in modules]
    members.sort(key=lambda member: -int(modules[member].get("lines", 0)))
    hidden = len(members) - MAX_MODULES
    members = sorted(members[:MAX_MODULES])
    inside = set(members)
    weights: dict[tuple[str, str], float] = {}
    eager_pairs: set[tuple[str, str]] = set()
    for module in modules.values():
        source = str(module["id"])
        lazy = set(module.get("lazy", []))
        for target in module.get("imports", []):
            if target not in owner:
                continue
            # A module of this component that is not drawn (over MAX_MODULES) takes no part.
            if any(name not in inside and owner.get(name) == component for name in (source, target)):
                continue
            a = source if source in inside else owner.get(source, "")
            b = target if target in inside else owner[target]
            if a == b or (a not in inside and b not in inside):
                continue
            if a not in inside and components.get(a, {}).get("kind") == "tests":
                continue
            weights[(a, b)] = weights.get((a, b), 0.0) + 1
            if target not in lazy:
                eager_pairs.add((a, b))
    lazy_pairs = set(weights) - eager_pairs
    nodes = set(inside) | {a for a, _ in weights} | {b for _, b in weights}
    sizes: dict[str, tuple[float, float]] = {}
    for node in nodes:
        if node in inside:
            item = modules[node]
            lines = [clip(node.rsplit(".", 1)[-1] if "." in node else node, 28),
                     f"{item.get('lines', 0)} lines · {len(item.get('classes', []))} classes"]
        else:
            lines = [clip(str(components[node]["name"]), 28), _size_line(components[node])]
        sizes[node] = (max(_width(*lines), 110.0), 44.0)
    eager_succ: dict[str, set[str]] = {}
    for (a, b) in weights:
        if (a, b) not in lazy_pairs:
            eager_succ.setdefault(a, set()).add(b)
    layers = longest_path_layers(sorted(nodes), eager_succ)
    edges = [EdgeSpec(a, b, weight) for (a, b), weight in sorted(weights.items())]
    layout = layered(sizes, edges, layers=layers)
    styles = {pair: {"dash": "5 4"} for pair in lazy_pairs}
    labels = {pair: str(int(weight)) for pair, weight in weights.items() if weight > 1}
    name = components[component]["name"]
    title = f"Module dependencies of {name} at {_version_name(snapshot)}"
    out = _open(layout.width, layout.height + (24 if hidden > 0 else 0), title, prefix)
    out.extend(_edges(layout, prefix, styles, labels, {}))
    out.append('<g class="nodes">')
    for key, box in layout.boxes.items():
        if box.dummy:
            continue
        if key in inside:
            item = modules[key]
            label = [clip(key.rsplit(".", 1)[-1] if "." in key else key, 28),
                     f"{item.get('lines', 0)} lines · {len(item.get('classes', []))} classes"]
            tip = f"{key}\n{item.get('path', '')}\n{item.get('doc', '')}".rstrip()
            out.append(_box(key, box.x, box.y, box.width, box.height, label,
                            "module" if components[component].get("kind") != "tests" else "tests", tip))
        else:
            item = components[key]
            label = [clip(str(item["name"]), 28), _size_line(item)]
            out.append(_box(key, box.x, box.y, box.width, box.height, label, "external",
                            f"component {key}\n{item.get('summary', '')}".rstrip(), dash=True, data=key))
    out.append("</g>")
    if hidden > 0:
        out.append(f'<text x="24" y="{layout.height + 12:.0f}" fill="{MUTED}">{hidden} smaller modules not drawn'
                   "</text>")
    out.append("</svg>")
    return "\n".join(out)


# ------------------------------------------------------------------------------------------------------ classes


def _class_lines(item: Mapping[str, Any], external_bases: Sequence[str]) -> list[str]:
    lines = [clip(str(item["name"]), 34)]
    if external_bases:
        lines.append(clip("(" + ", ".join(external_bases) + ")", 34))
    fields = [str(name) for name in item.get("fields", [])]
    methods = [str(name) for name in item.get("methods", []) if not str(name).startswith("__")
               or str(name) == "__init__"]
    lines.extend(clip(f"+ {name}", 34) for name in fields[:6])
    if len(fields) > 6:
        lines.append(f"  … {len(fields) - 6} more fields")
    lines.extend(clip(f"{name}()", 34) for name in methods[:8])
    if len(methods) > 8:
        lines.append(f"  … {len(methods) - 8} more methods")
    return lines


def classes_svg(snapshot: Mapping[str, Any], component: str, module: str = "", prefix: str = "cls") -> str:
    """The classes of one component (or one module of it): compartments with fields and methods, inheritance
    (hollow arrow, bases on top) and associations by annotated field types (dashed)."""
    components = {str(item["id"]): item for item in snapshot.get("components", [])}
    if component not in components:
        raise KeyError(component)
    members = set(components[component].get("members", []))
    if module:
        if module not in members:
            raise KeyError(module)
        members = {module}
    every = {str(item["id"]): item for item in snapshot.get("classes", [])}
    chosen = [item for item in every.values() if item.get("module") in members]
    related = {str(item["id"]): len(item.get("inherits", [])) + len(item.get("uses", [])) for item in chosen}
    chosen.sort(key=lambda item: (-related[str(item["id"])] * 3 - len(item.get("methods", [])), str(item["id"])))
    hidden = len(chosen) - MAX_CLASSES
    chosen = chosen[:MAX_CLASSES]
    ids = {str(item["id"]) for item in chosen}
    ghosts: set[str] = set()
    edges: list[EdgeSpec] = []
    styles: dict[tuple[str, str], dict[str, str]] = {}
    for item in chosen:
        source = str(item["id"])
        for base in item.get("inherits", []):
            if base in every:
                if base not in ids:
                    ghosts.add(base)
                edges.append(EdgeSpec(source, base))
                styles[(source, base)] = {"marker": f"{prefix}-inherit"}
        for used in item.get("uses", []):
            if used in ids and (source, used) not in styles:
                edges.append(EdgeSpec(source, used))
                styles[(source, used)] = {"dash": "4 4"}
    sizes: dict[str, tuple[float, float]] = {}
    lines_of: dict[str, list[str]] = {}
    for item in chosen:
        external = [base for base in item.get("bases", [])
                    if not any(str(found).endswith("." + str(base).split("[")[0].rsplit(".", 1)[-1])
                               for found in item.get("inherits", []))]
        lines = _class_lines(item, [str(base) for base in external])
        lines_of[str(item["id"])] = lines
        sizes[str(item["id"])] = (max(_width(*lines), 120.0), 12 + LINE * len(lines))
    for ghost in ghosts:
        lines = [clip(str(every[ghost]["name"]), 34), clip(str(every[ghost]["module"]), 34)]
        lines_of[ghost] = lines
        sizes[ghost] = (max(_width(*lines), 120.0), 12 + LINE * 2)
    layout = layered(sizes, edges, sinks_on_top=True)
    name = module or str(components[component]["name"])
    title = f"Classes of {name} at {_version_name(snapshot)}"
    out = _open(layout.width, layout.height + (24 if hidden > 0 else 0), title, prefix)
    out.extend(_edges(layout, prefix, styles, {}, {}))
    out.append('<g class="nodes">')
    for key, box in layout.boxes.items():
        if box.dummy:
            continue
        item = every[key]
        tip = f"{key} (line {item.get('line', '')})\n{item.get('doc', '')}".rstrip()
        out.append(_box(key, box.x, box.y, box.width, box.height, lines_of[key],
                        "external" if key in ghosts else "class", tip, dash=key in ghosts))
        if key not in ghosts and len(lines_of[key]) > 1:
            left, right = box.x - box.width / 2, box.x + box.width / 2
            out.append(f'<line x1="{left:.1f}" y1="{box.y + 24:.1f}" x2="{right:.1f}" y2="{box.y + 24:.1f}" '
                       f'stroke="{KIND_COLOURS["class"][1]}" stroke-opacity="0.5"/>')
    out.append("</g>")
    if hidden > 0:
        out.append(f'<text x="24" y="{layout.height + 12:.0f}" fill="{MUTED}">{hidden} more classes not drawn'
                   "</text>")
    if not chosen:
        out.append(f'<text x="24" y="40" fill="{MUTED}">No classes in {esc(name)}.</text>')
    out.append("</svg>")
    return "\n".join(out)


# ----------------------------------------------------------------------------------------------------- sequences


def sequence_svg(snapshot: Mapping[str, Any], sequence: str, prefix: str = "seq") -> str:
    """One call sequence as a sequence diagram: a lifeline per module (per component when there are more than
    MAX_PARTICIPANTS modules) and the numbered calls between them, in the order of the walk."""
    found = next((item for item in snapshot.get("sequences", []) if item.get("id") == sequence), None)
    if found is None:
        raise KeyError(sequence)
    steps = list(found.get("steps", []))
    participants = [str(name) for name in found.get("participants", [])]
    by_component = len(participants) > MAX_PARTICIPANTS
    if by_component:
        names = {str(item["id"]): str(item["name"]) for item in snapshot.get("components", [])}
        pairs = [(str(step.get("from_component", "")), str(step.get("to_component", ""))) for step in steps]
        participants = list(dict.fromkeys(name for pair in pairs for name in pair))
        label = {name: names.get(name, name) for name in participants}
    else:
        pairs = [(str(step["from"]), str(step["to"])) for step in steps]
        label = {name: name.rsplit(".", 1)[-1] if "." in name else name for name in participants}
    widths = [max(_width(clip(label[name], 26)), 130.0) for name in participants]
    centres: dict[str, float] = {}
    x = 24.0
    for name, width in zip(participants, widths, strict=False):
        centres[name] = x + width / 2
        x += width + 16
    height = 96 + 30 * len(steps) + 40
    width = max(x + 8, 360.0)
    title = f"Sequence: {found.get('title', '')}"
    out = _open(width, height, title, prefix)
    out.append(f'<text x="24" y="16" fill="{MUTED}" font-size="11">{esc(clip(str(found.get("title", "")), 90))}'
               f"{' (by component)' if by_component else ''}</text>")
    for name, box_width in zip(participants, widths, strict=False):
        centre = centres[name]
        kind = "external" if by_component else "module"
        out.append(_box(name, centre, 26, box_width, 30, [clip(label[name], 26)], kind, name))
        out.append(f'<line class="lifeline" x1="{centre:.1f}" y1="56" x2="{centre:.1f}" y2="{height - 20:.1f}" '
                   f'stroke="{EDGE}" stroke-opacity="0.45" stroke-dasharray="3 4"/>')
    for number, (step, (a, b)) in enumerate(zip(steps, pairs, strict=False), start=1):
        y = 84 + 30 * (number - 1)
        depth = int(step.get("depth", 1))
        opacity = max(0.45, 1.0 - 0.18 * (depth - 1))
        text = clip(f"{number}. {step.get('call', '')}", 40)
        tip = f"{step.get('caller', a)} → {step.get('callee', b)}"
        if a == b:
            x0 = centres[a]
            out.append(f'<path d="M{x0:.1f},{y:.1f} h28 v12 h-28" fill="none" stroke="{EDGE}" '
                       f'stroke-opacity="{opacity:.2f}" marker-end="url(#{prefix}-arrow)"><title>{esc(tip)}</title>'
                       "</path>")
            out.append(f'<text x="{x0 + 34:.1f}" y="{y + 4:.1f}" fill="{TEXT}" fill-opacity="{opacity:.2f}">'
                       f"{esc(text)}</text>")
            continue
        x0, x1 = centres[a], centres[b]
        out.append(f'<line x1="{x0:.1f}" y1="{y:.1f}" x2="{x1 - (6 if x1 > x0 else -6):.1f}" y2="{y:.1f}" '
                   f'stroke="{EDGE}" stroke-width="1.4" stroke-opacity="{opacity:.2f}" '
                   f'marker-end="url(#{prefix}-arrow)"><title>{esc(tip)}</title></line>')
        anchor = "start" if x1 > x0 else "end"
        tx = x0 + 6 if x1 > x0 else x0 - 6
        out.append(f'<text x="{tx:.1f}" y="{y - 5:.1f}" text-anchor="{anchor}" fill="{TEXT}" '
                   f'fill-opacity="{opacity:.2f}">{esc(text)}</text>')
    out.append("</svg>")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------------------- diff


def diff_svg(older: Mapping[str, Any], newer: Mapping[str, Any], prefix: str = "diff") -> str:
    """The architecture of ``newer`` with ``older``'s components and dependencies laid over it: added in green,
    removed in red (dashed), components whose size changed in amber."""
    old_components = {str(item["id"]): item for item in older.get("components", [])}
    new_components = {str(item["id"]): item for item in newer.get("components", [])}
    union = dict(new_components)
    for key, item in old_components.items():
        union.setdefault(key, item)
    status = {key: ("added" if key not in old_components else "removed" if key not in new_components else
                    "changed" if old_components[key].get("lines") != new_components[key].get("lines") else "")
              for key in union}
    old_deps = {(str(dep["from"]), str(dep["to"])): dep for dep in older.get("dependencies", [])}
    new_deps = {(str(dep["from"]), str(dep["to"])): dep for dep in newer.get("dependencies", [])}
    dependencies = list(new_deps.values()) + [dep for key, dep in old_deps.items() if key not in new_deps]
    edge_status = {key: "added" for key in new_deps if key not in old_deps}
    edge_status.update({key: "removed" for key in old_deps if key not in new_deps})
    merged = {"project": newer.get("project", {}), "version": newer.get("version", {}),
              "components": list(union.values()), "dependencies": dependencies}
    successors: dict[str, set[str]] = {}
    for dep in dependencies:
        if int(dep.get("eager", dep.get("weight", 1))):
            successors.setdefault(str(dep["from"]), set()).add(str(dep["to"]))
    layers = longest_path_layers(list(union), successors)
    merged["components"] = [{**item, "layer": layers.get(str(item["id"]), 0)} for item in union.values()]
    return architecture_svg(merged, prefix, status, edge_status)


# ------------------------------------------------------------------------------------------------------- Mermaid


def _mid(index: int) -> str:
    return f"n{index}"


def _mlabel(value: object) -> str:
    text = _UNSAFE.sub("", str(value)).replace("\n", " ")
    return (text.replace("&", "#amp;").replace('"', "#quot;").replace("<", "#lt;").replace(">", "#gt;")
            .replace("|", "#124;"))


def mermaid(snapshot: Mapping[str, Any], kind: str, *, component: str = "", sequence: str = "") -> str:
    """Mermaid text: ``architecture`` (flowchart), ``dependencies`` (flowchart of one component's modules),
    ``classes`` (classDiagram of one component) or ``sequence`` (sequenceDiagram)."""
    if kind == "architecture":
        components = [item for item in snapshot.get("components", [])]
        ids = {str(item["id"]): _mid(number) for number, item in enumerate(components)}
        lines = ["flowchart TD"]
        lines.extend(f'  {ids[str(item["id"])]}["{_mlabel(item["name"])}<br/>{_mlabel(_size_line(item))}"]'
                     for item in components)
        for dep in snapshot.get("dependencies", []):
            a, b = ids.get(str(dep["from"])), ids.get(str(dep["to"]))
            if a and b:
                arrow = "-->" if int(dep.get("eager", 1)) else "-.->"
                lines.append(f"  {a} {arrow}|{int(dep['weight'])}| {b}")
        return "\n".join(lines) + "\n"
    if kind == "dependencies":
        found = {str(item["id"]): item for item in snapshot.get("components", [])}
        if component not in found:
            raise KeyError(component)
        members = list(found[component].get("members", []))
        ids = {member: _mid(number) for number, member in enumerate(members)}
        lines = ["flowchart TD"]
        lines.extend(f'  {ids[member]}["{_mlabel(str(member).rsplit(".", 1)[-1])}"]' for member in members)
        for module in snapshot.get("modules", []):
            if module["id"] in ids:
                lazy = set(module.get("lazy", []))
                for target in module.get("imports", []):
                    if target in ids:
                        lines.append(f"  {ids[module['id']]} {'-.->' if target in lazy else '-->'} {ids[target]}")
        return "\n".join(lines) + "\n"
    if kind == "classes":
        found = {str(item["id"]): item for item in snapshot.get("components", [])}
        if component not in found:
            raise KeyError(component)
        owned = set(found[component].get("members", []))
        chosen = [item for item in snapshot.get("classes", []) if item.get("module") in owned][:MAX_CLASSES]
        names: dict[str, str] = {}
        for item in chosen:
            base = _safe_member(item["name"]) or "Class"
            name, number = base, 2
            while name in names.values():
                name, number = f"{base}_{number}", number + 1
            names[str(item["id"])] = name
        lines = ["classDiagram"]
        for item in chosen:
            lines.append(f'  class {names[str(item["id"])]} {{')
            lines.extend(f"    +{_safe_member(name)}" for name in item.get("fields", [])[:8])
            lines.extend(f"    +{_safe_member(name)}()" for name in item.get("methods", [])[:10])
            lines.append("  }")
        for item in chosen:
            for base in item.get("inherits", []):
                if base in names:
                    lines.append(f"  {names[base]} <|-- {names[str(item['id'])]}")
            for used in item.get("uses", []):
                if used in names:
                    lines.append(f"  {names[str(item['id'])]} ..> {names[used]}")
        return "\n".join(lines) + "\n"
    if kind == "sequence":
        found_sequence = next((item for item in snapshot.get("sequences", []) if item.get("id") == sequence), None)
        if found_sequence is None:
            raise KeyError(sequence)
        participants = [str(name) for name in found_sequence.get("participants", [])]
        ids = {name: f"p{number}" for number, name in enumerate(participants)}
        lines = ["sequenceDiagram"]
        lines.extend(f"  participant {ids[name]} as {_mlabel(name)}" for name in participants)
        for number, step in enumerate(found_sequence.get("steps", []), start=1):
            a, b = ids.get(str(step["from"])), ids.get(str(step["to"]))
            if a and b:
                lines.append(f"  {a}->>{b}: {number}. {_mlabel(step.get('call', ''))}")
        return "\n".join(lines) + "\n"
    raise KeyError(kind)


def _safe_member(name: object) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", str(name))[:60]


def kinds() -> Iterable[str]:
    return ("architecture", "dependencies", "classes", "sequence", "diff")
