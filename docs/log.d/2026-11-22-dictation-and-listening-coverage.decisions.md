# Decisions — dictation-and-listening-coverage — 2026-11-22

Batch 5 of `state/verification/finish-2026-11-21/requirements/BATCHES.md` (the requirements synthesis of 2026-11-22),
branch `feat/dictation-and-listening-coverage` from `integrate/finish-2026-11-22` = 250b2449. Owned files:
`src/voice_os/text.py`, `src/voice_os/stt.py` (grammar words only), two new test files, `scripts/test_report.py` (their
category). Everything else is tests only.

## D1. "bullet point" is a new line and "- ", in `text.apply_punctuation` (SPEC-2.3.3, bullet part)

- Decision: `_SWAPS` gains `("bullet point", "\n" + _ITEM)`; `_ITEM` is the private-use character U+E000, replaced by
  "- " after the spaces are tidied and the sentence case is set, so the space after the dash survives the final
  strip ("bullet point" alone gives "\n- ", as SPEC 2.3.3 asks). Any U+E000 already in the words is dropped first.
  The item's first word keeps the case the rest of the phrase has (lower case, as after ":"), the same in one phrase
  ("bullet point milk") and across phrases in the window's dictation (`dictation.FieldDictation._shape` lowers a
  phrase that continues a line); "the bullet pointed north" stays words.
- Alternatives: swap straight to "\n- " (the final `strip(" \t")` then drops the trailing space of a lone "bullet
  point"); capitalise the item's first word (the window's dictation would lower it again in the next phrase, so the
  two paths would disagree); a `dictation_punctuation` setting (spoken/literal), which the requirement row proposes:
  left out, the settings file belongs to `report.py`, not this batch.
- Effect on paths: the window's field dictation types the new line into the proved field (as "new line" does); listen
  mode refuses it with its "never presses Enter" reply (as "new line"); a search box (`sites.py`) turns the new line
  into a space, as before.
- Not changed: `stt.py`. The batch allowed adding "bullet"/"point" to the recognizer grammar only if the listen path
  needs them; `./voice-os listen` decodes free speech (`Transcriber.transcribe` with no grammar) and the window's
  dictation decodes with the free pass ("page" and "free" modes), so no grammar holds dictation words.
  `stt.SPOKEN_MARKS` (which readings the free pass prefers when equally likely) could list "bullet point" too; that
  is a recognition change needing the synthetic voice set, left as a finding.

## D2. M4.5: what a Bridge that goes quiet mid web-field dictation does is pinned as it is

- Finding: in the window's field dictation the Bridge is read for one thing only, the page's address when "send it"
  asks whether the page is a chat site (`FieldDictation.chat_site`, `can_send`). Typing never needs it: each phrase is
  proved with the marker read-back. So when the add-on stops answering, "send it" waits the bridge's 2 s, presses and
  types nothing, asks no approval, and says "This page is not one of them, or the add-on did not report it. Use the
  page's own button."; the bridge then counts the add-on gone, so the next "send it" refuses at once.
- The batch text says "dictation ends with an honest reply". Dictation does not end: it stays on, and later phrases
  are still typed after their proof (seen in the exploration run). Ending dictation on a Bridge loss would be a
  behaviour change in `dictation.py`/`ptt.py` (not this batch's files), and is not clearly better: the person can keep
  writing and press the page's own button. The test pins what is safe (nothing typed or pressed after the loss, no
  approval, the honest reason) and does not assert that dictation ends; the question is left for Ahmad (finding F1 in
  the status file).

## D3. Tests that pin implemented behaviour passed on their first run

Of the 14 requirement rows, 13 were IMPLEMENTED_UNTESTED or PARTIAL only for want of a test. Their tests were written
first and run before any product change: they passed (the behaviour exists), except the bullet point (failed, then
D1). They are pins, not proofs of new code; the first-run output is in the test log. They are committed on their own, before
the fix; the bullet point's test (`PunctuationTests::test_bullet_point`, split from the comma pin `::test_comma`)
comes with `text.py` in the next commit.

## D4. How the isolation test watches the audio paths (SPEC-4.4.2)

- A `sys.addaudithook` hook records, for the test's own thread only and only while the test watches, every socket
  event, process start and file opened for writing (event name and path; never audio). An audit hook cannot be
  removed, so outside a watch it returns at its first test (as `tests/guard_recorder.py` does).
- The audio is generated (a 440 Hz tone between stretches of zeros, 16 kHz 16-bit mono); `arecord` is a fake process
  object (`listen._arecord` patched), vosk a fake module (`sys.modules`), so no microphone or model is touched.
- The paths run once unwatched first, so first imports and their bytecode files are not counted as writes.
- The AST check of stt.py, handsfree.py and listen.py forbids direct imports of network modules (socket, ssl, http,
  urllib, requests, …, voice_os.amo, bridge, llm, assistant). listen.py imports voice_os.engine, whose add-on lookup
  can reach the network for an install command; that is not an audio path, and the dynamic watch covers what audio
  reaches.

## D5. REQ-P8-001.2: what "checkpoint" means for a single command

A single spoken command is not a stored task, so it has no `tasks.sqlite3` checkpoint. The test pins: its audit
record has a task id; the desktop snapshot taken after it (`Runtime.observed`, what a checkpoint keeps) carries that id
with source "store"; the next utterance gets another id; and the same command run as a one-step task through the
actor's orchestrator gets a stored task id and a checkpoint under it, its step's audit record with an id of its own.
