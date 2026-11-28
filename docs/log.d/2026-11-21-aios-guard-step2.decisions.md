# Decisions — aios-guard (GATE-3), step 2 and the review's conditions, 2026-11-21

Branch `feat/aios-guard` from `52c6ef8` (A8). Sources: the GATE-3 brief §1 step 2; the GATE-3 notes' checkpoint 4 plan
(a)-(e); the independent review of #69 at `52c6ef8` (`docs/verification/2026-11-21/GATE3_REVIEW.md` on the
post-consolidation branch: findings 1-11, conditions 1-6); Ahmad's decision of 2026-11-21: #69 merges into main once
these are done, with the guard shipped off (the review's option B plus the switch), and running observe or enforce
in the live Voice OS is not authorised (condition 6 stays open). Entries 7-12 (A8) are in
`2026-11-21-aios-guard-a8.decisions.md`; the numbering goes on from there. "For Ahmad to confirm" marks a reading of
mine.

## Step 2: what measurement 1 found, each given its gateway decision

13. **A pipeline's later steps act under a continuation of the pipeline's own grant** (`Gateway.continues`,
    `Gateway.continuing`, `authgate.CONTINUED`). Measurement 1 found the pipeline's thread
    (`agentpipes.Pipelines._run`) starting each later step's coding-agent job (`agentjobs.Board.start`: a process that
    sends a repository to its provider) after the grant of the approved `start_agent_pipeline` step had ended: a
    production path acting with no live grant. The person approves the whole pipeline in one question, every step
    named; so inside its step's block the pipeline takes a continuation of that grant, for as many later steps as it
    has and for at most their time (`JOB_SECONDS` each), and each later step's job starts inside
    `Gateway.continuing`: the same grant again, held for its own effect kinds only, its `attempted` written first as
    the action's next try, then its end. A continuation is refused before anything runs, with a `denied`, after Stop
    ("stopped"), after a revocation of its scope ("revoked"), past its time ("expired"), with its uses spent ("used")
    or when it is not the gateway's own ("forged"). Refused by Stop (Stop's first part, the gateway's, lands before it
    marks the pipelines), the pipeline ends as Stop's own mark ends it: cancelled, "you said stop", no later step
    started; refused otherwise, the step fails saying its approval no longer holds. Only the actions in `CONTINUED`
    may continue, pinned by literal like OWNER_TIERS. For Ahmad to confirm. Alternatives: ask the person again for
    each later step (a question from a background thread, minutes after the approval; a behaviour change); exempt
    the pipeline's thread (rejected: an unauthorised path to cloud providers).
14. **The pipeline's own ends of a job it started are internal.** When it cannot keep its record after starting a
    step, or cannot go on, the pipeline ends that job through the board's `_cancel` (as `agentjobs.Board.start` does
    for its own record), not the guarded `Board.cancel`, whose `signal` the start's grant does not hold (measurement
    1: one call of a kind not granted). A person's "cancel the pipeline" still goes through the guarded `cancel`,
    under its own grant. The `_cancel` callers are pinned (`tests/test_effect_guard.py`).
15. **Stop before every provider request.** `CloudModel.ask` looks at its budget (Stop's token) before each model's
    request, as `_ask_model` does after its guard. Measurement 1 found a Stop that came during one provider's answer
    reaching the next provider's guarded request with its grant ended (not live); enforced, that would have said that
    the permission ended part way instead of "Stopped.". Now Stop is met first, and said as before.
16. **The recorder names what it sees more exactly**: a write through a folder descriptor (`os.remove(name,
    dir_fd=…)`) as `dirfd`, `/dev/null` as `devnull`; and it lists every test that reached a primitive without a grant
    (for A9's test grants). `agentjobs.Board._end_group` (the second half of a job's end, from its own thread) is
    `INTERNAL`, its callers pinned.
17. **A grant Stop ended refuses the next effect as Stop** (A9's preparation; checkpoint 4's (d)). In enforce mode,
    `require` raises `Stopped` (not `Unauthorised`) when the grant it holds is no longer live because Stop came since
    its block began, and `Gateway.executing` records a `Stopped` from its body as `cancelled`, reason `stopped`,
    execution `cancelled` (not `failed`, `interrupted`, part way). The runtime already said "Stopped." for it (it
    catches `Stopped` before `Refused`); only the record changes. BC-12's part way (`PART_WAY`) stays for a grant
    revoked while it ran. `tests/test_authgate.py`'s guard test that pinned the old record for Stop is changed in this
    commit to pin the new one (the behaviour it pins was meant to change). In observe mode nothing raises, so nothing
    changes. For Ahmad to confirm.

## The GATE-3 review's conditions 1-5

18. **Condition 1: A8's records moved out of the on-main entry files.** `docs/log.d/2026-11-19-aios-guard.decisions.md`
    and `.testlog.md` are back to their text on main (`git show 2289571:…`, byte for byte, which main holds), and
    A8's sections stand unchanged in `2026-11-21-aios-guard-a8.{decisions,testlog}.md`. The gate's `append_only`
    check, now against the default base `2289571` (the fork point from main), passes.
19. **Condition 4: the guard ships off, and only the person's setting turns it on** (`authgate.LIMIT = "off"`,
    `authgate.limit`, config/agent.txt `effect_guard off|observe|enforce`, `report.read_guard`). `LIMIT` caps whatever
    `MODE` (or, after A9, a kind's own mode) says: it can only lower the code's mode, never raise it. Each composition
    root (the window's `Panel.__init__`, `voice-os run`'s `build_actor`, `voice-os listen`'s `Engine.__init__`) reads
    the setting once, as it is built, and passes it to `authgate.limit`; a missing line, another value, or a file the
    strict reader cannot read is "off". So, merged into main, the running Voice OS neither observes nor refuses until
    Ahmad writes `effect_guard observe` or `enforce` and restarts it (review condition 6: not authorised today). The
    tests raise the limit to the code's own table (`tests/conftest.py`: the session's `report.guard_setting` reads
    "enforce" and `authgate.limit("enforce")`), so the measurement and the tests run the real modes. Pinned:
    `GuardSettingTests` (the shipped literal is "off"; the reader's cases; the cap; each root passes the setting on).
    Rollback: the line `effect_guard off`, or none, then a restart. For Ahmad to confirm.
20. **Conditions 2 and 3: observations in a file of their own, written with one try of its lock.** The observer
    (`authgate.observe_into`) no longer writes the approvals trail: its lines go to `state/effect_guard.jsonl`
    (`authgate.OBSERVED`, beside the trail the gateway's broker writes), through an `approvals.Broker` of its own
    (mode 600, never through a link, its own `TRAIL_LIMIT` and one old copy, `effect_guard.old.jsonl`), so the
    approvals history keeps its retention (finding 2). That writer takes the file's lock with one try
    (`Broker(lock_wait=0.0)`) and never waits on it: a line it cannot write now is kept in memory and written, in its
    order, by the next one that gets the lock, at most `TRAIL_KEPT` (the oldest past that dropped and counted), so a
    busy lock never holds up an effect or, through `Pipelines._lock`, Stop (finding 3; the review's own option "one
    non-blocking lock try"). A background queue was the other option; rejected: a thread writing into the tests'
    temporary folders after their tests end races their removal, and a thread per process is more than one try needs.
    The line now carries Ahmad's D1 fields as the guard builds them (`approvals.OBSERVED_FIELDS`: UTC time, site,
    operation, decision, mode, owner, capability, declared effects, grant, decision and approval ids, verdict), less
    the `target` fingerprint, which no file keeps (finding 9 in part, finding 11). The guard's file, its old copy and
    its lock join `policy.AUDIT_SINKS`, which a read-only or dry-run session may still write: until now these lines
    were in the approvals trail, an audit sink, and they are the same kind of record. For Ahmad to confirm (the sinks
    were his decisions of 2026-11-14 and 2026-11-18).
21. **Condition 5: the observe branch can never fail an effect.** In `require`, the liveness check (a check that
    cannot answer reads not live), the building of the observation, the test witness and the observer are each
    contained; only enforce mode's refusal (`Unauthorised`, or `Stopped`, entry 17) ever comes out of it. Tested with
    a raising observer, a raising record, a raising witness and a raising liveness check, in both modes.
22. **What this does not do.** Condition 6 (observe mode in Ahmad's session, for a stated period, with the file's
    growth tallied by `where`, `kind` and `decision`) waits for Ahmad's word. Findings 5 (`agents._spawn`,
    `lifecycle.raise_window`'s `xdotool` outside `PRIMITIVES` and `INTERNAL`), 6 (live ignores the grant's expiry and
    the step's time limit), 9's double count of nested primitives and 10 (who calls `assistant._create`) belong to
    A9; they do not change what the guard does while it is off or observing.
