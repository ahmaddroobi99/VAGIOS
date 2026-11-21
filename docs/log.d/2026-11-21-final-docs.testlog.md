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

## Gate before commit 1 (`5e0afeef`, the script and its outputs)

| Command | Result | Disposition |
|---|---|---|
| `scripts/gate.py` on the working tree (the script, its outputs, the records and the uncommitted FINAL_ drafts) | exit 0: mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs pass; `base` advisory; `logs` advises the `final-docs` entry names on branch `final-aios` (3 advisories); targeted not run. About 20 minutes, nearly all waiting for the shared lock behind other agents' whole-suite and voice-evaluation runs | PASS |

## Documents: checks against the source

| Command or check | Result | Disposition |
|---|---|---|
| Read-only import `PYTHONPATH=src HOME=<scratch> .venv/bin/python -c 'from voice_os.registry import CAPABILITIES …'` | 159 capabilities; 22 with `tier_of`; 46 `private` (the installer added: 160) | PASS (agrees with `docs/CAPABILITIES.md` and RC1_REPORT.md §2) |
| `docs/CAPABILITIES.md` parsed (a scratch script, files only) + `tests/test_*.py` searched for each name | base tiers 71/63/19/7 with the installer; 131 PARTIAL, 29 BLOCKED by the stated rule; every capability named by at least one test file | PASS |
| Live acceptance matrix rows (`docs/verification/2026-11-21/LIVE_ACCEPTANCE_MATRIX.md` on `verify/post-consolidation`), counted with `grep -E '^\| [A-E][0-9]+ \|'` | 35 rows: 28 MANUAL-PENDING, 6 BLOCKED, 1 host query; the file's own summary says 31 MANUAL-PENDING (38 rows) | the FINAL_ matrix counts the rows; the difference is recorded |
| Relative links in `docs/aios/FINAL_*.md`, `REMAINING_OWNER_ACTIONS.md` (`grep -oE '\]\([^)#]+'`, each path tested with `-e`) | all resolve on this branch; the 2026-11-21 verification files (not on `main`) are named as text, not linked | PASS |
| Table rows against their header's cell count (awk over every `FINAL_*` table) | no mismatch | PASS |
| Mermaid blocks | no renderer installed (`mmdc` absent; no install made); checked by eye: semicolons removed from sequence messages, labels with special characters quoted | not rendered: MANUAL-PENDING (open the file on GitHub or in VS Code's preview) |
| `scripts/gate.py --checks mic,secrets,logs,append_only,ruff` on the working tree with every document present | exit 0; `logs` advises that the entry files are named `final-docs` on branch `final-aios` (the names the brief gave) | PASS (3 advisories) |
| Sample of the read-only passes' facts re-read in the source | `ptt.halt` order (`ptt.py:1027-1053`); `registry.tier_for` (`registry.py:325-343`); `taskstore._trim` and `interrupt_open`; `filejournal.verified_back` and `_where`; `__main__.CommandLinePilot` (:230-250, :325); `lifecycle_states` tables; `schedules` limits (:68-69, :77); `agents._spawn`; `lifecycle.raise_window`; `commands.parse_line`; `assistant.py:81-90` | as reported |
| Cycle-membership claims (`ARCH_INVENTORY.json`) | the 23 modules dynamic edges add to the largest component; `authgate`, `authz`, `approvals`, `policy`, `paths`, `cancel`, `desktop`, `a11y`, `screen`, `lifecycle_states`, `taskstore`, `orchestrator` in no cycle | PASS |

## Gate before the document commits (`8e09ffb9` … `80d9982c`)

| Command | Result | Disposition |
|---|---|---|
| `sha256sum` of the seven documents and three records when the gate started, `sha256sum -c` before committing | unchanged | PASS |
| `scripts/gate.py` on that tree (HEAD `5e0afeef`) | exit 0: mypy, ruff, catalog, contracts, size, append_only, categories, secrets, commits, mic, revert, logs pass; `base` advisory; 7 advisories (the `final-docs` entry names, and "stage what was judged before committing" for the three records); targeted not run. About 15 minutes, mostly waiting for the lock | PASS |
| Commits made from that judged tree, one per document: `8e09ffb9` FINAL_ARCHITECTURE, `3ce75659` FINAL_CAPABILITY_INVENTORY, `accff00a` FINAL_SECURITY_REVIEW, `ada25632` FINAL_TEST_REPORT, `ec9b46e6` FINAL_ACCEPTANCE_MATRIX, `0865d97f` FINAL_RELEASE_READINESS, `70cbe810` REMAINING_OWNER_ACTIONS, `80d9982c` records | each commit adds only files the gate judged; no file changed between the gate and the last commit | PASS (one gate run covered the eight commits; the lock waits made a run per commit cost 15–20 minutes each) |

## Follow-up: two diagrams and one wording fix

| Change | Check |
|---|---|
| FINAL_ARCHITECTURE.md: Mermaid diagrams for persistence (§9) and failure and recovery (§11), the second with the start-up order read from `ptt.Actor.__init__` and `fileops._recover` (recovery of file batches runs at the next file operation, `fileops.py:170-180`, :251) | 10 Mermaid blocks in the file; labels with punctuation quoted; not rendered (no renderer installed) |
| FINAL_RELEASE_READINESS.md: condition (5) holds at `19b68814` for findings in code only; S1 (process, High) stays open until the sitting | consistent with FINAL_SECURITY_REVIEW.md §5 |
