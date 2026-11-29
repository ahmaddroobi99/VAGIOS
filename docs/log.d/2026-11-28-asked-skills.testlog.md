# Test log: batch asked-skills (W6-A), 2026-11-28

Branch `feat/asked-skills`, base `1f8a62e1`. Raw outputs in `state/verification/mission-2026-11-25/asked-skills/`.
Every run below is on fakes (temporary folders, a fake desktop, a recording spawn); nothing was said, heard, started
or shown on the desktop.

## Item: the directive's wordings (the fourth item of the section; committed first, it was written before the re-scope)

- Base dry run (`dry.py` over `voice_os.__main__.answer_phrase(dry_run=True)` with the fake desktop):
  `asked-skills/dry0.txt`. "check the git status", "git status of classroom os", "summarize the failures",
  "summarize the result", "run the existing test suite": "I did not catch that."; "show the git status of my current
  repository": `open_repository` tier 1. FAIL as expected.
- Red: `flock … pytest -q tests/test_asked_skills.py` at base code (`asked-skills/red12.txt`, test file as run:
  `test_asked_skills.red12.py`): 34 failed, 6 passed; every WordingTests wording failed. Two failures there were the
  test's own (`Command.args` is `Command.extra`; "open my classroom os repository" is `open_own_repository`, not
  `open_repository`): fixed in the test, not in the product. FAIL as expected.
- After: dry run `asked-skills/dry1.txt`: the git-status wordings plan `project_changes` 0, the summaries
  `test_results` 0, "run the existing test suite" `run_tests` 2, "open the voice os repository" and "show me the
  classroom os repo" still `open_repository` 1, and "open my project in vs code, check the git status, run the tests,
  and summarize the failures" four steps (`open_project` 1, `project_changes` 0, `run_tests` 2, `test_results` 0)
  once "check" is a step verb in `agent.py` (before it: "I cannot open that."). PASS.
- Focused: `flock … pytest -q tests/test_asked_skills.py::WordingTests tests/test_controls.py
  tests/test_voice_regression.py tests/test_clispeak.py tests/test_browse.py tests/test_projects.py
  tests/test_codehelp.py` (`asked-skills/item1-focused.txt`): 152 passed, 288 subtests passed. PASS.
- Words of the new grammar phrases in the small speech model: every word checked with
  `vosk.Model(COMMAND_MODEL).vosk_model_find_word` (git, status, check, current, repository, summarize, failures,
  result, results, existing, suite, test, tests, of, my, the, …): none missing. PASS.
- Gate (`asked-skills/gate2.txt`): FAIL, one test, `tests/test_c1_contracts.py::HandsFreeConformanceTests::test_the_phrases_that_act_without_her_name_are_the_pinned_ones`:
  the seven tier 0 phrases above now act without her name. Meant (decisions file, "Hands-free"); the fixture and the
  count were moved by those seven. Gate again: `asked-skills/gate3.txt`.

## Item: an approved project found by its own name

- Reproduction through the real actor on fakes (`dry.py`, no model configured; `asked-skills/dry2.txt`): "what
  changed in voice os", "what changed in classroom os", "is my voice os repository clean", "what branch is voice os
  on", "what changed since the last commit": "No command does that, and answering questions needs a language
  model" (the model path). FAIL as expected.
- Red: `tests/test_asked_skills.py::ProjectNameTests` run against an export of the code at 5ce45288 (the new test
  file copied in; `asked-skills/item2-red.txt`): 15 failed (every phrase of the three tests, including "what
  changed in os", "what changed in voice" and "is my os repository clean", which reached the model path). FAIL as
  expected.
- Focused, first run (`asked-skills/item2-focused-1.txt`): 4 failed, 151 passed: the test's own check
  `assertNotIn("approve", …)` matched the word "approved" in the expected sentence; changed to "Say approve" (the
  consent question's words), the product unchanged.
- Focused (`asked-skills/item2-focused.txt`, `run-item2b.sh`: test_asked_skills, test_controls, test_voice_regression,
  test_projects, test_codehelp, test_c1_contracts, test_clispeak, test_release_docs, test_acceptance_procedures,
  test_parse_golden): 178 passed, 1620 subtests passed. PASS.
- Words of the new grammar phrases in the small model (`vosk_model_find_word`: what, changed, in, voice, os, is, my,
  repository, clean, branch, on, show, the, git, status, of, since, last, commit, has, classroom): none missing. PASS.
- Part of a name and two matches (their own commit). Red against an export of 2b64e7e9 (`asked-skills/item2b-red.txt`):
  "what changed in classroom" read classroomos by sound; "what changed in voice os" with a second root whose folder
  is `voiceos` read voice-os without asking. 2 failed. FAIL as expected.
- Focused (`asked-skills/item2b-focused.txt`: test_asked_skills, test_projects, test_codehelp, test_browse,
  test_agentjobs, test_voice_regression, test_controls): 202 passed, 856 subtests passed. PASS.
- Gate (`asked-skills/gate5.txt`): FAIL: a mypy type (a reused variable name in `projects.resolve`) and
  `tests/test_file_window_targeting.py::FileWindowTests::test_approved_projects_with_the_same_workspace_name_are_not_disambiguated_by_title`:
  the first version asked about any name that was one project's listed name and another's folder ("alpha" with a
  second project in a folder `Alpha`). Changed the product, not the test: a listed name wins over a folder name,
  and only two folders of the name (or, later, two owner-given names) are asked about. The ambiguity test changed
  with it (two folders named `Robotics`). Red again against the export of 2b64e7e9 (`asked-skills/item2c-red.txt`):
  1 failed ("robotics" read the first project, spare). FAIL as expected.
- Focused (`asked-skills/item2c-focused.txt`: test_asked_skills, test_projects, test_file_window_targeting,
  test_codehelp, test_browse, test_agentjobs): 169 passed, 745 subtests passed. PASS. Gate again: `gate6.txt`.

## Item: names the owner gives a project

- Red against an export of 3fe8e33e (`asked-skills/item3-red.txt`): `tests/test_asked_skills.py::AliasTests`, 4
  failed (no spoken names are read; `ApprovedRoot` has none). FAIL as expected.
- Focused, first run (`asked-skills/item3-focused-1.txt`): 3 failed: "what changed in my voice project" and "… in my
  work" reached `resolve` as "voice" and "work" (the grammar dropped "my" and "project"). Fixed in the product (the
  name is kept as said; `projects._said_forms`, decisions file); the test's expected sentence for an unknown
  "my robot" changed to name "robot", the barest form, as every other not-approved sentence does.
- Focused (`asked-skills/item3-focused.txt`: test_asked_skills, test_projects, test_codehelp,
  test_file_window_targeting, test_browse, test_project_binding, test_bound_targets, test_windows, test_controls,
  test_voice_regression, test_c1_contracts): 230 passed, 1415 subtests passed. PASS.

## Item: the answer to "Say which project"

- On fakes before the tests (two scratch repositories, nothing in view): "what changed in the project" → "Say which
  project. …"; "voice os" → "I did not catch that." with a first claim that read the audit row's outcome: the row of
  `project_changes` (a private capability) keeps "Read 63 characters aloud.", not the words. The claim now finds the
  asking step by its task id (decisions file).
- Red against an export of d78525e1 (`asked-skills/item4-red.txt`): `tests/test_asked_skills.py::WhichProjectTests`,
  8 failed (no `voice_os.projectask`; the name was not taken). FAIL as expected.
- Focused, first run (`asked-skills/item4-focused-1.txt`): 3 failed. (1) "run the tests" then "voice os": `run_tests`
  says the question outside its step's task (the note's task id was empty), so the claim found no row: the asking
  row is now found as the one audit row written since the note (`AuditLog.count`). (2) "what time is it" between the
  question and the name did not drop it: the actor answers the clock itself and the claim never sees those words; a
  gap recorded in the decisions file (needs `ptt.py`), the test now puts a runtime command in between. (3) Hands-free:
  "layla voice os" in one breath is read as a sentence (`handsfree.addressed`); the test and the decisions file now
  say "hey Layla, voice os" or "Layla" alone and then the name.
- Focused (`asked-skills/item4-focused.txt`: test_asked_skills, test_packs, test_handsfree, test_projects,
  test_codehelp, test_c1_contracts, test_c1_owners, test_c0_ratchets, test_capability_contract, test_size_budget,
  test_contextstore): 280 passed, 2418 subtests passed. PASS. Gate: `gate8.txt`.

## Item: clean and dirty repositories

- No red run: the item is test only (decisions file); the product already tells the states apart. The new test
  `tests/test_asked_skills.py::CleanDirtyTests::test_a_clean_and_a_changed_repository_are_told_apart` passed at
  first run against the unchanged product, which is the evidence that the behaviour was already met.
- Focused (`asked-skills/item5-focused.txt`: `flock … pytest -q tests/test_asked_skills.py`): 21 passed, 56
  subtests passed. Said: clean "In voice-os. On branch main: nothing has changed since the last commit."; one
  changed file "In voice-os. On branch main: 1 file changed. app.py modified, 1 added and 1 removed."; one new file
  "In voice-os. On branch main: 1 file changed. notes.txt new." PASS.

## Review round 1: F1, F2 (the name is never free words) and F6 (the name answers "… could be A or B")

- Red (`asked-skills/fix-r1-red.txt`; the round-1 tests an engineer before this pass had written, against
  42d70599's code): `flock … pytest -q tests/test_asked_skills.py` -> 47 failed (subtests counted), 24 passed.
  Among them `WordingTests::test_what_changed_in_my_files_is_still_the_file_changes_report`,
  `ProjectNameTests::test_a_project_question_and_another_command_run_both`,
  `::test_an_approved_projects_name_the_grammar_does_not_hold_is_found_too`,
  `AliasTests::test_the_name_said_next_answers_which_of_two_projects`. FAIL as expected.
- Focused after the fix (`asked-skills/fix-r1-focused-1.txt`): 1 failed, 30 passed: the sound-alike test of F4 used
  "voice o s", which is the name itself with spaces (files._key), not a sound-alike; it now uses "close resume o s"
  (a sound-alike `projects.sounds_like_root` takes for classroomos). PASS after.
- Parse differential over the review's 1020 phrases (`asked-skills/fix-r1-parse-diff.txt`): against the base
  1f8a62e1 no phrase that planned a capability plans another; "what changed in my files" is `file_changes` again;
  "what changed in python", "… in the last commit", "is it clean" and 14 more are dictation again, as at the base.
- Focused (`asked-skills/fix-r1-focused-2.txt`: test_asked_skills, test_controls, test_voice_regression,
  test_parse_golden, test_handsfree, test_projects, test_codehelp, test_fileops, test_file_window_targeting,
  test_packs, test_c1_contracts, test_c0_ratchets, test_capability_contract, test_size_budget, test_browse,
  test_planning, test_project_binding, test_planned_steps): 356 passed, 2408 subtests passed. PASS. Gate:
  `gate11.txt`, exit 0.

## Review round 1: F3, F4, F5, F7 (the tests of the claim's guards; the scratch repositories' git configuration)

- F3 red: the reviewer's mutation (the Stop check removed) left the Stop test green, because the test actor kept
  its cancelled token and answered "Stopped." (`review-r1-full/probe-stop.txt`). The test now calls
  `actor.use_cancel(CancelToken())` after `halt()`, as the panel does.
- Mutations of the whole fix (`asked-skills/fix-r1-mutate.sh`, an export in the scratchpad, under the lock;
  `asked-skills/fix-r1-mutations.txt`): unmutated 32 passed; each of these fails its tests: M1 Stop check removed,
  M2 audit-row count, M10 argument equality, M11 verified flag, M13 the claim takes a sound-alike, M6 the minute,
  F1 the "and/then" guard, F2 every name known to the grammar, the library claim removed, the library claim over a
  planned capability, the "says it means a project" forms removed, F6 no note on "could be A or B". PASS (every
  mutation caught).
- F5: `_repository` and the CleanDirtyTests git calls run with `GIT_CONFIG_GLOBAL=/dev/null`,
  `GIT_CONFIG_NOSYSTEM=1` and `-c commit.gpgsign=false` (`tests/test_dev_answers.py` does the same).
- F7: `projectask._now` is the module's clock; the 60-second test patches it.

## MANUAL-PENDING: the phrases of this batch, said at the desktop by the owner

Nothing above was said, heard or shown on the desktop: every row is on fakes. These steps are for Ahmad, with
Voice OS running from the merged branch, the microphone on, and push-to-talk (in hands-free, start each phrase with
"Layla"). Every phrase below is a fixed grammar phrase or the "Say which project" answer (`parse` plans it with no
model; checked on fakes in `tests/test_asked_skills.py`); none of them should ever show a question about sending
words to a cloud model. If one does, that step FAILS: note the phrase and the reply. The exact words after "On
branch …:" depend on the real state of the repository; a line about the upstream ("Up to date with origin/main, as
of the last fetch.") may follow. Status of every step: MANUAL-PENDING.

The directive's wordings (`::WordingTests`):

1. Put the VS Code window of voice-os in front. Say "check the git status". Expect "In voice-os. On branch …" (the
   files changed, or "nothing has changed since the last commit."); no Firefox page opens.
2. Same window in front. Say "show the git status of my current repository". Expect the same kind of answer as
   step 1, and no GitHub page.
3. Say "git status of classroom os". Expect "In classroomos. On branch …".
4. In a session where no tests have run yet, say "summarize the failures", then "summarize the result". Expect
   "No tests have run in this session. Say run the tests." for each.
5. With voice-os in view, say "run the existing test suite". Expect the question "Say approve to run the declared
   tests of …, which runs its code here." with the project's name. Say "reject" (the whole suite of voice-os is long and needs memory). Expect
   "Rejected."
6. With voice-os in view, say "open my project in vs code, check the git status, run the tests, and summarize the
   failures". Expect VS Code with voice-os in front, the git answer, then the approve question for the tests (the
   run stops there and Layla names the step it did not run). Say "reject".
7. Say "open the voice os repository". Expect the GitHub page of the repository in Firefox, as before this batch
   (or "Search GitHub first." when no GitHub page is in view), not a git answer.

An approved project found by its own name (`::ProjectNameTests`):

8. Put a window that is not VS Code in front (the file manager, say). Say "what changed in voice os". Expect "In
   voice-os. On branch …" with no question about a cloud model or a folder.
9. Say "show the git status of voice os". Expect the same answer as step 8.
10. Say "is my voice os repository clean". Expect the same answer as step 8.
11. Say "what branch is voice os on". Expect the same answer as step 8 (it names the branch).
12. Say "what changed in classroom os". Expect "In classroomos. On branch …".
13. Put the VS Code window of voice-os in front. Say "what changed in the project", then "what changed since the
    last commit". Expect "In voice-os. On branch …" for each.
14. Say "what changed in the classroom project". Expect "classroom is not an approved project. Approved projects
    are voice-os, classroomos." Say "show the git status of os". Expect "os is not an approved project. Approved
    projects are voice-os, classroomos." Nothing runs and no model is asked. Then say "what changed in voice os and
    run the tests". Expect the git answer of voice-os, then the question to approve the tests (say "reject"). Say
    "what changed in my files". Expect the report of what Voice OS did to your files, as before this batch.

The answer to "Say which project" (`::WhichProjectTests`):

15. Put a window that is not VS Code in front. Say "what changed in the project". Expect "Say which project.
    Approved projects are voice-os, classroomos." Within a minute say "voice os". Expect "In voice-os. On branch …".
16. As step 15, but answer "classroom os". Expect "In classroomos. On branch …".
17. As step 15, then say "stop", then "voice os". Expect that "voice os" is not taken as the answer: no git
    answer. (A bare name that answers nothing is handled as before this batch; if Layla offers to ask a model, say
    "reject": this step checks only that no git answer comes.)
18. As step 15, wait more than a minute, then say "voice os". Expect no git answer (as in step 17). Then, as step
    15 again, say "what time is it" and then "voice os". Expect the time, then "In voice-os. On branch …" (the known
    gap of the decisions file: a quick answer the actor gives itself does not drop the question).
19. Hands-free: say "Layla, what changed in the project" with no VS Code window in front. Expect the question.
    Say "voice os" right after the reply. Expect the git answer of voice-os. Then say "what changed in the project"
    (without her name) and, after the question, "hey Layla, voice os". Expect the git answer again.

Names the owner gives a project (`::AliasTests`; these steps edit the owner's own config, so only Ahmad does them,
and step 22 undoes them):

20. Add the line `voice-os: my voice project` to `config/approved-roots.txt` and the line `my voice project` to
    `config/spoken-names.txt`; quit Voice OS and start it again so the speech model hears the name. Say "what
    changed in my voice project". Expect "In voice-os. On branch …".
21. Add the line `classroomos: my voice project` to `config/approved-roots.txt` as well (no restart is needed; the
    file is read again when it changes). Say "what changed in my voice project". Expect "my voice project could be
    voice-os or classroomos. Say which project." Say "voice os". Expect "In voice-os. On branch …".
22. Remove the lines added in steps 20 and 21 from both files (the shipped config gives no project another name,
    `::AliasTests::test_the_shipped_config_gives_no_project_another_name`), and start Voice OS again.

Clean and dirty (`::CleanDirtyTests`): no desktop step. The directive forbids changing the owner's real
repository to make a dirty state; steps 8 to 13 read whatever state voice-os and classroomos are in.
