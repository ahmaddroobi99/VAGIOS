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
- Out of this batch since the re-scope: the terminal in a folder, the file copy, the single-file rename.
- Notes and checkpoints: `state/verification/mission-2026-11-25/asked-skills/`.
- Blockers: none. Not pushed, not merged.
