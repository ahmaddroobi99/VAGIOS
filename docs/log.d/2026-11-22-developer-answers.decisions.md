# Decisions — developer-answers — 2026-11-22

Batch 4 of `state/verification/finish-2026-11-21/requirements/BATCHES.md`, branch `feat/developer-answers` from
`integrate/finish-2026-11-22` 250b2449. Files owned: `src/voice_os/codehelp.py`, `devtools.py`, `files.py`,
`patches.py`, new `tests/test_dev_answers.py` (and its line in `scripts/test_report.py`). Every answer here stays
read-only; git runs only on scratch repositories in the tests. Started 2026-11-22 by one agent (stopped by a usage
limit before committing), judged and finished 2026-11-23 by a second.

## D1. The push state is a sentence of its own, after `changes_line` (DEV-012, AT-N)

- Decision: `codehelp.upstream_line(status, remote)` reads the porcelain header (`## branch...upstream [ahead N,
  behind M]`, `[gone]`) and `run_project_changes` adds its sentence after the files sentence: "2 commits not pushed to
  origin/main and 1 behind it, as of the last fetch." / "3 commits behind origin/main, ..." / "Up to date with
  origin/main, ..." / "main has no upstream, so I cannot say whether it is pushed." / "The upstream of x, origin/x, is
  gone, ...". `changes_line` keeps its return value.
- Alternatives: change `changes_line` itself (the batch's wording). Rejected: `tests/test_codehelp.py::ChangesLineTests`
  pins its exact sentence for a header with "[ahead 1]", and that file is not this batch's to edit.
- Evidence: `tests/test_dev_answers.py::GitStatusTests::test_ahead_and_behind_are_said`,
  `::test_the_porcelain_header_alone`, `::test_no_upstream_is_said`; the old pins still pass (testlog).

## D2. Nothing is said about pushing in a repository with no remote at all (left for later)

- Decision: "no upstream" is said when the repository has a remote (`git remote`, which only lists) and the branch
  tracks none. In a repository with no remote, nothing about pushing is said yet.
- Reason: `tests/test_codehelp.py::ProjectChangesTests::test_git_status_of_the_project_in_view_is_read_without_writing_anything`
  pins the whole answer for a remote-less repository ("In demo. On branch main: 2 files changed. ..."); editing that
  pin is outside this batch's files. Saying "it has no remote, so nothing is pushed" there is the remaining part.

## D3. Merged into which default branch, and how it is read

- Decision: the default branch is the branch a remote's HEAD names (origin's first: `refs/remotes/origin/HEAD`, as a
  clone sets it), else a local `main`, else `master` (`git for-each-ref`, one read). Merged is
  `git branch --list --merged <default> --no-column --no-color --format=%(refname)`: "feat is merged into main." / "feat
  is not merged into origin/main." On the default branch itself nothing is said; when the refs list and hold no
  default branch: "I found no main or master branch to say whether feat is merged."; when git cannot list them (a read
  voice_os.readgit refuses, a timeout) nothing is said (the 2026-11-23 review: the first draft said "no main or
  master branch" then too, a claim git had not made).
- `--no-column`: a spike on git 2.53.0 showed that `column.ui=always` puts `git branch --format` names on one line, so
  a merged branch would read as not merged (pinned: `::test_a_column_setting_does_not_hide_a_merged_branch`).
- A remote default is preferred over a local main (`::test_the_remote_default_branch_is_preferred_when_known`): merged
  into origin/main is what a pull request's merge looks like; the push sentence already says "as of the last fetch".
- Every git read goes through `codehelp._git` (voice_os.readgit: nothing the repository's config names runs, no
  transport). git fetch never runs: the tests record every git command line and allow only config, status, diff,
  remote (no arguments), for-each-ref, rev-parse and `branch --list`; their remotes are configuration and
  `update-ref` only.

## D4. The test command and framework markers in "explain this project" (SPEC-10.4)

- Decision: after "Tests are in ...", "The test command is python -m pytest." (npm test, cargo test, go test), when
  `devtools.declared_tests` finds one and `devtools.declared_in` names the project file that declares it; then
  "Frameworks: Django, pytest." from fixed tables (`devtools.frameworks`: requirements.txt, pyproject.toml incl.
  `[tool.pytest.ini_options]` and Poetry/PEP 735 groups, package.json; markers manage.py, pytest.ini, conftest.py).
  Each table is read against its own language's files only. The files they came from join the Evidence list.
- Trimmed on review (2026-11-23): the first draft also had Rust (Cargo.toml) and Go (go.mod) framework tables that no
  test reached; they were dropped (AGENTS.md §4: no code for later). A Rust or Go project still gets its test command.
- The command is said as a person types it, never `TestCommand.shown()` (which has the project's `.venv` interpreter
  path: `tests/test_m6.py::ReadOnlyProjectTests::test_explain_and_search_cite_this_tree` forbids "/home" in this
  repository's explanation).
- Each sentence only when there is something to say, so a project with neither keeps its answer
  (`tests/test_m6.py::ReadOnlyProjectTests::test_explain_cites_files_and_skips_the_body`, not this batch's file).
- Manifests are read through `files._safe_text` (inside the project, not a secret file, 64 KiB); a manifest that does
  not parse adds nothing; only table names are said, never a manifest's own text.

## D5. Remaining risks after "apply the change" (SPEC-10.9)

- Decision: the apply reply says, before its undo sentence, "Remaining risks: 1 test fails: tests/test_app.py::
  test_total." / "...; no test imports other.py, so the tests did not check it." / "no test checked the change." (no
  declared tests) / "the tests did not run ..." / "the tests did not finish ..." / "none the tests show; they passed
  and import every changed code file.". The patch history keeps `failed_tests`, `untested_files` and `risks` (names
  only, as its other lines) on the `tested` line when the tests ran, and on a `risks` line of its own when no test ran
  (none declared, or they could not start).
- Why on the `tested` line: the first draft wrote a `risks` line after it, and
  `tests/test_fixes.py::FixTests::test_the_whole_flow_across_two_files` pins the history's steps as proposed, applied,
  tested, undone (green run 2026-11-23 02:18: 1 failed). That file is not this batch's; the risks are a property of
  the test result, so they join its line and the steps stay as they were (pinned in this batch's test too).
- "No test imports" is `devtools.untested_files`: test files found by name (or in a tests/test/__tests__ folder),
  outside SKIP_DIRS and hidden folders, at most 400 (the walk stops there), read through
  `files._confined_file`/`_safe_text_from_file`; a Python or JavaScript file counts as imported when a test imports
  one of its module names, a Go file when its folder has a `_test.go`, a Rust file when it holds its own `#[test]` or
  `#[cfg(test)]` (Rust's unit tests live in the file; the first draft missed them) or a test names it. A heuristic
  that under-counts what tests reach; it never invents a test. Files that are not code are not listed, so the
  all-clear says "every changed code file" (the first draft said "every changed file", which a README change made
  untrue). Pinned by `::UntestedFilesTests::test_each_language_counts_what_its_tests_reach`.
- Alternatives: run coverage. Rejected: it needs a tool the project may not have and runs more of its code.

## D6. Naming the project in a proposal (SR-10, naming part); the rest deferred

- Decision: every proposal (one file, a new file, a change set) adds "The file is in the demo project, at
  ~/Projects/demo." (folder from the home folder when inside it, `patches.folder_said`) after the diff's place.
- Not at the start ("Proposed change to app.py in demo (...)"): tests/test_patches.py, test_scenario.py,
  test_fixes.py and test_codehelp.py pin the proposal's first words, and they are not this batch's files.
- Deferred: the apply question ("Say approve to apply the proposed code change ...") is worded in
  `src/voice_os/controls.py` (`goal()` for APPLY_CHANGE) and read by `runtime.py`; neither is this batch's file. The
  first draft pinned it with a test marked `expectedFailure`; dropped on review, since a test marked to fail is a
  skip in effect: the gap is recorded here and in the status file instead. The "which project" question instead of
  the last-used fallback changes the flow: Ahmad's decision.

## D7. Before-evidence without `git stash`

- Decision: the failing run before the change is the final `tests/test_dev_answers.py` copied alone into a detached
  worktree at the base (`.claude/worktrees/req-developer-answers-before`, 250b2449, left in place) and run there.
- Reason: the coordinator's correction of 2026-11-23: the stash stack is shared by every worktree and parallel agent.
  The first draft's red runs (2026-11-22 10:29-10:34) used a stash of `codehelp.py`; they are superseded and not
  cited as evidence.
