# Decisions — aios-general-os integration (2026-11-18)

Integrator's decisions while merging the seven workstreams of the 2026-11-17 program into `feat/aios-general-os`
(design: `docs/aios/GENERAL_OS_DESIGN.md`; Ahmad's RC1 plan "AIOS General OS — Next Steps", 2026-11-17). Each is
"decided overnight, for Ahmad to confirm" unless it restates his words.

1. **One branch, merge commits per workstream.** Ahmad: "don't keep push it on subcommits"; the RC1 plan: "Merge
   completed workstreams individually into `feat/aios-general-os`". Order taken: DOCS (d0c1ace), STUDIO (d54bebb),
   THEATER (11a157f), CONSOLE (1f1faee), NAV (5bf643f), SAFETY (2ec8477), EFFECTS (fb898c3). The planned order put
   SAFETY and EFFECTS first; they finished last (a usage-limit cut), and SAFETY still landed before EFFECTS, as C1 §6
   requires. Alternatives: wait for SAFETY before merging anything (idle hours, no gain: the others touch no rule).
2. **Apps read the console's state folder (`routes_for`).** Found at integration in headless Chrome: `voice-os console
   --state DIR` served Studio and Theater over the project's own state, so a console on a copy found no snapshots or
   memories. An app may define `routes_for(state)`; the console builds its routes over its own folder (5ec053a).
   Alternative: a module-level setter (global state, harder to test).
3. **Effects of the 14 new capabilities** (fb898c3), following EFFECTS' rules and its overnight decision 2 (the
   desktop's own read helpers are not `spawn`): reads `{}`; `open_console`, `open_extension_page` `{spawn}`;
   `open_editor_settings` `{keys}`; set/undo editor setting `{file_write}`; set/undo desktop setting
   `{spawn, file_write}` (C1 has no "desktop setting" kind: NAV's open issue 1, for Ahmad). Each set names its undo as
   `rollback`, each undo its set; all `reversible="yes"`.
4. **23 new phrases act without her name** (406 → 429, `tests/fixtures/direct-phrases.txt`): all tier 0 and 1 reads and
   opens of the new packs, the rule of PR #58 (no wake word below tier 3). None removed by SAFETY.
5. **I-3's raised tiers pinned:** `click_control` "close" 1 → 2, `page_control` "close_tab" 2 (new golden rows).
6. **README's "Start here" line follows the opening sentence** (85eeebe): `tests/test_m6.py` pins that reading the
   README aloud quotes "Speech is the input." DOCS' report said no test reads the README; one does.
7. **Isolation by construction** (c16b93f, `tests/test_aios_isolation.py`): the Studio and the Theater import only their
   own package and named readers; the console only its readers; only three modules may start a process (two git
   readers, the browser opener); every git command is a literal read-only subcommand; the console answers GET only.
   Ahmad's RC1 plan points 7 and 20.
8. **Record files keep their workstream names** (`aios-<ws>`); the gate's batch-name advisory is accepted, so each
   workstream's records stay its own when the integrator collects them.
9. **ADR-0003 (flat package) and the refactor.** DOCS found that ADR-0003 forbids folder moves; Ahmad's RC1 plan
   Phase 6 asks for the package refactor "on a separate branch". Read as: his newer instruction supersedes ADR-0003
   for that branch only; the feature branch keeps the flat layout (its new code is in sub-packages, as the design
   says). A new ADR goes with the refactor branch.
