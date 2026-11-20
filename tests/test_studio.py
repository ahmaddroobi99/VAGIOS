"""voice_os.studio: one version's analysis, the graph algorithms, grouping, layout, diagrams, the store and the diff.

Every project is a fixture written under tmp_path (tests/studio_fixtures.py); no test reads the real repository's
state or writes outside tmp_path.
"""

from __future__ import annotations

import json
import os
import random
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

from tests.studio_fixtures import EVIL, PROJECT, write
from voice_os.studio import analyze, diagrams, graph, grouping, layout, pyfacts, scan, store
from voice_os.studio.analyze import ProjectRef, VersionRef
from voice_os.studio.history import analyse
from voice_os.studio.resolve import Resolver, module_table

@pytest.fixture(autouse=True)
def _no_user_git_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """git, when the code under test runs it, reads no user or system configuration."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)


CONTRACT = {"schema", "project", "version", "languages", "stats", "components", "dependencies", "modules", "classes",
            "entrypoints", "sequences", "external", "cycles"}


def _snapshot(root: Path, commit: str = "WORKTREE", index: int = 0, of: int = 1) -> dict[str, Any]:
    found = scan.read_tree(root)
    facts = {path: pyfacts.file_facts(path, data) for path, data in found.files.items()}
    return analyze.snapshot(ProjectRef(root.name, store.slug(root), str(root)),
                            VersionRef(commit, commit[:7], "2026-01-01T00:00:00+00:00", "subject", "Ada", index, of),
                            facts)


@pytest.fixture()
def demo(tmp_path: Path) -> Path:
    return write(tmp_path / "demo", PROJECT)


# ------------------------------------------------------------------------------------------------- the snapshot


def test_snapshot_keeps_the_contract_keys(demo: Path) -> None:
    snap = _snapshot(demo)
    assert CONTRACT <= set(snap)
    assert snap["schema"] == "aios.design/1"
    assert set(snap["project"]) == {"name", "slug", "root"}
    assert {"commit", "short", "date", "subject", "author", "index", "of"} <= set(snap["version"])
    assert {"files", "lines", "modules", "classes", "functions", "tests"} <= set(snap["stats"])
    for component in snap["components"]:
        assert {"id", "name", "kind", "path", "files", "lines", "layer", "summary"} <= set(component)
        assert component["kind"] in {"package", "module", "app", "ui", "tests", "docs", "config", "scripts"}
    for module in snap["modules"]:
        assert {"id", "path", "component", "lines", "imports", "classes", "functions", "doc"} <= set(module)
    for item in snap["classes"]:
        assert {"id", "module", "name", "bases", "methods"} <= set(item)
    for entry in snap["entrypoints"]:
        assert {"id", "kind", "path"} <= set(entry) and entry["kind"] in {"cli", "main", "script", "web"}
    for sequence in snap["sequences"]:
        assert {"id", "title", "entry", "steps"} <= set(sequence)
        for step in sequence["steps"]:
            assert {"from", "to", "call", "note"} <= set(step)
    for external in snap["external"]:
        assert {"name", "version", "source"} <= set(external)
    json.dumps(snap)


def test_modules_imports_classes_and_cycles(demo: Path) -> None:
    snap = _snapshot(demo)
    modules = {item["id"]: item for item in snap["modules"]}
    assert {"demo", "demo.cli", "demo.core", "demo.store", "demo.util", "scripts.tool", "tests.test_core",
            "web/app", "web/helper"} <= set(modules)
    assert set(modules["demo.cli"]["imports"]) == {"demo.core", "demo.store"}
    assert modules["demo.util"]["lazy"] == ["demo.cycle_b"]
    assert modules["web/app"]["imports"] == ["web/helper"]
    classes = {item["id"]: item for item in snap["classes"]}
    assert classes["demo.store.Store"]["bases"] == ["Base"]
    assert classes["demo.store.Store"]["inherits"] == ["demo.store.Base"]
    assert "path" in classes["demo.store.Store"]["fields"]
    assert ["demo.cycle_a", "demo.cycle_b"] in snap["cycles"]
    assert ["demo.cycle_a", "demo.cycle_b"] in snap["import_cycles"]
    external = {item["name"]: item for item in snap["external"]}
    assert external["requests"]["version"] == "2.31.0" and external["requests"]["source"] == "pyproject.toml"
    assert external["lodash"]["source"] == "imports"
    assert snap["stats"]["tests"] == 1


def test_components_by_package_and_folder(demo: Path) -> None:
    snap = _snapshot(demo)
    kinds = {item["id"]: item["kind"] for item in snap["components"]}
    assert kinds["demo"] == "package" and kinds["tests"] == "tests" and kinds["scripts"] == "scripts"
    assert kinds["web"] == "ui" and kinds["docs"] == "docs"
    owners = [module["component"] for module in snap["modules"]]
    assert all(owner in kinds for owner in owners)
    files = sum(item["files"] for item in snap["components"])
    assert files == snap["stats"]["files"]


def test_entrypoints_and_sequences(demo: Path) -> None:
    snap = _snapshot(demo)
    entries = {item["id"]: item for item in snap["entrypoints"]}
    assert entries["demo.cli:main"]["kind"] == "cli" and entries["demo.cli:main"]["name"] == "demo"
    assert entries["scripts.tool:__main__"]["kind"] == "script"
    assert entries["web/index.html"]["kind"] == "web"
    first = next(item for item in snap["sequences"] if item["entry"] == "demo.cli:main")
    calls = [(step["from"], step["to"], step["call"]) for step in first["steps"]]
    assert ("demo.cli", "demo.store", "Store()") in calls
    assert ("demo.cli", "demo.core", "run()") in calls
    assert ("demo.core", "demo.util", "clean()") in calls
    # self.save() resolves to the inherited Base.save, and calls are in source order
    assert calls.index(("demo.cli", "demo.store", "Store()")) < calls.index(("demo.cli", "demo.core", "run()"))


def test_layers_go_down_every_dependency_after_condensation(demo: Path) -> None:
    snap = _snapshot(demo)
    layer = {item["id"]: item["layer"] for item in snap["components"]}
    successors: dict[str, set[str]] = {}
    for dep in snap["dependencies"]:
        if dep["eager"]:
            successors.setdefault(dep["from"], set()).add(dep["to"])
    owner = {member: number for number, scc in enumerate(graph.strongly_connected(layer, successors))
             for member in scc}
    for dep in snap["dependencies"]:
        if dep["eager"] and owner[dep["from"]] != owner[dep["to"]]:
            assert layer[dep["from"]] > layer[dep["to"]], dep


# ------------------------------------------------------------------------------------------------------- graphs


def _random_graph(seed: int, nodes: int = 40, edges: int = 120) -> tuple[list[str], dict[str, set[str]]]:
    rng = random.Random(seed)
    names = [f"n{number:02d}" for number in range(nodes)]
    successors: dict[str, set[str]] = {}
    for _ in range(edges):
        a, b = rng.sample(names, 2)
        successors.setdefault(a, set()).add(b)
    return names, successors


@pytest.mark.parametrize("seed", range(6))
def test_longest_path_layering_property(seed: int) -> None:
    names, successors = _random_graph(seed)
    layers = graph.longest_path_layers(names, successors)
    components = graph.strongly_connected(names, successors)
    owner = {member: number for number, scc in enumerate(components) for member in scc}
    assert sorted(member for scc in components for member in scc) == sorted(names)
    for scc in components:
        assert len({layers[member] for member in scc}) == 1
    for a, targets in successors.items():
        for b in targets:
            if owner[a] != owner[b]:
                assert layers[a] > layers[b]
    # longest path: a node above 0 has a successor exactly one layer down
    for name in names:
        if layers[name]:
            below = [layers[b] for member in components[owner[name]] for b in successors.get(member, ())
                     if owner[b] != owner[name]]
            assert max(below) == layers[name] - 1


def test_tarjan_finds_cycles_and_reverse_topological_order() -> None:
    successors = {"a": {"b"}, "b": {"c"}, "c": {"a", "d"}, "d": {"e"}, "e": set(), "f": {"f"}}
    components = graph.strongly_connected(successors, successors)
    assert ["a", "b", "c"] in components
    position = {member: number for number, scc in enumerate(components) for member in scc}
    assert position["e"] < position["d"] < position["a"]
    assert graph.cycles(successors, successors) == [["a", "b", "c"], ["f"]]


@pytest.mark.parametrize("seed", range(4))
def test_communities_with_an_order_keep_the_quotient_acyclic(seed: int) -> None:
    rng = random.Random(seed)
    names = [f"m{number:02d}" for number in range(36)]
    order: dict[str, set[str]] = {}
    weights: dict[tuple[str, str], float] = {}
    for _ in range(110):
        a, b = sorted(rng.sample(names, 2))  # edges from lower to higher name: a DAG
        order.setdefault(a, set()).add(b)
        weights[(a, b)] = weights.get((a, b), 0.0) + 1.0
    groups = graph.communities(names, weights, max_size=9, order=order)
    assert sorted(member for group in groups for member in group) == sorted(names)
    assert max(len(group) for group in groups) <= 9
    label = {member: group[0] for group in groups for member in group}
    quotient: dict[str, set[str]] = {}
    for a, targets in order.items():
        for b in targets:
            if label[a] != label[b]:
                quotient.setdefault(label[a], set()).add(label[b])
    assert graph.cycles(list(quotient) + [t for ts in quotient.values() for t in ts], quotient) == []


def test_implied_edges_are_a_transitive_reduction() -> None:
    successors = {"a": {"b", "c", "d"}, "b": {"c"}, "c": {"d"}, "x": {"y"}, "y": {"x", "d"}}
    assert graph.implied(["a", "b", "c", "d", "x", "y"], successors) == {("a", "c"), ("a", "d")}


def test_flat_package_is_split_into_named_groups(tmp_path: Path) -> None:
    files = {"src/flat/__init__.py": ""}
    for number in range(12):
        files[f"src/flat/ui{number:02d}.py"] = "from flat import base\nfrom flat import ui_core\n"
    files["src/flat/ui_core.py"] = "from flat import base\n"
    for number in range(10):
        files[f"src/flat/net{number:02d}.py"] = "from flat import base\nfrom flat import netio\n"
    files["src/flat/netio.py"] = "from flat import base\n"
    files["src/flat/files.py"] = "from flat import base\n"
    files["src/flat/fileops.py"] = "from flat import files\n"
    files["src/flat/base.py"] = '"""Shared helpers."""\n'
    snap = _snapshot(write(tmp_path / "flat", files))
    groups = [item for item in snap["components"] if item["id"].startswith("flat/")]
    assert 3 <= len(groups) <= grouping.MAX_GROUPS
    by_member = {member: item["id"] for item in groups for member in item["members"]}
    assert len(by_member) == sum(len(item["members"]) for item in groups) == 28
    assert by_member["flat.base"] == "flat/foundation"
    assert by_member["flat.files"] == by_member["flat.fileops"]
    assert by_member["flat.ui00"] == by_member["flat.ui_core"] != by_member["flat.net00"]
    assert {item["rule"] for item in groups} <= {"prefix", "community", "foundation", "standalone"}


def test_families_by_stem() -> None:
    names = {"files": "files", "fileops": "fileops", "agent": "agent", "agents": "agents", "agentjobs": "agentjobs",
             "resume": "resume", "resultlist": "resultlist", "web": "web"}
    found = sorted(sorted(family) for family in grouping.families(names))
    assert found == [["agent", "agentjobs", "agents"], ["fileops", "files"]]


def test_resolver_relative_and_sibling_imports(tmp_path: Path) -> None:
    files = {"pkg/__init__.py": "", "pkg/a.py": "from . import b\nfrom .sub import c\n", "pkg/b.py": "",
             "pkg/sub/__init__.py": "", "pkg/sub/c.py": "from ..b import thing\n",
             "tools/run.py": "import helper\n", "tools/helper.py": ""}
    root = write(tmp_path / "rel", files)
    facts = {path: pyfacts.file_facts(path, (root / path).read_bytes()) for path in files}
    table = module_table(facts)
    resolver = Resolver(table)
    a = table["pkg.a"]
    found = set()
    for raw in facts["pkg/a.py"].python.imports:  # type: ignore[union-attr]
        found |= resolver.python_targets(a, raw)
    assert found == {"pkg.b", "pkg.sub.c"}
    c = table["pkg.sub.c"]
    raw = facts["pkg/sub/c.py"].python.imports[0]  # type: ignore[union-attr]
    assert resolver.python_targets(c, raw) == {"pkg.b"}
    run = table["tools.run"]
    raw = facts["tools/run.py"].python.imports[0]  # type: ignore[union-attr]
    assert resolver.python_targets(run, raw) == {"tools.helper"}


def test_a_file_that_does_not_parse_is_kept_with_its_error(tmp_path: Path) -> None:
    snap = _snapshot(write(tmp_path / "bad", {"bad.py": "def broken(:\n", "ok.py": "import bad\n"}))
    modules = {item["id"]: item for item in snap["modules"]}
    assert modules["bad"]["error"].startswith("SyntaxError")
    assert modules["ok"]["imports"] == ["bad"]


# --------------------------------------------------------------------------------------------------------- scan


def test_scan_skips_symlinks_large_files_and_caps(tmp_path: Path) -> None:
    outside = write(tmp_path / "outside", {"secret.py": "TOKEN = 1\n", "dir/inner.py": "x = 1\n"})
    root = write(tmp_path / "proj", {"a.py": "import b\n", "b.py": "", "big.py": "x" * 2000,
                                     "node_modules/lib.js": "", ".hidden/x.py": ""})
    os.symlink(outside / "secret.py", root / "link.py")
    os.symlink(outside / "dir", root / "linkdir")
    found = scan.read_tree(root, scan.Limits(file_bytes=1000))
    assert set(found.files) == {"a.py", "b.py"}
    assert found.skipped["symlink"] == 1 and found.skipped["over the size limit"] == 1
    capped = scan.read_tree(root, scan.Limits(files=1))
    assert len(capped.files) == 1 and capped.truncated


def test_blob_id_matches_git() -> None:
    assert scan.blob_id(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"


# ------------------------------------------------------------------------------------------------------- layout


def test_layout_edges_go_down_and_boxes_do_not_overlap() -> None:
    sizes = {name: (80.0, 30.0) for name in "abcdefg"}
    edges = [layout.EdgeSpec(a, b) for a, b in
             [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d"), ("a", "e"), ("e", "f"), ("b", "f")]]
    placed = layout.layered(sizes, edges)
    boxes = placed.boxes
    for route in placed.routes:
        ys = [y for _, y in route.points]
        assert route.shape == "down" and ys == sorted(ys)
        assert ys[0] == pytest.approx(boxes[route.source].y + 30) and ys[-1] == pytest.approx(boxes[route.target].y)
    rows: dict[float, list[layout.Box]] = {}
    for box in boxes.values():
        if not box.dummy:
            rows.setdefault(box.y, []).append(box)
    for row in rows.values():
        row.sort(key=lambda box: box.x)
        for left, right in zip(row, row[1:], strict=False):
            assert left.x + left.width / 2 <= right.x - right.width / 2
    assert boxes["g"].alone and placed.crossings == 0


def test_cross_counting() -> None:
    assert layout._crossings(["a", "b"], ["c", "d"], [("a", "d"), ("b", "c")]) == 1
    assert layout._crossings(["a", "b"], ["c", "d"], [("a", "c"), ("b", "d")]) == 0


# ----------------------------------------------------------------------------------------------------- diagrams


def test_every_diagram_is_well_formed_and_escaped(demo: Path) -> None:
    snap = _snapshot(demo)
    component = next(item["id"] for item in snap["components"] if item["id"] == "demo")
    drawings = [diagrams.architecture_svg(snap), diagrams.architecture_svg(snap, reduce=False),
                diagrams.dependencies_svg(snap, component), diagrams.classes_svg(snap, component),
                diagrams.classes_svg(snap, component, "demo.util"),
                diagrams.sequence_svg(snap, snap["sequences"][0]["id"]), diagrams.diff_svg(snap, snap)]
    for svg in drawings:
        root = ET.fromstring(svg)
        assert root.tag.endswith("svg")
        assert "<script" not in svg and "\x01" not in svg
        assert not any(element.tag.endswith(("script", "style", "foreignObject")) for element in root.iter())
    classes = diagrams.classes_svg(snap, component, "demo.util")
    texts = "".join(ET.fromstring(classes).itertext())
    assert EVIL.replace("\x01", "") in texts  # shown as text, never as markup


def test_unknown_names_raise_key_error(demo: Path) -> None:
    snap = _snapshot(demo)
    with pytest.raises(KeyError):
        diagrams.dependencies_svg(snap, "nope")
    with pytest.raises(KeyError):
        diagrams.sequence_svg(snap, "seq-999")
    with pytest.raises(KeyError):
        diagrams.mermaid(snap, "nope")


def test_mermaid_text(demo: Path) -> None:
    snap = _snapshot(demo)
    assert diagrams.mermaid(snap, "architecture").startswith("flowchart TD\n")
    assert "-->" in diagrams.mermaid(snap, "dependencies", component="demo")
    classes = diagrams.mermaid(snap, "classes", component="demo")
    assert classes.startswith("classDiagram") and "Base <|-- Store" in classes
    sequence = diagrams.mermaid(snap, "sequence", sequence=snap["sequences"][0]["id"])
    assert sequence.startswith("sequenceDiagram") and "->>" in sequence
    assert "<script>" not in diagrams.mermaid(snap, "architecture")


# -------------------------------------------------------------------------------------------- store and diff


def test_store_layout_and_loading(demo: Path, tmp_path: Path) -> None:
    state = tmp_path / "state"
    snaps = analyse(demo, ProjectRef("demo", store.slug(demo), str(demo))).snapshots
    index = store.save(state, snaps)
    folder = state / "studio" / store.slug(demo)
    assert sorted(path.name for path in folder.iterdir()) == ["WORKTREE.json", "index.json"]
    on_disk = json.loads((folder / "index.json").read_text())
    assert on_disk == index and on_disk["schema"] == "aios.design-index/1"
    assert set(on_disk["project"]) == {"name", "slug", "root"}
    assert {"commit", "short", "date", "subject", "author", "index", "file"} <= set(on_disk["versions"][0])
    assert on_disk["versions"][0]["file"] == "WORKTREE.json"
    assert (folder / "WORKTREE.json").stat().st_mode & 0o777 == 0o600
    assert store.load_snapshot(state, store.slug(demo), "latest")["version"]["commit"] == "WORKTREE"
    assert store.projects(state)[0]["slug"] == store.slug(demo)
    for bad in ("../x", "A", ""):
        with pytest.raises(ValueError):
            store.project_dir(state, bad)
    with pytest.raises(ValueError):
        store.snapshot_path(state, store.slug(demo), "../../etc/passwd")


def test_diff_of_two_versions(tmp_path: Path) -> None:
    before = _snapshot(write(tmp_path / "v1", {"pkg/__init__.py": "", "pkg/a.py": "from pkg import b\n",
                                               "pkg/b.py": "", "pkg/old.py": ""}), "a" * 40)
    after = _snapshot(write(tmp_path / "v2", {"pkg/__init__.py": "", "pkg/a.py": "from pkg import b\n",
                                              "pkg/b.py": "x = 1\ny = 2\n", "pkg/new.py": "from pkg import a\n",
                                              "app/main.js": "import x from './y.js'\n", "app/y.js": ""}),
                      "b" * 40)
    found = store.diff(before, after)
    assert found["schema"] == "aios.design-diff/1"
    assert found["modules"]["added"] == ["app/main", "app/y", "pkg.new"]
    assert found["modules"]["removed"] == ["pkg.old"]
    assert found["components"]["added"] == ["app"]
    assert {"id": "pkg.b", "before": 0, "after": 2, "delta": 2} in found["modules"]["changed"]
    assert found["stats"]["modules"]["delta"] == 2
    assert found["a"]["commit"] == "a" * 40 and found["b"]["commit"] == "b" * 40
