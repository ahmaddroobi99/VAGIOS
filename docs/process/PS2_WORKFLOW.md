# The development gate: PS2 applied to the agents' workflow

`scripts/gate.py` (logic in `src/voice_os/devgate.py`, tests in `tests/test_gate.py`) is a check every agent runs in
its own loop **before each commit**. It is modelled on PS2: Yun, Li, Azizan (MIT), "Provably Safe, Yet Scalable RL"
(https://azizanlab.github.io/PS2-RL/). This page says how the paper maps onto the workflow, how to use the gate, and
what it does and does not guarantee.

## 1. The mapping

| PS2 (theory) | The workflow (this repository) |
|---|---|
| Safe set S: constraints that hold at every step | The repository invariants the gate checks (section 2). |
| Certified base set B: small, provably invariant, with a base controller | `main` at a green full-suite run (the TESTLOG entry with "0 failed"). `--base <ref>` names it; the default is `git merge-base HEAD origin/main`, the branch's fork point. The JSON's `base_certification` says whether docs/TESTLOG.md records such a run at the base, or at an earlier commit that differs from it only under `docs/`. |
| Backup (safe-arrival) policy: returns any state to B | `git revert` of the branch's own (first-parent) commits, newest first, onto the branch head. The `revert` check does every revert on trees (`git merge-tree --merge-base=C <tree> C^1`, no working tree) and proves the result is the base's tree: the "tier-2 proof" pattern (docs/TESTLOG.md, sec-s2-addon-install-hardening), for the whole branch. |
| Implicit control-invariant set from forward-simulating the backup policy | The gate does not list every good repository state. It simulates the way back (the revert chain) from the state in hand. |
| Control-invariant layer (CIL): `argmin ‖u − π(x)‖² s.t. u ∈ K(x)` | The gate. The agent's change is the raw action. The gate names each violated constraint with the smallest fix ("append your entry instead of editing line N", "add `x` to a category", "ptt.py is N lines; budget M"). `--fix` applies only the fixes that cannot weaken a constraint. |
| The policy is trained through the layer, not only filtered afterwards (the post-hoc ablation is 41–45 % worse) | Each agent runs the gate in its own loop before each commit, not only the integrator at merge time. A violation found at integration costs a review round and a rework commit. |
| Safety for any network weights (Thm 4.3) | The gate does not depend on trusting the agent: it judges the repository, not the agent's account of it. This holds only for the constraints the gate encodes (section 4). |
| Value of safe arrival β^N; recoverability measured honestly (84 %, not 100 %) | `scripts/gate.py --history`: review rounds to approval N per batch, β^N, and whether each batch's merge reverts onto main, from the review files and git, with assumed numbers marked (section 5). |

## 2. The constraints (S)

| Check | Constraint | Minimal fix it names | `--fix` |
|---|---|---|---|
| `mypy` | `mypy --strict src` has no error (under the shared lock) | the file and line of each error | never |
| `ruff` | `ruff check src tests scripts` is clean | each finding; the fixable ones are marked | `ruff check --fix` (safe fixes only) |
| `catalog` | `scripts/capability_catalog.py --check` | regenerate docs/CAPABILITIES.md | regenerates it |
| `size` | ptt.py and autopilot.py are at most min(the budget in `tests/test_size_budget.py`, their size at the base): 1945 and 1092 today (the test still allows 1987 and 1159) | "ptt.py is N lines; budget M": move code out | never |
| `append_only` | docs/DECISIONS.md and docs/TESTLOG.md start with the base's text, line for line | the first line edited, removed or inserted above: restore it and append | never |
| `categories` | every `tests/test_*.py` is in exactly one category of `scripts/test_report.py` | the name to add and the categories to choose from | never |
| `secrets` | no added line holds a value shaped like a key: the provider-prefix, private-key, JSON-web-token and bearer forms of `voice_os.files.SECRET_SHAPE` (the S0 predicate), not its "name = value" forms | remove it; a fixture builds it at run time | never |
| `commits` | every non-merge commit of the branch ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` (`--trailer` to change; `--message-file` judges the message about to be committed) | amend or reword | never |
| `mic` | no MIC-06..MIC-12 step is marked settled by an added line (a mark word, and no "pending", "not", "only", "remains" … on the line) | write MANUAL-PENDING | never |
| `revert` | the backup policy above: the branch reverts cleanly to the base | split the commit, or judge against the fork point | never |
| `targeted` (with `--targeted`) | pytest passes on the test files that import a changed module, or were changed (under `flock …/state/pytest.lock`) | the failing tests | never |

"Added" means in the working tree (committed or not, and untracked files) and not at the base: what is already on
main is not judged again.

## 3. How agents use it

```
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py                      # before each commit
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --targeted           # and the tests the change reaches
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --fix                # mechanical fixes, then judged again
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --message-file MSG   # with the message you will commit
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --base 2983a55 --json
```

- Run it from the worktree. Exit 0: no check that ran found a violation. Exit 1: violations, each printed with its
  fix (`--json`: `violations[]` with `check`, `path`, `line`, `message`, `fix`). Exit 2: a usage error (unknown check,
  a base that is not a commit). A check that cannot run fails: the gate fails closed.
- `--checks a,b` runs a subset. The others are listed as "not run", which is not a pass.
- Do not run the gate inside a command that already holds the test lock: its mypy and pytest take the same lock and
  would wait for it (`flock -w 1800`). `--lock` names another lock (the tests use one per temporary repository).
- About 15 s without `--targeted` on this repository, most of it mypy.
- A violation is fixed in the change, not in the gate: the gate has no option that drops or loosens a constraint,
  and `--fix` never edits an append-only file, a budget, a category list or a message.

## 4. What it guarantees, and what it does not

Like the paper's theorem, the guarantee covers only the constraints encoded.

- **Guaranteed, when the gate exits 0:** each check in section 2 that ran holds for the working tree against the
  named base, and the branch's commits revert to the base.
- **Not guaranteed:**
  - the code is correct. A logic bug, a wrong test, a missing test or a security hole that passes mypy, ruff and the
    targeted tests passes the gate.
  - The base is green. That is a TESTLOG record, which the gate reports but does not re-run (it never runs the whole
    suite).
  - Secrets in other shapes. A password in a "name = value" line is caught only by the cloud filter, not here: that
    form matches ordinary code (39 lines of the 9466 the S2 diff added, mostly `token = CancelToken()`). The key
    shapes matched 2 lines there, both test fixtures.
  - The MIC rule is a heuristic over single lines. A mark beside a step on a line that also says "pending" is not
    caught, and a sentence about the rule that uses "passed" without a negation is.
  - The `revert` check proves a whole branch reverts onto its own head. Reverting one merged batch on a later main is
    a different question; `--history` measures it (section 5) and it often conflicts.
- **Reviewers are still needed.** The gate removes the mechanical rework rounds. It does not judge whether the change
  is right.

## 5. The safe-arrival metric

`scripts/gate.py --history [--reviews DIR] [--ref REF] [--beta 0.9] [--json]` reads
`state/backups/program/s2-2026-11-11/*.review.json` (the main checkout's) and git:

- **N:** the review rounds until the verdict was "approve", from the file's `round`. A file with no `round` is counted
  as N = 1 and marked `assumed`: the file keeps only the last review.
- **β^N:** the arrival score (fewer rounds is better). A batch not approved scores 0.
- **Recoverability:** whether the batch's merge into `integrate/…` reverts cleanly (`git revert -m 1`) onto REF, and
  whether its only conflicts are in docs/DECISIONS.md, docs/TESTLOG.md and docs/STATUS.md (every batch writes to
  them).

The run on 2026-11-11 against 2983a55, with the review files as they were then: 15 batches, 14 approved, 6 rounds
assumed. Mean rounds to approve 1.86. Mean β^N over all batches 0.770 (β = 0.9). 10 merges found (agent-jobs-lifecycle
and approvals-and-audit reached main inside a later batch's merge; the S3 batches are not merged). **0 of 10 merges
revert cleanly onto 2983a55**, and 7 of 10 conflict only in the shared docs. The other three also conflict in
`scripts/test_report.py`, `src/voice_os/runtime.py`, `src/voice_os/ptt.py` and `docs/USER_GUIDE.md`, where a later
batch edited the same lines. The full table is in docs/TESTLOG.md (2026-11-11, ps2-dev-gate). Each batch's own branch
does revert to its base (the `revert` check). Reverting one batch after others have landed does not.

## 6. Later: the same idea in Layla's runtime (a proposal, not implemented)

The runtime already has the pieces PS2 needs:

- **Projection of an action onto the admissible set:** the approval broker (`voice_os.approvals`) and the code-computed
  risk tier. A planned step would be projected to the nearest admissible step, not refused: a tier-3 send becomes
  "draft it and ask", a write outside the allowed folders becomes the same write into a scratch folder, and the reply
  says what changed.
- **Backup policy:** the file journal (`voice_os.filejournal`, write-ahead, undo after a restart) and the patch undo.
  The certified base B is "every journalled batch finished or undone". A step would be admissible only if its undo is
  journalled first, which makes the step reversible by construction.
- **Arrival metric:** steps from a stopped task back to B (undo length), recorded per task like β^N above.

Not built. It would change what Voice OS does on Ahmad's machine, so it needs his decision and its own brief first.
