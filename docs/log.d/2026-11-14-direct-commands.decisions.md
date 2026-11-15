# Decisions: hands-free commands need no name (branch feat/direct-commands, 2026-11-14)

Per-batch entry file (instead of editing docs/DECISIONS.md). Ahmad's request of 2026-11-14, "remove layla and make the
command direct", and his answers to the two questions it raised: **only the wake word** (the name, the voice and the
window title stay) and **tier 3 keeps her name or the button**.

## 2026-11-14 — What changes, and what does not

- **Change (`handsfree.Gate.admit`):** in hands-free, a command, a sentence of commands or an autopilot goal acts
  without her name, at any time. The test is the one conversation mode already used after a named command (since
  2026-11-01): `is_command_phrase`, an autopilot goal, or a step or sentence of steps that is not an everyday sentence
  ending in an open of some name (`_sounds_then_a_name`). So the new behaviour is exactly conversation mode's, all the
  time. Push to talk already needed no name and is unchanged.
- **Unchanged:** talk that is no command is ignored ("so I told him the meeting moved", "and I go to Paris tomorrow",
  "thank you"); a question for the model still needs her name ("Layla, what is a kalman filter"); "approve submit"
  still needs her name or the button, every time (Ahmad's answer; `Gate.admit`'s tier-3 branch is untouched); paused
  still hears only stop words and "Layla, resume"; stop words, waiting answers and dictation as before; the follow-up
  window and "that's all" (which now only closes the window for free words); the prototype `voice_os listen` path
  (its own loop, not the app's hands-free) keeps "say computer".
- **Consequence, stated to Ahmad before he chose:** speech nearby that is a command now acts: tier 0-1 at once (open
  a site, scroll, a plain click); tier 2 still asks, but a nearby "approve" then grants it, as an "approve" said without
  the name always could while a question waited; tier 3 cannot be granted that way.
- **Words people see:** the orb ("Say a command"), the window's intro, status line, button, tooltip, Settings switch
  ("Hands-free: listen for commands"), the "not for me" mark on ignored speech, the spoken "Hands-free is on" reply,
  `lifecycle.hands_free_wanted`'s docstring, README, the user guide and the architecture diagram's label.
- **Tests:** a failing test first (`GateTests.test_a_command_needs_no_name_and_talk_still_is_ignored`: 9 commands
  ignored before, acted after; 7 non-commands ignored both before and after). Three tests that pinned the old rule
  now pin the new one, each with a comment saying what changed: commands without the name, a command after the
  conversation, and what "that's all" still does. The orb and Layla tests pin the new words. No tier-3, paused or
  sentence test changed.
