# Decisions: one temp folder per pytest run (branch fix/test-temp-cleanup, 2026-11-14)

Per-batch entry file (instead of editing docs/DECISIONS.md). Ahmad's answer of 2026-11-14 ("Yes, separate PR") to:
should the tests' leftover temp folders be fixed in a separate test-only PR? Test infrastructure only: no product code
and no existing test changed.

## 2026-11-14 — The defect: the tests leave every mkdtemp folder in /tmp

- **Evidence:** on 2026-11-14 the `/tmp` tmpfs had 1,048,574 of 1,048,576 inodes used (`df -i /tmp`), with 204,693
  top-level `tmpXXXXXXXX` folders owned by ahmad, dated 2026-11-11 to 2026-11-13; samples held test fixtures
  (`audit.jsonl`, `calc-project/`, fake `Downloads/`, fake `/proc` trees). Tests and tools failed with "No space left
  on device" until a reboot cleared the tmpfs. 61 test files call `tempfile.mkdtemp()`; few remove the folder. A whole
  run left 2,859 entries (`95c0a43` plus #51) and 2,920 (`e77cf2f`, #50) in the `TMPDIR` it was given.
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
- **Known limits:** a run killed outright (SIGKILL) leaves its one folder. pytest's own `tmp_path` folders (3 test
  files) now live in the run folder and go with it, so pytest no longer keeps the last three for inspection.
- **Alternatives:** fix the 61 files one by one (large diff over unrelated tests, and the next new test can leak
  again); `addCleanup` in a shared base class (most tests do not share one); a sweep of old `/tmp/tmp*` folders at
  start (deletes folders this run did not make).
