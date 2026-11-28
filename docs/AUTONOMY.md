# Autonomy: one spoken goal, many steps

**Added:** 2026-11-01 on `claude/ecstatic-euler-f36h9e` (PR #4). **Reworked the same day** on `feat/agent-engine-2026-11-01` into a plan-and-execute engine with completeness checks, verification and recovery (this page describes the reworked version).
**State:** unit-tested and run end to end on fakes. The planner has been run against the live cloud models, plan only. **Not yet tried on the real desktop or with the microphone.**

Voice OS used to run one command per sentence, or a short fixed plan that you had to approve first. Autopilot turns one spoken goal into a complete, checked plan. It runs the plan step by step and verifies each step. When something fails, it recovers, and at the end it tells you what was and was not done.

```text
"AIOS, open GitHub, find my ClassroomOS repository, inspect its current status, open it in VS Code,
 run the tests, fix the failures, and tell me what changed"

 Observe   front window, open windows, last results (always as <data>)
 Plan      model → parts of the request + steps {id, part, do|run|decide, needs, expect}
 Validate  code: every word of the request in a part, every part has a step (or a stated "cannot"),
           every step one known command / allowlisted command line, never tier 4, no copied <pattern>,
           needs form no cycle (stable topological order). A bad plan goes back once with the problems named.
 Execute   runs of steps through the orchestrator: each re-checked, tier 0-1 run, tier 2 "approve",
           tier 3 "approve submit", Stop ends it, every step stored
 Verify    a step counts only when its capability's check of the observed state passed
 Recover   retry once (repeatable step, passing failure) → else replan the parts not done (≤ 2)
           → else skip what depends on the failed step and finish the rest; an unknown outcome is never repeated
 Check     the model judges the outcome from the evidence; it can refute a part (one more replan),
           never confirm an unverified one; then the outcome is said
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
| OpenRouter: `deepseek/deepseek-v4.1-flash` first (paid, needs account credit; about $0.05/M tokens in, $0.57/M out on 2026-11-10), then `openai/gpt-4o` | `OPENROUTER_API_KEY` | https://openrouter.ai/keys |
| OpenRouter `openrouter-pro`: `deepseek/deepseek-v4-pro` (paid, a reasoning model, about $0.96/M in, $1.91/M out). First on the `change` route; on the `providers` line it is the last cloud provider, so a request with no route reaches it only after every other cloud provider has failed | `OPENROUTER_API_KEY` | same key; there is no separate DeepSeek key |
| Groq: `openai/gpt-oss-120b` (free, fast; the Llama models are gone) | `GROQ_API_KEY` | https://console.groq.com/keys |
| Google Gemini: `gemini-3.5-flash`, then `gemini-flash-lite-latest`, `gemini-3.8-flash` (free; 2.5 flash is closed to new keys; 503 "high demand" hands over to the next) | `GEMINI_API_KEY` | https://aistudio.google.com/apikey |
| Developers Digest: default model (kimi-k2.6 on 2026-11-01), 1–3 credits a request, 20 requests per 5 minutes | `DEVDIGEST_API_KEY` | https://www.developersdigest.tech/docs/api |
| OpenRouter free models (`openrouter-free`, last: slow, limited per day) | `OPENROUTER_API_KEY` | same key |
| Cerebras | `CEREBRAS_API_KEY` | https://cloud.cerebras.ai |
| Local Ollama (last, no key, nothing leaves) | — | `config/local-model.txt` |

Put the key or keys in `~/.config/voice-os/.env`. The file must be readable only by you, or it is ignored:

```bash
mkdir -p ~/.config/voice-os && touch ~/.config/voice-os/.env && chmod 600 ~/.config/voice-os/.env
```

```bash
echo 'GROQ_API_KEY=paste-your-key-here' >> ~/.config/voice-os/.env
```

If one provider is rate-limited or offline, the next is used. A model that answers "no credit" is skipped for 10 minutes, and the provider's next model is asked straight away. If every model of a provider answers "no credit", that provider is skipped too.

### Which model answers which request (2026-11-10)

| Request (`route` in `config/agent.txt`) | Asked first | Then |
|---|---|---|
| `plan`: autopilot plans, replans, decisions, "choose for me" | OpenRouter DeepSeek v4.1 flash (then GPT-4o) | Groq, Gemini, Developers Digest, OpenRouter free models, local |
| `check`: which parts of a goal were done | OpenRouter DeepSeek v4.1 flash (then GPT-4o) | Groq, Gemini, OpenRouter free models, local |
| `summary`: summarize this page | OpenRouter DeepSeek v4.1 flash (then GPT-4o) | Groq, Gemini, OpenRouter free models, local |
| `code`: explain a file, explain test failures | OpenRouter DeepSeek v4.1 flash (then GPT-4o) | Groq, Gemini, Developers Digest, local |
| `change`: propose a code change, propose a fix, write tests | OpenRouter DeepSeek v4 pro | DeepSeek v4.1 flash (then GPT-4o), Groq, Gemini, Developers Digest, local |

Flash is fast and cheap, which matters for plans you wait on. Pro reasons before answering, so it is slower (one request may take up to 120 s) and costs more. It is asked first only for code changes, because a diff you review and apply benefits from the extra reasoning. A request with no route (an ordinary question, a rewrite) follows the `providers` line, where pro comes last of the cloud providers. A request with no `change` line uses the `code` line. A reasoning model can use its whole token budget on thinking and return no answer: DeepSeek v4 pro did that with 20 tokens. So pro gets 8,000 tokens. A reply that is empty, has reasoning and was cut at the limit is asked once more with twice the room (up to 16,000 tokens). The reasoning text is never used as the answer. A model that still gives none hands over to the next one. **One code change has a total time limit:** its step's time limit (`propose_change` 170 s, `propose_fix` and `propose_tests` 320 s) less 15 s. No request starts with less than 5 s left, and each request waits at most the time left. The reasoning retry is sent only if one more 40 s request would still fit after it. Stop, or the step's time limit, ends the chain before the next model or retry is asked. Known limit: a request already waiting on the network runs until its own timeout, which is never longer than the time left. A local model at the end of the chain is not cut short once it has started. `model status` names the model of each route, for example "Routes: plan OpenRouter deepseek/deepseek-v4.1-flash; …". Tested with fake transports only (`tests/test_deepseek_routes.py`). Not yet seen in a running Voice OS (MANUAL-PENDING). Model names change, so edit `config/cloud-models.txt` when a provider retires one. The default names were current when written but were **not checked live** from the build machine.

Check it: `./voice-os run "autopilot what windows are open"`.

## What leaves your computer (config/agent.txt)

With a cloud provider, the planning prompt (your goal, window titles, step results) goes to that provider. Free tiers may keep or train on what you send; read their terms.

**Who sees what.** The provider that answers sees everything in its request, and the table above shows which provider answers each kind of request. For OpenRouter's DeepSeek models there is a second recipient. OpenRouter passes the request to an upstream host that serves the DeepSeek model. That may be DeepSeek's own API or another company that hosts DeepSeek models, and OpenRouter chooses it. That host receives whatever OpenRouter sends, which is the whole prompt. Their data terms apply as well as OpenRouter's. What a request may contain is set by these switches:

- Plans and checks: your goal and window titles always, except the title of a Firefox tab or of a program Voice OS does not know, which is the page's own words and counts as page text, also where a step says it back, as switching tabs does (`cloud_page_text`; a command or a search a model writes after it, in words you did not say, asks "Say approve to run it" first). A step's result goes only when every kind of content it holds is allowed: page text (`cloud_page_text`), command output (`cloud_command_output`; the output of a command that prints project content, `cat`, `head`, `tail`, `grep`, `rg`, `git show`, `git diff`, `git blame`, `git log -p` and a project's own script, `python3 <file>.py` or `npm run`, is project files too and needs `cloud_files` as well (so is a plain question the autopilot asks that runs such a line, "show the first lines of plans dot txt" or "grep for week"), and with both `yes` such a step asks "Say approve to run it" first, naming every cloud model its text would go to, the check's and the plan's when route lines differ (the models ready when it asks: if they change before you approve, it asks again, and the plan's later requests send that text only to models an approve named, leaving it out of any other) (a project script then asks its own "Say approve to run" as before, or "approve submit" for one whose name says it deletes); its "last command" line is never shown to a cloud model in a later request), project files (`cloud_files`: a step whose reply holds them, "read the file plans dot txt" or a search of the project's documents, asks "Say approve to run it" first in the same way, "it reads project files", when its reply would go to a cloud model), screen text (`cloud_screen_text`), and search results, folder and file lists and the options "choose for me" picks from (`cloud_choice_text`); otherwise the request says "[checked on this computer; the details stay private]" in its place (GATE-2 fix round 1, H-1). Since fix round 2 every text the autopilot keeps carries what it may reveal from where it came: each step's reply in a round, and in what it says after `approve`, the kinds of that step (a reply that cannot be told apart from the round's other words, or a step with no record, counts as every kind), each line of what it sees, and every model answer, which carries what its own request held, so a plan or decision written on this computer from private text is kept here too. Each request is built from those pieces, and a piece that may not go is left out whole; your own words (the goal, and the plan's parts written from it) go whole even where a private text repeats them.
- Summaries: page text, only while `cloud_page_text` is `yes`, and only after `approve`: "summarize this page" asks
  "Say approve to send this page's title and text to <makers> models through <services>, cloud models each named
  in the plan, to summarize the page in front" when a cloud model would answer (tier 2). The same goes for "choose
  for me", "which one is about …" and "which folder has …": your words, and the list only as the switches allow,
  go after `approve`, each time (I-1, 2026-11-16).
- Code and change requests: project files, only while `cloud_files` is `yes`, and only after `approve`: each of these commands asks "Say approve to send project files to <makers> models through <services>, cloud models each named in the plan, to …" when a cloud model would answer (tier 2); only the models named (fallbacks included; never a router that picks the model) may get them, and nothing is sent if they changed before you approve. With `no`, or when the local model would answer, they go to the local model and never fall through to the cloud.
- "describe my screen" and the rewrites of a draft: the local model only, unless `cloud_screen_text` is `yes`; then a cloud description or rewrite asks first, naming the providers.

To keep one kind of request away from DeepSeek, remove `openrouter` (and `openrouter-pro`) from its `route` line. To keep it off every cloud provider, use `route <purpose> local`. To use no cloud provider at all, set `providers local`. Secret-looking text is withheld before any request is sent.

Every request reads `config/agent.txt` as it is when the request is decided (GATE-2 fix round 1, H-3): a provider taken off the `providers` line or a `route` line, `route <purpose> local` and `providers local` apply to the next request, with no restart, and a request decided before the edit sends nothing if its provider is gone. A provider added while Voice OS runs is used only after a restart. The file fails closed (L-2): a switch whose value is not `yes`, `no`, `true`, `false`, `on` or `off` (`cloud_page_text no.`, `cloud_files = no`, a switch with no value) reads `no`, a `providers` line with no provider reads `local`, and a file that cannot be read sends nothing to any cloud model. Since fix round 2 (for Ahmad to confirm) a missing file sends nothing too, and so does a file with a line that looks like a sharing setting but is not one (`cloud_page_text: no`, `provider local`, `providers: local`, `cloud_pages_text no`); `voice-os check` says why on its "Sharing" line, which names the line, and so does the window's start-up log. The table below gives the values of a file that leaves a setting out. A consented send's record in `state/effects.jsonl` names the model that answered it on its `completed` event, in every mode. "ask claude to explain the architecture" also follows `cloud_files`: with `no` it says so before `approve` is asked. The local model is never one that Ollama serves from its own cloud (a name ending in `-cloud` or `:cloud`, I-3).

The switches:

| Setting | Default | Meaning |
|---|---|---|
| `autonomy` | `auto` | `auto`: tier 0–1 steps run without asking. `plan`: the older "approve the plan first". |
| `cloud_page_text` | `yes` | Page text for `summarize this page`. |
| `cloud_command_output` | `yes` | Scrubbed output of allowlisted commands, so the model can read test failures. Listings, counts, questions about this computer and test or build reports only: a command that prints project content (`cat`, `head`, `tail`, `grep`, `rg`, `git show`, `git diff`, `git blame`, `git log -p`, a project script) needs `cloud_files` too. |
| `cloud_screen_text` | `no` | OCR text of the front window on every round, "describe my screen" (after `approve`) and the drafts you ask to rewrite. Turn on for a more "screen-aware" agent if you accept that whatever is on screen is sent. |
| `cloud_choice_text` | `no` | The options "choose for me" picks from: extension and theme names and descriptions, folder names and what they hold. Off: only your words about what you like are sent, and the options are matched on this computer. On: the model also reads the options and can use what it knows about them. |
| `providers` | `openrouter groq gemini devdigest cerebras openrouter-free openrouter-pro` | Order to try; remove any you do not want; `local` keeps everything on this computer. |
| `cloud_files` | `yes` | Project files (explanations, code changes, new tests, the output of an autopilot command that prints project content, and what an autopilot step reads from project files, such as "read the file plans dot txt") may go to the cloud model, each time after `approve`. |

**Spend caps (`spend_cap`, since 080bf045).** A line `spend_cap <provider> <amount>` caps what that provider may cost
in one day: dollars of the cost the provider itself reports, or credits for `devdigest`, counted from
`state/logs/model-usage.jsonl`. No line means no cap, and none is set: the amounts are yours.

- When a cap is reached, that provider is skipped until the next day and the next model answers. The reply of that
  turn starts with "<provider> reached today's spend cap of <amount>, so the next model answers until tomorrow.",
  once a day, and "model status" says "Spend cap reached today: <provider>."
- The cap is checked before a request, so one request can go past it (its cost is known only from the reply).
- Caps are per provider name: `openrouter`, `openrouter-pro` and `openrouter-free` use one key and are capped
  separately.
- A provider that reports no cost (the free tiers) never reaches a cap above 0. `spend_cap <provider> 0` means that
  provider is not asked.
- A `spend_cap` line that cannot be read (a mistyped provider, an amount that is not a number of zero or more, an
  extra word) makes the whole file read closed: nothing leaves this computer, and `./voice-os check` names the line.
- Not capped: a read-only or dry-run run (`--read-only`, `--dry-run`). It does not write the usage log and keeps no
  count, although a cloud request made in it still costs money.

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

## Plans, costs and what was measured (2026-11-01)

- 2026-11-10 (lead's smoke calls, not re-run here): `deepseek/deepseek-v4.1-flash` answered a one-word prompt in 0.56 s. `deepseek/deepseek-v4-pro` with `max_tokens` 20 returned content `None`, because it spent the tokens on reasoning.
- Each goal costs one plan call, plus one check call at the end, plus replans or decisions when they are needed. With `openai/gpt-4o` that came to about $0.003–0.006 per goal (`state/logs/model-usage.jsonl`; `model status` gives today's total).
- The OpenRouter account had no credit of its own. After $0.11 every GPT-4o request returned 402 "no credit". The spare `openrouter/free` then answers: it routes to whichever free model is up, costs nothing, is limited per day by OpenRouter, and took 9–115 s per plan.
- Planner run on 9 goals, plan only. GPT-4o, second round: 8 planned, including the YouTube, VS Code and target-sentence goals with every part covered. 3 of those plans were weak ("organize my downloads" only opened the folder, "continue yesterday's task", "build a website"), and 1 was refused. The prompt was then tightened (`cannot`, no busy steps, decide form) before the credit ran out. The free router, after the fix, planned 7 of 9 and used `cannot` sensibly (form without values, website, unnamed repository); two attempts came back empty.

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
