# Test log — final-docs — 2026-11-21

Branch `docs/final-aios`, worktree `.claude/worktrees/ws-docs`, from `main` `19b68814`. Documents and one analysis
script only: no file under `src/` or `tests/` changed. Interpreter `/home/ahmad/Desktop/OS/.venv/bin/python`.
Every mypy run held `state/pytest.lock`; no pytest run was made by this batch beyond the gate's own contracts check.
Raw outputs: the session scratchpad (not kept).

## Gate on the untouched branch

| Command | Result | Disposition |
|---|---|---|
| `scripts/gate.py` at `19b68814`, clean tree | exit 0: mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs pass; `base` advisory (no green whole-suite run recorded for `19b6881` in the repository logs); targeted not run. 13:10 wall, nearly all of it waiting for the shared lock | PASS |

## scripts/arch_inventory.py

| Command | Result | Disposition |
|---|---|---|
| `.venv/bin/python -m ruff check scripts/arch_inventory.py` | `All checks passed!` | PASS |
| `flock -w 1800 state/pytest.lock .venv/bin/python -m mypy --strict scripts/arch_inventory.py` (run twice, the second on the final text) | `Success: no issues found in 1 source file`, exit 0 | PASS |
| `scripts/arch_inventory.py --groups docs/aios/WS10_PROPOSED_PACKAGES.json` | `185 modules; cycles: eager imports only 0, eager and lazy imports 4, eager, lazy and dynamic imports 4`; wrote `docs/aios/ARCH_INVENTORY.json` and `.md` | PASS |
| the same with `--check` under `/usr/bin/time -v` | exit 0 (files current); 1.23 s wall, peak RSS 32,012 KiB | PASS |
| Spot checks of the scan against the source | `voice_os.packs.MODULES` and `voice_os.console.apps.APPS` (the only string module lists; `grep -rhoE '"voice_os\.[a-z_.]+"' src/voice_os`) give the 25 dynamic edges; the bare string `"voice_os"` (console/apps.py:62, memwatch.py:148) is not counted; `console.dashboard`'s 5 file-write hits are its read-only SQLite URI and private temporary copy (dashboard.py:185-203), a known over-match of the name scan | PASS (scan behaves as documented; its limits are written in its docstring) |
