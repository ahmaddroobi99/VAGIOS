# The development gate: PS2 applied to the agents' workflow

`scripts/gate.py` is a check every agent runs in its own loop **before each commit**. The logic is in
`src/voice_os/devgate.py`, `devgit.py` and `devlogs.py`, and the tests are in `tests/test_gate.py`. The gate is
modelled on PS2: Yun, Li, Azizan (MIT), "Provably Safe, Yet Scalable RL" (https://azizanlab.github.io/PS2-RL/).

This page covers:

- how the paper maps onto the workflow;
- how to use the gate;
- what it does and does not guarantee;
- the per-batch entry files that keep a batch revertible on a later main.

## 1. The mapping

| PS2 (theory) | The workflow (this repository) |
|---|---|
| Safe set S: the constraints that hold at every step | The repository invariants the gate checks (section 2). They are judged in HEAD, in the index and in the working tree, and over every line the branch added. |
| Certified base set B: small, provably invariant, with a base controller | `main` at a green whole-suite run. `--base <ref>` names it. The default is the newer of `merge-base HEAD origin/main` and `merge-base HEAD main`, and the gate refuses (exit 2) when the two have diverged. The `base` check reports whether docs/TESTLOG.md records such a run there. |
| Thm 4.3 needs the start state inside the certified set | The `base` check states that precondition. It is **advisory by default** and fails only with `--require-certified`. Today eefa1f0 (main after PR #28) has no recorded green whole-suite run, so on such a base the gate's "guarantee" has an unmet precondition, and the gate says so. |
| Backup (safe-arrival) policy: returns any state to B | `git revert` of the branch's own (first-parent) commits, newest first, onto the branch head. The `revert` check does each revert on trees (`git merge-tree --merge-base=C <tree> C^1`, with no working tree) and proves the result is the base's tree: the "tier-2 proof" pattern for the whole branch. For one batch's merge on a later main, see section 6. |
| Implicit control-invariant set, from forward-simulating the backup policy | The gate does not list every good repository state. It simulates the way back (the revert chain) from the state in hand. |
| Control-invariant layer (CIL): `argmin ‖u − π(x)‖² s.t. u ∈ K(x)` | **An analogy, not a projection.** The gate computes no nearest admissible change. It names each violated constraint with the smallest fix it knows ("append your entry instead of editing line N", "add `x` to a category", "ptt.py is N lines; budget M"). `--fix` applies only the fixes that cannot weaken a constraint. |
| The policy is trained through the layer, not only filtered afterwards (the post-hoc ablation is 41–45 % worse) | Each agent runs the gate in its own loop before each commit, not only the integrator at merge time. A violation found at integration costs a review round. |
| Safety for any network weights (Thm 4.3) | The gate does not depend on trusting the agent: it judges the repository, not the agent's account of it. This holds only for the constraints it encodes, and only from a certified base (section 4). |
| Value of safe arrival β^N; recoverability measured honestly (84 %, not 100 %) | `scripts/gate.py --history`, also an analogy. In the paper N counts control steps until the state is back in B. Here N counts review rounds until a reviewer approved (section 5). |

## 2. The constraints (S)

| Check | Constraint | Minimal fix it names | `--fix` |
|---|---|---|---|
| `base` | the base has a recorded green whole-suite run in docs/TESTLOG.md, at it or at a first-parent commit before it that differs only under `docs/` (advisory unless `--require-certified`) | run and record it, or judge against a certified base | never |
| `mypy` | `mypy --strict src` has no error (under the shared lock; judged on the working tree) | the file and line of each error | never |
| `ruff` | `ruff check src tests scripts` is clean (working tree) | each finding; the fixable ones are marked | `ruff check --fix` (safe fixes only) |
| `catalog` | `scripts/capability_catalog.py --check` (working tree); a script the base has must still be there | regenerate docs/CAPABILITIES.md | regenerates it |
| `contracts` | the contract tests pass (C1.5; `devgate.CONTRACT_TESTS`: `tests/test_c1_contracts.py`, `tests/test_c1_owners.py`, `tests/test_c0_ratchets.py`; under the shared lock, working tree): every capability states its contract fields, the declared effects agree with the rules or are a named exception, the decisions and tier pins are unchanged, every site of the four C0.x kinds and every module that acts on the desktop or starts processes has an entry, a registered step's audit record carries the contract keys. The one pytest of the default gate; a file the base has must still be there | the field, entry or exception to add, in a reviewed change | never |
| `size` | every file named in the base's or the current `BUDGET` of `tests/test_size_budget.py` is at most the least of the base's BUDGET, the current BUDGET and its size at the base: 1945 for ptt.py and 1092 for autopilot.py today (main's test still allows 1987 and 1159). Deleting the test, dropping a name, a value that is not a number, or deleting a budgeted file is a violation. | "ptt.py is N lines; budget M": move code out | never |
| `append_only` | docs/DECISIONS.md and docs/TESTLOG.md start with the base's text, byte for byte and line endings included, in HEAD, the index and the working tree; a docs/log.d entry file the base has is unchanged (a docs/status.d file is not: its batch overwrites it, section 6) | the first line edited, removed, inserted above or re-ended, and in which state | never |
| `categories` | every `tests/**/test_*.py` is in exactly one category of `scripts/test_report.py`. A test file below a subfolder can never be categorized (test_report names it by the folder). A category name with no test file is stale. | the name to add, the categories to choose from, or the stale name | never |
| `secrets` | no line the branch added holds a value shaped like a key, anywhere on the line: `voice_os.files.KEY_SHAPE`, the provider prefixes, private key blocks, JSON web tokens and bearer values of the S0 predicate `SECRET_SHAPE`. This covers values inside `NAME=value`, `"api_key": "…"`, `Authorization: Bearer …` and `user:key@host`. Every commit of `base..HEAD` (a merge by its own resolution: `git log --remerge-diff`; an octopus merge, which that skips, against its first parent), HEAD's content against the base, the index, the working tree, untracked files and every commit message are scanned, files git calls binary included (`--text`). A key added and later removed still counts. A path with any version over 2 MB is not scanned in any version: it is an advisory that names it. | remove it, rotate it; if it is in a commit or a message, rewrite that history | never |
| `commits` | every non-merge commit of the branch ends with the Co-Authored-By line of the Claude model that made it: `Co-Authored-By: Claude <model and version> <noreply@anthropic.com>`, for example `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, so a branch made under two models holds two such lines (`--trailer` names the one line to take instead; `--message-file` judges the message about to be committed) | amend or reword | never |
| `mic` | a microphone step from 6 to 12 is never marked settled by a line that HEAD, the index or the working tree adds, or by a commit message (a negation excuses a mark only in its own clause) | write MANUAL-PENDING | never |
| `revert` | the backup policy above: the branch reverts cleanly to the base | split the commit, or judge against the fork point | never |
| `logs` | a branch that is not the integrator's edits none of docs/DECISIONS.md, docs/TESTLOG.md, docs/STATUS.md and writes entry files by the name pattern with a real date (section 6). **Fails by default** (AGENTS.md §2, approved 2026-11-11); `--advisory-logs` makes it advise (a branch from before the rule); `--integrator` allows the edits. An entry file named for another batch than the branch's last name part is advice in every mode (not with `--integrator`). | the entry file to write instead | never |
| `targeted` (with `--targeted`) | pytest passes on the test files that import a changed module or were changed (under `flock …/state/pytest.lock`) | the failing tests | never |

A patch is read by its hunk counts, so an added line that begins with "++ " is content, not a header, and with
`--text`, so a NUL byte or a `-diff` attribute does not hide a file. When the working tree differs from the index, the
report warns that mypy, ruff, the catalog, the contract tests and pytest judged the working tree.

## 3. How agents use it

```
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py                      # before each commit
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --targeted           # and the tests the change reaches
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --fix                # mechanical fixes, then judged again
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --message-file MSG   # with the message you will commit
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --base 2983a55 --json
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --committed          # review, integration: HEAD alone
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --integrator --collect   # integrator only (section 6)
```

- **Exit codes.** Exit 0: no check that ran found a violation. Advisories (`base`, `logs` with `--advisory-logs`, a file too large to scan
  for keys, an entry file named for another batch) are printed as ADVISE or "advise:" and listed in `advisories[]`,
  and they do not fail. Exit 1: violations, each printed with its fix (`--json`:
  `violations[]` with `check`, `path`, `line`, `message`, `fix`). Exit 2: a usage error (unknown check, a base that
  is not a commit, diverged main and origin/main, `--collect` without `--integrator` or with a file that is not
  UTF-8, `--committed` with `--message-file` or `--fix`, `--strict-logs` with `--advisory-logs`).
- **Before a commit, or on a committed branch.** By default the gate judges HEAD, the index and the working tree. A
  violation that only HEAD has, and that the index already fixes, is a warning ("commit the fix"), so the commit that
  fixes it is not refused. A reviewer or integrator passes `--committed`: HEAD alone is judged and such a violation
  fails. The index, the working tree and untracked files are then not judged, and the tool checks (mypy, ruff, the
  catalog, pytest), which can only read the working tree, fail unless it matches HEAD, with no untracked file that is
  not ignored (a module a committed test imports but nobody added would make pytest pass): run it in a clean
  worktree.
- **It fails closed.** A check that crashes or cannot run fails with the reason in the JSON, and the other checks
  still run.
- `--checks a,b` runs a subset. The others are listed as "not run", which is not a pass.
- **The lock.** Do not run the gate inside a command that already holds the test lock: its mypy and pytest take the
  same lock and would wait for it (`flock -w 1800`). `--lock` names another lock; the tests use one per temporary
  repository.
- **Fix the change, not the gate.** The gate has no option that drops or loosens a constraint. `--fix` never edits a
  log, a budget, a category list or a message.

## 4. What it guarantees, and what it does not

Like the paper's theorem, the guarantee covers only the constraints encoded, and only from a certified base.

- **Guaranteed, when the gate exits 0:** each check in section 2 that ran holds against the named base, in the index
  and the working tree (the tool checks: in the working tree), and the branch's commits revert to the base. In HEAD it
  holds too, except for the violations listed as "only HEAD has it" warnings. With `--committed`: in HEAD.
- **Not guaranteed:**
  - **Correctness.** A logic bug, a wrong test, a missing test or a security hole that passes mypy, ruff and the
    targeted tests passes the gate. Reviewers are still needed.
  - **A green base.** The `base` check reports a TESTLOG record, and it is advisory unless `--require-certified`. The
    gate never runs the whole suite.
  - **Secrets in other shapes.** A password with no key shape (`password = "hunter2"`) is caught by the cloud filter,
    not here. That named form matches ordinary code: 39 of the 9466 lines the S2 diff added, mostly
    `token = CancelToken()`. Key-shaped fixtures are reported; build them at run time.
  - **A commit of something other than the judged index.** The gate judges the index and the working tree as two
    states. `git commit -a` commits the tracked files of the working tree without its untracked files (a new test
    file the categories check saw, say), and `git commit -- <paths>` commits the working tree's version of those
    paths over HEAD and leaves the rest of the index out: neither tree was judged as such. Nor was a file saved after
    the gate ran. Commit the judged index with a plain `git commit`, or run `--committed` after the commit.
  - **A violation only HEAD has.** Without `--committed`, a violation in HEAD that the staged index fixes is a warning,
    not a failure. Run on a worktree with a staged but uncommitted fix, the gate exits 0 while the branch head is in
    violation. Reviewers and integrators use `--committed`.
  - **Ignored files under `--committed`.** The tool checks still read files git ignores: a helper excluded by
    `.git/info/exclude`, or put in a nested ignored folder (`tests/build/` under `build/`), and imported by a committed
    test lets `--committed --targeted` pass although HEAD alone fails. To judge HEAD exactly, run the gate in a fresh
    `git worktree add --detach <dir> HEAD`.
  - **Files over 2 MB.** A path with any version over 2 MB is left out of every view, so no version of it is scanned
    for keys, a later small one included; the advisory names the path and says so.
  - **Keys in UTF-16 (or another encoding than UTF-8).** Patches are decoded as UTF-8 with replacement, so a key in a
    UTF-16 file (a NUL between the characters) is not found and the gate exits 0.
  - **The tool configuration.** A change to `pyproject.toml` that loosens ruff's rules or mypy's per-module
    overrides is not checked. The gate passes `--strict` itself, but an `ignore_errors` override would hide errors.
  - **Ways around the `mic` heuristic.** It is a single-line heuristic, and it knows only its own marks: passed,
    passes, PASS, green, verified, done, ok, complete(d), confirmed, accepted, signed off, ✓ ✔ ✅ ☑. A mark is
    excused only by a negation (not, never, no, until, unless, pending …) among the three words before it, or
    before every step on the line, in the same clause: the window stops at , ; : . ! ? a bracket, an en or em dash
    or a spaced hyphen. Known misses:
    - a mark on another line than the step (a table split over lines);
    - a step written without its number;
    - a mark word it does not know ("works", "fine");
    - a negation in the same clause that is about something else: "No doubt `<step>` passed" and "Not only
      `<step>` passed" exit 0, with `<step>` a step from 6 to 12;
    - a step named by a word ("the seventh microphone step passed").

    Known false findings: a sentence about the rule itself, which the gate reported in its own first wording.
  - **Reverting one merged batch onto a later main.** The `revert` check proves only that a branch reverts onto its
    own head. Section 5 measures the merge-commit case, and section 6 is the fix for it.

## 5. The safe-arrival metric

`scripts/gate.py --history [--reviews DIR] [--ref REF] [--beta 0.9] [--json]` reads
`state/backups/program/s2-2026-11-11/*.review.json` (the main checkout's) and git.

- **N:** the review rounds until the verdict was "approve", from the file's `round`, an integer of at least 1. A file
  with no valid `round` counts as N = 1 and is marked `assumed`, because the file keeps only the last review.
- **β^N:** the arrival score (fewer rounds is better). A batch not approved scores 0.
- **Merge commit reverts onto REF:** whether the merge of the batch's own branch reverts cleanly onto REF
  (`git revert -m 1`), and whether its only conflicts are in docs/DECISIONS.md, docs/TESTLOG.md and docs/STATUS.md.
  The branch name's last part must equal the batch name. This is **not** the paper's recoverability, which is the
  share of states that reach B. Each conflict can be resolved by hand, and each branch reverts to its own base.

The run on 2026-11-11 against 2983a55, with the review files as they were then:

- 15 batches, 14 approved, 6 with N assumed.
- Mean rounds to approve 1.86; mean β^N over all batches 0.770 (β = 0.9).
- 10 merges found. agent-jobs-lifecycle and approvals-and-audit reached main inside a later batch's merge, and the
  S3 batches are not merged.
- **0 of 10 merge commits revert cleanly onto 2983a55, and 7 of the 10 conflict only in the shared docs.** Even the
  newest, fa61ecc, conflicts, because the docs commit after it touched TESTLOG and STATUS. That points to the shared
  logs as the cause. The other three also conflict in `scripts/test_report.py`, `runtime.py`, `ptt.py` and
  `docs/USER_GUIDE.md`.

## 6. Per-batch entry files: the change that makes batch merges revertible

The 0-of-10 result above is a workflow problem, not a code problem: every batch appended to the same two logs and
rewrote the same status page. The fix (voice_os.devlogs) is that a batch adds only files of its own:

- `docs/log.d/<YYYY-MM-DD>-<batch>.decisions.md` and `docs/log.d/<YYYY-MM-DD>-<batch>.testlog.md`: each one or more
  `## ` entries, written exactly as they would be appended;
- `docs/status.d/<batch>.md`: the batch's status.

The rules:

- A `docs/log.d` entry file the base has never changes, for the integrator too. A correction is a new entry file
  that says what it corrects. This is enforced, in `append_only`.
- A `docs/status.d` file is its batch's own and is not immutable: the batch overwrites it while it is open (a rework
  branch cut from main after a merge too), and the integrator removes it when it folds it into docs/STATUS.md.
  A branch that changes or removes another batch's status file from the base gets advice (every mode, not with
  `--integrator`), as for an entry file named for another batch. On a detached HEAD no branch names the batch, so
  every changed status file from the base is advised.
- An entry file's date is a real date, and its `<batch>` is the branch name's last part (`feat/ps2-dev-gate` writes
  `…-ps2-dev-gate.testlog.md`). Another batch name is advice, since a rework branch may be named differently.
- A branch that is not the integrator's does not edit docs/DECISIONS.md, docs/TESTLOG.md or docs/STATUS.md. This is
  the `logs` check: it fails by default, advises with `--advisory-logs`, and allows the edits with `--integrator`.
- The integrator runs `scripts/gate.py --integrator --collect` on the integration branch after the merges:
  - it appends each committed `docs/log.d` entry not yet collected to DECISIONS.md or TESTLOG.md, under a marker line
    `<!-- collected from docs/log.d/<file> -->`. An entry counts as collected only when a whole line of the target is
    its marker (a line is what "\n" ends, in the marker set and in the escape alike; a "\r" before it is dropped,
    so a CRLF log keeps its markers), and a marker-shaped line inside an entry is escaped (`&lt;!--`) as it is appended, so an entry that
    quotes a marker cannot hide another entry;
  - it commits those two files in a commit of their own;
  - a second run collects nothing.

  The integrator edits STATUS.md from `docs/status.d` in its own commit, and removes the status files it folded in.

Proof, in `tests/test_gate.py` (`EntryFileRevertTests`):

- Two batches with entry files are merged one after the other into an integration branch, and the logs are
  collected. `git revert -m 1` of the first batch's merge then applies cleanly. It removes that batch's code and
  entry files, and the collected record stays.
- The same two batches appending to TESTLOG conflict when merged, and after the integrator joins them, the revert
  conflicts in docs/TESTLOG.md.
- `--history` reports the first as clean and the second as a conflict.

### The AGENTS.md wording (approved by Ahmad 2026-11-11, applied in e470c09)

Ahmad approved this wording on 2026-11-11, on the condition that it adds no permission and moves no safety boundary
(it does neither: it only says where a batch writes its status and log entries). It is applied byte for byte in
e470c09, from the "After" blocks of state/backups/program/s2-2026-11-11/agents-md-proposal.md. It is the whole change
to AGENTS.md: every place that told a batch to read, update or append docs/STATUS.md, docs/DECISIONS.md or
docs/TESTLOG.md, or that named docs/TESTLOG.md as where the evidence is.

1. **§1 step 1.** Replace "Read `docs/STATUS.md` and `docs/DECISIONS.md`." with:

   > 1. Read `docs/STATUS.md` and `docs/DECISIONS.md`, then the entries not yet collected into them: `docs/status.d/`
   > and `docs/log.d/` (your own batch's first). If `docs/STATUS.md` does not exist, you are in **M0** and must follow
   > M0 rules.

2. **§1 step 5.** Replace "Before ending: update `docs/STATUS.md`, append to `docs/DECISIONS.md` and `docs/TESTLOG.md`."
   with:

   > 5. Before ending: on a batch branch, overwrite your batch's `docs/status.d/<batch>.md` and add your entries as new
   > files `docs/log.d/<YYYY-MM-DD>-<batch>.decisions.md` and `docs/log.d/<YYYY-MM-DD>-<batch>.testlog.md` (§2). Only
   > the integrator updates `docs/STATUS.md` and appends to `docs/DECISIONS.md` and `docs/TESTLOG.md`.

3. **§2 table.** Replace the three rows for STATUS, DECISIONS and TESTLOG with:

   > | `docs/status.d/<batch>.md` | The batch's milestone, checklist, blockers, next step, measured resource use | One file per batch, the batch's own: overwrite it while the batch is open (a rework branch too); the integrator folds it into `docs/STATUS.md` (under 80 lines) after the merge and removes it |
   > | `docs/log.d/<YYYY-MM-DD>-<batch>.decisions.md` | Decision, alternatives, reason, evidence, date | New file per batch; never edit or delete a file that is on main (a correction is a new file); the integrator appends it to `docs/DECISIONS.md` with `scripts/gate.py --integrator --collect` |
   > | `docs/log.d/<YYYY-MM-DD>-<batch>.testlog.md` | Command run, real output summary, PASS / FAIL / MANUAL-PENDING | As for decisions, into `docs/TESTLOG.md` |
   > | `docs/STATUS.md`, `docs/DECISIONS.md`, `docs/TESTLOG.md` | The collected state and logs | Edited only by the integrator, in commits of their own; DECISIONS and TESTLOG stay append only |

   Add under the table: "A batch branch never edits docs/STATUS.md, docs/DECISIONS.md or docs/TESTLOG.md, so its merge
   can be reverted on a later main (`scripts/gate.py --strict-logs` checks it)." And replace "A new session must be able
   to resume from them alone." with "A new session must be able to resume from them and the entries in `docs/status.d/`
   and `docs/log.d/` alone."

4. **§5, first rule.** Replace "without the command and its real output in `docs/TESTLOG.md`" with "without the
   command and its real output in your batch's `docs/log.d/<YYYY-MM-DD>-<batch>.testlog.md` (collected into
   `docs/TESTLOG.md` by the integrator)".

5. **§7, second rule.** Replace "`docs/TESTLOG.md` holds every run; `docs/STATUS.md` records measured idle/peak RSS,
   CPU and key latencies." with "`docs/TESTLOG.md` and the `docs/log.d/*.testlog.md` entries not yet collected hold
   every run; `docs/STATUS.md` (or, before the integrator folds it in, the batch's `docs/status.d/<batch>.md`)
   records measured idle/peak RSS, CPU and key latencies."

No other line of AGENTS.md names these files. The proposal covers AGENTS.md only: PROMPTS.md:79 ("Log every run in
docs/TESTLOG.md") and docs/SPEC.md:889 (spikes record into `docs/TESTLOG.md`) still name TESTLOG. Both are M0.5-era
prompts and are left as they are. With the approval, the `logs` check fails by default (`--advisory-logs` is the
explicit opt-out), the integrator passes `--integrator`, and reviewers and integrators run `--committed`.

This branch (feat/ps2-dev-gate) is the one that introduces the rule, and it is grandfathered: its own edits to
docs/DECISIONS.md and docs/TESTLOG.md were made before the approval, so it is judged with `--advisory-logs`. Every
batch after it writes entry files. CLAUDE.md's "Resume from
`docs/STATUS.md`" stays true for the main session, which works as the integrator.

## 7. Later: the same idea in Layla's runtime (a proposal, not implemented)

The runtime already has the pieces PS2 needs:

- **Projection of an action onto the admissible set:** the approval broker (`voice_os.approvals`) and the
  code-computed risk tier. A planned step would be projected to the nearest admissible step instead of being
  refused, and the reply would say what changed. For example, a tier-3 send becomes "draft it and ask", and a write
  outside the allowed folders becomes the same write into a scratch folder.
- **Backup policy:** the file journal (`voice_os.filejournal`: write-ahead, undo after a restart) and the patch
  undo. The certified base B would be "every journalled batch finished or undone". A step would be admissible only
  if its undo is journalled first, which makes every step reversible by construction.
- **Arrival metric:** the steps from a stopped task back to B (the undo length), recorded per task like β^N above.

Not built. It would change what Voice OS does on Ahmad's machine, so it needs his decision and its own brief first.
