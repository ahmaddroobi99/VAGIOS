# I-3: the same operation at different tiers on different paths

Status: implemented (§8), 2026-11-17, overnight program, SAFETY workstream, branch `aios/safety`; §1–§7 are the
write-up as committed before the fix (`259826e`). Finding I-3 of
`docs/gios/phase-c/C1_ACTION_REGISTRY.md` §5.3; priority P1, fifth of the critical sequence (§9). Ahmad's
requirement: "Normalize equivalent UI and keyboard operations." The rule kept here: a tier is never lowered to make two
paths equal; the lower one is raised, or this write-up says why the two are not the same operation. Line numbers are
those of `0733483` (`src/` = `main` `4cb28e9`). Decisions taken overnight are marked **decided overnight, for Ahmad to
confirm**.

## 1. Old behaviour (facts at `0733483`)

The keyboard rule: keys that close, quit, save, cut, undo or lock are tier 2 (`keyactions._CHANGES`,
`keyactions.py:501-503`): Ctrl+W, Ctrl+Shift+W, Ctrl+Q, Alt+F4, Ctrl+F4, Ctrl+S, Ctrl+Shift+S, Ctrl+Z and the others.
`key_action`'s "save" and "undo" are tier 2 (`keyactions.py:227-229`), and `close_window` is tier 2.

| Operation | One path | Its tier | The other path | Its tier |
|---|---|---:|---|---:|
| close a window | "click close", "click close window" (`click_control`) | 1 | "close this window", "press alt f4" | 2 |
| quit an app | "click quit" | 1 | "press control q" | 2 |
| quit (Exit in a menu) | "click exit" | 1 | "press alt f4", "press control q" | 2 |
| save a file | "click save" (outside a dialog) | 1 | "save the file", "press control s" | 2 |
| close a tab | "close this tab", "close the tab" (`page_control`, presses Ctrl+W, `pagecontrol.py:27`; on the last tab Firefox closes the window, `pagecontrol.py:155-156`) | 1 | "press control w"; `close_window` | 2 |
| undo in a text box | the field's "undo" with nothing of its own left (`dictation.py:703-712` → `_app_undo`, `1085-1094`: Ctrl+Z in the app, unasked) | none asked | "undo", "press control z" | 2 |

- **Why a click was tier 1.** A click's tier is its label's words (`clicks.tier_for_label`, `clicks.py:149-151`): 1
  for an ordinary label, 3 for one whose words send, pay, delete, install and the like. "Close", "Quit", "Exit" and
  "Save" are ordinary words there. Only a confirming label ("OK", "Continue", "Save" …) takes a dialog's tier 2
  (`clicks.py:237-243`), so "click close" is tier 1 in a dialog too, and "click save" is tier 1 outside one. The three
  ways to click (by words `registry.py:329-334`, by number `hints.py:617-622`, from the pointer `keyactions.py:1402-1408`)
  all read `tier_for_label`; the pointer refuses only a tier-3 label and offers "click <words>".
- **Hands-free.** A click always needs her name (`handsfree._CLICKS`); "close this tab" already needs it by name
  (`handsfree._CHANGES_DATA_ACTIONS`, `handsfree.py:96`).
- **Evidence.** A probe of `runtime.plan` and `registry.tier_for` (this batch's test log): "click close" 1, "click quit"
  1, "click exit" 1, "click save" 1, "click close window" 1, "close this tab" 1; "close this window" 2, "press alt f4"
  2, "press control q" 2, "press control s" 2, "save the file" 2, "press control w" 2, "undo" 2, "press control z" 2;
  and the marked tests of `tests/test_equivalent_tiers.py` with `--runxfail`.

**Listed in the finding, and not the same operation (no change):**
- **"scratch that" in Mousepad** (`Writer.scratch`, `writing.py:176-190`) presses Ctrl+Z only while Voice OS has typed
  something in this dictation, once for each phrase it typed (it pops its own record of the phrase). It undoes
  Voice OS's own typing, not the editor's history in general. Residual risk, for Ahmad: if the person typed in the
  same Mousepad window by hand after Voice OS's last phrase, Ctrl+Z undoes theirs; the writer does not read the text
  back before pressing it (the field does, below). Not changed here.
- **The field's "undo" of its own last phrase** (`dictation.py:711`) reads the phrase back before the cursor and
  removes it with Backspace: no Ctrl+Z, and only Voice OS's own text. Not the app's undo.
- **The field's "undo" right after a phrase replaced a selection** (`dictation.py:707-709`), or after its own "select
  everything" or "clear this field" (`dictation.py:753-768`, `800-816`, which set `replaced_selection`), presses Ctrl+Z
  to bring back the text Voice OS's own action replaced or removed: the undo of Voice OS's own edit. Not changed.
- **The writer's undo of a revision** (`writing.py:257-299`, `ptt.py:499`; its record tier 2, approval
  `not_required`, `ptt.py:1908`) puts back exactly the draft the person approved replacing, only while the editor still
  holds exactly the approved revision ("The draft changed. Ask for a new preview; nothing was replaced."), read back
  after. It is the approved revision's own inverse, so nothing of the person's can be lost. The record's "tier 2,
  approval not required" is a record inconsistency, for Ahmad (§6, D4).
- **Cancelling a schedule** (`actorschedules.py:387-399`, `sched.CANCEL` tier 1, `sched.py:596`) removes runs that
  have not happened; creating one asks (tier 2). The two are not the same operation: one adds future actions, the
  other only takes them away. For Ahmad with I-8 (removals that ask nothing).

## 2. Proposed behaviour

1. **Clicks that close, quit, exit or save are tier 2**, the tier of the keys that do the same (`_CHANGES`).
   `clicks.tier_for_label` gives 2 to a label with the whole word "close", "quit", "exit" or "save" (no inflection: a
   "Closed" filter or a "Saved" list stays tier 1), unless its words make it 3. Because all three ways to click read
   it, "click close", "click number 4" on a Close button and the pointer agree:
   - by words: "Say approve to click the close control.";
   - by number: "Say approve to click number 2, save.";
   - from the pointer ("click here", tier 1): refused, as a tier-3 label is today, with "The pointer is on quit. Say
     click quit; I will ask for approve." A double click is already tier 2 and is unchanged.
2. **"close this tab" is tier 2**, the tier of Ctrl+W, the keys it presses, and of `close_window`, which it is on the
   last tab. It asks "Say approve to Close this tab." (its goal line "Close this tab." read inside the runtime's
   question, as every tier-2 step's is; no new sentence). The other page actions keep tier 1 ("reopen the tab"
   included: it opens, closes nothing).
3. **The field's "undo" never presses Ctrl+Z unasked on the app's own history.** It still presses it to undo what
   Voice OS itself did there last: its phrase that replaced a selection, its "select everything" or its "clear this
   field" ("Cleared the field. Say undo to bring it back.", `dictation.py:800-816`). With nothing of its own left
   (no phrase it typed, no selection or clear of its own), it says "There is nothing of mine to undo here. Say stop
   dictation, then undo; I will ask first." and presses nothing; "undo" after "stop dictation" is `key_action` undo,
   tier 2, which asks.

Fail closed: each change only raises a tier or removes an unasked key press.

**Unchanged:** every other label and its tier (consequential words still 3, "cancel", "ok" outside a dialog,
"minimize" 1); the dialog rule for confirming labels; the keyboard tiers; every existing approval sentence (the new
questions are the existing sentence forms of a tier-2 step); wake-word rules (clicks and "close this tab" already need
the name hands-free).

## 3. Affected paths

- "click <label>" (`click_control`), "click <number>" with numbers shown (`click_hint`), "click here" from the pointer
  (`click_pointer`), a click in a model's plan or autopilot (`stepcheck`: its tier from the registry), a choice from a
  list whose item is clicked (`choose.py:774`, already at least 2).
- "close this tab", "close the tab", "close tab", and the misheard "close this tap" (`controls.py:135-140`).
- Field dictation's "undo".

## 4. Regression tests

`tests/test_equivalent_tiers.py`, in the safety category. The `GAP` tests are strict expected failures; the fix removes
the markers.

| Test | Before the fix (`--runxfail`) |
|---|---|
| the five clicks have the tier of their keyboard operation, 2 | 1 each |
| "close this tab" has the tier of Ctrl+W, 2 | 1 |
| by words, "click close" asks before anything is clicked | clicked at once |
| by number, a Save label asks first | clicked at once |
| from the pointer, a Quit label is refused and "click quit" offered | clicked |
| "close this tab" asks before Ctrl+W is pressed | pressed at once |
| the field's "undo" with nothing of its own presses no Ctrl+Z | pressed Ctrl+Z |
| other labels keep their tiers (unmarked) | unchanged |
| hands-free, "close this tab" still needs her name (unmarked) | unchanged |
| the field's undo of its own phrase is unchanged (unmarked) | unchanged |
| the field's undo after its own "select everything" still uses the app's undo (unmarked) | unchanged |

**Existing tests the fix changes** (by search; the whole suite gives the final list): tests that used "click save" or
"close this tab" as a tier-1 example gain the question and an "approve" (`tests/test_clicks.py`,
`tests/test_controls.py` and others), and `tests/test_click_tiers.py`'s list of labels that stay ordinary loses "save"
(it is tier 2 now; it never was 3).

## 5. Live checks (MANUAL-PENDING, need Ahmad)

1. Mousepad with a changed file: "click save". Expected: "Say approve to click the save control."; "approve" saves.
2. Firefox with two tabs: "close this tab". Expected: "Say approve to Close this tab."; "approve" closes it.
3. Firefox, a page with a "Close" button under the pointer: "click here". Expected: refused, "Say click close; I will
   ask for approve."
4. A text box in Firefox with text of your own: "start dictation", then "undo". Expected: nothing is undone, and the
   reply says to stop dictation first.

## 6. Decisions

- **D1, which words — decided overnight, for Ahmad to confirm.** The whole words close, quit, exit and save, as the
  keyboard rule's "close, quit, save" (`_CHANGES`); "exit" because a menu's Exit quits. Cost: a page's "Close" on a
  banner and "Exit full screen" now ask once. Alternatives: (b) only in an app's own window, not on web pages (a
  page's Save can change data on a server, so that would keep a tier-1 path for a tier-2 operation); (c) phrases only
  ("close window", "quit firefox"), which misses the plain buttons the finding names.
- **D2, "close this tab" at tier 2 — decided overnight, for Ahmad to confirm.** It presses Ctrl+W, which is tier 2
  when said as keys. Alternative: keep tier 1 and lower Ctrl+W (refused: never lower a tier), or tier 2 only on the
  last tab (the tab count is not read before the question today).
- **D3, the field's undo — decided overnight, for Ahmad to confirm.** Refused, pointing to the asked path, rather than
  asked in the middle of dictation.
- **D4, the writer's undo of a revision — for Ahmad.** Not changed: it is the approved revision's own inverse (§1).
  Its record says tier 2 with approval `not_required`; the options are (a) record it as covered by the revision's
  approval (an audit change), or (b) ask "approve" before it (a new question, and a new owner action for C1.3's owner
  table, which EFFECTS builds). Recommended: (b), as "undo the change" and "put everything back" ask.
- **D5, cancelling a schedule — for Ahmad, with I-8.** Not the same operation as creating one (§1); not changed.
- **D6, "scratch that" — for Ahmad.** Not changed; a read-back before Ctrl+Z, as the field does, would close the
  residual risk of §1.

## 7. Compatibility effects

1. "click save", "click close", "click quit", "click exit" (and the same labels by number) ask "approve" first.
2. "click here" on such a label is refused, with the words to say.
3. "close this tab" asks "approve" first; hands-free it already needed her name.
4. In field dictation, "undo" with nothing of Voice OS's to undo tells you to stop dictation first.
5. A sentence of commands with one of these clicks waits at it for "approve" (the orchestrator's usual question).

## 8. Implementation (2026-11-17)

As proposed in §2, with D1–D3 as decided overnight, and one correction found while the markers came off.
- `clicks.CLOSES` and `clicks.tier_for_label`: 2 for a label with the whole word close, quit, exit or save, unless its
  words make it 3. The click by words (`registry.tier_for`), by number (`hints._click_tier`), a located control
  (`perception`) and an item clicked in a list (`choose`) all read it.
- `keyactions` (the pointer): after the tier-3 refusal, a tier-2 label under "click here" (left button, by its word)
  is refused with "The pointer is on <words>. Say click <words>; I will ask for approve." (or, with no words read,
  "The pointer is on a control that closes, quits or saves. Say click and its words; I will ask for approve.").
- `registry`: `page_control` gains `tier_of`, 2 for `close_tab`, else 1 (after the `ROUTED` loop, so the capability
  definition itself is untouched). Its question is the runtime's "Say approve to Close this tab." (the goal line).
- `dictation.FieldDictation.undo`: with no phrase of its own left, the app's undo is pressed only when Voice OS's own
  select-all or clear was the last thing it did there (`replaced_selection`); otherwise the refusal of §2. The first
  version refused after "clear this field" too, which broke that command's own "Say undo to bring it back"
  (`tests/test_dictation.py`, `FormTests`); corrected, and pinned by a new unmarked test.
- `docs/CAPABILITIES.md` regenerated (`scripts/capability_catalog.py`): its examples "click save (2)", "close the tab
  (2)", "close this tab (2)".
- **Existing tests changed** (each pinned the old tier; none lowered): `tests/test_clicks.py` (a helper says
  "approve" when a click asks; "click save" records tier 2; two sentences click "file" instead of "save", as they test
  an unconfirmed click, not a question; "save" moved from the ordinary labels to tier 2), `tests/test_hints.py` (the
  same helper; number 2 of its toolbar is Save, tier 2), `tests/test_click_tiers.py` ("saved" replaces "save" among the
  ordinary labels), `tests/test_controls.py` (three "close this tab" tests approve first),
  `tests/test_fuzzy.py` ("yes" to "close this tab" asks, then "approve"), `tests/test_perception.py` and
  `tests/test_voice_conditions.py` (an ordinary label "print" where "save" stood for one), and
  `tests/test_bridge_protocol.py` (the forged control is "print", so the test still shows the page's words replace it).

**Verification** (this batch's test log): the marked tests pass and the pins still pass; the hands-free probe (406 of
759 phrases nameless, unchanged); the suites of clicks, hints, tabs, dictation, fuzzy suggestions and the C0.x
ratchets; the whole suite; ruff, `mypy --strict` and the gate.

**Live checks:** the four of §5 stay MANUAL-PENDING.

## Addendum (2026-11-18, integration review of fb898c3)

Found by the independent review, present at `4cb28e9` too; not changed, for Ahmad: during dictation, "clear this
field" said without her name presses Ctrl+A then BackSpace (`dictation.py`, the clear branch) and deletes text the
person typed before dictation started, at tier 1, while BackSpace said as a key is tier 2. C1.3's own rule would make
it tier 2; `tests/test_c1_owners.py` classes the path (`field-dictation-edit`) at tier 1, which is why no named
exception lists it. Recommendation: raise it to tier 2 ("Say approve to
clear this field."), as I-3 did for close and save.
