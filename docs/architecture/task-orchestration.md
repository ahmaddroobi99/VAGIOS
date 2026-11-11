# Task orchestration

How one utterance becomes steps, how each step's result is judged, and what
happens on failure, timeout, approval and stop. Everything here runs in the
window's process; there is no scheduler, queue or second agent process.

## From utterance to steps

```mermaid
flowchart TD
  U[utterance] --> S{Actor.accept}
  S -->|stop / pause / mode / approve / reject| C[control handled first]
  S -->|dictation on| D[FieldDictation / Writer]
  S -->|several commands| A[agent.split_steps]
  A -->|each step| S
  S -->|one command| P[runtime.plan -> Task]
  P --> G[policy.gate]
  G -->|allow| R[run in a worker thread with timeout]
  G -->|confirm| W[pending, 15 s]
  W -->|approve| R
  R --> V[verify]
  V --> L[audit record]
```

`agent.split_steps` splits only before a command word, only where the words
before already form a command, and keeps a search's words unless “and” or
“then” follows the topic. If any piece is not a command, nothing is split.
There is no language-model planner; a request that does not decompose into
known commands is not attempted as a plan.

## Step outcomes

Each step's outcome is read from the audit records that step wrote
(`contracts.result_from_records`; the worst record wins):

| Record | Outcome | The several-steps runner |
|---|---|---|
| `verified: true` | SUCCEEDED | goes on |
| `approval: pending` | WAITING | stops and names the steps to say after approving |
| `approval: cancelled` | CANCELLED | “Stopped after N of M steps.” |
| `approval: rejected / expired`, or evidence `dry run`, `read only`, `blocked`, `unknown capability`, bad arguments, `target changed`, `context stale` (the window in use changed before a tier 2 or 3 step ran: “What I saw is out of date; say it again.”) | BLOCKED | stops; names unrun steps |
| evidence `timeout`, `error`, `title unchanged`, `no read-back`, `no read-back after Enter`, `screen unchanged after Enter`; `insert_text` read-back differed | UNKNOWN | stops: “I could not confirm it, so I stopped and will not repeat it.” |
| anything else unverified | FAILED | stops; names unrun steps |
| no record at all | UNKNOWN | stops if steps remain (“I could not check it”) |

Also stopping the run: dictation starting with steps left (later words would
be typed), and the stop token.

## Task states (as built)

```mermaid
stateDiagram-v2
  [*] --> planned
  planned --> awaiting_confirmation: tier 2 or 3
  planned --> preview: dry run
  planned --> blocked: unknown, bad arguments, tier 4, read only
  planned --> running: tier 0 or 1
  awaiting_confirmation --> running: approve / approve submit
  awaiting_confirmation --> rejected: reject, stop, new task
  awaiting_confirmation --> expired: after 15 s
  running --> verified: verify true
  running --> failed: verify false
  running --> cancelled: stop
  verified --> [*]
  failed --> [*]
```

`running` is not a stored status; the step runs inside `Runtime._run`. The
blueprint's `UNKNOWN` and `PARTIALLY_COMPLETED` exist as outcomes
(`contracts.Outcome`) and in spoken replies, not as task statuses.

## Retries

A step is retried only if its capability is idempotent, its retry limit is
above zero, and its reply ends with “did not take focus.” or “did not open.”
(`runtime._can_retry`). `send_message` and `submit_form` are `idempotent=False`
with a retry limit of 0. A timeout or error is UNKNOWN and is never retried.

## Cancellation

`CancelToken` is shared by the runtime, the writer and the dictation engine.
Spoken “stop”, “cancel everything”, the Stop button (`Actor.halt`) and Escape
cancel it. Work checks it between keys and waits; a running subprocess is
killed through its process group. Each new hold gets a fresh token. A
capability that times out also trips the token so its worker stops; the runner
reports that step as UNKNOWN, not as a stop.

## Existing versus proposed

| Blueprint | Today | Status |
|---|---|---|
| Typed task graph (DAG) with dependencies | Ordered list of steps; `plan_problem` refuses a step that needs one not before it, a permission its tier does not give (and acting steps in read-only mode), or no declared verification | Partial |
| Planner proposes, policy validates | Deterministic parser proposes; registry and gate validate | Built without a model |
| Durable checkpoints, resume after restart | `tasks.sqlite3` (schema 3): each step marked running with its spec before it runs, and its checkpoint (outcome, evidence, what it produced) after; resume from the stored specs | Partial (M8.2) |
| Idempotency keys | Single-use approvals; non-idempotent capabilities never retried | Partial |
| Out-of-band emergency stop | Stop button and spoken stop share `halt()`; Escape | Built |
| Per-step evidence typed records | Evidence strings in the audit log; `ActionResult` per step | Partial |
| Bounded plan size | A spoken sentence; no explicit maximum | Partial |
