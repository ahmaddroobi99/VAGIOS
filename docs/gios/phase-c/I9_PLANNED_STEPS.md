# I-9: a planned step taken by the actor outside the gate

Status: implemented (§8), 2026-11-17, overnight program, SAFETY workstream, branch `aios/safety`; §1–§7 are the
write-up as committed before the fix (`430c6fc`). Finding I-9 of
`docs/gios/phase-c/C1_ACTION_REGISTRY.md` §5.3; priority P0, fourth of the five critical fixes (§9). Ahmad's
requirement: "Enforce the authorization gate on every execution path." **Scope, decided by Ahmad on 2026-11-16:**
every planned step goes through the existing runtime gate; no universal gateway (RFC-01's gateway is not approved).
Line numbers are those of `0733483` (`src/` = `main` `4cb28e9`). Decisions taken overnight are marked **decided
overnight, for Ahmad to confirm**.

## 1. Old behaviour (facts at `0733483`)

- **A step is planned once, then run as speech.** The orchestrator plans every step into an `ActionSpec` before the
  task starts (`Runtime.spec_for`); with the actor's hooks a step with no spec refuses the whole task
  (`orchestrator.py:187`). Each step's spec is handed to the runtime (`orchestrator.py:365`, `Runtime.hold`), then the
  step's words are run through `Hooks.run` (`orchestrator.py:368`), which is `Actor._run_one` (`ptt.py:1377-1387`).
- **`_run_one` sends the words through the actor.** Only a step that starts with "run command" goes straight to the
  runtime (`ptt.py:1382-1384`); every other step goes to `Actor.accept` (`ptt.py:1386`), the path of a spoken phrase.
  The runtime would run the held spec when the words reach it (`runtime.py:345`), but `accept` tries its own branches
  first, and any of them can take the words:
  - dictation into a field (`ptt.py:608`), Mousepad (`ptt.py:714`) or a page: the step's words are **typed**, and the
    typing's own record (`insert_text`, approval `not_required`) is the step's result;
  - a waiting question of the actor's own (`ptt.py:544`), a "Did you mean …?" suggestion, the field's "send it?";
  - the task commands (I-5's), site follow-ups that retype the words into a page (`sites.site_followup`, "write:"),
    the resume draft, the forms, the agent and writing branches, and the model plan for words the runtime did not
    catch (`ptt.py:766-767`).
- **The fix job runs its steps the same way.** "fix the failing tests" asks once for a bounded job (`ptt.py:1348-1371`);
  on "approve" its `FixLoop` speaks "run the tests of A", "propose a fix for the failing tests", "apply the change" and
  "undo the change" through `_run_one` (`ptt.py:1367`, `autofix.py:68-69`).
- **When it happens.** The orchestrator stops before a later step while dictation is on or a question waits
  (`orchestrator.py:337`, `322`), so it is the first step of a run that is exposed: a task started while dictating.
  Two ways were found:
  - "long task …" said while dictating (I-5's): the probe of this batch typed the first step ("What windows are open")
    into the field and stored the task as completed;
  - the fix job: "fix the failing tests" asks; "start dictation" while that question waits is allowed (it is the
    actor's question, not the runtime's); "approve" then types "Run the tests of calc" into the field, and the job
    says "I could not run the tests of calc: Wrote that." (probe, this batch's test log).
  Resuming or approving a task while dictating are the others the code allows in principle.
- **`Runtime.spec_for` says as much:** the actor's own phrases get no spec and "are checked when they run"
  (`runtime.py:268-270`).

## 2. Proposed behaviour

Every planned step goes to the runtime: `_run_one` calls `Runtime.command` with the step's words, which runs the held
spec (`run_spec`: the registry check of the stored spec, the pack claim, the target binding, `policy.gate`, the
approval, the run, the verification and the audit record, `runtime.py:369-403`) — never `Actor.accept`. A step whose
words have no held spec (the fix job's phrases) is planned by the runtime and gated the same way. After the step, the
actor notes the page or app it opened (`_note_site`), as `accept` did, so the next spoken words keep their site
follow-ups.

Fail closed: no actor branch can see a step's words, so none can stand in for the runtime's decision; a step the
runtime cannot plan says so and the task stops there.

**Unchanged:** the orchestrator (planning, specs, the stop before a later step while dictation is on or a question
waits, recovery, budgets); the runtime and `policy.gate`; every approval sentence and wake-word rule; the fix job's
lease (it still covers its run, apply and undo steps only).

## 3. Affected paths

- Every orchestrated step: sentences of several commands, long tasks, a model's plan (autopilot rounds), a resumed
  task or plan, a step approved after a question.
- The fix job's steps.
- Not affected: spoken phrases (`accept`); the actor's own questions; the forms and the writer (their own owners,
  RFC-01's paths outside the runtime, C1 §4.5).

## 4. Regression tests

`tests/test_planned_steps.py`, in the safety category. The `GAP` tests are strict expected failures; the fix removes
the markers.

| Test | Before the fix (`--runxfail`) |
|---|---|
| the fix job approved while dictating: its steps run through the runtime under the lease, nothing is typed, the tests of calc pass | typed "Run the tests of calc"; "I could not run the tests of calc: Wrote that." |
| a task's step while dictating is never typed, and its record is the runtime's, with the step's capability and the task's action id | typed; the record was `insert_text` |
| that task still stops before its next step while dictation is on, with no "Wrote that." | "Wrote that. Dictation is on, so I did not run: …" |
| without dictation the same two steps run and the task completes (unmarked) | unchanged |

The suites that exercise steps (`test_orchestrator`, `test_autopilot`, `test_longtask`, `test_task_approvals`,
`test_supervise`, `test_autofix`, `test_phase7_flow` and the whole suite) pin the rest.

## 5. Live checks (MANUAL-PENDING, need Ahmad)

1. Push to talk: "open firefox then go to github" (a sentence of two steps). Expected: both run, as before; "what did
   you do" names both.
2. Push to talk, an approved project with a failing test in VS Code: "fix the failing tests", then click into a text
   box in Firefox and say "start dictation", then "approve". Expected: nothing is typed into the box; the job runs its
   tests and says how it went.
3. A model plan of two steps (autopilot, e.g. "find my robotics project and show its python files"): runs as before.

## 6. Decisions

- **D1, the fix job's steps — decided overnight, for Ahmad to confirm.** They go through the runtime too (they are
  steps the job plans), not through `accept`. Their phrases are capabilities, so nothing is lost.
- **D2, the site context — decided overnight, for Ahmad to confirm.** `_run_one` keeps `accept`'s `_note_site` after a
  step, so "open youtube then …" still leaves YouTube as the place for the next spoken words. The other things `accept`
  did around a runtime command (an add-on wait after "Say which add-on to download", the model plan for words the
  runtime did not catch, a fuzzy suggestion) are not done for a step: a planned step that the runtime refuses fails,
  and the task stops there.
- **D3, a step that opens a coding agent — decided overnight, for Ahmad to confirm.** As a step, "open claude code"
  opens it (the runtime's capability) without starting dictation into its box, which `accept` did
  (`ptt.py:653-656`); dictation is started by the person, as a spoken command.

## 7. Compatibility effects

1. A step is never typed, answered as a question, or taken by a site follow-up; it runs as the capability it was
   planned as.
2. The fix job works while dictation is on (its steps no longer go to the field).
3. A step that would have become a page follow-up through the actor (for example words typed into a chat page after
   "open chatgpt") runs as the command it was planned as.

## 8. Implementation (2026-11-17)

As proposed in §2, with D1–D3 as decided overnight.
- `Actor._run_one` (`ptt.py`) calls `Runtime.command` with the step's words for every step, the "run command" ones as
  before, and notes the site it opened (`_note_site`). `Runtime.command` runs the held spec when the words are the
  step's (`run_spec`), else plans the words (the fix job's phrases), and both go through `_begin_step`: the registry
  check, the target binding, `policy.gate`, the approval, the run, the verification and the audit record.
- Nothing else changes: the orchestrator, the runtime and the fix job are as they were.

**Verification** (this batch's test log): the marked tests pass and the pin still passes; the suites that run steps;
the whole suite; ruff, `mypy --strict` and the gate.

**Live checks:** the three of §5 stay MANUAL-PENDING.
