#!/usr/bin/env python3
"""GATE-3's coverage report (RFC-01 A8 and A9; Ahmad's D2): docs/aios/EFFECT_COVERAGE.json and EFFECT_COVERAGE.md.

usage: scripts/effect_coverage.py <sinks.json> <classes.json> <measure.json> [<out dir>]

Its inputs, each made outside this script:
- ``sinks.json`` and ``classes.json``: the independent auditor's scanner and classifier, re-run on the final tree
  (state/backups/program/aios-2026-11-18-phase3/sinks/scan_sinks.py and classify.py, with the commands of its
  SINK_INVENTORY.md §1). The scanner parses the tree; it never imports it.
- ``measure.json``: the whole suite's measurement (tests/guard_recorder.py, on with VOICE_OS_GUARD_RECORD): every
  guarded call by where, kind and decision, and every effect the audit hook saw below the primitives.
- The guard's own tables, read here from voice_os.authgate: PRIMITIVES, MODES, EXEMPT and INTERNAL.

Every effectful site of the scan is put in exactly one of Ahmad's five categories (CATEGORIES), with its evidence: by
the first rule of RULES that matches it (a reading of the code, each with its reason), else by the auditor's class
(A, B, C, D, P, each mapped with its reason). A site no rule places is an "unresolved effectful bypass": that list
must be empty, and the script exits 1 when it is not, as GATE-3 is then BLOCKED.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from voice_os import authgate  # noqa: E402

PROTECTED = "gateway-protected"
INTERNAL = "authorised internal operation"
READ_ONLY = "explicitly exempt read-only operation"
UNREACHABLE = "unreachable or disabled"
UNRESOLVED = "unresolved effectful bypass"
CATEGORIES = (PROTECTED, INTERNAL, READ_ONLY, UNREACHABLE, UNRESOLVED)
WHAT = {
    PROTECTED: "runs inside a Gateway.executing block, or behind a guarded primitive under a live grant",
    INTERNAL: "Voice OS's own internal effect, with its exemption, reason and evidence",
    READ_ONLY: "a read only: it writes, sends, signals and spawns nothing",
    UNREACHABLE: "no entry point of the product reaches it, or it is off by construction",
    UNRESOLVED: "must be empty; if it is not, GATE-3 is BLOCKED",
}

# (module regex, function regex, kind regex, category, evidence): read in order, first match wins. Each names what it
# rests on: a test, a pin, a gateway decision or a reading of the code at the final commit.
_CONSENT = ("a model request on the person's configured consent (GATE-2, BC-11): decided by the gateway "
            "(consent.Gated, authz.CONSENT_PAIRS) and sent inside Gateway.executing, its route bound to the grant; "
            "every provider request is the guarded primitive llm.CloudModel._ask_model or _ask_prompt")
_READER = "a read of the desktop's state (a window query, the clipboard read, the screen size): it changes nothing"
RULES: list[tuple[str, str, str, str, str]] = [
    # GATE-2's E items, which the auditor's static rules (written at 3651fb2) still read as E.
    (r"^(autopilot|planning)$", r"^(Autopilot\.(plan|_replan|_check_outcome|_decide)|plan_request)$", "cloud_send",
     PROTECTED, _CONSENT + " (autopilot_round, plan_request)"),
    (r"^ptt$", r"^Actor\.(_write_into|_compose|_answer|_model_plan)$", "cloud_send", PROTECTED,
     _CONSENT + " (write_text, compose_text, answer_question, plan_request)"),
    (r"^consent$", r"^Gated\.ask$", "cloud_send", PROTECTED, _CONSENT),
    (r"^consent$", r"^run_round$", "memory", INTERNAL,
     "the autopilot round's own task record (the task store, Voice OS's state), written as its steps run"),
    (r"^writing$", r"^Writer\._replace_revision$", "", PROTECTED,
     "the revision's replacement under its spoken grant, and the undo only under a grant derived from that approved "
     "revision (GATE-2's E7, BC-9), both inside Gateway.executing; every desktop effect is a guarded primitive"),
    # Voice OS's own records.
    (r"^authgate$", r"^(EffectLog\.|_own_regular$)", "file_write", INTERNAL,
     "the effect log (state/effects.jsonl, its .1 and .lock): the audit sink every decision is written to (C2)"),
    (r"^agentjobs$", r"^Board\._cancel$", "", INTERNAL,
     "the end of a job Voice OS started, after a decision already made: a capability's cancel only through the "
     "guarded agentjobs.Board.cancel (under its grant), Stop and Quit through agentjobs.stop_all (authgate.INTERNAL)"),
    (r"^choose$", r"^_lists$", "spawn", READ_ONLY, "screen.Screen.accessible_lists: reads the window's lists"),
    (r"^media$", r"^read_tool$", "spawn", READ_ONLY,
     "media.is_read admits only gdbus ListNames and Properties.Get and wpctl get-volume (one fixed read each); anything "
     "else goes to the guarded media.run_tool (tests/test_effect_enforce.py, MediaReadTests)"),
    (r"^lifecycle$", r"^raise_window$", "spawn", INTERNAL,
     "a second start of the window brings Voice OS's own window forward (authgate.INTERNAL, its caller pinned)"),
    # The Desktop's own runner and reads (class P: placed here).
    (r"^desktop$", r"^Desktop\.(_run|_typed|_paste|_clip_read|_clip_write|_restore|_glide|_attempt)$", "",
     PROTECTED, "the Desktop's helper runner inside its guarded primitives (every effect method calls require "
     "first); the reads that also reach it change nothing (RFC-01 §4.6)"),
    (r"^desktop$", r"^Desktop\.", "", READ_ONLY, _READER),
    (r"^nav\.desktopconf$", r"^run_program$", "", PROTECTED,
     "the settings tools' runner: a change only through the guarded nav.desktopconf.write, under its grant; the "
     "reads (list, read) change nothing"),
    (r"^paths$", r"", "", INTERNAL, "Voice OS's own state writers (paths.py): files under state/ and its config"),
    (r"^llm$", r"^(_open|ModelChain\.ask|CloudModel\.ask)$", "", PROTECTED,
     "a model request reaches a provider only through the guarded llm.CloudModel._ask_model or _ask_prompt"),
    (r"^assistant$", r"^_client$", "", PROTECTED, "the Claude SDK's client; its request only through the guarded "
     "assistant._create inside assistant.Assistant.ask (both guarded)"),
    (r"^models$", r"^http_fetch$", "", INTERNAL,
     "the local model server on this computer: loopback only (models.LOOPBACK, checked by its callers); nothing "
     "leaves the computer"),
    (r"^cancel$", r"", "", INTERNAL, "Stop's and the time limits' signals to the helpers Voice OS started "
     "(authgate.INTERNAL: cancel.CancelToken.cancel, track, _kill, end_group)"),
    # Outside the product, and the person's own typed commands.
    (r"^(devgate|devgit|devlogs)$", r"", "", UNREACHABLE,
     "the developer gate (scripts/gate.py): no product entry point imports it (GATE-2's M7, tests/test_non_effects.py)"),
    (r"^(lifecycle|__main__|panel)$", r"", "file_write", INTERNAL,
     "Voice OS's own install, autostart and menu entries, written on the person's typed command or click in its own "
     "window (voice-os install / autostart / uninstall)"),
    (r"^(studio\.cli|theater\.cli|theater\.export)$", r"", "", INTERNAL,
     "the person's typed voice-os studio / theater command: its own analysis files, snapshots and exports"),
    (r"^(bridge|console\.server)$", r"", "", INTERNAL,
     "Voice OS's own loopback listener (127.0.0.1): the browser bridge and the console server"),
    (r"^console\.cli$", r"^(run|open_own|_launch|launch_file|main)$", "", INTERNAL,
     "the person's typed voice-os console: Voice OS's own console page (authgate.INTERNAL console.cli.open_own)"),
]
# The auditor's B class (an owner path that asks), by its reason: each now has its gateway decision (GATE-2's
# inventory) and its effects pass through guarded primitives; Stop's own entries are internal.
B_RULES: list[tuple[str, str, str]] = [
    (r"^Stop", INTERNAL, "Stop and Quit (authgate.INTERNAL: cancel, agentjobs.stop_all, agentpipes.stop_all)"),
    (r"", PROTECTED, "an owner path decided by the gateway (docs/aios/GATEWAY_INVENTORY.md, GATE-2), its effects "
                     "through guarded primitives"),
]

# The auditor's classes (classify.py), mapped. Its reason is kept as the site's evidence, after these words.
CLASS_CATEGORY = {
    "A": (PROTECTED, "reached only through a registered capability's run, which the runtime calls only inside "
                     "Gateway.executing (RFC-01 I-A3; the T6 sentinel over the runtime's suites)"),
    "C": (INTERNAL, "Voice OS's own state, helpers or window"),
    "D": (READ_ONLY, "a read despite its look"),
}


def place(site: dict[str, Any], auditor: dict[str, str]) -> tuple[str, str]:
    """The category of ``site`` and its evidence."""
    module, function, kind = site["module"], site["function"], site["kind"]
    where = f"{module}.{function}"
    if where in authgate.PRIMITIVES:
        if where in authgate.EXEMPT:
            return INTERNAL, f"{where}: Stop's own safety action (authgate.EXEMPT), after Stop removed every grant"
        return PROTECTED, f"inside the guarded primitive {where} (require {', '.join(authgate.PRIMITIVES[where])})"
    for module_rule, function_rule, kind_rule, category, evidence in RULES:
        if re.search(module_rule, module) and re.search(function_rule, function) and re.search(kind_rule, kind):
            return category, evidence
    if auditor.get("class") == "B":
        for reason_rule, category, evidence in B_RULES:
            if re.search(reason_rule, auditor.get("reason", "")):
                return category, f"{evidence}; the auditor: {auditor.get('reason', '')}"
    mapped = CLASS_CATEGORY.get(auditor.get("class", ""))
    if mapped is not None:
        return mapped[0], f"{mapped[1]}; the auditor: {auditor.get('reason', '')}"
    return UNRESOLVED, f"not placed; the auditor's class {auditor.get('class', '?')}: {auditor.get('reason', '')}"


# The 66 owner paths of docs/aios/GATEWAY_INVENTORY.md and their final dispositions (gate2.md §4, GATE-2's report; the
# rows are the inventory's numbers). GATE-3 adds the guarded primitives each acting row's effects pass through.
INVENTORY: list[tuple[str, str]] = [
    ("1, 13, 14, 15, 22", "typing: the writer's type_text and undo_typing pairs (A7+); its desktop effects are guarded"),
    ("2, 3, 4, 8, 9", "field dictation: (\"field\", \"dictate_text\") one decision per phrase (A7); guarded effects"),
    ("5, 10", "tier-0 reads (row 10's clipboard sentinel: the writer's read-back, under the phrase's grant)"),
    ("6, 59", "the listen path's one gateway (Q2, BC-5): (\"engine\", \"dictate_text\"); guarded effects"),
    ("7, 27, 28, 30, 31, 33, 34, 37, 40, 45, 46, 47, 48, 49, 50, 51, 52, 54, 61, 62, 63, 64, 65, 66",
     "exempt with the inventory's reasons (reads, Voice OS's own state, the person's typed commands)"),
    ("11, 60", "the writer's revision (A5)"),
    ("12", "the undo: unasked only under a grant derived from the approved revision (E7, BC-9); else refused"),
    ("16, 17, 58", "the forms' fill and submit (A4); their AT-SPI calls are guarded primitives"),
    ("18, 19", "the page's aim and typing: (\"page\", \"aim_field\"), (\"page\", \"type_text\") (A7+)"),
    ("20", "the add-on lookup: (\"runtime\", \"addon_lookup\") before any request (E1, BC-8); amo.search guarded"),
    ("21, 23, 24 (request), 25", "model requests on the configured consent (BC-11); every provider request guarded"),
    ("22 (request)", "compose_text on the configured consent; its typing through the writer's pair"),
    ("21 and 24 (question), 26, 35, 38, 39, 41, 43, 56, 57",
     "the actor's questions, their refusals and the fix job's lease (A6); each ends at what it proved (GATE-3)"),
    ("29, 36, 44", "runtime steps (A3); 29's plan list and the binders measured by GATE-3 (M1)"),
    ("32, 53", "measured by GATE-3 (a draft save; the pipeline's later steps on their thread)"),
    ("42", "cancel all asks (cancel_schedules: 2); one named schedule unasked (cancel_schedule: 1); guarded schedule"),
    ("55", "Stop through the gateway (A2); its own entries are authgate.INTERNAL"),
]

HISTORICAL = {
    "sites_at_3651fb2": 982, "class_e_sites_at_3651fb2": 18, "class_e_items_at_3651fb2": "E1-E10",
    "source": "state/backups/program/aios-2026-11-18-phase3/sinks/SINK_INVENTORY.md",
}


def primitive_lines() -> dict[str, str]:
    """Each primitive's "file:line" at this tree, from the AST of src."""
    import ast

    found: dict[str, str] = {}
    for path in sorted((ROOT / "src" / "voice_os").rglob("*.py")):
        module = ".".join(path.relative_to(ROOT / "src" / "voice_os").with_suffix("").parts)
        tree = ast.parse(path.read_text(encoding="utf-8"))

        def visit(node: ast.AST, scope: list[str], module: str = module, path: Path = path) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.ClassDef):
                    visit(child, [*scope, child.name])
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    where = ".".join([module, *scope, child.name])
                    if where in authgate.PRIMITIVES:
                        found[where] = f"{path.relative_to(ROOT)}:{child.lineno}"
                    visit(child, [*scope, child.name])

        visit(tree, [])
    return found


def measured(measure: dict[str, Any]) -> dict[str, Any]:
    """The measurement by primitive and kind: calls under a grant, calls without one (by decision and by the entry
    the test called), and the audit hook's effects by where they ran."""
    by_where: dict[str, Counter[str]] = defaultdict(Counter)
    unauthorised: dict[str, Counter[str]] = defaultdict(Counter)
    for row in measure.get("guarded", []):
        by_where[row["where"]][row["decision"]] += row["count"]
        if row["decision"] != "granted":
            unauthorised[row["where"]][row["entry"] or "(the test itself)"] += row["count"]
    under: Counter[str] = Counter()
    for row in measure.get("hooked", []):
        under[row["under"]] += row["count"]
    return {"by_where": {where: dict(counts) for where, counts in sorted(by_where.items())},
            "unauthorised_by_entry": {where: dict(counts) for where, counts in sorted(unauthorised.items())},
            "audit_hook_by_place": dict(under)}


def markdown(report: dict[str, Any]) -> str:
    """The report for people: EFFECT_COVERAGE.json's summary, generated with it (never edited by hand)."""
    lines = [
        "# Effect coverage (GATE-3: RFC-01 A8 and A9)", "",
        f"Generated by `scripts/effect_coverage.py` at `{report['commit'][:12]}` from the independent auditor's scanner "
        "re-run on this tree, the guard's own tables and the whole suite's measurement. The machine-readable form, "
        "with every site and its evidence, is `EFFECT_COVERAGE.json`; this page is its summary.", "",
        "## Ahmad's five categories", "", "| Category | Meaning | Sites |", "|---|---|---:|"]
    for category, entry in report["categories"].items():
        lines.append(f"| {category} | {entry['meaning']} | {entry['sites']} |")
    lines += ["", f"Unresolved effectful bypasses: **{len(report['unresolved'])}**.", "",
              "## Each kind: its mode, its primitives and the suite's calls", "",
              "| Kind | Mode | Primitives (`where`, `file:line`) | Calls under a grant | Calls without one (tests) |",
              "|---|---|---|---:|---:|"]
    for kind, entry in sorted(report["kinds"].items()):
        primitives = "<br>".join(f"`{item['where']}` {item['at']}" + (" (exempt)" if item["exempt"] else "")
                                 for item in entry["primitives"])
        lines.append(f"| {kind} | {entry['mode']} | {primitives} | {entry['calls_granted']} | "
                     f"{sum(entry['unauthorised'].values())} |")
    lines += ["", "## Exemptions", "", "| Primitive | Why |", "|---|---|"]
    for where in report["exempt"]:
        lines.append(f"| `{where}` | Stop's own key release, after Stop removed every grant |")
    lines += ["", "## Voice OS's own effects (authgate.INTERNAL)", "", "| Entry | Why |", "|---|---|"]
    for where, why in report["internal"].items():
        lines.append(f"| `{where}` | {why} |")
    lines += ["", "## Static sites by kind", "", "| Kind | Sites |", "|---|---:|"]
    for kind, count in sorted(report["sites_by_kind"].items()):
        lines.append(f"| {kind} | {count} |")
    lines += ["", "## The 66 owner paths (docs/aios/GATEWAY_INVENTORY.md), final dispositions", "",
              "| Rows | Disposition |", "|---|---|"]
    for row in report["inventory_paths"]:
        lines.append(f"| {row['rows']} | {row['disposition']} |")
    historical = report["historical"]
    lines += ["", "## Against the historical inventory", "",
              f"At `3651fb2` the auditor counted {historical['sites_at_3651fb2']} sites, "
              f"{historical['class_e_sites_at_3651fb2']} of them class E ({historical['class_e_items_at_3651fb2']}). "
              f"This tree has {sum(report['sites_by_kind'].values())} sites; the differences by module, and where "
              "each of the auditor's class E sites is placed now, are in the batch's test log "
              "(docs/log.d/2026-11-22-aios-guard-a9.testlog.md); every site's placement and evidence is in "
              "EFFECT_COVERAGE.json.", ""]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    sinks = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    auditor = json.loads(Path(argv[2]).read_text(encoding="utf-8"))["classes"]
    measure = json.loads(Path(argv[3]).read_text(encoding="utf-8"))
    out = Path(argv[4]) if len(argv) > 4 else ROOT / "docs" / "aios"
    sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                         check=False).stdout.strip()
    sites = []
    for site in sinks["sites"]:
        category, evidence = place(site, auditor.get(site["id"], {}))
        sites.append({"id": site["id"], "module": site["module"], "function": site["function"], "kind": site["kind"],
                      "file": site["file"], "line": site["line"], "call": site["call"][:120],
                      "auditor_class": auditor.get(site["id"], {}).get("class", ""), "category": category,
                      "evidence": evidence})
    counts = Counter(site["category"] for site in sites)
    unresolved = [site for site in sites if site["category"] == UNRESOLVED]
    lines = primitive_lines()
    measurement = measured(measure)
    kinds: dict[str, Any] = {}
    for where, required in authgate.PRIMITIVES.items():
        for kind in required:
            entry = kinds.setdefault(kind, {"mode": authgate.MODES.get(kind, authgate.MODE) if hasattr(authgate, "MODES")
                                            else authgate.MODE, "primitives": [], "calls_granted": 0,
                                            "unauthorised": {}})
            seen = measurement["by_where"].get(where, {})
            entry["primitives"].append({"where": where, "at": lines.get(where, ""), "guarded": True,
                                        "exempt": where in authgate.EXEMPT, "calls_granted": seen.get("granted", 0),
                                        "calls_not_granted": sum(n for d, n in seen.items() if d != "granted")})
            entry["calls_granted"] += seen.get("granted", 0)
            for decision, number in seen.items():
                if decision != "granted":
                    entry["unauthorised"][where] = entry["unauthorised"].get(where, 0) + number
    report = {
        "schema": "aios.effect-coverage/1", "commit": sha, "scanner_tree_sha256": sinks.get("tree_sha256", ""),
        "categories": {category: {"meaning": WHAT[category], "sites": counts.get(category, 0)}
                       for category in CATEGORIES},
        "unresolved": unresolved, "exempt": sorted(authgate.EXEMPT), "internal": dict(authgate.INTERNAL),
        "kinds": kinds, "sites_by_kind": dict(Counter(site["kind"] for site in sites)),
        "sites_by_module": {module: dict(Counter(site["kind"] for site in sites if site["module"] == module))
                            for module in sorted({site["module"] for site in sites})},
        "measurement": measurement, "inventory_paths": [{"rows": rows, "disposition": what} for rows, what in INVENTORY],
        "historical": HISTORICAL, "sites": sites,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "EFFECT_COVERAGE.json").write_text(json.dumps(report, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    (out / "EFFECT_COVERAGE.md").write_text(markdown(report), encoding="utf-8")
    print(f"{len(sites)} sites: " + ", ".join(f"{category} {counts.get(category, 0)}" for category in CATEGORIES))
    for site in unresolved:
        print(f"UNRESOLVED {site['id']} {site['module']}.{site['function']} {site['kind']}: {site['evidence'][:120]}")
    return 1 if unresolved else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
