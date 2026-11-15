# Decisions: one temp folder per pytest run (branch fix/test-temp-cleanup, 2026-11-14)

Per-batch entry file (instead of editing docs/DECISIONS.md). Ahmad's answer of 2026-11-14 ("Yes, separate PR") to:
should the tests' leftover temp folders be fixed in a separate test-only PR? Test infrastructure only: no product code
and no existing test changed.

## 2026-11-14 — The defect: the tests leave every mkdtemp folder in /tmp

- **Evidence:** on 2026-11-14 the `/tmp` tmpfs had 1,048,574 of 1,048,576 inodes used (`df -i /tmp`), with 204,693
  top-level `tmpXXXXXXXX` folders owned by ahmad, dated 2026-11-11 to 2026-11-13; samples held test fixtures
  (`audit.jsonl`, `calc-project/`, fake `Downloads/`, fake `/proc` trees). Tests and tools failed with "No space left
  on device" until a reboot cleared the tmpfs. 61 test files call `tempfile.mkdtemp()`; few remove the folder. A whole
  run left 2,859 entries (`95c0a43` plus #51) and 2,920 (`e77cf2f`, `0554a16` and `d57e031`) in the
  `TMPDIR` it was given.
- **Product code:** not affected. `src/` has no `mkdtemp`; `sessiononly.py` uses `TemporaryDirectory` as a context
  manager and `screen.py` uses `mkstemp` for screenshots (not changed here).

## 2026-11-14 — Decision: tests/conftest.py gives each run one folder and removes it at the end

- `pytest_configure` makes `voice-os-tests-XXXXXXXX` with `tempfile.mkdtemp` where tempfile would have put the tests'
  own folders (the caller's `TMPDIR`, else `/tmp`), then points `tempfile.tempdir` and `TMPDIR` (inherited by the
  processes a test starts, e.g. the fake agents; `agentjobs` passes `TMPDIR` on) at it. `pytest_unconfigure` restores
  both and removes the folder. Before the removal every folder under it is made `0o700`, skipping symlinks, so a test
  that left a read-only folder is removed too and a symlink to a real folder outside is never followed;
  `shutil.rmtree` removes links without following them.
- **Why there:** the folder stays on the same filesystem as before (tmpfs) and outside any git repository. On
  2026-11-14 a `TMPDIR` inside the repository on ext4 made 6 tests fail: a git "demo" folder found the outer
  repository, and ext4 reused a removed file's inode (`docs/log.d/2026-11-14-latecancel-sync.testlog.md`).
- **Known limits:** a run ended by a signal pytest does not handle (SIGTERM, SIGHUP, SIGKILL) leaves its one
  folder; Ctrl-C (SIGINT) still removes it (measured by the review). pytest's own `tmp_path` folders (3 test
  files) now live in the run folder and go with it, so pytest no longer keeps the last three for inspection.
- **Alternatives:** fix the 61 files one by one (large diff over unrelated tests, and the next new test can leak
  again); `addCleanup` in a shared base class (most tests do not share one); a sweep of old `/tmp/tmp*` folders at
  start (deletes folders this run did not make).

## 2026-11-14 — Review (independent): request changes, all minor; taken

- **Should-fix, taken:** test 2 did not pin two of its claims. A removal that followed the link, or walked through it,
  or swept the caller's whole `TMPDIR`, still passed (the link's target was read-only and had no subfolder, and the
  `TMPDIR` started empty). Test 2 now starts with a file of the caller's in `TMPDIR` that must stay, links to a
  writable folder with a subfolder whose files and modes must stay, and also leaves an unreadable folder. The review
  ran these variants of the conftest against the stricter test: each failed it.
- **Nits, taken:** a run folder whose path is a symlink is left alone, saying so (before, its target was chmodded,
  0o755 to 0o700; a failing test first); folders are made removable with `chmod(follow_symlinks=False)` (race-free;
  on this machine a link raises `NotImplementedError` and its target is unchanged), falling back to the `islink`
  check only where that call is unavailable; a removal that leaves something is said in one line (a failing test
  first); the restore of `TMPDIR` and `tempfile.tempdir` is now pinned by calling the hooks on a copy of the module;
  the docstrings name the signals that leave the folder.
- **Noted, not changed:** `devgate.targeted_files` picks `tests/**/test_*.py` only, so a change to `tests/conftest.py`
  alone selects no targeted test; the whole suite is the check for it (src, out of scope here).
