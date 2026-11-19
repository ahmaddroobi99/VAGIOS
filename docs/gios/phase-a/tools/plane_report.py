"""Tests and modules by plane, boundary and test category, from data already on disk (nothing is imported or run).

Usage (from the repository root, after import_graph.py has written its JSON):

    python -I docs/gios/phase-a/tools/plane_report.py COLLECT.txt \
        [--graph docs/gios/phase-a/tools/import_graph.json] [--planes docs/gios/phase-a/tools/planes.tsv]

COLLECT.txt is the output of ``pytest --collect-only -q``: one ``tests/test_x.py::Class::test`` line per test case,
then a ``N tests collected`` line. The test categories are read from the ``CATEGORIES`` literal in
scripts/test_report.py with ``ast`` (that script is not imported). planes.tsv is the hand classification of every
module in Phase A (ARCHITECTURE_INVENTORY.md says how it was made).

A test file counts for a plane when it imports at least one module of that plane directly, so a file can count for
several planes: the per-plane numbers overlap and do not add up to the whole run.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

PLANES = {
    "P01": "Human Interaction", "P02": "Intent and Goal Understanding", "P03": "Cognitive Intelligence",
    "P04": "Autonomous Planning", "P05": "Multi-Agent Orchestration", "P06": "Security and Governance",
    "P07": "Autonomous Execution Kernel (incl. application adapters)", "P08": "Perception and World State",
    "P09": "Verification and Evaluation", "P10": "Memory and Knowledge", "P11": "Learning and Optimization",
    "P12": "Observability and System Management", "X": "Cross-plane (contracts, loaders, helpers)",
}


def categories(path: Path) -> dict[str, list[str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "CATEGORIES":
            value = ast.literal_eval(node.value)
            return {k: [f"test_{n}.py" for n in v.split()] for k, v in value.items()}
    raise SystemExit("CATEGORIES not found")


def collected(path: Path) -> tuple[Counter[str], str]:
    counts: Counter[str] = Counter()
    total = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"tests/(test_[^:]+\.py)::", line)
        if m:
            counts[m.group(1)] += 1
        elif re.search(r"\d+ tests? collected", line):
            total = line.strip()
    return counts, total


def reachable(graph: dict[str, set[str]], roots: list[str]) -> set[str]:
    seen: set[str] = set()
    todo = list(roots)
    while todo:
        m = todo.pop()
        if m in seen:
            continue
        seen.add(m)
        todo.extend(graph.get(m, set()) - seen)
    return seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("collect")
    ap.add_argument("--graph", default="docs/gios/phase-a/tools/import_graph.json")
    ap.add_argument("--planes", default="docs/gios/phase-a/tools/planes.tsv")
    ap.add_argument("--report-script", default="scripts/test_report.py")
    args = ap.parse_args()
    g = json.loads(Path(args.graph).read_text(encoding="utf-8"))
    lines: dict[str, int] = g["lines"]
    runtime: dict[str, set[str]] = {m: set(g["module"].get(m, [])) | set(g["deferred"].get(m, []))
                                    | set(g["dynamic"].get(m, [])) for m in lines}
    tests_of: dict[str, list[str]] = g["tests_of"]
    rows: dict[str, tuple[str, list[str], str, str]] = {}
    for raw in Path(args.planes).read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.startswith("#"):
            continue
        cols = raw.split("\t")
        rows[cols[0]] = (cols[1], [p for p in cols[2].split() if p != "-"], cols[3], cols[4])
    missing = sorted(set(lines) - set(rows))
    extra = sorted(set(rows) - set(lines))
    cases, total = collected(Path(args.collect))
    cats = categories(Path(args.report_script))
    file_cat = {f: c for c, fs in cats.items() for f in fs}

    print("# Modules and tests by plane, boundary and category\n")
    print(f"Collected: {total}. Test files with collected cases: {len(cases)}. "
          f"Modules classified: {len(rows)} of {len(lines)}.")
    if missing or extra:
        print(f"\nUnclassified modules: {missing}; classified but absent: {extra}")

    print("\n## Test inventory by category (scripts/test_report.py CATEGORIES)\n")
    print("| category | files listed | files collected | test cases |")
    print("|---|---:|---:|---:|")
    for c, fs in cats.items():
        print(f"| {c} | {len(fs)} | {sum(1 for f in fs if f in cases)} | {sum(cases[f] for f in fs)} |")
    uncategorised = sorted(f for f in cases if f not in file_cat)
    listed_absent = sorted(f for f in file_cat if f not in cases)
    print(f"| **all** | {len(file_cat)} | {sum(1 for f in file_cat if f in cases)} | "
          f"{sum(cases[f] for f in file_cat)} |")
    print(f"\nCollected files in no category: {uncategorised or 'none'}. "
          f"Listed files with no collected case: {listed_absent or 'none'}.")

    def block(title: str, key: int) -> None:
        groups: dict[str, list[str]] = defaultdict(list)
        for m, row in rows.items():
            if key == 0:
                groups[row[0]].append(m)
            else:
                groups[row[2]].append(m)
        print(f"\n## {title}\n")
        print("| group | modules | lines | implemented | partial | experimental | test files importing one | "
              "test cases in them |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|")
        for name in sorted(groups):
            ms = groups[name]
            st = Counter(rows[m][3] for m in ms)
            files = {f for m in ms for f in tests_of.get(m, [])}
            label = f"{name} {PLANES[name]}" if key == 0 else name
            print(f"| {label} | {len(ms)} | {sum(lines[m] for m in ms)} | {st['implemented']} | {st['partial']} | "
                  f"{st['experimental']} | {len(files)} | {sum(cases[f] for f in files)} |")
        if key == 0:
            print("\nWith secondary planes (a module counts for its primary and every listed other plane):\n")
            print("| plane | modules (primary + secondary) | test files importing one | test cases in them |")
            print("|---|---:|---:|---:|")
            for p in PLANES:
                ms = [m for m, r in rows.items() if r[0] == p or p in r[1]]
                files = {f for m in ms for f in tests_of.get(m, [])}
                print(f"| {p} | {len(ms)} | {len(files)} | {sum(cases[f] for f in files)} |")

    block("By primary plane", 0)
    block("By proposed repository boundary (directive section 8)", 2)

    print("\n## Reachability (runtime edges: module-level, deferred, packs.MODULES)\n")
    for root in ("__main__", "panel", "ptt", "runtime", "registry", "autopilot"):
        print(f"- from {root}: {len(reachable(runtime, [root]))} of {len(lines)} modules")
    unreached = sorted(set(lines) - reachable(runtime, ["__main__"]))
    print(f"- not reachable from __main__: {unreached or 'none'}")

    print("\n## Boundary-level dependencies (module-level + deferred edges, between different boundaries)\n")
    top_of = {m: rows[m][2].split("/")[0] for m in rows}
    static = {m: set(g["module"].get(m, [])) | set(g["deferred"].get(m, [])) for m in lines}
    edges: Counter[tuple[str, str]] = Counter()
    for a in lines:
        for b in static[a]:
            if top_of[a] != top_of[b]:
                edges[(top_of[a], top_of[b])] += 1
    print("| from | to | module edges |")
    print("|---|---|---:|")
    for (a, b), n in sorted(edges.items(), key=lambda item: (-item[1], item[0]))[:25]:
        print(f"| {a} | {b} | {n} |")
    names = sorted(set(top_of.values()))
    mutual = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if (a, b) in edges and (b, a) in edges]
    print(f"\nBoundary pairs that import each other: {len(mutual)}: "
          + ", ".join(f"{a}<->{b}" for a, b in mutual))
    for name in ("contracts", "security"):
        print(f"\nWhat the `{name}` modules import: " + "; ".join(
            f"{m} -> {', '.join(sorted(static[m])) or 'nothing'}" for m in sorted(rows) if top_of[m] == name))

    print("\n## Test files by category with case counts\n")
    for c, fs in cats.items():
        print(f"- **{c}**: " + ", ".join(f"{f[5:-3]} {cases[f]}" for f in fs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
