# RFC-03: Typed, versioned configuration with secrets kept apart

- **Status:** Draft — design approved, implementation not approved
- **Design approved by:** Ahmad, 2026-11-11. No code follows until Ahmad approves implementation, unit by unit (§6).
- **Code described:** `6c1265a` (`docs/gios-phase-b`, PR #45). Every `file:line` below was read at that commit.
- **Builds on:** ADR-0008 (Proposed; unchanged by this RFC), ADR-0009 (persisted formats), ADR-0001 (types with
  users), ADR-0005 (leaves), `docs/gios/phase-b/PARAMETER_SCHEMA.md` (the parameter table, which this RFC adopts as
  schema version 1), AGENTS.md §4 ("Secrets: never in code, logs, prompts or memory. API keys come from environment
  variables or `~/.config/voice-os/.env` (gitignored, mode 600)"). Shares the leaf `secretshape` with RFC-02 (U0).
- **Written:** 2026-11-11 by Claude Code.

## 1. Problem, with evidence

### 1.1 Eight loaders, eight dialects, silent failure

| File | Loader (at `6c1265a`) | Dialect | On a bad or unknown line |
|---|---|---|---|
| `config/agent.txt` | `report.load_settings` (`report.py:64-95`) → `AgentSettings` (`report.py:49-61`) | `name value…`, `#` comments anywhere, every token case-folded, a later line wins, `route <purpose> <providers…>` for purposes in `PURPOSES` (`report.py:44`), booleans `yes/no/true/false/on/off` (`report.py:81-83`), `autonomy` only `auto`/`plan` (`report.py:85-87`), `providers` any tokens | default kept, silently |
| `config/agent.txt` (same file) | `motion.load_motion` (`motion.py:40-63`) → `MotionSettings` | name and first value case-folded; integers by `str.isdigit` and clamped above only (`motion.py:53-55`: 1200, 200, 400); `animate` is false only for `no/off/false` (`motion.py:57`) — a different boolean rule from `report` | default kept, silently; each loader ignores the other's names, so neither can report an unknown one |
| `config/approved-roots.txt` | `files.load_library` (`files.py:190-214`) | `name path` split on any whitespace, name `_NAME` (`files.py:145`), duplicate names dropped, path through `_allow_root` (`files.py:657-672`: no `~`, no `..`, must be a directory, not banned, not the home folder) | line skipped, silently; a missing default file means "this repository only" (`files.py:194-196`) |
| `config/cloud-models.txt` | `llm.model_overrides` (`llm.py:258-269`), `llm.model_fallbacks` (`llm.py:244-255`) | `provider model [fallback…]`, provider case-folded, at most four fallbacks (`parts[2:6]`) | skipped |
| `config/local-model.txt` | `assistant.local_settings` (`assistant.py:175-185`) | the first non-comment line: `model [url]`, case kept | defaults `LOCAL_MODEL`, `LOCAL_URL` |
| `config/spoken-names.txt` | `parse.spoken_names` (`parse.py:499-512`) | one lower-case name per line, `[a-z]+( [a-z]+){0,3}`, at most 40, duplicates dropped | skipped |
| `config/github-owner.txt` | `browse.github_owner` (`browse.py:424-430`) | the whole file, stripped, must match `_OWNER` (`browse.py:34`); **no comments** (a `#` line makes the file invalid) | `None` |
| `state/settings.json` | `lifecycle.load_settings` (`lifecycle.py:130-135`), written by `save_settings` (`lifecycle.py:138-139`, `paths.write_private`) | JSON object: `hands_free`, `ui`, `browser_bridge`, `asked_autostart` | a non-object or unreadable file is `{}` |

Readers re-read on every use, with exceptions: `report.load_settings()` is called at each point of use (`codehelp.py:222`,
`awareness.py:130`, `choose.py:392`, `llm.py:732`, `765`, `registry.py:1137`, `rewrite.py:46`, `88`, `ptt.py:984`,
`990` via `agent_settings`), so an edit applies at the next request; motion is read once per `Desktop`
(`desktop.py:42`); approved roots are re-read when the file's stamp changes (`runtime.py:251-253`).

There is **no version** in any file; no report of what was ignored (ADR-0008's context); and `./voice-os check`
prints effective values for only three settings (`__main__.py:368-371`).

### 1.2 Safe defaults are not always safe

A consent switch that is *present but misspelt* — `cloud_page_text nope` — falls back to the default, and three
consent defaults are `True` (`report.py:52-58`: `cloud_page_text`, `cloud_command_output`, `cloud_files`). A person
who meant to turn one off and mistyped the value is sent to the more permissive state, silently (by reading
`report.py:81-83`; PARAMETER_SCHEMA §3 records the defaults).

### 1.3 Secrets

| Evidence | Today |
|---|---|
| Key names are code: `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `CEREBRAS_API_KEY`, `DEVDIGEST_API_KEY` (`llm.py:96-131`, `Provider.key_env`), `ANTHROPIC_API_KEY` (`assistant.py:66`, `94`) | good: config files never name or hold a key |
| Lookup: environment first, then `~/.config/voice-os/.env` (`assistant.KEY_FILE`, `assistant.py:63`; `CloudModel._key`, `llm.py:310-312`; `Assistant._key`, `assistant.py:93-96`) | duplicated in two classes |
| `key_from_file` (`assistant.py:66-82`): refuses the file when `mode & 0o077` (`assistant.py:70-71`); `path.stat()` **follows symlinks**; **no owner check**; strips `export ` and quotes; the first matching line wins | a symlink to a 600 file elsewhere, or a 600 file owned by another account in a shared home, is accepted (by reading) |
| Keys travel as `str` from `_key()` to the request (`llm.py:342`) and to `anthropic.Anthropic(api_key=…)` (`assistant.py:56-59`) | nothing at the type level stops a key string being logged or interpolated; the defences are `audit.redact` (`audit.py:132-158`), `llm.scrub` on every cloud prompt (`llm.py:343-344`), the numbers-only usage log (`llm.record_usage`), and child environments: the coding-agent allowlist (`agentjobs.agent_environment`, `agentjobs.py:201-208`) and the secret-name filter for commands and tests (`devtools._environment`, `devtools.py:130-135`, `_SECRET_NAME` at `devtools.py:37`) |
| A key pasted into a `config/` file (all six are tracked by git: `git ls-files config` at `6c1265a`) | ignored as an unknown name, silently; nothing warns that it is about to be committed |

## 2. Goals and non-goals

**Goals (Ahmad's requirements, 2026-11-11):**

- G1. **Validated schemas.** Each parameter has a type, default, valid set or range, scope, mutability and security
  class (PARAMETER_SCHEMA §2); each file has one reader that applies it.
- G2. **Backward compatibility.** Version 1 of the schema reads today's six `config/` files and `state/settings.json`
  **unchanged** and returns **exactly** the values today's loaders return (property-tested), including their quirks.
- G3. **Explicit versions.** A schema version number in code; an optional, comment-shaped version marker in files
  that allow comments; a file without one is version 1.
- G4. **Reversible migrations.** Every version step has a forward and a backward function, tested for round trip;
  migrations run in memory on read, and write a file only on an explicit command, with a copy-aside first.
- G5. **Rollback.** Code rollback is a revert with no data step (files unchanged); file rollback is the backward
  migration or the copy-aside; an older Voice OS reads a newer file and loses only the newer names.
- G6. **Safe defaults.** A missing file or name gives today's default; a *present but invalid* consent value gives
  the private value (BC-2); limits never exceed their code maximum.
- G7. **Secrets apart.** Keys live only in the environment and `~/.config/voice-os/.env`; a key-shaped value in a
  schema'd file is refused and reported by line number, never echoed; keys are a `Secret` type that cannot be
  printed, formatted, logged, pickled or quoted into a prompt.
- G8. **Visibility.** What was ignored, and why, is available to `./voice-os check` (BC-1).

**Non-goals:**

- No new file format (TOML/YAML), no new dependency, no file renamed or rewritten (ADR-0008).
- No deployment profiles, task overrides or runtime adaptation layers yet: only *defaults → user file* exist today,
  so only they are implemented (ADR-0001). Their narrowing rules are specified (§4.6) so they cannot widen later.
- No change to any consent default (the three `True` defaults are a product decision; Q3).
- Security rules are **not** parameters: tiers, `tier_for`, `_PRIVILEGED`, `approvals.PHRASES`, the expiries,
  RFC-01's `OWNER_TIERS` and effect exemptions, RFC-02's quoting rules, the add-on install's tier 3
  (PARAMETER_SCHEMA §4).
- No secret manager, keyring or encryption at rest (the file is the person's, mode 600, as AGENTS.md sets).

## 3. Version 1 of the schema

Version 1 *is* PARAMETER_SCHEMA §3 (17 parameters: `planning.autonomy`, `cognition.providers`,
`cognition.route.<purpose>`, the five `consent.*`, the four `interaction.*` motion values, `interaction.hands_free`,
`interaction.ui`, `interaction.browser_bridge`, `cognition.local_model`, `memory.approved_roots`), plus the three
small files PARAMETER_SCHEMA §1 lists without parameter names, named here so every file has an owner:
`cognition.cloud_models` (cloud-models.txt), `interaction.spoken_names` (spoken-names.txt), `browse.github_owner`
(github-owner.txt), and `lifecycle.asked_autostart` (settings.json). Dotted names are the schema's; the **file keys
never change** (`cloud_page_text` stays `cloud_page_text` in agent.txt).

## 4. Detailed design

### 4.1 Modules (ADR-0003, ADR-0005)

| Module | Kind | Imports | Holds |
|---|---|---|---|
| `src/voice_os/secretshape.py` | leaf (RFC-02 U0) | standard library | secret shapes and `scrub_text` |
| `src/voice_os/parameters.py` | **leaf** | standard library, `secretshape` (RFC-02 Q1) | `SCHEMA_VERSION`, `Parameter`, `SCHEMA`, the per-file readers, `Ignored`, `Effective`, `load`, `Migration`, `MIGRATIONS`, `ConfigurationSnapshot` |
| `src/voice_os/keystore.py` | **leaf** | standard library | `KEY_NAMES`, `Secret`, `KeyProblem`, `get_key` (named `keystore`, not `secrets`, which would shadow the standard library module `dictation.py` imports) |
| `report`, `motion`, `files`, `llm`, `assistant`, `parse`, `browse`, `lifecycle` | adopters | `parameters` / `keystore` | their loaders become thin readers returning today's dataclasses; their signatures and defaults do not change |
| `__main__` | adopter | `parameters` | `check` prints the ignored lines (BC-1); `config migrate` / `config rollback` only when a version 2 exists (§4.5) |

### 4.2 Types (`parameters.py`)

```python
SCHEMA_VERSION = 1

Kind = Literal["bool", "int", "enum", "tokens", "text", "url", "roots", "names", "json_bool", "json_enum"]
Scope = Literal["system", "deployment", "user", "task", "runtime"]
Mutability = Literal["fixed", "file", "spoken", "runtime"]
Security = Literal["none", "consent", "limit"]

@dataclass(frozen=True)
class Parameter:
    name: str                          # "consent.page_text"
    kind: Kind
    default: object                    # today's default, equal by value (tested)
    valid: frozenset[str] | tuple[int, int] | None   # allowed tokens or (low, high); None = any (as today)
    scope: Scope
    mutability: Mutability
    security: Security
    file: str                          # "config/agent.txt"
    key: str                           # "cloud_page_text"
    private: object = None             # consent only: the value that sends less (False); used by BC-2
    since: int = 1                     # schema version that added it; never removed in a later version

Reason = Literal["unknown_name", "bad_value", "secret_shaped", "duplicate", "malformed", "newer_version"]

@dataclass(frozen=True)
class Ignored:                         # never holds a value: a bad value may be a mistyped secret
    file: str
    line: int                          # 1-based
    reason: Reason
    name: str = ""                     # the key, only when it is a schema key; "" for unknown or secret-shaped

@dataclass(frozen=True)
class SourceFile:
    file: str
    sha256: str                        # of the bytes read; "" when missing
    declared: int                      # version marker found, 1 when none

@dataclass(frozen=True)
class Effective:
    version: int                       # SCHEMA_VERSION
    values: Mapping[str, object]       # dotted name → value, read-only (MappingProxyType)
    ignored: tuple[Ignored, ...]
    sources: tuple[SourceFile, ...]

@dataclass(frozen=True)
class ConfigFiles:                     # paths, defaulting to today's constants
    agent: Path; roots: Path; cloud_models: Path; local_model: Path; spoken_names: Path; github_owner: Path
    settings: Path

def load(files: ConfigFiles, *, root_base: Path) -> Effective

@dataclass(frozen=True)
class Migration:
    file: str
    from_version: int
    to_version: int                    # from_version + 1
    forward: Callable[[tuple[str, ...]], tuple[str, ...]]     # lines → lines
    backward: Callable[[tuple[str, ...]], tuple[str, ...]]
    summary: str                       # what changes, said by `config migrate`

MIGRATIONS: tuple[Migration, ...] = ()  # empty in version 1 (ADR-0001: no machinery without a user, §4.5)

@dataclass(frozen=True)
class ConfigurationSnapshot:           # DATA_CONTRACTS §3; stored later with a durable task (taskstore schema 5)
    version: int
    values: Mapping[str, object]
    ignored: tuple[Ignored, ...]
    sources: tuple[SourceFile, ...]    # config files only; never ~/.config/voice-os/.env, not even its hash
```

### 4.3 Readers (one per file, today's dialect exactly)

Each reader is a pure function `read_<file>(text: str | None) -> (values, ignored)`; `None` means the file is
missing. Each reproduces its loader's rules from §1.1 — the case-folding, the later-line-wins rule, the one-sided
clamp, the two different boolean rules, `parts[2:6]`, the 40-name cap, the no-comment owner file, the
`_allow_root` checks (passed in as a function from `files`, since they touch the filesystem and `ROOT`; the leaf
stays pure). `agent.txt` is read **once** for both `report` and `motion` names, so an unknown name is one that
neither knows. In addition to today's behaviour, each reader:

1. records every line it skipped as an `Ignored` with its reason;
2. refuses any line whose value matches `secretshape.SECRET_SHAPE` or whose key matches a secret name (the
   `audit._SECRET` names, `audit.py:27`), as `secret_shaped`, with `name=""`;
3. reads a version marker, when the file allows comments: a first comment line exactly `# voice-os-config <n>`.
   Today's loaders drop every `#` line in these files (`report.py:73`, `motion.py:48`, `files.py:202`,
   `llm.py:252`, `266`, `assistant.py:182`, `parse.py:510`), so a marked file still reads the same in older code.
   `github-owner.txt` cannot carry a marker (§1.1); single-value files and `settings.json` are always version 1
   until a migration says otherwise.

`load` returns the schema's values; the existing loaders then build their existing dataclasses from them:
`report.load_settings(path)` → `AgentSettings(**…)`, `motion.load_motion(path)` → `MotionSettings(**…)`, and so on.
**Equality is the acceptance criterion** (§6, every unit).

### 4.4 Defaults and validation rules

| Case | Today | Version 1 |
|---|---|---|
| File missing | defaults | same |
| Name missing | default | same |
| Unknown name | ignored silently | ignored, reported (`unknown_name`) |
| Bad value, `security="none"` or `"limit"` | default | default, reported (`bad_value`) |
| Bad value, `security="consent"` | default (three are `True`) | **the private value** (`False`, or `providers local`), reported — BC-2, needs approval; until approved, the reader returns today's default and only reports |
| Integer above the code maximum | clamped to the maximum (`motion.py:55`) | same, reported |
| Key-shaped value or secret-named key | ignored silently | ignored, reported as `secret_shaped`, line number only |
| Marker newer than `SCHEMA_VERSION` | (no markers) | file read with version-1 rules, names it does not know reported as `newer_version` — the rollback case of G5 |

### 4.5 Versions and reversible migrations

Rules for every future version (checked in review and by tests):

- **M1. Add, never re-mean.** A version may add a name or widen a valid set. It may not change the meaning,
  type or default of an existing name; a change of meaning is a new name, and the old name stays readable for at
  least one version with an `Ignored(reason="unknown_name")`-style deprecation note. This is what makes "an older
  Voice OS reads a newer file" safe.
- **M2. Read in memory, write on command.** `load` applies `forward` steps in memory to files below
  `SCHEMA_VERSION`; nothing writes `config/` on start. Today nothing writes `config/` at all (no writer found by
  `grep` of `src/voice_os` for writes to `AGENT_FILE`, `CONFIG`, `MODELS_FILE`, `LOCAL_FILE`, `OWNER_FILE`,
  `SPOKEN_NAMES` at `6c1265a`), and the person's files are tracked by git.
- **M3. Written migrations** happen only by `./voice-os config migrate` (new subcommand, BC-4), which: prints the
  diff; copies the file aside to `state/backups/config/<file>.<UTC>.v<n>` (mode 600, `paths.private_dir`); writes
  the new file to a temporary file in the same folder, `fsync`, rename (the `paths.write_private` pattern, keeping
  the file's existing mode); and records one audit line (file, from, to, the two hashes; no contents).
  `./voice-os config rollback <file>` applies `backward` (or restores the newest copy-aside when the file was edited
  since) with the same steps.
- **M4. Tested reversibility.** For every `Migration`: `backward(forward(x)) == x` byte for byte, and
  `load_vN(forward(x)).values == load_vN-1(x).values` for the repository's `config/` files and generated files
  (comments, blank lines, mixed case, duplicates, trailing `#`).
- **M5. No machinery without a user** (ADR-0001). Version 1 ships the marker reader, `newer_version` and an empty
  `MIGRATIONS`; the runner and the CLI land with the first real version 2 change (Q4 names candidates).

### 4.6 Layers, for when they arrive

`defaults → (security rules: code) → deployment profile → user file → task override → runtime adaptation`
(PARAMETER_SCHEMA §2). Only the first and the user file exist. The rule every later layer must pass, enforced by a
single function `narrow(parameter, before, after) -> value` in `parameters` and its tests: a `consent` parameter may
move only toward `private`; a `limit` only down; a `none` parameter freely. A model, a page, a task's text or an
adaptation can never supply a value for a `consent` or `limit` parameter (they have `mutability` `file` or `fixed`).

### 4.7 Secrets (`keystore.py`)

```python
KEY_NAMES: frozenset[str] = frozenset({"ANTHROPIC_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY",
                                       "OPENROUTER_API_KEY", "CEREBRAS_API_KEY", "DEVDIGEST_API_KEY"})
KEY_FILE = Path.home() / ".config" / "voice-os" / ".env"      # assistant.KEY_FILE, moved; re-exported there

@dataclass(frozen=True, repr=False, eq=False)
class Secret:
    name: str
    _value: str
    def __repr__(self) -> str: return f"Secret({self.name})"
    def __str__(self) -> str: raise TypeError("a key is not text: pass reveal() to the client only")
    def __format__(self, spec: str) -> str: raise TypeError(...)
    def __reduce__(self): raise TypeError("a key is never pickled")
    def __bool__(self) -> bool: return bool(self._value)
    def reveal(self) -> str

@dataclass(frozen=True)
class KeyProblem:
    said: str            # today's words: "<path> can be read by other users, so I do not use it. Run: chmod 600 <path>"

def get_key(name: str, environ: Mapping[str, str], key_file: Path = KEY_FILE) -> Secret | KeyProblem | None
```

- `get_key` keeps today's order and words: the environment first (stripped), then the file; a file with
  `mode & 0o077` is refused with today's sentence; `export ` and quotes stripped; first match wins; a name not in
  `KEY_NAMES` raises `ValueError` (deny by default: no code can read an arbitrary variable through it).
- `CloudModel._key` (`llm.py:310-312`) and `Assistant._key` (`assistant.py:93-96`) become one call each;
  `key_from_file` stays as a wrapper returning `(str, str)` until its last caller moves.
- `reveal()` is called only where the HTTP request or the client is built (`llm.py:342` onward, `assistant.py:56-59`);
  pinned by an AST test (§7 S3).
- Hardening (BC-3, needs approval): refuse a key file that is a symlink (`os.lstat`) or not owned by the current
  user (`st_uid != os.getuid()`), with a sentence of the same shape as today's.
- Child processes: `agentjobs.agent_environment` and `devtools._environment` keep their rules; a test asserts no
  name in `KEY_NAMES` survives either (both drop them today by allowlist and by `_SECRET_NAME`).

## 5. Data flow after migration

```mermaid
flowchart LR
    F["config/*.txt, state/settings.json<br/>(unchanged files)"] --> R["parameters readers<br/>today's dialect + report"]
    R --> E["Effective(values, ignored, sources)"]
    E --> L["thin loaders: AgentSettings, MotionSettings,<br/>FileLibrary, model tables, names, owner"]
    E --> C["./voice-os check: ignored lines (line, reason; never values)"]
    E --> S["ConfigurationSnapshot (later: with a durable task)"]
    K["environment, ~/.config/voice-os/.env (600, yours)"] --> KS["keystore.get_key → Secret"]
    KS -->|"reveal() only here"| H["HTTP client / anthropic client"]
    R -. "key-shaped line" .-> X["refused: secret_shaped, line number only"]
```

## 6. Migration, unit by unit

Every unit runs the suites that import the loaders it touches — `test_cloud_route test_routes test_deepseek_routes
test_autonomy test_choose test_folderpick test_keyactions test_contextstore test_private_state test_phase7_flow
test_aios test_voice_os test_secret_withholding test_injection` (the files that use `load_settings`, `load_motion`,
`AgentSettings`, `MotionSettings` at `6c1265a`) — plus `mypy --strict src`, `ruff check src tests scripts`,
`scripts/capability_catalog.py --check`.

| Unit | Change | New tests | Acceptance |
|---|---|---|---|
| **C0** | `secretshape` leaf (= RFC-02 U0; whichever lands first) | as RFC-02 U0 | as RFC-02 U0 |
| **C1** | `parameters` leaf with `motion.load_motion` as its first user (smallest loader, one file, ADR-0001) | `tests/test_parameters.py`: leaf AST test; **property test**: for generated `agent.txt` texts (names from both loaders and unknown ones, values valid/invalid/mixed case, comments, duplicates, blank lines) `load_motion` before == after; the repository's `config/agent.txt` gives today's values; `Ignored` for each skipped line; schema version 1 | every listed suite unchanged |
| **C2** | `report.load_settings` reads through `parameters` | the same property test for `AgentSettings` (routes, providers, booleans, autonomy); one read of agent.txt serves both loaders; unknown = unknown to both | unchanged |
| **C3** | the small files: approved roots (equality including `_allow_root` and the missing-default rule), cloud models, local model, spoken names, GitHub owner | equality per loader, on today's fixtures and generated files | `test_m6`, `test_routes`, `test_deepseek_routes`, `test_voice_os` unchanged |
| **C4** | `state/settings.json` typed reading (writes unchanged) | non-object → `{}`; unknown keys kept on save (today `save_settings` writes the whole dict back) | `test_aios`, `test_private_state` unchanged |
| **C5** | `./voice-os check` prints ignored lines (BC-1) | output test: line numbers and reasons, no value ever (a planted `sk-…` line is reported as `secret_shaped` and the key does not appear in the output) | needs Ahmad's word |
| **C6** | `keystore`; `llm` and `assistant` read keys through it | equality of `(key, problem)` with `key_from_file` for: missing file, mode 644, mode 600, `export`, quotes, first-wins, env override; `str(secret)`, `f"{secret}"`, `json.dumps(secret)`, `pickle.dumps(secret)` all raise; `repr` names only the key name | `test_cloud_route`, `test_secret_withholding`, `test_injection` unchanged |
| **C7** | key-file hardening (BC-3) | symlink and foreign-owner files refused (fake `stat`) | needs Ahmad's word |
| **C8** | consent safe default on a bad value (BC-2) | `cloud_page_text nope` → `False`, reported | needs Ahmad's word |
| **C9** | version 2 machinery with its first real change (M5): runner, `config migrate` / `rollback` (BC-4) | M4 round-trip and semantic tests; copy-aside made before write; crash between temp write and rename leaves the old file | needs Ahmad's word and a named first change (Q4) |
| **C10** | `ConfigurationSnapshot` stored with a durable task: `taskstore` schema 5, one-way, copy-aside, schema-4 fixture test (ADR-0009) | as ADR-0009 | proposed only; with MIGRATION_STRATEGY unit 9 |

Rollback: C1–C4 and C6 are reverts with no data step — no file is written. C5, C7, C8 are reverts of a visible
change. C9's files have the copy-aside and the backward migration; an older build reads the newer file by M1. C10
follows ADR-0009 (one-way; the copy-aside is the rollback).

## 7. Threat model and tests

| Threat | Control | Test |
|---|---|---|
| A key pasted into `config/agent.txt` and committed | `secret_shaped` refusal and report (C5) | **S1** reader test with every `SECRET_SHAPE` family; **S2** a repository test: no file under `config/` matches `SECRET_SHAPE` (runs with the other tests; reads only the repository) |
| A key reaching a log, trace, prompt or memory | `Secret` cannot be stringified, formatted, pickled; `audit.redact`, `llm.scrub` stay | **S3** AST: `.reveal(` only in the pinned client sites; C6 dunder tests; `test_secret_withholding` unchanged |
| A config error message echoing a value | `Ignored` has no value field (type) | C5 output test with a planted key |
| A key file readable by others, or swapped by a symlink | mode check (today); lstat + owner (BC-3) | C6, C7 |
| A child process inheriting keys | allowlist (agents), name filter (commands, tests) | test: no `KEY_NAMES` entry in `agent_environment(os.environ | keys)` or `devtools._environment()` |
| A misspelt consent value sending more than intended | private value on bad consent input (BC-2) | C8 |
| A later layer (profile, task, model, page) widening consent or raising a limit | `narrow()`; `mutability` of consent/limit is `file`/`fixed` | property test over `narrow` for every `consent`/`limit` parameter; a test that no parameter with `security != "none"` has `mutability` `runtime` |
| A security rule turned into a parameter | review + test | **S4**: the schema has no parameter whose name or key is in a pinned list (`tier`, `phrase`, `privileged`, `approval`, `owner_tier`, `quote`, `install`) |
| Code (or a model through a capability) writing `config/` | M2/M3: only the `config` subcommand writes, after a diff and a copy-aside | **S5** AST: no write call (`write_text`, `open(..., "w"/"a")`, `write_private`, `replace`) whose path expression names a `config/` constant outside the migration module |
| Rollback reading a newer file differently | M1 add-never-re-mean | M4 semantic test; `newer_version` reader test |
| `parameters` or `keystore` joining the runtime tangle | leaves | **S6** AST leaf tests (`keystore`: none; `parameters`: only `secretshape`) |

## 8. Compatibility

- No file is renamed, moved or rewritten by C1–C8; today's files read the same.
- The existing loaders keep their names, signatures, return types and defaults; `AgentSettings`,
  `MotionSettings`, `FileLibrary` are unchanged.
- `assistant.KEY_FILE` and `key_from_file` stay importable (re-export / wrapper) until their last user moves.
- Older Voice OS builds read a version-1 file identically and a later-version file by M1.

## 9. Behaviour changes (each needs Ahmad's approval)

| # | Change | Seen where | Unit |
|---|---|---|---|
| BC-1 | `./voice-os check` lists ignored lines (file, line, reason) | terminal output | C5 |
| BC-2 | A present but invalid consent value means the private value, not the default | what may leave the machine after a typo | C8 |
| BC-3 | A key file that is a symlink, or owned by another account, is refused | "the key is not set"-style message | C7 |
| BC-4 | New `config migrate` / `config rollback` subcommands that can write `config/` files (only when asked) | CLI | C9 |
| BC-5 | `ConfigurationSnapshot` stored with durable tasks (`taskstore` schema 5) | `state/tasks.sqlite3` | C10 |

## 10. Open questions for Ahmad

- **Q1.** Leaf → leaf imports (`parameters` → `secretshape`): the same question as RFC-02 Q1. *Recommendation:
  allow, pinned.*
- **Q2.** Approve BC-2 (private value on a bad consent value)? *Recommendation: yes; a typo should never send more.*
- **Q3.** The three `True` consent defaults (`cloud_page_text`, `cloud_command_output`, `cloud_files`) are today's
  behaviour; this RFC keeps them. Change any default to `False`? *Recommendation: decide separately; it changes
  what cloud models see on a fresh install, not just after a typo.*
- **Q4.** The first real version-2 change, which brings the migration runner (M5). Candidates: (a) one boolean rule
  for `animate` and the consent switches (today `animate maybe` is on, `cloud_files maybe` is the default) as a new
  name; (b) RFC-01 Q5's narrowing-only `deny <capability>` line; (c) the PARAMETER_SCHEMA §4 limits (approval wait,
  step budgets) as lower-only overrides. *Recommendation: (b) if RFC-01 wants persistent revocation, else none yet.*
- **Q5.** Approve BC-3 (symlink and owner checks on the key file)? *Recommendation: yes.*
- **Q6.** Where copy-asides of `config/` files go: `state/backups/config/` (private, gitignored) as proposed, or
  next to the file? *Recommendation: `state/backups/config/`, so a copy of a person's settings is never committed.*
