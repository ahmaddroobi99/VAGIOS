# Batch asked-skills (feat/asked-skills)

- Milestone: the completion run's section W6-A (`state/verification/mission-2026-11-25/plan/WAVES.md`, re-scoped
  2026-11-28): DIRECTIVE_10 Phase D (an approved project found by its spoken name, locally, with no cloud question),
  the directive's wordings (panel finding A2), clean and dirty repository tests. Base 1f8a62e1.
- Checklist (requirement -> test):
  - [x] an approved project found by its own name -> tests/test_asked_skills.py::ProjectNameTests (grammar in
    `controls.py`; whole-name match `files.FileLibrary.spoken`, `projects.spoken_roots`, part rule in `sounds_like_root`)
  - [x] aliases the owner defines -> ::AliasTests (`<project>: <name>, …` lines in `config/approved-roots.txt`,
    read by `files.load_library`; none shipped)
  - [x] the answer to "Say which project" -> ::WhichProjectTests (new pack `src/voice_os/projectask.py`, one line
    `"voice_os.projectask"` at the end of `packs.MODULES`; coordinator's answer 6)
  - [x] the directive's git-status and test wordings -> ::WordingTests (grammar in `controls.py` `_asked`, one
    splitter verb in `agent.py`; no tier moves)
  - [x] clean and dirty repositories -> ::CleanDirtyTests (test only: `codehelp.run_project_changes` already
    tells the states apart; scratch repositories in a temporary folder, never the person's own)
  - [x] MANUAL-PENDING steps for the owner in the testlog (22 numbered steps, one or more per phrase of
    `docs/USER_GUIDE.md` this batch added; not run: they need the desktop and the microphone)
- Review round 1 (`asked-skills/review-r1-full.json`, coordinator's answer 7):
  - [x] F1, F2: a project's name is never free words -> ::WordingTests::test_a_project_question_then_another_command_is_still_two_steps,
    ::WordingTests::test_what_changed_in_my_files_is_still_the_file_changes_report, ::ProjectNameTests::test_other_words_are_planned_as_at_the_base
  - [x] F3, F4: the Stop and the claim's other guards pinned -> ::WhichProjectTests::test_after_a_minute_or_a_stop_the_name_is_not_an_answer,
    ::test_a_sentence_of_several_steps_between_drops_the_question, ::test_a_name_that_only_sounds_like_a_project_is_not_an_answer,
    ::test_the_question_is_answered_only_after_the_step_that_asked_it
  - [x] F5: scratch repositories without the person's git config -> `_GIT_ALONE` in tests/test_asked_skills.py
  - [x] F7: the claim's own clock -> `projectask._now`, patched by the 60-second test
  - [x] F6: the name said next answers "… could be A or B" -> ::AliasTests::test_the_name_said_next_answers_which_of_two_projects
- Out of this batch since the re-scope: the terminal in a folder, the file copy, the single-file rename.
- Notes and checkpoints: `state/verification/mission-2026-11-25/asked-skills/`.
- Blockers: none. Not pushed, not merged.
