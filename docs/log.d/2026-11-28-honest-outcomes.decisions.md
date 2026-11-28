# Decisions — honest-outcomes — 2026-11-28

Batch W5-C of the completion run (`state/verification/mission-2026-11-25/plan/WAVES.md`), branch
`fix/honest-outcomes` from `1f8a62e1`. The owner's rule: nothing is reported as done or verified without evidence.
Written before the code, as the section asks: for each item, what the person hears, sees in the task list and finds
in the effect log today, and after the change. A pin moves towards saying less, never towards claiming more.

## H1. A5: "outcome unknown after its time limit" is UNKNOWN, not FAILED

- Today. A step whose worker ran past its time limit, then was refused its notes write (it did its work after the
  limit), returns evidence `outcome unknown after its time limit` (`runtime.py` `_once`). The evidence is not in
  `contracts._UNCONFIRMED`, so `classify` reads the step FAILED. The person hears "That timed out, and it may have
  finished just after; check it before you ask for it again." and then, in a task of several steps, "Once that is
  fixed, say resume the task to try again from step N." The task list shows the step `failed`, the task `failed`
  and resumable from that step; an idempotent tier 0 or 1 step whose words match a passing failure class (a page
  that "did not load") is tried again by the orchestrator's recovery. The late rows a worker writes after its limit
  (`finished after its time limit; not verified`, `ended after its time limit`) read FAILED on the console too.
- After. Every evidence string the runtime writes for "may have happened" is in `_UNCONFIRMED` and reads UNKNOWN:
  `outcome unknown after its time limit` and the two late rows (a worker that finished after its limit did act; one
  that stopped at its own check after its limit may have acted before it). The task says "Step N, <step>: <said> I
  could not confirm it, so I stopped and will not repeat it." (the orchestrator's existing UNKNOWN reply), offers no
  resume as if nothing happened, and nothing is retried. The effect log is unchanged (its ``cancelled`` with
  execution ``unknown`` already reads "unknown").
- Alternatives: a separate list in runtime.py checked by the orchestrator (two places to keep in step: rejected);
  classifying by the word "time limit" (a new phrase could be missed or caught wrongly: rejected).
- The test collects every evidence literal `runtime.py` writes (an AST walk) and requires each to be named in the
  test's table, so a new evidence string fails the test until someone says whether it may have happened.

## H2. A3: keys whose effect cannot be seen are "delivered", not "proved" (design when reached)

- Today. `keyactions.verify_keys` returns True for "<window> is still in front; the effect of the keys is not
  visible to Voice OS" and "another window came to the front after the keys". The runtime records the step
  verified, the task list shows it `verified`, the lamp says Done, the effect log writes `verified`, `proved`,
  verify level `delivered`.
- After (to be settled before its code, in H2a below): the reply, the record and the effect log say the keys were
  delivered and their effect was not seen; nothing verified by an effect check today loses its verification.

## H3. N-tasks-2: a self-reported ok is not written "proved" (design when reached)

- Today. `Gateway.verified` writes verification `proved` for any ok result, whatever the capability's
  `verify_level` (`self_reported`, `delivered`).
- After: only an observed level writes `proved`; the effect log and the task record say a self-reported result was
  reported by the capability. No effect check is added and no ratchet count moves.

## H4. N-tasks-1: a Stop during a step names the step and says it may have acted (design when reached)

- Today. Stop while a step runs is logged by `Runtime._stopped` with no step (`step_id` ""), counted cancelled; the
  orchestrator marks the running step `failed` and says "Stopped after K of N steps."
- After: the record names the step that was running; the reply says, for example, "Stopped during step 2 of 5. It
  may have taken effect." Whether the task can be resumed stays as today unless a reading shows a resume is safe.
