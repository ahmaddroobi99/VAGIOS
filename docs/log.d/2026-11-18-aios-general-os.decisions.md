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

## Review round (Phase 4), 2026-11-18

Four independent reviewers read `fb898c3` (authorisation and effects; the local web surface; editor and desktop
settings; architecture and maintainability), then re-checked their own findings at `0139db7`. Reports:
`state/backups/program/aios-2026-11-17/review-{auth,web,nav,arch}.md` (each with its "Re-check of 0139db7").

10. **Fixed (high):** agent and security editor settings by voice (7df8322, then AI/Chat-category extensions,
    MCP/agent/skill words and the full description in 544760c); an analysed or played repository ran a program its
    git config named (484db2d: both readers through `readgit.prepare`, which gains `protocol.allow=never`,
    `core.sshCommand=false`, an empty credential helper and `GIT_NO_LAZY_FETCH=1`); the Theater got 401 from the
    console's navigation (6907ca3); paused writing let unnamed words act, pre-existing (e3b6e64).
11. **Fixed (medium/low):** manifest number overflow, presentation mode never set by voice, "may have changed"
    outcomes (7df8322, 544760c); console connection cap and private launch file (cea2fba); memory index under a file
    lock, no rebuild loop (cea2fba, 8d67845); sub-folder projects (484db2d, 8d67845); git dir, common dir and
    alternates inside home, closed stdin (484db2d, 544760c); end-to-end Studio → Theater tests (0139db7, 8d67845);
    "continue writing" resumes (544760c).
12. **Left open for Ahmad (each acceptable to its reviewer):**
    - auth 4: some declarations differ from authz's own definitions (searches "yes" vs "partial"; window raises
      without `pointer`; `submit_form` reads back through the clipboard; the two desktop-setting reads start a helper
      without `spawn`, by integration decision 3). Nothing that decides reads those kinds; suggested: an AST test of
      each run function's calls against its declared kinds.
    - auth 5: the fix-job lease checks a literal tier 2 (`approvals.py`); reading `authz.owner_tier` there fails C1's
      pinned list of owner-table readers (`tests/test_c1_owners.py` READERS), so it needs a reviewed test change. It
      fails closed (a ValueError, nothing runs).
    - auth 2, 3 (pre-existing): unnamed "compose …" during Mousepad dictation (decide with I-2); "clear this field" at
      tier 1 (recommend 2). Recorded in the I-5 and I-3 addenda.
    - web: 32 idle local connections can hold the console's page out until they end (no head deadline); analysis runs
      on the request thread (inside Voice OS when embedded); the dashboard reads the whole audit log per request;
      `follow.tail` is quadratic on a file without newlines.
    - nav lows: CRLF mixing on an added key; the BOM/empty refusal's reason; "Remote - SSH" page never confirmed;
      a chord starting with Ctrl+, not seen as a rebind; one journal for all editor forks; no undo age limit; settings
      backups never pruned; a FIFO reported as a link.
    - arch lows L1–L10 (performance of the dashboard and tail, the stream slot after a closed tab, Studio CPU inside
      Voice OS, old snapshots never deleted, web plumbing copied three times, error reporting, the Studio CLI without
      `--state`, the NAV decisions file's spawn wording, small dead code).
