# I-5: task commands act during dictation

Status: implemented (§8), 2026-11-17, overnight program, SAFETY workstream, branch `aios/safety`; §1–§7 are the
write-up as committed before the fix (`88010fc`). Finding I-5 of
`docs/gios/phase-c/C1_ACTION_REGISTRY.md` §5.3; priority P0, third of the five critical fixes (§9). Ahmad's
requirement: "Ensure dictated content cannot unexpectedly execute commands." Line numbers are those of `0733483`
(`src/` = `main` `4cb28e9`). Decisions taken overnight are marked **decided overnight, for Ahmad to confirm**.

## 1. Old behaviour (facts at `0733483`)

- **Dictation is on** while the field (a text box in a page or an app), the writer (Mousepad) or the page writer is
  drafting. Hands-free, every word said then is admitted without her name, to be typed
  (`handsfree.py:335-337`, `Gate.admit`). Push to talk, every press's words reach the actor.
- **The actor tries its task commands before the words are typed.** `Actor.accept` calls `_task_command`
  (`ptt.py:602`) before the field takes the words (`ptt.py:607`) and before Mousepad and the page do (`ptt.py:706`,
  `713`). `_task_command` (`ptt.py:1230-1248`) answers, in this order:
  - "task history" (and four other phrases): the three newest tasks are said;
  - the supervision phrases (`supervise.Supervisor.handle`): **these stand aside while dictating**
    (`supervise.py:216`, since M8.3), so they are typed;
  - "how far along are you" and "long task …" (`longtask.LongTasks.handle`): progress is said, or a long task
    **starts**;
  - "continue the plan", "resume the plan", "resume the task", "continue the task" and the like: a stopped plan goes
    on (asking only when a step above tier 0 may already have run), or a stored task is offered with a question;
  - "cancel the task", "cancel my task", "drop the task": **the task in hand is cancelled at once**, no question;
  - "fix the failing tests" (and three others): the fix job is offered with a question;
  - "forget my tasks" (and three others): "approve submit" is asked.
  None of these words is typed.
- **Hands-free, from anyone:** a video or a person near the microphone saying "cancel the task" while dictation is on
  cancels the task in hand; "long task …" starts a task. Ahmad's rule of 2026-11-14 is that a cancel needs her name;
  during dictation it does not.
- **A long task started during dictation types its own steps** (I-9, its own write-up): the probe in this batch's test
  log said "long task what windows are open then minimize this window" into a field being dictated into: the reply was
  "Long task, with a budget of 4 steps and 30 minutes. Wrote that. Dictation is on, so I did not run: minimize this
  window.", the field held "What windows are open", and the stored task was completed.
- **Evidence.** The probe above, and the ten marked tests of `tests/test_dictation_commands.py`, which fail on
  `0733483` with what was said instead of typing: for example "'cancel the task' was not typed: said 'Cancelled the
  task what windows are open then minimize this window. Nothing more of it will run.'".

## 2. Proposed behaviour

While dictation is on (field, writer or page, paused or not), the actor's task commands are words to write, as the
supervision phrases already are. `_task_command` returns nothing for them, so the words go on to the field, Mousepad
or the page, exactly as any other dictated words do. To act on a task, end dictation first ("stop dictation"), then say
the task command. The stop words ("stop", "cancel", "stop dictation" …) are unchanged: they act at once.

Fail closed: the rule depends only on whether dictation is on, never on the words' meaning, the name or the mode.

**Unchanged:** the wake-word rules and `handsfree.Gate.admit` (it still admits every word while dictating, to be
typed); every approval sentence; the task commands outside dictation; the supervision phrases (already typed); the
dictation controls (stop, pause and resume writing, scratch, undo, read back, replace the last word, …).

## 3. Affected paths

- Push to talk and hands-free, field, Mousepad and page dictation: the phrases of `ptt._TASK_HISTORY`,
  `ptt._CONTINUE_PLAN`, `ptt._TASK_RESUME`, `ptt._TASK_RESUME_ANY`, `ptt._TASK_CANCEL`, `ptt._FIX_LOOP`,
  `ptt._TASK_FORGET`, `longtask.PROGRESS` and "long task …" (`longtask._START`).
- While Mousepad writing is paused, the writer sends other words to the runtime (`ptt.py:713-718`); a task command
  is no runtime command, so it answers "Writing is paused." instead of acting. Field and page writing that is paused
  keep their own replies.

**Found, not changed (for Ahmad).** Other branches of `Actor.accept` that come before the writer and the page take
these words as commands during Mousepad or page dictation (the field takes its words before them, `ptt.py:607`):
"draft resume" and "save resume draft" (prepare, or write a local file, `ptt.py:611-637`), the form commands
(`forms.handle`, `ptt.py:638`), "open claude code" and the other agent names (`ptt.py:653`), "new email"
(`ptt.py:657`), the hands-free and other spoken settings (`ptt.py:685`), and the brainstorm words. None is a task
command; each is a smaller consequence (a local file, an app opened, a setting, a form step that asks). They are listed
for a decision, not changed here, to keep this fix to the finding.

## 4. Regression tests

`tests/test_dictation_commands.py`, in the safety category. A Firefox field being dictated into
(`tests/test_dictation._firefox`), with a stored task that stopped part way. The ten `GAP` tests are strict expected
failures, as I-1's were; the fix removes the markers.

| Test | Before the fix (`--runxfail`) |
|---|---|
| "cancel the task" is typed and the task is kept | cancelled the task |
| "drop the task", "cancel my task" are typed | cancelled the task |
| "forget my tasks" is typed, nothing asked | asked "approve submit" |
| "resume the task" is typed, nothing asked | offered the task, with a question |
| "continue the plan" is typed | answered "There is no paused plan." |
| "long task …" starts nothing | started a task and typed its first step |
| "fix the failing tests" is typed, nothing asked | answered (offers the job when a project is in view) |
| "task history", "how far along are you" are typed | answered |
| hands-free: the gate admits "cancel the task" as dictation, and it is typed | admitted, then cancelled the task |
| Mousepad and page dictation: "cancel the task" does not cancel | cancelled the task |
| "stop dictation", then "cancel the task" cancels (unmarked) | unchanged |
| ordinary words are typed (unmarked) | unchanged |

Existing tests that pin the rest: `tests/test_supervise.py` (`DictationTests`), `tests/test_dictation.py`
(commands typed, not run, during dictation), `tests/test_task_approvals.py` (cancel outside dictation).

## 5. Live checks (MANUAL-PENDING, need Ahmad)

A regression test is not evidence of live microphone behaviour ("Never assume a regression test is sufficient
evidence of live microphone behavior").

1. Push to talk: start a task of two steps that waits for approval, say "reject"; then open a text box in Firefox and
   say "start dictation", then "cancel the task". Expected: the words "Cancel the task" are typed; "resume the task"
   after "stop dictation" still offers the task.
2. Push to talk, Mousepad: "start dictation", then "long task what windows are open then minimize this window".
   Expected: the words are typed in Mousepad; no task starts ("task history" after "stop dictation" shows none new).
3. Hands-free (only if Ahmad turns it on): while dictating, play a recording that says "cancel the task". Expected:
   typed, the task kept.

## 6. Decisions

- **D1, named task commands during dictation — decided overnight, for Ahmad to confirm.** Typed, with or without her
  name. The actor cannot tell whether her name was said (the gate passes the words after it), and every other named
  command during dictation is typed today too ("Layla, open firefox" while dictating types "open firefox",
  `tests/test_dictation.py`). Alternatives: (b) act only when named: the gate would pass whether the name was said, a
  wake-word interface change; (c) act push to talk, typed hands-free: two behaviours for the same words.
- **D2, scope — decided overnight, for Ahmad to confirm.** The task commands only (the finding); the other branches of
  §3 are listed for a decision, not changed.
- **No approval sentence or wake-word rule changes.**

## 7. Compatibility effects

1. During dictation, a task command is typed. Say "stop dictation" first, then the task command.
2. A long task can no longer be started while dictating, so its steps cannot be typed (the I-9 case of §1).
3. Nothing changes outside dictation.

## 8. Implementation (2026-11-17)

As proposed in §2, with D1 and D2 as decided overnight.
- `Actor._task_command` returns None while the field, the writer or the page is drafting, before any task phrase is
  looked at, so the words go on to the field, Mousepad or the page as dictated words do (`ptt.py`).
- To stay within `ptt.py`'s line budget, "cancel the task" moved unchanged to `longtask.LongTasks.cancel_task`, with
  its set of the actor's task questions (`longtask.TASK_QUESTIONS`). `ptt.py` went from 1,943 lines to 1,882, and its
  budget in `tests/test_size_budget.py` is lowered to that, as the budget's rule says.
- `tests/test_dictation_commands.py`: the markers are removed. One check of the test's own helper was corrected while
  the markers came off: a phrase typed after another is joined to it uncapitalised by the field ("Drop the task cancel
  my task"), so the helper compares without case.

**Verification** (this batch's test log): the ten marked tests pass and the two pins still pass; the suites of
dictation, hands-free, supervision, long tasks, task approvals, the orchestrator, autonomy, the C0.x ratchets and the
size budget; the whole suite; ruff, `mypy --strict` and the gate.

**Live checks:** the three of §5 stay MANUAL-PENDING.

## Addendum (2026-11-18, integration review of fb898c3)

Found by the independent review, both present at `4cb28e9` too; open for Ahmad:

- **Fixed on the branch (e3b6e64):** while Mousepad, page or field writing was *paused*, hands-free admitted every
  word and the actor ran it as a command, so a bystander could act (and approve tier 2) without her name. Paused
  writing now takes only the resume words and stop without her name. Live check: RC1 checklist 1.5.
- **Not changed, for Ahmad with I-2:** "compose a short note about robots", said without her name during Mousepad
  dictation (`ptt.py` compose branch), sends the words to the configured, cloud-first model chain with no question
  and types the reply into the draft. Add it to §3's leftover list; decide it with I-2 (the person's words to the
  chain).
