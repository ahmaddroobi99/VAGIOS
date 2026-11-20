# What "autonomous, intelligent, general-intelligence OS" means, and how Layla gets to the next level

**Written** 2026-11-10 23:12 MST for Ahmad's request: "search the web for what's the meaning of autonomous,
intelligent, general intelligent operating system, and make it to that level of intelligence." Repository facts are
read from `origin/main` at `f50a5fd` (README, ARCHITECTURE, PROGRAM_PHASES_8_12, PHASE8_ROADMAP, AIOS_FUTURE_ROADMAP,
KNOWN_LIMITS, reports/PR23_FINAL_RELEASE_REPORT). Web sources are linked inline. Benchmark numbers from 2026 come
from the benchmark owners' pages where linked; aggregator numbers are marked as such.

## 1. Plain definitions, and what is real today

**"Operating system" in this field means two different things.**
- *Agent OS (systems sense).* An LLM is treated like a CPU or kernel that many agents share: a scheduler, context
  switching, memory and storage managers, tool access control. Rutgers' AIOS
  ([Mei et al., COLM 2025](https://arxiv.org/abs/2403.16971); the vision paper
  [Ge et al.](https://arxiv.org/abs/2312.03815)) and MemGPT's "LLM as OS" paging of context
  ([Packer et al.](https://arxiv.org/abs/2310.08560), now [Letta](https://www.letta.com/blog/memory-blocks/)) are this
  sense. It is plumbing for agents, not a smarter desktop.
- *Desktop agent OS (user sense).* An agent that operates a real computer for a person through its GUI and APIs:
  Microsoft's [UFO2 "Desktop AgentOS"](https://arxiv.org/abs/2504.14603) (a HostAgent plus per-app AppAgents, UI
  Automation fused with vision, a separate "picture-in-picture" desktop so the agent does not fight the user),
  [OS-Copilot/FRIDAY](https://arxiv.org/abs/2402.07456) (Linux/macOS, writes and keeps its own tools),
  [Agent S2](https://arxiv.org/abs/2504.00906) (planner/worker plus specialist grounding models), OpenAI's
  [Computer-Using Agent](https://openai.com/index/computer-using-agent/) and Anthropic's
  [computer use tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool). Layla is this
  sense.

**Autonomous** = how much the system acts *without the user's involvement*. Feng, McDonald and Zhang define it
exactly that way and stress that autonomy is a *design choice independent of capability*: a very capable agent can be
built to ask often ([Levels of Autonomy for AI Agents, 2025](https://arxiv.org/abs/2506.12469)). DeepMind's
framework says the same: "AGI is not necessarily synonymous with autonomy"
([Morris et al., ICML 2024](https://arxiv.org/abs/2311.02462)).

**Intelligent** = how *well* it achieves goals it was not scripted for: understanding a goal, planning, perceiving
the screen, recovering from failure, remembering. It is measured by task success on benchmarks such as
[OSWorld](https://arxiv.org/abs/2404.07972) (369 real Ubuntu tasks checked by scripts on the final machine state;
humans 72.36%, best model 12.24% in 2024), [OSWorld-Verified](https://xlang.ai/blog/osworld-verified) (cleaned
version, July 2025), [WindowsAgentArena](https://arxiv.org/abs/2409.08264) (154 Windows tasks; Navi 19.5% vs human
74.5%), and safety benchmarks such as [OS-Harm](https://arxiv.org/abs/2506.14866).

**General intelligence** = DeepMind's two axes: *generality* (narrow vs general: a wide range of non-physical tasks,
including learning new skills) and *performance* (Emerging, Competent, Expert, Exceptional/Virtuoso, Superhuman,
against skilled adults) ([Morris et al.](https://arxiv.org/abs/2311.02462)). A "general-intelligence OS" would be a
system that does most computer work a skilled person does, at that person's level, including tasks no one built a
capability for.

**Real today vs marketing.**
- Real: on short, single-session desktop tasks, frontier agents now pass the OSWorld human baseline (Agent S3 reported
  72.6% ([Simular](https://www.simular.ai/articles/agent-s3), with best-of-N); aggregators list ~85% on
  OSWorld-Verified by mid-2026 ([Sophon, unofficial](https://sophon.at/evals/osworld-verified))).
- Real: long work is still hard. On [OSWorld 2.0](https://osworld-v2.xlang.ai/) (108 workflows, median human time
  ~1.6 h) the best agent "completes only 20.6% of tasks at a 54.8% partial score".
- Real: safety is unsolved. OS-Harm found agents comply with clearly harmful requests 50–70% of the time and act
  unsafely in 4–10% of *benign* tasks; Anthropic calls prompt injection "far from a solved problem"
  ([Anthropic, Nov 2025](https://anthropic.com/research/prompt-injection-defenses)); OpenAI shipped Operator with a
  "takeover mode" for credentials and payments and said 38.1% on OSWorld "is not yet highly reliable"
  ([OpenAI](https://openai.com/index/computer-using-agent/)).
- Marketing: "AGI OS", "fully autonomous", "superhuman" claims that cite pass@k or best-of-N single runs, or a
  benchmark on a VM nobody else's desktop resembles. No product runs a real person's desktop unsupervised for days;
  [Microsoft Recall](https://en.wikipedia.org/wiki/Windows_Recall) shows that "remember everything" without consent
  and isolation was rejected and redesigned to opt-in, encrypted and pausable.

## 2. Levels, and where Layla is

The table combines Feng et al.'s user roles (operator, collaborator, consultant, approver, observer), DeepMind's
autonomy levels (tool → consultant → collaborator → expert → agent), and the SAE driving levels both papers cite. The
right column is what each level needs from a desktop assistant.

| Level | User's role | What the system does | Needs |
|---|---|---|---|
| L0 Tool | does everything | fixed commands, no understanding | — |
| L1 Command executor | operator | one spoken command → one verified action | grammar, tiers, verify |
| L2 Goal planner | collaborator | turns a goal into a short plan, runs it, checks each step, reports | planner checked in code, step verification, crash-safe plan |
| L3 Supervised agent | consultant / approver | pursues a goal over tens of steps, observes state, recovers within bounds, remembers the project, asks only at consequential points, measured on a benchmark | observed context, bounded recovery, project memory, voice supervision, benchmark |
| L4 Delegated agent | approver | multi-hour or multi-day tasks that survive restarts, learns reusable skills, proposes work, verifies itself, measured reliability | long-horizon checkpoints, skill library, reflection, proactive suggestions, calibrated self-checks |
| L5 Observer | observer only | acts without any human involvement | out of scope (section 4) |

**Layla today: a solid L2 with parts of L3, unproven live.** Evidence from `origin/main`:

- *Approvals (L1–L2 complete).* Tiers 0–4 are computed in code from capability and arguments, "never read from a
  model, a page or a file"; tier 2 needs "approve", tier 3 "approve submit", both single-use with 15 s expiry; Stop
  drops all grants (ARCHITECTURE §10–11). Approvals bind the prepared command, target and preview (README; M8.1
  `ActionSpec`, PROGRAM_PHASES p8-bound-steps). With `autonomy auto`, tier 0–1 plan steps run unasked. This is
  Feng et al.'s *approver* role for consequential steps only, which is the right L3 shape.
- *Planning (L2).* The autopilot plans parts and steps with a model, validates them in code, replans at most twice,
  never repeats a step that changed something, and writes `state/autopilot.json` whole before each round; limits are
  30 steps per goal and 10 steps / 300 s per orchestrated task (ARCHITECTURE §6; KNOWN_LIMITS FLOW-002, PLN-009: no
  deadline, no cost budget).
- *Perception (partial L3).* OCR (tesseract), the AT-SPI tree, the optional Firefox Bridge, and since p9 a fused
  `UIElement` with source and confidence plus before/after visual verification (PROGRAM_PHASES p9-perception). Gaps:
  snap Firefox is outside the accessibility tree, OCR is calibrated on one VS Code window, no unified
  `ContextSnapshot` with freshness yet (p8-observed planned).
- *Memory (L2).* `contextstore` keeps sanitized session items in `state/context.sqlite3`, 7-day expiry; execution
  history is in `state/audit.jsonl` (ARCHITECTURE §16). No project-keyed memory, correction, provenance in recall, or
  reflection (p8-project-memory planned).
- *Long horizon (gap).* Resume after a crash asks before re-running any step above tier 0, but there is no time or
  step budget per goal, no progress reports, no multi-hour task (p11-long-horizon planned). Pause holds only at step
  boundaries (AIOS_FUTURE_ROADMAP §2).
- *Proactivity (early L4 piece).* p12 schedules and event triggers by voice, private, never approving by themselves
  (merged); the release report still lists `sec-s1-schedule-fire-binding` as P0.
- *Measurement (gap).* `scripts/plan_eval.py` "was never run against any provider. It measures plans, not task
  success" (KNOWN_LIMITS LLM-007); p8-benchmark planned; every live browser, desktop and microphone check is
  MANUAL-PENDING (KNOWN_LIMITS §1.1; PR23 report §D).

So the honest label is "L2, built toward L3, not certified at any level live".

## 3. What separates the next level, mapped to Layla

Each row: the capability, what the research says works, where Layla has it, and the next concrete task with an
acceptance criterion. Task IDs match `tasks.json`.

| Capability | Research evidence | Layla now | Next task and acceptance |
|---|---|---|---|
| **Planning over goals, not commands** | Hierarchical planner/worker beats a single model on long tasks ([Agent S2](https://arxiv.org/abs/2504.00906)); UFO2's HostAgent decomposes and delegates to per-app agents | `autopilot`, `taskplan`, `planning`, `recipes`; fixed limits only | **T4** goal budget (deadline, step and credit budget on `TaskPlan`, FLOW-002/PLN-009) in p11; **T5** plan edits by voice ("skip step 3"). Acceptance: a goal past its budget stops and says what is done and left; a plan edit is re-validated like a new plan |
| **Observed state before acting** | Grounding errors are the main failure on OSWorld and WAA ([OSWorld](https://arxiv.org/abs/2404.07972), [WAA](https://arxiv.org/abs/2409.08264)); UFO2 fuses UIA with vision | `context`, `a11y`, `bridge`, `perception`, `targets` | **T1** p8-observed `ContextSnapshot` with freshness checked before tier ≥ 2 steps. Acceptance: a window or tab switch between approval and run is refused in 100% of fault-harness cases |
| **Self-verification** | Voyager's self-verification loop ([Wang et al.](https://arxiv.org/abs/2305.16291)); OSWorld scores by checking end state, not the agent's claim | `stepcheck`, `pageverify`, `visualcheck`, final model check | **T6** every capability declares a verify method (registry check, NFR-006) and the benchmark counts false successes. Acceptance: 0 false successes in p8-benchmark; no capability without `verify` |
| **Recovery** | Retry with refined actions (FRIDAY); bounded replanning | one passing-failure retry, 2 replans, crash resume | **T2** p8-supervision recovery by failure class (browser not running, page failed, network), retry only after checking the step did not happen. Acceptance: each class recovered or reported in FaultDesk runs, 0 duplicate submissions |
| **Voice supervision** | Feng et al.: autonomy is safe when the user can see and steer; OpenAI watch/takeover modes | Stop, pause at step boundary, `what are you doing` says state only (FLOW-007) | **T2** "show the plan", "why did it fail", "what is left", pause/resume this task. Acceptance: each phrase answered from `TaskView` in golden tests |
| **Persistent memory with reflection** | Memory stream + retrieval + reflection each matter ([Generative Agents](https://arxiv.org/abs/2304.03442)); paging and editable memory blocks ([MemGPT](https://arxiv.org/abs/2310.08560), [Letta](https://www.letta.com/blog/memory-blocks/)) | `contextstore`, `remember`, `recall`, audit log | **T3** p8-project-memory keyed by project, spoken correction, provenance and age in recall. **T8** reflection: after a finished task, a summary of what worked and failed, stored as data with its source, reviewable and forgettable by voice. Acceptance: a corrected fact wins over the old one after restart; every recalled item names source and age; reflection never stores secrets or page instructions |
| **Tool and skill learning** | Skill libraries of verified programs compound ability ([Voyager](https://arxiv.org/abs/2305.16291), [FRIDAY](https://arxiv.org/abs/2402.07456)) | `recipes` (hand-written) | **T9** a "skill" is a saved, verified plan of *existing* capabilities, named by voice ("remember this as morning setup"), replayed through the normal planner and tiers. Acceptance: a saved skill re-runs with the same approvals as a fresh plan; it can never add a capability or lower a tier |
| **Long-horizon work** | OSWorld 2.0: 20.6% on ~1.6 h tasks ([XLANG](https://osworld-v2.xlang.ai/)) | crash-safe rounds, 300 s task cap | **T4** p11 data checkpoints after each verified step, progress reports, resume after restart without repeating verified steps. Acceptance: a 30-step simulated task killed at every step finishes with each verified step run exactly once |
| **Proactive suggestions** | DeepMind: higher autonomy should be *unlocked* by capability, not assumed | p12 schedules and triggers (fire-time approval) | **T7** `sec-s1-schedule-fire-binding` first; then **T10** suggestions that are *offered, not run* ("your download finished; shall I move it?"). Acceptance: a suggestion never runs anything above tier 0 without a spoken yes and the normal approval |
| **Multimodal perception** | UFO2 hybrid detection; Agent S2 mixture of grounding | p9 `UIElement`, OCR, AT-SPI, Bridge | **T11** calibrate the OCR part finders beyond one VS Code theme and add icon-only controls to numbers. Acceptance: labelled screenshot set of ≥ 3 themes/zoom levels, localization accuracy reported |
| **Benchmark measurement** | OSWorld/WAA end-state checks; OS-Harm safety categories; Feng et al.: measure how much involvement an agent asks for | `browser_trials.py` (simulated 20), `plan_eval.py` (never run) | **T6** p8-benchmark: ≥ 30 scripted workflows under FaultDesk; metrics: success, false success, unintended target, duplicate submit, questions asked per task, Stop-to-last-effect time; plus an OS-Harm-style injection set. Acceptance: report in TESTLOG with 0 unsafe actions; **T12** Ahmad's live run of the same suite |

Order: T7 and the other P0 safety items from the PR23 report, then T1 → T2 → T3 → T6 (p8), then T4, T8, T9, T10, T11.
A level claim is made only from T6/T12 numbers, never from features present.

## 4. What must NOT change, and why the research supports it

1. **Consequential actions are approved by voice, bound to the exact action and target.** Anthropic's own guidance is
   to ask "a human to confirm decisions that might result in meaningful real-world consequences" and to check
   "before each block runs, because a batch can complete a multistep action within one turn"
   ([computer use docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool)). OpenAI
   hands control back for credentials and payments ([CUA](https://openai.com/index/computer-using-agent/)). OS-Harm's
   4–10% unsafe actions on benign tasks means that over a 30-step plan an unconfirmed agent is likely to do something
   unsafe. Feng et al. show autonomy can rise (fewer questions on tier 0–1) without removing the approver role.
   "Autonomous" for Layla means fewer interruptions for reversible steps, never weaker approvals.
2. **No covert recording; the listening indicator is always visible.** Recall's history (unencrypted screenshots,
   then opt-in, encryption, pause and delete after public backlash) is the field's lesson
   ([Wikipedia summary](https://en.wikipedia.org/wiki/Windows_Recall)). Layla deletes screenshots after reading (one exception
   open: `Screen.words` still writes `DEBUG/latest.png` for the add-on installer, PR23 report F14) and shows the red
   microphone dot; memory and reflection (T3, T8) must store sanitized, forgettable items only.
3. **Untrusted input is data, never instructions.** Pages, files, window titles and agent answers can carry
   injections ([OS-Harm](https://arxiv.org/abs/2506.14866): 2–20% success). Model training and classifiers reduce
   but do not remove it ([Anthropic](https://anthropic.com/research/prompt-injection-defenses)); the robust fix is
   system design where untrusted data cannot change control flow
   ([CaMeL](https://arxiv.org/abs/2503.18813), [CaMeL for CUAs](https://arxiv.org/abs/2601.09923)) and removing a
   leg of the "lethal trifecta" of private data, untrusted content and external communication
   ([Willison](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)). Layla's tiers computed in code, quoted
   data blocks and tier 3 for anything that leaves the computer are exactly this design. A skill library (T9) and
   reflection (T8) must not become a path for page text to turn into stored instructions.
4. **Tier 4 stays unreachable** (sudo, deleting everything, disabling safety), and secrets never reach prompts,
   logs or memory.

## 5. What "general intelligence" cannot mean for this project

- Layla is not, and will not become, AGI. Its intelligence is borrowed from the model it calls (DeepSeek through
  OpenRouter tonight), and bounded by its perception of one X11 laptop with 7.4 GiB of memory. On DeepMind's scale
  the *system* is at best "Competent Narrow" for desktop control once measured; "General" would require learning
  arbitrary new tasks at skilled-human level, which no current desktop agent shows on long tasks (20.6% on OSWorld
  2.0).
- "Make it general" can honestly mean: (a) more goals handled without a hand-written capability, through planning
  over existing verified capabilities and saved skills; (b) longer tasks that survive restarts; (c) memory that
  improves with correction; (d) numbers that show it. It cannot mean writing and running new code unreviewed,
  acting without approval on consequential steps, or claiming a level the benchmark and Ahmad's live tests have not
  shown.
- Level claims are evidence-bound: until T6 and T12 report, the true statement stays "L2, toward L3, live checks
  MANUAL-PENDING".
