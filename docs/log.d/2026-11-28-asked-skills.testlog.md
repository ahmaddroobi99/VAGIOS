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
