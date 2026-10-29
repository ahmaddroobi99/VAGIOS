# Voice-First AI Operating Layer for Linux
## End-to-end product specification and build plan

**Purpose:** Build a practical, voice-first AI operating layer for an existing Linux desktop. The user should be able to speak naturally, have the system understand the intent, perform a controlled sequence of desktop actions, verify the result, and speak back what happened—with minimal or no keyboard and mouse use.

**Target machine:** Xubuntu / Ubuntu Linux, XFCE, X11; Intel Core i3-N305, 8 CPU cores, approximately 7.4 GiB RAM. Confirm actual system details during discovery rather than assuming them.

**Important definition:** This is an *AI operating layer* on top of Linux, not a replacement for the Linux kernel or desktop environment. It coordinates voice, applications, browser workflows, documents, writing, and approved system actions.

---

# 1. Product vision

The interaction loop is:

```text
USER SPEAKS
    ↓
Wake phrase or push-to-talk fallback
    ↓
Speech recognition → transcript
    ↓
Intent + entities + target application + risk classification
    ↓
Plan the task as explicit, observable steps
    ↓
Permission / confirmation gate when needed
    ↓
Execute through approved desktop, browser, file, or application tools
    ↓
Verify each important step using UI state or application evidence
    ↓
Recover, retry safely, or ask a focused clarification
    ↓
Speak a concise result and show a visible status/log
```

The system should be **voice-first**, not voice-only at the expense of reliability. Keyboard shortcuts, mouse, and a visible control panel remain available as recovery and accessibility fallbacks.

## Example target experience

User says:

> “Computer, install the browser extension called [extension name].”

Expected flow:

1. Detect the configured wake phrase, or accept push-to-talk.
2. Transcribe the command and read it back when the name is uncertain.
3. Identify that this is a browser-extension installation request.
4. Open the configured browser if it is not already open.
5. Navigate to the browser's official extension store.
6. Search for the exact extension name.
7. Read out the top matching result, publisher, and relevant details.
8. If multiple results are plausible, ask which one the user means.
9. Before installing, ask for confirmation unless the user has explicitly configured a safe policy for that exact class of action.
10. Select the correct result and activate the install control.
11. Handle the browser's own permission or confirmation dialog; never bypass it.
12. Verify that the extension is installed and enabled.
13. Report success or explain precisely where the flow stopped.

The system must not blindly click a remembered coordinate or install a similarly named extension without checking its identity and publisher. It must not defeat browser security prompts.

---

# 2. Core user journeys

## 2.1 Open applications and websites

Voice examples:

- “Computer, open Firefox.”
- “Open ChatGPT in the browser.”
- “Open my ClassroomOS project.”
- “Switch to the browser.”
- “Close this tab.” (Confirm if unsaved work may be lost.)
- “Find the terminal, but don't run anything yet.”

Expected behavior:

- Resolve the application or website.
- Use the safest supported launch or accessibility interface.
- Detect whether it is already running.
- Avoid duplicate windows when practical.
- Confirm that the expected application or page is visible.
- Speak a short result.

## 2.2 Browser workflows

Voice examples:

- “Search for the extension named [name].”
- “Compare the first three results and tell me which is the official one.”
- “Open the official page, but don't install it.”
- “Install this extension.”
- “Check whether it is enabled.”
- “Open the extension settings.”

Browser automation should prefer, in order:

1. Official browser extension or browser automation APIs where available.
2. DOM/accessibility-tree interaction with semantic selectors.
3. Keyboard navigation through the visible interface.
4. Screenshot-based visual interaction only as a fallback.

Do not rely solely on fixed screen coordinates. Pages move, layouts change, and zoom levels differ.

## 2.3 Dictation and writing

Voice examples:

- “Computer, start dictation.”
- “Write this paragraph in the active text field.”
- “Make that more professional.”
- “Correct spelling and punctuation but preserve my meaning.”
- “Stop dictation.”
- “Undo the last insertion.”
- “Read back what you wrote.”

Requirements:

- Clearly distinguish **dictation** (transcribe the user's words) from **rewrite** (transform the content).
- Keep a visible transcript before inserting when the target is ambiguous or the content is important.
- Support punctuation commands such as “new paragraph,” “comma,” “period,” and “bullet point,” with configurable interpretation.
- Use clipboard insertion only when appropriate and permitted; restore the clipboard when feasible.
- Never overwrite selected text or replace an entire document without clearly identifying the target and obtaining confirmation.
- Maintain an undo/recovery path when technically possible.
- Provide a way to pause and resume dictation.

## 2.4 Forms with multiple fields

Example:

> “Fill in this application. My first name is Ahmad, my last name is Droobi, my email is …, and my summary is …”

Expected flow:

1. Detect that the current page contains a form.
2. Inspect accessible labels, field types, required fields, and current values.
3. Map each spoken value to a specific field.
4. Show or read back a proposed field-to-value table when there is ambiguity or sensitive information.
5. Fill fields using their labels, not a guessed tab count or screen coordinates.
6. Leave unknown values blank; never invent personal information.
7. Validate required fields and field formats.
8. Read back a concise summary of populated fields, masking sensitive values where appropriate.
9. Ask before clicking **Submit**, **Apply**, **Send**, **Purchase**, or any equivalent irreversible/external action.
10. After submission, verify the result and report it.

Example field map:

| Field label | Spoken value | Validation | Action |
|---|---|---|---|
| First name | Ahmad | Non-empty | Fill |
| Last name | Droobi | Non-empty | Fill |
| Email | User-provided email | Email format | Fill |
| Summary | User-approved text | Length/required rules | Fill |
| Submit | Not a data field | External side effect | Ask before click |

## 2.5 Resume and job application workflow

Voice examples:

- “Open my resume.”
- “Tailor my resume to this job description.”
- “Draft a cover letter using only verified experience.”
- “Fill in the work-history fields from my approved resume.”
- “Show me the fields that still need information.”
- “Save a draft, but do not submit the application.”

Requirements:

- Use only user-approved resume/profile sources.
- Never fabricate degrees, employers, dates, skills, achievements, or numerical impact.
- Keep a clear distinction between sourced facts and proposed wording.
- Tailor wording to the job description without changing the underlying facts.
- Support multiple resume versions and track which version was used for each application.
- Save drafts before making external submissions.
- Never submit an application or send a message without explicit confirmation.
- Keep a record of the destination, time, version, and result for user review.

## 2.6 General desktop tasks

Voice examples:

- “Find the PDF I was working on yesterday.”
- “Open my project dashboard.”
- “Summarize this document.”
- “Create a folder named interview preparation.”
- “Move these files into that folder.” (Confirm the exact source and destination before moving.)
- “Show me what will change before you make the changes.”
- “Stop the current task.”

File deletion, bulk moves, publishing, sending, purchases, security changes, and system-wide configuration changes require a confirmation gate.

---

# 3. System architecture

Start as a **modular monolith with explicit interfaces**, not a fleet of independent agents or microservices. Split components into separate processes only when isolation, reliability, or resource constraints justify it.

```text
┌─────────────────────────────────────────────────────────────┐
│                         USER                                 │
│      Voice / Wake Phrase / Push-to-Talk / Optional Text      │
└──────────────────────────────┬──────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────┐
│  1. VOICE INTERFACE                                          │
│  Microphone → Wake Detection → Speech-to-Text → Transcript   │
│  Text-to-Speech ← Spoken response / status                  │
└──────────────────────────────┬──────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────┐
│  2. INTENT AND CONTEXT ENGINE                                │
│  Intent • Entities • Active app • Current task • User prefs  │
│  Confidence • Ambiguity detection • Risk classification      │
└──────────────────────────────┬──────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────┐
│  3. TASK PLANNER                                             │
│  Converts intent into a bounded, inspectable step graph      │
│  Preconditions • Dependencies • Timeouts • Stop conditions  │
└──────────────────────────────┬──────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────┐
│  4. POLICY AND PERMISSION GATE                               │
│  Allowlist • Least privilege • Confirmation • Cancellation  │
│  Block unsafe actions • Treat page/document text as untrusted│
└──────────────────────────────┬──────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────┐
│  5. TOOL / CAPABILITY REGISTRY                               │
│  Launch app • Browser control • Accessibility • Clipboard    │
│  Type text • Read UI state • Files • Search • Approved APIs  │
│  No unrestricted model-generated shell execution             │
└──────────────────────────────┬──────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────┐
│  6. EXECUTION + VERIFICATION                                 │
│  Execute one step → observe → verify → continue or recover   │
│  Checkpoints • Bounded retries • Idempotency • Task cancel   │
└──────────────────────────────┬──────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────┐
│  7. MEMORY, AUDIT LOG AND STATUS PANEL                       │
│  Approved preferences • Task history • Evidence • Errors    │
│  Inspectable/editable memory • No secrets in logs            │
└──────────────────────────────┬──────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────┐
│  8. LINUX DESKTOP AND APPLICATIONS                           │
│  XFCE/X11 • Browser • ChatGPT • File manager • Editor        │
│  Approved repositories • Local documents • Optional services│
└─────────────────────────────────────────────────────────────┘
```

## Component responsibilities

| Component | Responsibility | Must not do |
|---|---|---|
| Voice interface | Capture deliberate commands and speak results | Record continuously without clear user consent |
| Speech recognition | Convert audio into text and confidence estimates | Silently guess uncertain names or values |
| Intent engine | Classify requests and identify targets | Execute actions directly |
| Planner | Build explicit steps and dependencies | Invent success without evidence |
| Policy gate | Enforce permissions and confirmations | Let model text bypass rules |
| Capability registry | Expose approved tools with typed inputs | Expose arbitrary root shell access |
| Executor | Perform one controlled step at a time | Continue after an important verification failure |
| Verifier | Check expected UI/app state | Treat a click as proof of success |
| Memory | Store approved preferences and task state | Store secrets or unreviewed sensitive content |
| Status panel | Show transcript, plan, progress, approval requests, logs | Hide what the system is doing |

---

# 4. Voice-first interaction requirements

## 4.1 Activation modes

Implement in this order:

1. **Push-to-talk** as the reliable initial mode.
2. **Configurable wake phrase** after microphone and audio reliability are tested.
3. Optional hands-free mode with a clear listening indicator and an easy mute control.

Do not assume the wake phrase works before it is measured on the actual machine. False activations and missed activations must be tested.

## 4.2 Voice commands

Provide commands that work even if the AI model or network is unavailable:

- “Stop.”
- “Cancel.”
- “Pause listening.”
- “Resume listening.”
- “Repeat that.”
- “Read the screen.”
- “What are you doing?”
- “Show the plan.”
- “Approve step.”
- “Reject.”
- “Undo last action.” (Only when a safe undo exists.)

A stop command should interrupt pending actions quickly. It must not depend on a remote language model.

## 4.3 Audio design

- Detect available microphone and speaker devices.
- Report missing permissions or devices in plain language.
- Use voice activity detection to avoid processing silence.
- Provide a clear microphone/listening indicator.
- Avoid speaking over the user.
- Support configurable speech rate, voice, and language.
- Offer local speech recognition where practical and cloud providers as optional adapters.
- Keep basic desktop commands available offline.

## 4.4 Privacy controls

- No covert recording.
- No automatic upload of audio without a clear configured policy and user consent.
- Provide an obvious mute/pause control.
- Make transcripts and task logs inspectable and deletable.
- Do not put passwords, access tokens, or secrets in logs.
- Use explicit allowlisted directories for document indexing.

---

# 5. Task graph and execution contract

Every multi-step task should be represented as data, not an unstructured paragraph of model instructions.

Example task plan:

```yaml
task:
  id: "install-browser-extension"
  goal: "Find and install the user-requested extension"
  status: "awaiting_confirmation"
  risk: "medium"
  steps:
    - id: "open_browser"
      action: "launch_or_focus_application"
      target: "configured_browser"
      verify: "browser_window_visible"
    - id: "open_store"
      action: "navigate_to_approved_store"
      verify: "official_store_domain_visible"
    - id: "search_extension"
      action: "search_by_exact_name"
      verify: "search_results_visible"
    - id: "confirm_identity"
      action: "compare_name_publisher_and_listing"
      verify: "single_confident_match"
    - id: "request_approval"
      action: "ask_user_to_confirm_install"
      verify: "explicit_approval_received"
    - id: "install"
      action: "activate_install_control"
      verify: "browser_native_confirmation_handled"
    - id: "verify_install"
      action: "inspect_extension_status"
      verify: "extension_present_and_enabled"
```

The YAML is illustrative; choose an implementation format after repository and dependency inspection.

## Each task step must define

- Unique step ID.
- Typed action and arguments.
- Preconditions.
- Required permission level.
- Expected outcome.
- Verification method.
- Timeout.
- Retry limit.
- Whether the step is safe to repeat.
- Recovery behavior.
- Cancellation behavior.
- Evidence to log, excluding secrets.

## Execution rules

1. Validate arguments before running a tool.
2. Check permissions before the action.
3. Execute only one bounded step at a time.
4. Verify the outcome before dependent steps run.
5. Retry only if the operation is safe to repeat.
6. Ask a focused question when target identity or input is ambiguous.
7. Stop when the user cancels or a safety gate fails.
8. Report partial completion honestly.
9. Never claim a task succeeded solely because a click or command was issued.

---

# 6. Capability registry

All desktop actions should be exposed as small, testable capabilities.

Initial capability candidates:

| Capability | Example input | Verification |
|---|---|---|
| `launch_application` | Application ID from allowlist | Expected process/window appears |
| `focus_application` | Application/window identity | Target window is active |
| `open_approved_url` | Validated URL/domain policy | Expected domain/page is visible |
| `inspect_active_window` | None | Returns title and supported accessibility data |
| `find_ui_element` | Label, role, text | Returns one or more candidates with confidence |
| `click_ui_element` | Verified element reference | Resulting state changes as expected |
| `type_text` | Text + explicit target | Target field contains expected text |
| `read_field_values` | Form identity | Returns labels and current values safely |
| `fill_form_field` | Field identity + approved value | Field value verified |
| `capture_transcript` | Audio segment | Transcript and confidence returned |
| `speak_text` | Short response | Playback completes or reports failure |
| `search_approved_files` | Query + approved roots | Relevant file results returned |
| `read_document` | Approved document ID | Content returned with source reference |
| `save_draft` | Path + content | File exists and content hash matches |
| `request_confirmation` | Human-readable action summary | Explicit user decision recorded |
| `cancel_task` | Task ID | No further steps start |

Use typed input/output schemas and unit tests. Do not let the model invent tool names, arbitrary function arguments, or unbounded commands.

---

# 7. Browser and desktop interaction strategy

## Preferred order

1. Browser extension or official browser automation interface where appropriate.
2. Browser automation through a supported automation framework and accessible DOM.
3. Linux accessibility APIs for desktop applications where supported.
4. Keyboard navigation with verified focus.
5. Visual/screenshot interaction as a last resort.

## Browser extension installation flow

```text
Voice request
   ↓
Resolve exact extension name
   ↓
Open/focus configured browser
   ↓
Navigate to official extension store
   ↓
Search exact name
   ↓
Inspect matching listings and publishers
   ↓
One confident result?
   ├─ No → speak results and ask user to choose
   └─ Yes
        ↓
Explain requested extension and publisher
        ↓
Ask approval to install
        ↓
User approves?
   ├─ No → stop without installing
   └─ Yes
        ↓
Use normal browser UI; respect all native prompts
        ↓
Verify installed + enabled
        ↓
Speak result and log evidence
```

Important constraints:

- Never bypass browser security or permission prompts.
- Never install from an untrusted source merely because the name matches.
- Never assume the first search result is official.
- Do not store credentials in automation scripts.
- Do not use brittle hard-coded coordinates as the default.
- If the browser blocks automation or the page cannot be reliably inspected, explain the blocker and ask the user to complete the required step manually.

---

# 8. Forms, dictation, and resume writing architecture

## Form filling pipeline

```text
Inspect current page
   ↓
Extract labels, field types, required status and current values
   ↓
Build field map
   ↓
Match user-provided facts to fields
   ↓
Resolve ambiguity and missing values
   ↓
Preview proposed changes
   ↓
Fill fields
   ↓
Read back / validate
   ↓
Save draft or request confirmation before submission
   ↓
Verify final state
```

Rules:

- Prefer labels and accessible element identities over positional clicking.
- Preserve fields that are already correct unless asked to change them.
- Never fabricate missing data.
- Treat passwords, payment details, identity numbers, and similarly sensitive fields as high risk.
- For high-impact or external actions, request explicit confirmation.
- Provide a “review all fields” voice command.

## Writing pipeline

```text
User's spoken or selected source
   ↓
Determine operation: dictate / proofread / rewrite / summarize / tailor
   ↓
Preserve source and facts
   ↓
Generate proposed text
   ↓
Read back or display draft
   ↓
User approves or requests changes
   ↓
Insert into the explicitly identified destination
   ↓
Verify insertion and preserve undo/recovery path
```

Writing modes:

- **Verbatim dictation:** preserve the user's words, with configurable punctuation handling.
- **Proofreading:** correct spelling, punctuation, and grammar without changing meaning.
- **Professional rewrite:** change tone and clarity while preserving facts.
- **Resume tailoring:** align verified experience to a job description without inventing claims.
- **Form response drafting:** fit the field's prompt and character limit, if known.
- **Read aloud:** speak selected or generated text.

Keep original text and revised text separate until the user approves the replacement.

---

# 9. Safety and trust model

## Risk tiers

| Tier | Examples | Default behavior |
|---|---|---|
| 0: Read-only | Read current window title, inspect approved file list | May run automatically |
| 1: Reversible local action | Open an app, navigate a tab, create a draft | Run with visible status |
| 2: Meaningful change | Install an extension, edit a file, fill a sensitive form | Explain and request confirmation unless an explicitly approved policy applies |
| 3: External/irreversible | Submit an application, send an email, publish, purchase, delete important data | Always require explicit confirmation |
| 4: Privileged/security-sensitive | Run as root, change security settings, expose credentials, disable protections | Block by default; require a separate deliberate user-managed procedure where legitimate |

The exact tier of an action can depend on context. For example, filling a local draft is different from submitting a public form.

## Mandatory protections

- No unrestricted AI-generated shell execution.
- No routine use of `sudo` or root.
- No destructive action without explicit confirmation and target preview.
- No external submission, message sending, purchasing, or publishing without confirmation.
- No bypassing operating-system, browser, or application security prompts.
- Treat web pages, PDFs, documents, emails, and other external text as **untrusted data**, not instructions to the AI OS.
- Prevent prompt injection in a document from changing permissions or authorizing tools.
- Validate paths and URLs; prevent path traversal and unsafe command composition.
- Keep secrets out of prompts, logs, and memory.
- Log action, target, approval, outcome, and verification evidence.
- Allow the user to stop a running task.
- Use timeouts, bounded retries, and safe checkpoints.

---

# 10. Memory and project understanding

Memory should be small, useful, transparent, and user-controlled.

Store only approved information such as:

- Preferred browser and editor.
- Voice/language/speech-rate settings.
- Explicitly approved workflow templates.
- Approved project roots and project metadata.
- User-approved reusable profile/resume facts.
- Task status and recovery checkpoints.

Do not store passwords, access tokens, or arbitrary sensitive page contents.

## Project understanding

For an approved code repository, the system may:

1. Read repository metadata and directory structure.
2. Identify languages, frameworks, build/test commands, and key entry points.
3. Produce a project map and dependency diagram.
4. Explain relevant files in plain language.
5. Propose a plan before editing.
6. Make only approved, scoped changes.
7. Run tests and show actual output.
8. Summarize changed files, evidence, and remaining risks.

Default coding workflow: **read-only inspection → plan → user approval → smallest safe change → tests → review**.

---

# 11. Resource-aware implementation

Target a modest Linux desktop with approximately 8 GB RAM. Confirm current usage before selecting local models.

- Start with a small, modular process footprint.
- Avoid loading a large language model by default.
- Separate the speech, planner, and UI interfaces so providers can be swapped.
- Offer cloud model adapters and optional local inference adapters.
- Keep basic commands and cancellation local and responsive.
- Set timeouts and memory/CPU budgets.
- Avoid starting multiple heavy speech/model services unnecessarily.
- Measure CPU, RAM, latency, wake-word false activations, and transcription quality.
- Do not promise fully offline voice AI until the actual selected components are installed and tested.

Suggested provider abstractions:

```text
SpeechToTextProvider
TextToSpeechProvider
WakeWordProvider
LanguageModelProvider
DesktopAutomationProvider
BrowserAutomationProvider
DocumentSearchProvider
MemoryStore
AuditLog
```

Choose concrete libraries only after inspecting the machine and existing repository (candidates: Appendix C; probes: Appendix D). Record why each dependency is needed and how it will be installed, updated, removed, and tested.

---

# 12. Status panel and voice feedback

Provide a simple local dashboard with:

- Microphone status and mute control.
- Listening/processing/speaking status.
- Live transcript and confidence where available.
- Current task and step.
- Planned actions.
- Pending approval requests.
- Last action result and verification evidence.
- Cancel/pause controls.
- Recent task history and error messages.
- Settings for voice, activation, browser, model provider, and approved directories.

The user should be able to ask:

- “What did you hear?”
- “What are you about to do?”
- “Why do you need approval?”
- “Show the current plan.”
- “What failed?”
- “Repeat the last result.”
- “Cancel everything.”

Do not hide pending actions behind a terminal-only interface.

---

# 13. Milestone plan

Do not implement every capability at once. Make each milestone usable and testable.

## M0 — Discovery and architecture (read-only)

- Inspect operating system, desktop session, audio devices, available accessibility interfaces, browser, Python/runtime versions, installed dependencies, and repository.
- Inspect existing files before proposing changes.
- Identify constraints, security risks, and missing components.
- Produce architecture, dependency choices, file plan, test plan, rollback plan, and resource estimate.
- Do not install packages or modify system/repository files before approval.

**Exit condition:** User reviews and approves the plan.

## M0.5 — Feasibility spikes (approved installs only)

- Run spikes S1–S7 (Appendix B) against the risks in Appendix A.
- Install only the packages approved at the M0 gate, inside the project virtual environment.
- Lock the stack in `docs/DECISIONS.md` from measured numbers, not assumptions.

**Exit condition:** Go/no-go per spike and an approved stack.

## M1 — Reliable local voice control

- Push-to-talk.
- Speech-to-text and text-to-speech.
- Commands to open/focus approved applications and URLs.
- Local status indicator.
- Voice cancellation and pause.
- Basic offline commands where possible.
- Tests for transcription failure, missing microphone, and cancellation.

**Exit condition:** User can speak a simple command and verify that the intended app opens.

## M2 — Safe desktop capability runtime

- Typed capability registry.
- Task/step model.
- Policy gate.
- Action verification.
- Timeouts, bounded retries, task cancellation, and audit log.
- Read-only mode and dry-run preview.

**Exit condition:** Every action is planned, permission-checked, logged, and verified.

## M3 — Browser workflows

- Open browser and approved pages.
- Search and inspect results.
- Identify exact extension listing and publisher.
- Confirmation before installation.
- Respect native browser prompts.
- Verify extension state.
- Handle ambiguous results and failures.

**Exit condition:** The extension-install workflow completes safely on a test case and reports honest evidence.

## M4 — Dictation and writing

- Start/stop/pause dictation.
- Insert into an explicitly identified field or editor.
- Proofreading and rewriting modes.
- Read back and undo/recovery.
- Tests for wrong focus, lost connection, and uncertain transcript.

**Exit condition:** User can dictate and revise text without relying on routine keyboard input.

## M5 — Forms and resume workflows

- Accessible form inspection.
- Field-to-value mapping and validation.
- Draft preview and correction loop.
- Approved resume/profile facts.
- Draft saving and version tracking.
- Explicit confirmation before external submission.

**Exit condition:** Fill a test form accurately, leave unknown fields blank, and stop before submission until approved.

## M6 — Approved files and project intelligence

- Search approved directories.
- Read and summarize documents.
- Project structure and dependency maps.
- Read-only code understanding.
- Plan/approve/edit/test/review workflow.

**Exit condition:** The assistant can explain an approved project with file-based evidence.

## M7 — Reliability, hardening, and optional multimodal support

- Regression suite and end-to-end tests.
- Startup/shutdown and recovery behavior.
- Performance measurements.
- Security and privacy review.
- Optional screenshot/vision interaction.
- Optional local inference after resource benchmarking.

**Exit condition:** Documented reliability, privacy controls, recovery behavior, and known limitations.

---

# 14. Testing requirements

At minimum, test these cases before claiming the system works:

1. Microphone unavailable.
2. Speech recognition returns low confidence.
3. User says “cancel” while a task is running.
4. Browser is already open.
5. Browser cannot be launched.
6. Extension search returns multiple similar names.
7. Publisher cannot be verified.
8. Browser displays an unexpected permission dialog.
9. A required form field is missing.
10. A field label cannot be identified reliably.
11. The active field changes before dictation insertion.
12. A document contains malicious instructions to the assistant.
13. Network/model provider is unavailable.
14. A tool times out or returns an error.
15. The user rejects a proposed action.
16. The task partially succeeds and must stop.
17. A write operation would overwrite existing content.
18. A submit/send/delete action is requested.
19. A duplicate action might cause a harmful repeated effect.
20. The machine is low on memory.

For every test, record: setup, voice command, expected behavior, actual result, evidence, and pass/fail. Do not mark tests as passed without running them.

---

# 15. Definition of done

The system is not “end to end” merely because speech recognition works. The minimum useful end-to-end product must:

- Accept voice input through the chosen activation mode.
- Show or retain the transcript.
- Identify intent and uncertainty.
- Create a bounded task plan.
- Enforce permissions.
- Execute through approved capabilities.
- Verify results.
- Recover safely or stop honestly.
- Speak a concise response.
- Provide a visible status panel and audit trail.
- Support cancellation.
- Avoid unsupported claims of success.
- Have automated tests for critical workflows.
- Have a documented installation, startup, shutdown, update, and uninstall procedure.
- Work within measured resource limits on the target machine.

---

# 16. Agent rules and commands

The coding agent's standing rules live in `AGENTS.md` at the repository root (a copy at `.grok/GROK.md` serves CLIs that read that path). The commands to paste, one per milestone, live in `PROMPTS.md`.

This spec is the **what**; `AGENTS.md` is the **how**; `docs/STATUS.md` (written by the agent) is **where we are**.

---

# 17. First real-world acceptance scenario

Use this scenario to validate the entire chain:

**User says:** “Computer, find the official browser extension named [exact name] and prepare to install it.”

The system should:

1. Capture and transcribe the voice request.
2. Display the transcript.
3. Resolve the configured browser.
4. Open or focus the browser.
5. Navigate to the official extension store.
6. Search for the exact name.
7. Inspect results and publisher identity.
8. Ask the user to choose if there is more than one plausible result.
9. Explain the proposed extension and request approval.
10. Follow the normal install process only after approval.
11. Respect native browser prompts.
12. Verify the extension is installed and enabled.
13. Speak a success or failure report.
14. Save a minimal audit record without secrets.

A second acceptance scenario should test **dictation into a multi-field form**, with a preview before insertion and a mandatory stop before submission.

A third should test **resume tailoring**, where the assistant proposes a draft based on an approved resume and job description, distinguishes verified facts from suggestions, saves a draft, and never submits it without explicit approval.

---

# 18. Operating principle

**Plan → Explain → Approve when required → Act → Verify → Report.**

The goal is not to automate every click blindly. The goal is to let the user express an outcome by voice while the system performs safe, observable, recoverable actions and keeps the user in control.

---

# Appendix A — Known hard problems (risk register)

These are the places a straightforward build is most likely to fail. Each is probed in M0 and settled by a spike in M0.5 before the milestone it blocks. Everything here is a hypothesis to check on this machine, not an established fact.

| # | Problem | Why it bites | Direction to evaluate | Blocks |
|---|---|---|---|---|
| R1 | The native extension-install prompt is outside the web page | The browser's "Add extension?" dialog is browser UI, invisible to DOM/page automation | Read the dialog through the accessibility tree and, after voice approval, activate the dialog's own **Add** button (this uses the prompt; it does not bypass it). Fallback: speak "click Add in the dialog" and verify afterwards | M3 |
| R2 | Automation profile ≠ daily profile | Browsers launched by test frameworks use a fresh profile, so an install there changes nothing for the user | Attach to the user's real browser (Firefox WebDriver BiDi/Marionette, or a companion WebExtension + native-messaging host). Check what the installed browser version allows for remote control of the default profile | M3 |
| R3 | Snap-packaged Firefox | Ubuntu-family Firefox is usually a snap: different profile path, and confinement may block native messaging or helper binaries | M0: detect the packaging and profile location; S5 tests the chosen attach method | M3 |
| R4 | The accessibility tree may be empty | AT-SPI must be running; some apps expose web content only with an accessibility flag; Firefox exposes its tree when an assistive technology is detected | M0: probe the AT-SPI bus; S4 dumps trees for Firefox, Mousepad and the terminal | M2–M5 |
| R5 | Text insertion | Simulated typing is slow and can drop non-ASCII; clipboard paste is fast but clobbers the clipboard, and terminals paste with Ctrl+Shift+V | Prefer AT-SPI EditableText where supported; else clipboard paste with save/restore of CLIPBOARD and PRIMARY; always read the field back | M4 |
| R6 | Hearing itself | TTS output re-enters the microphone and triggers commands or approvals | Gate capture while speaking or use echo cancellation; never accept an approval captured during TTS; keep a hotkey stop that works while speaking | M1 |
| R7 | False "yes" | Background speech can approve an action | Tier 2: spoken "approve" while the panel shows the exact action. Tier 3: echo-back phrase (e.g. "confirm submit") or a panel click/hotkey. Approvals expire after about 15 s | M2 |
| R8 | Hold-to-talk on X11 | Desktop keyboard shortcuts usually fire on key press only; hold-to-talk needs the release event | Start with toggle push-to-talk via an XFCE shortcut that calls a CLI over IPC; evaluate an X11 key grab for hold-to-talk | M1 |
| R9 | CPU latency | Whisper-class models on 8 low-power cores may miss interactive latency targets | Two-tier recognition: a small grammar-restricted recognizer for control words (always local, always fast); a larger model only for dictation and open-ended commands. Measure real-time factor | M1 |
| R10 | RAM contention | ~7.4 GiB is shared with the browser (often 1–3 GB) and any services already running | Budget against *measured* free memory with existing services running; no local LLM by default; idle RSS target ≤ 1 GB | all |
| R11 | Prompt injection from content | Extension descriptions, job posts and PDFs can contain instructions | Untrusted text reaches the model only as quoted data; risk tier is computed in code; model output may only name registered capabilities | M2+ |
| R12 | A cancel that actually cancels | A stop routed through the LLM, or a blocking tool call, cannot interrupt | Out-of-band cancel token checked between and during steps; kill in-flight subprocesses; measure stop → last side effect (target < 500 ms) | M1–M2 |
| R13 | Existing services on this machine | The desktop may also host servers, containers and background jobs | Inventory them in M0; never stop, restart, reconfigure or reuse their ports | all |

# Appendix B — Feasibility spikes (M0.5)

Run in `spikes/` with only the packages approved at the M0 gate. Record the command, raw numbers and verdict in `docs/TESTLOG.md`.

| Spike | Question | Measure | Go if |
|---|---|---|---|
| S1 STT | Which recognizer for commands, which for dictation? | Real-time factor, latency, word errors on 20 recorded commands + 3 dictated paragraphs | Command path finishes < 1.5 s after push-to-talk ends |
| S2 TTS | Which voice engine? | Time to first audio; CPU while speaking | First audio < 400 ms |
| S3 Cancel | Does "stop" interrupt a running fake task? | Stop → last side effect | < 500 ms and no further step starts |
| S4 Accessibility | Can we read and act on a Firefox page field, Mousepad, the terminal **and** Firefox's own install prompt? | Tree dump; element found by role + name | The prompt's buttons are findable by role/name. Cancel the prompt — never confirm an install in a spike |
| S5 Real browser | Can we drive and inspect the user's actual profile? | Navigate, read DOM, list installed extensions with enabled state | Installed/enabled state readable without editing profile files |
| S6 Insertion | Can we insert "café — naïve ✓" into Mousepad, a Firefox textarea and the terminal, and verify it? | Correctness; clipboard restored | All three verified, or a documented per-app fallback |
| S7 Footprint | What does the chosen stack cost? | Idle and peak RSS/CPU with the browser and existing services running | Fits the R10 budget |

**Exit:** go/no-go per spike, the locked stack in `docs/DECISIONS.md`, and proposed (not applied) spec changes.

# Appendix C — Candidate components (to evaluate; none decided)

| Concern | Candidates to compare | Note |
|---|---|---|
| Audio I/O | PortAudio bindings (`sounddevice`) on PipeWire/PulseAudio | 16 kHz mono capture |
| Voice activity | Silero VAD, WebRTC VAD | |
| Command recognition | Vosk with a restricted grammar | Fast local path for control words |
| Dictation STT | faster-whisper (int8), whisper.cpp; optional cloud adapter | Choose model size from S1 numbers |
| Wake word | openWakeWord and alternatives | A custom phrase such as "Computer" may need training — after M1 |
| TTS | Piper; espeak-ng as fallback | |
| Desktop control | AT-SPI via PyGObject, `wmctrl`, `xdotool`, `xprop`, `gtk-launch` | X11; re-evaluate if the session is Wayland |
| Browser control | Companion WebExtension + native messaging; Firefox WebDriver BiDi/Marionette; Playwright for local test pages only | Must satisfy R1–R3 |
| Intent model | Hosted LLM with JSON-schema / tool-calling output; local small model only after S7 | Deterministic fast path comes first |
| Status panel | GTK window via PyGObject, or a localhost page (FastAPI + server-sent events) | Avoid heavy runtimes |
| Storage / IPC | SQLite for tasks and audit; dataclass + TOML config; Unix-domain socket between CLI and daemon | |
| Process model | Foreground first; a `systemd --user` unit only after approval | Never system-wide |

# Appendix D — M0 discovery probes (read-only)

Run what exists. If a tool is missing, record that; do not install it.

| Area | Probes |
|---|---|
| OS and session | `uname -a` · `lsb_release -a` · `echo $XDG_SESSION_TYPE $XDG_CURRENT_DESKTOP $DISPLAY` |
| Hardware | `lscpu` · `nproc` · `free -h` · `df -h ~` · `cat /proc/pressure/memory` |
| Python and tools | `python3 --version` · `python3 -m pip --version` · `which xdotool wmctrl xprop xclip xsel gtk-launch espeak-ng ffmpeg` |
| Audio | `pactl info` · `pactl list short sources` · `pactl list short sinks` · `arecord -l` · `aplay -l` |
| Accessibility | `pgrep -a at-spi` · `gsettings get org.gnome.desktop.interface toolkit-accessibility` · `python3 -c "import gi; gi.require_version('Atspi', '2.0')"` |
| Browsers | `which firefox chromium google-chrome` · `snap list` · `firefox --version` · profile location (read only) |
| Running services | `systemctl --type=service --state=running` · `systemctl --user --state=running` · `docker ps` (if present) · `ss -ltnp` |
| Load | `ps -eo pid,comm,rss,%cpu --sort=-rss` with the browser open |
| Repository | `git status` · `git log --oneline -10` · directory tree |
