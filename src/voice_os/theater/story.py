"""What happens in an episode, as content: the focus module, the issue, the change typed, the test and its run, the
commit message, the browser pages, the chat lines, the extensions and the settings.

Pure functions of the design, the company, the persona, the lifecycle quarter and a seeded ``random.Random``
(template filling over the design's own names: components, modules, functions, summaries). Real names come from the
design; invented ones from :mod:`voice_os.theater.company` and the fictional tool pools here.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from voice_os.theater.company import Company, Person
from voice_os.theater.design import Component, Design, Module

CONVENTIONAL = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]+)\))?!?: ")
ROLE_WORDS = {
    "security": re.compile(r"audit|polic|secret|approv|redact|auth|permission"),
    "hardware": re.compile(r"listen|stt|speech|audio|device|micro|sensor|serial"),
    "sre": re.compile(r"runtime|paths|cancel|log|monitor|health|lifecycle"),
    "design": re.compile(r"panel|orb|view|ui|screen|window"),
    "product": re.compile(r"__main__|cli|command|parse|engine"),
    "qa": re.compile(r"test|check|verify|contract|registry"),
}
# Fictional editor extensions: (id, name, publisher, purpose, settings: (key, type, default, new value, description)).
EXTENSIONS: tuple[tuple[str, str, str, str, tuple[tuple[str, str, Any, Any, str], ...]], ...] = (
    ("quietforge.testlight", "Testlight", "Quietforge", "Runs the nearest test and paints the result in the gutter.",
     (("testlight.runOnSave", "boolean", False, True, "Run the nearest test when a file is saved."),
      ("testlight.timeoutSeconds", "number", 30, 45, "Stop a test run after this many seconds."),
      ("testlight.gutterMarks", "boolean", True, True, "Show pass and fail marks beside each test."))),
    ("lattice-tools.prosewright", "Prosewright", "Lattice Tools", "Plain-language checks for docs and comments.",
     (("prosewright.maxSentenceWords", "number", 32, 26, "Flag sentences longer than this."),
      ("prosewright.passiveVoice", "boolean", False, True, "Mark passive constructions."),
      ("prosewright.glossary", "string", "docs/glossary.md", "docs/glossary.md", "Words the project defines."))),
    ("brinholt.secretsweep", "Secretsweep", "Brinholt", "Finds values shaped like keys before they are saved.",
     (("secretsweep.blockSave", "boolean", False, True, "Refuse to save a file holding a key-shaped value."),
      ("secretsweep.scanOnOpen", "boolean", True, True, "Scan each file when it is opened."))),
    ("orenstead.logtrail", "Logtrail", "Orenstead", "Follows structured logs and links each line to its code.",
     (("logtrail.follow", "boolean", False, True, "Keep the newest log line in view."),
      ("logtrail.levels", "string", "info", "warning", "The lowest level shown."))),
    ("calmark.serialscope", "Serialscope", "Calmark", "Reads a device's serial console beside the code.",
     (("serialscope.baud", "number", 115200, 921600, "Line speed of the device console."),
      ("serialscope.timestamps", "boolean", False, True, "Prefix each line with the time it arrived."))),
    ("pellcrest.contrastkit", "Contrastkit", "Pellcrest", "Checks colour contrast of interface styles as you type.",
     (("contrastkit.level", "string", "AA", "AAA", "The contrast level to check against."),
      ("contrastkit.inline", "boolean", False, True, "Show the ratio beside each colour."))),
    ("rookmere.specmark", "Specmark", "Rookmere", "Links requirement ids in specs to the code that meets them.",
     (("specmark.idPattern", "string", "REQ-\\d+", "(FR|NFR)-\\d+", "How a requirement id looks."),
      ("specmark.hover", "boolean", True, True, "Show the requirement when hovering its id."))),
    ("velgate.importmap", "Import Cartographer", "Velgate", "Draws a module's imports as a small map.",
     (("importmap.depth", "number", 1, 2, "How many levels of imports to draw."),)),
)
EXTENSION_FOR = {"coding": "quietforge.testlight", "general": "lattice-tools.prosewright", "qa": "quietforge.testlight",
                 "security": "brinholt.secretsweep", "sre": "orenstead.logtrail", "hardware": "calmark.serialscope",
                 "design": "pellcrest.contrastkit", "product": "rookmere.specmark"}
THEMES = ("Harbor Night", "Paper Day", "Ember Dusk")


@dataclass
class Plot:
    """The episode's thread: who sits at the desk, what they work on, and the files and texts involved."""

    design: Design
    company: Company
    persona: Person
    quarter: dict[str, Any]
    rng: random.Random
    listing: list[str]
    focus: Module
    component: Component | None
    test_path: str
    doc_path: str
    issue_key: str
    issue_title: str
    function: str
    helper: str
    notes: dict[str, Any] = field(default_factory=dict)

    @property
    def role(self) -> str:
        return self.persona.id if self.persona.kind == "staff" else self.persona.kind

    @property
    def stem(self) -> str:
        return PurePosixPath(self.focus.path).stem or "module"

    @property
    def import_name(self) -> str:
        return self.focus.id or self.stem


def _weighted(rng: random.Random, modules: list[Module], design: Design) -> Module:
    degree: dict[str, int] = {}
    for source, target, _ in design.dependencies:
        degree[source] = degree.get(source, 0) + 1
        degree[target] = degree.get(target, 0) + 1
    weights = [max(1.0, module.lines) ** 0.5 * (1 + degree.get(module.id, 0)) for module in modules]
    return rng.choices(modules, weights=weights, k=1)[0]


def choose_focus(design: Design, role: str, rng: random.Random) -> Module:
    """The module the episode works on: one the role cares about (by words in its id), else one weighted by size and
    dependency degree; a stand-in module when the design lists none."""
    modules = [module for module in design.modules if module.path and "test" not in PurePosixPath(module.path).name]
    if not modules:
        component = max(design.components, key=lambda c: c.lines, default=None)
        name = component.name if component else design.name.lower()
        return Module(id=name, path=f"{name}.py", component=name, lines=component.lines if component else 0,
                      imports=(), classes=(), functions=("run",), doc=component.summary if component else "")
    pattern = ROLE_WORDS.get(role)
    liked = [module for module in modules if pattern and pattern.search(module.id.lower())]
    return _weighted(rng, liked or modules, design)


def _test_path(listing: list[str], stem: str) -> str:
    exact = [path for path in listing if PurePosixPath(path).name == f"test_{stem}.py"]
    if exact:
        return exact[0]
    near = [path for path in listing if PurePosixPath(path).name.startswith("test_") and stem in path]
    return near[0] if near else f"tests/test_{stem}.py"


def _doc_path(listing: list[str], stem: str, component: str) -> str:
    docs = [path for path in listing if path.endswith(".md")]
    for word in (stem, component):
        found = [path for path in docs if word and word.lower() in path.lower()]
        if found:
            return found[0]
    for name in ("README.md", "docs/README.md"):
        if name in listing:
            return name
    return docs[0] if docs else "README.md"


def make_plot(design: Design, company: Company, persona: Person, quarter: dict[str, Any], rng: random.Random,
              listing: list[str]) -> Plot:
    role = persona.id if persona.kind == "staff" else persona.kind
    focus = choose_focus(design, role, rng)
    component = next((item for item in design.components if item.id == focus.component), None)
    stem = PurePosixPath(focus.path).stem or "module"
    public = [name for name in focus.functions if not name.startswith("_")] or list(focus.functions) or ["run"]
    function = rng.choice(public[:6])
    verb = {"coding": "explain", "general": "describe", "qa": "check", "security": "redacted",
            "sre": "health", "hardware": "device", "design": "label", "product": "summary"}.get(role, "explain")
    helper = f"{verb}_{function.strip('_')}"[:48]
    key = company.tracker.upper()[:3]
    titles = {
        "coding": f"{stem}: say in one plain line what {function} decided",
        "general": f"Write the design note for {component.name if component else stem}",
        "qa": f"Cover {function} in {stem} with a test before the {quarter['tracks']['software']['phase']} review",
        "security": f"{stem}: prove nothing secret reaches the log from {function}",
        "sre": f"{stem}: a health line for the on-call view",
        "hardware": f"{stem}: report device errors from the {company.hardware}",
        "design": f"{stem}: one label style across the interface",
        "product": f"Scope {stem} for {quarter['label']}: what ships, what waits",
    }
    return Plot(design=design, company=company, persona=persona, quarter=quarter, rng=rng, listing=listing,
                focus=focus, component=component, test_path=_test_path(listing, stem),
                doc_path=_doc_path(listing, stem, component.name if component else ""),
                issue_key=f"{key}-{rng.randint(120, 980)}", issue_title=titles.get(role, titles["coding"]),
                function=function, helper=helper)


# ------------------------------------------------------------------------------------------------ the change


def change_lines(plot: Plot, draft: bool) -> list[str]:
    """The function typed into the focus module. The draft has a trailing full stop the test does not expect: the
    first test run fails on it and the fix removes it."""
    language = PurePosixPath(plot.focus.path).suffix
    stop = "." if draft else ""
    name, function = plot.helper, plot.function
    if language == ".py":
        return ["", "", f"def {name}(result: object) -> str:",
                f'    """One plain line about what {function} decided, for the log and the screen."""',
                "    if result is None:", f'        return "{function}: nothing to report{stop}"',
                f'    return f"{function}: {{result}}"']
    if language in (".js", ".ts"):
        return ["", f"export function {name}(result) {{", f"  // One plain line about what {function} decided.",
                f'  if (result == null) return "{function}: nothing to report{stop}";',
                f"  return `{function}: ${{result}}`;", "}"]
    return ["", f"{name}: {function} has nothing to report{stop}"]


def added_test_lines(plot: Plot) -> list[str]:
    name, function = plot.helper, plot.function
    if PurePosixPath(plot.focus.path).suffix != ".py":
        return ["", f"// {name} says nothing to report when there is no result",
                f'expect({name}(null)).toBe("{function}: nothing to report");']
    return ["", "", f"def test_{name}_says_it_plainly() -> None:", f"    from {plot.import_name} import {name}", "",
            f'    assert {name}(None) == "{function}: nothing to report"',
            f'    assert {name}("refused") == "{function}: refused"']


def note_lines(plot: Plot) -> list[str]:
    """The design note the general agent writes (Markdown), from the design's own facts."""
    design, component = plot.design, plot.component
    name = component.name if component else plot.stem
    owners = {plot.focus.id, plot.focus.component}
    neighbours = sorted({target for source, target, _ in design.dependencies if source in owners} - owners)[:4]
    neighbours = neighbours or sorted(plot.focus.imports)[:4]
    lines = [f"# {name}: design note", "", f"Version {design.version.short} of {design.name}. "
             f"{component.summary if component and component.summary else plot.focus.doc}", "", "## What it depends on",
             ""]
    lines += [f"- {item}" for item in neighbours] or ["- nothing inside the project"]
    lines += ["", "## Lifecycle", "", f"{plot.quarter['label']}: software {plot.quarter['tracks']['software']['phase']}, "
              f"hardware {plot.quarter['tracks']['hardware']['phase']}, operations "
              f"{plot.quarter['tracks']['operations']['phase']} (a projection)."]
    return lines


def commit_message(plot: Plot) -> str:
    match = CONVENTIONAL.match(plot.design.version.subject)
    kind = {"coding": "feat", "general": "docs", "qa": "test", "security": "test", "sre": "fix",
            "hardware": "feat", "design": "style", "product": "docs"}.get(plot.role, "feat")
    summary = {"feat": f"{plot.helper} says in one line what {plot.function} decided",
               "docs": f"design note for {plot.component.name if plot.component else plot.stem}",
               "test": f"cover {plot.helper} and the nothing-to-report case",
               "fix": f"a plain health line from {plot.function}", "style": f"one label style in {plot.stem}"}[kind]
    if match or not plot.design.version.subject:
        return f"{kind}({plot.stem}): {summary}"
    return summary[0].upper() + summary[1:]


# ------------------------------------------------------------------------------------------------ the terminal


def runner_command(plot: Plot) -> str:
    if PurePosixPath(plot.focus.path).suffix == ".py":
        return f"python -m pytest -q {plot.test_path}"
    return f"./scripts/test {plot.test_path}"


def suite_command(plot: Plot) -> str:
    if PurePosixPath(plot.focus.path).suffix == ".py":
        return "python -m pytest -q -x tests/"
    return "./scripts/test --all"


def runner_output(plot: Plot, failing: bool, count: int, seconds: float) -> list[str]:
    """Test-runner output: progress dots, and for the failing run the assertion that failed."""
    name = f"test_{plot.helper}_says_it_plainly"
    dots = "." * (count - 1) + ("F" if failing else ".")
    rows = [dots[index:index + 60] for index in range(0, len(dots), 60)]
    lines = [f"{row:<64}[{min(100, round(100 * (number + 1) * 60 / max(1, len(dots)))):>3}%]"
             for number, row in enumerate(rows)]
    if not failing:
        return [*lines, f"{count} passed in {seconds:.2f}s"]
    function = plot.function
    return [*lines, "", "=" * 30 + " FAILURES " + "=" * 30, f"_____ {name} _____", "",
            f"    def {name}() -> None:", f"        from {plot.import_name} import {plot.helper}", "",
            f'>       assert {plot.helper}(None) == "{function}: nothing to report"',
            f"E       AssertionError: assert '{function}: nothing to report.' == '{function}: nothing to report'",
            f"E         - {function}: nothing to report", f"E         + {function}: nothing to report.", "",
            f"{plot.test_path}:{plot.notes.get('test_line', 40)}: AssertionError",
            f"FAILED {plot.test_path}::{name} - AssertionError", f"1 failed, {count - 1} passed in {seconds:.2f}s"]


def suite_output(plot: Plot, rng: random.Random) -> list[str]:
    """A wider run before the commit: the files nearest the change, all passing."""
    files = [path for path in plot.listing if PurePosixPath(path).name.startswith("test_")][:400]
    chosen = sorted(rng.sample(files, min(5, len(files)))) if files else [plot.test_path]
    if plot.test_path not in chosen:
        chosen = [plot.test_path, *chosen[:4]]
    lines = []
    total = 0
    for path in chosen:
        count = rng.randint(4, 38)
        total += count
        lines.append(f"{path} {'.' * min(count, 40)}")
    return [*lines, f"{total} passed in {rng.uniform(3, 19):.2f}s"]


# ------------------------------------------------------------------------------------------------ the browser


def _block(kind: str, text: str) -> dict[str, str]:
    return {"k": kind, "s": text[:240]}


def pages(plot: Plot) -> list[dict[str, Any]]:
    """Browser tabs: the issue, the system design of this version, the module's reference page, the build dashboard,
    and the handbook search. Each page is a list of text blocks (h1, h2, p, li, kv, code), shown as text only."""
    design, company, quarter = plot.design, plot.company, plot.quarter
    pm = company.person("product")
    issue = [_block("h1", f"{plot.issue_key} {plot.issue_title}"),
             _block("kv", f"Status: in progress · Assignee: {plot.persona.name} · Reporter: {pm.name}"),
             _block("kv", f"Quarter: {quarter['label']} · Track: software {quarter['tracks']['software']['phase']}"),
             _block("p", f"{plot.focus.doc or plot.focus.id} The people reading the screen need one plain line "
                         f"from {plot.function}, not a stack of fields."),
             _block("h2", "Done when"), _block("li", f"{plot.helper} returns one line for every result"),
             _block("li", "a test covers the nothing-to-report case"),
             _block("li", "the change is committed with a message in the project's style")]
    top = sorted(design.components, key=lambda c: (-c.lines, c.id))[:9]
    doc = [_block("h1", f"System design: {design.name} at {design.version.short}"),
           _block("p", f"{len(design.components)} components, {len(design.dependencies)} dependencies, "
                       f"{design.stats.get('modules', len(design.modules))} modules, "
                       f"{design.stats.get('tests', 0)} tests. {design.version.subject}"),
           _block("h2", "Largest components")]
    doc += [_block("li", f"{component.name} ({component.lines} lines): {component.summary or component.kind}")
            for component in top]
    if design.sequences:
        sequence = design.sequences[0]
        doc.append(_block("h2", f"Sequence: {sequence.title}"))
        doc += [_block("li", f"{number}. {step.source} → {step.target}: {step.call}")
                for number, step in enumerate(sequence.steps[:7], 1)]
    reference = [_block("h1", plot.focus.id or plot.stem), _block("p", plot.focus.doc or "No module docstring."),
                 _block("kv", f"{plot.focus.lines} lines · imports {len(plot.focus.imports)} modules"),
                 _block("h2", "Functions")]
    reference += [_block("code", f"{name}(…)") for name in plot.focus.functions[:8]]
    if plot.focus.classes:
        reference.append(_block("h2", "Classes"))
        reference += [_block("code", f"class {name}") for name in plot.focus.classes[:6]]
    rng = plot.rng
    builds = [_block("h1", "Build health"),
              _block("kv", f"Main: green · {rng.randint(96, 100)}% of the last 50 runs passed"),
              _block("kv", f"Median test run: {rng.randint(180, 520)} s · Queue: {rng.randint(0, 3)}"),
              _block("kv", f"Lines: {design.size():,} · Modules: {design.stats.get('modules', len(design.modules))}"),
              _block("h2", "Last runs")]
    builds += [_block("li", f"#{4200 + number * rng.randint(2, 7)} {'passed' if number != 2 else 'passed after retry'}"
                            f" · {rng.randint(3, 9)} min") for number in range(5)]
    search = [_block("h1", f"Handbook: {plot.component.name if plot.component else plot.stem}"),
              _block("p", "Results from the company handbook and the design archive.")]
    search += [_block("li", text) for text in (
        f"How we write log lines: one plain sentence, no secrets ({company.name} style guide)",
        f"Review checklist for {quarter['tracks']['software']['phase']} builds",
        f"The {company.hardware}: interfaces the software depends on",
        "On-call: what the dashboard shows and who is paged")]
    domain = company.domain
    return [
        {"id": "issue", "title": f"{plot.issue_key} · {company.tracker}", "address": f"{company.tracker.lower()}.{domain}/"
         f"{plot.issue_key}", "kind": "issue", "blocks": issue},
        {"id": "design", "title": f"Design · {design.version.short}", "address": f"studio.{domain}/{design.slug}/"
         f"{design.version.short}", "kind": "doc", "blocks": doc},
        {"id": "reference", "title": f"{plot.stem} reference", "address": f"docs.{domain}/{plot.focus.path}",
         "kind": "docs", "blocks": reference},
        {"id": "builds", "title": "Build health", "address": f"builds.{domain}/main", "kind": "dashboard",
         "blocks": builds},
        {"id": "handbook", "title": "Handbook search", "address": f"handbook.{domain}/search", "kind": "search",
         "blocks": search},
    ]


# ------------------------------------------------------------------------------------------------ chat


def chat_lines(plot: Plot, number: int) -> list[tuple[str, str]]:
    """Messages for the ``number``-th chat scene (0-based): (person id, text). The persona's replies use its id."""
    company, quarter, me = plot.company, plot.quarter, plot.persona.id
    soft, hard, ops = (quarter["tracks"][track]["phase"] for track in ("software", "hardware", "operations"))
    stem, function = plot.stem, plot.function
    others = [person.id for person in company.roster if person.id != me and person.kind == "staff"]
    pm = "product" if me != "product" else "design"
    qa = "qa" if me != "qa" else "sre"
    design = "design" if me != "design" else "product"
    rounds = [
        [(pm, f"Morning. {quarter['label']} plan: software is in {soft}, hardware in {hard}. "
              f"{plot.issue_key} is the one I need today."),
         (me, f"On it. I'll start from {plot.focus.path} and keep the change small."),
         ("hardware" if me != "hardware" else "security",
          f"The {company.hardware} team is in {hard}; if {stem} changes its output, tell us before 16:00."),
         (me, "Will do. Nothing in the device interface moves."),
         (design, f"When {function} reports back, can the words match the panel copy? Short and plain."),
         (me, "Yes: one line, the same words on the screen and in the log."),
         (pm, "Perfect. Ping me when it's on the branch.")],
        [(qa, f"I see a test for {plot.helper} on the branch. Does it cover the nothing-to-report case?"),
         (me, "Yes, and the refused case. The first run caught a stray full stop."),
         ("sre" if me != "sre" else "qa", f"Ops is in {ops}. A plain line from {function} helps the on-call view."),
         (me, f"That's the idea. I'll add it to the {company.tracker} issue too."),
         (qa, "Great, I'll run the wider suite after your commit."),
         (me, "Thanks, I'll tell you when it lands.")],
        [("security" if me != "security" else "product", f"Before you commit: nothing from {stem} writes a secret, "
          "right?"),
         (me, "Right. It only formats the result it is given."),
         (others[number % len(others)] if others else pm, "Nice work today. See you at the review."),
         (me, "Thanks. Committing now; the note is in the issue."),
         (pm, f"Logged for {quarter['label']}. Have a good evening.")],
    ]
    return rounds[number % len(rounds)]


# ------------------------------------------------------------------------------------------------ tools


def extension_list(plot: Plot) -> list[dict[str, Any]]:
    chosen = EXTENSION_FOR.get(plot.role, EXTENSION_FOR["coding"])
    rows = []
    for ext_id, name, publisher, purpose, _ in EXTENSIONS:
        rows.append({"id": ext_id, "name": name, "publisher": publisher, "desc": purpose,
                     "version": f"{1 + len(name) % 3}.{len(publisher) % 9}.{len(purpose) % 7}",
                     "enabled": ext_id == chosen or len(name) % 3 != 0})
    return rows


def extension_detail(plot: Plot) -> dict[str, Any]:
    """The chosen extension's properties and its settings (each with type, default, current value, description)."""
    chosen = EXTENSION_FOR.get(plot.role, EXTENSION_FOR["coding"])
    ext_id, name, publisher, purpose, settings = next(item for item in EXTENSIONS if item[0] == chosen)
    language = {".py": "python", ".js": "javascript", ".ts": "typescript"}.get(PurePosixPath(plot.focus.path).suffix,
                                                                             "plaintext")
    return {"id": ext_id, "name": name, "publisher": publisher, "description": purpose,
            "version": next(row["version"] for row in extension_list(plot) if row["id"] == ext_id),
            "categories": ["Testing" if "test" in ext_id else "Linters", "Other"],
            "activation": [f"onLanguage:{language}", "workspaceContains:tests"],
            "commands": 3 + len(name) % 5, "keybindings": 1 + len(publisher) % 3, "languages": [language],
            "views": ["Explorer"] if len(name) % 2 else [],
            "settings": [{"key": key, "type": kind, "default": default, "value": default, "new": new, "desc": text}
                         for key, kind, default, new, text in settings]}


def editor_settings(plot: Plot) -> list[dict[str, Any]]:
    theme = THEMES[plot.rng.randrange(len(THEMES))]
    return [
        {"key": "font.size", "label": "Font size", "type": "number", "value": 14, "new": 15,
         "desc": "Size of the code font, in points."},
        {"key": "indent.width", "label": "Indent width", "type": "number", "value": 4, "new": 4,
         "desc": "Spaces per indent level."},
        {"key": "format.onSave", "label": "Format on save", "type": "boolean", "value": False, "new": True,
         "desc": "Tidy the file each time it is saved."},
        {"key": "overview.map", "label": "Overview map", "type": "boolean", "value": True, "new": False,
         "desc": "A small map of the whole file at the right edge."},
        {"key": "wrap.lines", "label": "Wrap long lines", "type": "boolean", "value": False, "new": False,
         "desc": "Wrap lines at the window edge."},
        {"key": "ruler.column", "label": "Ruler at column", "type": "number", "value": 100, "new": 110,
         "desc": "Draw a faint line at this column."},
        {"key": "theme", "label": "Colour theme", "type": "choice", "value": "Harbor Night", "new": theme,
         "desc": "Colours of the editor.", "options": list(THEMES)},
    ]


def system_panes() -> list[dict[str, Any]]:
    return [
        {"id": "display", "title": "Display", "controls": [
            {"key": "brightness", "label": "Brightness", "kind": "slider", "value": 82},
            {"key": "scale", "label": "Scale", "kind": "choice", "value": "100%", "options": ["100%", "125%", "150%"]},
            {"key": "true_tone", "label": "Adapt colour to the room", "kind": "toggle", "value": True}]},
        {"id": "night_light", "title": "Night light", "controls": [
            {"key": "night_light", "label": "Night light", "kind": "toggle", "value": False},
            {"key": "warmth", "label": "Warmth", "kind": "slider", "value": 35},
            {"key": "schedule", "label": "Schedule", "kind": "choice", "value": "Sunset to sunrise",
             "options": ["Manual", "Sunset to sunrise"]}]},
        {"id": "notifications", "title": "Notifications", "controls": [
            {"key": "focus", "label": "Do not disturb", "kind": "toggle", "value": False},
            {"key": "banners", "label": "Show banners", "kind": "toggle", "value": True},
            {"key": "summary", "label": "Evening summary", "kind": "toggle", "value": True}]},
        {"id": "appearance", "title": "Appearance", "controls": [
            {"key": "accent", "label": "Accent colour", "kind": "choice", "value": "Harbor",
             "options": ["Harbor", "Moss", "Amber"]},
            {"key": "dark", "label": "Dark style", "kind": "toggle", "value": True}]},
    ]
