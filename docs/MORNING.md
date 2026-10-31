# Start here (morning of 2026-10-31)

What changed overnight, what to do first, and five minutes of things to say.
Details are in the README; the evidence is in TESTLOG and DECISIONS.

## 1. Start it

Voice OS is **not running**: you closed it at 22:12 and it was left closed,
so no microphone stayed open overnight. Start it from the applications menu
(**Voice OS**) or with `./voice-os`. It also starts at your next login.
Hands-free listening is still on: begin each command with “AIOS”.

`./voice-os check` now also shows the approved projects, the local model, the
Claude key, hands-free and start at login.

## 2. Two minutes of setup (your decisions)

1. **Let it read ClassroomOS** (needed for the final scenario). The overnight
   session was not allowed to widen what Voice OS may read, so add this line
   yourself (a tab between the name and the path):

   ```bash
   printf 'classroomos\t/home/ahmad/Projects/ClassroomOS\n' >> config/approved-roots.txt
   ```

   Its `.env` and other secret-looking files are never listed or read.
2. **Explanations need a model.** The local model's Ollama server is not
   running now (it belongs to the AIOS-main project). Either start it there
   (`runtime/launch_ollama.sh`), or use Claude: put
   `ANTHROPIC_API_KEY=...` in `~/.config/voice-os/.env` and run
   `chmod 600 ~/.config/voice-os/.env`; a window started from the menu reads it.

## 3. Five minutes of things to say

| Say | Expect |
|---|---|
| AIOS, open chat gee pee tee · AIOS, start writing · *a sentence* · AIOS, stop writing | The sentence in the ChatGPT box, not sent. This failed last night (“That did not land in ChatGPT”) because nothing was on the clipboard; fixed. |
| AIOS, what was i doing | Your last three finished actions, with times. |
| *(select text on a page)* AIOS, copy that | “Copied N characters from Firefox.” |
| *(click a text box)* AIOS, start dictation · AIOS, paste it | The copied text appears and is read back. |
| AIOS, click *words on a link or button* | It clicks them and checks that something changed. Twice on the page: it asks “the first or the second”. Send, buy, delete: waits for “approve submit”; “reject” cancels. |
| AIOS, click file · AIOS, click save as | Menus too (hands-free: holding the button moves focus and closes the menu). |
| AIOS, find installation on the page | Works again with the dark theme. |
| AIOS, open classroom os in vs code · AIOS, explain the project architecture | “About classroomos. …” (after step 2). |
| AIOS, open firefox go to my repositories find my classroom os repository open its read me switch to vs code and explain the project architecture | The final scenario: six checked steps. Needs your signed-in Firefox (ClassroomOS is private) and step 2. If ClassroomOS is not open in VS Code, “switch to vs code” opens it; before step 2 it stops there and says the line to add (it used to explain Voice OS instead). |

Then record what happened, with your microphone:

```bash
.venv/bin/python scripts/acceptance_guide.py 37 38 39 40
```

## 4. What changed overnight

- **Fixed:** dictation and typing failed whenever the clipboard was empty;
  Kaldi wrote 2.2 MB of log lines in seven hours; “reject” could not cancel
  an “approve submit” wait; hands-free follow-ups expired while Voice OS was
  still answering, and nearby talk kept them open (“said something or new to”
  became a YouTube search); a hidden window (Handy's “Recording”) could be
  taken for the window you were using; “switch to vs code” picked the largest
  window, not the last used; audit records called every page “mousepad”.
  Found by the live checks at midnight: bordered buttons were not read; open
  menus were invisible; every click waited 15 s in xdotool; the dark find bar
  was unreadable, so “find … on the page” always failed; and an address-bar
  paste right after a page load could come out empty.
- **New:** click by visible words; copy that / paste it; the project in view
  (VS Code title, GitHub title, last used) for explain, find and read;
  open an approved project in VS Code; what was I doing; the Claude key file;
  a richer `./voice-os check`; a prompt-injection test suite; live checks
  `scripts/field_check.py clicks|copy|empty|project|menu`.
- **Checked live at 00:05–00:10** (throwaway windows only): clicks 7/7, menu
  3/3, copy 5/5, empty 3/3, windows 6/6, browse 7/7, GitHub 6/6, form 10/10,
  Firefox dictation 10/10, project 3/3. At 07:32: Mousepad 3/3, focus change
  3/3, VS Code dictation 5/6 (in a separate VS Code; the failed step was the
  check looking for the closed window too early).
- **Fixed in the morning review (07:20–07:45):** the final sentence explained
  Voice OS whenever ClassroomOS was not already open in VS Code; “click the
  first video” and ten similar phrases had stopped picking search results;
  a menu item and a toolbar button with the same words asked “first or
  second” although a click outside a menu only closes it.
- **Second pass (08:10–08:40):** “click save” could have pressed a “Save and
  Send” button without asking; now Voice OS names the whole label and you
  say it, which waits for approve submit. Labels with “and” work (“click save
  and close”). A synthetic-voice test of the new phrases found the speech
  model bending them (“click sam”, “click save us”, “classroom or was”,
  “search to vs code”); common click words are now listed phrases, project
  names also match by sound, and those slips are corrected.
- **Not changed:** no package, model, service, sudo or system setting. The
  speech model stays the small one (the larger one on disk was five times
  slower for little gain on clean speech; real-voice results decide).

## 5. Known limits

- Microphone steps 1–40 are still yours to run; nothing was marked passed
  without your microphone.
- Clicking needs readable words: an icon without text cannot be clicked by
  name, and a click that changes nothing visible is reported as unconfirmed.
  Menus open only in hands-free mode stay open for the next click.
- Mousepad, focus-change and VS Code dictation were checked live at 07:32
  with separate windows; your unsaved “Untitled 1 - Mousepad” was not touched.
- Explanations need a model (step 2). Private GitHub repositories need your
  signed-in Firefox.
