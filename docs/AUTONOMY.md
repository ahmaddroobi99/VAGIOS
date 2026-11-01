# Autonomy: one spoken goal, many steps

**Added:** 2026-11-01 (branch `claude/ecstatic-euler-f36h9e`). **State:** built and unit-tested headless;
**not yet tried on the real desktop, microphone or a live cloud model** (see "Manual checks" below).

Voice OS used to run one command per sentence, or a short fixed plan that you had to approve first.
Autopilot turns one spoken goal into as many as 30 steps. It decides each new step from what the earlier steps found, and it asks you only before steps that change something.

```text
"AIOS, autopilot: open YouTube, find talks on Kalman filters for perception, play the best one"

  observe  front window, open windows, last results ──► model (free cloud, else local)
     ▲                                                      │  {"steps":[{"do":"open you tube"},
     │                                                      │           {"do":"search you tube for kalman filter perception"},
     │                                                      │           {"do":"list the results"}], "done":false}
     │                                                      ▼
     │                         every step checked by the fixed planner / command allowlist
     │                         tier from the registry: 0–1 run · 2 "approve" · 3 "approve submit" · 4 never
     │                                                      ▼
     └──────────── results (10 video titles, command output, page summaries) ◄── run, verify, audit
                                     ... next round: {"steps":[{"do":"play the fourth video"}], "done":true}
```

## What you can say

| Say | What happens |
|---|---|
| `autopilot <goal>` · `agent <goal>` · `take over <goal>` | Starts the loop above. Requests the fixed commands do not understand also go to autopilot when a model is ready (`autonomy auto`). |
| `search you tube for <topic>` → `list the results` → `play the seventh video` | YouTube: up to **10** results are read and any of them can be picked (it was 5). |
| `summarize this page` · `read the report` · `save the report` | Reads the page, speaks a short summary, collects the summaries into a report and saves it to `state/reports/`. Use it to read several blogs and have them summarized. |
| `run command git status` | Runs an allowlisted developer command in the project in view (details below). |
| `stop` | Ends the running step and the autopilot. `reject` at an approval ends it too. |

Developer examples for autopilot:
- "autopilot: find the TODOs in the tracker and run the simulation script"
- "agent: build the perception package with colcon and tell me what failed"
- "autopilot: open GitHub, find my classroom os repository, open its read me, then open it in VS Code"

## A free model for planning (you get the key, Voice OS never ships one)

Autopilot needs a model that can plan. It tries these in the order set in `config/agent.txt`. Each has a free tier that needs your own sign-up. **Nobody can give you a working free key, and you should not use a shared or leaked one.**

| Provider | Key name | Where |
|---|---|---|
| Groq (fast, default first) | `GROQ_API_KEY` | https://console.groq.com/keys |
| Google Gemini | `GEMINI_API_KEY` | https://aistudio.google.com/apikey |
| OpenRouter (`:free` models) | `OPENROUTER_API_KEY` | https://openrouter.ai/keys |
| Cerebras | `CEREBRAS_API_KEY` | https://cloud.cerebras.ai |
| Local Ollama (last, no key, nothing leaves) | — | `config/local-model.txt` |

Put the key or keys in `~/.config/voice-os/.env`. The file must be readable only by you, or it is ignored:

```bash
mkdir -p ~/.config/voice-os && touch ~/.config/voice-os/.env && chmod 600 ~/.config/voice-os/.env
```

```bash
echo 'GROQ_API_KEY=paste-your-key-here' >> ~/.config/voice-os/.env
```

If one provider is rate-limited or offline, the next is used. Model names change, so edit `config/cloud-models.txt` when a provider retires one. The default names were current when written but were **not checked live** from the build machine.

Check it: `./voice-os run "autopilot what windows are open"`.

## What leaves your computer (config/agent.txt)

With a cloud provider, the planning prompt (your goal, window titles, step results) goes to that provider. Free tiers may keep or train on what you send; read their terms. The switches:

| Setting | Default | Meaning |
|---|---|---|
| `autonomy` | `auto` | `auto`: tier 0–1 steps run without asking. `plan`: the older "approve the plan first". |
| `cloud_page_text` | `yes` | Page text for `summarize this page`. |
| `cloud_command_output` | `yes` | Scrubbed output of allowlisted commands, so the model can read test failures. |
| `cloud_screen_text` | `no` | OCR text of the front window on every round. Turn on for a more "screen-aware" agent if you accept that whatever is on screen is sent. |
| `providers` | `groq gemini openrouter cerebras` | Order to try; remove any you do not want. |

Anything shaped like an API key or `password: …` is replaced with `[withheld]` before a prompt is sent. Lines like that in command output are withheld too.

## Developer commands: an allowlist, not a shell

AGENTS.md forbids giving the model a shell. `voice_os/commands.py` is the bounded alternative:

- **Tier 0, runs alone:** `git status|log|diff|branch|show|blame|remote|tag`, `ls`, `tree`, `cat`, `head`, `tail`, `wc`, `grep`, `rg`, `find` (`-name`, `-type`, `-maxdepth` …), `du`, `df -h`, `free -h`, `uname`, `lscpu`, `lsusb`, `nvidia-smi`, `ros2 topic|node|pkg list`, `ros2 topic info`, `docker ps|images`, `pip list|show`, tool `--version`s.
- **Tier 1:** `code <path>`, `git fetch`.
- **Tier 2, waits for "approve":** `pytest`, `python3 <script.py>`, `make`, `cmake`, `ctest`, `colcon build|test`, `catkin build`, `cargo build|test|check`, `npm test|run`, `go build|test`, `git add|switch|stash`, `git checkout -b`.
- **Never:** `sudo`, `rm`, `mv`, `cp`, `chmod`, `curl`, `wget`, `ssh`, shells, `kill`, package managers, `git commit|push|reset|clean|rebase|merge|config`, and anything not listed.

Every flag must be one the rule lists (`find -exec` and `python3 -c` are refused). Every other word must be a plain relative name inside the approved project: no leading `/` or `~`, no `..`, and nothing that looks like a key file. Pipes, quotes, `;`, `&&`, `$( )` and redirection are refused before the line is split. Commands run in their own process group, which Stop ends. They have a 30 s limit for reads and 15 min for builds. Secret-looking environment variables are removed. Full output goes to `state/commands/` (mode 600).

## Visible motion

Before a click or a scroll, the pointer glides to the target along a minimum-jerk path (Flash & Hogan 1985). Scroll wheel clicks are spaced so the page visibly rolls, and typed text appears character by character. Set `animate no` to turn it off, or tune `glide_ms`, `typing_delay_ms` and `scroll_delay_ms`.

## Safety that did not change

- The model still cannot name a capability, a tier or an argument shape that the registry does not accept. A step is a command phrase the fixed planner must turn into exactly one capability, or a command line the allowlist must accept.
- Page, screen and command text reach the model only inside `<data>` blocks and can never raise permissions. A step that carries a key-shaped string is refused, so a page cannot make the agent search for a secret and leak it in a URL.
- Limits: 8 rounds, 30 steps in all, 10 per round. The run ends after two failed rounds in a row. Unconfirmed steps are never repeated.
- Submit, send, buy, delete and publish still need "approve submit" or are never done.

## Manual checks (MANUAL-PENDING: only you can run these)

1. Add one free key. Run `./voice-os check`, then `./voice-os run "autopilot what windows are open"`. Expect a spoken list and an `autopilot` task in `task history`.
2. Say "AIOS, autopilot: open YouTube and search for Kalman filter tutorials, then list the results". Expect Firefox to open, the search to run and 10 titles to be read. Then say "play the seventh video".
3. Open a blog post and say "summarize this page", then "read the report", then "save the report". A file should appear in `state/reports/`.
4. With Voice OS open in VS Code, say "AIOS, run command git status", then "autopilot: run the tests and tell me what failed". Expect `git status` to run alone and the tests to wait for "approve".
5. Say "scroll down". The pointer should glide to the page before it scrolls. Say "stop" during an autopilot run; nothing more should happen.
6. Report what you heard and saw. Nothing here is marked passed until you do.

## Not built yet (next candidates)

- **AI agent inside VS Code:** opening the Copilot or Claude chat panel and dictating the request into it. Dictation into VS Code exists; the panel key and its focus proof still need a live probe.
- Structured browser access (DOM) instead of OCR, for more reliable results and clicks. This needs an install decision.
- Wayland support.
