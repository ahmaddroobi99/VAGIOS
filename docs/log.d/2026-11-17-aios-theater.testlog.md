## 2026-11-17 — THEATER workstream (`aios/theater`, base 0733483)

Commands run in `.claude/worktrees/aios-theater`, pytest and mypy under the shared lock.

- `flock … python -m pytest -q -p no:cacheprovider tests/test_theater_lifecycle.py tests/test_theater_episode.py
  tests/test_theater_store.py tests/test_theater_cli.py` (first run) → `2 failed, 33 passed in 0.87s`: FAIL.
  `test_a_slow_history_is_fitted_not_clamped` (the test's history left out the design's own version, which the
  projection adds) and `test_paths_from_a_snapshot_must_be_plain_and_relative` (`./a` passed: `PurePosixPath` drops
  `.`; `safe_path` now checks the raw parts). Both fixed.
- Same command, second run → `35 passed in 0.65s`: PASS.
- `flock … python -m mypy --strict src/voice_os/theater src/voice_os/__main__.py` → `Found 2 errors in 2 files`
  (scenes.py:824 a dict of tuples inferred as `object`; web.py:110 `None` not excluded): FAIL; both annotated.
- `python -m ruff check src tests scripts` → `All checks passed!`: PASS.
- `PYTHONPATH=src python -m voice_os theater --project-slug os-a68e8a --persona coding|general|staff --seed 17
  --state <scratch copy of state/backups/program/aios-2026-11-17/studio-sample>` (STUDIO's real snapshots, 8
  versions of this repository, excerpts by `git show` from /home/ahmad/Desktop/OS) → three memories and exports:
  667 / 699 / 665 events over 60 minutes, `files from git`, 0.42–0.45 s, ~49 MiB peak RSS (`/usr/bin/time`): PASS.
- Player frames: headless Chrome 157 in `unshare -rn` (no network), throwaway profile, `--screenshot` of the exported
  file at `#t=2|260|480|800|868|1060|1400|2003|2260|2300|2960|3300|3590&still=1` → arrival title card, chat, browser
  tabs, file tree of the real repository, editor with the typed function between two real definitions, extension
  properties and settings, terminal test output, night-light settings, lifecycle growth view, evening lock screen;
  `--dump-dom` at `#t=1400` → `os-sleep off`, camera `scale(1.4)`. Bugs found and fixed on the way: the OS screen scale
  measured with the camera transform included (now `offsetWidth`), the event list not scrolling to the current event
  on load, transitions running after a seek (now off for two frames). PASS for rendering; watching a full hour at 1×
  and judging the look: MANUAL-PENDING (Ahmad).
- `python scripts/gate.py --targeted --message-file <msg>` on the whole change (working tree before `ec050e3`) →
  base ADVISE (4cb28e9 has no recorded whole-suite run), mypy, ruff, catalog, size, append_only, categories, secrets,
  commits, mic, revert, logs (3 advisories: the entry files are named `aios-theater`, the branch's last part is
  `theater`, as the brief named them) and targeted PASS — targeted ran every test file importing a changed module:
  the four theater files and test_addon_prompt, test_aios, test_autonomy, test_cli_flags, test_controls, test_gate,
  test_m1, test_m6, test_voice_os; `OK: no violation of the checks that ran (4 advisory)`, `exit 0`: PASS. Committed
  as `ec050e3`.
- Filler fix (with no other window open, a pause becomes reading the issue): longest run of consecutive pauses 2 in
  every persona on the fixture and on STUDIO's snapshot (was 6 in a chat scene); same gate command → all PASS,
  `exit 0`: PASS. Committed as `73a38e8`.
- Not run: the whole suite (the shared lock had up to 16 runs queued; the targeted set covers every importer of a
  changed module). The integrator's whole-suite run at integration covers it: MANUAL-PENDING (integrator).
