# Decisions — aios-gateway (RFC-01 A1–A5 and C2 audit completeness, GATE-1), 2026-11-18

Branch `feat/aios-gateway` (worktree `.claude/worktrees/aios-gateway`) from `3651fb2`. Each entry: the decision, its
source, the alternatives, the reason. "For Ahmad to confirm" marks a reading of mine.

## Decisions in force (restated, with their source)

1. **Q2: the listen path gets the gateway (BC-5).** Ahmad, 2026-11-14 (RFC-01 Q2). Not this branch's unit: the
   second agent's.
2. **Q3: read-only and dry-run apply to actor questions (BC-1, BC-2).** Ahmad, 2026-11-14. At the base,
   `policy.question_refusal` (F1) already refuses an `EFFECT` question before it is asked in both modes; A6 (second
   agent) moves it behind the gateway and writes E4's failing test first.
3. **Q6: blocked and previewed decisions are recorded (BC-4).** Ahmad, 2026-11-14. The gateway writes `blocked` and
   `previewed` into `state/approvals.jsonl` (keys only added) and `denied` into `state/effects.jsonl`.
4. **Implementation approved, default-deny, one boundary.** Ahmad, 2026-11-18: "approve RFC-01 implementation …
   default-deny … every execution path through the same policy-enforcing boundary". Taken with the RFC's
   recommendations, for him to confirm: **Q1** the split as written (`authz` the leaf contract; `authgate` imports only
   `authz`, `approvals`, `paths`); **Q4** enforcement keys, pointer, typing first (A9, second agent); **Q5** no spoken
   revocation phrase now.
5. **BC-3 follows from BC-1's rule** (forms fill refused before the ask in read-only). At the base it is already so:
   `FormSession._propose` refuses read-only before `_ask_fill` (F1), and `_change` runs only while a fill waits, which
   read-only never asks. A4 therefore changes no spoken line.

## Decisions of this branch

6. **Inventory: 66 paths, not 60** (`docs/aios/GATEWAY_INVENTORY.md`). The table's 60 are all present; six came with
   the AIOS general-OS work (console's browser opener, Studio's and Theater's writers from the command line and from
   the console). Finding F-1: two console GET routes write Voice OS's own state, wider than "It only reads". Not fixed
   here (not RFC-01's scope); for Ahmad.
7. **A1: the mode ratchet names the central rule.** `tests/test_c0_ratchets.py` counts reads of the mode outside
   `voice_os.policy`; A1 moved `policy.gate`'s body to `authz.verdict_for` (RFC-01 §4.1), which `gate` returns, so
   `CENTRAL_RULE = {("authz", "verdict_for")}` is not counted. Alternative: count it and raise the pin to 50 (it would
   read as two new hand-written checks, which they are not). `verdict_for` keeps `gate`'s `stores` keyword (F1 added it
   after the RFC was written).
8. **C2: the effect-event model** (`voice_os.authz` the contract and reader, `voice_os.authgate.EffectLog` the
   writer; schema `aios.effect-event/1`), designed before the gateway that writes it, with Ahmad's extension of
   2026-11-18 (relayed by the coordinator: `verification_failed`, `rollback_failed`, a correlation id, sequence and
   pid, approval and recovery references, the outcomes a reader tells apart, and the duplicate, concurrency,
   crash-recovery, ordering, retention and redaction policies). Choices of mine, for Ahmad to confirm:
   - the correlation id is the gateway's decision id (one per `authorise`), so `requested` already carries it;
   - crash recovery appends `recovered_unknown` events at gateway start (not a separate report), so the log describes
     itself and the next start does not report the same action again; nothing is retried or undone;
   - `rolled_back` / `rollback_failed` are events of the undo's own chain naming the original in `recovers`, written
     only when this process completed an action the undo is declared for (the newest such): `rollback` is declared per
     capability, not per use (`page_control` undoes 19 capabilities and also scrolls), so with no known original
     nothing is claimed;
   - "verification_failed" is an outcome of its own (it is not a failed run: the run returned);
   - only `attempted` is fsync'd (the rule asked for); the rest is appended without one (latency of every step);
   - an action needs its record when it is tier 1 or more or declares any effect; a tier-0 read with no effect is
     never refused for an unhealthy log;
   - rotation at 2,000,000 bytes to `effects.jsonl.1`, one generation;
   - `effects.jsonl` and `effects.jsonl.1` join `policy.AUDIT_SINKS` (both restricted modes write them, as they write
     the other two trails), pinned in `tests/test_c0_ratchets.py` and `tests/test_readonly_strict.py`: a sink the
     owner named on 2026-11-14 for the two trails; this one follows from his C2 approval, **for him to confirm**;
   - redaction: `authgate` may not import `audit` (T7), so the composition roots pass `audit.redact` in; every field
     is also cut to name characters, so a sentence cannot reach the file through a name.
9. **A2: the gateway as built, where it differs from RFC-01's sketch** (for Ahmad to confirm):
   - **Two-step ask for the runtime** (`AuthorisationRequest.ask_now`, `Gateway.ask`). The runtime's verdict must come
     before the target is located, the desktop seen and the preview made (a read-only step is refused before any of
     them, with today's words), but the question is bound to the prepared spec's digest, which exists only after
     them. So `authorise` gives the verdict and, for an ask, `ask` puts the question once the caller has prepared it.
     Forms and the writer ask at once (the default).
   - **A lease covers runtime steps only** (`owner == "runtime"`), as the one call site did; a schedule's step never
     spends one (`unattended`).
   - **`confirm` refuses a question it did not ask** (`gone`): deny by default; the actor's own questions still go
     straight to the broker until A6 and are confirmed there.
   - `ALLOWED_SECONDS = {15, 30}`: the RFC also named 20, which no caller asks (ADR-0001).
   - `Owner` gains `runtime`; `OWNER_CONTRACTS` gives the forms' and the writer's pairs their effects, category and
     reversibility for the events, as the test-held table declares them (the actor's pairs come with A6).
   - The registry's tiers come from the runtime's own table (`Runtime.registry_tier`), so a runtime built with test
     capabilities is judged by them; `authgate` never imports `registry` (T7).
   - Stop goes through the gateway already in A2 (`Actor.halt`: `gateway.stop`, which is `Broker.cancel` and every
     live grant removed), since "stop() refuses every live grant" is A2's acceptance; the line count is unchanged.
   - `Broker.note` (new, public): the gateway's `blocked`, `previewed`, `revoked` and `granted_auto` lines in the
     approvals trail, same fields plus `reason` (BC-4: keys only added).
   - The effect guard: `current()` (read by T6), `require()` for the three modes, `MODE = "off"`, the exemptions of
     RFC §4.6, an `observer` hook for A8. No primitive calls `require` yet.
   - Ratchets: `tests/test_c0_ratchets.py` counts a call of the gateway's changing methods where a broker change was
     (so a site keeps its row when it moves), adds the gateway's nine broker calls (35), and takes `gateway=` as
     handing the actor's broker on; `tests/test_c1_owners.py` names `authgate:Gateway._decide` as an owner-table reader
     and the `authgate` module as the boundary, not a path; T1 (`tests/test_authgate.py`) counts the direct broker
     calls outside the gateway: 25 at A2, listed, to shrink with each unit.
   - `ptt.py` 1,881 → 1,878 lines (the writer's construction on two lines); `tests/test_size_budget.py` lowered to
     1,878 as its rule says.
10. **A3: the runtime through the gateway.** `Runtime._begin_step` asks `Gateway.authorise` where it called
    `policy.gate` (same verdict, `stores` from the `memory` effect), then `Gateway.ask` after the target, the snapshot
    and the preview (a lease, or the question bound to the prepared spec's digest); `Runtime.approve` calls
    `Gateway.confirm` with the tier and digest it computes again, as before; `capability.run` is called only inside
    `Gateway.executing`, in the step's worker (I-A3), and the capability's verify answer is recorded with its level.
    Choices: the grant of a step that may be tried again (idempotent, tier 0–1) has its tries as uses, and lives the
    tries times its time limit plus `GRACE` (30 s); a block for any reason other than read-only says "I cannot do
    that." (no such block existed before), and an unrecordable one says `UNRECORDED`; a step refused at the effect
    (its grant not live) says the runtime's existing "That approval is no longer valid, so I did not run it."
    `policy.gate` has no caller left (the gateway applies `verdict_for`); the C0 gate ratchet is empty and T1's legacy
    list lost the runtime's four sites (21 left). The mode ratchet's one runtime site moved with the block words to
    `Runtime._refused` (48 kept). A worker that ends after its step timed out still writes its end (`completed`,
    `failed` or `cancelled`), never `verified`.
11. **T6, the sentinel** (`tests/gateway_sentinel.py`, used by `tests/conftest.py` over ten runtime suites): every
    `Capability` alive, and every one made during the suite (`dataclasses.replace` included, through
    `__post_init__`), has its `run` wrapped; a call without a grant for its own name at a tier at least its
    `tier_for` fails the test that made it. The suites are matched by file name (pytest imports test files as
    top-level modules: a first version keyed by `tests.<name>` matched nothing, found by the mutation check itself).
12. **A4: the forms through the gateway.** `FormSession` asks `Gateway.authorise` for a fill (`_ask_fill`) and a
    submit (`_arm_submit`) at the point where it decided before, confirms with `Gateway.confirm` (the tier still from
    the owner table), presses the keys of a fill and the submit button only inside `Gateway.executing`, and records
    the read-back of the fields, or of the form after the press, as `verified` / `verification_failed`. The words
    are today's in every mode: the read-only and dry-run sentences come first, then `UNLISTED` (C1.3) for a pair the
    table does not list, which the gateway now refuses (`_propose` and `_change` no longer read the table themselves;
    `tests/test_c1_owners.py`'s readers follow). Choices: the form's target and the fill plan are computed before the
    mode's words (both only read the form already read), so that the read-only refusal and the dry run's preview are
    decisions the gateway records (BC-4: `blocked`, `previewed`); BC-3 needed no change (read-only already refused
    before the ask). The gateway reads the owner table and `OWNER_CONTRACTS` where it decides (`authz.OWNER_TIERS`,
    not a name bound at import), so the one table in force is the one the owners read; a code request takes its
    contract from the table before its `requested` is written. The literal-tier ratchet of `tests/test_c1_owners.py`
    now also checks `Gateway.confirm` and `AuthorisationRequest` calls.
13. **A5: the writer's revision through the gateway.** `Writer.propose_revision` asks `Gateway.authorise` first
    (`ask_now` False: before Mousepad is touched, so an unlisted pair, read-only and a dry run touch nothing, and the
    last two are recorded, BC-4), then `Gateway.ask` once the original and the proposal are known (the question bound to
    the window and both texts, as before); `approve_revision` confirms through the gateway and replaces the draft only
    inside `Gateway.executing`, recording the exact read-back as the verify. Words unchanged. The revision's undo
    (`undo_revision`, I-3's named exception) asks nothing and is not migrated: no unit of RFC-01 names it; A8's observe
    mode will show it. BC-3 and A5's "read-only revision refused before the ask" held already at the base.

## Review round (2026-11-18): the authorisation review (approve with fixes) and the C2 review (request changes)

14. **H1: Stop wins over an effect that has not started.** The gateway counts Stops; a grant is issued only when no
    Stop came since its authorisation or confirm began (`_issue` refuses: `BLOCK stopped`, `Refusal("stopped")`);
    the grants Stop removes are kept (bounded) so a later use is refused as `stopped`, not `forged`; and after the
    durable `attempted`, at the last moment before the body, `executing` looks again: a Stop of the gateway, a
    revocation of the grant's scope, or the caller's own cancel token (`stopped=`) means the body does not run:
    `cancelled` with `reason=stopped`, `execution=not_started`, and `authgate.Stopped`. The callers say their existing
    Stop words: the runtime "Stopped." (it raises `Cancelled`), the submit "Stopped. I have not submitted the form.",
    the writer "Stopped."; the fill, which had no Stop sentence, says the runtime's "Stopped." (a path that did not
    exist: at `3651fb2` a fill never looked at Stop). The reviewer's step 3 (move `token.check()` and `_stopped()` inside
    the `with`) is met by the `stopped=` predicate, which `executing` calls inside, after the record, immediately
    before the body: a `Cancelled` raised by the body itself would be recorded as a cancel part way, which it would not
    be. The token check before `executing` stays, so a step stopped earlier spends nothing and writes nothing.
15. **M1, M2: a registry tier is the runtime's alone; the static tests see the bypass.** `tier_source="registry"` is
    accepted only from owner `runtime` (another owner: `BLOCK source`, a new reason) and is raised to the
    capability's registered tier (`tier_for` never gives less, so no verdict changes today); an AST test pins that
    only `runtime.py` passes it, always as a literal. T1 now also counts `Broker.<method>(` and calls through a name or
    attribute bound to `Broker(...)` or annotated `Broker`; a new test finds every use outside `authgate.py` of the
    gateway's private names (the review's seven, the ones added since, and any new private name of the module). A name
    that another module also defines for its own object (`_asked`, `_live`, `_safe` …) counts only on something that
    is a gateway (named `gateway`/`Gateway`, or bound to `Gateway(...)`/annotated `Gateway`). The reviewer's injection
    (inject `tier=3 - 3` and mint a grant through `_issue`) is held as a source string the tests must flag.
    The reviewer's alternative "inject `tier_for` and let the gateway compute the tier" is not taken: the runtime binds
    and prepares a step's arguments before `tier_for`, so the gateway would compute it on other arguments.
16. **M3: the effect guard asks whether the grant still lives.** The context holds the grant, the kinds it may use
    and a check bound to the gateway, the grant and the Stop count: live only while the `executing` block that set it
    runs (a context copied into a thread holds nothing after it), with no Stop since it began and its scope not
    revoked. `current()` and `require()` both use it. `executing` holds the grant's declared effects by default and
    refuses a wider scope (`denied scope`, nothing spent). A `Refused` raised inside the body is marked `part_way`,
    recorded `failed` with reason `interrupted`, and its callers say a new sentence instead of "I did not run it":
    **BC-8** (reachable only in enforce mode, unit A9): "That stopped part way because its permission ended, so some of
    it may have been done. Check it before you ask again." Its evidence, "permission ended part way", is in
    `contracts._UNCONFIRMED` (an unknown outcome, never tried again); the writer keeps the revision for undo. `EXEMPT`
    is pinned by literal; `require` is tested in off, observe and enforce mode.
17. **The low findings L1–L8 and I2, all fixed (L3 was small).** L1: grants removed by `revoke` and Stop are kept
    (bounded) and refused as `revoked` / `stopped`, not `forged`. L2: `Gateway.release(grant, reason)` ends a grant its
    caller will not use (the runtime's target unavailable, preview not ready, prepared spec, target or desktop
    changed; the forms' form gone, out of focus, changed, no button, Stop before the press) with `denied` (`released`
    or `changed`) when it never ran, and `_issue` sweeps expired grants, writing `denied expired`. L3: "no live grant"
    and "effect log unavailable" join `contracts._NOT_RUN`, so such a step reads BLOCKED. L4: everything in
    `authorise` is inside its `try` (a malformed request is `BLOCK error`). L5: `confirm`'s `capability_now` is
    required, and a tier the caller could not compute is a changed action. L6: `confirm` raises the tier as the
    decision did (to the registered tier), so a raised code tier can be confirmed. L7: a deferred decision is asked
    once (`BLOCK used`) and never after a Stop since it was made (`Decision.generation`, `BLOCK stopped`). L8: the
    gateway's own record (`_Live`) holds a grant's expiry, tier and effects, so changing the token changes nothing,
    and `verified` writes only for a grant whose run this gateway completed (by identity). I2: `revoke` settles a
    waiting question once (`revoked`), before its dropped hook, which then adds nothing.
18. **C2-1: no rollback is inferred.** Entry 8's "the newest completed action the undo is declared for" is withdrawn:
    `Capability.rollback` is per capability, not per use (`page_control` both undoes an opened site and scrolls), so
    "open GitHub" then "scroll down" recorded GitHub as undone. `rolled_back` / `rollback_failed` are now written only
    for a step whose caller names the action it undoes (`AuthorisationRequest.undoes_action`, its correlation id),
    when this gateway completed that action and the action declared this step's capability as its rollback. No caller
    names one yet, so src writes neither event; GATE-2's E7 (the writer's undo) is the first such caller.
19. **C2-2, C2-9: one durable file for every production root, shared under a lock; recovery only for gone writers.**
    The effect log's file no longer follows the broker's trail: the window (`panel`), `voice-os run`
    (`build_actor`, on the real desktop) and `voice-os listen` (`Engine`, for its runtimes; the rest of Q2/BC-5 stays
    GATE-2's) each pass `EffectLog(STATE / "effects.jsonl", redact=audit.redact)`. A log with no file fails every
    durable write (no effect starts, the log is unhealthy); `EffectLog.memory()` is the tests' and the parts' default
    when built alone (an actor, an engine, a runtime, a form, a writer), and an AST test pins that every production
    call passes a file or a gateway and that only those five constructors use `memory()`. The forms' and the writer's
    defaults keep `audit.redact` (imported where they build it: `audit`'s own imports reach them). Writers share
    `effects.jsonl.lock` (`fcntl.flock`, mode 600, a new audit sink) across the size check, the rotation and the
    append. Every event names its writer (`run`: boot id, the process's start time in clock ticks, a nonce of the
    log; schema `aios.effect-event/2`), and recovery marks an unfinished attempt unknown only when that writer is
    gone: another process whose pid no longer runs with that start time in this boot, or a log of this process that
    was closed (`EffectLog.close`), which is how a test stands for a restart. A reused pid is therefore never taken for
    the writer (C2-14). `recover()` reports only the events it wrote (C2-14).
20. **C2-3: each try is an attempt.** `attempt` (from 1) is on every event of one try: its `attempted`, its end, its
    verify and an undo's rollback event; the decision's events carry 0. `authz.outcomes` reads an action by its last
    try, a conflict is two ends (or two verdicts) of one try, and `unfinished` and recovery work per try, so the
    end of a first try never ends a second: a retried launch reads `verified` with no conflict, and a process killed
    in the second try reads `unknown` and is recovered once. Part of schema 2 (with `run`); a line with no attempt
    (schema 1) reads as try 1.
21. **C2-4, C2-5: a torn line loses nothing; work after the time limit reads unknown.** `_append` opens the file
    read-write, and when its last byte is not a newline (half a line left by a short write) starts its own line with
    one; after a short write it ends the half line as best it can; the reader takes every whole event out of a line
    that holds a fragment (`json.JSONDecoder.raw_decode` from each brace). A run whose cancel says it may have acted
    (`runtime.NotesRevoked.may_have_acted`: its work was done after its limit, then its notes write was refused) ends
    `cancelled` with execution `unknown` and reason `after_limit`, read as "unknown" (State UNCONFIRMED). The contract
    now states that a `cancelled` after `attempted` may have partly happened unless its execution is `not_started`.
22. **The C2 mediums.** C2-6: only a synced write heals the log, and while it is unhealthy each request's own
    `requested` is written synced, so a tier-1 action is refused and a tier-2 question is not asked until the disk
    keeps a synced record again. C2-7: `audit.redact` is applied to each value, never to the keys (it took the
    contract key `authorization` for a secret's name and wrote `[redacted]`), and `authz.conforms` refuses an event
    whose closed fields a redaction changed. C2-8: the folder is fsync'd after the file is made and after the
    rotation's rename (`paths.sync_folder`, a public name for the helper `write_private` uses). C2-10: **the digest
    is dropped**, not keyed: nothing reads it (`grant_id` and `approval` already link an event to its question in the
    approvals trail), a keyed digest would need a new key file in `state/` and its own retention, and an unkeyed one
    lets a guessed search, file name or typed text be confirmed offline. The gateway's own lines in the approvals
    trail (`blocked`, `previewed`, `granted_auto`) keep their `digest` key, empty; the broker's existing digests of the
    questions it asks are as before (pre-existing, outside C2, for Ahmad if he wants them keyed too).
23. **The C2 lows.** C2-11: the log's files are opened `O_NOFOLLOW|O_NONBLOCK`, read and written only when a regular
    file of this user (a wider mode is made 600; the lock file too), so a FIFO or a link in their place is refused and
    never waited on. C2-12: a name or id is kept only when it has its field's shape (a capability's name
    `[a-z][a-z0-9_]*`, an id `[0-9a-z]+`, a task or step id, a UTC time) and length, and is otherwise left out whole:
    a sentence is never kept as words joined by underscores. C2-13: the "synced before the body" test asserts the
    order; the redaction test covers `authorization`; edge case 7 is tested both ways with real signals: (a) a step's
    own helper killed by Stop, by its time limit and by an outside SIGKILL (`ChildProcessTests`: cancelled, cancelled,
    failed; never completed or verified; the grant spent; the helper reaped), and (b) a Voice OS-like process
    SIGKILLed inside `executing` and recovered as unknown at the next start (`DurableLogTests`). The (a) tests pass at
    `b804423` too: coverage the review asked for, not a regression. C2-14: a rotation carries forward the attempts with
    no end that only the file it overwrites holds (the same events, read once), so an action keeps its `attempted`
    through any number of rotations; an attempt whose synced record failed gets a `failed` end, not started, as best
    it can; abandoned grants end with `denied` (`release`, entry 17); `recover` reports only what it wrote, and
    writers are named by `run` (entry 19).
24. **Records.** `authgate`'s module docstring and `docs/aios/GATEWAY_INVENTORY.md`'s C2 section state the final
    policies (file, persistence failure, durability, concurrency, ordering, duplicates, crash recovery, retention,
    redaction). Two helpers were renamed as the private-name test found collisions with other modules' own names
    (`_line` in `browse`): a new private name in `authgate` must not be one another module uses.
25. **Review round 2, the blocking item: Stop never waits on the effect log** (the C2 re-check's N1, the auth
    re-check's N3; Ahmad's coordinator, round 2).
    - **Stop is two parts.** `Gateway.stop_now` is in memory only: the Stop count, the live grants, the revoked
      scopes, and what waits dropped with the lease (`Broker.cancel`, whose approvals-trail line is an `O_APPEND`
      write that takes no lock and no fsync, so it stays in this part). The `denied` of each question it drops is kept
      on the gateway and written by `Gateway.write_stopped`, Stop's second part; `Gateway.stop` is both. `Actor.halt`
      now calls `stop_now`, cancels the step's token, ends the coding-agent pipelines and jobs and lets held keys go,
      then forgets its owners' state (page, writer, field, forms, runtime, autopilot, its own question, the
      orchestrator's waiting task), and only then calls `write_stopped`. A caller that raises between the two parts
      leaves its records to the next `authorise`, which writes them first. The listen path (`Engine._dispatch`)
      cancels the step's token before the broker's cancel; the forms' `clear`, the writer's `reject_revision` and the
      runtime's `reject` forget their own state before their question's end is recorded. The listen path's Stop still
      counts no Stop on its runtime's gateway: that is RFC-01 Q2/BC-5, GATE-2's one-gateway engine.
    - **Every wait for the log's locks is bounded.** `EffectLog.write` takes its own lock with a timeout and the
      inter-process `flock` with `LOCK_NB`, retried with short sleeps, both within one `LOCK_WAIT` (0.2 s; a blocking
      `flock` takes no time limit). When it runs out the write fails closed: an `attempted` does not start its effect
      (`UNRECORDED`, as for any attempted record that fails), the log is unhealthy (C2-6's rule), and the event is
      kept back (at most `KEPT`, 256) and written in its order just before the next event that gets the locks. So
      Stop's records reach the file once the lock is free, and until then the log reads unhealthy: nothing is lost
      unseen. A kept event keeps the time it happened (`ts`) and gets its `seq` when it is written, so `seq` still
      follows the file. `seq`, `pid` and `run` are now given as the line is appended, after the redaction (which can
      no longer change a writer's name).
    - **fsync is no longer under the locks (my call, as the coordinator allowed).** The locks guard what needs mutual
      exclusion: the size check, the rotation and the append, micro- to milliseconds. The file's fsync (and the
      folder's, for a new or rotated file) comes after both locks are let go and before `write` returns, on the
      descriptor the line went through: it makes those bytes durable in the file they went into (its inode), whatever
      another writer appended or renamed meanwhile, so "`attempted` is fsync'd before its effect starts" holds as
      before, and no writer, Stop's records among them, waits for another's disk. Holding the lock across fsync made
      every writer of the file wait for the slowest disk write of any of them; with a bounded wait it would have
      turned a slow fsync in one process into refused actions in another.
    - **Changes that follow.** Stop with a fill question waiting now records that question's end as `dropped`
      (Stop's drop, as every other owner's question) rather than `rejected` (the forms' clear used to reject it before
      the gateway's Stop); nothing spoken changes. `ptt.py` is a line shorter, so its budget is 1,877
      (`tests/test_size_budget.py`). The C0 ratchet names the broker's cancel at `Gateway.stop_now` and the actor's
      Stop at `Actor.halt:stop_now` (`stop_now` joins `GATEWAY_CHANGES`); the count stays 36.
26. **Review round 2, the auth items** (the auth re-check at `51d79ae`).
    - **L6, pinned** (blocking there; latent, fails closed). The owners confirm with their table tier's words ("Say
      approve to fill.", `confirm(…, "approve", …)`), so a registered tier above the table's would raise the question
      to words the owner never passes and it would wait unanswerable. Taken as the reviewer's first option, a pin
      (`AuthRecheckTests.test_l6_no_owner_action_is_registered_above_its_table_tier`): every `OWNER_TIERS` action the
      registry also has (`installcap.browser_capabilities()`, the 160) is registered at its table tier or below;
      today only `submit_form`, at 3, its table tier. Raising one now fails that test before it can ship.
    - **M1's pin reads a positional `tier_source` too** (the auth re-check's N5 residual). `registry_sources` now
      reads `tier_source` by keyword to any call, and by position (`AuthorisationRequest`'s fourth field, from
      `dataclasses.fields`) to `AuthorisationRequest(`; a `*` or `**` argument that may carry it reads "?", which the
      pin refuses ("every source is a literal"). No call in `src` passes it so.
    - **N1, the writer's second stage.** A Stop between the writer's decision and its question (a model's rewrite
      takes seconds) is now said **"Stopped."** (evidence `cancelled`, not logged, as the first stage's Stop) instead
      of "I cannot do that."; nothing is asked or touched, as before. **Reply change:** this one case, Stop's existing
      word, the runtime's for the same race.
    - **N2, a `stopped=` check that raises is Stop.** `Gateway.executing` asks it through `_asked_to_stop`: an
      exception is Stop, so the attempt ends `cancelled`, `not_started`, and `Stopped` is raised; before, the
      exception left the attempt with no end ("attempted", then "unknown" at the next start) for an effect that never
      began. No predicate in `src` can raise today (attribute reads).
    - **N4, a step's own time limit during its `attempted` is recorded `timed_out`.** The runtime's predicate answers
      "timed_out" when the step's own token was cancelled and the utterance's was not (its time limit, not Stop), and
      the gateway writes that reason (new in `authz.REASONS`); what is said ("That timed out.") is unchanged.
27. **Review round 2, the C2 lows** (the C2 re-check at `51d79ae`).
    - **N2, two starts at once.** `EffectLog.recover` notes which file it is about to read and how long it is
      (`_end_of`), reads both files as before, and when it finds an attempt to recover takes both locks (within
      `LOCK_WAIT`) and reads the lines written since (`_written_since`, from the start of the line that length fell
      in; both files again after a rotation): an attempt that another start has ended meanwhile is left. Only then
      does it write, under the locks, so two starts over one dead writer's attempt record it once. Reading the whole
      log again under the lock was not taken: it holds the lock for as long as a full read (about 0.2 s at 4 MB, the
      re-check's B8), which other writers would then wait out to their bound. A start that cannot get the locks in
      time records nothing; the next start does.
    - **N3, the scripts.** `scripts/field_check.py` (nine actors and one runtime: the pin found the runtime of its
      menu check, which the re-check did not list) and `scripts/slice_demo.py` (one actor), the scripts that build the
      real `Desktop()`, give their parts `EffectLog(STATE / "effects.jsonl", redact=redact)`, the file the window's and
      `voice-os run`'s go to (one log for field_check's run). The composition-root pin now walks those
      scripts too (any script that calls `Desktop()`), and refuses a part built with none of the keywords it needs or
      with `None` for them (`roots_without_a_log`, which a probe tree checks), and any `EffectLog.memory()` outside the
      parts' own defaults. field_check was not run (live checks are Ahmad's).
    - **N4, shapes.** A test passes every registered capability's name, rollback and verify level, every owner and
      owner pair, and the ids the code makes, through the code that makes them (a stored step run with the
      orchestrator's action id, the gateway's decision, grant and event ids, a question's request id), through
      `authz.effect_event` and finds each kept.
    - **N5, one recovery per log.** `Gateway.__init__` calls `EffectLog.recover_once`: the first gateway of a log in
      a process recovers it, later ones do not (the listen path makes one for each app it opens and they share the
      engine's log). This did not need GATE-2's one-gateway engine. `recover` itself still runs whenever it is called.
    - **N6, the folder sync.** `paths.sync_folder` now raises when the folder cannot be opened or synced (its only
      caller is the effect log; `write_private`'s own folder sync stays best effort), so a write that made the file
      or rotated it fails, and the log is unhealthy, when its folder sync fails.
    - **N7, the lock file.** After taking `flock`, the log checks that its kept descriptor is still the file at the
      path (device and inode, `_same_file`); when the file was removed or replaced it lets go, opens the path again and
      tries again, within the same bound, so writers never lock different files.
    - **N8, writer identity.** The module docstring and `writer_alive` name its limits: a zombie keeps its start time,
      so its attempt waits as "attempted" until it is reaped (conservative); a writer in another PID namespace or a
      sandbox is taken as gone; every writer is this user's.
28. **Correction to entry 16 and the status file: the new part-way sentence (`authgate.PART_WAY`) is BC-12, not
    BC-8.** BC-8 is Ahmad's number for E1, the add-on lookup. The comment above `authgate.PART_WAY` and
    `docs/status.d/aios-gateway.md` now say BC-12; entry 16 stays as it was written, and this entry corrects it.
29. **Known residuals, left as the round-2 brief says, and why each is bounded.**
    - **The auth re-check's N5, its other static variants.** The static tests still miss: a gateway alias with a
      private name another module also defines for itself (`gw = session.gateway; gw._live.clear()`; likewise
      `_asked`, `_revoked`, `_settle`, `_decide`, `_ask`, `_safe`), an unannotated broker parameter (`def f(store,
      t): store.grant(…)`), and dynamic access (`vars(gw)["_live"]`, `object.__getattribute__`). Each needs
      deliberately unusual code that review sees, and the gateway's runtime checks bound what it can do: no tier can
      be lowered (the table and the registry floor are applied inside `_decide`), no grant is live unless `_issue`
      made it (`Grant` and `_Live` are made only in authgate, T3; a grant the gateway did not issue is refused as
      forged), `gw._ask` would skip only L7's ask-once check, `gw._decide` only the `requested` record, and
      `gw._live.clear()` drops grants, which fails closed. The positional `tier_source`, the variant asked for, is
      caught now (entry 26).
    - **The auth re-check's N6 (L8's residual).** The event fields and the revocation check in `_spend` and in
      `executing` read the grant's `scope` and `owner` from the token, which in-process code holding it could change
      with `object.__setattr__` (a capability's run can reach its own through `authgate.current()`). Bounded: only
      code inside Voice OS's own process can do it; the expiry, tier and effects come from the gateway's `_Live`
      record (L8), so the grant can be neither lengthened nor widened; Stop does not read the token (the Stop count,
      and the live table by id), so Stop cannot be evaded; what such a change could do is mislabel the grant's later
      events and pass a revocation check for its own scope, and `revoke` has no caller a spoken phrase reaches (RFC-01
      Q5). Copying `scope` and `owner` into `_Live` would close it; it is a change to every event writer, left for
      the unit that gives `revoke` a caller.
30. **The lock is polled finely (found running the re-checks' own probes against the fixes).** The bounded wait polls
    `flock(LOCK_NB)`, at first every 0.5 ms doubling to 10 ms. Two processes writing as fast as they can (the C2
    re-check's B4: 400 events each, every 10th synced, about 14 rotations) then moved unevenly: a waiter slept through
    the gaps while the other took the lock again and again (longest waits 16 to 26 ms), so one finished first and the
    other's newest events filled both files, and B4's own check (`seqs[0]`) found none of the first left (2 of 4
    runs). Nothing was lost but the oldest events, as rotation keeps the newest: in 15 runs judged without assuming
    the two finish together (`b4_robust.py`), no torn line, no gap, and each writer with none kept had ended before
    the oldest event the files keep. Polling every 0.1 ms, rising by a quarter to at most 2 ms, keeps the longest wait
    near 5 ms or under, and B4 passes in 18 of 21 runs; at `51d79ae` it passed 6 of 6, because each synced write held
    the lock across its fsync and the two moved in lock-step. The C2 re-check's A8 holds the lock for 0.2 s on
    purpose, the bound itself: its waiting write is kept back and lands with that log's next write; with the bound
    above the probe's hold it passes as written.
31. **Review round 3, Stop's first part touches no file** (both re-checks at `d24bb36` passed; the coordinator asked
    for six hardening items before GATE-2; this entry is the first two).
    - **The C2 re-check's R6.** `Gateway.stop_now` still wrote the approvals-trail lines of its drop (`Broker._end`,
      `end_lease`), and the trail's open blocked on a FIFO put in its place. `Broker.cancel` now takes `hold=`: the
      lines go to that list (the broker's history still gets them at once) and the gateway's `write_stopped` writes
      them (`Broker.write_held`), before Stop's `denied` records; a caller that raises between the two parts leaves them
      to the next `authorise`, as the records. The trail's own open is hardened as C2-11 did the effect log's:
      `O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC`, only a regular file of this user is written (a FIFO, a device or a link is
      passed over, never waited on), a wider mode is made 600, and the line goes in one `os.write`; a trail that cannot
      be written is passed over, as before, and `_append` never raises.
    - **The auth re-check's R2-1.** `Actor.halt` now cancels the step's token first, then runs `stop_now` inside a
      `try` whose `finally` ends the coding agents' pipelines and jobs and lets held keys go, so a dropped question's
      hook that raises skips none of them; the exception still goes on up (the owners' state, the records and the
      resets after it are left to the next Stop and the next decision, which writes Stop's records first). Token first
      is as safe for H1 as Stop first (the reviewer's note): a step between its `attempted` and the Stop check sees the
      cancelled token, and the Stop count follows at once. `ptt.py` stays at 1,877 lines (the comment is a line shorter,
      the blank line after the local import is gone).
32. **Review round 3, the effect log's last gaps** (the C2 re-check's R1, R2, R3, R4; the auth re-check's R2-3).
    - **R3, kept events at close and at exit.** `EffectLog.flush` writes the events kept back, synced, within
      `LOCK_WAIT`; `close()` flushes first, and every log of the process is flushed at its normal end
      (`atexit`, a `WeakSet` of the logs). A kill still loses them, as it would an unsynced line; a log whose folder is
      gone is not flushed (nothing to write into, and no folder is made at exit).
    - **R1, the carried copy is synced.** `_append` reports whether a rotation carried open attempts into the new
      file; the write then fsyncs that file before it returns (and a successful sync heals the log, as any synced
      write), since the file it replaced held the attempts' synced copy.
    - **R2 and R2-3, a trace of what the bound dropped: a field, not a marker event.** Past `KEPT` the oldest kept event
      is still dropped, now counted; the first event the log writes after that carries `"lost": N`, the number it
      dropped since its last written event (`authz.LOST`). Why a field and not a marker: a marker needs a new event
      name in the closed set, a lifecycle meaning for the reader and its own ids, while a count is information about
      the writer, as `seq`, `pid` and `run` are; and why not `dropped`: that is already a `reason` value (a question
      Stop or a newer one dropped). The field is the writer's, present on that one event only, and not added to
      `EVENT_FIELDS` (which every event has): a reader that does not know it reads every event and every outcome as
      before, so the schema stays `aios.effect-event/2`. A write that fails puts the kept events back with their
      count (and counts any that the bound pushes out then).
    - **R4, a recovery that could not get the locks has not run.** `EffectLog.recover_once` marks the log recovered
      only when its recovery ran (`_recover` says whether it got the locks); `EffectLog.recovered` tells the gateway,
      whose `authorise` tries again when its start's recovery had not run, so the window, which makes one gateway for
      its life, records a dead writer's attempt as unknown once the lock is free rather than at its next start.

## GATE-2 (2026-11-18): every remaining acting path through the gateway (RFC-01 A6, A7, A7+, Q2, A10; E1–E10)

Each entry below that says "decided overnight" is for Ahmad to confirm, with the alternatives named.

33. **GATE-1's two residuals, fixed first** (the auth re-check's R2-1 residual and the C2 re-check's L-a, both round 3,
    low).
    - **A raising `on_drop` hook no longer skips halt's resets.** `Broker._drop` contains a hook's exception: the drop
      is already ended and recorded, the hook's failure is written to the approvals trail as a line of its own,
      `drop_hook_failed`, with the trail's usual keys and `error`, the exception's class name only (never its message,
      which could hold text), and the drop goes on. So `stop_now` never raises from a hook, and `Actor.halt` runs every
      reset after it: the page, the writer and the field abandoned, the forms cleared, the actor's question and the
      orchestrator's wait dropped, Stop's records written, `phase` idle. The same holds for a question superseded by a
      newer one. Decided overnight, for Ahmad to confirm: the new trail event name (an addition beside BC-4's
      `blocked`, `previewed`, `revoked`, `granted_auto`; keys only added, nothing reads the trail in src). The
      alternative was to record it only in the broker's in-memory history, which leaves no trace after a restart.
    - **The trail is written whole.** `Broker._append` writes the line with `_write_all`, which follows a short write
      with the rest until all of it is written, as the buffered stream before did; a write that fails (or takes none)
      raises there, after ending the half line it left with a newline as best it can, and `_append`'s handler passes
      the trail over as before, so the broker's callers never see a raise (its contract: "this never raises"). The
      next line checks the file's last byte (the trail is opened read-write for that `pread`, still `O_NOFOLLOW`,
      `O_NONBLOCK`, only a regular file of this user) and starts on a line of its own after a torn one, as the effect
      log does (C2-4). The brief's "raise as the old stream did, so the trail's callers see the failure" is read as:
      the write loop raises as the stream did, to `_append`, its caller, which handled the stream's raise the same way;
      the safer reading, since a trail that raised to `Broker.ask` or to Stop would fail an approval or a Stop on a
      full disk. For Ahmad to confirm.
34. **A6: the actor's own questions and the fix job's lease through the gateway** (RFC-01 §4.4's rows for
    `Actor._ask_confirm`, `_answer_confirm` and the lease; inventory rows 21, 24, 26, 35, 38, 39, 41, 43, 56, 57).
    - **Where.** A new module, `voice_os.questions` (`ask`, `refusal`, `answer`), holds the plumbing, so `ptt.py` shrinks
      (1,877 → 1,857 lines; the budget is lowered to 1,857, as `tests/test_size_budget.py` asks). `_ask_confirm`'s
      signature is unchanged, so its eight call sites do not change (C0's `QUESTION_SITES` is as it was).
    - **The decision.** Every actor question is `Gateway.authorise(owner="actor", capability=<its pair>,
      tier=owner_tier(...), tier_source="code", seconds=30.0, ask_now=True, on_drop=…)`: recorded (C2), refused for an
      unlisted pair, a revoked scope, an unhealthy log or a Stop that came first, and asked through the broker as
      before otherwise. `_answer_confirm` hands the words to `Gateway.confirm` (the tier recomputed from the owner
      table, where it passed the asked tier before; the arguments the question was bound to), and the question's action
      runs inside `Gateway.executing(grant, stopped=<the actor's cancel token>)`; `_refuse` and the window's and the
      schedules' `heard` are the gateway's. T1 keeps one direct broker call outside the gateway, the listen path's
      Stop (Q2). C0's ratchet counts `open_lease` and `end_lease` as gateway changes now (`GATEWAY_CHANGES`), and its
      broker-change total is 38 (the gateway's own two lease calls). The owner-table readers are
      `questions:ask` and `questions:answer` in place of `ptt:Actor._ask_confirm` (`READERS`, named here).
    - **Words (BC-1, BC-2).** A restricted mode keeps F1's words (`policy.question_refusal`), which Ahmad approved: the
      gateway blocks (read-only) or previews (dry run) the question, and the actor says the mode's words, the mode
      first as before. An unlisted pair keeps "I cannot do that.". Three refusals that could not happen before are
      said with existing sentences: C2's "I cannot keep a record of actions right now, so I will not act." when no
      record can be kept (C2's approved rule for every decision of tier 1 or more), "Stopped." when Stop came while
      the question was decided, and "I cannot do that." for a revoked scope (no spoken phrase revokes, Q5).
    - **Delegated questions are asked in every mode** (`authz.DELEGATED_PAIRS`: run_plan, resume_plan), as RFC-01 BC-1
      says ("their steps are each gated"); the gateway applies the gate to them as in no restricted mode
      (`authgate._gated`), and a test pins the set to `policy.ACTOR_QUESTIONS`' DELEGATED class. Decided overnight, for
      Ahmad to confirm: a table in the leaf, reviewed like `OWNER_TIERS`; the alternative, the actor passing no mode
      for those two, would let a caller choose its own mode.
    - **The actor's contracts** (`authz.OWNER_CONTRACTS`, for the events and the grant's effect kinds) are what each
      approve does itself: forget_tasks {memory}, persistent-memory, no; create_schedule {schedule}, task-scheduling,
      yes; lease {} (it changes only what may be approved), approval-cancellation, yes; resume_task {memory},
      agent-orchestration, partial; run_plan {} (it hands steps to the runtime), agent-orchestration, partial;
      resume_plan {memory}, agent-orchestration, partial; rewrite_draft {cloud_send}, text-entry-dictation, partial. A
      new pin checks each against the paths that ask with its pair (category equal, effects within theirs). `schedule`
      joins `authz.EffectKind` (RFC-01 §11: the schedule questions produce it) and `task-scheduling` joins
      `OWNER_CATEGORIES`; `CONTRACT_SCHEMA` stays 2 (no field changed). Decided overnight, for Ahmad to confirm: run_plan
      declares no effect of its own (the inventory row lists the plan request's cloud send, which step 4 decides
      separately).
    - **The lease.** `Gateway.open_lease(grant, …)` opens the broker's lease only from the lease question's own spoken
      grant, while that grant's block runs (the job runs inside it), and refuses anything else (`Unauthorised`);
      `Gateway.end_lease` ends it. Stop ends it as before (`Broker.cancel`). The broker's own checks are unchanged.
    - **The callers' own mode checks stay** (`LongTasks.offer_forget`, `ActorSchedules._offer`, `_offer_fix_loop`),
      with their words, before the question: decided overnight, for Ahmad to confirm. Moving them into the gateway's
      decision would need the mode read again anyway (their read-only words come before the dry-run words when both
      are set, while the gate previews first). The gateway refuses the same questions if one of them reaches it in a
      restricted mode (E4's second test).
    - **E4.** Written first: at `34b7061` "forget my tasks" then "approve submit" in read-only mode already deletes
      nothing (F1's own check, as GATE-1 foresaw); the test that the gateway itself refuses and records the question
      there fails at `34b7061` and passes now. T6's sentinel covers the actor's suites now (seven more files).
35. **A7 and A7+: every typing phrase is a gateway decision, and types only under its grant** (inventory rows 2, 3, 4,
    8, 9 for A7; 1, 13, 14, 15, 18, 19, 22, 25 for A7+).
    - **Pairs, each new, tier 1 from the code** (raise-only: none existed): `("field", "dictate_text")` (RFC-01's,
      moved from the test-held table into `authz.OWNER_TIERS`), `("writer", "type_text")`, `("writer", "undo_typing")`,
      `("page", "aim_field")`, `("page", "type_text")`. `Owner` gains `field` and `page`. Their contracts: the field's
      and the page's typing {clipboard, keys, pointer, type} partial; the writer's typing the same, yes; Ctrl+Z and the
      page's aim {keys, pointer}, yes. The other typing paths type through one of them: the window's insert button
      (row 1), compose (22) and the brainstorm notes into Mousepad (15) through the writer's typing pair; the notes on a
      page (15) through the page's; "write … here" (25) through the field's. Decided overnight, for Ahmad to confirm:
      one pair per typing part and action, not one per path (the alternative, a pair per path, would need each caller
      to tell the part who called it, and the effect is the part's).
    - **One decision per phrase** (`voice_os.phrases`): a part marks each method that answers one spoken phrase
      (`@phrase("<action>")`; the field's eleven, the writer's insert and scratch, the page's start, start_on and
      insert) and calls `acting()` before each of its desktop effects (the field's six helpers, the writer's four, the
      page's paste, click, key and focus). The decision is made as the phrase begins, so it is recorded in every mode,
      a restricted mode's refusal too; the phrase's effects run inside its grant (`executing`, the part's cancel token
      as Stop), entered at the first of them; a phrase that acts on nothing gives its grant back (`denied released`);
      a phrase inside another of the same part (replace the field: select all, then type) shares its decision. A
      runtime step that calls the part (send, submit) is under its own step's grant, and the part's `acting()` does
      nothing there.
    - **Words.** Read-only and dry-run keep each part's own lines, which its mode checks say before any typing; a
      content effect (a key, a paste, the clipboard, a click) reached without a grant is refused there and never runs,
      while bringing the part's own window forward, which the writer does before its read-only check, goes on as
      before (`acting(content=False)`). New refusals use existing lines: C2's when no record can be kept, "Stopped.",
      "I cannot do that." for a revoked owner.
    - **Finding F-2, fixed: the page draft had no mode check of its own.** Reached in read-only or dry-run mode (only
      on a desktop that reports no stacking order, `Actor._start_dictation`'s older path, since the actor keeps page
      follow-ups out of restricted modes) it clicked the page's text field and pasted (the restricted-mode test fails
      so at `1a42803`). The gateway refuses it now, with field dictation's own lines: "Read only mode will not type."
      and, for a dry run, "I would write in <site>." (the field's "I would write in <window>."). Not on the approved BC
      list: decided overnight as the safer reading, for Ahmad to confirm.
    - **T4.** `FieldDictation` and `PageDraft` take the actor's gateway (a required keyword, so no private fallback to
      remove in A10); the two scripts that build `FieldDictation` on the real desktop (`field_check`, `vscode_a11y_probe`;
      not run) give it a gateway on the durable log, and the composition-root pin covers both parts now.
    - **Pins changed with it** (named here): `OWNER_TABLE` in tests/test_c1_owners.py and tests/test_authz.py (five
      pairs added), `HELD_PAIRS` empty, `READERS` + `phrases:Phrases.run`, the paths' `asks` for the typing rows and
      `page-type`'s effects + pointer (its typing aims the field first), C0's broker-change total 39.
36. **Q2: the listen path through one gateway (BC-5, approved by Ahmad on 2026-11-14)** (inventory rows 6 and 59).
    - `voice_os.engine.Engine` builds one `Gateway(Broker(trail=approvals_log), registry_tier=…, effects=…)`;
      `voice-os listen` passes `state/approvals.jsonl` and `state/effects.jsonl`, so its questions are in the trail
      the window writes (BC-5's words: "The listen path's approvals are written to state/approvals.jsonl and cancelled
      by its Stop through one gateway"). Every runtime it makes (the add-on runtime, each app-opening one) takes that
      gateway, so C0's `PRIVATE_BROKERS` is empty and T1's legacy list is empty: no direct broker call is left outside
      the gateway. The tier of a registered capability is the asking runtime's table (the add-on runtime's, else the
      browser table, `installcap.browser_capabilities`).
    - Its Stop keeps GATE-1's order: the step's token, `Gateway.stop_now` (in memory), then `write_stopped`.
    - The prototype `Dictator` asks `("engine", "dictate_text")` at tier 1 (a new pair, from the code; `Owner` gains
      `engine`, as RFC-01 §4.2 had it) once per phrase (`voice_os.phrases`, as A7), and types only under its grant; it
      answers in words alone, so a refusal is its sentence (`phrase_refused`). Its read-only words are unchanged.
    - **Finding F-3, fixed:** the engine did not hand its dictator its dry run, so `Engine(dry_run=True)` typed
      ("Hello." at `90808b9`, by a probe). `voice-os listen` takes no `--dry-run`, so no person met it. The dictator
      now gets the engine's dry run, and its typing is refused there ("I would write in the field." from the phrase
      refusal; it may still bring the window forward, as a part may before its own mode check). Not on the approved BC
      list (unreachable from the command line): the safer reading, for Ahmad to confirm.
37. **Step 4: the model requests of I-2 (E2–E6) through the gateway, each on a real, scoped authorisation: the
    person's configured consent** (Ahmad, 2026-11-18: conditionally approved; inventory rows 21 under `autonomy auto`,
    22, 23, the request of 24, and 25).
    - **The policy** (`voice_os.consent.decide`, the one function I-2 can replace): at decision time, from
      config/agent.txt, the consent for one request: its purpose; the concrete route it may reach
      (`llm.route_label`: "local" when nothing leaves, else every cloud model it may reach, bound as I-1's route); the
      kinds of content it sends (`words`, `title`, `screen_text`, `command_output`, `results`, `page_text`, `files`),
      each allowed by its switch (words and titles need none: "Titles are always shared"); and the first kind a switch
      does not let go, if any. `authz.Consent` is made only there (a static test pins it).
    - **The decision.** Each sender's model is wrapped (`consent.Gated`): the free question
      (`("actor", "answer_question")`), compose (`compose_text`), "write … here" (`write_text`), the plan request
      (`plan_request`) and the autopilot's rounds (`autopilot_round`; the autopilot the actor builds holds the gated
      model, so `voice-os run`'s too). Five new pairs at tier 2 from the code (as the same request sent to Claude is,
      I-1's `route_tier`), in `authz.CONSENT_PAIRS`, contracts {cloud_send}. The gateway (`Gateway._consented`) grants
      one only for the policy's Consent that names the request's route and every kind it sends and refuses none;
      `via` "consent", `approval` "consent"; never asked, in every mode. The grant carries the route and the kinds
      (`Grant.route`, `Grant.sends`); the send uses `llm.bound_model` with that route, so it cannot reach a provider
      outside it, and a route that changed since the decision sends nothing (`ROUTE_CHANGED`, I-1's D5; the unused
      grant is released, `denied changed`). The request runs inside `Gateway.executing` with the actor's cancel token as
      Stop. GATE-3 enforces that the provider asked is in the grant's route.
    - **Stop.** `stop_now` removes the live grants, and the tasks whose requests a consent authorised since the last
      Stop are stopped: a stopped task's next request (the autopilot plan's next round; its request carries the plan's
      task id) is refused; a request the person makes after Stop is decided afresh (a new plan has a new id).
    - **Effect log.** Refused while it is unhealthy (C2's rule: tier 2).
    - **Modes.** Sends the configuration authorises go on in every mode, read-only and dry-run included (Ahmad's
      2026-11-14 read-only rule concerns persistent changes; before, the models were only made quiet there). No reply
      changes where a valid consent exists, and nothing new is asked.
    - **BC-11 (conditionally approved): a request with no valid consent fails closed and says why**, after each
      sender's own colon ("The model could not answer: …", "The model wrote nothing: …", the autopilot's "the model
      could not answer: …"). The new words: "config/agent.txt does not let <what> go to cloud models, so I sent
      nothing." (<what>: screen text, command output, search results, page text, project files), and, when Stop came
      between the decision and the send or the request's task was stopped, "it was stopped, so I sent nothing.". The
      others are existing sentences: `ROUTE_CHANGED` ("The cloud models changed since I asked, so I sent nothing. Say
      it again."), C2's `UNRECORDED`, "I cannot do that." for a revoked owner. With "providers local", or no cloud
      model ready for the purpose, the request runs on the local model with nothing sent (a valid consent, route
      "local"), as before. In practice the content check refuses nothing today: the senders already leave out what
      the switches forbid (the autopilot's observation, now `consent.observe`, which also says which kinds it holds).
    - **Moved out of `ptt.py`:** the autopilot's observation (`consent.observe`), so `ptt.py` is 1,827 lines (budget
      lowered). `llm.for_purpose` hands the purpose to a gated model as to a chain.
    - **Open for I-2 (Ahmad's decision), listed here and in the report:** whether to ask every time instead of the
      configured consent; the read-only and dry-run treatment (sends go on in both, as before); the window's kind and
      title in the plan prompt (E5; titles always shared); the autopilot's screen text and command output under their
      switches (E6). Decided overnight, for Ahmad to confirm: the five pair names and their tier 2; the consent as the
      authorisation of a tier-2 send without a question (the brief's "a scoped standing consent the person
      configured"); the content kinds and their switches; refusing a stopped task's later requests by task id.
38. **Step 5, E7: the writer's undo (BC-9, conditionally approved).** "Undo that" after an approved revision needs no
    question only when all four hold:
    1. **identified:** the approved `replace_text` decision is named (the writer keeps its decision id with the
       recovery; the replace's request declares `rollback="restore_text"`, so the gateway records it as completed with
       that rollback), and the undo's C2 `rolled_back` / `rollback_failed` names it in `recovers`;
    2. **target valid:** the same editor window holds exactly the approved revision (read before anything is
       replaced, as before);
    3. **reliable:** the exact original is held, put back and read back exactly; a replacement that fails part way
       keeps the original, puts it on the clipboard and says so, and the undo is recorded `rollback_failed`;
    4. **authorised:** a single-use grant the gateway derives from that decision (`authz.DERIVED_PAIRS`:
       `("writer", "restore_text")`, a new pair at tier 2, the revision's tier, never asked; `via` "undo", `approval`
       the approved decision's id), inside `executing`; one per approved action.
    If 1 or 4 fails (no such approved action, its undo granted once already, a revoked owner) nothing is replaced and
    today's line is said: "That approval is no longer valid. The draft is unchanged." (C2's sentence when no record
    can be kept, "Stopped." after a Stop); if 2 fails, today's "The draft changed. Ask for a new preview; nothing was
    replaced."; with no original held, today's "There is no safe undo." / "There is no revision to undo.". Decided
    overnight, for Ahmad to confirm: refuse safely rather than ask, so no new question exists (the brief allows
    either). **BC-9's new words** (the failure part way only): "The undo did not finish, so the draft may be partly
    changed. The original draft is on the clipboard: paste it into Mousepad." and, when the clipboard cannot be set,
    "The undo did not finish, so the draft may be partly changed, and I could not put the original on the clipboard.
    Check Mousepad before retrying." (the person's earlier clipboard is replaced then, the price of keeping the
    original reachable; for Ahmad to confirm). The inventory's exception row is rewritten to say this.
39. **Step 5, E8: cancel all schedules (BC-10, Ahmad: "Require confirmation").**
    - `("actor", "cancel_schedules")`, a new pair at the tier of `create_schedule` (2), an actor question classed
      EFFECT in `policy.ACTOR_QUESTIONS`: "cancel all reminders" (or any words that cancel them all) asks first.
      **BC-10's question:** "That cancels <n> schedule(s): schedule <id>, <its spoken name and next time>; … (the first
      three); and <m> more. Say approve to cancel them, or reject." (one schedule: "… Say approve to cancel it, or
      reject."). Read-only and dry-run keep `_cancel`'s own words, before anything ("Read only mode will not cancel
      schedules.", "This is a dry run, so I cancelled no schedule."), and the gateway refuses the question there too
      (F1's words, BC-1/BC-2) if it is reached.
    - After "approve", inside the question's grant: the schedules asked about that are still kept are removed in one
      write of the file, which is atomic (`paths.write_private`: a temporary file, fsync, rename, folder sync; the
      in-memory list is put back on failure), so the store is never half-written; a failed write changes nothing and
      says today's "I could not change the schedules: <why>." Each schedule gets its own audit row (`cancel_schedule`,
      `{"schedule": <id>, "decision": <the question's correlation id>}`, approval "spoken"). A schedule gone since the
      question is said, never counted: "Cancelled 3 of 4 schedules; I could not cancel schedule 2: it was no longer
      kept." (BC-10's report words). The in-memory timers go with them only after approve.
    - **One named schedule stays unasked but is a gateway decision of its own:** `("actor", "cancel_schedule")`, a
      new pair at tier 1 (the audit's own `cancel_schedule` tier), recorded, the cancel inside its grant; its replies
      are unchanged. The coordinator's reading of Ahmad's "bulk" rule, for him to confirm. The schedule-cancel
      exception row goes (it asks now).
40. **Step 6, E1: the add-on lookup at planning (BC-8, approved by Ahmad on 2026-11-18)** (inventory row 20).
    - The browser planner's lookup (`amo.choose` → `amo.search` → `urlopen`) is a gateway decision of the runtime that
      plans with it before any request leaves: `Runtime._addon_lookup`, `("runtime", "addon_lookup")`, a new pair at
      tier 1 from the code, contract {network}, search-information, partial. The planner holds the hook
      (`installcap._Planner.lookup`), which the runtime sets when it is given the planner; a planner no runtime holds
      looks up as before (none in src).
    - **Read-only** refuses before any network access, with the install step's own form of words for the add-on asked
      for: "Read only mode will not install <the words asked>." (before, the lookup ran and the install step was then
      refused with "Read only mode will not install <the store's name>.": the name now is the person's words, since no
      lookup is made; BC-8's words). **A dry run** previews and sends nothing: "I would look up <the words> in the
      add-on store, then ask before installing it." (the brief's words). **Ordinary mode** looks it up inside the
      grant, the replies unchanged; no record possible: C2's sentence, nothing looked up.
41. **Step 7, E9 and E10: removed, and the install shown unbypassable** (Ahmad: "dormant code is not automatically
    safe").
    - E9: `ExtensionInstaller.install(query)` (an add-on looked up and installed with no question and none of
      `installcap._install`'s checks; no caller) is removed. `install_addon` is called only from `installcap` (an AST
      test of its callers), and now refuses (`Unauthorised`) unless the running block holds the grant of the approved
      tier-3 `install_extension` step, before anything is opened, the guard being off: the small explicit check the
      brief allows; GATE-3 generalises it.
    - E10: `stt._download_with_python` (a model download with no caller) is removed with its `urllib` and `zipfile`
      use; `ensure_model` refuses ("Model download requires explicit approval"), and an AST test pins that `stt`
      imports no network module and that neither removed function comes back (`tests/test_readiness.py` asserts the
      refusal).
42. **Step 8, the non-effect proofs.** M7: an AST test that no module of the package imports `devgate`, `devgit` or
    `devlogs` (product entry points included); only the developer's `scripts/gate.py` reaches them. M1: binding a step
    (`start_agent_job`, `start_agent_pipeline`, move, organise, rename, set and undo a desktop setting) with the
    process and file primitives patched, in a temporary home with the state folder pointed there: no file written
    outside the state folder, and every process started a read-only probe. Partial, decided overnight: the steps are
    planned from spoken words by a bare runtime (`Runtime.spec_for`); set_os_setting binds there, the file binders
    found no plan for those words in the temporary home, and the bare runtime refuses the agent-job phrases, so
    those binders are covered by reading (the sink inventory §3) and by GATE-3's A8 measurement, not by this test.
43. **Step 9, C2 for the migrated paths, child processes and concurrency.** Each kind of path GATE-2 migrated has at
    least the three tests the brief asks (an allowed run whose events share one `correlation_id`; a read-only or
    revoked refusal recorded with no effect; an `attempted` that cannot be written, so nothing starts): the actor
    question and the lease (`test_actor_gateway`), the field phrase and the typing pairs (`test_typing_gateway`), the
    listen path (`test_listen_gateway`), the consented model request (`test_cloud_consent`), the undo and the
    schedule cancels (`test_undo_cancel_gateway`), the add-on lookup (`test_addon_lookup_gateway`). Child processes:
    none of these paths starts one of its own (the fix job's leased steps are runtime steps, whose children GATE-1's
    `ChildProcessTests` cover: Stop, the time limit and SIGKILL end `cancelled` or `failed`, the grant is not used
    again, the child is reaped). Concurrency (`test_gateway_concurrency`): six threads running runtime steps, field
    phrases and autopilot rounds at once on one gateway and one file log never cross a `correlation_id`, `seq` rises
    by one per line and no line is lost; an autopilot round on a thread started with `contextvars.copy_context` carries
    its plan's task and holds its grant only while it asks; two processes appending 300 events each to one
    `effects.jsonl` leave 600 whole lines, and the reader reads both, each writer's `seq` 1..300.
44. **Step 10, A10: no part makes a private broker or a memory log of its own.** `Runtime`, `FormSession` and `Writer`
    take the composition root's gateway as a required keyword (their `approvals=` and the runtime's `effects=` are
    gone with the fallbacks that used them); `Actor` and `Engine` take the effect log as a required keyword (the
    actor's and the engine's `EffectLog.memory()` defaults are gone). Every production root already passed them (the
    window, `voice-os run`, `voice-os listen`, the real-desktop scripts); the scripts on fakes (`perf_probe`,
    `voice_conditions`, `slice_demo`) pass a memory log now. The tests build their gateways in one place,
    `tests/gateways.py` (`memory_gateway()`, `memory_log()`), the tests' own composition root; every construction in
    the tests was rewritten by an AST script to pass one (a `Runtime` or `FormSession` given `effects=`/`approvals=`
    gets them inside its `memory_gateway(...)`). A gateway made with no registry table (only the tests') takes that of
    the runtime it is given to (`Gateway.registry_given`); every production root gives one. T1's legacy list and C0's
    `PRIVATE_BROKERS` were already empty (A6, Q2); C0's `BROKERS_MADE` is now the two composition roots that make the
    one broker (the actor, the engine). `READERS` is unchanged by A10 (no part reads the owner table where a
    fallback was). The composition-root pin's keywords: `Runtime` needs `gateway` only now.
45. **Step 11, the inventory.** `docs/aios/GATEWAY_INVENTORY.md`: rows 35, 63 and 65 name `Autopilot.continue_plan`,
    `Studio.analyze` and `Memories.delete` (63 and 65 in both of their tables); row 27 names the bridge listener on
    127.0.0.1:47863 (the person's `voice-os bridge on`); each row GATE-2 migrated says in its unit column what it is
    now; a closing section says what GATE-2 migrated. Each row's disposition is in the report (`gate2.md` §4).
46. **The open timing failure, found and fixed in the test (the coordinator, verifying GATE-2).**
    - **The cause.** `test_the_refusal_to_start_it_again_expires` left 50 ms of slack on each side of the step's
      start. The runtime refuses a timed-out read for ten times its limit from the moment its worker started
      (`Runtime._once`: `started + max(OVERDUE_FACTOR * limit, limit + 0.4)`), and reports the time-out at least the
      limit plus its 0.4 s wait after that start: with the test's 0.05 s limit, 0.5 s of refusal and 0.45 s before the
      report. After `tests/test_authgate.py` is imported, the collector tracks about 1.07 M objects, since that module
      keeps the parsed trees of every source and script at module level; one collection then takes about 140 ms.
      - Before the worker's start (the whole suite's failure, reproduced with `tests/test_cloud_consent.py` before
        it): the refusal was still on at the test's fixed 0.55 s.
      - After the start (seen in the coordinator's first fix, which measured from the report): the refusal was over
        before the second ask.
    - **Not a product defect.** The refusal is measured from the worker's start, as meant; the product process holds
      no such trees, and real limits are seconds, not 0.05 s.
    - **The change.** A 0.1 s limit and a 2 s worker. The test measures from the moment the first step is reported
      timed out: that comes at least 0.5 s after the worker's start, so the refusal is over at most 0.5 s later, and
      at the second ask it still has up to 0.5 s left unless a pause of about that length came between. The test now
      also asserts that the first worker has not finished when the step runs again, so it runs because the refusal
      ended, not because the worker did. The spoken line ("… say it again in 1 second.") is unchanged.
    - **The sibling.** `test_a_tier_2_step_is_refused_until_its_late_worker_ends` had 0.15 s of slack before its
      worker ended; its worker now runs 2 s instead of 1.2 s.
    - **Still caught:** a refusal longer than ten times the limit from the worker's start; one measured from the
      report instead of the start; one that never expires for a read; a tier-2 step started while its worker lives.
    - **Alternatives:** freezing the collector's heap after collection (`gc.freeze()` in `conftest.py`), or parsing
      the trees in `test_authgate` lazily. Both change the whole run for two tests' slack. Left as a low item: the
      module's 1.04 M objects make every collection in the whole suite slower.

## GATE-2 fix round 1 (2026-11-18): the consent, authorisation and C2 reviews' findings

47. **Consent H-1: the autopilot's requests carried earlier replies of kinds their grant did not declare; entry 37 is
    corrected.** Entry 37 said "In practice the content check refuses nothing today: the senders already leave out what
    the switches forbid". That was wrong: every round's spoken reply went into the next plan, check, replan and decide
    requests (autopilot.py `_progress`, `_replan`, `_check_outcome`, `_decide`), unfiltered, under a grant declaring
    only words and titles: page text with `cloud_page_text no`, screen text (the shipped default `cloud_screen_text no`),
    command output, folder and choice lists. The fix:
    - every capability says what its reply may reveal (`consent.REPLY_KINDS`: screen text, page text, command output,
      search results, lists of files, folders and choices, project files; a capability it does not name counts as
      every kind, and a pin keeps all 160 registered and pack capabilities named);
    - each round's reply is kept with its kinds (`consent.run_round`, from the round's audit records; the observation's
      content lines too, `consent.observe`), what the person hears unchanged;
    - each autopilot request declares what its prompt really carries (any four words in a row of a kept text), and on
      a cloud route a kept text a switch keeps here is replaced by "[checked on this computer; the details stay
      private]" (never spoken); a text that could not be taken out whole is declared, so the gateway refuses it with
      BC-11. `AUTONOMY.md` and `gate2.md` §7 are corrected. Decided overnight, for Ahmad to confirm: the table's
      classes (read in the code by each capability's reply, the uncertain ones as revealing), the placeholder's words.
48. **Consent H-2: Stop ends every send while it goes.** A consented send's bound chain now carries the actor's cancel
    token (`ModelChain.within(0, token)`), which `ModelChain.ask` checks before each provider and `CloudModel` before
    each of its models (the next model on 402, 404, 429 or 503) and before the reasoning retry; an answer that comes
    after Stop is not used. The reply is "Stopped." (the free question, compose and "write here" say it bare,
    `consent.unanswered`, `wrote_nothing`), and the action reads `cancelled`. The routed and I-1 runtime sends that
    lacked it are bounded by their step's token too (`within_step`: explain_architecture, describe_screen,
    explain_file, explain_failures, the summaries, the choice and folder finders), and the draft rewrite by the actor's
    token. `ptt.py` is 1,822 lines after H-1 (budget lowered).
49. **Consent H-3 (with L-2, L-4, I-3 and I-5): `config/agent.txt` is read when each request is decided.** The chain is
    still built at start, but which of its members a request may reach is decided from the file as it reads then
    (`llm._members` → `llm.listed`): a cloud member only while the `providers` line lists its provider, and the
    purpose's `route` line too when it has one (the `code` line for `change` without one). `route_label`, `routed`
    and `bound_model` all go through it, so the consent's route, the routed capabilities' bound route and the send
    agree. "providers local" and "route <purpose> local" put the next request on the local model, and nothing leaves;
    a request decided before the edit whose provider has gone sends nothing (its route no longer matches:
    `ROUTE_CHANGED`, recorded `denied changed`). Narrowing only: a provider added while Voice OS runs waits for a
    restart (the chain is built at start); `AUTONOMY.md` says so. The routed file capabilities read `cloud_files`
    when they are bound, as describe_screen reads `cloud_screen_text` (with `no` they bind route local).
    - **L-2.** `load_settings` fails closed where the file is consent: a cloud switch with a value that is not yes,
      no, true, false, on or off (or no value) reads `no`; a bare `providers` line reads `local`; a file that cannot
      be read is `report.CLOSED` (nothing leaves). Decided overnight, for Ahmad to confirm: a missing file still keeps
      the documented defaults (page text, command output and project files may go, every provider). No warning line
      was added; the start-up lines already print what each switch reads.
    - **L-4.** "ask claude to explain the architecture" follows `cloud_files`: with `no` its binder says BC-11's words
      before `approve` is asked, and the handler checks again when it runs. Words: "config/agent.txt does not let
      project files go to cloud models, so I sent nothing." (BC-11's sentence with the kind's spoken name.)
    - **I-3.** `ModelManager.choose` never picks an Ollama model served from ollama.com (a name ending `-cloud` or
      `:cloud`, or a remote host in `/api/tags`); configured or not, the local route falls to a model run here, or
      none. The reasons it says are the existing ones.
    - **I-5.** With nothing ready where the file lets a request go, `Gated.ready` says "no local model is set up." (the
      words the senders already use when no model is set up), so the free question says "No command does that, and
      answering questions needs a language model: no local model is set up." and compose "Writing that needs a
      language model: no local model is set up."; a request that finds nothing at the send records `denied
      released`, not `changed`.
50. **Consent M-1: the gateway accepts no consent it did not compute; with it, consent L-5 (the C2 review's M4).**
    - **Computed by the gateway, accepted by identity, once.** `Gateway(…, consent_policy=)` takes the policy from its
      composition root (the actor's: `consent.decide`; the tests' `memory_gateway` gives the same); `Gateway.consent`
      runs it and keeps what it made; `_consented` grants only for a consent that is one of those, by identity, and
      spends it. A consent made by an alias import, `dataclasses.replace`, `getattr` on `authz`, the type of a real
      one, or the policy called directly is refused `no_consent`, in ordinary, read-only and dry-run mode alike; so is
      the gateway's own used a second time. A gateway given no policy (the listen path's, which makes no model
      request) authorises none.
    - **The pin, widened.** No module but `authz`, `authgate` and `consent` names `Consent`; none but `authgate`
      touches `_consents` or `_consent_policy`; no `replace`, `copy` or `deepcopy` of a consent and no computed
      `getattr` on `authz` anywhere in `src`.
    - **A model asked directly.** Nothing at the send checks a grant yet (`authgate.MODE` is off; out of scope). Until
      GATE-3's guard adds `require("cloud_send")` in `CloudModel._ask_model` and `Assistant.ask`, which closes it, a
      new pin lists every `.ask(` on a model by module and function (20 places) with what decides it: the consent
      (`Gated`), a routed step's tier, approve and bound route, an I-1 send's binder, or the chain inside a decided
      send. A new place fails the pin until it is decided and listed.
    - **L-5.** The task of a consented request is noted under the same lock that checks the Stop count: a Stop that
      came while its grant was issued or recorded stops the task (and one that came before the grant does too), so
      the plan's next round is refused even with a fresh token (the reviewer's P9).
51. **E7 (the auth review's M-2, L-4 and L-5; the C2 review's H1, M3 and L4): the undo names the revision it restores,
    and the original stays recoverable.**
    - **One record of what is restored and what is named.** The approved `replace_text` decision is kept on the
      `Revision` held as `recovery` (`Revision.decision_id`), set wherever `recovery` is set: after the paste, verified
      or not, and on the part-way path. The undo names `revision.decision_id`, so after a second revision whose
      read-back differed it derives from that one: the grant's `approval` and the `rolled_back`'s `recovers` are the
      second decision, and the first stays `verified`. `recovered_from` is gone; `abandon()`, which Stop runs, clears
      the revision and its decision together, so nothing is derived after Stop from an approval made before it.
    - **Only from the writer's own replacement.** `authz.DERIVED_FROM` names the approved action each derived undo may
      come from (`("writer", "restore_text")` from `("writer", "replace_text")`); the gateway's completed actions now
      keep their owner, and `_derived` refuses (`changed`) any other.
    - **Spent when the draft starts to change (M3).** The derivation is reserved under the lock that checks it (L-5,
      L4: two undos decided at once get one grant), spent (`Gateway.spend`) just before the undo's paste, and given back
      (`Gateway.give_back`) when the undo ended without changing anything: the editor gone or not in focus, the draft
      changed since, `attempted` not recordable, or Stop before it started. "undo last action" then works again.
    - **Spent without a restore.** An undo whose paste began and did not finish puts the original on the clipboard and
      says BC-9's sentence; asked again, it says that sentence again instead of "The draft is unchanged." (L-4).
    - **P1b, decided overnight, for Ahmad to confirm: run.** The undo of a replacement whose read-back differed runs
      under a grant derived from that replacement and says "Restored the original draft.", as before GATE-2 (at
      `b9c1201`); at `2701eee` it was refused. No new words. Left open: after a replacement the effect guard ended
      part way (A9; unreachable while `authgate.MODE` is off) the replacement never completed, so no undo can be
      derived from it and the undo is refused; GATE-3's guard work should give it a scoped question.
52. **E8 (the auth review's M-4, L-2 and L-3; the C2 review's L7, and its M1 for E8): every schedule asked about is
    recorded with its outcome, and the decision's record says what was proved.**
    - **One row per schedule asked about**, naming the decision whose grant it ran in, with its own outcome:
      "Cancelled." (verified by reading the file back), "It was not cancelled." (the atomic write failed or was not
      read back) or "It was no longer kept." The single named cancel writes its row the same way (with its own
      decision; its approval stays `not_required`).
    - **The result goes to the gateway.** A question's action may return `questions.Outcome(said, verified, level)`;
      `questions.answer` then reports it (`Gateway.verified`) after the action's block, so the bulk cancel's record ends
      `verified` or `verification_failed` (a failed write, or nothing left to cancel), never at a bare `completed`. The
      single cancel does the same in `_decided`.
    - **L-3.** With every schedule asked about gone, the reply is BC-10's own form with k = 0 and the right number:
      "Cancelled 0 of 2 schedules; I could not cancel schedule 1, 2: they were no longer kept." (it was "I could not
      cancel schedule 1, 2: it was no longer kept.", which no BC lists).
    - **L-2: the timers are named, and only those are cancelled.** Chosen over leaving the timers out, so "cancel all
      reminders" still ends them: the question adds ", and <k> timer or reminder" ("timers and reminders" for more than
      one; the nouns the cancel reply already uses) and says "them"; its arguments carry the timers' numbers, and the
      approve cancels only those that still wait (`Reminders.cancel_these`), with the existing reply ("Cancelled 1 timer
      or reminder."). A timer set after the question is not cancelled. New words, a BC-10 variant decided overnight,
      for Ahmad to confirm: "That cancels <n> schedules: schedule <id>, <name and time>; …, and <k> timer or reminder.
      Say approve to cancel them, or reject."
53. **The C2 review's M1: GATE-2's paths end with what they proved, and one Stop ended reads `cancelled`.**
    - **Phrases.** `Phrases.run` reports a part's `WriteResult` to the gateway after the phrase's block, when the
      phrase acted: `verified` or `verification_failed`, at the result's level (`WriteResult.level`: "effect" where the
      text is read back; "delivered" for the page draft, which cannot read the page back). A paste that did not land
      now reads `verification_failed`, not `completed`.
    - **Stop.** A phrase or an actor question's action that returns after its part's (the actor's) cancel token was
      cancelled raised `cancel.Ended` inside its grant's block, so the gateway records `cancelled`; its result is still
      what is said ("Stopped.", the job's last words). The fix job stopped part way, and a phrase Stop ended while its
      paste ran, now read `cancelled`.
    - **E8** reports through `questions.Outcome` (entry 52); the dictator's phrases return words only and keep
      `completed` until M2's helpers can fail them (entry 54). No spoken word changed.
54. **The C2 review's M2 and L6: the typing paths' helper processes are tracked, time-limited and fail the call;
    entry 43 is corrected.** Entry 43 said "Child processes: none of these paths starts one of its own". That was
    wrong: the field phrases, the writer's typing, replacement and undo, the page draft and the listen dictator run
    `xdotool` and `xclip` through the desktop layer. Now:
    - **Tracked by the part's token.** A phrase sets `cancel.tracking(part.cancel)` while it runs (the writer's
      replacement and undo too); inside it `Desktop._run` starts each helper in a session of its own, tracked by that
      token, so Stop ends its process group (`CancelToken.cancel`: SIGTERM, then SIGKILL after 0.3 s) and the call raises
      `Cancelled`; the phrase records `cancelled` and says "Stopped.".
    - **A time limit.** `HELPER_SECONDS` (5 s) for a key or a window query, `CLIPBOARD_SECONDS` (2 s) for the clipboard
      reads and writes, and for `xdotool type` twice the time its delay asks for plus 2 s (`typing_seconds`). Past it,
      the helper's group is ended (`cancel.end_group`) and waited for.
    - **A helper that does not finish fails the call.** Past its time, or killed from outside, it raises `HelperFailed`
      (an `OSError`); `type_text` also fails on any exit that is not 0. The field, the writer and the page already turn
      a failed paste into their own failure words ("That did not land in Firefox.", "The editor is not in focus."), so
      the phrase reads `verification_failed`; the dictator, which did not catch it, records `failed` and says "That did
      not land in the field." (new words, the field's own sentence with the default place; decided overnight, for
      Ahmad to confirm). Outside a phrase (a runtime step, a window query) a helper past its time reads as an exit that
      is not 0, as a failed one did.
    - **L6.** The page draft takes the actor's token (`PageDraft(cancel=)`, `Actor.use_cancel`); the listen dictator
      has its engine's (`Engine` makes it; "stop" cancels it and the next phrase gets a fresh one). The listen loop
      stays sequential, so a spoken Stop still cannot reach a phrase while it types; the time limit does.
    - **Tests** (`test_typing_gateway.HelperTests`): on each of the four paths, Stop, the time limit and SIGKILL end a
      real stand-in helper (`sleep 30`) early, it is reaped, the phrase records `cancelled` or a failure (never
      `completed`), and its grant cannot be used again. Test fakes that replace `Desktop._run` take its time limit.
      The listings in `test_typing_gateway` and `test_gateway_concurrency` are corrected, and `gate2.md` §8 in the
      report's corrections.
55. **The auth review's M-1 and the C2 review's L2: a refused phrase brings no window forward.** `Phrases.acting`
    no longer takes `content=False`: without a grant, bringing the part's window forward is refused like its keys and
    pastes (Unauthorised), in a restricted mode, for a revoked owner, when the record cannot be kept, after Stop, and
    for a pair the table does not list. The four callers (`Writer._lock`, `PageDraft._still`, `FieldDictation._focus`,
    `Dictator._focus`) call `acting()`. The words come from `phrases.refusal`, which already gives today's sentences for
    each reason ("Read only mode will not type.", "I would write in <place>.", C2's, Stop's, "I cannot do that."), so
    no spoken line changes; a refused phrase's reply is no longer logged as the part's own result (`log=False`, as every
    gateway refusal of a phrase was). `test_listen_gateway`'s tolerance ("a dry run may bring the window forward first")
    is removed, and the inventory's §5 says the claim now holds for these rows.
56. **The auth review's M-3: the gateway decides the refusals the callers' own mode checks say first.** Entry 34 kept
    the callers' checks first, for Ahmad to confirm; that left E4's acceptance ("the gateway records the refusal")
    unmet on the real path. Now each such check still answers with its own words, but only after the gateway decided
    the question it would have asked (`questions.refused`: `requested`, then `denied read_only` or `dry_run`; nothing
    asked, any grant given up): "forget my tasks" (`forget_tasks`), a schedule's create (`create_schedule`), "cancel
    all reminders" (`cancel_schedules`) and "cancel schedule N" (`cancel_schedule`), and the fix job's lease (`lease`,
    `autofix.restricted`). `Runtime.spec_for`'s read-only refusal of a planned phrase is decided as a runtime request
    the same way. The ratchets: two new gateway sites (`questions:refused`, `Runtime.spec_for`; 45 in all), no new mode
    read. Words: unchanged, except E8's dry run of "cancel all", which now says what approve would cancel: "This is a
    dry run, so I cancelled no schedule. It would cancel <n> schedules: schedule <id>, <name and time>; …; and <m>
    more." (a BC-10 variant; with timers waiting, ", and <k> timer or reminder"); decided overnight, for Ahmad to
    confirm.
57. **The C2 review's test-quality findings (M5, M6, M7, I1, I2); entry 42 is corrected.**
    - **Entry 42 corrected (M7).** It said "set_os_setting binds there": `Runtime.spec_for` binds only routed and
      sending capabilities, so none of the seven binders ran in that test, and its only positive assertion could not
      fail. `test_non_effects.BindTests` now calls each binder as the runtime does before a step's question
      (`capability.bind(arguments, runtime)`, `Runtime._bind`'s call) with the arguments its phrase's plan gives
      (phrases that plan to each of the seven), asserts each ran and raised nothing, and records `os.open`,
      `os.replace`, `os.rename`, `shutil`'s moves, copies and removals and every `paths.write_private` beside `open` and
      `Path.write_*`. Sink item M1 is now demonstrated for the seven binders (`gate2.md` §5 is corrected in the report).
    - **M5.** `StopOrderMarkerTests` assert Stop's order with markers instead of a time bound: every safety action
      (the token, the jobs, the keys; the listen path's step token) is marked before the first record write (the
      effect log's `write`, the trail's `_append`).
    - **M6.** The thread test's bodies overlap (2 ms each) and it asserts each action's exact sequence (requested,
      authorized, attempted, completed) and one grant per action. The `copy_context` test and a new P8-shaped test use
      the autopilot's own task (`autopilot.last`), not a patched `consent._task`. Decided overnight, recorded: no
      production path runs a round on a thread of its own (the consent review's I-4), so the task id stays where the
      round reads it, the autopilot's last session; a round that ever runs on its own thread should carry it in a
      `ContextVar`.
    - **I1.** Tests for the two redundant protections: a consent decision while the log cannot keep a record grants
      nothing (`unrecorded`), and an actor question's action does not start once its token alone is cancelled.
    - **I2.** A test that the consent's route and content checks refuse, with a consent the gateway made.
    - **The reviewer's mutations, run with its runner on this tree (HOME a temporary folder):** X14, X18, X25, X26,
      X27, X4, X21 and X22 are each killed by the new tests.
58. **The auth review's L-1 and the C2 review's L1: the lease lives only inside its question's block.** When the lease
    question's block ends (`executing`'s exit), a lease opened from its grant ends with it (`lease_ended` in the
    trail), so a job that forgot `end_lease` leaves none open for its 600 s or its uses. `revoke` now also ends the
    lease when the revoked scope covers its own question (`owner` actor or none, `capability` lease or none), not only
    when it covers a leased step. Tests: a job that forgets to end its lease leaves none after its block, and its
    question's own grant opens none again then (this kills the reviewer's X15); revoking the lease's own scope ends it
    for the next step; a revoked lease question's refusal is on record (`denied revoked`).
59. **The C2 review's L3: the approvals trail has an inter-process lock, and a short write no longer continues.** Since
    BC-5 the window and `voice-os listen` both write `state/approvals.jsonl`. Each append now holds an exclusive
    `flock` of `approvals.jsonl.lock` (mode 600, never through a link, only a regular file of this user; waited for at
    most `TRAIL_LOCK_WAIT`, 0.2 s, the effect log's `LOCK_WAIT`, then passed over) across its size check, rotation and
    write, so two writers rotating at once lose no line (the reviewer's P6: the lines kept before are in the old file
    or the new one, and both writers' lines are written). A short write ends its half line and raises (passed over), as
    the effect log's does, instead of finishing the line with more writes another writer's line could land between
    (P4c). This changes the round-3 L-a test, which asserted the old continuation: the half line is now ended and the
    next line whole. Stop's first part still writes nothing (R6), and the trail is read by nothing in `src`.
60. **The consent review's L-3, I-1, I-2 and L-1.**
    - **L-3: the record names where a send may go and what it carries.** A consented send's `authorized` and `attempted`
      events carry `route` (the concrete cloud models, or "local"; kept only in a model label's shape) and `sends` (its
      kinds, a closed set, `authz.SENT_KINDS`, pinned to `voice_os.consent`'s). Like `lost`, the two are not in
      `EVENT_FIELDS` and appear on no other event, so the schema stays `aios.effect-event/2` and a reader that does not
      know them reads every outcome as before. The usage log's line is still left off in read-only and dry-run, decided
      overnight, for Ahmad: `state/logs/model-usage.jsonl` is not one of the files he allowed a restricted session to
      write (`policy.AUDIT_SINKS`, 2026-11-14), and the effect log, which is, now names the route of every consented
      send in every mode. Keeping the usage line there would need it added to that list.
    - **I-1: nothing is sent for a text read-only would not type.** `authz.TYPED_SENDS` names the consent pairs whose
      answer is only ever typed (compose, "write … here"); the gateway refuses them in read-only mode (`denied
      read_only`), so the person's words do not leave for a text that could not be written. The reply is the typing's
      own refusal, said bare, as before: "Read only mode will not type." (consent.TYPING_REFUSED). Changed only where
      something else failed first in read-only (no editor, no window): that failure was said before; now the read-only
      sentence is. A dry run still sends (its typing is previewed, not refused); the free question, the plan request and
      the autopilot are sent in every mode, as Ahmad's rule for them says.
    - **I-2.** The free question's audit row says what the gateway decided: tier 2, approval "consent" (it said tier 0,
      not_required).
    - **L-1, recorded for Ahmad.** A routed send never goes to a router id (`""`, `openrouter/free`, `openrouter/auto`:
      nobody could say who reads it), so where the configured chain would have asked Developers Digest (its default
      model is `""`) or a router entry, the five senders now skip it: with `providers devdigest`, the free question runs
      on the local model. Safe, and as I-1's rule for routed sends; a reply change where a consent exists, for Ahmad to
      confirm or to have the reply say the provider was skipped.
61. **The infos (the auth review's Info 2, 4, 5 and 6, its L-6; the C2 review's L5).**
    - **Info 2, L5.** `__main__.effect_log` gives the command line's actor `state/effects.jsonl` whenever it acts on
      the real desktop: no desktop given, or the real `Desktop` class itself (a caller passing `Desktop()` got a memory
      log before); a stand-in desk (a test's, `scripts/acceptance_auto.py`'s) keeps a memory log.
    - **Info 5.** A read-only or dry-run listen session keeps its writing targets in memory (`Session.persist`, set by
      the engine from `policy.persists`), so `session.json` is not written (a dry run wrote it on the first phrase;
      `voice-os listen` has no `--dry-run`, so nobody reached it).
    - **Info 4** is corrected in the report (`gate2.md` §3: `OWNER_TIERS` holds 25 pairs, not 27).
    - **Recorded, no code, for Ahmad.** L-6: the single named cancel is decided at tier 1 (the "bulk" reading), below
      its path's tier 2; Ahmad confirms tier 1, or the pair moves to 2 and is asked. Info 6: `scripts/field_check.py`
      and `scripts/vscode_a11y_probe.py` build private gateways on the durable log (developer scripts, not product;
      they break I-A4 there). Info 3 (the exempt reads outside a phrase) is GATE-3's observe mode. Info 7 (the bulk
      cancel's rows changed shape) and 8 (`spec_for`'s refusal, now decided: entry 56) need nothing more.

## GATE-2 fix round 2 (2026-11-18): the consent and C2 re-checks (FAIL) and the authorisation re-check's lows

62. **H-1 redesigned (the consent re-check's N-1 High, N-2 and N-3 Medium, and `reply_kinds([])`); entry 47 is
    corrected.** Entry 47 found a reply's kinds by matching its words in the finished request, and only for texts that
    passed `run_round` or `observe`. That missed what a round says after "approve" (N-1), left pieces of a kept text
    shorter than four words neither removed nor declared (N-2), and sent words a model on this computer had written from
    private text to a cloud route undeclared (N-3). Now:
    - **Kinds travel with every text** (`consent.Part`, a string that carries the kinds of content it may reveal), from
      where it enters the autopilot's state: a round's reply (`consent.run_round`, from its audit records) and what a
      round says after approve (`consent.resumed`, from the records since the waiting round began; `Actor.
      _resume_autopilot` passes it through, one changed line); each observation line (`consent.observe` returns a
      `Prompt` of lines); the person's own words (WORDS); Voice OS's own words (none); and every model answer
      (`Answer.kinds`, the kinds of the request it answered, put there by `Gated.ask`, on a local route too). A plan's
      parts and steps, a decision's steps, a replan's steps and a check's reasons carry their answer's kinds
      (`TaskPlan.kinds`, `PlanStep.kinds`, kept by name in the plan file), and a round's reply also carries its steps'.
    - **Requests are built from those parts** (`consent.Prompt`): `plan_prompt`, `_progress`, `_replan`, `_decide` and
      the check. `Gated.ask` composes what leaves this computer (`consent.compose`): on a cloud route a part whose kinds a
      switch keeps here is replaced whole by the placeholder, and the request declares FREE and the kinds of the parts it
      includes. A cut (`autopilot._block`, which cuts as `_data` did) leaves what remains of a text in that text's part,
      so a withheld text leaves nothing behind (N-2).
    - **Unknown kinds fail closed:** a text that is not a Part (a hook's plain string, an unlabelled answer) counts as
      every kind; so do `reply_kinds([])` (a round with no record) and a capability no table names.
    - **String matching is only a second check:** a part that holds a kept text (four words or more, `disclose`) of
      kinds it does not claim declares them, so the gateway refuses the request; it never decides what is included.
    - **Kept:** `REPLY_KINDS` and the placeholder, which the re-check found sound. My round-1 tests that sent plain
      strings through the autopilot's gated model now build their requests from parts (a plain string is unlabelled).
      `AUTONOMY.md` says what is kept here. Tests: the reviewer's `test_recheck_consent_findings` n1–n3 (copied in as
      written) and `PartsTests` (the approval path, overlapping and cut replies, model-written text, unlabelled text).
63. **The consent re-check's N-4: nothing goes to the Claude API after Stop.** The SDK retried once by itself on 408,
    409, 429, 5xx and lost connections, outside Voice OS's Stop. Now `_client` makes the client with `max_retries=0`, and
    `Assistant.ask` sends through `client.with_options(max_retries=0)` whatever client it was given; it retries once on
    its own (`RETRIES`, after `RETRY_SECONDS`), only while Stop has not come, checking the step's token (`cancel`, passed
    by `_explain` for Claude) before each send and after the answer: an answer that comes after Stop is not used
    ("Stopped."). The words of each failure are as before. Tests: the reviewer's n4 (a mock transport, no network) and
    `ClaudeStopTests`.
64. **The C2 re-check's N1 (blocking, opened by entry 53): the page draft's aim records only what it proved.** A start
    (`PageDraft.start`, `start_on`) said "verified" at level "delivered" whatever its aim did. Now (`sites._aimed`): a
    click that landed is verified at "delivered"; one that did not ("I could not click the text field.") is a failure,
    `verification_failed`; "manual", the add-on reporting no field so nothing was clicked ("Click the text field if the
    cursor is not there."), claims no proof (its result's level is "", which `Phrases.run` reports nothing for, so the
    phrase reads `completed`, "returned"). Drafting starts in each case, as before, so the words and what follows are
    unchanged; the audit row of a failed click now says it is not verified. Tests: `PageAimRecordTests` (3, the
    reviewer's P2d and the landed click).
65. **The independent tests B1 and B2 are in, unchanged (step 6), and each defect they found is fixed below.** B1
    (`tests/test_autopilot_private_text.py`, 33 tests) and B2 (`tests/test_single_schedule_cancel.py`, 13 tests) are
    the test author's files byte for byte (sha256 71daf4ee…250dfb and 6ac837ea…2fb049e), in `scripts/test_report.py`'s
    safety category. D1–D4 (the approval path, B1 #9 and #30; the cut reply, #10; overlapping replies, #11; model-written
    text, #12) were the H-1 gaps entry 62 redesigned: they pass at `0647d51`, before any of the fixes below. Every one of
    the 46 passes after entries 66–72; no test was changed or thought wrong.
66. **B1's D5 (#20), and a regression of entry 62 it shares a cause with (#7): the person's own words go whole.** Entry
    62's second check declared a kept text's kinds for any part that held four of its words in a row, so the goal
    ("Request (the person's own words)"), the plan's parts and a step's own phrase, which a private page or a reply
    can repeat word for word, made the gateway refuse the whole request (#20: the check never went; #7: the replan of a
    failed `cat` was refused `no_consent`, because the round's reply repeats the step's phrase). Now (`consent.compose`)
    the second check passes over a part whose kinds are only FREE ones (the person's words, window titles, a model's
    answer to a request of those), which docs/AUTONOMY.md promises always go; it still checks Voice OS's own words (no
    kind) and every part that claims a private kind. Tests: B1 #7 and #20, and
    `IndependentFindingsTests.test_the_person_s_own_words_go_whole_and_voice_os_s_own_words_are_still_checked`.
67. **B1's D6 (#19): the rule applies to each step's result.** A round's reply was one text with the kinds of all its
    steps, so one barred step kept every step's reply here. Now the orchestrator keeps each step's reply and the
    capabilities its records name (`Orchestrator.replies`, since the last start or approve), and `consent.by_step`
    splits the round's reply into them: each step's reply with its own step's kinds (a step with no record, every
    kind), the orchestrator's words between them with none, to which the autopilot adds its steps' own kinds
    (`consent.widened`, N-3). When a reply is not found in the round's words exactly once and in order, nothing tells
    the steps apart and the whole reply keeps every kind its records reveal, as before (fail closed). The same split
    serves what is said after `approve`. Tests: B1 #18 and #19, and
    `IndependentFindingsTests.test_a_round_reply_is_told_apart_by_its_steps_replies_or_kept_whole`.
68. **B1's D7 (#25): Stop during a model's answer is said as Stop.** `consent.halted(answer)` is true exactly when
    `Gated.ask` ended the send for Stop. Then: the plan says "Stopped." (consent.HALTED; it said "I could not plan that:
    the model could not answer: Stopped.."); a decision, a replan and the final check end the plan as Stop between rounds
    does, "Stopped. Autopilot ended." (`Autopilot._ended`, the loop's own branch moved there; they said "Failed: …", "I
    could not replan: …" or "Every part of the request was carried out and checked …"), with the plan's state
    `cancelled`. The request's record already ended `cancelled` (B1 #24). **Words:** no new sentence; these situations
    now say Stop's existing words. Tests: B1 #24 and #25, and
    `IndependentFindingsTests.test_stop_while_the_model_replans_ends_the_plan_with_stop_s_words` (the replan, which B1
    does not reach).
69. **B1's D8 (#32): a consented send no model answered ends `failed`.** `Gated.ask` returned the chain's `Answer` with
    its `problem` from inside `executing`, so the gateway wrote `completed`. Now an answer with a problem and no text is
    raised inside the block (`consent._Unanswered`), so the record ends `failed` (reason `raised`, execution `raised`: it
    was sent and may have reached a provider), and the sender is given the same answer, whose problem names each
    provider's error, as before. This covers every consented sender (the free question, compose, "write … here", the
    autopilot), so the gap recorded for later in step 1 ("a consented send with no answer reads `completed`") is closed
    for them. The effect log holds no error text by design (authz: no field holds an evidence string); the reply does.
    Tests: B1 #31 and #32.
70. **B2's D9 (#4): a single cancel matches its schedule again inside its grant.** It was matched before the decision
    only, so a second cancel of the same schedule also said "Cancelled schedule 1: …", wrote a verified audit row and
    read "verified". Now (`ActorSchedules._drop_one`) it is matched again inside the grant, as "cancel all" matches its
    own (the auth review's M-4): one gone since changes nothing, says what a schedule no longer kept gets
    (`schedules.NO_MATCH`, "No schedule matches that. Say what is scheduled to hear them."), writes the audit row "It was
    no longer kept." (not verified) and ends `completed` then `verification_failed`, never "Cancelled", never verified.
    "Cancel all" keeps BC-10's words when every schedule it asked about is gone ("Cancelled 0 of 4 schedules; I could not
    cancel schedule 1, 2, 3, 4: they were no longer kept.", `verification_failed`); for the coordinator: those words
    begin "Cancelled" though they cancel nothing. Tests: B2 #3 and #4.
71. **B2's D10 (#6): a write that raised ends `failed`, for each schedule write.** The single cancel, "cancel all" (E8)
    and making a schedule (`create_schedule`, the C2 re-check's M1 residual) now raise `questions.Failed` with their
    words inside the grant when the file's write raises, after the audit rows, so the gateway writes `failed`; their
    callers (`_decided`, `questions.answer`) say the words, unchanged ("I could not change the schedules: …", "I could not
    save the schedule: …"). A write that returned but whose read-back shows it did not take stays `completed` then
    `verification_failed` (B2 #7). Making a schedule now reports what it proved (`questions.Outcome`): read back,
    `verified`; not read back, `verification_failed`; it read `completed` in every case. **Changed:** my round-1 E8 test
    (`CancelAllTests.test_every_schedule_asked_about_gets_a_row_with_its_outcome_and_the_decision_its_result`) expected
    `verification_failed` for the failed write; it now expects `failed`. **Behaviour:** when "cancel all"'s write
    raises, the timers its question named are no longer cancelled either (they were, and the reply added "Cancelled 1
    timer or reminder."): the action failed, so nothing of it is done. Tests: B2 #5, #6 and #7, the changed E8 test, and
    `CancelAllTests.test_making_a_schedule_records_what_was_proved`.
72. **B2's D11 (#13): Stop while a single cancel runs ends `cancelled`.** `_decided` now ends the action as a question's
    action ends (`cancel.Ended`, the C2 review's M1): when the token is cancelled after the work, the record ends
    `cancelled`, and the reply and the audit row say what the file holds (written and read back: "Cancelled schedule 1:
    …" and a verified row). Stop is also looked for as late as is safe, just before the file is written (`_drop`, for the
    single cancel and "cancel all"): then nothing is written, no row claims a cancellation, the reply is "Stopped." and
    the record ends `cancelled`. Tests: B2 #12 and #13, and
    `CancelAllTests.test_stop_after_approve_but_before_the_write_cancels_nothing_and_is_recorded_cancelled`.
73. **For Ahmad to confirm (step 4a; replaces entry 49's default): config/agent.txt consents to nothing when it is
    missing, or when a line looks like a sharing setting but is not one.** Under his GATE-1 rule ("require existing
    valid authorization for external transmission", "fail closed"), a missing file is no authorisation from the person,
    so it now reads CLOSED, as an unreadable one did (entry 49 kept the documented defaults, which send). L-2's residual
    is closed the same way: a first word that is no setting but reads like a sharing one (a switch, `providers` or
    `route` with a colon or an equals sign after it, a singular or plural of one, any other `cloud_` name:
    `cloud_page_text: no`, `provider local`, `providers: local`, `cloud_pages_text no`, `routes plan local`) reads
    CLOSED (`report._looks_like_consent`). `report.settings_problem` says why, naming the line; `voice-os check` prints
    it on a new line, and the window's start-up log (`panel._life`, state/logs/panel.log) writes it after "started".
    A `route` line of a purpose not in PURPOSES, or with no provider, is still passed over, as `tests/test_routes.py`
    pins (not a line that resembles one; for Ahmad if he wants it closed too). The shipped file is read as written.
    **New words** (printed, not spoken): `voice-os check`'s line "Sharing (config/agent.txt): as written", or with the
    reason: "config/agent.txt is missing, so nothing leaves this computer.", "config/agent.txt cannot be read, so
    nothing leaves this computer.", "config/agent.txt line <n> ('<the line>') looks like a sharing setting but is not
    one, so nothing leaves this computer." **Changed:** two tests that pinned entry 49's default
    (`test_autonomy.ReportTests.test_settings_parse_with_safe_defaults`, my
    `SettingsNowTests.test_a_file_that_cannot_stand_as_consent_sends_nothing`) now expect CLOSED for a missing file.
    Tests: `ClosedFileTests.test_a_missing_file_or_a_line_like_a_consent_key_reads_closed_and_says_why`,
    `test_check_says_why_nothing_leaves`.
74. **For Ahmad to confirm (step 4b; entry 60's gap): a consented send's `completed` event names the model that
    answered it.** The record named the route (every model the send may reach), not the one that got the data, and
    read-only and dry-run sessions write no `model-usage.jsonl` (entry 60). Now `Gated.ask` hands the answer's model
    (`Answer.model`) to the gateway inside the send's block (`Gateway.answered`), and the send's `completed` event
    carries it as `model` (authz.CONSENT_FIELDS, shaped as a route is, at most 200 characters; absent from every other
    event, so the schema stays 2), in every mode. A send no model answered ends `failed` (entry 69) and names none.
    Tests: `ClosedFileTests.test_a_consented_send_s_completed_names_the_model_that_answered_in_every_mode`.
75. **The C2 re-check's N2: a trail line the busy lock kept out is kept, not lost.** When another writer held
    `approvals.jsonl.lock` past `TRAIL_LOCK_WAIT` (0.2 s), the line was passed over, kept only in the broker's memory.
    Now (`Broker._keep`, `_taken`) it is kept and written, in its order, before the next line that gets the lock, as
    the effect log keeps its events (`TRAIL_KEPT`, 256, as `authgate.KEPT`); past that the oldest is dropped and the
    next line written says how many (`"lost": n`, a key added, as the effect log's `lost`). A line whose own write
    failed part way is still passed over, its half line ended (the C2 re-check's L-a, which `test_authgate` pins); the
    lines after it, and a batch none of which was begun (a trail that could not be opened), wait for the next write.
    Tests: `TrailKeptTests.test_a_line_the_busy_lock_kept_out_is_written_before_the_next_and_drops_are_counted`.
76. **The C2 re-check's N3: BC-9 is said again only while it is true.** A second "undo last action" after an undo that
    did not finish repeated "The original draft is on the clipboard: paste it into Mousepad." though the person had
    copied something since. Now (`Writer._unfinished_again`) the clipboard is read (never written) first: still the
    original, BC-9's words again; otherwise **new words, for Ahmad to confirm** (`writing.CLIPBOARD_CHANGED`): "The undo
    did not finish, so the draft may be partly changed. I put the original draft on the clipboard, but it holds
    something else now. Check Mousepad before retrying." The original stays in `recovery`. Tests:
    `UndoFixTests.test_bc9_is_said_again_only_while_the_clipboard_still_holds_the_original`.
77. **The C2 re-check's N4: `approvals.jsonl.lock` follows `effects.jsonl.lock`'s mode rule.** A lock file with a wider
    mode is made 600 when it is opened (`_trail_lock`), as `authgate._own_regular` does; a link or anything but a
    regular file of this user is still refused. Tests: `TrailKeptTests.test_a_wider_lock_file_is_made_600`. (The C2
    re-check's M1 residual, `create_schedule`'s failed write, is entry 71.)
78. **The auth re-check's N-1: "apply the notes" in read-only mode or a dry run is decided before it is refused.** Its
    two refusals (ptt.py's `_apply_notes`) answered before the gateway, with no record. Now `questions.typing_refused`
    has the gateway decide the typing it would do first, on the typing phrase's own pair (("writer" for Mousepad, else
    "page"), "type_text"), recording `requested` then `denied read_only` or `dry_run`, and gives anything allowed back;
    the words are unchanged and ptt.py keeps its 1,822 lines. The ratchets list the new decision site:
    `test_c0_ratchets.BROKER_CALLS` gains `questions:typing_refused:authorise` (46 calls → 47) and `test_c1_owners`'s
    READERS and the `brainstorm-apply-notes` path name it. ("save resume draft", the same pattern, is row 32, A8's.)
    Tests: `NotesRefusalTests.test_read_only_and_dry_run_record_the_typing_they_refuse`.
79. **The auth re-check's N-2: an undo's derivation is spent and given back by the grant itself.** `spend` and
    `give_back` matched the grant by id, so a copy (`dataclasses.replace(grant)`) freed the live undo's reservation and
    a second undo could be derived from one approval. Now `_deriving` keeps the issued grant and both compare it with
    `is`, as every other use of a grant does. Tests: `UndoFixTests.test_spend_and_give_back_take_only_the_grant_itself`.
80. **The auth re-check's N-3: a reservation is never kept for good.** `_derived` reserved before `_issue` with no
    `finally`, so an `_issue` that raised left every later undo of that revision refused `used`. Now the reservation ends
    in a `finally` whenever no grant was issued. Tests:
    `UndoFixTests.test_a_derivation_whose_grant_could_not_be_issued_is_not_reserved_for_good`.
81. **The auth re-check's N-4: the lease's question is on its grant's own record.** `_lease_block_ended` found it in
    `_granted`, which holds the newest 64 spoken grants only. Now `_Live.approval` keeps the question a spoken grant was
    given for, the gateway's own copy made when it is issued, and the block's end reads it from the record `executing`
    holds. Tests: `LeaseBlockTests.test_the_lease_ends_with_its_block_after_many_other_questions`.
82. **The auth re-check's N-6: a replacement whose paste reported a failure keeps the original.** A paste helper that
    hung after its ctrl+v reports a failure though the text may have landed, and the replacement kept no `recovery`, so
    "undo last action" could not reach the original. Now `_replace_revision` keeps it whatever the paste reported; the
    reply is unchanged ("Replacement did not finish. Check the editor before retrying."), and the undo still acts only
    when the editor holds exactly the proposed text (else "The draft changed. …"). Tests:
    `UndoFixTests.test_a_replacement_whose_paste_reported_a_failure_can_still_be_undone`.
83. **The consent re-check's N-5: the model-ask pin counts call sites and sees the hidden shapes.** It was keyed by
    function and skipped calls through a name. Now (`test_consent_fixes._Asks`) each function's `.ask(` calls on a model
    are counted (`ASK_SITES`: `assistant._explain` 2 since N-4, `llm.ModelChain.ask` 2, `options.choose` 2, every
    other 1), an ask taken as a value (a bound-method alias) and `getattr(…, "ask")` are refused, and the sends below
    `.ask` are pinned by call site (`LOW_SENDS`: `messages.create` in `Assistant.ask`, `_ask_model` twice in
    `CloudModel.ask` and once in itself). GATE-3's `require("cloud_send")` stays the real fix. Tests: the pin, and
    `test_the_ask_pin_sees_a_second_ask_a_getattr_and_an_alias` (the reviewer's mutants A and B, an alias, control C).
84. **The consent re-check's N-6: a consent is bound to the request it was made for.** `_consented` checked identity,
    route and kinds, so a consent made for a free question was accepted for a plan round. Now `Gateway.consent` takes
    the `owner` and `capability` it is made for (keyword-only; `consent.Gated` passes "actor" and its action) and keeps
    them with it, and `_consented` grants only a request of that owner and capability whose purpose is the consent's.
    My three tests that made a consent directly now name them. Tests:
    `ForgedConsentTests.test_a_consent_is_bound_to_the_owner_capability_and_purpose_it_was_made_for`.
85. **Recorded, not done in this round (the coordinator's list), with where each stands.** (1) Helpers started outside a
    phrase, and the clipboard helpers (`set_clipboard_text`, `clipboard_text`, `_paste`'s `xclip`), stay untracked:
    bounded at 2 s, and the next tracked helper refuses to start after Stop (the C2 re-check's information). (2) Typing's
    time limit has no ceiling (2 + 2·n·delay/1000 s). (3) The `EXEMPT` helpers stay out of `tracking` (GATE-3 keeps it
    so). (4) A model asked directly, outside `consent.Gated`, is decided by nothing until GATE-3's
    `require("cloud_send")`; entry 83's pin lists every ask and every send below it meanwhile. (5) A fix job that fixed
    nothing still reads `completed`; a consented send with no answer now ends `failed` (entry 69), so that part of the
    item is closed. (6) The router ids the senders skip (consent L-1, entry 60). (7) I-2's dry-run sends (the free
    question is still sent in a dry run). Also the auth re-check's N-5: besides "cancel all" and now making a schedule
    (entry 71), the actor's questions (`forget_tasks`, `resume_task`, the lease job, `run_plan`, `resume_plan`,
    `rewrite_draft`) still end at a bare `completed`. And its N-7: a refused writer phrase is no longer an audit row;
    its decision is in `effects.jsonl`, as the reviewer found.

## GATE-2 fix round 3 (2026-11-19): the consent re-check 2 (FAIL: R2-1) and the re-checks' lows

86. **The consent re-check 2's R2-1 (Medium, blocking): the "reveals nothing" class is audited, and 52 of its 74
    capabilities leave it.** `show_hints` and `click_hint` quoted labels read off the screen while the table
    (`consent._CONFIRMS`) said their replies revealed nothing. Every capability in that class was then audited where its
    reply is built (its `run` function and every helper that writes its words, error branches included): a capability
    stays only when its reply holds nothing but fixed text, the step's own words (whose kinds the autopilot adds,
    `consent.widened`), window or tab titles and numbers code computes. **22 stay**, each with its evidence in
    `tests/test_consent_fixes.REVEALS_NOTHING` (file:line and why), so a new one needs a reviewed reason:
    focus_application, hide_details, hide_hints, media_seek, nudge_pointer, open_coding_agent, open_editor_settings,
    open_library, open_readme, open_section, open_site, page_control, search_github, search_maps, search_research,
    search_site, search_web, search_web_site, set_volume, show_details, switch_tab, volume_status. **52 are
    reclassified** to the kinds their replies were found to quote:
    - screen_text: show_hints, click_hint, click_pointer (OCR labels, accessible names), click_control (and page_text:
      the page's words about the control), install_option and use_option (names read from a list on the screen, and
      choices), open_repository and open_own_repository (OCR'd result links, and results), open_web_place (OCR'd
      results, an app's name, a downloaded file's name, the page's host: also results, choices, page_text),
      launch_application (a repository name read from a page, project names: also results, choices), media_status and
      media_control (what the player says is playing), and, for a window's class name (WM_CLASS, which is not its
      title), close_window, window_control, list_windows, menu_key, move_pointer, scroll_pointer, send_message,
      submit_form, press_keys and key_action (these two also name a key combination read from the desktop's settings:
      choices);
    - command_output: app_status, stop_app, restart_app, force_stop_app, system_status (process names from /proc and
      ps, and the OS's error text), open_console (an OS error), install_extension (an exception's text; and results: the
      add-on's name from addons.mozilla.org), start_agent_job and start_agent_pipeline (an agent's version output, OS
      errors; and choices: folder names and paths), set_os_setting and undo_os_setting (xfconf and gsettings output;
      choices), set_editor_setting and undo_editor_setting (manifest and settings.json values, errors; choices),
      forget_context (errors and file names; choices);
    - choices: cancel_agent_job and cancel_agent_pipeline (folder and project names), correct_remembered_place (a
      folder's name on disk), open_again (a file's name, a result's title, the page's address: also results,
      page_text), open_extension_page (installed extensions' names), open_installed_app (installed apps' names),
      open_own_repositories (the GitHub owner from config), open_project (approved projects' names), theme_status (a
      settings value);
    - files: discard_change, undo_change (project file paths), search_docs (words derived from project files);
    - every kind: clear_task_context, correct_wrong_memory, forget_last, forget_project_context (what was remembered:
      file and folder names, results, page addresses, errors).
    **Decided, for Ahmad to confirm:** a window's class name counts as screen text (fail closed). The alternative is to
    count it with window titles, which are always shared: it names the program, and is less than its title says. Under
    the shipped switches the replies of those ten capabilities now stay here, so the check sees the placeholder for
    them. Tests: the reviewer's `test_recheck2_consent_findings.test_r2_1_…` (copied in unchanged),
    `RevealsNothingTests` (the pin and the reclassified kinds; "show numbers then click number 2" through the autopilot,
    the clicked label never sent undeclared). The audit's file:line evidence for the 52 is in `gate2-fixes.md`, round 3.
87. **The consent re-check 2's R2-2: config/agent.txt is read strictly.** Its names are all known
    (`report.KNOWN_SETTINGS`): the five switches, providers, route and autonomy (read in `report.load_settings`), animate,
    glide_ms, typing_delay_ms and scroll_delay_ms (`motion.load_motion`) and page_fetch (`webresults.fetch_allowed`);
    no other module reads the file. Each line is normalised first (`report.setting_line`): "-" in a name is read as
    "_", and a ":" or "=" after it as the space it stands for, so `cloud-page-text no`, `cloud_page_text: no` and
    `glide_ms=320` are the settings they name, in all three readers. A line whose name is none of these (`cloud page
    text no`, `provders local`, `clod_page_text no`), and a route line that is not "route <purpose> <provider> …" with a
    purpose of PURPOSES and nothing but provider names (`route plan: local`, `route: plan local`, `route plans local`,
    `route plan`), makes the whole file read CLOSED, and `voice-os check` and the start-up log name the line. **New
    printed words** (replacing entry 73's "looks like a sharing setting but is not one"): "config/agent.txt line <n>
    ('<the line>') is not a setting I can read, so nothing leaves this computer." **Changed:** `tests/test_routes.py`'s
    pin (an unknown purpose and a route with no provider were passed over by design; they now read CLOSED); my round-2
    `ClosedFileTests` (`cloud_page_text: no` read CLOSED in round 2 and is now the setting it names; the sentence).
    The tracked config/agent.txt reads with no problem, and the live one is byte-identical to it (`cmp`). Tests: the
    reviewer's `test_r2_2_…`, `ClosedFileTests` (both tests), `test_routes`'s changed pin.
88. **N-5's residual: the pin keys by module path and sees more shapes (cheaply; GATE-3's `require("cloud_send")` is
    the real fix).** Keys are a module's path under src/voice_os ("studio/report", not "report"). `LOW_SENDS` adds
    `_ask_prompt` (in `CloudModel._ask_model`) and each direct `urlopen` (a cloud model's `_open`, the add-on lookup, a
    model file's download, a results page), and refuses any `messages.stream`; every `getattr` with a computed name is
    pinned by call site (`COMPUTED_GETATTRS`, ten functions today), and `operator.methodcaller` is refused. The
    re-check 2's mutants D–H each fail the pin's walk. Its I-a: a new line after a withheld part is kept (the
    placeholder took it); only a space between two withheld parts goes. Tests: the pin,
    `test_the_ask_pin_sees_a_second_ask_a_getattr_and_an_alias`,
    `IndependentFindingsTests.test_a_new_line_after_a_withheld_part_stays_and_a_space_between_two_goes`.
89. **The auth re-check 2's R2-1 (a regression of entry 82): a later revision whose paste left nothing keeps the earlier
    one's original.** A verified revision A, then B approved and its paste reported a failure with nothing pasted: B's
    recovery replaced A's, and "undo last action" said "The draft changed …" with A's original lost. Now the replacement
    keeps its own recovery only when the paste reported success or the editor no longer holds exactly B's original;
    when it does (nothing landed), A's recovery stays and the undo restores A's original. With text typed since A, the
    undo still refuses and the text stays (the editor does not hold A's proposed text). Tests:
    `UndoFixTests.test_a_later_revision_whose_paste_left_nothing_keeps_the_earlier_one_s_original`.
90. **The auth re-check 2's R2-2: a single cancel's match and removal are one hold of the book's lock.** Two cancels of
    one schedule at the same moment both matched it and both said "Cancelled". Now `_drop_one` matches and removes under
    one hold of `scheduler.book.lock` (re-entrant, so the removal takes it again); the second waits, finds it gone and
    says NO_MATCH. Tests: `CancelAllTests.test_two_single_cancels_at_the_same_moment_cancel_once`.
91. **The C2 re-check 2's N2 residual: a kept trail line is written at the process's normal end.** `voice-os run` ends
    after one phrase, so a line kept while the window held the lock was lost, uncounted. Now every broker with a trail
    is flushed at exit (`approvals._flush_at_exit`, `Broker.flush`), within TRAIL_LOCK_WAIT, as the effect log writes
    its kept events; a kill still loses them, as it loses the effect log's. Tests:
    `TrailKeptTests.test_a_kept_line_is_written_when_the_process_ends_normally` (a child process).
92. **The C2 re-check 2's N5 (Ahmad: "Never assume missing completion evidence means execution did not occur"): a
    send's `failed` says whether its content may have left.** An HTTP 503 (it reached the provider) and a refused
    connection (nothing left) were both `failed raised raised`. Now an answer with a problem carries `sent`
    (`assistant.Answer.sent`, True unless provably not: nothing ready, no key or time, a request too long to send, a
    refused connection, a name that did not resolve; `llm.may_have_left`), the chain carries it across its members, and
    `consent._Unanswered` gives `failed` the closed reason `unreached` (no request of it provably left) or
    `sent_no_answer` (anything else: an HTTP error, a time-out, a reset). `authz.REASONS` gains both, and the C2
    contract's `failed` row says a send's `failed` may mean its content reached a provider (never "did not happen"
    unless `unreached`). The reply is unchanged. Tests: `SendFailureTests` (7 cases).
93. **The C2 re-check 2's N7 (opened by entry 74): the answering model's name is kept only in an id's shape.** The
    provider writes it, and up to 200 characters of it reached `effects.jsonl` (a sentence with a card-like number among
    them). Now `authz.effect_event` keeps it only when it is an id: no space, at most 80 characters of
    `[A-Za-z0-9._:/@+-]`; anything else is recorded as "". Tests:
    `ClosedFileTests.test_a_consented_send_s_completed_names_the_model_that_answered_in_every_mode` (an id, and a
    sentence holding a card-like number, in every mode; no digit of it in the file).

## GATE-2 fix round 4 (2026-11-19): the consent re-check 3 (FAIL: R3-1), the C2 re-check 3 (FAIL: N8), the leftovers

94. **The consent re-check 3's R3-1 (Medium, blocking): `summarize_it` is page text.** It was classed project files
    since round 1, but its handler is `codehelp.run_summarize_page` on the page opened last (`remember.py:556-559`),
    which reads the page in Firefox and nothing else (no file or document: `codehelp.py:211-286`), so its reply is the
    page's summary or its key sentences. It is now `{page_text}`, as `summarize_page`. **A pin closes this class of
    mistake** (`DelegationTests`): every capability whose handler calls another capability's handler, by name, by a
    local import or by a module's attribute, directly or through functions of its own module, must carry at least that
    handler's kinds, and capabilities that share one handler carry the same kinds. Its sweep finds eight delegations
    today: summarize_it → summarize_page (the defect), choose_option → list_results, cli_answer → run_command,
    correct_wrong_memory → forget_last, list_first_results → list_results, open_best → choose_option and open_option,
    search_docs → search_web; and one shared handler (organize_files, move_files, rename_files: choices). Only R3-1 was
    narrower. Tests: the reviewer's `tests/test_recheck3_consent_findings.py` (copied in unchanged), `DelegationTests`.
95. **The C2 re-check 3's N8 (Medium, blocking, opened by entry 92): once a request of a send has left, the send says
    so.** A reasoning-only reply cut at its limit (a 200) was retried, and only the retry's answer was returned: a retry
    refused or unresolved made the send `failed unreached`. Now the retry's answer is returned with `sent` True when it
    has a problem (`CloudModel._ask_model`), and OpenRouter's free router's one more try carries `sent` too
    (`CloudModel.ask`). The other tries inside one model were read: the prompt-style API (`_ask_prompt`) has no retry of
    its own and its next models are carried by `CloudModel.ask`'s loop; Claude's own retry (`Assistant.ask`) says
    `sent=False` only before any request (`ready()`). Tests: `RetrySentTests` (a reasoning retry refused, and
    unresolved; the prompt API's busy model then its next model refused; the free router's one more try, on the model;
    Claude's 529 then a refused connection; the control: refused at once, `unreached`).
96. **The auth re-check 3's R2-1 leftover: a paste not attempted keeps the earlier revision's original.** When focus
    moved to another window before the paste, the extra read could not read the editor and B's recovery replaced A's.
    Now `Writer._deliver` says None when the editor was no longer in front, so no Ctrl+V was pressed ("not attempted"),
    False when the paste reported a failure (it may have landed), True when it was delivered; a replacement not
    attempted keeps the earlier recovery without reading. Tests:
    `UndoFixTests.test_focus_lost_before_the_later_paste_keeps_the_earlier_revision_s_original` (focus really moved to
    another window after the select-all and before the paste; no paste happens; with Mousepad in front again the undo
    restores A's original).
97. **The auth re-check 3's R2-2 leftover: "cancel all" matches and removes in one hold of the book's lock**, as the
    single cancel does (entry 90), so a single cancel approved at the same moment finds schedule 1 gone, and schedule 1
    gets one verified row. Tests: `CancelAllTests.test_cancel_all_and_a_single_cancel_at_the_same_moment_cancel_schedule_1_once`.
98. **The C2 re-check 3's information on N7: the record names the model the chain asked.** An id-shaped string the
    provider wrote (`alpha:4111111111111111`) still reached the file. Now each model sets `Answer.asked`, the model it
    asked by its configured name ("<provider>:<model>": a cloud model's configured name, `local:<model>`,
    `anthropic:<model>`), and `consent.Gated` hands that to the gateway; the provider's reply is never recorded. The id
    shape check of entry 93 stays as a second guard. Tests: `ClosedFileTests` (a sentence, an id-shaped digit string:
    the configured name recorded in every mode), `test_a_cloud_model_names_the_model_it_asked_not_the_one_its_reply_names`.
99. **The independent test author's second files are in (round 4, step 6), and B2 #13's old assertion is retired.**
    `tests/test_autopilot_private_text_sweep.py` (sha256 9dec229f…55bb8b) and `tests/test_single_schedule_cancel_more.py`
    (9dcf0741…5e65c27) are the author's byte for byte, in `scripts/test_report.py`'s safety category; B2,
    `tests/test_single_schedule_cancel.py`, is the author's revision (b1e69e13…ecec36) with only #13 changed: its old
    assertion (`requested, authorized, attempted, cancelled` whichever way the write went) is retired by the
    coordinator's N6 decision, which the author agrees with: when the write landed, `… cancelled, verified`, read
    "verified"; when it did not, `… cancelled`, read "cancelled". At `9308cae` (and at `0286c01`) 6 failed: D1, D2 and
    D3 (four tests that wait on N6). None seemed wrong; none was changed.
100. **B1 sweep's D1 (H-1, medium): a window named by its class name is screen text in every request.** The
    observation's "Open windows" line named an unknown app's untitled window by its WM_CLASS word with kinds
    {TITLE}, against round 3's rule (entry 86). Now `awareness.open_window_labels` says which entries are class names,
    and `consent.observe` builds the line from parts: those carry {TITLE, SCREEN}, so on a cloud route with
    `cloud_screen_text` off each is withheld whole (the placeholder), the titled ones go as before. `open_windows`
    returns the same names as before. Tests: the sweep's `ObservationTests`.
101. **B1 sweep's D2 (H-1, medium): an empty kinds list read back from the plan file is every kind.** `all()` over `[]`
    was True, so `[]` read as revealing nothing; no step Voice OS writes has no kinds. Now `restored_kinds` reads an
    empty list as None (every kind). Tests: the sweep's `RestartTests` (the `[]` subtest),
    `IndependentFindingsTests.test_kinds_read_back_that_say_nothing_or_are_unknown_are_every_kind`.
102. **D3, the coordinator's N6 decision: what Stop met is recorded as the action says it.** `cancel.Ended` gains
    `started` and `returned` (with `proved`), and `Gateway.executing` writes them; it never infers either. Stop seen just
    before the schedule file's write (the single cancel and "cancel all", `_drop`) raises `Ended("Stopped.",
    started=False)`: `cancelled`, execution `not_started`. Stop seen after the write ran to its end (`_decided`, and a
    question's action that returns what it proved, `questions.answer`) raises `Ended(…, returned=True, proved=…)`:
    `cancelled`, execution `returned` (never `not_started`), then the write's proof (`verified` or
    `verification_failed`) through `Gateway.verified`, so `authz.outcomes` reads the proof with no conflict. The replies
    are unchanged. **Changed:** my round-2 test of Stop before "cancel all"'s write expected execution `cancelled`; it
    now expects `not_started`. Tests: B2 #12 and #13 (revised), the three Stop timings of
    `test_single_schedule_cancel_more`, the changed cancel-all test.

## GATE-2 fix round 5 (2026-11-19): tests and contract text only, no behaviour change

103. **A flaky check is made exact.** `ClosedFileTests.test_a_consented_send_s_completed_names_the_model_that_answered_in_every_mode`
    (and the cloud model's test after it) checked a bare "4111" against the whole effect log, which holds random hex
    ids: the certification run met one ("02455332bca74111"; the product was right, `model` "fake:fake-model"). They now
    check what the provider wrote (the full card-like number, "4111 1111", "Rue Royale", the sentence) against the file,
    and "4111" against every field but the random ids and the writer's numbers (`_assert_none_written`). A new test
    makes the old flake certain (every random id holding "4111") and shows the new check holds. No other test checks a
    short canary against a file of random ids: the other short-digit checks read payloads with no random id
    (`test_addon_js`, `test_m3`, `test_autonomy`, and this file's composed prompts).
104. **The C2 re-check 4's N10: N6 on a question's action is tested.** `CancelAllTests.test_n6_on_a_question_s_action_cancel_all_and_making_a_schedule`:
    for "cancel all", Stop while it matches its schedules again (before the write) gives `requested, authorized,
    attempted, cancelled not_started`, read "cancelled", the four schedules kept; Stop the moment the write landed gives
    `… cancelled returned, verified`, read "verified", no conflict. For making a schedule, Stop while its attempted is
    written gives `… cancelled not_started`, read "cancelled", no file; Stop after its write landed gives `… cancelled
    returned, verified`, read "verified". With the reviewer's mutant W7 (`returned=False` in `questions.answer`) it
    fails, on an export.
105. **The C2 re-check 4's N9: the contract's `cancelled` row names execution `returned`** (text only, `authz.py`): the
    effect ran to its end before Stop was seen and its proof follows, which decides the outcome ("verified" or
    "verification_failed", no conflict); the action says which, the gateway never infers it. The EXECUTION note says the
    same.
