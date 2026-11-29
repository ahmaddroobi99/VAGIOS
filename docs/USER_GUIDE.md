# Voice OS user guide

How to start Voice OS, speak to it, dictate, stop it, approve what it asks, resume unfinished work, and fix the
usual problems. Then what you can say, by area. It is written for Ahmad and for the next coding agent, and it is
the user guide that section 22 of [AIOS_DETAILED_REQUIREMENTS.md](AIOS_DETAILED_REQUIREMENTS.md) asks for. The
older commands are all in [README.md](../README.md); the morning setup is in [MORNING.md](MORNING.md).

## Status

- **Code described:** version 1.0.0 ([CHANGELOG.md](../CHANGELOG.md)). The guide was checked on 2026-11-27 against
  the integration branch `integrate/finish-2026-11-22` at `820742e3`; the sections the batches merged since then
  touch were updated with each merge, up to `0f1412d3`, which is in `main` on GitHub since pull request 71 of
  2026-11-28; the clean-shutdown fixes merged later that evening changed no sentence of this guide. The state of every requirement at that commit, and the release status, are in
  [VOICE_OS_SYSTEM_SPECIFICATION.md](VOICE_OS_SYSTEM_SPECIFICATION.md) and
  [VOICE_OS_RELEASE_REPORT.md](VOICE_OS_RELEASE_REPORT.md).
- **Automated checks** run on fakes, never on the real desktop. This guide keeps no counts, because they go stale:
  each run, with its command, commit and result, is in [TESTLOG.md](TESTLOG.md) and, until the integrator collects
  them there, in `docs/log.d/*.testlog.md`. Passing tests do not prove anything said by voice, shown on the screen or
  done in the real browser.
- **Live:** every check that needs you, the microphone, the speakers, the screen or the real Firefox is listed in
  [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md); each of its rows is still "pending (not
  run)". What is missing or limited, and what was never tried live, is in [KNOWN_LIMITS.md](KNOWN_LIMITS.md).
- **History:** what was tried live before (MIC-01 to MIC-05 confirmed by you at the microphone on 2026-10-31, the
  typed live tests of 2026-11-01) and every earlier branch's state are in [TESTLOG.md](TESTLOG.md) and
  [STATUS.md](STATUS.md).

## Layla

The assistant is called **Layla** (since 2026-11-10). The program, its folder and the `./voice-os` command keep the
name Voice OS.

**Listening.** Hands-free listening is on unless you turned it off: a missing `hands_free` in
`state/settings.json` counts as on (`lifecycle.hands_free_wanted`). If you turned it off, start Layla, then either
left-click the orb once, or hold Space in the details window and say:

```text
Layla, hands free on
```

The choice is saved at once, so from then on she listens whenever she runs. Since 2026-11-14 a simple command needs no
name: one fixed command that needs no approval and changes no data, such as `open Firefox`, `scroll down` or `what
can I say`. Anything
else starts with her name: a command with your own words, several at once, anything that asks for approval, writing,
autopilot and questions, and `Layla, approve submit`.
`Layla, hands free off` turns it off again. Other phrasings work too: `turn on hands free`, `go hands free`,
`listen all the time`; `turn off hands free`, `stop hands free`.

**Her name.** `Layla`, `hey Layla`, `hi Layla`, `hello Layla`, `okay Layla` and `ok Layla` address her: "Layla,
open Firefox", "hey Layla, what can I say". The older names still work: `AIOS`, `hey AIOS`, `computer`,
`hey desktop`. Her bare name counts only before a command, a question, an answer or a stop, so "Layla on the
toggle" (how the model once heard "lay it on the table") and "Layla is my sister" are ignored (her bare name
wakes before a question only when it starts with what, why, how, tell me, explain, define or describe); `later`, `lay`, `louder` and `well` never
count. `stop` and `stop Layla` stop her. `who are you` gets "I'm Layla…".

**Hands-free answers, without the details window.** While she waits for you, `approve` and `reject` need no
name. `approve submit` (tier 3: send, submit, push, delete) always needs it: say `Layla, approve submit` (or
`Layla`, then `approve submit` as your next words), or hold the button. Said without her name it is shown as not
for her, and while something waits for it she says "Say Layla, approve submit. Nothing has been sent." The old
names ("AIOS", "computer") do not count for it. `stop` always works. `Layla, pause listening` pauses her without a click to come back:
the microphone stays on, the lamp is orange and the orb says "Paused · say “Layla, resume”", and she listens only
for `Layla, resume` (or `resume, Layla`) and the stop words. Everything else said while paused is dropped: not
acted on, not shown, not kept, and a plain "resume" (from a video, say) does not unpause her. To close the
microphone completely, say `Layla, hands free off` or click the orb; then a click (or holding Space) is needed to
talk to her again.

**Her voice** is the Piper voice Amy (`en_US-amy-medium`, female). `ryan voice` switches to Ryan, and
`Layla, use your own voice` (or `female voice`, `amy voice`) switches back. Without Piper she speaks with espeak's
female variant (`en-us+f3`).

**The listening indicator** stays as it was: the orb's lamp is red whenever the microphone is open, hands-free or
not, and the orb is always on screen while Layla runs.

**Your menu and login entries.** Entries written before 2026-11-10 are named "Voice OS"; the ones Voice OS writes now
are named **Layla** (`lifecycle.entry_text`). Starting Layla does not rewrite them. To give them the new name, run
this in the checkout they start (with `--autostart` only when start at login is on; leave it out otherwise):

```bash
./voice-os install --autostart
```

It rewrites only `~/.local/share/applications/voice-os.desktop` and `~/.config/autostart/voice-os.desktop`, and only
when Voice OS wrote them (they carry its mark); an entry it did not write is left alone.

## 1. Start

**First time on this computer?** Follow README.md
["From a clean checkout to a running Layla"](../README.md#from-a-clean-checkout-to-a-running-layla): the system
packages, the `.venv`, the speech models, `./voice-os check`, `./voice-os install`, the first start, the first spoken
command and quitting, in order. It has not been tried on a clean machine (MANUAL-PENDING).

This section says what the code does. The orb and the details window have not been checked on the screen
(MANUAL-PENDING, [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md)).

**Start it** from the applications menu (**Layla**; an entry written before 2026-11-10 still says Voice OS, see
[Layla](#layla)), or from a terminal:

```bash
cd /home/ahmad/Desktop/OS && ./voice-os
```

Start it from the menu, not from VS Code's terminal. Inside VS Code an AppArmor rule blocks the browser's player
controls, so playback cannot be checked (see [Troubleshoot](#7-troubleshoot)).

No menu entry yet? `./voice-os install` adds one, and `./voice-os install --autostart` also starts Voice OS when
you log in. `./voice-os autostart on`, `off` or `status` changes only the login entry. `./voice-os uninstall`
removes both. The entries start the checkout that wrote them.

**The orb.** Voice OS shows a small dark pill, the orb, about 380 by 84 pixels. It sits 16 pixels above the bottom
edge of the window in front, centred under it, and moves with that window (it looks every 0.7 seconds). It grows
upward to about 380 by 190 while a reply, a question or an approval is showing. The orb never takes the keyboard:
the window you were using keeps it. While Voice OS works, your clicks pass through the orb, except on its **Stop**
box.

- Left click: listening on or off.
- Right click: show or hide the details window.
- **Stop** (a red box at the top right, only while Voice OS works): the same as the Stop button (see
  [Stop](#4-stop)).
- **Reject** (a grey box in the same place, only while an approval or a question waits): the same as saying
  `reject`. There is no Approve box: approving stays spoken or typed.

When Voice OS is not working, the orb does catch your own clicks on the strip of the window it covers, and it
shows over full-screen windows too.

**The details window** is the old big window, hidden at start. Show it with a right click on the orb, by saying
`show the details`, or by starting Voice OS again. Hide it with `hide the details`, another right click, or its
close button: closing it only hides it, and Voice OS keeps running. It holds the Heard, Plan, Approval, Model,
Last, Screen and Next lines, the Stop and Pause buttons, and Settings.

**Settings**, in the details window:

| Setting | What it does |
|---|---|
| Hands-free: listen for commands | Hands-free listening. It is on unless you turned it off. The orb's left click is the same switch, and so is saying `hands free on` or `off`. Kept as `hands_free` in `state/settings.json`. |
| Start Layla when I log in | Adds or removes `~/.config/autostart/voice-os.desktop`. |
| Open this window when Layla starts | Shows the details window at every start, not only the orb. Kept as `"ui": "window"` (or `"orb"`) in `state/settings.json`. |
| Quit Layla | Turns the microphone off and closes the orb and the details window. |

The first start asks "Start Layla when you log in?" (**Yes** or **Not now**) inside the details window. That window is hidden by
default, so right-click the orb once to answer, or use `./voice-os install`.

**Quitting.** Settings → **Quit Layla**. A Voice OS started in a terminal also quits on Ctrl+C there. Started
from the menu, each start and stop is written with its reason to `state/logs/panel.log`.

### Supported desktop

Voice OS needs an **X11** session: it is developed and run on Ubuntu 26.04
with the Xfce desktop (Xubuntu) under X11. **Wayland is not supported**: Voice OS reads and drives windows with `xdotool` (keys, typing, clicks,
the window in front), `wmctrl` (listing and activating windows) and `xprop` (window properties), which work only with
an X server, so under Wayland it cannot see or act on other programs' windows. To check your session, run
`echo $XDG_SESSION_TYPE` (it should print `x11`); if it prints `wayland`, log out and choose an X11 (Xfce) session at
the login screen. `./voice-os check` lists the tools, the speech models and the microphone Voice OS needs (README
"Prerequisites"), and its `Desktop session:` line reads `XDG_SESSION_TYPE`: it warns on Wayland or when the type is not
set, without changing the exit code (`sysinfo.desktop_session_line`). When it reports a failure, the fix is in
[runbooks/](runbooks/README.md).

## 2. Speak

### Hands-free, the default

A simple command needs no name (2026-11-14): one whole fixed command that needs no approval and is no click,
writing or change to data (forget, discard, cancel, copy, summarize, close a tab), such as `open Firefox`, `scroll down`, `pause the video` or `what can I say`. It does not start the 8-second
window or the conversation below, and while an approval waits it does not count. For anything else, say the name and
the command in one go:

```text
Layla, open Firefox
hey Layla, what is my ip address
AIOS, open Firefox
```

The small speech model hears "AIOS" as a run of short sounds ("a i o s", "ios" and others). Two or more of them in
a row, followed by a command, count as the name. One alone ("and", "I") never counts, because everyday sentences
start that way. "hey AIOS" and "computer" count too.

Other speech without the name is ignored. The details window's Heard line shows it with "(not for me: no command, and
no “Layla”)"; the orb shows only words meant for Voice OS.

Without the name, only these act besides simple commands:

- the stop words (see [Stop](#4-stop));
- `approve`, `reject`, `yes` and `no` while something waits for them (`approve submit` needs the name:
  `Layla, approve submit`);
- your words while dictation is on: they are typed.

**After a reply** the name is not needed for a while:

```mermaid
flowchart LR
  W["Listening for the name<br/>the name and a command act; so does a simple command alone"]
  F["8 seconds after the reply<br/>the next words act once, whatever they are"]
  C["Conversation, until 30 seconds of quiet<br/>commands act without the name<br/>other speech is ignored"]
  W -->|"AIOS and a command"| F
  F -->|"8 seconds pass"| C
  F -->|"a command"| F
  C -->|"a command"| F
  C -->|"30 seconds of quiet, or that is all"| W
  F -->|"that is all"| W
```

- For 8 seconds after a reply, the next words act once without the name, whatever they are: a search topic, or
  the words for a chat page. They do not make the time longer. Talk near the microphone in those 8 seconds can
  act too. An everyday sentence that starts like an open is then taken as one: the probe plans "so I go to Paris
  tomorrow" as a web search for "paris tomorrow".
- After that, until 30 seconds of quiet, commands need no name: one command, a sentence of several, or an
  `autopilot` goal. Each one starts both times again after its reply. Other speech is ignored. In this
  conversation an open of a name Voice OS does not know counts only when you start with the verb: `open lichess`
  acts, while "so I go to Paris", "now go to the office" and "and I open the calculator" are talk.
- `that's all` (or `that is all`, `we are done`) ends the conversation at once.

Voice OS does not listen while it speaks (and for 0.6 seconds after), while you hold Space, or while listening is
paused (then only for "Layla, resume" and the stop words). While a command runs it listens for the stop words alone
(section 4); every other word said then is dropped.

### Hold to talk

With the details window in front and focused, hold Space, speak, and let go. You need no name: a spoken "AIOS" in
front is dropped. This works with hands-free on or off. Escape in that window does what the Stop button does. With
only the orb showing there is no hold to talk; the orb's left click turns hands-free listening on and off.

### What the orb shows

| Circle | First line | Meaning |
|---|---|---|
| Grey | Microphone off · click to listen | Not listening. |
| Red | Say “Layla” or a simple command | Hands-free: the microphone is on. |
| Red, pulsing | Listening… | Recording while you hold Space. |
| Orange, pulsing | Working…, or the words it heard | A command runs. |
| Blue, pulsing | Speaking | The reply is being spoken. |
| Orange | Paused · microphone off | Listening is paused. |
| Purple | Waiting for your approval, or Waiting for your answer | Something waits for `approve`, `approve submit`, or `yes` or `no`. |
| Green | Done | The action ran and was checked. |
| Dark red | That did not work, or Refused | It failed, or it was refused with a reason. |
| Orange | Stopped, or Not confirmed | It was stopped; or it ran and could not be checked. |

In hands-free mode, Done, That did not work, Refused, Stopped and Not confirmed show for about 3 seconds after an
action. When the circle has another colour but the microphone is still on (an approval waits, or an outcome
shows), a small red dot on the circle says the microphone is on. The circle pulses only while Voice OS records,
works or speaks; at rest nothing is redrawn.

The first line is what Voice OS heard, in quotes, for about 12 seconds, or else the line in the table. Below it the
orb shows one of these:

- the reply, which folds away after about 10 seconds (a question stays up to 60 seconds);
- the step of a plan: "Step 2 of 5: open firefox.";
- what waits for your approval;
- where you are, read from the window title: "VS Code · OS · parse.py ●" (● means not saved), "Files · Lab
  Projects".

## 3. Dictate

Dictation types what you say into a field that Voice OS has checked. While it is on, your words are typed even
when they sound like a command: "open firefox" is typed. Only these act instead: the dictation phrases below, the
stop words, `pause` and `resume`, `approve` and `reject`, the task phrases (`resume the task`, `task history`) and
questions about Voice OS itself (`what did you hear`, `what can I say`).

**Start it:**

| Say | Where it writes |
|---|---|
| `start dictation` or `start writing` | The window you were using: a text field on a Firefox page, a text editor (Mousepad, Gedit, Xed, Pluma, Kate and others), or VS Code. With Mousepad in front, Mousepad's own writer is used. |
| `start dictation in firefox`, `start dictation in vs code` | That app's front window. |
| `open claude code` | Opens Claude Code in VS Code through the extension's own address, then dictates into its message box. |
| `open codex`, `open copilot chat` | Open their panels in VS Code, then ask whether the cursor is in the message box. |

A terminal is never a target, and neither is any other program: "I can dictate into Firefox, text editors and VS
Code, not …".

**How a field is checked.** Snap Firefox and VS Code show no text fields to accessibility here, so Voice OS proves
the field with keys. It pastes the marker `[voice-os]`, selects it back with Shift+Left and copies it with
Ctrl+Insert, which never interrupts a program in a terminal. Only when the copy is the marker is the field taken;
then the marker is removed. Every phrase is pasted and read back the same way, and if a read-back is wrong,
dictation stops and says so. Mousepad's writer reads its text back through accessibility. Before each phrase Voice
OS checks that the same window is still in front with the same title. If not, it says so, stops, and types nothing.

**VS Code asks first:** "Is your cursor inside the file editor, or a coding agent's message box, in VS Code? Say
yes or no." Say `yes` only when it is. Anything else, or 30 seconds without an answer, cancels; nothing is typed.

**While dictating:**

| Say | What happens |
|---|---|
| `comma`, `period`, `question mark`, `new line`, `new paragraph` | Punctuation and line breaks. Enter is never pressed. |
| `delete the last sentence`, `replace the last word with there` | Changes only text Voice OS wrote, after checking that it is still just before the cursor. |
| `undo` (or `scratch that`) | Undoes Voice OS's last change in the field. |
| `select everything` | Selects the whole field; the next phrase replaces it. Like `clear this field`, it first checks that the field still holds what it held when dictation began, plus your words; in a field that was empty then, say a phrase first. |
| `paste it` | Pastes the clipboard as a phrase and reads it back. Up to 2,000 characters. |
| `next field` | Moves to the next field on a Firefox page and proves it before typing. |
| `read this field`, `change this field to london`, `clear this field` | A field on a Firefox page: read it, replace it, empty it. |
| `pause dictation`, `resume dictation` | Pause, and go on. |
| `send it` | Only in ChatGPT, Claude or Grok (known by the page's address from the browser add-on, never by its title), or a coding agent's box. First says the words and where they go, then waits for `approve submit`. If the words change meanwhile (`undo last action`, say), the approval no longer counts. Right before Enter your words must read back before the cursor; if a dialog or another field took the keyboard, nothing is pressed and dictation stops. |
| `submit the form` | A field on a Firefox page. Waits for `approve submit`, checks the field again, then presses Enter once. |
| `stop dictation` | Ends dictation. |

**Writing in Mousepad.** With Mousepad in front, `start writing`, then speak. `write hello period` inserts
"Hello.". `read that` reads the text back, `scratch that` removes the last phrase, `pause writing` pauses, and
`stop writing` ends it.

**Compose.** `write a short explanation of kalman filtering`: a model writes 60 to 120 words of plain prose, and
Voice OS types it into Mousepad like dictation and reads it back. It needs a model (see
[Models and provider keys](#models-and-provider-keys)).

**Never typed:**

- nothing into a terminal, or into a program other than Firefox, text editors and VS Code;
- nothing into a field that failed the check, or after the window or its title changed;
- no Enter while dictating: "I never press Enter while dictating. Say new line, or send it.";
- `press` never presses a letter, digit or punctuation key, or the paste keys (Ctrl+V, Ctrl+Shift+V,
  Shift+Insert): "Say start dictation to write";
- no middle click, which would paste the selection into whatever is under the pointer;
- outside dictation the clipboard is never pasted: `paste it` answers "I paste only while dictation is on, so I can
  check it."

## 4. Stop

Say one of these. In hands-free mode they need no name.

```text
stop
cancel
cancel everything
stop listening
stop writing
stop dictation
```

Each of them, the **Stop** button in the details window, Escape in that window, and the orb's **Stop** box do the
same:

- dictation ends;
- whatever waits for an approval or an answer is dropped, and can no longer be granted;
- a task that waits on a step ends as cancelled;
- the running step is cancelled, and the helper programs it started (a command, a test run) are ended; an app it opened (Firefox, a terminal, an editor, a folder window) stays open;
- an autopilot plan ends and `state/autopilot.json` is removed, so there is nothing to continue;
- a held Alt or Ctrl key is released;
- a site's follow-up mode, a brainstorm and a pause end.

Reminders and timers are kept. The reply is "Stopped." ("Cancelled." for `cancel everything`).

**Stop from anywhere.** `./voice-os stop` in a terminal does the same as the Stop button, with no window in front: it
leaves a private request file (`state/stop.request`), the running Voice OS takes it within 0.7 seconds and presses
its own Stop, and answers when that Stop is done: the command prints "Stopped." (exit code 0) once everything the
Stop found has ended. If the Stop failed, or a command had not ended 5 seconds later, it says so (exit code 1). The
request is a new file of its own: if one is already there, nothing is written and it says so (exit code 1). With no Voice OS running it says "Voice OS is not
running, so nothing was stopped." (exit code 1) and changes nothing. It can only stop: it takes no words and starts,
approves or confirms nothing. Your other programs stay open, as with the button. To stop with one key, bind a
desktop keyboard shortcut to `/home/ahmad/Desktop/OS/voice-os stop` (in Xfce: Settings → Keyboard → Application
Shortcuts). Voice OS does not set that shortcut for you; it is your desktop setting.

**What a Stop did.** Every Stop, however it was given, writes to Voice OS's log (`state/logs/panel.log` when it was
started from the menu, else the terminal that started it) a "stop requested" line with what was running (a
command, dictation, a waiting question, coding-agent jobs: kinds only, never your words), then "stopped" with what
ended at once and "not stopped yet" with what had not. A command finishing its step is named again when it has
ended ("stopped: a command, 0.4 s after the stop request"), or once if it has not ended 5 seconds after the Stop
("not stopped 5 s after the stop request: a command"). With nothing running the line is "stop requested; nothing
was running", and nothing changes.

**The orb's Stop box.** While Voice OS works only that box (at the orb's top right) takes clicks; the rest of the orb
lets them through to the window under it. For each click, hover or wheel turn of Voice OS's own the orb steps aside:
it takes no click at all until that action is over, so Voice OS's click reaches the window under the box and can
never press Stop. If the orb cannot step aside within a second, Voice OS does not make that click, and the step says
it failed. A click of yours on the box in that moment (a fraction of a second) goes to the window under it: click
again, or use another Stop.

Two exceptions:

- While dictating, `stop dictation`, `stop writing`, `stop dictating` and `done writing` end only the dictation
  ("Dictation stopped."). In hands-free mode `stop dictation` and `stop writing` are also heard while a dictated
  sentence is still being typed: the rest of that sentence is not typed, and the dictation ends; coding-agent jobs, a
  plan and a waiting question go on. `stop` and the other stop words still stop everything.
- `stop listening` is a stop word, not a microphone switch: in hands-free mode the microphone stays on. To turn it
  off, say `pause listening` or left-click the orb.

**How fast.** In hands-free mode a stop word is heard while a command runs, as long as Voice OS is not speaking:
the microphone stays on for the stop words alone (the line says "The microphone is on."), and every other word said
meanwhile is dropped, not acted on, kept or written down. While Voice OS speaks, and for a moment after, nothing is
recorded, so her own voice cannot stop her; holding Space does not start a recording while a command runs, and in
push-to-talk mode nothing records without the key. So while she speaks, or in push-to-talk mode, use the **Stop**
button in the details window, Escape there, the orb's **Stop** box, or `./voice-os stop` (your keyboard shortcut).
It cancels at once and also cuts a spoken reply short. Measured so far, without
the microphone: the worker's process group was gone 3.4 ms after a stop (docs/TESTLOG.md, 2026-10-28, S3 cancel),
and with a fake desktop a stop returned in 201 ms and no later step ran (docs/TESTLOG.md, 2026-10-31, synthetic
cancellation timing). The Stop button during several steps with the real desktop is MIC-06, still MANUAL-PENDING;
a spoken stop while a command runs is not timed yet (HW-4.13, MANUAL-PENDING).
A command or test run that ignores the polite stop signal (a build or server that traps SIGTERM) is ended with
SIGKILL 0.3 s later; measured without the microphone, its last write came 280-300 ms after Stop (docs/TESTLOG.md,
2026-11-11, sec-s2-step-timeouts-and-stop). If a step runs past its time limit you hear "That timed out.". If its
work still finishes afterwards, the window shows and says "A step that timed out finished after all: ..."; if it
may have done its work but could not say so, "A step that timed out may have finished after all: ... Check it
before you ask for it again." (for a private step it names the step, not your words). The log records either as
unverified. Meanwhile the same command is not started again: a step that changes something (one you approve)
until that work has ended, so check it first; a read for at most ten times its time limit, and the reply says how
many seconds to wait. The late line is said when the work ends, even while another reply is being said, the way a
due reminder is.

**Pause listening.** `pause listening`, or the **Pause** button, turns the microphone off. The orb turns orange:
"Paused · microphone off". A plan that is running holds before its next step ("Paused the plan after 2 of 5 steps.
Resume listening, then say continue the plan, or stop."). `pause` alone pauses a video that is playing; with
nothing playing it pauses listening too.

To listen again, open the details window (right-click the orb) and press **Resume**, the Pause button's new name,
or hold Space there and say `resume listening`. A spoken word cannot reach a paused microphone, and the orb's left
click switches hands-free listening, not the pause. A held plan then goes on with `continue the plan`.

## 5. Approve

Some commands wait for you. The reply says what to say: "Say approve to …" or "Say approve submit to …".

| Say | What it does |
|---|---|
| `approve` | Runs a tier 2 step: something on this computer that matters changes. |
| `approve submit` | Runs a tier 3 step: something leaves this computer, is final, or is installed or downloaded. |
| `reject` | Nothing runs: "Rejected." |

The words must match the tier. `approve` for a tier 3 step answers "Say approve submit." and nothing runs.
`approve submit` for a tier 2 step answers "Say approve or reject.". `yes` never approves anything; it only answers
questions, such as "Did you mean …?" and the VS Code cursor question. Nothing grants tier 4: it never runs. In
hands-free mode these words need no name while something waits.

**What waits for which.** Tiers as the planning probe computed them on `663e4fa`:

| Waits for `approve` (tier 2) | Waits for `approve submit` (tier 3) |
|---|---|
| `close this window`, `close firefox` | `click send`, `click download`, `click save file`, `click install`, `click add to firefox` |
| `run the tests`, `apply the change` | `click twelve` (a number from `show numbers`) when the label sends, deletes, pays, installs or the like, or is an OK or Yes in a window that says such words |
| `quit mousepad`, `restart firefox`, `force quit mousepad` | `press enter`, `press space` (pressed once) |
| `save the file`, `undo`, `format the document`, `delete the line` | `send it` while dictating in a chat page or a coding agent's box |
| `press the delete key`, `press alt f four` | `submit the form` while dictating in a field on a Firefox page |
| `double click`, `lock the screen` | `click anyway` (nothing names what it presses) |
| `move my newest download to my documents folder` (a file still downloading, such as Firefox's empty file beside its `.part`, is never the newest) | `undo the change` when the change made a new file (tests from `propose tests`): the ask names the file it deletes |
| `organize my robotics notes`, `move these documents into a folder called reports`, `rename these files consistently`, `put everything back` (the approval names the plan; see "Organizing and renaming files") | |
| Voice OS's own questions: resume a task, continue a plan after a crash, run a model's plan, forget task history, fix the failing tests | |

**Why.** The tier comes from the code (the registry and the command's arguments), never from a model or a page.
Tier 2 is a change on this computer that you may not get back as it was: closing, quitting, saving, editing,
running the project's code. Tier 3 is an effect beyond this computer, or one that cannot be taken back: sending,
submitting, buying, deleting, installing, downloading. A click is judged by its label. Words such as send, submit,
buy, pay, order, delete, remove, publish, post, install, confirm, share, upload, reply and download, and the
labels "save file" and "add to firefox", make it tier 3; `click save` stays tier 1. A click never presses more than
you said: when your words are part of a longer label holding such a word, Voice OS says the whole label and clicks
nothing. A control found by the name a page or program gave it is also judged by what it is: when the words shown
on it, where its link leads, or the dialog or form it is in (from the Bridge add-on) name such an effect, the click
waits for `approve submit` and the request says so ("click the learn more control, which the page also labels
order"); when only the screen shows them ("That control shows place order"), say those words instead.

**One at a time, used once, and they expire.** One request waits at a time. A new one replaces it, and the old one
can then never be granted. A grant is spent at once, on exactly what was asked: the same command, the same
arguments, the same tier. If the step changed in the meantime it does not run: "That approval is no longer valid,
so I did not run it." Requests expire:

| What waits | It expires after |
|---|---|
| A step's approve or approve submit; a form fill or submit; a draft revision | 15 seconds: "That approval expired." |
| Voice OS's own questions: resume a task, continue a plan after a crash, run a model's plan, forget task history, fix the failing tests | 30 seconds |
| "Did you mean …? Say yes or no." | 20 seconds |
| The VS Code cursor question | 30 seconds |

After that, say the command again. Stop drops whatever waits.

While something waits you can ask `what are you about to do`, `why do you need approval` or `show the plan`. The
trail of requests and grants is in `state/approvals.jsonl`: ids, tiers and digests, never what was typed.

Two safer ways to start: `./voice-os --read-only` runs only tier 0 (reading) and refuses everything else, and
`./voice-os run --dry-run "open lichess"` says what one phrase would do and touches nothing.

## 6. Resume

Two kinds of unfinished work survive a restart:

- **A task:** a sentence of several commands ("open firefox and go to git hub"), or a model's plan that you
  approved. Its steps and their states are kept in `state/tasks.sqlite3`.
- **An autopilot plan:** an `autopilot <goal>`. It is kept in `state/autopilot.json` only while it can go on
  (running, waiting for approve, paused, or cut off). The file is mode 600 and is replaced whole at each save, so
  a crash never leaves half a file.

After a crash or a restart, the next start marks unfinished tasks as interrupted, and the resting line says "A
task was interrupted: say “AIOS, resume the task”."

### Resume the task

```text
resume the task
continue the task
task history
cancel the task
forget my task history
```

`resume the task` says what is done and what comes next, then waits 30 seconds for `approve` or `reject`:

```text
Task: <goal>. <n> of <m> steps are done. Next is step <k>, <step>. Say approve to continue from step <k>, or reject.
```

A step that was running when Voice OS stopped is never run again blind. You hear "Step <k>, <step>, was running
when it stopped and may have happened; check it first." Look at the screen, then say `approve` to run it, or
`reject`. When the screen changed since then, it says that too: "The screen changed since then: it was …, now …".

`task history` gives the last three tasks and how far each got. `cancel the task` drops the unfinished task.
`forget my task history` deletes stored data, so it waits for `approve submit`, and deletes only the tasks it
counted when it asked; the audit log is kept.

`export my task history` writes the stored tasks to a new file, `task-history-<UTC time>.json`, in your Documents
folder (your home folder when there is none), readable only by you, and says where it is and how many tasks it
holds. It changes no existing file. The file holds each task's goal, status and times and each step's words, state
and outcome; a private step's words and its task's goal are withheld, and no step's arguments or evidence are in it.

### Long tasks, their budget and how far along they are (Phase 11)

```text
long task within thirty minutes and twenty steps make a folder called alpha in my documents folder then create a text file called notes in my documents folder then close this window
how far along are you
```

`long task` and then the steps, one after another, makes a task with a budget of its own: at most the steps and the
time you say (minutes or hours, up to 30 steps and 8 hours). Without them it is twice the number of steps you said
and 30 minutes. Only the time the steps run counts (a step's approved run included), so time while Voice OS is
closed, or while a step waits for your approve, does not. A step counts against the step budget as soon as it starts,
so a step a crash cut off counts too. The reply starts with
the budget: "Long task, with a budget of 20 steps and 30 minutes." Each step runs with its own check, and every
step of tier 2 or 3 still asks `approve` or `approve submit` when its turn comes. A budget never approves anything:
when it runs out, the task stops before the next step ("I stopped before step 4 of 6 because its budget of 3 steps is
used up. I did not run: …") and nothing more of it runs.

`how far along are you` (with or without the name in front) says how many steps are done, when the last one was
confirmed, what the task is doing or waiting for, and what the budget has used, for example:

```text
Task: <goal>. 1 of 3 steps are done. The last one was confirmed 2 minutes ago. Step 2, close this window, is waiting
for your approval. Budget used: 2 of 6 steps and less than a minute of 30 minutes.
```

After a restart, `resume the task` goes on with a long task without running a confirmed step again. A step that was
running when Voice OS stopped is never repeated blind: when Voice OS can look at what it makes (a new folder or
file), it looks. Found, you hear "…, and it had happened: the file notes.txt is in Documents now. I will not run it
again."; not found, "…, and it did not happen: … So I run it again." A step that only reads runs again. Any other
step is reported, not repeated: "… may have happened. I cannot check it, so I will not run it again; check it
yourself.", and `approve` goes on from the step after it. Each verified step leaves a checkpoint in
`state/tasks.sqlite3` (what the step was and when it was confirmed, never what was said or read);
`forget my task history` deletes them with the tasks.

### Watch over a task: the plan, pause, retry, why it failed (Phase 8)

```text
Layla, show me the plan
Layla, pause the task
Layla, resume this task
Layla, retry the failed step
Layla, why did it fail
Layla, what is done and what is left
```

These work for the task of several steps in hand, or else the newest one on record. None of them ever approves
anything: `approve` and `approve submit` still go only to the step that asked.

- `show me the plan` says every step by its number with its state: done, failed, may have happened, not run again,
  running now, waiting for your approval, or to do (and, for a step that asks, "it asks approve when it runs").
  `show the plan` says the same while such a task runs, waits, or is paused.
- `pause the task` holds this task, not the microphone: the step that runs now finishes and is checked, and the next
  one does not start. If a step was waiting for your approval, that request is withdrawn, so `approve` runs nothing
  of it until you resume. `resume the task` or `resume this task` says what is done and waits for `approve`; a step
  that needs `approve` or `approve submit` asks again when its turn comes.
- `retry the failed step` first checks whether the step happened. When Voice OS can look at what it makes (a folder
  or a file) it looks: there already, it is not run again and the task goes on after it; not there, it runs again.
  A step whose own check said it did not take effect runs again. A step that may have happened unseen is never
  repeated, unless it only reads: "… may have happened, and I cannot check it, so I will not run it again; check it
  yourself." Each way waits for one `approve`.
- `why did it fail` names the task and the kind of failure (the network was down, the page failed to load, the browser was not
  running, it ran past its time limit, it was refused before it acted, its check found the effect missing) and
  quotes the evidence the step recorded.
- `what is done and what is left` lists the steps done and the steps left, by number.

When a step fails because the network was down, the page did not load, or Firefox was not running and the step opens
a page itself, Voice OS waits a moment and tries that one step again: up to three more times for the network (after
2, 4 and 8 seconds), once for a page or the browser, and at most three times in one task. You hear "Step 2 failed: the
network was down. I try it once more in 2 seconds." Only a step that is safe to repeat (it changes nothing that
needs approval, and repeating it does no harm) is tried again; `stop` ends the wait. A plan (`autopilot …`) keeps
its own retry.

While you dictate, these words are written like any others; stop dictating first. Not yet: while a step is running,
the window does not listen, so say these words between steps or when a step waits
for you. The window's Pause button still pauses listening as before.

### Continue the plan

```text
continue the plan
resume the plan
```

This runs the rest of a plan that Pause held between steps, or that a restart or a crash cut off. After a restart
each step of the plan is looked up in the task store:

| The step was | What happens |
|---|---|
| Done and checked | It counts as done. |
| Failed | It stays failed. The steps that need it are skipped. |
| Never started | It runs. |
| Started, with no outcome | It may have happened. A step that only reads (tier 0) runs again, and Voice OS says so first: "… may have happened before the restart. It is safe to repeat, so I run it again." Any other step is asked about first: "Plan: <goal>. <n> of <m> steps are done. Step <k>, <step>, was running when it stopped and may have happened; check it first. Say approve to continue from step <k>, or reject." |

`reject` keeps the plan: `continue the plan` asks the same question again.

A plan that ended is not continued: completed, failed, stopped, or a dry run. `continue the plan` then says "There
is no paused plan." After a failure the final reply may end with "Say resume the task to try again."; that offers
the failed round through `resume the task`. While a step of the plan waits for approve, `continue the plan` answers
"Say approve or reject the current action first." While listening is paused it answers "Listening is still paused.
Resume listening first, then say continue the plan." A new plan with steps replaces a kept one.

### The final reply of a plan

When a plan does not finish, the reply says what was not done, then only the groups that happened, in this order:

```text
Not done: part 2, <part> (<reason>).
Done and checked: 1 of 3 steps.
Failed: <steps>.
Not confirmed, so it may have happened: <steps>.
Blocked, not approved: <step>.
Blocked, no command can do part 3.
Skipped, because it needs a step that failed: <steps>.
Not run: <steps>.
Say resume the task to try again.
```

At most three steps are named in a group, then "and N more". A plan that is all done says "Every part of the
request was carried out and checked: N parts, M steps." Rejecting a plan step's approve ends the plan with the same
account: "Rejected. Autopilot ended. Done and checked: …".

What the steps themselves reported always comes first, then that closing line. The model that checks the outcome
may add a remark of its own; it is said last and labelled: "The checking model's own words, not a record of what
ran: …", and only when every part is done. Its reason for a part it judges not done is said as "(the checking model
says: …)". Sentences of the model's that copy Layla's own account ("carried out and checked", "Not done: …") are
left out. Only the closing line is Layla's record. A step that was skipped is never counted done, and when the record
of a run that waited for your approve is missing, Layla says "I have no record of what that run did", counts none of
its steps done, repeats none of them, and says "check it yourself": there is nothing of that run to resume.

Known limits:

- The command line (`./voice-os run`) keeps tasks in memory only. After a crash there, every step of the round
  that was cut off counts as "may have happened".
- The window and the command line share `state/autopilot.json`: a plan started from the command line replaces a
  plan the window kept.

## 7. Troubleshoot

### The microphone and the lamp

- Look at the orb first. Grey: not listening, so left-click it. Red: the microphone is on. A red dot on another
  colour: still on. Orange "Paused · microphone off": press Resume in the details window.
- `./voice-os hear`: press Enter, then say a command within 4 seconds. It shows the recording's length, level,
  peak and clipping with a verdict (silent, very quiet, too loud, usable), and what the command pass and the free
  pass heard, with their times. Nothing is saved. It loads its own copy of the small model.
- `./voice-os check`: the microphone, the speech models, the desktop tools, the voice, accessibility, GTK, the
  approved projects, the model chain, hands-free listening and start at login.
- In the details window: "No microphone is available.", "The speech model is missing." or "The speech model did
  not load." say where to look.

### Nothing happens

- In hands-free mode only a simple command needs no name; anything else starts with "Layla". Words that were
  neither a simple command nor addressed show in the details window's Heard line as not for Voice OS.
- Voice OS does not listen while it speaks or while paused, and while a command runs it hears only the stop words.
  Wait for the reply, then speak.
- "Say approve or reject." means something waits. Answer it, or say `stop`.
- "I did not catch that." means the words named no command. Try `what can I say`, `help with sites` (also video,
  writing, windows, code, files, everyday) or `list every command`. The spoken help and the details window's list
  cover the older commands only; the newer ones are in [What you can say](#8-what-you-can-say), and
  `what can I do here` lists the keys for the window in front.

### It heard something else

- `what did you hear` repeats the words that were heard.
- A short command that was misheard into words that name nothing can still be understood. When the correction is
  sure and harmless, it runs and says so: `scroll town` gives "I heard 'scroll town' as 'scroll down'. Scrolled
  down." What may run this way: scrolling, moving between tabs, the video and the volume, the size of the window
  in use, moving between open menus, and answers read from this computer.
- Anything else is asked first: `clothes this tab` gives "Did you mean close this tab? Say yes or no." The question
  waits 20 seconds. `yes` runs it the normal way, and a tier 2 command still waits for `approve`. `no` gives
  "Nothing ran. Say the command again." Other words drop the question and are heard as usual. After 20 seconds:
  "That question expired. Say the command again."
- An open of a new name that sounds like a known command is asked about too: `open fire fogs` gives "Did you mean
  open firefox? Say yes or no.", and `no` then opens the name as heard (a web search for "fire fogs").
- Nothing is offered during dictation, during a task's steps, in a brainstorm, while an approval or a question
  waits, or on a page where your words become a search. Approvals, answers, stop words, installs, sends, submits,
  tier 3 and 4 commands and anything with a negation ("do not …") are never offered.
- A few ordinary three-word sentences are asked about: "go to work" gives "Did you mean go to rock?". Nothing runs
  without a `yes`.

### Models and provider keys

- `model status` (or `which model are you using`) says which model would answer now, which follow it, the routes,
  and today's cloud use. `./voice-os check` prints the same chain.
- Provider keys come from the environment or from Ahmad's key in `~/.config/voice-os/.env`. That file must be
  readable by you alone (`chmod 600`). Otherwise Voice OS does not use it and says "… can be read by other users,
  so I do not use it. Run: chmod 600 …". `./voice-os check` says whether a key is found, never the key.
- `config/agent.txt` holds the `providers` order and the `route plan|check|summary|code <providers>` lines, which
  give one kind of request its own order (a route may only reorder or narrow the providers line).
  `config/cloud-models.txt` names the model for each provider. The local model is always last; `providers local`
  keeps everything on this computer. A provider that answered "no credit" is skipped for 10 minutes.
- What may leave the computer is set in `config/agent.txt`: `cloud_page_text`, `cloud_command_output`,
  `cloud_screen_text`, `cloud_choice_text` (the options "choose for me" picks from; off) and `cloud_files`.
  Secret-looking lines are withheld first.
- `describe my screen` and the rewrites (`rewrite professionally`, `make it shorter`, …) use the local model only
  while `cloud_screen_text` is `no` (the default). With `yes`, a cloud model gets them only after `approve`: "Say
  approve to send the words on the screen to OpenRouter deepseek/deepseek-v4.1-flash, a cloud model, to describe
  the screen." (a rewrite: "Say approve to send the draft to …, to make it shorter, or reject.").
- With `cloud_files yes`, project files go to a cloud model only after `approve`: `explain this file`, `explain
  the architecture`, `why did the tests fail`, `propose a change …`, `propose a fix …` and `propose tests for …`
  ask "Say approve to send project files to DeepSeek, then OpenAI, … models through OpenRouter, Groq …, cloud
  models each named in the plan, to …" (tier 2, as `ask claude to explain the architecture` is). `show the plan`
  says every model, in order ("… It may send them to, in order: deepseek/deepseek-v4.1-flash at OpenRouter,
  openai/gpt-4o at OpenRouter, …"); only those models may get the files. If they changed before you approve (a key,
  a model out of credit), nothing is sent: "The cloud models changed since I asked, so I sent nothing. Say it
  again." OpenRouter's free router and Developers Digest's default model, which pick the model themselves, never
  get them. A schedule of one of these commands says it will ask each time.
- An autopilot step that prints project content asks first too: a command (`cat`, `head`, `tail`, `grep`, `rg`,
  `git show`, `git diff`, `git blame`, `git log -p`, a project script) or a plain question such as "show the first
  lines of plans dot txt". It asks "Step N, …: it prints project files, and the plan's next requests send that text
  to … Say approve to run it, or reject.", and names every cloud route the text will reach. A project script then
  asks its own approve to run, as before. The approve covers the cloud models the question named and no other: a
  model that becomes reachable only afterwards gets none of that text.
- A step the model wrote after it read a page, the screen, a file, command output or search results, and that you
  did not ask for in your own words, waits for you before it runs a command, searches, opens an address or starts
  a program: "Step N, …: the model wrote it after reading …, and you did not ask for it in your own words. Say
  approve to run it, or reject." This holds with a local model too.
- A name such as "DeepSeek … through OpenRouter" is the model's maker, not necessarily who runs it: OpenRouter can
  serve one model id from several inference hosts, and Voice OS sets no host preference, so
  `deepseek/deepseek-v4.1-flash` may be run by a company other than DeepSeek. Pinning hosts (OpenRouter's
  `provider` preferences) is an open choice for Ahmad; nothing pins them today.
- While a rewrite's question waits, `show the plan` lists every model the draft may go to, in order. When the local model would answer, they run as before, on this
  computer, and never fall through to a cloud provider. A model's plan cannot choose the route; it is read from
  `config/agent.txt` and the keys present when the step starts. With `cloud_files no` no project file is sent, and
  neither is the output of an autopilot command or question that prints a project file: that output needs
  `cloud_files` as well as `cloud_command_output`. The report of a build or a test run (`pytest`, `make`, …) is
  command output only: with `cloud_command_output yes` it can reach a cloud model, and a failing test quotes source
  lines.
- Each cloud request adds one line to `state/logs/model-usage.jsonl`: provider, model, purpose, seconds, tokens
  and the reported cost; never the prompt or the answer.
- With no model ready, the fixed commands still work. Plans say "Complex task planning is unavailable: … Fixed
  commands still work." and compose says "Writing that needs a language model: …".
- `scripts/plan_eval.py` compares plan quality per provider over 20 fixed goals. It asks only the providers you
  name (`.venv/bin/python scripts/plan_eval.py --providers groq gemini`), and the paid ones (openrouter,
  devdigest) also need `--paid`. It has not been run against any provider yet; every request it makes is a real
  one.

### Memory and earlyoom

- Voice OS refuses to start Firefox, VS Code or an installed app when the start would leave less than 15% of
  memory free while swap is under 25% free. It says why. An app that is already open is brought forward instead.
- `./voice-os memory` summarizes `state/logs/memory.log` (one line a minute), says how much memory and swap are
  free now, and lists other Voice OS copies and assistant runtimes with their memory. It never stops them.
- When less than 400 MiB is free, the resting line starts with "Memory is low".
- On 2026-10-30 earlyoom ended the desktop session by killing the session D-Bus daemon. The change to earlyoom's
  avoid list in [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §4 is a system setting and waits for your approval.
- A local model needs about 3.5 GB free (Qwen3 4B); Voice OS uses one only when it fits.

### Playback checks fail when Voice OS was started from VS Code

The reply is: "I cannot read the browser's player from here: a security rule blocks it when Voice OS was started
inside VS Code. Start Voice OS from the applications menu for playback control." A process started inside VS Code
carries VS Code's AppArmor label, and snap Firefox refuses its player (MPRIS) calls (docs/TESTLOG.md, 2026-11-01
14:58, test A). Quit it (Settings → **Quit Layla**) and start it from the menu. Started from VS Code's
terminal, Voice OS also refuses to quit VS Code: "I will not stop Visual Studio Code: Voice OS itself runs inside
Visual Studio Code."

### Two Voice OS windows at once

- One Voice OS runs per checkout: the lock is `state/panel.lock` in that checkout. Starting the same checkout again
  shows the running one's details window and prints "Voice OS is already running."
- Another checkout, such as the live test build in `.claude/worktrees/live-test`, has its own `state/` folder and
  its own lock. Its Voice OS runs beside the one from the menu: two orbs, both trying to use the microphone, and
  each writes its own audit log.
- `./voice-os memory` lists every Voice OS process ("2 Voice OS processes are running; one window is expected.").
  Quit the one you do not want with Settings → **Quit Layla** in its details window.

### Where the logs are

All paths are under the checkout that runs (`/home/ahmad/Desktop/OS` for the main tree).

| File | What it holds |
|---|---|
| `state/audit.jsonl` | One record per action: capability, tier, approval, outcome, verified or not, evidence. No page text and no dictated words; "where am I" and the other reading commands keep only how many characters were said. `show the log` reads the latest record, `what failed` the last unchecked one, `what was i doing` the last three actions. |
| `state/logs/panel.log` | Each start and stop with its reason, and errors, when Voice OS was started without a terminal. Heard words are not written. |
| the terminal | Started with `./voice-os` in a terminal, the "heard: …" and "reply: …" lines go there and nowhere else. |
| `state/logs/memory.log` | One line a minute: Voice OS, its helpers, memory and swap left. |
| `state/logs/model-usage.jsonl` | Each cloud model request, as above. |
| `state/logs/models.jsonl` | Local model timings and token counts. |
| `state/approvals.jsonl` | Approval requests and their ends: ids, tiers, digests. |
| `state/tasks.sqlite3` | Tasks of several steps and the state of each step. |
| `state/autopilot.json` | A plan that can still go on (only then). |
| `state/commands/` | The full output of each computer question. |
| `state/test-runs/` | The full output of each test run. |
| `state/settings.json` | Hands-free, the start window and other settings. |

Files that Voice OS creates under `state/` are mode 600 and the folders it creates are 700. Files and folders that
already existed keep their mode: on 2026-11-02 the reliability review read `state/` as 775 and `state/audit.jsonl`
as 664 on this laptop. Running `chmod 700 /home/ahmad/Desktop/OS/state` once closes that; it is your decision, and
Voice OS does not change modes of files it did not create.

## 8. What you can say

Every phrase here was planned by the read-only probe on `663e4fa`, which gave the command and the tier shown. None
of these was tried live: MANUAL-PENDING. "Waits for" is what you must say before it acts: nothing, `approve` (tier
2), `approve submit` (tier 3), or never (refused, and the reason is said).

### Where you are

Reading only (tier 0). Nothing on the desktop changes.

| Say | What happens | Waits for |
|---|---|---|
| `where am i` (also `what is this`, `describe this window`, `what app is this`, `what page am i on`, `what file am i in`) | Says the app in front, its window or page, and which of its parts are open. In VS Code: the workspace, the file and whether it is saved, the side bar, the panel and the status bar. In Firefox: the page in front, from its title. A terminal gives its title only. | nothing |
| `read the explorer` (also `what files are in the explorer`, `read the side bar`) | Reads VS Code's explorer: the folders, then the files, at most 12 each, then "and N more". Only when the side bar shows the explorer; otherwise "The side bar shows Search, not the explorer, so I did not read it." | nothing |
| `read the status bar` (also `what does the status bar say`) | VS Code's status bar: the branch, the problems, line and column, the language. | nothing |
| `read the tabs` (also `what tabs are open`, `list the tabs`, `what files are open`) | The tabs of VS Code or Firefox, and which one is in front. A terminal: "I do not read terminal windows." | nothing |

The audit log keeps only how many characters were said ("Said N characters; the words are not kept."). Lines that
look like secrets are left out, and screenshots are deleted as soon as they are read. The OCR is tuned on one VS
Code window (light theme, 1920 by 1032) and one Firefox capture.

### Numbers and the orb

| Say | What happens | Waits for |
|---|---|---|
| `show numbers` (also `show the numbers`, `show hints`) | Yellow numbers on what can be clicked in the window in use: up to 60 labels read by OCR. Not in a terminal, not while a menu is open, not on a robot check. Rows that may hold a secret get no number. | nothing |
| `click twelve` (also `click 12`, `click on twelve`, `tap twenty one`, `click the number twenty`) | Clicks that number, 1 to 60. It counts only when something visible changed; the numbers go away after a click. | nothing for an ordinary label; `approve submit` when the label sends, deletes, pays, installs or the like, or is an OK or Yes in a window that says such words |
| `click number two` (also `select number two`) | While numbers show on the window in use: number two. Otherwise the second search result, as before. | as for `click twelve` |
| `hide numbers` (also `hide the numbers`, `clear the numbers`) | Takes the numbers away. | nothing |
| `show the details`, `hide the details` | Opens or hides the details window; the orb stays. | nothing |

The numbers go when another window is in use, when the window moves or is resized, or when the drawn numbers leave
the screen; then "Say show numbers again." After a page change inside the same window, the old numbers can stay
drawn until your next command or `hide numbers`, and a click by number is refused then. Icon-only buttons without
readable text get no number. `click <number>` is not in the small command grammar, so only the recognizer's second,
free pass hears it; if a click goes wrong, ask `what did you hear`. In read-only mode numbers show, but clicks by
number are blocked.

### Keys

Each reply names the keys it pressed. A tab, window or workspace switch counts only when the title, the window in
front or the workspace number changed; other keys are reported as pressed, since Voice OS cannot see their effect.

| Say | What happens | Waits for |
|---|---|---|
| `press control shift p` (also `hit escape`, `press f five`, `press page down`, `press shift tab`) | Presses those keys in the window in use. | nothing |
| `press tab three times` | Repeats a key, up to 20 times, and stops if the window loses the keyboard. | nothing |
| `press the delete key`, `press alt f four` | Keys that erase, close, quit, save, cut, undo or lock, and Alt with a letter. | `approve` |
| `press enter`, `press space` | Pressed once, never repeated, never in a terminal. | `approve submit` |
| `press control alt delete`, `press control v`, `press a key` | Never pressed, and the reply says why: it logs you out; pasting only while dictating; a letter would type into a field nobody checked. | never |
| `what can i do here`, then `what else can i do here` | Up to 12 short phrases for the window in front, then the next ones. | nothing |

Named actions, by app:

| App | Say | Waits for |
|---|---|---|
| VS Code | `focus explorer`, `toggle the sidebar`, `show the output`, `show the problems`, `next editor`, `previous editor`, `close the editor`, `reopen the closed editor`, `split the editor` (splits down), `zoom in`, `zoom in twice`, `reset the zoom`, `full screen` | nothing |
| VS Code | `save the file`, `undo`, `redo`, `comment the line`, `format the document`, `delete the line` | `approve` |
| Firefox | `show the history`, `show the bookmarks`, `focus the address bar` (selects it only), `zoom in`, `zoom out`, `reset the zoom` | nothing |
| File manager | `show hidden files`, `go up a folder`, `go back a folder`, `list view`, `icon view`, `reload the folder`, `toggle the sidebar` | nothing |
| Xfce Terminal | `zoom in`, `scroll the terminal up`, `full screen` | nothing |
| Desktop, while this desktop binds the key | `switch window`, `previous window`, `next workspace`, `previous workspace`, `show desktop`, `take a screenshot` (opens the screenshot dialog; nothing is saved until you choose) | nothing |
| Desktop | `lock the screen` | `approve` |

Where keys never go:

- In a terminal, only Xfce Terminal's own view keys: zoom, tabs, scrolling, copy with Ctrl+Shift+C, full screen.
  Enter, Ctrl+C, Ctrl+D, typing and closing the terminal are refused.
- In VS Code, `press` never sends Ctrl+C, Ctrl+D, Ctrl+Backslash, Ctrl+O, Alt+A, F5 or Ctrl+Shift+B: they would
  reach a program in its terminal panel, or run the project's code. VS Code's terminal panel still gets the Ctrl+Z
  of `undo` and the Ctrl+S of `save the file` when it has the keyboard, which Voice OS cannot see.
- In the file manager, Delete, undo and redo are never pressed; for Delete the refusal comes after `approve`.
- Keys that this desktop binds to log out, xkill, power, settings, a run dialog or the task manager are never
  pressed. When the desktop's shortcut list cannot be read, nothing is pressed.
- No key goes to a robot-check page.

### The pointer

| Say | What happens | Waits for |
|---|---|---|
| `move the mouse to the center` (also `to the top left`; add `of the screen` for the screen) | Moves the pointer to that place of the window in use, a tenth in from its edges. | nothing |
| `move the mouse down three` (also `move the mouse up a bit`) | Moves in 50-pixel steps, up to 20, and stops at the screen's edge. | nothing |
| `click here` (or `click`) | Clicks the word under the pointer. It refuses a word that sends, pays or deletes (say `click` and the words, which waits for `approve submit`), and refuses when nothing readable is there, a count or badge without letters included (say `click anyway`). | nothing |
| `right click` | Opens the menu under the pointer. | nothing |
| `double click` | Refuses when nothing readable or named is under the pointer. | `approve` |
| `click anyway` | Clicks where nothing readable is: it may be an icon-only Send or Delete. | `approve submit` |
| `middle click` | Never: it would paste the selection into whatever is under the pointer. | never |
| `scroll down five times` (also `scroll up three times`, `scroll left`, `scroll right`) | Turns the wheel over the window in use; a terminal scrolls with its own keys. `scroll down` alone is still the older page scroll. | nothing |

There is no click in a terminal, on a robot check, or on a launcher or script in the file manager. A click label
comes from OCR, so a misread word on a button can be clicked at tier 1.

### Sites and apps by name

| Say | What happens | Waits for |
|---|---|---|
| `open reddit` (also `go to stack overflow`, `navigate to hacker news`) | Opens one of 166 popular sites at its fixed https address in Firefox, checked by the page title. The verb is needed: `slack` alone is not a command, `open slack` is. | nothing |
| `search reddit for kalman filter` (also `search google scholar for model predictive control`, `search amazon for usb microphone`) | The site's own search, or a DuckDuckGo search limited to the site, in a new tab. Up to 10 plain words. | nothing |
| `Layla, search the ros docs for launch files` (also `Layla, open ros docs`) | Workflow 02, "search ROS 2 documentation": a DuckDuckGo search limited to docs.ros.org, in a new tab; the open goes to https://docs.ros.org/en/rolling/. Both need her name. Say "docs", not "documentation": "search ros documentation for nodes" is not taken as this search. Planned by tests (`tests/test_acceptance_procedures.py::WorkflowTests`), not tried by voice (MANUAL-PENDING). | nothing |
| `search facebook for cats` | Refused: "I cannot search Facebook by voice. Say open facebook." | never |
| `open calculator` (also `open gimp`, `open document viewer`) | An installed app of that name first; on this laptop calculator is MATE Calculator. With no app of that name, a web search, as for `open lichess`. | nothing |
| `open the calculator` (also `open calculator app`) | Looks for an installed app only, never on the web: "There is no app called … on this computer." | nothing |
| `open lichess` | No app or known site has the name, so Voice OS searches DuckDuckGo in Firefox and clicks the result whose address is the site's own name (`lichess.org`; ads are skipped), then reads the opened page's address and says its host (`Opened ... at lichess.org.`). A host that only contains the name (`lichess.org.example.net`, `lichess.fandom.com`) or a title that names it is never opened on its own: it says the first three titles with their hosts and opens nothing; `open the second result` then opens the one you choose. | nothing |
| `open lichess website` | The web only. | nothing |
| `open anydesk`, `open transmission` | Never started, with the reason: remote access, and peer-to-peer file sharing. The same goes for system and settings tools, the session (log out, shut down), terminals other than `open terminal`, scripts, and programs in your home folder. | never |

Notes:

- `search reddit` alone is not a site search: it searches the approved project in view, and asks for the project
  when none is in view ("Name the project. …"). Say `search reddit for`, then the words.
- An open of a new name never starts a sentence of several: "open lichess and scroll down" stays one phrase. Say
  `open lichess`, then `scroll down`.
- Say `open vs code`, not "open code": the web slice found that "open code" picks your own launcher named Code,
  which is refused as a program in your home folder.
- The 166 sites' title words were not checked live. A brand word in another page's title can make an open focus
  that page instead ("open pytorch" on a Stack Overflow tab titled "…PyTorch…"), and pages that need a sign-in may
  not show the brand, so they report "did not open". The check is MANUAL-PENDING (`scripts/check_sites.py`).
- The app names on this laptop come from a read-only check of its menu in the web slice's report (calculator →
  MATE Calculator, document viewer → Atril, gimp → GIMP); no app was started there.

### Programs

The apps are Mousepad, Firefox, VS Code, Files and Task Manager.

| Say | What happens | Waits for |
|---|---|---|
| `is firefox responding` (also `is mousepad frozen`, `is vs code responding`) | Asks the app's windows the window manager's ping question and reads `/proc`: "Firefox is responding: its window answered in N milliseconds, and …", or "… is not responding: …". | nothing |
| `quit mousepad` (also `exit vs code`, `end the firefox process`) | Asks the app to quit, waits 5 seconds and checks `/proc`. The question says what may be lost; for Files, every file manager window closes and a copy or move in progress stops. | `approve` |
| `restart firefox` (also `relaunch mousepad`) | Quits the app, then opens it again, with the same memory check as any start. | `approve` |
| `force quit mousepad` (also `force mousepad to quit`) | Only within 2 minutes after a quit in this session left it running. Otherwise: "Say quit mousepad first. …". | `approve` |
| `kill firefox` | Not done: "Say quit firefox. If it does not quit, say force quit firefox." | never |
| `kill process 1234`, `quit the terminal` | Refused: no process by number, and no terminal, whose commands would end too. | never |

Never signalled: process 1, kernel threads, other users' processes, desktop-session programs, Voice OS itself, and
the app it runs inside (VS Code, when Voice OS was started from VS Code's terminal). `stop` alone still cancels,
`close firefox` still closes its window (it waits for `approve`), and `stop the music` still pauses the media.

### Computer questions

Each question runs one allowlisted command line that only reads (tier 0), with no shell. Nothing waits.

| Say | Runs |
|---|---|
| `what is my ip address` | `ip -brief address` |
| `which ports are open` | `ss -tuln` |
| `list the processes`, `list the processes by memory` | `ps`, sorted by CPU or by memory |
| `how long has the computer been on` | `uptime -p` |
| `what kernel am i running` | `uname -r` |
| `how many cores do i have`, `what processor do i have` | `nproc`, `lscpu` |
| `list the disks`, `show disk usage` | `lsblk -d -e7`, `df -h` without the in-memory file systems |
| `what graphics card do i have` | `lspci` |
| `what is my screen resolution` | `xrandr --current` |
| `which wifi am i on` | `nmcli device status` |
| `which python am i using`, `what version of git do i have` | `python3 --version`, `git --version` |
| `is gimp installed`, `where is git installed` | `which gimp`, `which git` |

About the approved project in view, or the one named ("`show the branches of classroom os`"):

| Say | Runs |
|---|---|
| `which branch am i on` | `git branch --show-current` |
| `show the last five commits` (1 to 50) | `git log --oneline -5` |
| `what was the last commit` | `git log --oneline -1` |
| `list the files here` | `ls -la` |
| `list the files named test` | `find`, skipping hidden folders |
| `grep for autopilot` (also `which lines mention autopilot`) | `grep -rn`; says the file and line, not the text |
| `count the lines in parse dot py`, `show the first twenty lines of read me dot md` | `wc -l parse.py`, `head -n 20 readme.md` |

Answers are short; lists stop at 10 and count the rest. The full output goes to `state/commands/` (mode 600), and
lines that look like secrets are "withheld". Search words such as token, secret and password are refused, so no
key is read out. Older meanings stay: `what is running` lists the open windows, `show the files` opens the file
manager, `how much disk space do i have` and `what is using my memory` give the older system answers, and
`show the git status` is the older project read. In a project in view, `which python am i using` uses that
project's own `.venv` Python.

The wordings of your directive work as said (since 2026-11-28, tried on fakes only): `check the git status`,
`show the git status of my current repository` and `git status of classroom os` give that read-only git summary;
`summarize the failures` and `summarize the result` say the last test results; `run the existing test suite` runs
the project's tests and waits for `approve`. `open my project in vs code, check the git status, run the tests, and
summarize the failures` is planned as those four steps. `open the voice os repository` still opens the GitHub page.

Ask about an approved project by its name (since 2026-11-28, tried on fakes only): `what changed in voice os`,
`show the git status of voice os`, `is my voice os repository clean`, `what branch is voice os on`, and the same
with `classroom os`. With the project in view, `what changed in the project` and `what changed since the last
commit`. The name is looked up on this computer in `config/approved-roots.txt` by the whole name (capitals, spaces
and hyphens do not matter: `voice os` is `voice-os`); no model is asked and nothing is sent anywhere. Words that
say they mean a project but name no approved one (`what changed in the robotics project`, `the git status of
robotics`) are answered with "… is not an approved project. Approved projects are voice-os, classroomos." Other
words are not taken for a project's name and go where they went before: `what changed in my files` is still what
Voice OS did to your files, and `what changed in python` is a question like any other. A part of a name is no
name: `what changed in the classroom project` or `… in the os project` matches nothing. The name never takes the
next command with it: `what changed in voice os and run the tests` is two steps. When a name fits two approved
projects (two folders of that name, neither listed by it), Layla asks: "… could be spare or extra. Say which
project." Say the one you mean next.

When no approved project is in view, `what changed in the project` asks "Say which project. Approved projects are
voice-os, classroomos."; say the project's name next (`voice os`) and the question runs for it, with its own
approval if it needs one. The name counts for one minute; another command that runs a step, or `stop`, drops the
question (a quick answer such as `what time is it` does not). In hands-free, say `hey Layla, voice os`, or `Layla`
and then the name, unless you asked with her name a moment before.

To give a project another spoken name, add a line `<project>: <name>, <name>` to `config/approved-roots.txt`, for
example `voice-os: my voice project`. Each name is plain words, letters and digits, at most four words, at most
eight per project; a line for a project that is not listed is ignored, and a name you give two projects is asked
about, never guessed. Voice OS ships no such name. Add the same name to `config/spoken-names.txt` too, so the small
speech model can hear it (`what changed in my voice project`).

### Results lists

After a web search or a YouTube search:

| Say | What happens | Waits for |
|---|---|---|
| `read the first five results` (also `list the top three videos`; 2 to 10) | Reads the titles from the page Firefox shows, a screen further down at a time, then scrolls back to the top, so the numbers said are the numbers a pick then uses. | nothing |
| `read the results` (also `list the results`) | At least three, read the same way. | nothing |
| `open the third result` (also `play the second video`) | Opens that result and checks the page title. | nothing |

After `open lichess` found no matching result, `open the second result` works on that search too.

### Choose for me: VS Code and your folders

Voice OS reads the list a window shows through accessibility, numbers it, and picks the item that fits what you
like. Picking only says which one and why; opening, installing or using it is your next sentence. Built on
2026-11-03 (`feat/reasoning-layer`); typed live in VS Code, not yet by voice.

| Say | What happens | Waits for |
|---|---|---|
| `browse extensions` (also `open extensions`, `go to extensions`, `show the extensions`) | VS Code's extensions view opens, with the keyboard in its search box. | nothing |
| `search themes` (also `search for dark themes`, `find a python extension`, `search the extensions for git`) | The words go into the extensions search box after accessibility shows the keyboard is there; they are read back with Ctrl+A, Ctrl+Insert (your clipboard is put back), and the first three results are read. Enter is never pressed. While the extensions list shows, any `search …` searches it. | nothing |
| `what are my options` (also `read the options`, `read the extensions`; `read more options`) | The list in front, numbered: VS Code's quick pick if one is open, else its extensions list, else the list that has the keyboard. | nothing |
| `i like dark themes with blue colors` (also `i prefer …`, `my favorite theme is …`, `pick a dark theme for me`, `something calm`) | Picks one and says why. `choose for me` uses what you said last, or asks. | `approve` when a cloud model would answer, else nothing |
| `open it` (also `open the second one`, `open number two`) | Opens the pick (an extension's page), pressed through accessibility; checked by the editor's title. | nothing |
| `install it` (also `install number two`) | Presses that extension's Install button, then waits until VS Code shows it installed. A question VS Code asks (trust the publisher) is yours to answer. | `approve submit` |
| `use it` (also `set it as my theme`, `use that theme`) | Makes the chosen color theme VS Code's theme, checked in its `settings.json`. To go back: `change the color theme`, then pick the old one. | `approve` |
| `change the color theme` | Opens VS Code's color theme picker; then `read the options` or `i like …`. | nothing |
| `which folder has my robotics work` (also `where do i keep my resume`, `find the folder for my photos`) | The folder that fits, from your desktop and home folders and one level inside them; then `open it`. | `approve` when a cloud model would answer, else nothing |
| `open the folder for my thesis` | The same pick, opened in the file manager at once. | `approve` when a cloud model would answer, else nothing |
| `what is inside projects` (also `list the subfolders of documents`) | The folders inside it, numbered; then `open the second one`. | nothing |
| `what folders are here` (in the file manager) | The folders inside the folder the file manager shows, numbered. | nothing |
| `go into robotics sim` (also `open the src folder here`, `open robotics sim` while that folder shows; `open number two` after the list) | The same file manager window moves into that folder; checked by its title. `go up a folder` and `go back a folder` go back. | nothing |
| `which one is about beginners` (also `i want the one that explains …`), on a DuckDuckGo or YouTube results page | Reads the results, picks one and says why; then `open it`. | `approve` when a cloud model would answer, else nothing |
| `open the one about kalman filters` (also `play the video about …`) | Picks the result, VS Code extension, file or folder that fits and opens it at once. | `approve` when a cloud model would answer, else nothing |

What leaves the computer: with a cloud model, only your own words about what you like are sent, and the list is
matched on this computer. `cloud_choice_text yes` in `config/agent.txt` also sends the names and descriptions of
the options (extension names, folder names) so the model can use what it knows about them; search results go with
`cloud_page_text`. When a cloud model would answer, each of these asks first (since 2026-11-16): "Say approve to send
your words and the search results on the screen to <makers> models through <services>, cloud models each named in
the plan, to pick the option that fits: …". Nothing goes before `approve`, only what the question named goes, and
only to the models named; with hands-free on, these commands need her name. A quick pick's commands (the command
palette) are read but never pressed by voice.

### Whole goals in one sentence (Phase 6)

Say the outcome you want; Voice OS plans the steps, runs each with its own check and tier, asks before anything
that changes a setting, installs or sends, and says whether every part was done.

| Say | The plan | Waits for |
|---|---|---|
| `find a dark blue theme, compare the options, and apply the selected theme` (also `I want VS Code to look more modern; I prefer dark blue themes`) | color themes (all installed ones, not only those drawn), the best for your words, then use it | `approve` |
| `install a new dark theme for vs code` | the marketplace, a pick, install it, use it | `approve submit`, then `approve` |
| `search for kalman filter tutorials and open the most relevant introductory result` | search, then open the result that fits | nothing |
| `find my robotics simulation project and show its python files` | the folder by meaning, then its files | nothing |
| `find my robotics project, search for relevant documentation, and save a summary` | the folder, what it is built with, a search for that documentation, the most official result, a summary, a new file in Documents | nothing |
| `what are you doing` | the plan in progress: its step, what it waits for | nothing |

The details window shows the plan as a checklist with its state and elapsed time. `continue the plan` after a restart
goes on from the last checked step and asks first about any step that may have happened.

### Files by meaning, and what you are working on

| Say | What happens |
|---|---|
| `show me its python files` (also `the markdown files in it`, `the files in robotics sim`) | The files of that kind under the folder in use, nearest first, numbered; `open number two` opens one |
| `find the main python file` | pyproject's script entry, else `__main__.py`, `main.py`, `app.py` … nearest the top |
| `find the latest version of my thesis` | The newest file with those words in its name; documents before code |
| `which project contains my lidar processing code` | The project whose code mentions the words most (file names count most) |
| `what technologies does it use` | What the project is built with, from its marker files |
| `open it`, `open it in vs code`, `explain it` | Text and code open in VS Code, documents in their viewer; scripts are never run, launchers never opened; explain works for files in your approved projects |
| `forget the context` | The folder, file, options and likes kept for the task are cleared |

### Organizing and renaming files (Phase 7)

Nothing changes before you hear the plan and say `approve`. The reply says what would change and where the full list
is, for example: "Say approve to move 6 files into Documents/Robotics, a new folder. 1 skipped: name taken. The full
list is in state/fileops/plan-3f9a2c1b4d5e.txt." A plan not approved within two minutes is made again.

| Say | What happens |
|---|---|
| `organize my robotics notes` (also `documents`, `pictures`, `pdf files`, `files`) | Visible files below your home folder whose names hold the words as whole words ("robot" also finds "robots", and "robotics" finds "RoboticsNotes" and "robotics2026"; "ai" does not find "email") go into `Documents/Robotics`, made when missing |
| `move these documents into a folder called reports` | "These" are the files just listed (`show me the pdf files in downloads`), or the files in the folder in use; they go into a folder of that name beside them. With nothing to point at, Voice OS asks which files |
| `move the pdf files in downloads into a folder called invoices` | The same, for the files directly in a folder you name |
| `rename these files consistently`, `rename the files in documents consistently` | Lower-case words joined by hyphens, a leading date first as 2024-03-05, the extension kept: "Lab Report (Final).TXT" becomes lab-report-final.txt |
| `put everything back`, `undo the file changes`, or `undo that` right after a change | The newest change is put back, newest file first; the reply says which change. Say it again for the change before |
| `what did you do with my files` | The last change, how far it got, whether it was put back, and its journal |

Never moved or renamed: hidden files and folders, secret-looking files (keys, password stores), Voice OS's own files,
files inside a project (a folder with `.git`), links, files still downloading, and `~/Documents/robotics-notes*.txt`.
Nothing is ever deleted or written over: a file whose new name is taken is skipped and listed. A file is never copied
to another disk. Two files with the same content are reported, and both are kept. If Voice OS stops part way, the
next file command says how far it got, and `put everything back` undoes what was done. If you say stop part way,
the reply says how many files were done ("Stopped after 1 of 3 files ... say put everything back to undo it").
A dry run or read-only session writes nothing, not even the plan's list. Each change is kept in
`state/fileops/` (private to your account).

### Writing at the cursor

`write a python function that calculates the determinant of a matrix`, `write a short explanation of sensor fusion
into the currently focused editor`: a model writes it; it goes where the cursor is, after the read-back marker proves a
text box, and is read back. Code is never run or saved. In dictation: `replace the last sentence with …`, `correct
that word to …`.

### Asking a coding agent

`ask claude code to inspect the current project` (or `ask codex to …`): the terminal where it waits at its prompt
comes to the front and gets the request, proved on its screen; `send it` waits for `approve submit`. `what did claude
say` reads its last answer from the screen (nothing is logged or sent). "it" in the request names the file in use.

With no terminal running that agent (Phase 7), `ask codex to inspect my robotics repository and explain the failing
tests` becomes a read-only job: Voice OS says which agent and version, which folder, that it can only read, and the
request as it will be sent, and starts it after `approve submit`. `is codex done`, `what did codex say` answer from the
job; `cancel the codex job` (or Stop) ends it, also a job left running by a Voice OS that crashed (the window takes
it over as it starts). Its answer is read out and kept in `state/agentjobs/`, never followed. The Voice OS folder
itself (the approved project `voice-os`) is never sent to an agent: it holds Voice OS's own private state (what you
said and approved, its memory and form drafts), so `ask codex to … my voice os project` is refused, saying why. This
is not a wall: Codex's read-only sandbox can still read files outside the folder it works in, as the plan says, so
approve a job only on a repository you trust.

### Pages by the Bridge add-on, and what Voice OS remembers (Phase 7)

- With the Bridge add-on paired (`browser-extension/voice-os-bridge/README.md`), results, buttons and fields come from
  the page itself: `open the second result` clicks the exact link and says where it landed ("Opened …, at <address>");
  a page whose address is not the result's is said to be unconfirmed, never opened. `find the search box`, `select
  the documentation tab`, `read this article` also work. Without the add-on, the screen is read as before.
  A button or link that something covers (a cookie banner, a dialog's backdrop) or that is scrolled out of view is
  not offered; scroll or close the banner first. Private windows are never read by the add-on (0.2.2; reload it in
  `about:debugging` after updating). A short page text from the add-on is checked against the screen.
- `save the summaries to a text file called …` now says what the file will hold, then waits for `approve`.
- `research <topic>, summarize three useful papers, and save the results in my notes` searches, opens and summarizes
  the first three results one by one, and saves them after your approve.
- `what do you remember (about this task)`, `forget that`, `clear this task context`, `open it again`, `summarize it`:
  the folder, file, results, page and summaries of your task are kept for 7 days in `state/context.sqlite3`, also
  after a restart (each page summary 7 days after it was made); nothing shaped like a password, token or key that
  Voice OS knows, and no address that is itself a credential (a webhook, a reset or sign-in link). It knows common
  shapes only, so do not rely on it to keep a secret out. A damaged file is set aside as
  `context.sqlite3.corrupt-<time>`; the copy is deleted after 7 days or by `forget the context` (at once when it still
  held something you had asked to forget). A damaged `tasks.sqlite3` or `schedules.json` is set aside the same way;
  those copies are never deleted by age, only the newest 3 of each are kept. If the file cannot be changed (another program holds
  it), a forget says so instead of "Forgotten" and is made after your next command, or at the next start (it is
  noted, by item name only, in `state/context-forgets.json`). The command line
  (`./voice-os run`) keeps its own memory: what it forgets is "for this run only", and the window's file is not
  changed. Results and summaries remembered from before a restart are told to the autopilot as remembered, not as on
  the screen; result titles reach a cloud planner only with `cloud_choice_text` or `cloud_page_text` on, a summary
  only with `cloud_page_text`. `open it again` opens only an https page, by its
  host and path (no query), and never a file download.
- `open the second result` never clicks a result whose address is an installer or archive unless the browser bridge
  bound its exact address for `approve submit`; a click that only saves a file is said as a download. Writing into a
  chat page (`start writing`) clicks the text field only where the browser bridge reports one; otherwise click it
  yourself ("Typed where the cursor was").

### Talking to Claude Code or Codex in a terminal

In Xfce Terminal running `claude` or `codex`, `start dictation` types into the agent's message box. It does so only
while the program in front of the terminal's shell is that agent and its screen shows the message box: nothing is
typed while the agent asks a question ("Do you want to proceed? 1. Yes …") or works ("esc to interrupt"), and words
starting with ! / # @ or ? are refused (they would run a command or open a picker there). Each phrase is read back
on the screen, and the whole box must be your words: words already in the box at the start, a box edited by hand or
one that shows a paste marker (`[Pasted text #1 +3 lines]`) instead of the words stops dictation or sending.
`send it` waits for `approve submit`, then presses Enter once. Editing commands are refused in the
terminal: say `stop dictation` and fix the words yourself. Live on 2026-11-03 with Claude Code 2.1.317 (nothing
sent).

### Dictation into any text box

`start dictation` now writes into any text box that has the keyboard, not only files: VS Code's search view, its
extensions search box, a coding agent's message box, and the text boxes of other programs (Thunar's location bar,
for example). Accessibility must show an editable box that is not a terminal, and the marker read-back proves it
before anything is typed. A list or a button with the keyboard is still refused, and the terminal stops dictation.

### Plans and models

| Say | What happens | Waits for |
|---|---|---|
| `autopilot search the web for model predictive control and summarize the first result` (also `agent …`) | A model plans known commands for the goal. Each step runs with its own tier and its own check, up to 30 steps, with at most two replans. The final reply keeps done, failed, unconfirmed, blocked, skipped and not run apart (see [Resume](#6-resume)). | each step as its tier says |
| `continue the plan`, `resume the task`, `task history` | See [Resume](#6-resume). | `approve` for a step that may have happened |
| `long task <steps>`, `long task within <minutes> and <n> steps <steps>`, `how far along are you` | A task with its own step and time budget, and its progress. See [Long tasks](#long-tasks-their-budget-and-how-far-along-they-are-phase-11). | each step as its tier says |
| `summarize this page`, then `save the summary to a text file called source test` | The file, in Documents, holds one block per page: its title, its web address (or "(web address not read)"), and its summary. To read the address Voice OS presses Ctrl+L and Ctrl+Insert in Firefox, only after checking that Firefox is in front, and puts your clipboard back. The keyboard is then left in the address bar. | `approve` for the summary when a cloud model would answer, else nothing |
| `model status` | Which model answers now, the routes, and today's cloud use. | nothing |

## Read more

- [README.md](../README.md): every older command, with the details.
- [MORNING.md](MORNING.md): the setup at a glance, with what was live-tested on 2026-11-01.
- [AUTONOMY.md](AUTONOMY.md): the agent settings in `config/agent.txt`.
- [CAPABILITIES.md](CAPABILITIES.md): every capability with its tier, generated by `scripts/capability_catalog.py`.
- [SECURITY_REVIEW.md](SECURITY_REVIEW.md): the security review, and the earlyoom change in §4.
- [MANUAL-ACCEPTANCE.md](MANUAL-ACCEPTANCE.md): the microphone acceptance steps.
- [ARCHITECTURE.md](ARCHITECTURE.md) and [architecture/](architecture/system-overview.md): how it is built.
