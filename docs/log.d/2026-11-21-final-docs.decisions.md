# Decisions — final-docs — 2026-11-21

Ahmad's Master Engineering Directive of 2026-11-21, workstreams WS01 (architecture inventory) and WS12 (release
documentation), given to this batch by the coordinating session. Branch `docs/final-aios` from `main` `19b68814`.

## 1. The inventory reads the source with `ast` only

- Decision: `scripts/arch_inventory.py` parses `src/voice_os/**/*.py` and imports nothing from `voice_os`, runs no
  code and opens no connection. It writes `docs/aios/ARCH_INVENTORY.json` (data) and `ARCH_INVENTORY.md` (a
  readable summary), and `--check` says whether both are current.
- Alternatives: import the package and walk `sys.modules` (runs module code, needs GTK and the desktop); reuse
  `voice_os.studio` (its scan is bounded for other projects and sampled across git history, and importing it is an
  import of `voice_os`).
- Reason: the brief asks for a static, side-effect-free inventory that can run while the live Voice OS and other
  agents' suites use the machine.
- Evidence: the test log; 1.23 s and 32 MiB per run.

## 2. Four kinds of import edge, and three cycle graphs

- Decision: an edge is eager (module level, class bodies included), lazy (inside a function), dynamic (a string
  constant that is exactly a module's dotted name, the form `voice_os.packs.MODULES` and
  `voice_os.console.apps.APPS` give to importlib) or typing (under `if TYPE_CHECKING:`). Cycles are reported as
  strongly connected components of three graphs: eager; eager + lazy; eager + lazy + dynamic. Typing edges are never
  cycle edges.
- Alternatives: one graph of every import (hides which cycles Python actually executes at import time); simple
  cycles enumerated one by one (their number explodes in a 61-module component).
- Reason: the eager graph says whether the import order can break; the lazy and dynamic graphs say how tangled the
  runtime dependencies are, which is what a package split must respect.
- Evidence: 0 cycles over eager imports; 4 components over eager + lazy (61, 4, 2, 2 modules); with dynamic edges
  the largest grows to 84 modules (`ARCH_INVENTORY.md`).

## 3. The effect scan is a name match and says so

- Decision: count call sites of `subprocess`, `os.kill`/`killpg`, sockets/HTTP/`urlopen`/`anthropic.Anthropic`,
  write-mode `open`, `os`/`shutil`/`tempfile` writes, `sqlite3.connect`, `Path` write methods and the
  `voice_os.paths` private writers, after resolving import aliases; method names (`.kill()`, `.unlink()`) match any
  receiver and are labelled `method`. The script's docstring, the generated file and FINAL_ARCHITECTURE.md all call
  it static and incomplete.
- Alternatives: data-flow analysis (out of scope for one small script); no scan (the brief asks for it).
- Evidence: the console dashboard's read-only SQLite and temporary-copy hits show the over-match; a call through a
  variable or `getattr` is the under-match.

## 4. The WS10 assessment uses the archived refactor's own split

- Decision: `docs/aios/WS10_PROPOSED_PACKAGES.json` takes the package of every module from the frozen attempt (tag
  `archive/wt-aios-refactor-2026-11-20`, the uncommitted work of `refactor/aios-packages` on `c58b4c80`), renames
  two (`vscode_agents` is `agents.py` on main; the navigation modules are `nav.*`), keeps `__main__`, `paths` and the
  package root as nodes of their own, and assigns the four modules added since (`authgate`, `phrases`, `questions`
  to safety, `consent` to effects). Those four assignments are this batch's, for the assessment only.
- Alternatives: the `GENERAL_OS_DESIGN.md` §8 grouping (an older and coarser list, not an implemented split);
  inventing a new split.
- Reason: the archive is the only split that was actually carried out; assessing it says what a redo would meet.
- Evidence: `git ls-tree -r archive/wt-aios-refactor-2026-11-20 src/voice_os`; the archive changes 326 files
  (+2,909/−2,874, 143 of them tests) against `c58b4c80`, and `main` has 140 commits and 49 changed source files
  (+5,292/−614) since `c58b4c80`, so the archive cannot be applied as it is.

## 5. The package move is deferred in this release

- Decision: FINAL_ARCHITECTURE.md §14 recommends an order and records that the move is not done in this release.
- Reason: the effect-guard work (GATE-3, #69 and step 2) is changing the same modules; under the proposed split the
  packages form one strongly connected component of 10 packages over eager imports alone, so a move gives no
  layering until shared pieces are extracted; and the gate pins file paths (`tests/test_size_budget.py` budgets
  `ptt.py` and `autopilot.py` by their path under `src/voice_os/`, and `devgate.check_size` fails when a budgeted
  file disappears).
- Evidence: `ARCH_INVENTORY.md`, "Proposed package groups".

## 6. Capability status has two columns

- Decision: every capability's contract is VERIFIED (gate `catalog` and `contracts`; registry tests); its behaviour
  is PARTIAL (automated on fakes, live pending) or BLOCKED (its live check waits for the Firefox Bridge: category
  `browser-*` or target `tab`/`site`). No behaviour is VERIFIED, because no live check has been run by a person.
- Alternatives: one status (would either overstate behaviour or understate the contract); VERIFIED for tier-0 reads
  of Voice OS's own records (each of them appears in a pending live procedure: HW-2.7, HW-2.11, RC1 §5).
- Evidence: FINAL_CAPABILITY_INVENTORY.md; 131 PARTIAL, 29 BLOCKED; every capability is named by at least one test
  file.

## 7. Placeholders, never invented figures

- Decision: every figure that depends on the release commit (the effect-guard merge, the final whole-suite run, the
  final gate, the recommendation) is written `@@FINAL:<what>@@` for the coordinating session to fill.
- Reason: the brief forbids inventing numbers; those runs had not happened when the documents were written.

## 8. FINAL_ documents are canonical; older ones are linked as history

- Decision: FINAL_ACCEPTANCE_MATRIX.md is the canonical acceptance matrix (rows from the 2026-11-21
  LIVE_ACCEPTANCE_MATRIX.md, which is on the local branch `verify/post-consolidation`, not on main), and links
  RC1_ACCEPTANCE_CHECKLIST.md, RC1_REPORT.md, GATE2_FINAL_VERIFICATION.md, TEST_MATRIX.md and the hardware
  checklist as history or procedure instead of copying them.

## 9. The acceptance matrix counts its rows

- Decision: FINAL_ACCEPTANCE_MATRIX.md reports 28 MANUAL-PENDING, 6 BLOCKED and 1 host query for rows A–E (35 rows),
  plus 8 MANUAL-PENDING RC1 rows (F), and says that the source matrix's summary gives 31 MANUAL-PENDING (38 rows).
- Alternatives: repeat 31 (the figure in the source summary and in the brief).
- Reason: the rows are the checks; a count that its own rows do not add up to cannot be repeated as evidence.
- Evidence: `grep -E '^\| [A-E][0-9]+ \|' LIVE_ACCEPTANCE_MATRIX.md` gives 35 rows, 28 of them ending in
  `MANUAL-PENDING`.

## 10. The running instance is described as it is now

- Decision: the documents say that the machine restarted at 06:26:56 on 2026-11-21 and Voice OS runs as pid 3209,
  AppArmor `unconfined`, from the root checkout at `19b68814`, and keep the certification's pid 243318 finding as
  history with a check to repeat before the sitting.
- Evidence: read-only host queries `ps -o lstart -p 3209`, `/proc/3209/attr/apparmor/current`, `uptime -s`,
  `git -C /home/ahmad/Desktop/OS log -1`. Nothing was signalled, restarted or changed.

## 11. Component facts were gathered in three independent read-only passes

- Decision: three read-only agents each read a third of the 35 named modules and answered fixed questions with
  `file:line` references; this batch re-read a sample (every disagreement in FINAL_ARCHITECTURE.md §15, the
  lifecycle tables, `halt`, `tier_for`, `_trim`, `interrupt_open`, `verified_back`, `CommandLinePilot`, the
  scheduler limits) and corrected what differed (for example the dynamic-cycle membership and the top-level module
  count).
- Reason: 35 modules and about 30,000 lines in the time box; the sample keeps the facts checkable.

## 12. Commit trailer order

- Decision: each commit message carries both lines the brief names, with `Co-Authored-By: Claude Opus 5.5
  <noreply@anthropic.com>` last and the `Claude-Session:` line just above it.
- Alternatives: `Claude-Session:` last, as the brief lists them; or `scripts/gate.py --trailer "Claude-Session: …"`.
- Reason: the gate's `commits` check requires the last line to be `Co-Authored-By: …` (`devgate.TRAILER`,
  `devgate.py:46`); with `Claude-Session:` last, every later gate run and the integrator's range check would fail
  `commits` on these commits, the same kind of exception the 2026-11-21 certification had to ask Ahmad to accept
  (R5). The brief's two rules (exact trailer, commit only on gate exit 0) cannot both hold in the listed order.
- Evidence: today's non-merge commits of this program end with `Co-Authored-By` (`dd23002f`, `0e3fbea0`); only the
  merge `d31dc559`, which the gate does not judge, ends with `Claude-Session:`.

## 13. The coordinator's corrections

- The coordinator confirmed entry 12's order: `Claude-Session:` on the line above `Co-Authored-By:`, which stays last
  for the gate's `commits` check. Every commit of this batch already has that order.
- F1 (a decision never asked left a lone `requested`) is written as fixed by `da844438` on
  `chore/finish-2026-11-21`, which goes to `main` with that branch; F2 stays open. Where the release's state is not
  known yet, a placeholder says so.
- FINAL_TEST_REPORT.md §6 names `scripts/test_all.sh` (landing with the same branch) as the way to reproduce the
  automated evidence, described from its header; the step-by-step commands stay below it.

## 14. The corrections checked against the code, and the facts after the 08:11 restart

- Decision: FINAL_TEST_REPORT.md §6 describes `scripts/test_all.sh` from its whole text, not its header alone. The
  results go to `state/test-all/<date-time>/` unless `--out` names a folder (the header's "state/ is never written"
  holds for the tests, which run on the export, not for the results); the gate step judges the checkout; `--quick`
  includes the speech category; the instance step also reads the hands-free setting; the full run's time is the
  measured first run (about 40 minutes without the gate step), not the header's 25–35 minutes, and `--quick` has no
  time because none was measured. The step-by-step block names the interpreter and the lock by full path, so it also
  works in a worktree, which has no `.venv`.
- Decision: the F1 entries cite the evidence for "fails on the old source" (the finish batch's test log) and say what
  `withdraw` writes (one `denied`, reason `stopped` after a Stop). The F1 and F2 citations also name the e2e batch's
  full record (`SCENARIOS.md`, outside the repository), because its `docs/log.d` files do not describe the findings.
- Decision: the machine restarted again at 08:11:22, and Voice OS now runs as pid 3240, `unconfined`, from
  `19b68814`. FINAL_ACCEPTANCE_MATRIX.md, FINAL_SECURITY_REVIEW.md (S17), REMAINING_OWNER_ACTIONS.md and the status
  say so; entry 10 stays as it was written, as history. The documents keep "check again before the sitting", since
  the final restart will change the pid again.
- Decision: the `f1-fix-on-release` placeholder is kept on one line so that a line-based search finds it; no
  placeholder was filled or removed (63 in `docs/aios/`).
- Decision: this commit's message ends with the `Co-Authored-By:` line and has no `Claude-Session:` line, as the
  resumed coordinator's brief says ("no other trailer lines"); the earlier commits keep both lines (entries 12–13).
  The gate's `commits` check needs only the last line.
- Alternatives: keep the header-only description (wrong about the results folder, the quick steps and the time);
  keep pid 3209 (no longer running); put a placeholder in place of the pid (it changes the placeholder count the
  coordinating session works from).
- Evidence: the test log, "Checks of the staged corrections, after the 08:11 restart".
