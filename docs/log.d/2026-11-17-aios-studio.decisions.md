## 2026-11-17 — aios-studio: the System Design Studio (`voice_os.studio`)

Batch `aios/studio` (worktree `.claude/worktrees/aios-studio`, base 0733483), workstream STUDIO of
docs/aios/GENERAL_OS_DESIGN.md §4. Not merged, not pushed.

### D1. A sub-package with one concern per module

**Decision:** `src/voice_os/studio/` holds `scan` (working-tree files, caps, no symlinks), `pyfacts` (per-file facts
from `ast` and regular expressions), `resolve` (module names, import resolution, name bindings), `grouping`
(components), `graph` (Tarjan SCC, longest-path layering, transitive reduction, greedy modularity with an acyclic
quotient), `analyze` (one DesignSnapshot), `sequences` (static call sequences), `gitcmd` (read-only git), `history`
(versions from git), `layout` (Sugiyama geometry), `diagrams` (SVG and Mermaid), `store` (files and the diff),
`report` (self-contained HTML), `web` (console app), `cli` (`voice-os studio`).
**Alternatives:** the seven modules the brief named, with grouping, graph and layout folded into analyze and
diagrams. **Reason:** the folded modules were 600+ lines with three concerns each; the brief's names all exist and
keep their roles. **Evidence:** `mypy --strict` and `ruff` clean on the package (testlog).

### D2. Components of a flat package: foundation, name families, then convex modularity communities

**Decision:** a container (a package cut at depth two, or a folder) with more than 20 modules is split: (a) leaf hubs
(imported by at least max(6, n/10) modules of the container, importing none of them) form `foundation` (a first
version also took hubs that import only foundation modules; the flat-package test showed it pulls a cluster's own
centre out of its cluster, leaving the cluster isolated); (b) name-prefix families (a module's stem, ≥ 3 letters without a plural ending, begins another's name)
seed (c) greedy modularity agglomeration (Clauset–Newman–Moore 2004), groups of at most max(8, n/8) modules, where a
merge is refused when it would close a cycle in the quotient over the eager (module-level) imports; (d) singletons join
their best-connected group, isolated modules a `standalone` group, at most 22 groups. The rule is in
`voice_os/studio/grouping.py`'s docstring.
**Alternatives:** label propagation (the brief's example); modularity without the order constraint. **Reason:**
measured on this repository, unconstrained grouping put every voice_os group into one strongly connected component (all
in layer 0: the layering said nothing); with convex groups the eager-import quotient stays a DAG, and the architecture
shows 10 layers (`panel → ptt → registry → codehelp → fileagent → dictation → pagecontrol → controls → contracts →
foundation`). Greedy modularity is deterministic (ties on names); label propagation is order-sensitive.
**Evidence:** voice_os's 134 modules → 15 groups (sizes 2–19) at 4cb28e9; `test_communities_with_an_order_keep_the_
quotient_acyclic`, `test_flat_package_is_split_into_named_groups`.

### D3. Layers from eager imports only; lazy imports drawn dashed

**Decision:** component layers are longest-path layers after Tarjan condensation over dependencies that include at
least one module-level import; a dependency made only of imports inside functions is drawn dashed and does not
constrain layers. **Reason:** 307 of this repository's 783 project imports are lazy, made precisely to break import
cycles; counting them collapses the graph into one SCC of 57 modules. Both are reported: `cycles` (all imports, 4
cycles, the largest 57 modules) and the added `import_cycles` (module-level only: none at 4cb28e9).

### D4. The architecture drawing is a transitive reduction by default

**Decision:** `architecture_svg(reduce=True)` leaves out a dependency that a path through other components already
implies (Aho, Garey, Ullman 1972) and counts them in a note under the drawing; the UI's "every dependency" box and
`svg?…&reduce=0` draw them all. **Reason:** the voice_os architecture has 109 dependencies; drawn in full it is
unreadable (arrows from every layer to `foundation`); reduced, 54 implied ones are hidden and the layering reads at a
glance. The data (`dependencies`) always has all of them.

### D5. History reads the object store only; the working tree is a version only when it differs from HEAD

**Decision:** `git rev-list --first-parent --reverse HEAD -- .`, sampled evenly to N (first and HEAD kept);
`ls-tree -r -l -z <commit>:<prefix>` and one `cat-file --batch` per version; facts cached by (blob id, path).
`git status` is not used (it can run clean filters from a repository's configuration); instead the working tree's
files are read and hashed as git blobs and compared with HEAD's: `WORKTREE` is added only when they differ. Every
git call: `-c core.fsmonitor=false -c protocol.allow=never`, `GIT_OPTIONAL_LOCKS=0`, `GIT_NO_LAZY_FETCH=1`,
`GIT_TERMINAL_PROMPT=0`, no pager. **Evidence:** `test_history_of_a_repository` (working-tree bytes and mtimes
unchanged), `test_uncommitted_changes_add_a_worktree_version` (`.git/index` unchanged); 8 versions of this repository
in 6.2 s (testlog).

### D6. Snapshot contract kept; fields added, none renamed or removed

**Decision:** every key of the §4 DesignSnapshot is emitted as specified. Added: components `members`, `modules`,
`classes`, `rule` (package|folder|prefix|community|foundation|standalone), `entry`; dependencies `eager`; modules
`language`, `lazy`, `tests`, `error`; classes `line`, `fields`, `doc`, `inherits`, `uses`; entrypoints `name`,
`module`, `function`; sequences `participants`, steps `caller`, `callee`, `depth`, `from_component`, `to_component`;
externals `dev`, `imported`; top level `import_cycles`, `analysis`. A group component's id is
`<container>/<name>` (`voice_os/runtime`-style; a sub-package keeps its dotted id `voice_os.studio`); its `kind` stays
in the contract's list (`package`). A class with no base has `bases: []` (the contract's example `["object"]` is
what Python implies, not what the code says). Index entries add `files`, `lines`, `modules`, `components`, `classes`.

### D7. The console app and its refusals

**Decision:** `web.Studio(state, home)` gives the seven routes; `analyze` takes only an existing directory strictly
inside the home folder after resolving symlinks (a link that leads out is 403), at most 20 versions, one analysis at a
time (409). The page sends `X-Console-Token` (read from `?t=` or the console's sessionStorage key
`voice-os-console-token`), builds every list with `textContent`, parses each SVG with `DOMParser` and imports it as
nodes; SVGs carry presentation attributes and classes only (no `style` element or attribute, no script), so they
render under `default-src 'self'`. "Watch this version" links to `/apps/theater/?project=<slug>&version=<commit>&t=`.
The stylesheet uses the console's `--vc-*` tokens with fallbacks, so the page also renders without console.css.

### D8. No capability in this batch

**Decision:** the stretch pack capability ("show the design of <project>") is not added. **Reason:** it needs the
console's in-process server API (CONSOLE's branch) to open the studio page; opening the report file instead would be
a different capability than the one asked for. Effects it would declare: `spawn` (opening the page), and `file_write`
only if it also analysed (it should not: tier 1 opens, analysis stays in the console or the CLI). No capability, no
catalogue change, no effect kinds to declare for EFFECTS.
