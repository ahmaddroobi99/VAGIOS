# User manual

> Describes: branch `integrate/finish-2026-11-22` at `520d5234fb4cbdc499c1f60d6b68af4d57154c07` (base `main` 19b68814), written 2026-11-27.
> Edition: 1 (code batches still in progress are listed under "Not in this candidate yet").

State: release candidate; automated checks pass at `520d5234` ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md));
human acceptance pending. This manual is the short path through Voice OS. The assistant is called **Layla**; the
program, its folder and the `./voice-os` command keep the name Voice OS. The long references stay where they are:
[docs/USER_GUIDE.md](../USER_GUIDE.md) (every phrase by area) and [README.md](../../README.md) (setup, configure,
uninstall). Each command and phrase below was checked against the code and the capability catalogue at `520d5234`;
none of them has been tried by a person on this candidate. What does not work, or not reliably, is in
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 1. Install

What Voice OS needs is README "[Prerequisites](../../README.md#prerequisites)": an X11 desktop session (Xfce on
Ubuntu 26.04 is the tested one; Wayland is not supported), Python 3.14, the programs `arecord`, `xdotool`,
`tesseract`, `xclip`, `espeak`, `firefox` and `import`, GTK 3 for Python, the offline speech models in `models/`,
and a microphone. Installing a package or downloading a model is your decision: Voice OS never does either.

With those present, from the repository folder:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
./voice-os check
```

`requirements.txt` pins `vosk==0.3.45` and `anthropic==1.15.0`. `./voice-os check` prints a line for the speech
models, each tool, the voice, the microphone, the speakers, the desktop session, the CPU, memory and graphics with a
host tier, accessibility and GTK, then the optional parts (approved projects, the model chain, what may go to a cloud
model, hands-free listening, start at login). It exits 1 when a speech model, a tool, the microphone, GTK or the host
tier is missing; each such line has a page in [docs/runbooks/](../runbooks/README.md).

Optional: a model for open requests (an Ollama server on this computer, or provider keys in
`~/.config/voice-os/.env`, mode 600), the Piper voice, and the Firefox Bridge add-on
(`browser-extension/voice-os-bridge`, paired with `./voice-os bridge pair`; see
[docs/runbooks/bridge-not-paired.md](../runbooks/bridge-not-paired.md)).

## 2. Start

```bash
cd /home/ahmad/Desktop/OS && ./voice-os
```

Or from the applications menu (**Voice OS**). `./voice-os install` adds the menu entry, `./voice-os install
--autostart` also starts Voice OS when you log in, and `./voice-os autostart on|off|status` changes only the login
entry. Start it from the menu, not from VS Code's terminal (an AppArmor rule there blocks the browser's player
controls). One Voice OS runs per checkout; starting it again shows the details window of the one that runs.

Note for this candidate: the menu entry starts the main checkout, which is at `main` 19b68814. To run the candidate
itself, close the running Voice OS first (your decision), then, from the candidate's worktree with `models/` linked:
`PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os` (README "Configure, disable, update, and
uninstall").

Two safer ways to start: `./voice-os --read-only` runs only reads and refuses everything else, and
`./voice-os run --dry-run "open mousepad"` says what one phrase would do and touches nothing.

## 3. The first minute

1. Look for the **orb**: a small dark pill above the bottom centre of the window you are using. It never takes the
   keyboard. Left click: listening on or off. Right click: the details window (transcript, plan, approvals, the
   **Stop** and **Pause** buttons, Settings).
2. The circle's colour is the lamp. Red: the microphone is on. Grey: off. Purple: something waits for your answer.
   Blue: she speaks. Green, dark red or orange for a few seconds after an action: done, failed or refused, stopped or
   not confirmed. The full table is USER_GUIDE §2 "What the orb shows".
3. Hands-free listening is on unless you turned it off. Say `what can I say`. Then `open Firefox`.
4. Say `Layla, search the web for robots`. Anything more than one simple command starts with her name.
5. Say `stop`, or press **Stop** in the details window.

## 4. How to speak to her

- **A simple command needs no name:** one fixed command that needs no approval and changes no data, such as
  `open Firefox`, `scroll down`, `pause the video` or `what can I say`.
- **Anything else starts with her name:** `Layla`, `hey Layla`, `hi Layla`, `hello Layla`, `okay Layla` or
  `ok Layla` (the older `AIOS` and `computer` still work). For example `Layla, open the calculator` or
  `hey Layla, what is my ip address`.
- **After a reply,** the next words within 8 seconds act once without the name; then, until 30 seconds of quiet,
  commands need no name. `that's all` ends that conversation.
- **She does not listen** while she speaks, while a command runs, or while listening is paused.
- **Hold to talk:** with the details window focused, hold Space, speak, let go. No name needed.
- **Hands-free on or off:** `Layla, hands free on`, `Layla, hands free off`, or the orb's left click.
  `Layla, pause listening` pauses her: she then listens only for `Layla, resume` and the stop words.
- **Dictation:** `start dictation` writes into the field you were using (a Firefox page, a text editor or VS Code;
  never a terminal), after proving the field. While it is on, your words are typed. `comma`, `period`, `new line`,
  `new paragraph`, `scratch that`, `stop dictation`. Enter is never pressed; `send it` in a chat page waits for
  `approve submit`. Details: USER_GUIDE §3.
- **When she misheard:** `what did you hear`. A short command misheard into nonsense may be corrected and said
  ("I heard 'scroll town' as 'scroll down'"); anything else is asked: "Did you mean …? Say yes or no."
- **Her voice:** Amy by default; `ryan voice` switches, `Layla, use your own voice` switches back. The choice is not
  kept across a restart.

## 5. What she can do

Phrases from the capability catalogue ([docs/CAPABILITIES.md](../CAPABILITIES.md), generated from the code), with the
tier: 0 and 1 run, 2 waits for `approve`, 3 waits for `approve submit`. Every phrase is longer in USER_GUIDE §8.

| area | say | tier |
|---|---|---|
| where you are | `where am i`, `what windows are open`, `read the tabs`, `what is on my screen` | 0 |
| apps and windows | `open firefox`, `open the calculator`, `maximize the window`, `is firefox responding` | 0-1 |
| | `close this window`, `quit mousepad`, `restart firefox` | 2 |
| | `force quit firefox` | 3 |
| the web | `search the web for robots`, `go to claude`, `search you tube for kalman filter tutorials`, `scroll down`, `go back`, `read this page`, `summarize this page`, `read the results` | 0-1 |
| | `close this tab` | 2 |
| clicks and keys | `show numbers`, `click twelve`, `what can i click`, `press escape`, `click back` | 0-1 |
| | `press enter`, or a click on a label that sends, deletes, pays or installs | 3 |
| files | `what is on my desktop`, `open my downloads folder`, `find the latest version of my thesis`, `create a folder called notes in my home folder` | 0-1 |
| | `move my newest download to my documents folder`, `organize my robotics notes`, `put everything back` | 2 |
| projects and code | `explain this file`, `why did the tests fail`, `what changed in the project`, `propose a fix for the failing tests` | 0-1 |
| | `run the tests`, `apply the change`, `undo the change` | 2 |
| coding agents | `what are the agents doing`, `is claude done`, `what did codex say`, `cancel the codex job` | 0-1 |
| | `ask claude code to explain the failing tests` (a read-only job) | 3 |
| this computer | `how much disk space do i have`, `what is using my memory`, `is dark mode on`, `what is the volume`, `mute` | 0-1 |
| | `turn on dark mode`, `undo the system setting` | 2 |
| video and sound | `pause the video`, `next video`, `go back ten seconds` | 1 |
| memory | `what do you remember`, `what was i doing` | 0 |
| | `forget that` (deletes at once, with no question: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §7) | 0 |
| tasks | `resume the task`, `task history`, `how far along are you`, `continue the plan`, `cancel the task` | — |

`resume the task` and `continue the plan` say what is done and what comes next, then wait for `approve`: a step that
was running when Voice OS stopped is never run again blind. Long tasks, plans, autopilot and their final reply:
USER_GUIDE §6.

## 6. Approvals and Stop

| say | what it does |
|---|---|
| `approve` | runs a tier 2 step: something on this computer that matters changes |
| `approve submit` | runs a tier 3 step: something leaves this computer, is final, or is installed |
| `reject` | nothing runs |
| `stop`, `cancel`, `cancel everything`, **Stop**, Escape in the details window | ends dictation, drops what waits, cancels the running step and ends the helpers it started |

- The words must match the tier: `approve` for a tier 3 step answers "Say approve submit." and nothing runs. `yes`
  never approves. Tier 4 (`sudo` and the like) never runs.
- One request waits at a time. A grant is used once, on exactly what was asked; if the window, file or arguments
  changed, it does not run. A step's question expires after 15 seconds.
- In hands-free, `approve` and `reject` need no name while something waits; `approve submit` needs it:
  `Layla, approve submit`.
- While something waits: `what are you about to do`, `why do you need approval`, `show the plan`.
- A spoken stop is not heard while a step runs or while she speaks. Then use the **Stop** button or Escape in the
  details window. Apps she opened stay open; reminders and timers are kept.
- The record of requests and grants is `state/approvals.jsonl` (ids, tiers, digests; never what was typed); each
  action is one line in `state/audit.jsonl`.

The rules behind this, with their tests: [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §4.

## 7. Privacy: what leaves the computer

- **Speech** is recognised on this computer (Vosk). No code sends audio to a provider (base SPEC-4.3.5).
- **To a cloud model,** only when a provider key is present and only what `config/agent.txt` allows. As shipped:
  page text (summaries) and command output yes; screen text no; the options "choose for me" picks from no; project
  files yes, but only after `approve`, and the question names every model they may reach. Secret-looking lines are
  withheld and key-shaped values cut out first. `providers local` keeps everything here.
- **Each cloud request** adds one line to `state/logs/model-usage.jsonl` (provider, model, purpose, seconds, tokens,
  cost), never the prompt or the answer. `model status` says which model would answer now and today's cloud use.
- **Other network use:** the pages Firefox opens for you, the add-on store lookup on addons.mozilla.org, and the
  YouTube results fetch (only the query you said; `page_fetch no` in `config/agent.txt` turns it off).
- **On disk:** everything stays under `state/` in the checkout. Heard words go only to the terminal Voice OS was
  started in, never to `state/logs/panel.log`.

The settings, the consent rules and what is still open: [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §5.

## 8. Settings

| file | what it holds |
|---|---|
| `config/agent.txt` | one `<name> <value>` per line: `autonomy` (`auto` or `plan`), `providers` (the cloud order; the local model is always last), `route <purpose> <providers>`, the five sharing switches (`cloud_page_text`, `cloud_command_output`, `cloud_screen_text`, `cloud_choice_text`, `cloud_files`), `page_fetch`, the motion settings (`animate`, `glide_ms`, `typing_delay_ms`, `scroll_delay_ms`), and `effect_guard off|observe|enforce` (absent: off). A line it cannot read makes the whole file consent to nothing, and `./voice-os check` names the line. |
| `config/cloud-models.txt` | the model for each provider |
| `config/approved-roots.txt` | the project folders she may read; the default is this repository |
| `~/.config/voice-os/.env` | your provider keys, `NAME=value`; must be mode 600 or it is not used. Never in the repository. |
| `state/settings.json` | what you chose: `hands_free` (on unless you turned it off), `ui` (`"orb"`, or `"window"` to open the details window at start), `browser_bridge` (`./voice-os bridge on` or `off`), `asked_autostart`. Replaced whole on each save, mode 600. |

Settings in the details window: **Hands-free: listen for commands**, **Start Layla when I log in**, **Open this window
when Layla starts**, **Quit Layla**. More: [docs/AUTONOMY.md](../AUTONOMY.md), README "Configure, disable, update,
and uninstall".

## 9. Troubleshooting

| symptom | first step |
|---|---|
| `./voice-os check` exits 1 | the runbook for its line: [docs/runbooks/](../runbooks/README.md) (speech model, tool, microphone, host tier) |
| nothing happens when you speak | look at the orb (grey: left-click it; orange "Paused": press Resume in the details window); a command that is not simple needs "Layla" first |
| she hears the wrong words | `./voice-os hear`: press Enter, say a command within 4 seconds; it shows the level and what was heard. Nothing is saved. |
| "Complex task planning is unavailable" | no model is ready: [docs/runbooks/model-chain-empty.md](../runbooks/model-chain-empty.md) |
| Firefox pages read poorly | the Bridge is not paired: [docs/runbooks/bridge-not-paired.md](../runbooks/bridge-not-paired.md) |
| an app does not start, "it needs about … MB" | memory is low: `./voice-os memory` |
| playback control refused | Voice OS was started inside VS Code: quit it and start it from the menu |
| two orbs | two checkouts run: Settings → **Quit Layla** in the one you do not want |

The logs are listed in USER_GUIDE §7 "Where the logs are". `scripts/diagnose.sh` runs `./voice-os check` and `./voice-os autostart status`.

## 10. Disable

- Pause: `Layla, pause listening` or **Pause**. Microphone off: `Layla, hands free off` or the orb's left click.
- Quit: say `stop` or press **Stop**, then Settings → **Quit Layla** in the details window (Ctrl+C in the terminal
  that started it also quits). Closing the details window only hides it. There is no background service; schedules
  stop with Voice OS, and `cancel all reminders` removes them.
- No start at login: `./voice-os autostart off`, or untick **Start Layla when I log in**.

## 11. Uninstall

1. Quit Voice OS.
2. `./voice-os uninstall` removes the menu entry and the start-at-login entry (only the ones Voice OS wrote).
3. Back up what you want from `state/` (drafts, `profile.json`, the logs), then remove the repository folder and its
   `.venv`. No system package needs removing.
4. An add-on installed in a throwaway Firefox profile stays in that profile; remove it with Firefox's own add-on page.
   The Bridge add-on, if you loaded it, is removed the same way.

## 12. Not in this candidate yet

Batches still on their own branches change what this manual says; none is merged into `520d5234`:

- W2-0a: "which is the official one" stops naming a look-alike; `./voice-os check` says the effect guard's mode.
- W2-A: `forget that` and the other memory forgets ask first.
- W2-C: the Bridge pairing changes (the add-on must be reloaded and paired again).
- W2-F: a spend cap per provider.
- W2-0b (merged into the integration branch at `66cb05fa`, after this SHA): a spoken form fill never targets
  Firefox's address bar.

The full list: [REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) §5 and
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §10.
