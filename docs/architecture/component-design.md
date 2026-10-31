# Component design

One Python package, `src/voice_os/` (44 modules, about 15,300 lines), one
process, plus two kinds of helper processes: one Piper voice process kept for
the life of the window, and short-lived Tesseract, xdotool, xclip and xprop
calls. This page lists the parts by responsibility and the interfaces that
join them. Status words are defined in [system-overview.md](system-overview.md).

## Parts by responsibility

| Responsibility | Modules | Notes |
|---|---|---|
| Entry and lifecycle | `__main__.py`, `panel.py`, `lifecycle.py`, `paths.py` | `./voice-os` opens the window; `run`, `check`, `hear`, `memory`, `install`, `autostart` subcommands |
| Speech in | `listen.py`, `stt.py`, `panel.decode_hold` | Vosk small model; grammar pass for commands, free pass for names and lists |
| Speech out | `speech.py` | Piper (Ryan voice) through one kept process; espeak if Piper is missing |
| Understanding | `parse.py`, `controls.py`, `text.py`, `files.py` (`interpret`) | Deterministic. A phrase becomes one `Command`/`Control`, or nothing |
| Several steps | `agent.py` | `split_steps(text)` and `is_step(phrase)`; no model |
| Actor (mode router) | `ptt.py` (`Actor.accept`) | Stop/pause first, then dictation controls, approvals, dictation, steps, commands |
| Planning and running | `runtime.py`, `task.py` | `plan(text)` → `Task`; `Runtime.execute(task)` gates, runs, verifies, logs |
| Permission | `policy.py`, `registry.tier_for`, `registry.validate` | Tier comes from the registry, never from the phrase |
| Capabilities | `registry.py` (45 entries), `installcap.py` (add-on install, built separately) | Name → `Capability(tier, arguments, run, verify, timeout, retry, idempotent)` |
| Browser actions | `sites.py`, `pagecontrol.py`, `browse.py`, `extension.py`, `amo.py` | Allowlisted hosts; keys, OCR and window titles |
| Desktop actions | `desktop.py`, `apps.py`, `windows.py`, `clicks.py`, `copying.py`, `controls.py`, `media.py`, `sysinfo.py` | xdotool/wmctrl/xprop; EWMH window state; MPRIS via gdbus; wpctl; /proc |
| Text entry | `dictation.py` (Firefox, editors, VS Code), `writing.py` (Mousepad), `sites.PageDraft`, `dictate.py`, `forms.py` | Every insert proven and read back |
| Perception | `screen.py`, `a11y.py`, `dictation.window_in_use`, `contracts.observe` | OCR words with positions; AT-SPI where an app exposes it |
| Contracts | `contracts.py` | Typed `Observation`, `ActionRequest`, `ActionResult`, `Outcome` |
| Projects | `projects.py`, `files.py` | The approved project in view (VS Code title, GitHub title, last used); open one in VS Code |
| Records | `audit.py`, `recall.py`, `memwatch.py`, `session.py` | Audit JSONL (last 2,000 in memory, `mark`/`since`), memory log, the Mousepad session |
| Safety helpers | `cancel.py`, `revision.py`, `draft.py`, `resume.py` | Stop token; bounded offline edits; private drafts |

## Key interfaces

### Capability (registry.py)

```python
@dataclass
class Capability:
    name: str
    tier: int                 # 0 read, 1 navigate/edit, 2 confirm, 3 confirm by echo, 4 never
    timeout_s: float
    retry_limit: int
    idempotent: bool          # False for send_message and submit_form: never retried
    arguments: frozenset[str] # exact names; anything else is refused
    run: Callable             # run(arguments, runtime) -> str spoken reply
    verify: Callable          # verify(arguments, runtime, said) -> (bool, evidence)
```

`run` and `verify` share state only through `runtime.notes`. A capability that
is not in `CAPABILITIES` cannot run: `Runtime._begin_step` logs “unknown
capability” and stops.

### Task and Step (task.py)

`plan()` builds a `Task(id, goal, risk, steps, status, evidence)` whose
`Step` carries the capability name, arguments, expected result, timeout, retry
limit and idempotence copied from the registry. `task.status` moves through
`planned → awaiting_confirmation → verified | failed | blocked | preview |
expired | rejected | cancelled`.

### Text entry results (writing.py)

Dictation, the Mousepad writer and forms return
`WriteResult(said, verified, evidence, capability, chars, log, outcome, goal, tier)`.
`Actor._logged` turns it into an audit record. `outcome` replaces `said` in the
log when the reply holds text that must not be stored (a field's contents).

### Typed contracts (contracts.py)

```python
class Outcome(str, Enum):
    SUCCEEDED, FAILED, BLOCKED, CANCELLED, WAITING, UNKNOWN

Observation(captured_at, window_id, app_kind, app_label, title, source="window_manager")
ActionRequest(operation_id, capability, arguments, tier, idempotent)
ActionResult(outcome, said, evidence, capabilities)   # .done is True only for SUCCEEDED

observe(desktop) -> Observation               # the window under Voice OS
request_for(name, arguments, registry) -> ActionRequest | None
classify(audit_record) -> Outcome
result_from_records(records, said) -> ActionResult   # worst outcome wins; none -> UNKNOWN
```

These wrap the existing code; they do not replace the registry, the gate or
the audit log. Today `ptt._run_steps` and `scripts/acceptance_guide.py` judge
results through them. The blueprint's async `Executor` protocol
(validate/execute/verify/cancel) is **Planned**: today `run` and `verify` are
synchronous and cancellation is the shared `CancelToken`.

### Dictation engine (dictation.py)

`FieldDictation` owns one target window at a time: `start`, `confirm` (VS Code
question), `insert`, `delete_last_sentence`, `replace_last_word`, `undo`,
`select_all`, `next_field`, `read_field`, `change`/`clear` field, `can_send`/
`send`, `can_submit`/`submit`, `pause`/`resume`/`stop`. Every key goes through
`_still()` (same window in front, not stopped) and every edit through
`_check_target()` (same window and title; VS Code focus when exposed).

## Existing to target structure

The blueprint's folder layout (`input/`, `perception/`, `orchestration/` and so
on) is a direction, not a refactor to do now.

| Target area | Today | Gap |
|---|---|---|
| `input/` | `listen.py`, `stt.py`, `panel.decode_hold`, `speech.py` | No voice activity detection (push-to-talk instead) |
| `intelligence/` | `parse.py`, `controls.py`, `agent.py` | No model planner |
| `perception/` | `screen.py`, `a11y.py`, `contracts.observe` | No DOM; observation not attached to every step |
| `orchestration/` | `runtime.py`, `ptt._run_steps` | No task graph or durable state |
| `security/` | `policy.py`, `registry.py` | Approvals in three objects (see security.md) |
| `executors/` | capability `run` functions | Synchronous; no per-executor cancel |
| `verification/` | capability `verify` functions, `contracts.classify` | Evidence is a string, not a typed record |
| `memory/` | `session.py`, `config/*.txt`, `audit.py` | No SQLite store |
| `system/` | `memwatch.py`, `lifecycle.py`, `cancel.py` | No event bus (not needed yet) |
| `ui/` | `panel.py` | No task/resource dashboard |

**Migration rule:** keep `./voice-os` and the module names; add typed adapters
around stable modules (as `contracts.py` does); move code only after its tests
are in place.
