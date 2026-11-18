# Batch aios-nav (aios/nav)

- Milestone: the 2026-11-17 general-OS program, workstream NAV (docs/aios/GENERAL_OS_DESIGN.md §6): editor
  extensions by their properties, and the desktop's settings. Base `0733483`; not merged, not pushed.
- Delivered: packs `voice_os.editorext` (9 capabilities: 5 reads, 2 openers at tier 1, set and undo at tier 2) and
  `voice_os.ossettings` (4: 2 reads, set and undo at tier 2), leaf modules `voice_os/nav/` (manifests, spoken,
  jsonsettings, journal, desktopconf), `targets._file` binds settings.json, tests `tests/test_editorext.py` and
  `tests/test_ossettings.py`, the catalogue (159 capabilities), the coverage table of the brief's navigation list
  (`docs/log.d/2026-11-17-aios-nav.decisions.md` §8).
- Checklist: packs registered [x]; mypy --strict and ruff [x]; tests on fakes and temporary folders only [x]; catalogue
  regenerated [x]; effect kinds stated (decisions §6) [x]; gate --targeted exit 0 [x]; whole suite at `79e1339`:
  2831 passed, 1 failed (a C0 ratchet: the two openers read dry_run themselves), fixed in the next commit with the
  affected files rerun green (47 passed) [x]; live checks [ ] (MANUAL-PENDING below).
- Blockers: none. Open for Ahmad / integration: EFFECTS declares the effects of decisions §6 (C1 has no "desktop
  setting" kind); VS Code profiles other than the default are not read; VS Code's own settings are not settable
  (no manifest to check their type against).
- Resource use: the inventory of this laptop's 38 extensions and 96 built-in ones takes 0.08 s (first read) and
  their 1,748 setting keys are matched in under 0.6 s; each desktop reading runs one helper for 0.01–0.04 s
  (read-only probes, 2026-11-17).

## MANUAL-PENDING live checks (Ahmad, with Voice OS running)

1. In a VS Code window, say "show the page of extension pylance". Expected: VS Code shows Pylance's page, its window
   title starts "Extension: Pylance", the reply is "VS Code shows the page of Pylance."
2. In a VS Code window, say "show the editor settings". Expected: the settings editor opens (title "Settings"); reply
   "VS Code shows its settings editor. …"
3. Say "set editor setting indexing to off". Expected: the preview names `python.analysis.indexing`, its old value
   (not set, default true) and false; say "approve"; settings.json gains that one key; then "undo the editor setting",
   "approve": the file is back byte for byte.
4. Say "turn on do not disturb", hear the preview (off → on), say "approve"; a test notification (`notify-send hi`)
   is held; then "undo the system setting", "approve": notifications show again.
5. Say "set the cursor size to thirty two", approve, check the pointer is bigger in a new window, then undo.
6. Say "what is my keyboard layout", "what is my screen brightness", "is night light on", "what is my default
   browser": the four readings of this laptop (us; 100 percent; no night light; Firefox).
