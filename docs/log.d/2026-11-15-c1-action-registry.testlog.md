# Test log: Phase C, C1 action registry design (branch docs/c1-action-registry, 2026-11-15)

All runs under `flock /home/ahmad/Desktop/OS/state/pytest.lock` with `/home/ahmad/Desktop/OS/.venv/bin/python`, from
the worktree `.claude/worktrees/c1-registry`, `TMPDIR` a fresh folder on the `/tmp` tmpfs outside the repository.

## 2026-11-15 23:14–23:22 MST — Stage 0 baseline at main `8fbc3bb` (tree `0ecff00`)

- `ruff check src tests scripts`: All checks passed. `mypy --strict src`: no issues found in 130 source files.
  `scripts/capability_catalog.py --check`: up to date. PASS.
- `scripts/gate.py`: OK (1 advisory: no recorded green whole-suite run at `8fbc3bb`; this entry is that run). PASS.
- Whole suite at `8fbc3bb` with `--junitxml`: **2744 passed, 0 failed**, 0 errors, 0 skipped, 7000 subtests passed in
  388.29 s; 128 test files; by category unit 641, integration 404, speech 247, browser 298, memory 114, safety 803,
  agents 237. The `TMPDIR` held 0 entries after it and no `state/fileops` was written. PASS. Output:
  `state/backups/program/phase-c/stage0-8fbc3bb.txt`, `fullrun-stage0-8fbc3bb.txt`, `stage0-8fbc3bb.xml`.
- Registry introspection at `8fbc3bb` (import and print only; scratch script): 146 capabilities, the counts in
  `docs/gios/phase-c/C1_ACTION_REGISTRY.md` §1.

## 2026-11-15 23:40–2026-11-16 00:30 MST — inventory probes at `8fbc3bb` (read only; nothing of Voice OS ran)

- All probes imported `voice_os` from this worktree's `src` (asserted by path) under `python -I`, with `TMPDIR` in
  the session scratchpad; none started Voice OS, a model request, a window or a process.
- Registry: 146 capabilities (the facts of `C1_ACTION_REGISTRY.md` §1 and §2.1).
- `handsfree.direct` over the fixed phrases: the 9 phrases of I-1 that act without the name and reach
  `choose_option`, `open_best`, `find_folder` and `open_folder_for`.
- `runtime.plan` + `registry.tier_for` (I-3): "click save", "click close", "click quit", "click exit" → tier 1;
  "save the file", "press control s", "press control q", "press alt f4", "close this window" → tier 2; "close this
  tab" → tier 1; "click send", "click delete" → tier 3.
- `registry.validate` on `explain_file` with the arguments `fileagent.claim` produces → "bad argument" (smaller
  items of §5.3).

## 2026-11-16 02:40–04:10 MST — documentation checks for Ahmad's decisions and the third review (docs only)

- No whole-suite run: nothing under `src/` or `tests/` changes (`git diff --stat 8fbc3bb HEAD -- src tests` is
  empty), so the Stage 0 run at `8fbc3bb` above still applies.
- Citations: every `file:line` in `C1_ACTION_REGISTRY.md` and in RFC-01 resolves to a tracked file, and those of the
  design to a line that exists at `8fbc3bb` (a scratch script; RFC-01 cites `6c1265a`, so only its files were checked).
- `scripts/gate.py` on the working tree before `d3fbc8e`: OK, 1 advisory (no recorded green run at the base; this
  log is that record). PASS.
- Third independent review of `d3fbc8e` (a fresh agent, import-only probes with the worktree's `src` asserted first,
  guards on processes, sockets, threads and writes outside its scratch folder: 0 hits): every headline number
  reproduced (146 capabilities, base tiers 64/60/15/7, 17 rising, 58, 6 `stores`, 69 and 28, 415 phrases, 78
  capabilities, 19 controls, 29 without a phrase, 70 `valid` callbacks); the 9 direct phrases of I-1 and the tiers of
  I-3 reproduced by probe. Findings and corrections: the decisions entry of this batch, 2026-11-16.
