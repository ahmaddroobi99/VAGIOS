# Data flow

What moves between the parts for each workflow, and what is written to disk.

## One spoken command

```mermaid
sequenceDiagram
  actor Person
  participant Panel as panel.py
  participant ASR as stt.Transcriber
  participant Actor as ptt.Actor
  participant RT as runtime.Runtime
  participant Cap as Capability
  participant Log as audit.jsonl
  Person->>Panel: hold button, speak, release
  Panel->>ASR: audio (memory only)
  ASR-->>Panel: n-best readings (grammar), free text if needed
  Panel->>Actor: accept(text)
  Actor->>RT: command(text)
  RT->>RT: plan -> Task; tier from registry; policy.gate
  RT->>Cap: run(arguments) in a worker thread, with timeout
  Cap-->>RT: spoken reply
  RT->>Cap: verify(arguments, reply)
  RT->>Log: goal, capability, arguments, tier, approval, outcome, verified, evidence
  RT-->>Actor: reply
  Actor-->>Panel: reply
  Panel->>Person: window lines + Piper speech
```

Audio is never written to disk. The heard text is shown in the window and
kept in memory for “what did you hear”; it is not logged. When the window was
started without a terminal, ordinary output (which includes heard words) goes
to `/dev/null` and only errors and start/stop lines reach `state/logs/panel.log`.

## Recognition passes (`panel.decode_hold`)

| Mode | When | Passes |
|---|---|---|
| `commands` | Nothing being dictated | Grammar of listed phrases with n-best; a whole listed phrase within 1.0 of the best wins. Search topics come from a free pass. With no whole phrase, a free pass wins when it reads as a command or as several commands |
| `page` | A chat/doc page draft | Page grammar first; free speech otherwise |
| `free` | Dictation, add-on names | Free speech only |

## Dictation into a field

```mermaid
sequenceDiagram
  actor Person
  participant Actor as ptt.Actor
  participant Dict as FieldDictation
  participant Desk as desktop.py (X11)
  participant App as Firefox / editor / VS Code
  Person->>Actor: "start dictation"
  Actor->>Dict: start(window under Voice OS)
  Dict->>Dict: refuse terminal / other; VS Code: accessibility or ask yes/no
  Dict->>Desk: paste "[voice-os]", Shift+Left x11, Ctrl+Insert
  Desk->>App: keys
  Desk-->>Dict: copied text (clipboard saved and restored)
  Dict->>Dict: marker read back? character before it?
  Dict->>Desk: remove marker
  Person->>Actor: "hello world period"
  Actor->>Dict: insert
  Dict->>Dict: same window? same title? (VS Code: still the editor?)
  Dict->>Desk: paste "Hello world.", read back len+2, Right
  Dict-->>Actor: Wrote that. (verified)
```

Text sent to the app passes through the clipboard for one paste and the
clipboard is put back. Field contents read back for “read this field” are
spoken; the log stores only their length.

## Several commands in one hold

`agent.split_steps(text)` returns the steps or the text unchanged. Each step
goes back through `Actor.accept` as if spoken alone, so it is planned, gated,
run and verified by the normal path. After each step, the audit records it
wrote are classified (`contracts.result_from_records`); the run continues only
on `SUCCEEDED`. See [task-orchestration.md](task-orchestration.md).

## Browsing and GitHub

| Action | Reads | Writes to the app |
|---|---|---|
| Open a site | Window titles | `firefox --new-tab URL` for an allowlisted host |
| Navigate in place | Window titles | Ctrl+L, paste a code-built address, Enter in the address bar only |
| Read page / results | One window screenshot → Tesseract words (memory only, last image in `state/debug/latest.png`) | — |
| Find on page | Bottom 80 px strip OCR | Ctrl+F, the typed words, Escape |
| Read selection | Clipboard copy of the Firefox selection | Ctrl+Insert |
| My repository | `config/github-owner.txt`, titles, OCR of results | Address bar, one click on an OCR'd `owner/name` |

## What is stored

| Path | Contents | Not stored |
|---|---|---|
| `state/audit.jsonl` | One record per action step: time, task, goal, capability, arguments, tier, approval, outcome, verified, evidence, dry_run, read_only. Keys that look like secrets are redacted | Audio, heard text, page text, selection text, field contents (their length only) |
| `state/logs/panel.log` | Errors; `Voice OS started/stopped: reason` | Heard words |
| `state/logs/memory.log` | One line a minute: RSS, helpers, available, swap free | — |
| `state/settings.json` | Window settings (start-at-login answer) | — |
| `state/session.json` | Mousepad writing session for resume | — |
| `state/debug/latest.png`, `bottom.png` | Last OCR screenshot and find-bar strip | Older screenshots |
| `state/acceptance/*.jsonl` | Your verdicts and notes, each logged action's outcome, memory per step | Spoken text |
| `state/field-check/*` | Throwaway Firefox profile, scratch pages and files, check audits | — |
| `config/approved-roots.txt`, `config/github-owner.txt` | Readable project roots; the GitHub account “my” means | Tokens, passwords |

`state/` and `models/` are git-ignored.

**Gap:** `state/debug/latest.png` keeps the last screenshot of whatever window
was read, which may show private content. A retention rule is **Planned**.
