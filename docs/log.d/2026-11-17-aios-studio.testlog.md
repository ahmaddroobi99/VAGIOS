## 2026-11-17 — aios-studio: the System Design Studio (`voice_os.studio`)

Branch `aios/studio` (base 0733483). Python 3.14.4, git 2.53.0. Every pytest/mypy run under
`flock -w 1800 /home/ahmad/Desktop/OS/state/pytest.lock` (the gate takes the lock itself).

| Command | Real result | Verdict |
|---|---|---|
| `ruff check src/voice_os/studio src/voice_os/__main__.py tests/test_studio*.py tests/studio_fixtures.py` | All checks passed! | PASS |
| `mypy --strict src/voice_os/studio src/voice_os/__main__.py` (first runs) | 47, then 13, then 3 errors (variable reuse, a lambda default, an import alias shadowing the `studio` parser); all fixed | FIXED |
| `pytest -q -p no:cacheprovider tests/test_studio.py tests/test_studio_history.py tests/test_studio_web.py` (first run) | 1 failed, 60 passed in 2.11s: the flat-package test counted 27 modules where the fixture has 28 (the test's arithmetic) | FIXED |
| `node --check src/voice_os/studio/static/studio.js` | no output, exit 0 | PASS |
| `scripts/gate.py --targeted` (run 1, then stopped to apply UI fixes; run 2) | run 2: FAIL mypy (4 errors in layout.py: a loop variable used as int and list) and FAIL targeted ("1 failed, 252 passed, 225 subtests passed in 10.81s": the foundation rule pulled a cluster's own hub, `ui_core`, into the foundation and left its cluster isolated) | FIXED |
| `scripts/gate.py --targeted` (run 3, before 6d4d367 and db7f617) | `PASS mypy, ruff, catalog, size, append_only, categories, secrets, commits, mic, revert, logs, targeted`; "OK: no violation of the checks that ran (7 advisory)"; exit 0. Advisories: the base 4cb28e9 has no recorded whole-suite run; the entry files are named for batch `aios-studio` while the branch's last part is `studio` (named as the brief asks) | PASS |

### Measured on this repository (read-only; main checkout at 4cb28e9: 505 files, 301 modules, 177,293 lines)

| Run | Real result |
|---|---|
| `/usr/bin/time env PYTHONPATH=src python -m voice_os.studio.cli /home/ahmad/Desktop/OS --history 1 --state <scratch> --out <scratch>` | 1 version in 2.8 s; wall 2.90 s, peak RSS 48,756 KB; 301 modules, 22 components |
| `/usr/bin/time env PYTHONPATH=src python -m voice_os.studio.cli /home/ahmad/Desktop/OS --history 8 --state …/studio-sample --out …/studio-sample` (at 6d4d367, the sample kept) | 8 versions in 6.3 s; wall 6.52 s, peak RSS 59,772 KB (a first run before the foundation fix: 6.2 s, 0:06.43, 60,948 KB). Versions 637e2a7 (0 modules, 1 component) → 8c3b41c (43, 12) → 5baf69b (83, 15) → bde6fdc (95, 17) → fc095f2 (106, 17) → a680609 (141, 21) → 834054e (203, 18) → 4cb28e9 (301, 22); "the working tree is the same as HEAD: no WORKTREE version" |
| scan / parse / snapshot of one working tree (aios-studio worktree, 514 files) | scan 0.05–0.08 s, facts 2.8–3.1 s, snapshot 0.05–0.11 s; 843 KiB JSON |
| web routes on the sample (`Studio(...).routes()`, in process) | svg architecture 12 ms (29 KiB), all dependencies 17 ms (52 KiB), dependencies of voice_os/fileagent 13 ms, classes 8 ms, sequence 7 ms, diff 13 ms; design 14 ms (832 KiB); diff JSON 9 ms |
| voice_os grouping at 4cb28e9 | 134 modules → 15 groups of 2–19 modules (+ foundation: cancel, paths, text); layers 0–9 over eager imports; 109 component dependencies, 54 implied (not drawn by default); `cycles` 4 (largest 57 modules, through lazy imports), `import_cycles` 0 |

The sample is in `/home/ahmad/Desktop/OS/state/backups/program/aios-2026-11-17/studio-sample/` (`studio/os-a68e8a/`:
`index.json` and 8 snapshots, 0.8 KB–801 KB; `report.html`, 186 KB). Per-version seconds in a snapshot's `analysis`
leave out files the working-tree pass parsed first (HEAD shows 0.11 s); the totals above are wall time.

MANUAL-PENDING: the page inside the console in a real browser (needs CONSOLE merged): 1. `voice-os console`;
2. open Studio in its navigation; 3. choose "voice-os" or type `/home/ahmad/Desktop/OS`, Analyse with 8 versions;
4. scrub the timeline, open each tab, drag and wheel on a diagram, pick two versions in Diff; 5. press "Watch this
version" (THEATER's page opens with `project` and `version`). The SVGs were checked as XML and rasterised with
ImageMagick here, not in a browser.
