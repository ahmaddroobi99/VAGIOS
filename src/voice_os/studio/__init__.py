"""System Design Studio: a project's design read from its code, one design per version, and the diffs between them.

Deterministic analysis on this machine, no model (docs/aios/GENERAL_OS_DESIGN.md §4). The modules, one concern each:

- scan: the files of a working tree, with caps, without following symlinks; gitcmd: read-only git;
- pyfacts: what one Python or JavaScript file declares (imports, classes, functions, calls), from its text alone;
- resolve: module names, import resolution and name bindings;
- grouping: components from modules (packages, name-prefix families, dependency communities);
- graph: Tarjan's strongly connected components, longest-path layering, greedy modularity communities;
- analyze: one DesignSnapshot (``aios.design/1``) from the files of one version;
- sequences: static call sequences from the entry points;
- history: versions from git, read from the object store, never from a checkout;
- layout and diagrams: Sugiyama-style layered drawings and sequence diagrams, as SVG and Mermaid text;
- store: snapshots and the index under ``<state>/studio/<slug>/``, and the diff of two versions;
- report: a self-contained HTML report; web: the console app; cli: ``voice-os studio``.

Text read from an analysed project is data: it is escaped wherever it is drawn and never chooses anything.
"""
