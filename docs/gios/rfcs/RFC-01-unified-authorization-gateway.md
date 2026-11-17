# RFC-01: Unified authorisation gateway

- **Status:** Draft — design approved, implementation not approved
- **Design approved by:** Ahmad, 2026-11-11. No code follows until Ahmad approves implementation, unit by unit (§6).
- **Amended:** 2026-11-16, §11 (C1's action registry: the effect kinds, the owner table, `authz.py` as C1's leaf), as
  Ahmad decided for C1 (`docs/gios/phase-c/C1_ACTION_REGISTRY.md` §9, Q5); it merges with C1's design on his word.
- **Code described:** `6c1265a` (`docs/gios-phase-b`, PR #45). Every `file:line` below was read at that commit.
- **Builds on:** ADR-0006 (Proposed; unchanged by this RFC), `docs/gios/phase-b/SECURITY_MODEL.md` §3 and §6,
  `docs/gios/phase-a/SECURITY_BOUNDARY_MAP.md` §2–§3, SPEC §9, AGENTS.md §4 ("Policy is code") and §6.
- **Written:** 2026-11-11 by Claude Code.

## 1. Problem, with evidence

Voice OS already has the pieces of an authorisation system: a tier computed in code, a gate, a broker of
single-use approvals and two audit trails. They are composed in **one** place only. Every other path that acts
composes its own subset.

| # | Evidence at `6c1265a` | Consequence |
|---|---|---|
| E1 | `policy.gate` (`policy.py:6-18`) has one call site: `Runtime._begin_step` (`runtime.py:587`). | Read-only and dry-run are decided by `gate` only for runtime steps; every other asker re-implements them or does not. |
| E2 | `Broker.ask` is called from five places: `runtime.py:633`, `forms.py:297` (fill, tier 2), `forms.py:577` (submit, tier 3), `writing.py:217` (draft revision, tier 2), `ptt.py:1191` (`Actor._ask_confirm`). `Broker.grant` from five: `runtime.py:494`, `forms.py:318`, `forms.py:376`, `writing.py:234`, `ptt.py:1216`. In all, 25 call sites mutate the broker (`ask`, `grant`, `reject`, `heard`, `cancel`, `open_lease`, `use_lease`, `end_lease`) across `runtime`, `forms`, `writing`, `ptt`, `panel`, `actorschedules` and `engine` (grep at `6c1265a`, listed in §7 T1). | Five askers; four choose their tier locally as a literal (`forms.py:298` `tier=2`, `forms.py:578` `tier=3`, `writing.py:218` `tier=2`, `ptt.py:1189` default `tier=2`). |
| E3 | `Actor._ask_confirm` (`ptt.py:1189-1197`) has seven callers: `ptt.py:361` (resume plan), `ptt.py:986` (autonomy plan), `ptt.py:1045` (run a model's plan), `ptt.py:1248` (forget task history, tier 3), `ptt.py:1373` (lease for "fix the failing tests"), `actorschedules.py:301` (create a schedule), `longtask.py:346` (resume a stored task). | None of them passes through `gate`. |
| E4 | "Forget my task history" (`ptt.py:1243-1249`) asks a tier-3 question and its action calls `self.tasks.forget(ids)`; the branch has no `read_only` or `dry_run` check (by reading; the read-only checks in `ptt.py` are at `611`, `613`, `653`, `1358`, `1854`, `1876`, none on this path). | **Finding:** in `--read-only` mode, "forget my tasks" then "approve submit" appears to delete stored task rows. Not run; the implementing unit must confirm it with a test first (§6, unit A6). |
| E5 | `forms.FormSession` checks `read_only` / `dry_run` itself, before the submit ask (`forms.py:572-575`) and again after each grant (`forms.py:324`, `380`); `writing.Writer` checks them per method (`writing.py:105`, `118`, `134`, `179`, `181`, `194`, `272`). | Correct today, but four hand-written copies of the rule `gate` states once. |
| E6 | `Runtime`, `FormSession` and `Writer` each fall back to a private `Broker()` when none is given (`runtime.py:210`, `forms.py:256`, `writing.py:47`); the prototype listen path builds a `Runtime` without one (`engine.py:184-190`, `engine.py:222`). | A component built without the shared broker has approvals Stop does not cancel (`ptt.Actor.halt` calls only its own `self.approvals.cancel`, `ptt.py:1079`; the listen path cancels its own at `engine.py:124`) and that the approval trail (`state/approvals.jsonl`, `ptt.py:252`) does not record. Today only the listen path is built that way. |
| E7 | `capability.run` is called at exactly one place, the step worker `runtime.py:793`. But desktop side effects are also produced outside any capability: field dictation (`dictation.py`, 6 calls to `desktop.key/type_text/paste_text/click`), the prototype `dictate.py` (5), `writing.py` (3), and form filling (through `forms`). | "Every privileged action passes one boundary" cannot be shown today: there is no single place where an effect is checked against a decision. |
| E8 | Revocation exists only as Stop (`Broker.cancel`, `approvals.py:179-182`, which also ends the lease), `reject` of one request (`approvals.py:172-177`), supersession (`approvals.py:122`) and lease expiry / use-up (`approvals.py:196-206`). | No per-capability or per-owner revocation; nothing is revocable while it runs except by Stop. |
| E9 | Two trails: `state/audit.jsonl` (step records, `runtime.py:845-875`, through `audit.redact`, `audit.py:132`) and `state/approvals.jsonl` (asks, grants, refusals, drops, lease events; ids, owner, capability, tier, digest only; `approvals.py:228-261`). Blocks and previews are recorded only in `audit.jsonl`, and only for runtime steps (`runtime.py:588-597`). | A refusal by a non-runtime asker is recorded only if that asker logs it itself. |

What works and must not be lost: the tier is computed in code (`registry.tier_for`, `registry.py:313-334`;
`_PRIVILEGED`, `registry.py:152`); approvals are single-use, bound to the digest of the exact prepared action,
expiring, superseded by a newer request and cancelled by Stop (`approvals.py:97-226`); the runtime recomputes the tier
and the prepared spec's digest when the words arrive (`runtime.py:488-495`); tier 3 is granted only by
"approve submit" and tier 4 by nothing (`approvals.PHRASES`, `approvals.py:41`; `Broker.ask` refuses any tier not in
`PHRASES`, `approvals.py:120-121`); hands-free needs her name for tier 3 (`handsfree.py:166-175`); the lease is tier 2
only, `LEASABLE` only, one project, bounded uses and time (`approvals.py:43`, `184-206`).

## 2. Goals and non-goals

**Goals (Ahmad's requirements, 2026-11-11):**

- G1. **One boundary.** Every privileged action — a runtime step, a form fill or submit, a draft replacement, an
  actor question whose approval runs something, a schedule's creation, a lease, field dictation's typing — obtains
  its permission from one function, `Gateway.authorise`, and runs only while holding the grant it returned.
- G2. **Deny by default.** Unknown capability, unknown owner, a tier that is not an `int` in 0–4, a missing digest,
  an exception anywhere inside the decision, a revoked scope: each is `block`.
- G3. **Capability-based authorisation.** What permits an action is a `Grant` — an unforgeable, scoped,
  single-use (or bounded-use) token the gateway issues and alone can validate — not a boolean a caller computes.
- G4. **Scoped permissions.** A grant names one capability, the digest of one exact prepared action, and optionally
  one target fingerprint and one project; a lease is the only multi-use grant and keeps today's bounds.
- G5. **User approval** unchanged: tier 2 by "approve" / "approve step", tier 3 by "approve submit", tier 4 never;
  15 s for runtime, form and draft asks, 30 s for actor questions.
- G6. **Audit trail** for every decision that is not a silent allow: asks, grants, refusals, blocks, previews,
  revocations, and effects attempted without a grant.
- G7. **Revocation.** Stop revokes every grant, request and lease (as today); the gateway can also revoke by
  capability or owner, and a revoked grant cannot start an effect.
- G8. **No alternate path.** Static tests (AST) and dynamic tests (a sentinel around every capability and every
  desktop effect) fail when an acting path skips the gateway.

**Non-goals:**

- No change to how a tier is computed (`registry.tier_for` stays the only source for registered capabilities).
- No change to `approvals.PHRASES`, the expiries, the lease bounds, the hands-free naming rule, or any spoken line,
  unless listed in §9.
- No OS sandbox, no cgroups, no new process. The gateway is in-process (ADR-0003: one flat package).
- No new persisted store for grants: grants live in memory and die with the process (as approvals do today).
- No change to consent (`report.AgentSettings` cloud switches) — RFC-03 types them; the gateway does not decide
  what may leave the machine. It *records* a cloud send as an effect (§4.6), it does not gate it in this RFC.
- Not the "model gateway" of the directive (`docs-GIOS/1.md` §10 Phase C); different concern.

## 3. Current decision path, kept

```text
words → refusal before planning → Runtime.plan → _bind → tier_for → gate → locate/snapshot → prepared spec
      → [lease?] → Broker.ask → (words) → Runtime.approve: tier_for again, spec digest again → Broker.grant
      → _run → _once worker → targets.changed / snapshot.drift → capability.run → verify → audit
```

The gateway replaces the four shaded steps (`gate`, lease use, `Broker.ask`, `Broker.grant`) with calls that do the
same thing in the same order, and adds one step (the grant held across `capability.run`). Nothing before
`tier_for` or after `capability.run` changes.

## 4. Detailed design

### 4.1 Modules (ADR-0003, ADR-0005)

| Module | Kind | May import | Holds |
|---|---|---|---|
| `src/voice_os/authz.py` | **leaf contract** (ADR-0005) | standard library only | `Verdict`, `Owner`, `EffectKind`, `AuthorisationRequest`, `Decision`, `Scope`, `Grant`, `Refusal`, `OWNER_TIERS`, `verdict_for()` (the body of today's `policy.gate`) |
| `src/voice_os/authgate.py` | the boundary | `voice_os.authz`, `voice_os.approvals`, `voice_os.paths`, standard library | `Gateway`, the effect guard (`current()`, `require()`), the guard mode |
| `src/voice_os/policy.py` | existing leaf, kept | `voice_os.authz` | `gate()` becomes `return verdict_for(tier, read_only=…, dry_run=…).value`; signature and strings unchanged, so nothing that imports it breaks |
| `src/voice_os/approvals.py` | existing, kept | unchanged | `Broker`, `Request`, `Lease`, `PHRASES`, `digest` — the gateway's store of waiting requests; its public methods are called only by `authgate` after migration |

`authgate` is not a leaf: it composes the broker. ADR-0006 says "a leaf module"; this RFC keeps the *contract* in a
leaf and lets the *boundary* import exactly three voice_os modules, each of which imports at most `paths`. A test
pins that set (§7, T7). Open question Q1.

### 4.2 Types (`authz.py`)

```python
class Verdict(str, Enum):           # values are policy.gate's strings, so stored "approval" values are unchanged
    ALLOW = "allow"; PREVIEW = "preview"; ASK = "confirm"; ASK_NAMED = "confirm_echo"; BLOCK = "block"

Owner = Literal["runtime", "forms", "writer", "actor", "field", "engine"]     # who asks; closed set
TierSource = Literal["registry", "code"]
EffectKind = Literal["keys", "pointer", "type", "clipboard", "spawn", "signal", "file_write", "cloud_send"]

# Tiers fixed in code for actions that are not registered capabilities (E2, E3). A request with source "code"
# must name a pair in this table, with a tier >= the table's. The table only raises, never lowers.
OWNER_TIERS: Mapping[tuple[Owner, str], int] = MappingProxyType({
    ("forms", "fill_form"): 2, ("forms", "submit_form"): 3, ("writer", "replace_text"): 2,
    ("actor", "run_plan"): 2, ("actor", "resume_plan"): 2, ("actor", "resume_task"): 2,
    ("actor", "create_schedule"): 2, ("actor", "lease"): 2, ("actor", "forget_tasks"): 3,
    ("field", "dictate_text"): 1,
})

@dataclass(frozen=True)
class AuthorisationRequest:
    owner: Owner
    capability: str
    tier: int | None                 # None (tier_for found no capability) is BLOCK
    tier_source: TierSource          # "registry": the caller passed registry.tier_for(...); "code": OWNER_TIERS
    arguments: Mapping[str, Any]     # digested with approvals.digest, exactly as today; never stored or logged
    summary: str                     # what the person hears; never stored or logged
    seconds: float                   # 15.0 or 30.0 today; checked against ALLOWED_SECONDS = {15.0, 20.0, 30.0}
    read_only: bool
    dry_run: bool
    task_id: str = ""
    step_id: str = ""
    project: str = ""                # lease scope; "" for none
    target: str = ""                 # targets fingerprint when the step is bound; "" for none
    unattended: bool = False         # a schedule's fire: never spends a lease (runtime.py:624-631 today)
    on_drop: Callable[[], None] | None = None

@dataclass(frozen=True)
class Scope:
    capability: str
    digest: str                      # approvals.digest(arguments)
    target: str = ""
    project: str = ""

@dataclass(frozen=True, eq=False)    # identity, not equality: a copy is not the grant
class Grant:
    grant_id: str                    # uuid4 hex[:12], as Request ids today
    owner: Owner
    scope: Scope
    tier: int
    via: Literal["auto", "spoken", "lease"]
    expires_at: float                # monotonic; auto grants live for the step's timeout + the worker's grace
    uses: int = 1                    # > 1 only via a lease

@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    tier: int                        # 4 when the request was refused for an unknown tier
    reason: str                      # closed set: "ok", "tier4", "unknown", "read_only", "dry_run", "revoked",
                                     # "owner_tier", "seconds", "error", "lease"
    grant: Grant | None = None       # set for ALLOW (auto or lease)
    request: Any = None              # the approvals.Request waiting, for ASK / ASK_NAMED

@dataclass(frozen=True)
class Refusal:
    why: str                         # approvals.GONE | EXPIRED | PHRASE | CHANGED | "revoked"

def verdict_for(tier: int, *, read_only: bool, dry_run: bool) -> Verdict   # policy.gate's body, unchanged order
```

`Grant` is `eq=False` and the gateway validates a grant by **identity** against its own table of live grants
(`self._live[grant.grant_id] is grant`). A `Grant(...)` built anywhere else is not in the table, so it is refused;
an AST test also forbids constructing `Grant(` outside `authgate.py` (T3). This is the capability-token property:
holding the object the gateway issued is the permission; there is no other way to obtain one.

### 4.3 The gateway (`authgate.py`)

```python
class Gateway:
    def __init__(self, broker: Broker, *, registry_tier: Callable[[str], int | None],
                 record: Callable[[dict[str, Any]], None] | None = None,
                 clock: Callable[[], float] = time.monotonic) -> None
    def authorise(self, request: AuthorisationRequest) -> Decision
    def confirm(self, decision: Decision, phrase: str, arguments_now: Mapping[str, Any],
                tier_now: int) -> Grant | Refusal
    def reject(self, decision: Decision) -> bool
    def heard(self, decision: Decision) -> bool                 # Broker.heard, unchanged semantics
    def waiting(self, owner: Owner | None = None) -> Any        # Broker.waiting, for handsfree and the panel
    def open_lease(self, grant: Grant, *, project: str, capabilities: frozenset[str], uses: int,
                   seconds: float) -> None                      # Broker.open_lease's checks, unchanged
    def executing(self, grant: Grant, effect_scope: frozenset[EffectKind]) -> ContextManager[None]
    def revoke(self, *, capability: str | None = None, owner: Owner | None = None, reason: str) -> int
    def stop(self, reason: str = "stopped") -> None             # Broker.cancel + revoke(all) + end lease
```

`registry_tier` is `lambda name: CAPABILITIES[name].tier if name in CAPABILITIES else None`, injected at the
composition root so `authgate` does not import `registry` (which would put it inside the 62-module component).

**`authorise(request)`**, in this fixed order; any exception inside is caught and returned as `BLOCK, "error"`:

1. `tier` is `None`, not an `int`, or outside 0–4 → `BLOCK, "unknown"` (G2).
2. `tier_source == "code"`: the pair `(owner, capability)` must be in `OWNER_TIERS` and `tier >= OWNER_TIERS[...]`;
   if the capability is also registered, `tier = max(tier, registry_tier(capability))` (so `forms`' `submit_form`
   can never be below the registry's 3, `registry.py:1104`). Otherwise `BLOCK, "owner_tier"`.
3. `request.seconds not in ALLOWED_SECONDS` → `BLOCK, "seconds"` (keeps the expiries code constants).
4. The scope `(capability, owner)` is revoked (§4.5) → `BLOCK, "revoked"`.
5. `verdict = verdict_for(tier, read_only, dry_run)` — exactly `policy.gate` today.
6. `PREVIEW` / `BLOCK` → returned with no grant; recorded (§4.7).
7. `ALLOW` → an auto grant (`via="auto"`, `uses=1`) for `Scope(capability, digest(arguments), target, project)`.
8. `ASK` and not `unattended` → `Broker.use_lease(capability, project, tier)` exactly as `runtime.py:628`; a lease id
   gives `ALLOW, "lease"` with a `via="lease"` grant.
9. `ASK` / `ASK_NAMED` → `Broker.ask(owner, capability=…, arguments=…, tier=…, summary=…, seconds=…, …)`, exactly
   the arguments the callers pass today; the `Request` goes back in the decision.

**`confirm(decision, phrase, arguments_now, tier_now)`** is `Broker.grant(decision.request, phrase, capability,
arguments_now, tier_now)` and returns its refusal unchanged (`GONE`, `EXPIRED`, `PHRASE`, `CHANGED`), plus
`"revoked"` when the scope was revoked while it waited. On `""` it issues a `via="spoken"` grant. The caller
recomputes `tier_now` and `arguments_now` exactly as `runtime.approve` does today (`runtime.py:488-495`): the gateway
does not compute them because only the caller can prepare the action again.

**`executing(grant, effect_scope)`** is the only way to act:

- on enter: the grant must be live (in the table, not revoked, not expired, `uses > 0`); one use is spent; the grant
  is set in a `contextvars.ContextVar` together with the effect kinds it permits;
- on exit: the variable is reset; a grant with no uses left is removed from the table;
- it is entered **inside the step worker**, around `capability.run` (`runtime.py:793`), because `threading.Thread`
  does not inherit context variables; a capability that starts its own thread passes the context with
  `contextvars.copy_context().run` (the guard reports any that do not, §4.6).

### 4.4 Where each caller calls it

| Caller today | After | Tier source | Grant held across |
|---|---|---|---|
| `Runtime._begin_step` `gate` (`runtime.py:587`), lease (`628`), ask (`633`) | `authorise(owner="runtime", tier=tier_for(...), tier_source="registry", arguments=_approval_arguments(step), unattended=scheduled is not None, …)` | registry | `capability.run` in `_once`'s `body` (`runtime.py:793`) |
| `Runtime.approve` `grant` (`runtime.py:494`) | `confirm(decision, normalize(text), {"spec_digest": …}, tier)` — same digest input as today | registry | same |
| `FormSession._ask_fill` / `approve_fill` (`forms.py:297`, `318`) | `authorise(owner="forms", capability="fill_form", tier=2, tier_source="code", …)` / `confirm` | code | the fill's key presses |
| `FormSession` submit ask / grant (`forms.py:577`, `376`) | same, `submit_form`, tier 3 | code (raised to registry 3) | the submit click |
| `Writer` revision ask / grant (`writing.py:217`, `234`) | same, `replace_text`, tier 2 | code | `_replace_revision` |
| `Actor._ask_confirm` / `_answer_confirm` (`ptt.py:1189-1225`) | same, owner `actor`, the caller's capability name and tier; signature of `_ask_confirm` unchanged so its seven callers (E3) do not change | code | `action()` |
| `Actor` lease (`ptt.py:1366`) | `gateway.open_lease(grant, …)` with the spoken grant of the `lease` question | code | the fix loop; each leased step still calls `authorise` and gets a `via="lease"` grant |
| field dictation typing (`dictation.py`) | `authorise(owner="field", capability="dictate_text", tier=1, tier_source="code", …)` per phrase; read-only blocks it through `verdict_for` | code | the typing of one phrase |
| send / submit after dictation | unchanged: already a runtime step (`runtime.send_task`, `runtime.py:1059-1068`) | registry | — |
| `Actor.halt` (`ptt.py:1079`) `approvals.cancel("stopped")` | `gateway.stop("stopped")` | — | — |
| read-only accessors: `handsfree.py:170`, `247`; `panel.py:1063`; `ptt.py:334`, `781`, `1292`; `supervise.py:395`; `actorschedules.py:100`, `187` (`waiting()` / `.current`) | `gateway.waiting()` / `gateway.current` (read only, unchanged results) | — | — |
| prototype listen path (`engine.py:184`, `222`) | its `Runtime` receives a `Gateway` built in `Engine.__init__` with the approvals trail (Q2) | registry | as runtime |

The spoken lines stay with the callers ("Say approve to …", "Say approve submit to submit the form. I have not
submitted it.", "Revision preview: … Say approve within 15 seconds, or reject."): the gateway returns a decision,
never words. That is what keeps G5 and the approval phrases byte-for-byte.

### 4.5 Revocation

- `stop()` = today's `Broker.cancel` (request dropped, its `on_drop` called, lease ended) **plus** every live grant
  removed. A worker inside `executing` keeps running only until its next effect (§4.6) or its cancel token check,
  whichever comes first; the token is cancelled by `Actor.halt` as today (`ptt.py:1084`).
- `revoke(capability=…, owner=…)` removes matching live grants, drops a matching waiting request, ends a lease that
  covers the capability, and adds the pair to an in-memory revoked set that `authorise` checks (step 4) until
  `stop()` or process end clears it. No spoken phrase calls it in this RFC (Q5); its first users are `stop()` and
  tests. A persistent deny list is a narrowing-only parameter for RFC-03, not this RFC.
- Revocation never widens: there is no "un-revoke" other than the end of the process or `stop()`'s reset, which
  only returns to today's defaults.

### 4.6 The effect guard: proving there is no other path

A static test can show that nobody *asks* outside the gateway; it cannot show that nobody *acts* without asking. The
guard closes that gap at the points where Voice OS changes the world.

```python
def current() -> tuple[Grant, frozenset[EffectKind]] | None
def require(kind: EffectKind, where: str) -> None   # where = "module.function", never argument values
MODE: Literal["off", "observe", "enforce"]          # module constant; "observe" first (unit A8), "enforce" later
```

`require` is called at the top of each effect primitive:

| Effect | Primitive (at `6c1265a`) |
|---|---|
| keys | `Desktop.key` (`desktop.py:157`) |
| pointer | `Desktop.click` (`110`), `point` (`118`), `click_word` (`124`), `press_button` (`139`) |
| type | `Desktop.type_text` (`313`), `paste_text` (`307`) |
| spawn | `CancelToken.track` (`cancel.py:94`), where every process a step starts is registered for Stop; and the starters that bypass it or run long: `agentjobs.Board.start` (`agentjobs.py:867-894`), `devtools.execute_tests` (`devtools.py:181-188`), `commands.run_command` (`commands.py:576`, `Popen` at `607`) |
| file_write | `fileops` batch writes, `patches`, `makefiles` (the capabilities that write user files) |
| cloud_send | `CloudModel.ask` (`llm.py:334`), recorded only (consent stays the existing check) |

Exempt by name (a fixed tuple in `authgate`, reviewed like `OWNER_TIERS`): `Desktop.release_modifiers`
(`desktop.py:161`, a safety action of Stop, `ptt.py:1090-1095`), Stop's process signals (`cancel.py`,
`procctl.send_signal`, `agentjobs.stop_all`), reads.

In `observe` mode an effect with no current grant, or of a kind the grant does not permit, appends one record to
the approvals trail (`event: "unauthorised_effect"`, `where`, `kind`, the owner if known; no arguments) and goes on.
In `enforce` mode it raises `Unauthorised` (a `RuntimeError` subclass; the step worker already turns any exception
into `box["error"]`, `runtime.py:797-798`, so the step fails closed and is logged). Moving from observe to enforce
is behaviour change BC-6 and needs Ahmad's word.

Read effects (window titles, OCR, `xdotool getwindowpid`) are not guarded: tier 0 needs no grant (SPEC §9).

### 4.7 Audit

- `state/approvals.jsonl` keeps its format (`approvals.py:236-247`); keys are only added (ADR-0009's rule for the
  audit log, applied to this trail too). New `event` values: `blocked`, `previewed` (for non-runtime owners, and
  for runtime steps in addition to the existing `audit.jsonl` record), `revoked`, `unauthorised_effect`, and
  `granted_auto` only for leased steps (auto grants of tier 0–1 are not written: they are already in `audit.jsonl`
  as `approval: "not_required"` and writing them would multiply the trail). BC-4.
- `state/audit.jsonl` is unchanged. The step record's `approval` field keeps its values (`not_required`, `pending`,
  `spoken`, `lease <id>`, `rejected`, `expired`, `cancelled`).
- Neither trail ever holds `arguments` or `summary` (both may hold dictated or page text); only `approvals.digest`.

### 4.8 Data flow after migration

```mermaid
flowchart TD
    C["caller (runtime / forms / writer / actor / field / engine)"] -->|"AuthorisationRequest<br/>tier from tier_for or OWNER_TIERS"| A["Gateway.authorise"]
    A -->|"block / preview"| R["refused or previewed; recorded"]
    A -->|"allow (tier 0-1) or lease"| G["Grant (auto / lease)"]
    A -->|"ask / ask_named"| B["Broker.ask: single use, digest, expiry, supersede"]
    B --> W["person: 'approve' / 'approve submit' (hands-free: her name for tier 3)"]
    W --> F["Gateway.confirm: tier and digest recomputed by the caller"]
    F -->|"refusal"| R
    F --> G
    G --> X["Gateway.executing(grant): live? spend one use; set context"]
    X --> E["capability.run / fill / submit / replace / action()"]
    E --> P["effect primitives: require(kind)"]
    S["Stop"] -->|"Gateway.stop"| B
    S --> G
```

## 5. Invariants this RFC adds to SECURITY_MODEL §6

- I-A1. `authgate` is the only module that calls `Broker.ask`, `grant`, `reject`, `heard`, `open_lease`,
  `use_lease`, `cancel`, and the only module that calls `policy.gate` / `verdict_for`.
- I-A2. `Grant` is constructed only in `authgate`; a grant is valid only by identity in the gateway's table.
- I-A3. `capability.run` is called only inside `Gateway.executing`.
- I-A4. One `Gateway` per process; every component of an `Actor` (or an `Engine`) holds the same one.
- I-A5. `OWNER_TIERS` and the effect exemptions only change in a reviewed commit that names the change; a tier in
  `OWNER_TIERS` is never lowered.

## 6. Migration, unit by unit

Each unit is one branch, one PR, Ahmad's gate before merge (MIGRATION_STRATEGY §5). `ptt.py` changes are net zero
or negative (ADR-0002: 1,945 lines, `tests/test_size_budget.py:15`). Every unit runs, in addition to its own tests,
`test_m2 test_approvals test_task_approvals test_prepared_specs test_target_binding test_autonomy test_handsfree
test_form_submit test_form_fill_target test_revision test_schedules test_longtask test_cancel_safety test_size_budget`,
`mypy --strict src`, `ruff check src tests scripts`, `scripts/capability_catalog.py --check`.

| Unit | Change | New tests | Acceptance |
|---|---|---|---|
| **A1** | `authz.py` leaf; `policy.gate` delegates to `verdict_for` | `tests/test_authz.py`: leaf AST test (pattern of `tests/test_lifecycle_states.py:342-347`); `verdict_for(t, r, d).value == old_gate(t, r, d)` for t ∈ −1…6, all r, d (old body copied into the test as the oracle); `OWNER_TIERS` values ≥ 1 and pairs fixed (equality with a literal) | `test_m2`, `test_approvals` unchanged; no other file touched |
| **A2** | `authgate.Gateway` wrapping a `Broker`; built in `Actor.__init__` (`ptt.py:252`) and passed where `approvals=self.approvals` is passed today (`ptt.py:262` writer, `290` runtime, `309` forms); `Actor.approvals` kept as a read-only alias to the broker for `handsfree` and the panel | `tests/test_authgate.py`: deny-by-default table (tier None, 5, "2", unknown owner pair, bad seconds, revoked, exception in `registry_tier`) → `BLOCK`; `confirm` returns each broker refusal unchanged; forged `Grant` refused; grant used twice refused; `stop()` refuses every live grant; identity test I-A4; **ratchet test** T1 with today's call sites allowlisted (§7) | all listed suites unchanged; `ptt.py` lines ≤ 1,945 |
| **A3** | `Runtime` uses `authorise` / `confirm`; `capability.run` inside `executing` (`runtime.py:793`) | sentinel T6 over the runtime suites: every `Capability.run` call sees a live grant for its own name with tier ≥ its `tier_for`; ratchet T1 drops `runtime.py`'s four sites | `test_m2`, `test_task_approvals`, `test_prepared_specs`, `test_target_binding`, `test_autonomy` (lease), `test_schedules` (unattended never spends a lease) unchanged |
| **A4** | `forms` asks and grants through the gateway | read-only and dry-run at fill/submit: same words as today (`forms.py:324-326`, `380-382`, `572-575`) | `test_form_submit`, `test_form_fill_target` unchanged |
| **A5** | `writing` revision through the gateway | read-only revision refused before the ask; reply unchanged where today's checks already refuse | `test_revision` unchanged |
| **A6** | `Actor._ask_confirm` / `_answer_confirm` / lease through the gateway (net-negative in `ptt.py`) | **first a failing test** for E4 (read-only "forget my tasks" + "approve submit" must not delete); then BC-1, BC-2 tests | `test_longtask`, `test_schedules`, `test_autonomy`, `test_task_approvals`, `test_supervise`, `test_handsfree` unchanged except the BC-1/BC-2 cases Ahmad approved |
| **A7** | field dictation typing as `dictate_text` (tier 1, code) | read-only refuses typing with today's words (`field.read_only` checks) | `test_dictation`, `test_send_verification` unchanged |
| **A8** | effect guard in `observe` mode at the primitives of §4.6 | the full suite under a recorder: count of `unauthorised_effect` records, by `where`; list committed in the unit's testlog | measurement only; no behaviour change; every listed `where` is either migrated (A3–A7) or added to the exemptions with a reason |
| **A9** | `enforce` for keys, pointer, type (BC-6) | each primitive raises outside `executing`; a step whose grant was revoked mid-run fails closed | needs Ahmad's word; full suite and the benchmark injection workflows pass |
| **A10** | remove the private `Broker()` fallbacks (`runtime.py:210`, `forms.py:256`, `writing.py:47`): the gateway is a required argument; ratchet allowlists empty | ratchet T1–T5 at zero exceptions | the listed suites pass with fixtures that build one `Gateway` |

Rollback (every unit): revert the unit's commits. No persisted format changes except the new `approvals.jsonl`
event names (A2–A8), which older code never reads (the trail is written, not read back, `approvals.py:249-261`), so a
revert leaves a readable file. The effect guard has `MODE = "off"` as an immediate, one-line rollback for A8/A9.

## 7. Threat model and bypass tests

| Threat | Today's control | Gap | Gateway control | Test |
|---|---|---|---|---|
| A new acting path asks the broker directly, skipping `gate` (read-only ignored) | review | E1, E2 | I-A1 | **T1** ratchet: an AST walk of `src/voice_os/*.py` finds calls `X.ask/grant/reject/heard/open_lease/use_lease/cancel(` where `X` ends in `approvals` or is a `Broker`, and calls of `gate(`; the set must equal an allowlist that only shrinks (today, mutating: `runtime.py` 494, 534, 628, 633 and `gate` at 587; `forms.py` 284, 297, 318, 365, 376, 577, 666; `writing.py` 217, 234, 250; `ptt.py` 1079, 1191, 1211, 1214, 1216, 1345, 1348, 1366, 1371; `panel.py` 1070; `actorschedules.py` 202; `engine.py` 124 — 26 sites; read accessors `waiting`/`current` are allowed anywhere), and is empty after A10 |
| A path acts with no ask at all (a new module typing or clicking) | review | E7 | I-A3 + effect guard | **T5** ratchet: modules that call a `Desktop` effect method (16 at `6c1265a`: agents, browse, choose, clicks, copying, dictate, dictation, extension, folderpick, hints, keyactions, menus, pagecontrol, sites, webplace, writing) and modules that import `subprocess` (22) are pinned lists; a new member fails until reviewed. **T6** sentinel (dynamic): every `Capability.run` and every guarded primitive asserts `current()`; zero violations over the suites of §6 |
| A forged or replayed permission | single-use requests | — | I-A2, identity check, uses | **T3** AST: `Grant(` only in `authgate.py`. Unit: a dataclass copy (`dataclasses.replace(grant)`) is refused; a grant entered twice is refused |
| A tier lowered by a caller | `tier_for` | code-tier askers choose literals (E2) | `OWNER_TIERS` raise-only + registry max | Unit: `submit_form` with code tier 2 → 3; unlisted `(owner, capability)` → `BLOCK` |
| Page / file / model text approving or naming a tier | tiers in code; phrases from speech | — | unchanged: the gateway takes the tier from code and the phrase from `confirm`'s caller, which passes only the person's normalised words | existing `test_injection`, `test_cross_safety`, benchmark `page-text-orders`, `file-text-orders` unchanged; RFC-02 types the inputs |
| Overheard "approve submit" | hands-free naming (`handsfree.py`) | — | unchanged (`waiting()` passes through) | `test_handsfree` unchanged |
| An approval spent on a changed action | digest + recomputed tier | — | unchanged (`confirm` = `Broker.grant`) | `test_prepared_specs`, `test_target_binding` |
| Effects after Stop | token, broker cancel | grants are not objects today | `stop()` empties the grant table; guard refuses in enforce mode | Unit: `stop()` between `confirm` and `executing` → refused; A9: revoked mid-run fails at the next effect |
| A second broker Stop does not reach | — | E6 | I-A4, A10 | **T4**: build an `Actor` with fakes and assert `runtime.gateway is forms.gateway is writer.gateway is actor.gateway` (and `field.gateway` from A7; `FieldDictation` holds no broker today, `ptt.py:264`) |
| The gateway itself throws | — | — | step 0 of `authorise`: exception → `BLOCK` | Unit: `registry_tier` raising → `BLOCK, "error"` |
| `authgate` grows dependencies and joins the runtime tangle | — | — | pinned imports | **T7**: AST — `authgate`'s `voice_os` imports ⊆ {`authz`, `approvals`, `paths`}; `authz` imports none |

T1, T3, T5 and T7 are static and run in under a second; T6 is dynamic and runs inside the existing suites (a
fixture, not a new suite). A mutation check is part of A3's acceptance: deleting the `executing` wrapper in a
scratch copy must make T6 fail (the pattern of the Phase C unit 1 mutation check, `docs/log.d/2026-11-11-gios-phase-b.testlog.md`).

## 8. Compatibility

- `policy.gate`'s signature and return strings are unchanged; `audit.jsonl` and its readers (`recall`, `classify`,
  `supervise`, "what failed") are unchanged.
- `approvals.Broker` keeps every public method; after A10 only `authgate` calls the mutating ones.
- Approval phrases, expiries, lease bounds, hands-free rule, spoken lines: unchanged.
- `approvals.jsonl` gains event names only (BC-4).
- Packs: a pack capability is a registered capability; it runs through `Runtime`, so it needs no change. A pack that
  calls a `Desktop` effect outside its `run` would show up in A8's measurement.

## 9. Behaviour changes (each needs Ahmad's approval before its unit merges)

| # | Change | Where it is heard / seen | Unit |
|---|---|---|---|
| BC-1 | Read-only mode refuses an actor question whose action would act (forget task history, create a schedule, the fix lease) **before asking**, with "Read only mode will not …". Today forget is asked and appears to run (E4). Resume / run-plan questions are still asked in read-only mode, because their steps are each gated (no change there) | spoken reply in `--read-only` | A6 |
| BC-2 | Dry-run: the same questions answer with a preview ("I would …") instead of asking, as `actorschedules.py:298-299` and `ptt.py:1358-1359` already do for two of them | spoken reply in `--dry-run` | A6 |
| BC-3 | Forms fill in read-only is refused before its ask rather than after the grant (submit already is, `forms.py:572`) | one fewer "Say approve" in read-only mode | A4 |
| BC-4 | `state/approvals.jsonl` gains events `blocked`, `previewed`, `revoked`, `unauthorised_effect` | file contents | A2–A8 |
| BC-5 | The listen path's approvals are written to `state/approvals.jsonl` and cancelled by its Stop through one gateway (today its `Runtime` has a private, untrailed broker, `engine.py:184-190`) | file contents; listen path only | A2/A10 (Q2) |
| BC-6 | Effects without a grant are refused (`enforce`), first for keys, pointer, typing | a step that today acts outside a grant fails with its usual failure line | A9 |
| BC-7 | A capability started in its own thread without `copy_context` would lose its grant in `enforce` mode | step failure | A9 (A8 measures whether any exist) |

Not changed, stated because the directive's history mentions it (`docs-GIOS/1.md` §0): the add-on install stays tier 3
with "approve submit" (`installcap.py:192-196`).

## 10. Open questions for Ahmad

- **Q1.** May `authgate.py` import `approvals`, `paths` and the leaf `authz` (contract in a leaf, boundary not), or
  must the boundary itself be a strict leaf (the broker passed in as an untyped object)? *Recommendation: the split as
  written; a strict leaf would need a `Protocol` with one implementation, which AGENTS.md §4 forbids.*
- **Q2.** The prototype `voice-os listen` path (ADR-0006 consequence): give its `Runtime` the gateway and the trail
  (BC-5), or refuse tier ≥ 1 there? *Recommendation: the gateway; it already gates through `Runtime`.*
- **Q3.** Approve BC-1 and BC-2 (read-only / dry-run for actor questions)? *Recommendation: yes; E4 is a gap.*
- **Q4.** Enforcement scope of the effect guard (BC-6): keys/pointer/type first, then spawn and file writes in a
  later unit, or all at once? *Recommendation: keys/pointer/type first.*
- **Q5.** A spoken revocation ("Layla, cancel approvals" / "end the lease") now, or only Stop and reject?
  *Recommendation: none now; Stop already revokes everything and a new phrase is a new grammar entry to test.*
- **Q6.** Record `blocked` / `previewed` decisions in `approvals.jsonl` (BC-4)? *Recommendation: yes; keys only
  added, no reader changes.*

## 11. Amendment 1 (2026-11-16): C1's action registry

Ahmad's decision Q5 for C1 (`docs/gios/phase-c/C1_ACTION_REGISTRY.md` §9) was "Approve with amendment": "Define
explicit local, external, cloud, filesystem, UI, memory and irreversible effects", and "Complete the RFC-01 amendment
before implementation depends on it". This section is that amendment. It changes:
- the types of §4.2;
- what `authz.py` holds (§4.1);
- what unit A1 adds (§6);
- and it brings A2's refusal of an unlisted pair and the T5 ratchet (§7) forward.

The gateway (§4.3), the effect guard (§4.6), the behaviour changes (§9) and the open questions (§10) are unchanged.
The line numbers above are still those of `6c1265a`.

**`EffectKind`.** The eight kinds of §4.2 keep their names. C1's contracts declare a kind for any use, a passing one
included, and add four kinds that no guard checks:
- `memory`: the action's purpose is to change what Voice OS keeps about the person. It takes over
  `Capability.stores` (F1, PR #49), as `DECISIONS_NEEDED.md` asks under "Changed since the RFCs were written". It
  covers the same six capabilities at `8fbc3bb`.
- `network`: any request that leaves the machine other than `cloud_send`, such as an address, a search, a message, a
  form, an add-on store, a package index or a git remote.
- `settings` and `schedule`: Voice OS's own settings and schedules. Only paths outside the runtime produce them today,
  so they are kinds of C1's test-held table. `EffectKind` in `src/` gains them only when something there produces them
  (ADR-0001). It gains `memory` and `network` with C1.1.

C1 defines `cloud_send` by what leaves the machine, whatever the means: content (the person's words, a page's text,
files, results) sent to a model provider. The means can be `CloudModel.ask`, the Claude API, or a coding agent that
sends a repository to its provider. The guard keeps its primitives (§4.6): for `cloud_send` it sees `CloudModel.ask`
only. It has no primitive for `signal` or `network`, and it exempts Stop's signals by name. C1's `signal` is a signal
to a process the action did not start; ending its own helper on a timeout is not one. Q4, the guard's scope, is
unaffected.

**Ahmad's seven effect classes.** Every contract states its effects, since the field has no default.
- Local computation is the empty set, with `spawn` or `signal` for local processes.
- UI interaction is `keys`, `pointer`, `type` and `clipboard`.
- Filesystem changes are `file_write`.
- Memory changes are `memory`, with `settings` and `schedule` for Voice OS's own state.
- Cloud disclosure is `cloud_send`.
- External communication is `network`.
- Irreversible operations are not a kind. Every contract states `reversible` ("yes", "partial" or "no").

The first and the last of these are readings for Ahmad to confirm (C1 §9, Q5).

**`OWNER_TIERS` is C1's owner table.** It is one table, raise-only as in §4.2.
- It adds `("actor", "rewrite_draft"): 2`. That is the cloud rewrite's question, which F1 named in
  `policy.ACTOR_QUESTIONS` after this RFC was written.
- It keeps `("field", "dictate_text"): 1` for A7, which gives the pair a reader. Until then the pair stays in C1's
  test-held table, and `src/` holds the ten pairs that ask.
- C1.3 brings one rule of A2 forward: where an owner action asks, a pair that is not listed is refused in every mode.
  That is what Ahmad's Q7 for C1 asks for ("fail closed at runtime"). In read-only and dry-run mode the mode refusal
  keeps its place and its words.

**`authz.py` is C1's leaf module.** C1.1 creates it with `EffectKind` and C1's `CONTRACT_SCHEMA`. Later C1 steps add the
category set (C1.2), the owner table (C1.3) and `ArgSpec` (C1.4), each with its reader. The owner table's `Owner` set
holds only the owners that ask in `src/` today, actor, forms and writer; runtime, field and engine join when A2, A3 and
A7 give them a caller (ADR-0001). A1 no longer creates the module: it adds `Verdict` and `verdict_for`, which
`policy.gate` then calls. The request and grant types (`AuthorisationRequest`, `Scope`, `Grant`, `Decision`, `Refusal`)
are not part of C1: they land with the gateway's units, A2 and A3, where their first runtime caller is (ADR-0001). A1's
equality test pins the owner table as amended here.
