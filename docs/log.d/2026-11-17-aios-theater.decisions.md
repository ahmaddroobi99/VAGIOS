## 2026-11-17 — THEATER workstream (`aios/theater`): `voice_os.theater`

Ahmad's brief (docs/aios/GENERAL_OS_DESIGN.md §0.6 and §5): pick a design version and watch about an hour of a
developer agent at a fictional company's desk, kept as a memory. Decisions, each with the alternative and the reason.

- **D1 — One sub-package, one concern per module.** `design` (the DesignSnapshot contract, files only), `source`
  (folders and file text at a version), `lifecycle`, `company`, `story` (what happens), `screen` (geometry),
  `scenes` (the director: plot to timed events), `episode` (plan and schema), `store` (memories), `export` (one-file
  player), `web` (console app), `cli`, and `static/`. Alternative: the three files the brief named plus the player;
  rejected because `episode` alone would have been 1,500 lines doing four jobs. STUDIO is never imported: only its
  files are read (`<state>/studio/<slug>/<commit>.json`, `index.json`), every field coerced, slugs and version names
  matched against closed patterns, an index `file` entry accepted only as a plain name in the project's folder.
- **D2 — Lifecycle method.** Ordinary least squares of ln(lines) on days over the index's versions (closed form, with
  R²); a version under 2 % of the largest is a bootstrap and left out; quarterly rate g = e^{91.31·b} − 1 clamped to
  [3 %, 45 %]; logistic (Verhulst) growth from the chosen version's size to 9× it; fixed phase plan per track anchored
  at the first version's date; staffing per phase scaled by progress to the capacity; a quarter holding a real
  version is "observed", every other one projected. One usable version: a prior 18 %/quarter, said so (`prior`).
  Alternative: the plain exponential the brief's "least squares on log size" gives; rejected because three weeks of
  this repository (32 k to 122 k lines) extrapolate to ~10^9 lines in five years. The output says `"kind":
  "projection"`, `"label": "Projection"` and a note "estimates, not facts" wherever it is shown (dashboard badge,
  strip badge, captions "(projected)").
- **D3 — A working day told in one hour.** The episode lasts 3,600 s; its clock (`clock.start..end`, about 08:20 to
  18:20) runs 10× so the window light moves from morning to evening across the hour as asked, the night light and the
  lamp come on in the evening scenes, and the top bar shows that story time. Alternative: a real-time clock with a
  sky that changes anyway; rejected as inconsistent on screen.
- **D4 — Determinism.** One `random.Random` seeded with the string "<slug>|<commit>|<persona>|<seed>|<quarter>"
  (Python seeds strings through SHA-512: the same on every run and machine), no clock and no set iteration in the
  generator; the company is seeded from (slug, seed) so the three personas of one seed share one company. Memory ids
  are `ep-` + 12 hex digits of SHA-256 of the same inputs: regenerating replaces the same memory.
- **D5 — The plot drives the screen.** `story` chooses the focus module (by role words, else weighted by √lines ×
  dependency degree), the issue, the typed change (a new function placed between two top-level definitions of the
  real file, with a stray full stop the first test run catches and the fix removes), the test, the commit message in
  the version subject's style (conventional when the subject is), browser pages built from the design, chat lines and
  fictional tools. `scenes.Director` fills each scene's budget with beats: the pointer travels (0.3 s + distance/1500
  px·s⁻¹) to what it clicks, windows open from the dock, typing at about 7 (code) / 9 (prose) characters a second,
  reading pauses; when a scene's own app has nothing new, at most two short pauses, then a glance at other open work.
  Persona plans weight the scenes (coding: editor; general: browser and chat; staff: terminal and dashboard); all ten
  scene kinds are in every plan.
- **D6 — Shared screen geometry.** The movie OS is one logical 1280×800 screen scaled as a whole; `screen.py` holds the
  metrics, the episode carries them, and the player lays out with the same numbers, so a click lands on what it names.
- **D7 — Player = fold of events.** State at time T is the events with t ≤ T applied in order (`apply`); seeking
  backwards replays from the start (~700 events, under a millisecond); typing, output, sliders and pointer travel are
  drawn from the event's t and d at T. Transitions are switched off for two frames after a seek. Each part redraws
  only when its revision or visible progress changed; styles are written only when they change; the camera moves at
  scene changes only (a fixed shot at 60× and 300×). Original look; system fonts; no external asset.
- **D8 — Untrusted text.** File excerpts, paths, docstrings and subjects are data: every string reaches the page through
  `textContent`; the exported episode is JSON in `<script type="application/json">` with `<`, `>`, `&`, U+2028 and
  U+2029 escaped as `\uXXXX`; the page title is HTML-escaped; colours from the episode are matched against `#hex`.
  The console page has no inline script or style (the console's CSP is `default-src 'self'`). Snapshot paths must be
  plain relative paths (no `.`, `..`, empty part, NUL or backslash); git is run with `-c core.fsmonitor=false` and
  `GIT_OPTIONAL_LOCKS=0`, sizes capped (256 KiB read, 140 lines × 160 characters), binary files replaced by a note.
- **D9 — Invented names only.** Companies from coined syllables, people from invented given/family pairs, agents from
  coined call names, tools (OS, chat, tracker, extensions, themes) from coined pools; cities in the United States and
  the G7. Tests scan the whole episode (from the fixture) and every pool against a list of well-known brands and
  people. Real names appear only as the project's own data (its files, folders and docstrings).
- **D10 — Memories.** `<state>/theater/memories/<id>.json` (mode 600, atomic write) and `index.json`; ids checked before
  they become paths; only regular files directly in the folder are read or removed (a symlink is refused); a lost or
  corrupt index is rebuilt from the files. The web routes list and load; deleting is in the CLI (`--delete ID`), not a
  GET route.
- **D11 — Effects (C1 `EffectKind`).** No capability is added to the registry, so EFFECTS has nothing to declare for the
  voice runtime. For the record: routes `memories`, `episode`, `lifecycle`, `projects` — effects {} (reads);
  route `generate` and `voice-os theater` — {`file_write`} (one memory, one export, only under `<state>/theater/`);
  `voice-os theater --delete ID` — {`file_write`} (removes one of its own memories). Nothing spawns, signals, sends,
  or uses the network; git is read-only.
- **D12 — Fixture.** `tests/fixtures/theater/os-fixture/`: three DesignSnapshots of this repository (508143d, 4b3efc8,
  0733483) with 22 to 25 components, assembled from real facts at those commits (module lines, imports, classes and
  functions read with `git show` and `ast`) by a scratch script, then curated by hand: summaries without product names,
  the author replaced by "Project Owner", the root a path that does not exist so tests use synthesised lines; the git
  path is tested on a scratch repository the test makes.
- **D13 — Wiring.** `voice-os theater` is five added lines in `__main__.py`; `voice_os.theater.cli` imports only
  `argparse` and `pathlib` at import time. Test files are in the `unit` category of scripts/test_report.py (one line;
  other workstreams may add to the same line: a merge conflict there is the integrator's one-line fix).
- **D14 — Verification of the player.** Headless Chrome in its own network namespace (`unshare -rn`, no network at
  all), a throwaway profile in the scratchpad, frames at `#t=<seconds>&still=1`; this is a developer check, not part of
  the test suite (no test opens a browser).
