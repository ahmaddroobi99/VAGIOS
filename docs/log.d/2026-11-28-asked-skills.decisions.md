# Decisions: batch asked-skills (W6-A), 2026-11-28

Branch `feat/asked-skills`, base `1f8a62e1`. Scope since the re-scope of 2026-11-28 10:15 MST
(`state/verification/mission-2026-11-25/plan/WAVES.md`, section W6-A; coordinator's note 5): Phase D of the owner's
`DIRECTIVE_10_FINAL_RELEASE.md` (an approved project found by its own spoken name, on this computer, with no cloud
question), the wordings of its acceptance tests (panel finding A2), and the clean and dirty repository tests. The
terminal in a folder, the file copy and the single-file rename are out of this batch: they are not built (the work
an earlier engineer drafted on them is parked, uncommitted, in the notes folder: `termfolder.py`, `filecopy.py`,
`test_asked_skills.full.py`). Written before the code, as the project's rule of 2026-11-16 asks for anything the
person will meet.

## Files, with the coordinator's word

- `src/voice_os/controls.py` (the spoken grammar) in place of `commands.py`: coordinator's answer 1
  (`state/verification/mission-2026-11-25/asked-skills/coordinator-answer-1.md`): new phrases only, in one block
  (`_ASKED_*` and `_asked()`, just above `_OPEN_PROJECT`), one call line in `control_command` and one line in
  `_GRAMMAR`. `commands.py` is not touched.
- `src/voice_os/agent.py`: one step verb ("check") so the directive's four-step request splits.
- The module that answers project questions: `src/voice_os/codehelp.py` (`run_project_changes`, registered as
  `project_changes` in `registry.py`), which finds the project through `src/voice_os/projects.py` (`resolve`,
  `find_root`, `sounds_like_root`). How a spoken name finds an approved root is in `projects.py` and
  `files.FileLibrary`; changes there are named under each item below.
- One change of meaning, allowed by the coordinator's answer 2: "show the git status of …" stops opening a GitHub
  page (`open_repository`) and is the read-only git summary (`project_changes`).

## Phase D: what the person says, what happens today, the root cause, what will happen

- **Said** (the directive's acceptance phrases): "what changed in voice os", "what changed in the project" (project
  in view), "show the git status of voice-os", "is my voice os repository clean", "what branch is voice os on",
  "what changed since the last commit" (project in view).
- **Today:** live on the owner's desktop on 2026-11-28 (`demo-2026-11-28/live-typed.txt`, main 699b943f) "what changed
  in voice os" became a plan that first asks to send the person's words to cloud models "to find the folder for voice
  os project" (`find_folder`, tier 2 consent), then "what changed in the project". Reproduced through the real actor
  on fakes (`voice_os.__main__.answer_phrase(dry_run=True)`, fake desktop, no model configured;
  `asked-skills/dry2.txt`): "what changed in voice os", "what changed in classroom os", "is my voice os repository
  clean", "what branch is voice os on" and "what changed since the last commit" all reach the model path ("No
  command does that, and answering questions needs a language model"); with a model configured that path is the
  model's plan or answer, which is what the live run met.
- **Root cause:** the fixed grammar knows "what changed in the project / this project" but no wording with a
  project's name, and none of "is … clean", "what branch is … on", "what changed since the last commit". The actor
  (`ptt.Actor`) hands every phrase the fixed planner does not cover to the model (`_model_plan`: a question goes to
  `_answer`, anything else to the model's plan, or the autopilot), and the model chose `find_folder` to locate the
  folder. The lookup itself is already local: `projects.resolve` → `find_root` (`FileLibrary.named` /
  `by_folder`, whole name with case, spaces and hyphens removed by `files._key`), then `sounds_like_root`.
- **After:** those wordings are fixed phrases planned as `project_changes` (tier 0, read only) for the named
  approved project (or the one in view), resolved by `projects.resolve` on this computer: no model is asked and no
  cloud question is put. A name that is no approved project is answered with `resolve`'s one sentence, "<name> is
  not an approved project. Approved projects are voice-os, classroomos.", and nothing else is planned. The match is
  on the whole normalised name: "os" alone matches nothing.

## Item: the directive's own wordings for things that exist (grammar only, no tier moves)

- **Said:** "check the git status", "show the git status of my current repository", "git status of classroom os"
  (and "check / show the git status of <project>"); "summarize the failures", "summarize the result(s)";
  "run the existing test suite", "run the test suite".
- **Today (dry run at base, `asked-skills/dry0.txt`):** "show the git status of my current repository" is planned as
  `open_repository` (a GitHub page search, tier 1, `controls._OPEN_REPO`); the others are "I did not catch that.".
- **After:** the git-status wordings plan `project_changes` (tier 0, read only, the project in view for "my current
  repository", the named approved project otherwise); "summarize the failures / the result" plans `test_results`
  (tier 0); "run the existing test suite" plans `run_tests` for the project in view at its own tier (2, waits for
  "approve"). Phrases that open a repository page today ("open the voice os repository", "show me the classroom os
  repo") still do; a test pins both sides. "check" becomes a step verb in `agent.py`, so "open my project in vs
  code, check the git status, run the tests, and summarize the failures" is planned as its four steps.
- **Tier:** unchanged; these are the existing capabilities' tiers (registry). **Undo:** nothing to undo (reads).
- **Hands-free:** seven of the new phrases are tier 0 reads and so act without her name in hands-free, as "what
  changed in the project" and "explain the test results" already do (`handsfree.direct`): "check the git status",
  "show the git status of my current repository", "summarize the failures", "summarize the result", "summarize the
  results", "summarize the test failures", "summarize the test results". "run the existing test suite" (tier 2)
  still needs her name. Pins moved, by exactly those seven: `tests/fixtures/direct-phrases.txt` (seven lines added)
  and `tests/test_c1_contracts.py::HandsFreeConformanceTests::test_the_phrases_that_act_without_her_name_are_the_pinned_ones`
  (434 to 441, and its hash).

## Item: an approved project found by its own name (the first item of the section)

- **Grammar (`controls.py`, the `_asked` block):** "what changed in <name>" (with "has", and "since the last
  commit" after it), "is <name> clean" (and "is my <name> repository clean"), "what / which branch is <name> on",
  and "what changed since the last commit" (the project in view) plan `project_changes` with the name as said;
  "the project", "this project", "my repository" and the like mean the project in view, as before. The name is
  resolved by `projects.resolve`, on this computer, by the whole name with case, spaces and hyphens removed
  (`files._key`): "voice os", "voice-os" and "Voice OS" are all `voice-os`. `project_changes`' reply already names
  the branch and whether anything changed, so "is … clean" and "what branch is … on" need no new capability.
- **Old → new for the person:** before, these wordings went to the model (an answer, or a plan; live: a cloud
  question to find the folder). Now they are answered from git locally, or, for a name that is no approved project,
  with the existing sentence "<name> is not an approved project. Approved projects are …". (Superseded after review round 1: "what changed in <any words>" is a project question only when
  the words name an approved project or say they mean a project; see "Review round 1" below.) No tier moves (tier 0, read only); no new refusal wording.
- **Grammar words:** the phrases with "voice os" and each name of `config/spoken-names.txt` enter the command
  grammar (`parse.command_phrases`, one line in its spoken-names loop: the file answer 1 allows for "making a phrase
  heard"), so the small model can hear the name inside them.
- **Regression tests:** `tests/test_asked_skills.py::ProjectNameTests` (each directive phrase through the actor:
  the reply, the capability run, no model asked); `tests/test_codehelp.py`, `tests/test_projects.py`,
  `tests/test_controls.py`, `tests/test_voice_regression.py` unchanged and green.
- **Hands-free:** eleven of these grammar phrases are tier 0 reads and act without her name, as "what changed in the
  project" does: "what changed in", "is my … repository clean", "what branch is … on" and "show the git status of"
  for voice os and classroom os, and "what changed since the last commit", "what changed since my last commit",
  "what has changed since the last commit". Pins moved by exactly those eleven: `tests/fixtures/direct-phrases.txt`
  and the count in `tests/test_c1_contracts.py::HandsFreeConformanceTests` (441 to 452, and its hash).
- **A new question and a new refusal (their own commit, so they can be reverted alone; written before the code):**
  - *A part of a name.* Old: a spoken name that matched no project whole could still be taken by sound
    (`projects.sounds_like_root`, one or two letters off in a rough sound spelling), so "what changed in classroom"
    read classroomos ("classroom" sounds one letter short of "classroomos"). New: a spoken name whose letters are
    only a part of a project's name or folder name ("classroom", "voice", "os") is no project, and the not-approved
    sentence is said. Bent names that are no part ("classroom or was", "close resume o s") still find their
    project by sound. This applies wherever `sounds_like_root` is used (every project capability's `resolve`, the
    GitHub repository lookup in `browse.py`, the agent jobs' project words).
  - *Two projects.* Old: `projects.find_root` took the first root whose listed name matched, else the first whose
    folder name did, so a name that was the folder name of two projects was guessed. New: `resolve` takes the whole
    name against every approved project (`files.FileLibrary.spoken`): the projects it is the listed name of, else
    those whose folder has that name; two or more are asked about, never guessed: "<name> could be spare or extra.
    Say which project." Nothing runs. A listed name still wins over another project's folder of that name (the
    owner's own name for a project is the clearer one; `tests/test_file_window_targeting.py` pins that "alpha" is
    the project listed as alpha even when another project's folder is `Alpha`). `find_root` (used for names read
    from window titles) is unchanged.
  - Regression tests: `tests/test_asked_skills.py::ProjectNameTests::test_a_part_of_a_name_matches_nothing` ("what
    changed in classroom"), `::test_two_projects_that_answer_to_one_name_are_asked_about`;
    `tests/test_projects.py::SoundAlikeTests` unchanged and green.

## Item: names the owner gives a project (aliases)

- **At base:** the approved-projects file (`config/approved-roots.txt`, read by `files.load_library`) takes one name
  and one path per line and nothing else; `config/spoken-names.txt` only adds grammar phrases so the small model can
  hear a name, and grants or maps nothing ("This file grants nothing"). So an owner cannot say that "my voice
  project" means voice-os: added.
- **New:** in `config/approved-roots.txt` itself, a line `<project>: <spoken name>, <spoken name>` gives a listed
  project other spoken names, for example `voice-os: my voice project`. The first word with its colon can never be a
  project line (`files._NAME` has no colon; such a line was ignored before), so every existing file reads as it did.
  Each spoken name is plain lowercase words, letters and digits, at most four words (hyphens read as spaces), at
  most eight per project; a line for a project not listed, or a name of other characters, is ignored. They are kept
  on `ApprovedRoot.spoken_names` and matched by `FileLibrary.spoken` like a listed name: whole, case, spaces and
  hyphens aside, never a part (the part rule of `sounds_like_root` counts them too). A spoken name given to two
  projects, or one project's spoken name that is another's listed name, is asked about ("… could be A or B. Say
  which project."), never guessed. They grant nothing new: only a listed project can be named, and every capability
  checks the project's path as before.
- **No alias of our own:** the shipped `config/approved-roots.txt` gains no line; the directive's "AIOS" and "my
  voice project" are not added, because their mapping is the owner's to verify (a test pins that the shipped file
  gives no project another name). `docs/USER_GUIDE.md` says how to add one, and that adding it to
  `config/spoken-names.txt` too lets the small speech model hear it.
- **Regression tests:** `tests/test_asked_skills.py::AliasTests`; `tests/test_projects.py`, `tests/test_codehelp.py`
  and `tests/test_file_window_targeting.py` unchanged and green.
- **The name as said:** the grammar of the first item dropped a first "my" and a last "project" before resolving,
  so "what changed in my voice project" became "voice". Now `controls._asked` keeps the name as said (it still reads
  "the project", "my current repository" and the like as the project in view), and `projects.resolve` tries the
  name as said, then without a first "the", "my" or "this", then without a last "project", "repository", "repo" or
  "folder" (`projects._said_forms`), and the sound match takes the barest form. The not-approved sentence names the
  barest form ("my robotics lab repository" → "robotics lab is not an approved project. …").

## Item: the answer to "Say which project"

- **Said:** "what changed in the project" with no approved project in view and two approved; Layla: "Say which
  project. Approved projects are voice-os, classroomos."; the person: "voice os".
- **Today:** the name alone plans to no task, so it is "I did not catch that." or goes to the model path; the
  question that was asked is not run (live, `demo-2026-11-28/live-typed.txt`).
- **After (coordinator's answer 6):** a new pack module, `src/voice_os/projectask.py`, registered by one line at the
  end of `packs.MODULES` (`"voice_os.projectask"`). It adds no capability, tier or phrase. When `projects.resolve`
  says "Say which project. …" it keeps a note in memory (`ctx.notes["which_project"]`: the arguments, the time, the
  process's Stop count and the audit log's row count, nothing else; no context-store item reads it, so it never reaches disk, the audit log or
  the effect log). The pack's claim (asked by the runtime for words that plan to one step or to none) takes the next
  words only when they are the whole name of an approved project or a name the owner gave it
  (`projects.spoken_roots`; never a part, never a sound-alike), the note is under 60 seconds old, no Stop came since,
  and exactly one audit row was written since the note: the asking step's, unverified (its capability is taken
  from that row; the row's outcome is not read, since a private capability's words are not kept there). It then plans that same
  capability again with the project named: the same tier and the same approval (a tier 2 question such as "run the
  tests" still waits for approve). Two projects answering to the name: `resolve` asks which. The note is dropped by
  its one use and by any other words that reach the claim; words that do not (a multi-step sentence) still leave a
  newer audit row, so the old question is not answered by a later name.
- **Why the Stop count and the row count are kept beside the arguments and the time:** the row count finds the
  asking step's audit row, which names the capability (`resolve` itself is not told which capability called it). Stop
  does not clear the runtime's notes (`ptt.Actor.halt`, which this batch may not touch); `authgate.stops()` is the
  process's count of Stops, the way `installcap` binds its waiting choice to it. Both are ids and numbers, not the
  person's words.
- **Hands-free:** a bare project name is no fixed phrase, so it never acts without her name on its own
  (`handsfree.direct` is False). Said within the follow-up window after the reply to a command said with her name
  ("Layla, what changed in the project" → the question → "voice os" within `FOLLOW_SECONDS`), or in a conversation,
  it is taken; otherwise it needs her name: "hey Layla, voice os", or "Layla" alone and then the name ("Layla voice
  os" in one breath is read as a sentence by `handsfree.addressed`, as any bare name after "Layla" is).
- **A gap against the coordinator's limit 3 (said, not hidden):** words the actor answers itself without the
  runtime ("what time is it", "repeat that", "what did you hear") leave no audit row and never reach the claim, so
  they do not drop the question: within the minute the name still answers it. Closing it needs one line in
  `ptt.Actor._accept` (drop `notes["which_project"]` at every accepted phrase), and `ptt.py` is not this batch's. The question asked without her name (it is a direct phrase)
  opens no window, so the answer then needs her name too.
- **Regression tests:** `tests/test_asked_skills.py::WhichProjectTests`; `tests/test_packs.py` (the pack rules),
  `tests/test_handsfree.py` unchanged and green.

## Item: clean and dirty repositories (test only)

- **Decision:** no product change. `codehelp.run_project_changes` (the reader of `project_changes`) already reads
  `git status --porcelain=v1 --branch` and `git diff --numstat HEAD` and says a clean, a changed and a new file
  apart (`codehelp.changes_line`). What was missing is the directive's test: "Test both clean and dirty Git states
  using controlled test repositories. Never modify the user's real repository merely to create a dirty-state test."
- **The test:** `tests/test_asked_skills.py::CleanDirtyTests::test_a_clean_and_a_changed_repository_are_told_apart`
  builds the approved project voice-os as a scratch repository in a temporary folder (`_repository()`, as the other
  classes of the file do) and puts it in three states: clean, one changed file (`app.py`), one new file
  (`notes.txt`, the change undone). For each it asserts git's own porcelain line (so the state is what the test
  says), what Layla says to "what changed in voice os" and to "is my voice os repository clean", that only
  `project_changes` ran and no model was asked, and that reading changed nothing in the repository. The second
  approved project stays clean and is said clean.
- **Alternatives:** a fake git (a mocked subprocess) was not chosen: the directive asks for controlled
  repositories, and the neighbouring tests of this file and of `tests/test_codehelp.py` already run the real git,
  read only, on scratch folders. A staged-only state was left out: the section names three states.

## Review round 1 (review-r1-full.json; the coordinator's answer 7): the name must not be free words

- **Findings F1 and F2, one mistake.** `_asked` took any 60 characters after "in" / "of" as a project's name, so
  "what changed in the project and run the tests" (two steps at the base) became one step for a project named "the
  project and run the tests", and "what changed in my files" (`file_changes`, the fileops pack, at the base) became
  `project_changes` for "my files". This broke limit 1 of the coordinator's answer 1.
- **The rule (answer 7), as built:**
  1. *The words resolve to an approved project* by its whole normalised name or a name the owner gave it: the
     project question for that project. Two places do this. The grammar (`controls._asked`) takes the names it
     holds itself: "voice os" (this repository's own root) and those of `config/spoken-names.txt`
     (`parse.spoken_names`; "classroom os" is shipped), so those phrases stay fixed grammar phrases (the 18 direct
     phrases stay, and "what changed in voice os and run the tests" splits). Any other approved name ("what
     changed in lab seven", an owner name such as "my work") plans nothing in the grammar and is taken by the
     claim of `voice_os.projectask` (`_named`), which looks the words up in the library (`projects.spoken_roots`,
     whole names only) and only when the phrase planned nothing (`parse(...).kind == "dictation"`): a phrase that
     planned a capability keeps it whatever the owner's names.
  2. *The words say they mean a project* but resolve to none: "the X project", "the project X", "the X repository",
     "my X repo", and every "git status of X": `project_changes` for X, and `projects.resolve` says "X is not an
     approved project. Approved projects are …". No model is asked.
  3. *Every other case is planned as at the base*: "what changed in my files" is `file_changes` again; "what
     changed in python", "… in the last commit", "… in my code", "is it clean", "what branch is it on" are
     dictation again (the model's path, as at 1f8a62e1).
  4. *The name never takes "and …" or "then …"*: `_asked` returns nothing when the words hold "and" or "then"
     (`_JOINED`, as `_OPEN_PROJECT` already did), and so does the claim, so the sentence splits as at the base.
- **What stays from round 1:** the phrases with "the project", "this project", "my repository", "the current
  project" mean the project in view; the 18 direct phrases (tier-0 reads, 434 to 452) are unchanged.
- **Old → new for the person (against the round-1 head 42d70599):** general questions of the form "what changed in
  <words>" / "is <words> clean" / "what branch is <words> on" go to the model path again, as at the base, instead
  of "<words> is not an approved project"; a sentence with a project question and another command runs both steps.
  Against the base 1f8a62e1 nothing that planned a capability plans another (the review's parse differential over
  1020 phrases, re-run on the fix: `asked-skills/fix-r1-parse-diff.txt`).
- **Alternatives:** (a) let the grammar take every bare name and drop the joined ones only: still turns "what
  changed in python" into a refusal, against case 3. (b) Read the approved-roots file from the parse: the parse
  holds no library (`projects.resolve` does), and a parse that reads the owner's allowlist would make every grammar
  test depend on it. (c) Let the claim take every bare name, the grammar none: "what changed in voice os" would
  leave the grammar and the direct list, and "what changed in voice os and run the tests" would not split.
- **Finding F6:** "… could be A or B. Say which project." now keeps the same pending-question note as "Say which
  project. Approved projects are …" (`projects.resolve`, one call to `projectask.note` on the ambiguity branch), so
  the name said next answers it, through the same claim with the same checks (one use, one minute, Stop, the
  asking step's audit row). No capability, tier or wording changes.
- **Regression tests:** `tests/test_asked_skills.py::WordingTests::test_a_project_question_then_another_command_is_still_two_steps`,
  `::test_the_phrases_of_these_forms_that_planned_a_capability_at_the_base_still_do`,
  `::test_what_changed_in_my_files_is_still_the_file_changes_report`,
  `::ProjectNameTests::test_a_part_of_a_name_matches_nothing`, `::test_no_match_says_so_and_asks_no_model`,
  `::test_an_approved_projects_name_the_grammar_does_not_hold_is_found_too`, `::test_other_words_are_planned_as_at_the_base`,
  `::test_a_project_question_and_another_command_run_both`,
  `::AliasTests::test_a_phrase_that_planned_another_capability_keeps_it_whatever_the_names`,
  `::AliasTests::test_the_name_said_next_answers_which_of_two_projects`.
- **Findings F3, F4, F5, F7 (tests and one clock):** no behaviour changes. F7 gives `projectask` a module-level
  clock (`_now = time.monotonic`) so the 60-second test moves that clock only, not `time.monotonic` for every
  deadline in the actor. Alternative for F3, clearing the notes on Stop in `ptt.Actor.halt`: `ptt.py` is not this
  batch's, and the product is right (the Stop count is checked); only the test was blind.
