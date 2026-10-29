# Voice OS

Voice in. Action out. The person does not use the keyboard or the mouse. The system listens, then it types or it carries out the action.

## Input

The microphone is the only input once the system is running.

- Listening starts from one command. After that, speech drives it.
- A wake phrase marks a command: "computer", "hey os", or "okay os".
- While writing, further speech is taken as text. No wake phrase is required until writing stops.

## Output

Speech becomes one of two things.

1. Writing. Text goes into the place that currently has the cursor.
2. An action. The system performs the action itself.

The system answers with a short spoken line so the person does not have to look at the terminal.

## Writing

- "write ...", "type ...", or "dictate ..." starts writing and types the rest of the phrase.
- "start writing" starts writing and waits for the next phrase.
- Spoken punctuation is applied: "period", "comma", "question mark", "new line", "new paragraph".
- "new line" by itself presses Enter.
- "scratch that" undoes the last typed phrase.
- "stop writing" leaves writing mode.

## Resume across fields and sheets

A writing session remembers every field and sheet it touched.

- "next field" and "previous field" move between text fields. In a sheet, that is the next or previous cell.
- "next sheet" and "previous sheet" move between sheets.
- "field 2" or "sheet budget" jumps to that target.
- Each target keeps the text already written there.
- "resume" returns to the last target and keeps writing. "resume field 2" and "resume sheet budget" return to that one.
- The session is saved on disk, so resume still works after the program is restarted.
- When the focused app exposes accessibility info, the system focuses that field or sheet directly. Otherwise it uses the keyboard path, and for a named sheet it clicks the sheet tab it can read on screen.

## Actions are three clicks, then the system finishes the job

An action is three clicks, then a finish step that clears whatever the app still asks.

The first action is **download a browser extension**. The person is on the desktop, not in the store. Example: "computer download extension ublock origin".

1. **Open.** Open the browser on the extensions page.
2. **Search.** Search the spoken name.
3. **Download.** Open the matching extension and start its download.
4. **Make it all set.** Accept the browser's install prompt and stop only when that extension is installed and enabled.

The spoken name is matched to the real extension. "ublock origin" selects uBlock Origin, not a similarly named add-on. If it is already installed, the system says so and does not remove it.

"make it all set" can also be spoken later to finish an install that is still waiting.

## Out of scope

Voice does not run arbitrary shell commands. The actions are writing, moving across fields and sheets, and installing the named browser extension.

## Done when

- A spoken phrase is typed into the focused field without the person touching a key.
- "next field" continues in the next field, and "resume" returns to the right field or sheet.
- "download extension <name>" opens the browser, searches that name, downloads it, and leaves it installed.
