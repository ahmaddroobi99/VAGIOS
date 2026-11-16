# Decisions: simple hands-free commands need no name (branch feat/direct-commands, 2026-11-14)

Per-batch entry file (instead of editing docs/DECISIONS.md). Ahmad's request of 2026-11-14, "remove layla and make the
command direct", his answers to the questions it raised (only the wake word goes: her name, voice and window title
stay; tier 3 keeps "Layla, approve submit" or the button), and, after an independent review of the first version,
his choice of "safe direct".

## 2026-11-14 — First version, and what the review found

- **First version (`2be85c8`):** in hands-free every command-shaped utterance acted without her name, with the test
  conversation mode used: a command, a sentence of commands, an autopilot goal.
- **Independent review: request changes.** (B1, blocking) While an approval waited, a command said nearby took the
  question's place (`approvals.Broker.ask` supersedes), so the person's own next "approve" (or "Layla, approve
  submit") granted the nearby action; reproduced for tier 2 and tier 3. On `main` this could happen only inside a
  conversation opened with her name. The first version had also turned the one assertion that pinned the opposite
  ("delete everything" ignored while an approval waits) into its reverse. (S1) Everyday sentences started autopilot
  ("take over the world", "do it for me please"). (S2) Everyday sentences acted: 72 of 169 tested, against 1 on
  `main`, including two of `scripts/voice_eval.py`'s must-not-act sentences. (S3) A command said nearby opened the
  8-second window in which any words, questions included, acted. (S4) Texts still said the name was required. (S5)
  A test was missing (a command without the name must not name her for "approve submit"). The review's probe also
  opened three real Firefox tabs on Ahmad's machine (Gmail trash, Drive trash, an empty compose window); nothing was
  typed or sent; reported to Ahmad.

## 2026-11-14 — Ahmad's choice: "safe direct"

- **The rule (`handsfree.direct`):** outside a conversation and with nothing waiting, speech without her name acts
  only if it is one whole fixed command phrase (`parse.is_command_phrase`) whose plan needs no approval (tier 0 or 1,
  computed by the runtime's planner from the words alone) and is no click (a click's tier can rise when its control is
  found) and no writing (`new email`, `write an email`, `gmail compose`, and what the actor's `COMPOSE` and
  `WRITE_INTO` take), or one of the window's own controls (help, "what can I say", hands-free on and off, "pause
  listening"). Of 759 fixed phrases, 449 act without her name (430 plans of tier 0-1 and 19 controls); the count is
  pinned in a test.
- **Measured:** `voice_eval`'s 36 must-not-act sentences: 0 act. The review's 21 risky everyday sentences: 0 act. Of
  18 commands one would want: 15 act; "search for robotics", "click number two" and "open firefox and go to git hub"
  need her name.
- **Review fixes kept in every case:** while an approval waits, only its answers, stop words and speech with her name
  act (B1; this also applies inside a conversation, where it was possible on `main`); a simple command said without
  her name opens neither the 8-second window nor the conversation (S3); goals, sentences and own-word commands need
  her name outside a conversation (S1, S2).
- **Unchanged:** conversation mode after a named command (30 s of quiet; commands, sentences and goals); the follow-up
  window after a named command; tier 3 ("approve submit" needs her name or the button, every time); paused; stop
  words; dictation; the prototype `voice_os listen` path (its greeting says "Say Layla", unchanged).
- **Words people see:** the orb ("Say a command"), the window's intro, status lines, button and switch tooltips,
  Settings switch label ("Hands-free: listen for commands"), the "not for me" mark, the spoken intro, help opening
  and "Hands-free is on" reply, the `status` output, the help row, README, user guide (text, flowchart label, orb
  table) and the architecture diagrams.
- **Tests:** the failing-first test (`893663f`) is replaced by the rule's own test; "delete everything" while an
  approval waits is ignored again, as on `main`, and an unnamed simple command is ignored then too; a simple command
  opens no window and never names her for "approve submit"; after "that's all" an own-word command needs her name;
  the 449-phrase pin. Wording assertions in `test_layla` and `test_handsfree` follow the new texts.

## 2026-11-15 — Review round 2: request changes; all taken, one more answer from Ahmad

- **R2-1 (blocking), tiers bound at run time:** `direct()` judged the tier from the words, but a cloud route makes the
  explain/propose/describe capabilities tier 2 at run time (the review showed a nearby voice could start and approve
  sending project files to a cloud model), "open it" takes the tier of the list item, and "play the … video" rises to
  tier 3 for a download link (18 phrases). Now default deny: a capability whose `tier_of` reads arguments bound at run
  time (`bind` or `bound_arguments`) needs her name; key actions and key presses are the reviewed exception (their
  tier comes from the keys said).
- **R2-2, recipes:** three phrases matched a recipe the actor runs as an autopilot plan ("find a dark theme" and two
  more); `direct()` now refuses any phrase `recipes.recipe` matches.
- **R2-5, Ahmad's answer (2026-11-15):** simple commands that delete, cancel, overwrite or send data need her name:
  the memory changes (`Capability.stores`), "discard the change", the job and pipeline cancels, "copy that", the
  summaries (cloud) and "close this tab" (13 phrases).
- **R2-4, dictation (already on `main`):** the waiting-approval guard now comes before the dictation branch: while an
  approval waits, dictated words are not typed and cannot take its place; answers, stop and named speech still act.
- **R2-3, R2-6, R2-7:** the M5 check now comes right after the unnamed command; the texts say "other talk" is ignored,
  the README's "only these act" list names simple commands, the orb reads "Say “Layla” or a simple command"; the phrase
  test uses constants of its own and no longer pins a count that `config/spoken-names.txt` can change.
- **Result:** 415 of the 759 fixed phrases act without her name.
- **Noted, outside this change:** README's paragraph on "explain the project architecture" says it stays on this
  computer, while `config/agent.txt` routes it to OpenRouter first (pre-existing; for a later fix).

## 2026-11-15 — Review round 3: approve; two small regressions fixed

- **S-a:** with the waiting guard moved before dictation, "that's all" (and the other conversation enders) said while
  dictating in a conversation ended the conversation instead of being typed, unlike `main`. Order now: answers while
  something waits, then the waiting guard, then dictation, then "that's all".
- **S-b:** while the VS Code or coding-agent question waits, only "yes", "no", "yeah" and "nope" passed; the actor also
  takes "yep", "yes it is", "yes in the editor", "correct", "no it is not" (`ptt._YES`, `ptt._NO`), which `main`
  admitted in the follow-up window. The gate's answers now include the actor's sets (none grants tier 3).
- **Small:** `direct()` and its test read recipes as the actor does (`recipe(strip_aios(text))`); README says a form
  correction ("change email to …") needs her name while its preview waits; the status file's stale lines.
- **Not done (suggested, optional):** a spoken hint when dictated words are dropped because something waits (they show
  as "not for me" in the details window).

## 2026-11-15 — Review round 4: approve after one fix; taken

- **R4-a:** with something waiting, "that's all" was ignored but left the conversation and the follow-up window open
  (on `main` it closed them). The waiting branch now still ends them; a test pins it.
- **R4-b:** `_for_her` had taken the wider answer set, so "Layla, correct" or "Layla, yep" woke her as addressed;
  it uses the approval words again, as before ("correct" is an everyday word). The answers while something waits keep
  the actor's yes/no sets.
