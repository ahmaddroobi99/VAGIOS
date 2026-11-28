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
