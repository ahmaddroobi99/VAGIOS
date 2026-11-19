# Test log: main baseline at `4cb28e9`, after I-1 (branch docs/main-baseline-4cb28e9, 2026-11-16)

Per-batch entry file. Documentation only. It records the runs on `main` after PR #62 (I-1) merged, so the gate
certifies `main` once this merges (Ahmad's directive of 2026-11-16, phase 5).

## 2026-11-16 — whole suite at main `4cb28e9` (PR #62 merged onto `be0c6ca`)

- A clean checkout of `4cb28e9` (detached, in `.claude/worktrees/i1-cloud-disclosure`, `models` linked), `PYTHONPATH`
  its `src`, under `flock /home/ahmad/Desktop/OS/state/pytest.lock`, `TMPDIR` in the session scratchpad:
  - `ruff check src tests scripts`: all checks passed. `mypy --strict src`: no issues found in 131 source files.
    `scripts/capability_catalog.py --check`: up to date. PASS.
  - Whole suite at main `4cb28e9` with `--junitxml`: **2780 passed, 0 failed**, 0 errors, 0 skipped, 7027 subtests
    passed in 379.57 s; exit 0; the `TMPDIR` held 0 entries after it. PASS. Output:
    `state/backups/program/phase-c/main-4cb28e9.txt`, `main-4cb28e9.xml`, `main-4cb28e9.static.txt`.
  - `scripts/gate.py --committed`: OK, 1 advisory (no recorded green run at the base; this entry is that record). PASS.
- The independent reviewer, separately, at `4cb28e9`: 2780 passed, 7027 subtests; mypy and ruff passed. Its 24
  mutations of the I-1 fix are each caught by `tests/test_cloud_disclosure.py`. Verdict on I-1 as merged: approve.
- Running Voice OS: pid 211572, started 21:04:19 from the main checkout at `4cb28e9`. The new module's bytecode
  (`src/voice_os/__pycache__/cloudsend.cpython-314.pyc`) was written at 21:04:20, by that process's import.
  `hands_free: false`, and no `arecord` process (the microphone is closed). The persistent state files (settings,
  context, tasks, audit, form drafts) have the same sizes and times as before the restarts. PASS.

## I-1 live acceptance: MANUAL-PENDING (Ahmad)

Automated tests are not live acceptance. Hands-free stays off until these pass. Push to talk only, with Firefox on a
real page, and the shipped `config/agent.txt` (a cloud summary route). Each check costs a few cloud requests on Ahmad's
key.

1. **Summary, asked and approved.**
   - Open an article in Firefox and say "summarize this page".
   - Expect "Say approve to send this page's title and text to … models through …, cloud models each named in the
     plan, to summarize the page in front."
   - Say "reject": nothing is said back as a summary, and `state/logs/model-usage.jsonl` gains no line.
   - Say it again, then "approve": the summary, and one new usage line.
2. **Choice over results.**
   - Search DuckDuckGo for a topic, then say "which one is about <a word in a title>".
   - Expect "Say approve to send your words and the search results on the screen to …, to pick the option that fits:
     …". "approve" gives the pick.
3. **A changed binding invalidates the approval.**
   - Say "summarize this page", then switch to another tab before saying "approve".
   - Expect "The tab in the window titled … changed since you asked, so I did nothing. …" and no new usage line.
4. **Read-only mode.**
   - Start Voice OS read-only and say "summarize this page".
   - Expect a refusal ("I am in read-only mode, so I can only look and read." or "Read only mode will not send …").
   - The evidence is the spoken refusal and the step's `audit.jsonl` record (approval rejected), not the usage log:
     read-only mode writes no usage line even when a request goes out.

Check 3 is added to §10's three by Ahmad's directive ("verify that changing any bound information invalidates
approval"). A changed provider list ("The cloud models changed since I asked, so I sent nothing.") is covered by the
automated tests only; a live check would mean removing a key.
- `scripts/gate.py` on this entry: OK, 2 advisories (the base `4cb28e9` is not yet certified, which this entry records; this branch corrects the I-1 fix batch's status file, N9). PASS.
