# Parameter schema (Phase B)

**Code described:** `5f3afbf`. **Written:** 2026-11-11 by Claude Code. **Status: proposed** (ADR-0008); no code in this
phase. The schema's first obligation: **read every existing configuration file unchanged and return exactly the values
today's loaders return**; its only addition at first is a report of what it ignored.

## 1. What exists

| Source | Format | Loader | Unknown / bad values |
|---|---|---|---|
| `config/agent.txt` | `name value…` per line, `#` comments, `route <purpose> <providers…>` | `report.load_settings` (`report.py:64-95`) → `AgentSettings`; `motion.load_motion` (`motion.py:41-63`) → `MotionSettings` | both ignore silently; each loader ignores the other's names |
| `config/approved-roots.txt` | `name<TAB>path` | `files` (`files.py:22` `CONFIG`) | — |
| `config/cloud-models.txt` | `provider model [fallback…]` | `llm.model_fallbacks` (`llm.py:244`) | — |
| `config/local-model.txt` | `model [url]`, first non-comment line | `assistant` (`assistant.py:175-185`) | defaults `LOCAL_MODEL`, `LOCAL_URL` |
| `config/spoken-names.txt`, `config/github-owner.txt` | one item per line / one name | `projects`, `browse` (`browse.py:33`) | — |
| `state/settings.json` | JSON object | `lifecycle.load_settings` (`lifecycle.py:130-135`) | a non-object is `{}` |
| constants in code | Python | — | — |

## 2. Schema shape

```text
Parameter:  name: str              dotted, Theta group first: "cognition.route.plan"
            type: bool | int | float | str | tuple[str, ...] | enum
            default                 today's default, byte for byte
            valid                   range or allowed values (today's clamp or set)
            scope: system | deployment | user | task | runtime
            mutability: fixed (code) | file (person edits) | spoken (person says) | runtime (never above file)
            security: none | consent | limit        ("consent" ones are never relaxed by a profile or task)
            source: file + key              e.g. config/agent.txt "glide_ms"
            depends: names                  e.g. routes narrow "providers" and never add to it
            observe: bool                   included in a ConfigurationSnapshot
ParameterSchema: version = 1; parameters: tuple[Parameter, ...]
load(files) -> Effective(values, ignored: tuple[(file, line_no, reason), ...], version)
```

Layering (directive §3): system defaults → **mandatory security constraints (code, not parameters)** → deployment
profile → user file → task override → runtime adaptation. A later layer may narrow a consent parameter (more private),
never widen it; a task override may lower a limit, never raise it.

## 3. The parameters that exist today (version 1)

| Name | Type | Default | Valid | Scope / mutability | Security | Source |
|---|---|---|---|---|---|---|
| `planning.autonomy` | enum | `auto` | auto, plan | user / file | limit | agent.txt `autonomy` (`report.py:87`) |
| `cognition.providers` | tuple[str] | `openrouter groq gemini devdigest cerebras openrouter-free openrouter-pro` | provider names | user / file | consent (which companies may receive text) | agent.txt `providers` (`report.py:59`) |
| `cognition.route.<purpose>` | tuple[str] | none | purposes `plan check summary code change` (`report.py:44`); a subset of providers | user / file | consent | agent.txt `route` |
| `consent.page_text` | bool | **true** | yes/no/true/false/on/off | user / file | consent | `cloud_page_text` |
| `consent.command_output` | bool | **true** | same | user / file | consent | `cloud_command_output` |
| `consent.screen_text` | bool | false | same | user / file | consent | `cloud_screen_text` |
| `consent.choice_text` | bool | false | same | user / file | consent | `cloud_choice_text` |
| `consent.files` | bool | **true** (each send still tier 2) | same | user / file | consent | `cloud_files` |
| `interaction.animate` | bool | true | not in {no, off, false} | user / file | none | agent.txt `animate` (`motion.py:57`) |
| `interaction.glide_ms` | int | 320 | 0…1200 (`MAX_GLIDE_MS`, `motion.py:30`) | user / file | none | `glide_ms` |
| `interaction.typing_delay_ms` | int | 28 | 0…200 | user / file | none | `typing_delay_ms` |
| `interaction.scroll_delay_ms` | int | 70 | 0…400 | user / file | none | `scroll_delay_ms` |
| `interaction.hands_free` | bool | true | bool | user / spoken + window | none | settings.json `hands_free` (`lifecycle.py:149`) |
| `interaction.ui` | enum | orb | orb, window | user / window | none | settings.json `ui` (`orb.py:125`) |
| `interaction.browser_bridge` | bool | false | bool | user / CLI | none | settings.json `browser_bridge` (`bridge.py:482`) |
| `cognition.local_model` | str, url | `LOCAL_MODEL`, `LOCAL_URL` | — | deployment / file | none | local-model.txt |
| `memory.approved_roots` | tuple[(name, path)] | — | existing directories | user / file | limit | approved-roots.txt |

The three **true** consent defaults (page text, command output, files) are today's behaviour (Phase A §3 flagged them);
changing a default is a product decision for Ahmad, not part of this schema.

## 4. Constants that may become parameters (limits), and ones that never may

May become `limit` parameters (task overrides may only lower them): runtime approval wait 15 s (`runtime.py:47`),
actor question wait 30 s (`ptt.py:119`), orchestrated task 10 steps / 300 s (`orchestrator.py:59-60`), autopilot
30 steps / 2 replans (`autopilot.py:77`, `79`), recovery waits and `MAX_RECOVERIES = 3` (`recovery.py`), snapshot reuse
`REUSE_SECONDS = {0: 3.0, 1: 1.5}` (`snapshot.py:43`), Stop grace 0.3 s / 0.4 s (`cancel.py:28`, `agentjobs.py:84`).

**Never parameters (code):** tiers and `tier_for`, `_PRIVILEGED`, the approval phrases (`approvals.PHRASES`), the
single-use / digest binding, "tier 4 never runs", the add-on install's tier 3, which records count as verified, the
injection and secret rules. A model, page, task or adaptation layer can never change them (directive §2 Plane 06/11).

## 5. Deployment profiles

| Profile | What it changes | Status |
|---|---|---|
| lightweight local desktop | `cognition.providers = local`; no cloud consent applies | exists today as `providers local` |
| developer workstation | today's `config/` | exists (Ahmad's machine) |
| distributed execution | — | **proposed only**; no infrastructure without a measured requirement |

## 6. Acceptance criteria for the implementing unit

1. For the repository's `config/` files and for each existing loader test, `load()` returns values equal to
   `report.load_settings`, `motion.load_motion`, `lifecycle.load_settings` (property test over generated lines).
2. Unknown names and rejected values are listed with file and line; nothing else changes.
3. A `ConfigurationSnapshot` (version, effective values, ignored lines, file hashes — no secrets) can be stored with a
   durable task; storing it is its own later unit (`taskstore` schema 5).
4. The module is a leaf (ADR-0005).
