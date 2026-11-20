# AIOS as a general operating layer — design for the 2026-11-17 program

**Status:** design written 2026-11-17 for Ahmad's overnight brief; built on branch `feat/aios-general-os` (base
`main` `4cb28e9`). Nothing here is merged or pushed; merging and pushing stay Ahmad's word (CLAUDE.md).

## 0. The brief (Ahmad, 2026-11-17, condensed)

1. Finish the project: go through every requirement, make sure it is applied. Deliver it as one piece, not as a
   string of small PRs. Summarise all documentation into one document and split the remaining work into
   subtasks.
2. Voice to action, with the **effect model** (C1: every action declares what it does to the world).
3. A general autonomous operating layer: coding help, writing ideas, a **real-time logger and dashboard**, reading the
   screen, moving between tabs and folders, browsing, the editor and its coding agents, **editor extensions and their
   properties**, and **any setting of the operating system**.
4. Clean code and folders (refactor).
5. A **System Design Studio**: import any project, get its system design (component, dependency, class and sequence
   diagrams) with **version control** (one design per version of the code, diffs between versions) extrapolated into
   a product lifecycle.
6. A **Theater** ("movie OS"): pick a design version and watch about one hour of a developer agent (a coding agent,
   a general agent, the company's staff agents) doing the job as a person would, at a desk, chair and screen, inside
   a fictional company's best-case workstation over a five-year software, hardware and operations lifecycle. Each
   episode is kept as a **memory** to replay.

## 1. Workstreams

| Id | Branch (worktree under `.claude/worktrees/`) | Delivers |
|---|---|---|
| DOCS | `aios/docs` (`aios-docs`) | `docs/AIOS_MASTER.md`: every document summarised into one, requirement status, work breakdown |
| EFFECTS | `aios/effects` (`aios-effects`) | C1.1, C1.2, C1.3, C1.5 of `docs/gios/phase-c/C1_ACTION_REGISTRY.md` |
| SAFETY | `aios/safety` (`aios-safety`) | the critical fixes I-4, I-5, I-9, I-3 (same document, §5.3 and §9) |
| CONSOLE | `aios/console` (`aios-console`) | `voice_os.console`: the local dashboard and real-time voice → action → effect log |
| STUDIO | `aios/studio` (`aios-studio`) | `voice_os.studio`: project analysis, diagrams, versions, diffs |
| THEATER | `aios/theater` (`aios-theater`) | `voice_os.theater`: lifecycle extrapolation, episodes, the player, memories |
| NAV | `aios/nav` (`aios-nav`) | packs for editor extensions (by property) and operating-system settings |
| REFACTOR | after integration, its own branch on top | the package layout of §8 |

Integration order on `feat/aios-general-os`: DOCS, SAFETY, EFFECTS, NAV, STUDIO, THEATER, CONSOLE; then the full
suite, an independent review, fixes, then REFACTOR on a branch of its own so it can be taken or left.

## 2. Rules every workstream keeps (AGENTS.md applies in full)

- Work only in your own worktree and branch. Never touch the main checkout's files, `main`, other branches, the
  running Voice OS (never signal, restart or start it), Firefox, VS Code, desktop or system settings. No `git push`,
  no merges into `main`, no PRs.
- No package installs, no model downloads, no new external API. Python 3.14 standard library plus what the venv has.
  Front-end code is plain HTML, CSS and JavaScript written here: no CDN, no npm, nothing fetched from the network.
- Every pytest or mypy run outside `scripts/gate.py` goes under the shared lock:
  `flock -w 1800 /home/ahmad/Desktop/OS/state/pytest.lock /home/ahmad/Desktop/OS/.venv/bin/python -m pytest -q -p no:cacheprovider <tests>`.
  `scripts/gate.py` takes that lock itself: never wrap it in `flock` (it would wait on itself). The machine has
  7.4 GiB shared with Ahmad's open apps.
- Gate before each commit: `/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --targeted`, commit on exit 0.
  Conventional commit messages. Tests on fakes only: nothing in a test opens a real window, browser, microphone,
  speaker, network connection or changes a real setting; files go under `tmp_path`.
- Policy stays code (tiers computed from capability and arguments, never from a model or a page). New capabilities
  follow `voice_os.contracts.Capability` and `voice_os.packs` (a pack imports only leaf modules at import time).
  Reading is tier 0; opening a local page is tier 1; changing a setting or writing a user file is at least tier 2
  with a preview and a verify that reads the result back; deleting, sending or installing is tier 3.
- Untrusted input (project files, extension manifests, settings files, web pages) is data: it never chooses a
  capability, a tier or an approval, and it is escaped wherever it is shown in HTML.
- Nothing new sends anything off the machine. A model call, if any, goes through `voice_os.cloudsend` and its I-1
  disclosure (ask every time, name the provider, describe the data).
- Records: overwrite `docs/status.d/<batch>.md`; add `docs/log.d/2026-11-17-<batch>.decisions.md` and
  `docs/log.d/2026-11-17-<batch>.testlog.md` (real commands, real output summaries, PASS / FAIL / MANUAL-PENDING).
  Never edit `docs/STATUS.md`, `docs/DECISIONS.md` or `docs/TESTLOG.md`.
- New code lives in sub-packages with one concern per module, typed for `mypy --strict`, `ruff` clean, docstrings
  that cite the algorithm used (layered graph drawing, topological layering, and so on).
- Each capability added states, in the batch's decisions file, the effect kinds it produces (C1's `EffectKind`:
  `keys`, `pointer`, `type`, `clipboard`, `spawn`, `signal`, `file_write`, `cloud_send`, `memory`, `network`; the
  empty set for a read), so EFFECTS can declare them at integration.

## 3. CONSOLE: the dashboard and the real-time log

`src/voice_os/console/` — a local, read-only web console started on demand (`voice-os console`), never at login.

- **Server:** `http.server.ThreadingHTTPServer` bound to `127.0.0.1` only, an ephemeral or given port. A random
  token per run (`secrets.token_urlsafe(24)`), given in the printed URL (`/?t=<token>`) and kept by the page;
  every `/api/` request needs header `X-Console-Token: <token>` (a cross-site page cannot send it without a
  preflight, which the server does not answer). The `Host` header must be `127.0.0.1:<port>` or
  `localhost:<port>` (DNS-rebinding guard). GET only (405 otherwise); no CORS headers; `Content-Security-Policy:
  default-src 'self'`; `X-Content-Type-Options: nosniff`. Static paths are resolved inside their directory only
  (no `..`, no symlinks out).
- **The console never acts:** it reads state files and computes local analyses. It cannot run a capability, approve,
  type, click or start anything; actions stay with the voice runtime and its gates.
- **Live page (the real-time logger):** a Server-Sent-Events stream (`/api/live/stream`) that follows
  `state/audit.jsonl` (and `state/logs/panel.log`) from the end, plus `/api/live/recent?n=` for history. Each audit
  record is shown as one voice → action → effect trace: goal (the words), capability, arguments, tier, approval,
  outcome, verified, evidence and, when present, `effects`, `category`, `reversible`, `step_tier`. Records marked
  private hold only lengths already; the console shows them as they are. Filters by capability, tier, verified.
- **Dashboard page:** counts from `state/audit.jsonl` and `state/tasks.sqlite3` (read-only connection:
  `file:...?mode=ro`, on a private copy if the database is WAL and busy): actions per hour, verified rate, tiers,
  approvals asked and granted, top capabilities, failures; the capability catalogue with tiers (and effects when
  the registry has them); the memory log summary (`state/logs/memory.log`).
- **Apps:** other packages plug in through `voice_os.console.apps.APPS = ("voice_os.studio.web",
  "voice_os.theater.web")`. Each such module defines `NAME: str` (url segment), `TITLE: str`, `STATIC: Path` (a
  directory with its `index.html`, CSS, JS) and `ROUTES: Mapping[str, Handler]`, where
  `Handler = Callable[[Mapping[str, str]], tuple[int, str, bytes]]` takes the query arguments and returns status,
  content type and body. The console serves `STATIC` at `/apps/<NAME>/` and each route at `/api/<NAME>/<route>`, and
  lists the apps in its navigation. A module that fails to import is shown as unavailable with its error, never
  crashes the console.
- **Look:** one shared stylesheet (`/static/console.css`): dark, calm, high-contrast; the design tokens are CSS
  variables the apps reuse.
- **CLI:** `voice-os console [--port N] [--no-open]` prints the URL; without `--no-open` it opens it with
  `xdg-open` (or Firefox if that fails). Ctrl+C stops it.
- **Voice (stretch):** a pack capability "open the console" (tier 1, effects `spawn`) that starts the same server
  inside the running Voice OS process on a thread and opens the page.

## 4. STUDIO: system design with version control

`src/voice_os/studio/` — deterministic analysis on this machine; no model needed.

- `analyze.py` — walk a project (skip `.git`, `.venv`, `node_modules`, `__pycache__`, build output, files over
  1 MiB, binary files). Python: `ast` for imports, classes (bases, methods), top-level functions, module docstrings,
  `if __name__ == "__main__"`, console scripts in `pyproject.toml`. JavaScript/TypeScript: `import`/`require`
  by regular expression. Other files counted by language. Components = top-level packages and their
  sub-packages (a flat package of many modules is grouped by name prefix and dependency clusters so a diagram stays
  readable); layers by longest path over the component graph after cycle condensation (Tarjan's strongly connected
  components); external dependencies from `pyproject.toml`, `requirements*.txt`, `package.json`.
- `sequences.py` — static call sequences: from each entry point, a bounded depth-first walk of resolved calls
  (`module.function` and `self.method` within a class), giving `from → to` steps per component.
- `history.py` — versions from git without touching the working tree: `git rev-list --first-parent` sampled to at
  most N commits spread over the history (plus the working tree as "now"), files read with `git ls-tree -r` and
  `git cat-file --batch`. A project that is not a git repository has one version.
- `diagrams.py` — Mermaid text for each diagram, and SVG drawn here: a layered (Sugiyama-style) drawing — longest-path
  layering, barycentre ordering sweeps, straight or orthogonal edges — and a sequence-diagram drawing (lifelines,
  numbered messages). SVG text escaped.
- `store.py` — snapshots in `state/studio/<project-slug>/<commit>.json` with an `index.json`; `diff(a, b)`:
  components and modules added and removed, dependencies added and removed, size changes.
- `web.py` — the console app (`NAME = "studio"`): routes `projects` (known projects: `voice_os.projects` and folders
  analysed before), `analyze?path=&history=` (writes snapshots; a path must be an existing directory under the home
  folder), `versions?project=`, `design?project=&version=`, `diff?project=&a=&b=`, `svg?project=&version=&kind=`.
  Static UI: project picker, a version timeline (scrubber over commits, with dates and subjects), diagram tabs
  (Architecture, Dependencies, Classes, Sequences), the diff of two versions, and **"Watch this version"**, which
  opens the Theater on that design version.
- CLI: `voice-os studio <path> [--history N] [--out DIR]` writes the snapshots and a self-contained HTML report.

**DesignSnapshot** (JSON, `"schema": "aios.design/1"`) — the contract between STUDIO and THEATER:

```json
{
  "schema": "aios.design/1",
  "project": {"name": "OS", "slug": "os-1a2b3c", "root": "/home/ahmad/Desktop/OS"},
  "version": {"commit": "4cb28e9…", "short": "4cb28e9", "date": "2026-11-16T20:38:00-07:00",
              "subject": "Merge pull request #62 …", "author": "Ahmad Droobi", "index": 7, "of": 8},
  "languages": {"python": 270, "markdown": 120},
  "stats": {"files": 0, "lines": 0, "modules": 0, "classes": 0, "functions": 0, "tests": 0},
  "components": [{"id": "voice_os.runtime", "name": "runtime", "kind": "package|module|app|ui|tests|docs|config|scripts",
                  "path": "src/voice_os/runtime.py", "files": 1, "lines": 1265, "layer": 3, "summary": "…"}],
  "dependencies": [{"from": "voice_os.runtime", "to": "voice_os.policy", "weight": 4}],
  "modules": [{"id": "voice_os.runtime", "path": "src/voice_os/runtime.py", "component": "voice_os.runtime",
               "lines": 1265, "imports": ["voice_os.policy"], "classes": ["Runtime"], "functions": ["…"], "doc": "…"}],
  "classes": [{"id": "voice_os.runtime.Runtime", "module": "voice_os.runtime", "name": "Runtime",
               "bases": ["object"], "methods": ["command", "…"]}],
  "entrypoints": [{"id": "voice_os.__main__:main", "kind": "cli|main|script|web", "path": "src/voice_os/__main__.py"}],
  "sequences": [{"id": "seq-1", "title": "voice-os panel", "entry": "voice_os.__main__:main",
                 "steps": [{"from": "voice_os.__main__", "to": "voice_os.panel", "call": "run_panel", "note": ""}]}],
  "external": [{"name": "vosk", "version": "0.3.45", "source": "pyproject.toml"}],
  "cycles": [["voice_os.a", "voice_os.b"]]
}
```

## 5. THEATER: one hour at the desk, kept as a memory

`src/voice_os/theater/` — deterministic generation (a seed, the design, the history); no model needed.

- `lifecycle.py` — the five-year extrapolation: from the versions' growth (components, modules, lines over time,
  least-squares on log size) and the design's shape, a plan of 20 quarters across three tracks — software, hardware,
  operations — with milestones (discovery, prototype, MVP, beta, 1.0, scale, hardware pilot, certification,
  fleet operations, maintenance), staffing per quarter and the version each quarter starts from. The extrapolation
  is labelled as a projection, never as fact.
- `company.py` — a fictional company (invented name, city in the United States or another G7 country, product taken
  from the project's own summary), the office (desk, chair, screen, lamp, window), and the roster: the persona at
  the desk — **coding agent**, **general agent** or a **staff agent** (product manager, designer, QA, site
  reliability, hardware engineer, security) — and the colleagues who message it. No real company, person, product
  or brand.
- `episode.py` — about 60 minutes of simulated work (`"schema": "aios.episode/1"`), as timed events on the screen of a
  fictional "movie OS": a top bar and dock; a **file manager** walking folders and sub-folders of the real project
  tree; a **browser** with several tabs (the design doc, the issue, documentation, the dashboard) and tab switches;
  an **editor** opening real files of that version (excerpts read from git), typing a change, its **extensions**
  panel and one extension's properties and settings, its settings page; a **terminal** running the tests;
  **chat** with staff agents; **system settings** (display, night light, notifications); a commit with a message in
  the project's style; the **dashboard** of the lifecycle. Each event: `t` (seconds), `app`, `action`, `target`,
  optional `text`/`lines`, and a one-line `caption` in plain words ("Opens runtime.py to find where steps are
  approved"). Persona changes the mix (the coding agent codes, the general agent researches and writes, staff
  agents review, test, operate).
- `store.py` — episodes kept as **memories** in `state/theater/memories/<id>.json` with an index (title, persona,
  project, version, company, created); list, load, delete-by-id (tier 0 in the console: only Theater's own files).
- `web.py` — the console app (`NAME = "theater"`): routes `memories`, `episode?id=`, `generate?project=&version=&persona=&seed=`
  (from a Studio snapshot; keeps the episode as a memory), `lifecycle?project=&version=`.
- Player (static): a room drawn in CSS/SVG — desk, chair, monitor, keyboard, lamp, a window with a city skyline
  that moves from morning to evening light with the hour — and the movie-OS on the monitor, windows opening,
  moving, typing in real time; a timeline scrubber, play/pause, speeds 1×, 10×, 60×, 300×, captions, the event list,
  the memories gallery, and the lifecycle strip (year and quarter of this episode). The look: a confident,
  cinematic, best-case company workstation, original (no copy of a real product's appearance).
- CLI: `voice-os theater (--design SNAPSHOT.json | --project PATH) [--persona coding|general|staff] [--seed N]`
  writes the episode as a memory and a self-contained HTML player to `state/theater/exports/`.

## 6. NAV: editor extensions and system settings

- `voice_os/editorext.py` (pack) — extensions of VS Code and its forks found under `~/.vscode/extensions`,
  `~/.vscode-oss/extensions`, `~/.cursor/extensions` (a manifest per folder: `package.json`): "list my editor
  extensions", "describe extension <name>" (publisher, version, description, categories, activation events, how
  many commands, settings, keybindings, languages, views), "show the settings of extension <name>" (each
  `contributes.configuration` property: type, default, description, and the current value from the user's
  `settings.json`), "show the commands of extension <name>". Tier 0, effects empty. Opening an extension's page or
  the settings UI in the editor is tier 1 keys into the editor window, reusing `voice_os.editor`'s window checks.
  Changing an editor setting: tier 2, a preview of the exact key and value, refused when the settings file has
  comments or is not plain JSON, a backup through `voice_os.filejournal`, verify by reading back.
- `voice_os/ossettings.py` (pack) — operating-system settings through `xfconf-query` (XFCE) and `gsettings`:
  "list the <channel> settings", "what is my <setting>" (theme, icon theme, font, keyboard layout, screen
  brightness, night light, notifications, default browser), tier 0. Changing one: tier 2 with a preview naming the
  old and new value, an allow-list of keys (appearance, keyboard, display power, notifications), verify by reading
  back, an undo record. Security, network, power-off, user and package settings are not in the allow-list.

## 7. EFFECTS and SAFETY

As designed and decided in `docs/gios/phase-c/C1_ACTION_REGISTRY.md` (§3, §6, §7, §9) and Ahmad's answers there:
the five critical fixes (I-1 merged; I-4, I-5, I-9, I-3 here), then C1.1 (`authz.EffectKind`, `CONTRACT_SCHEMA`,
`effects` on every capability, `stores` becomes the `memory` effect, the conformance test, the audit keys), C1.2
(`category`, `rollback`, `reversible`), C1.3 (the owner table, fail closed), C1.5 (the gate's contract check).
The voice → action → effect chain is then visible end to end: the spoken words, the capability, its declared effects,
its tier and approval, and the verified outcome, in `state/audit.jsonl` and live in the console.

## 8. REFACTOR: the package layout

The 132 modules of `src/voice_os/` sit in one flat package. The target groups them by concern —
`core` (contracts, registry, policy, runtime, engine, approvals, audit, cancel, lifecycle), `speech` (listen, stt,
speech, parse, dictation, handsfree, layla), `desktop` (apps, windows, keys, clicks, screen, a11y, perception),
`browser` (bridge, sites, pagecontrol, web*), `files` (files, fileops, folders, filejournal), `dev` (editor,
codehelp, devgit, autofix, agents), `memory` (context, contextstore, remember, recall), `packs`, `ui` (panel, orb),
`console`, `studio`, `theater` — moved with `git mv`, imports rewritten mechanically, the full suite green before
and after, on a branch of its own so the features can land without it.
