"""A self-contained HTML report of a project's design history: one file, inline CSS and inline SVG, no script and
nothing fetched, so it opens from disk anywhere. Every string from the analysed project is escaped
(voice_os.studio.diagrams.esc).

Contents: the project and its newest version's numbers; the version timeline with a size sparkline; the newest
architecture (transitive reduction); what changed from the oldest to the newest version (lists and the coloured
architecture overlay); the components; up to four call sequences; the classes of the largest component; the external
dependencies; the dependency cycles.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from voice_os.studio import diagrams
from voice_os.studio.diagrams import esc
from voice_os.studio.store import diff

STYLE = """
:root { color-scheme: dark; }
body { margin: 0; padding: 24px 32px 64px; background: #0b0f14; color: #e6edf3;
       font: 14px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
h1 { font-size: 26px; margin: 0 0 4px; } h2 { font-size: 18px; margin: 36px 0 10px; color: #c9d4e0; }
.muted { color: #9da7b3; } .stats { display: flex; flex-wrap: wrap; gap: 12px; margin: 16px 0; }
.stat { background: #121923; border: 1px solid #243244; border-radius: 10px; padding: 10px 14px; min-width: 110px; }
.stat b { display: block; font-size: 20px; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { text-align: left; padding: 5px 8px; border-bottom: 1px solid #1d2733; vertical-align: top; }
th { color: #9da7b3; font-weight: 600; } td.num { text-align: right; font-variant-numeric: tabular-nums; }
.figure { overflow: auto; border: 1px solid #1d2733; border-radius: 10px; background: #0f141b; max-height: 900px; }
.added { color: #3fb950; } .removed { color: #f85149; } .changed { color: #d29922; }
ul.changes { columns: 2; margin: 6px 0; } code { color: #9ecbff; }
"""


def _sparkline(values: Sequence[float], width: int = 360, height: int = 48) -> str:
    if not values:
        return ""
    top = max(values) or 1.0
    step = width / max(len(values) - 1, 1)
    points = " ".join(f"{index * step:.1f},{height - 4 - (value / top) * (height - 8):.1f}"
                      for index, value in enumerate(values))
    dots = "".join(f'<circle cx="{index * step:.1f}" cy="{height - 4 - (value / top) * (height - 8):.1f}" r="2.5" '
                   f'fill="#4f8cc9"/>' for index, value in enumerate(values))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width + 8}" height="{height}" '
            f'viewBox="-4 0 {width + 8} {height}"><polyline points="{points}" fill="none" stroke="#4f8cc9" '
            f'stroke-width="2"/>{dots}</svg>')


def _stats(snapshot: Mapping[str, Any]) -> str:
    stats = snapshot.get("stats", {})
    cells = [("files", stats.get("files", 0)), ("lines", stats.get("lines", 0)),
             ("modules", stats.get("modules", 0)), ("components", len(snapshot.get("components", []))),
             ("classes", stats.get("classes", 0)), ("functions", stats.get("functions", 0)),
             ("tests", stats.get("tests", 0))]
    return '<div class="stats">' + "".join(f'<div class="stat"><b>{int(value):,}</b>'
                                             f'<span class="muted">{esc(label)}</span></div>'
                                             for label, value in cells) + "</div>"


def _timeline(snapshots: Sequence[Mapping[str, Any]]) -> str:
    rows = []
    for snapshot in snapshots:
        version, stats = snapshot["version"], snapshot.get("stats", {})
        rows.append(f"<tr><td><code>{esc(version['short'])}</code></td><td>{esc(version['date'])}</td>"
                    f"<td>{esc(version['subject'])}</td><td>{esc(version['author'])}</td>"
                    f"<td class=num>{int(stats.get('modules', 0)):,}</td><td class=num>"
                    f"{int(stats.get('lines', 0)):,}</td><td class=num>{len(snapshot.get('components', []))}</td>"
                    "</tr>")
    spark = _sparkline([float(item.get("stats", {}).get("lines", 0)) for item in snapshots])
    return (f'<p class="muted">Lines per version, oldest to newest:</p>{spark}'
            "<table><tr><th>Version</th><th>Date</th><th>Subject</th><th>Author</th><th>Modules</th><th>Lines</th>"
            f"<th>Components</th></tr>{''.join(rows)}</table>")


def _changes(older: Mapping[str, Any], newer: Mapping[str, Any]) -> str:
    found = diff(older, newer)
    parts = [f"<p>From <code>{esc(found['a']['short'])}</code> to <code>{esc(found['b']['short'])}</code>: "
             + ", ".join(f"{esc(key)} {value['before']:,} → {value['after']:,}" for key, value in
                         found["stats"].items()) + ".</p>"]

    def listing(title: str, names: Sequence[str], css: str, sign: str) -> None:
        if names:
            items = "".join(f'<li class="{css}">{sign} {esc(name)}</li>' for name in names[:60])
            more = f"<li class=muted>… {len(names) - 60} more</li>" if len(names) > 60 else ""
            parts.append(f"<h3>{esc(title)}</h3><ul class=changes>{items}{more}</ul>")

    listing("Components added", found["components"]["added"], "added", "+")
    listing("Components removed", found["components"]["removed"], "removed", "−")
    listing("Modules added", found["modules"]["added"], "added", "+")
    listing("Modules removed", found["modules"]["removed"], "removed", "−")
    listing("Dependencies added", [f"{dep['from']} → {dep['to']} ({dep['weight']})"
                                   for dep in found["dependencies"]["added"]], "added", "+")
    listing("Dependencies removed", [f"{dep['from']} → {dep['to']} ({dep['weight']})"
                                     for dep in found["dependencies"]["removed"]], "removed", "−")
    parts.append(f'<div class="figure">{diagrams.diff_svg(older, newer, prefix="rdiff")}</div>')
    return "".join(parts)


def _components(snapshot: Mapping[str, Any]) -> str:
    rows = "".join(
        f"<tr><td>{esc(item['name'])}</td><td>{esc(item['kind'])}</td><td class=num>{item.get('layer', 0)}</td>"
        f"<td class=num>{item.get('modules', 0)}</td><td class=num>{int(item.get('lines', 0)):,}</td>"
        f"<td>{esc(item.get('summary', ''))}</td></tr>"
        for item in sorted(snapshot.get("components", []), key=lambda item: (-int(item.get("layer", 0)),
                                                                             str(item["id"]))))
    return ("<table><tr><th>Component</th><th>Kind</th><th>Layer</th><th>Modules</th><th>Lines</th><th>Summary</th>"
            f"</tr>{rows}</table>")


def render(snapshots: Sequence[Mapping[str, Any]]) -> str:
    """The report for the snapshots of one project, oldest first."""
    if not snapshots:
        raise ValueError("no snapshot")
    newest, oldest = snapshots[-1], snapshots[0]
    project = newest["project"]
    sections = [
        f"<h1>{esc(project['name'])}</h1><div class=muted><code>{esc(project['root'])}</code> · newest version "
        f"<code>{esc(newest['version']['short'])}</code> {esc(newest['version']['date'])} · "
        f"{len(snapshots)} version{'s' if len(snapshots) != 1 else ''} analysed</div>",
        _stats(newest),
        "<h2>Versions</h2>", _timeline(snapshots),
        "<h2>Architecture</h2><p class=muted>Components in layers (longest path after SCC condensation); arrows are "
        "module imports between components, their width and number the weight; dashed arrows are imports made only "
        "inside functions.</p>",
        f'<div class="figure">{diagrams.architecture_svg(newest, prefix="rarch")}</div>',
    ]
    if len(snapshots) > 1:
        sections += ["<h2>What changed</h2>", _changes(oldest, newest)]
    sections += ["<h2>Components</h2>", _components(newest)]
    for number, sequence in enumerate(newest.get("sequences", [])[:4]):
        if number == 0:
            sections.append("<h2>Call sequences</h2>")
        sections.append(f"<h3>{esc(sequence['title'])}</h3>"
                        f'<div class="figure">{diagrams.sequence_svg(newest, sequence["id"], f"rseq{number}")}'
                        "</div>")
    code = [item for item in newest.get("components", []) if item.get("classes")
            and item.get("kind") not in {"tests", "docs", "config"}]
    if code:
        largest = max(code, key=lambda item: (int(item.get("classes", 0)), str(item["id"])))
        sections.append(f"<h2>Classes of {esc(largest['name'])}</h2>"
                        f'<div class="figure">{diagrams.classes_svg(newest, str(largest["id"]), prefix="rcls")}'
                        "</div>")
    external = newest.get("external", [])
    if external:
        rows = "".join(f"<tr><td>{esc(item['name'])}</td><td>{esc(item.get('version', ''))}</td>"
                       f"<td>{esc(item.get('source', ''))}</td><td class=num>{item.get('imported', 0)}</td></tr>"
                       for item in external)
        sections.append("<h2>External dependencies</h2><table><tr><th>Name</th><th>Version</th><th>Declared in</th>"
                        f"<th>Imported by</th></tr>{rows}</table>")
    cycles = newest.get("cycles", [])
    if cycles:
        sizes = ", ".join(str(len(cycle)) for cycle in cycles[:12])
        sections.append(f"<h2>Dependency cycles</h2><p>{len(cycles)} cycles among modules (sizes {esc(sizes)}); "
                        f"{len(newest.get('import_cycles', []))} of them through module-level imports alone.</p>")
    title = f"{project['name']}: system design"
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title>'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>{STYLE}</style></head>'
            f"<body>{''.join(sections)}<p class=muted>Made by voice-os studio from the code alone; no model was "
            "used.</p></body></html>\n")
