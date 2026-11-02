# Start here (morning of 2026-11-02)

This is the whole setup in one place: how to start it, and what to say for your desktop, VS Code and its coding
agents, and the web. "Live" means it was run on this laptop's real desktop, with typed phrases rather than speech,
and checked by Voice OS. Microphone acceptance (MIC-06–12) is still yours to do.

## 1. Start it

- Start **Voice OS** from the applications menu or with `./voice-os`. Don't start it from inside VS Code: AppArmor
  there blocks the browser's player controls, so "pause" and "play" can't be checked.
- Click the big button once to start listening. Say **"AIOS"** before your first command. For the next 30 s,
  whole commands need no name. "That's all" ends it.
- "stop" stops anything. "what can I say" lists commands.

## 2. Your desktop

| Say | What happens | Live? |
|---|---|---|
| what is on my desktop | names the 16 folders. Your 9 files and launchers are counted, never opened | ✅ |
| open the lab projects folder on my desktop | Thunar opens *Lab Projects* and is checked by its title | ✅ |
| open the o s folder on my desktop | *OS* (letters count) | tests |
| open my documents / downloads / desktop folder | your home folders | tests |
| open firefox / vs code / terminal / mousepad / files / task manager | the apps on the allowlist | ✅ (VS Code, Firefox, Mousepad) |
| create a folder called aios test in my home directory, then create a text file inside it | new only, never overwrites | ✅ (Test C) |

Launchers on the desktop ("Install Handy", "Start Lab") are never run by voice, because a launcher runs any command
it holds. Other programs are not started either; the allowlist is in `src/voice_os/apps.py`.

## 3. VS Code and coding agents

| Say | What happens | Live? |
|---|---|---|
| open OS in vs code | the approved project opens | tests |
| open the file app dot py at line twelve | that file, at that line | tests |
| **open claude code** | Claude Code opens through its extension's own address. **Dictation starts in its message box**: speak your request | tests (see §6) |
| open codex / open copilot chat | its panel opens. Voice OS asks "Is the cursor in its message box?"; say yes | Codex panel opened live; the answer was no, so nothing was typed |
| *(dictating)* fix the failing test in the parser | typed into the box and read back | tests |
| send it → **approve submit** | Enter once; verified when the box is empty | tests |
| start dictation | dictation into the file you are editing (asks first) | tests |
| run the tests / why did the tests fail / fix the failing tests | tests and fixes, each change after "approve" | ✅ (Test B) |

## 4. The web: GitHub, YouTube, research

| Say | What happens | Live? |
|---|---|---|
| open git hub, find my classroom os repository, open its read me | your repository | ✅ (typed, 2026-11-01) |
| search you tube for robotics simulation tutorials, then play the second video | picked by YouTube's own order | ✅ (pick) |
| open nvidia blog / deep mind / google research / apple machine learning / amazon science / meta ai / microsoft research / open ai / anthropic / hugging face / archive / m i t news / stanford ai / berkeley ai research / carnegie mellon robotics / harvard engineering / nature machine intelligence … | 20 fixed research sites, each checked by its page title | ✅ all 20 |
| search deep mind for robot learning | a DuckDuckGo search limited to deepmind.google | ✅ |
| open the first result → summarize this page | it opened DeepMind's RoboCat page and summarized it from the page's own text | ✅ |
| save the summary to a text file called <name> | a new file in Documents, never overwriting | ✅ (Test E) |
| autopilot search the web for recent robotics simulation research, summarize three relevant findings, and save the summary to a text file | the whole errand from one sentence: 9 checked steps | ✅ (Test E, 38.7 s) |

Pages that ask "are you human" are never answered or summarized. Nothing is submitted, sent or bought without
"approve submit".

## 5. Your decisions waiting

1. **Copilot's branch.** While you were away, another agent created `feat/copilot-handoff-completion` in this
   working copy and pushed one docs commit (`1f68652`). It also left more doc edits uncommitted.
   - The commit claims the A–F backlog is "present in the repository and validated". **That is not true.**
     - Process control (F1) does not exist.
     - Per-task model routing (F2) does not exist.
     - Neither do F3–F5.
   - It was **not** merged into `main`. Review it, correct it or drop it. `main` holds tonight's work.
   - Your working copy is still on Copilot's branch. Switch back with `git switch main` once Copilot has stopped.
2. Delete merged branches (`docs/SYSTEM_DESIGN_HANDOFF.md` §11 H1). The agent's permission mode refused this.
3. Rotate the API keys you pasted in chat.
4. Microphone tests MIC-06–12.

## 6. Two checks to do yourself (2 minutes)

1. Start Voice OS from the menu. Click in VS Code, then say "AIOS, open claude code" and "list the files in this
   folder", but **don't** say "send it".
   - Look at Claude Code's box: your words should be there.
   - Say "stop dictation", then delete them by hand.
   - Not tested live, because the agent doing tonight's work was itself running in that Claude Code panel.
2. Say "AIOS, open copilot chat", then "yes". Check that a test sentence lands in Copilot's box.
