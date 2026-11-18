# I-4: a fix proposed from one project's failures for another project

Status: implemented (§8), 2026-11-17, overnight program, SAFETY workstream, branch `aios/safety`; §1–§7 are the
write-up as committed before the fix (`5da6e1c`). Finding I-4 of
`docs/gios/phase-c/C1_ACTION_REGISTRY.md` §5.3; priority P0, second of the five critical fixes (§9). Ahmad's
requirement: "Bind execution to the exact approved project." Line numbers are those of `0733483`, whose `src/` is
`main`'s (`4cb28e9`, I-1 merged). The fix lands after this write-up and its failing tests, in the same branch; §8 says
what was built. Decisions taken overnight are marked **decided overnight, for Ahmad to confirm**.

## 1. Old behaviour (facts at `0733483`)

- "propose a fix for the failing tests" (and its six other phrases) plans as `propose_fix` with `project: "this"`
  (`controls.py:806-807`). The capability is tier 1, `target_kind="project"` (`registry.py:970-973`), and one of the
  routed seven, so a cloud route makes it tier 2 with a question that names the provider (`registry.py:1133-1155`).
- **Binding.** At tier 1 or more the runtime binds the step's target before it asks or runs (`runtime.py:602-607`):
  `targets._project` resolves `project` through `projects.resolve` (`targets.py:123`). For `"this"` that is the
  approved project of the VS Code window in use, else of the GitHub page in use, else the project used last
  (`ctx.notes["project"]`), else the only one (`projects.py:144-166`, `177-184`). Just before the run the target is
  located again and compared (`runtime.py:787`): a different project refuses the step.
- **Execution.** `run_propose_fix` ignores its `project` argument. It reads the last test run
  (`ctx.notes["tests"]`, `fixes.py:155`), takes that run's project by name (`fixes.py:160`), reads its failing files
  and asks the model with them (`fixes.py:164-215`), then keeps the change set for that project (`fixes.py:222-226`).
- **So the bound project and the project acted on can differ.** After the tests of approved project A failed, with
  approved project B in the VS Code window in use:
  - the step is bound to B; on a cloud route the question ("Say approve to send project files to …, to propose a fix
    for the failing tests, across the files they point to.") is asked and approved for that binding;
  - the files of A are read and sent, and a change set for A is kept.
  Both are approved projects, so nothing outside the approved roots is read; the gap is that the approval covered
  another project than the one whose files went.
- **The same after the question.** On a cloud route, a test run of another project between the question and
  "approve" (`ctx.notes["tests"]` replaced) sends that other project's files on the approval given for the first.
- **Evidence.** The four marked tests of `tests/test_project_binding.py`, run with `--runxfail` on `0733483`, fail
  with the request that was sent, for example: "said 'Proposed change to 2 files: calc/ops.py: …'; the model got 1
  request(s): 'Failing tests: tests/test_calc.py::test_add, …'" with notes in view, and on a cloud route "asked 'Say
  approve to send project files to OpenRouter deepseek/deepseek-v4.1-flash, a cloud model, to propose a fix for the
  failing tests, across the files they point to.' for notes; then approve sends calc's files". This batch's test log
  has the run.

Not I-4: `explain_failures` ("why did the tests fail") also reads the last test run's project (`codehelp.py:153`,
`176`), but it has no project argument and no project target; its words and its question are about the last run.
`propose_change` and `propose_tests` resolve their bound project themselves (`patches.py:212`, `testgen.py:46`).

## 2. Proposed behaviour

A fix is proposed only for the project the step is bound to, and only from that project's own last test run.

1. **One check, in code** (`fixes.project_problem`): the approved project the step's `project` argument resolves to
   (`projects.resolve`, the same resolution as its target) must be the project of the last test run, by name and by
   folder. Otherwise the step proposes nothing and says:
   "The last test run was of A, not B, so I proposed nothing. Run the tests of B first, then say propose a fix."
2. **Before any question.** `propose_fix`'s binder (today it binds the route only) runs the check after binding the
   route, so a mismatch is refused when the step is bound (`Runtime._bind`), before the gate asks anything. On a cloud
   route nothing is asked and nothing is sent.
3. **Again at run time.** The handler runs the same check after the runtime's target comparison, and reads the files
   of the bound project. A test run of another project between the question and "approve" sends nothing.
4. **Fail closed.** A check that cannot be made (the bound project cannot be resolved) leaves the step to its target
   binding, which refuses it today ("Say which project. …"); the handler never falls back to the run's project.

**Unchanged:** the question, every approval sentence and the goal line; the route and its tier; the reply with no test
run ("Run the tests first, so I know what fails: say run the tests."); a run that passed; the project used last when
no VS Code window is in use; wake-word rules (`propose_fix` already has a binder, so it already needs the name
hands-free, `handsfree.py:168-170`).

## 3. Affected paths

- The seven phrases of `controls._PROPOSE_FIX`, said or typed.
- A step of a sentence, a long task or a model's plan that plans as `propose_fix` (`Runtime.spec_for` binds the route
  ahead; `Runtime._bind` runs the binder again when the step starts, and returns its refusal).
- The fix job, "fix the failing tests" (`autofix.FixLoop.go`, `autofix.py:73-104`): its rounds say "run the tests of
  A" then "propose a fix for the failing tests". If another approved project comes into view in VS Code during the job,
  the round's proposal is refused and the job ends ("Round 1: no fix was proposed. The last test run was of A, not
  B, …"). Before the fix it went on with A's files while bound to B.

## 4. Regression tests

`tests/test_project_binding.py`, in the safety category of `scripts/test_report.py`. Two approved scratch projects:
calc (two failing tests, the fixture of `tests/test_fixes.py`) and notes. The four `GAP` tests are strict expected
failures (`pytest.mark.xfail(strict=True, raises=Gap)`, `Gap` being the test class's own `failureException`), as I-1's
were (Ahmad's D8 there); the fix removes the markers.

| Test | Shows | Before the fix (`--runxfail`) |
|---|---|---|
| no fix proposed for notes from calc's failures (notes in view) | 1 | proposed for calc; the model got calc's files |
| cloud route: refused before any question, nothing sent even after "approve" | 2 | asked, then sent calc's files |
| the handler called with `project: notes` works only on notes | 3 | read calc's files |
| cloud route: a notes test run after the question sends nothing on "approve" | 3 | sent notes' files on calc's approval |
| calc failed and is in view: its fix is proposed (unmarked) | unchanged | passes |
| no VS Code window in use: the project tested last is the one meant (unmarked) | unchanged | passes |
| no test run: the reply is unchanged (unmarked) | unchanged | passes |

Existing tests that pin the rest: `tests/test_fixes.py` (the whole flow), `tests/test_autofix.py` (the fix job),
`tests/test_cloud_route.py` (the question on a cloud route, the lease never covering a cloud send).

## 5. Live checks (MANUAL-PENDING, need Ahmad)

A regression test is not evidence of live behaviour. Push to talk, two approved projects A and B, each open in its own
VS Code window, A with a failing test:

1. With A's window in use: "run the tests", "approve". Then bring B's VS Code window to the front and say "propose a
   fix for the failing tests". Expected: "The last test run was of A, not B, so I proposed nothing. …"; no question;
   no new file under `state/patches/`; on a cloud route no new line in `state/logs/model-usage.jsonl`.
2. Bring A's window back and say it again. Expected: the fix is proposed for A as before (on a cloud route, after the
   usual question).

## 6. Decisions

- **D1, where the check lives — decided overnight, for Ahmad to confirm.** In `propose_fix`'s binder (refused before
  any question) and again in its handler (the run). Alternatives: (b) the handler only: fails closed too, but on a cloud
  route asks a question whose "approve" is then refused; (c) bind `"this"` to the last test run's project instead, so
  the step and its question follow the failures: that changes what "this" means for one capability and the target the
  person sees in front, and the goal line would have to name the project (an approval-sentence change, which Q3
  keeps).
- **D2, the refusal's words — decided overnight, for Ahmad to confirm.** "The last test run was of A, not B, so I
  proposed nothing. Run the tests of B first, then say propose a fix." A new refusal, not an approval sentence.
- **D3, the fix job — decided overnight, for Ahmad to confirm.** It fails closed when another project comes into view
  during the job (§3), rather than gaining a way to name its project in the propose step (a new grammar phrase).
- **Not decided (for Ahmad):** whether the question for `propose_fix` should name the project. It is bound and
  checked; the sentence is unchanged (Q3).

## 7. Compatibility effects

1. After running one project's tests, "propose a fix" with another approved project in view is refused, where it
   used to propose for the project tested. Run that project's tests, or bring the tested one back into view.
2. The fix job ends if another approved project comes into view in VS Code while it works.
3. Nothing else changes: sentences, tiers, routes, the audit's fields.

## 8. Implementation (2026-11-17)

As proposed in §2, with D1–D3 as decided overnight.
- `fixes.project_problem(arguments, ctx)`: "" with no test run, or a run whose project is no longer approved, or a
  project that cannot be resolved (the handler and the target binding refuse those in their own words); else the
  refusal of §2 when the run is not of the bound project (same name and same folder, `fixes._tested`).
- `fixes.fix_binder(route)`: `propose_fix`'s binder is its route binder, then `project_problem`
  (`registry.py`, after the `ROUTED` loop). `Runtime._bind` returns its refusal before the gate; `Runtime.spec_for`
  still binds the route ahead and ignores the text a binder returns, so a plan made before its test run is not
  refused for that.
- `run_propose_fix` resolves its own `project` argument (`projects.resolve`, as its target is) and refuses unless the
  last run is of that project; it reads and keeps the change set for that bound project only. Its order of replies
  is unchanged before the check: no run, then a run that passed, then a run of a project no longer approved.

**Verification** (this batch's test log): the four marked tests pass and the three pins still pass; two mutations
(the binder's check removed; the handler using the run's project again) are each caught; the suites of the fix and
the fix job; the whole suite; ruff, `mypy --strict` and the gate.

**Live checks:** the two of §5 stay MANUAL-PENDING.
