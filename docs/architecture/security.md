# Security and permissions

Voice OS runs with your user's privileges and nothing more: no sudo, no
service, no network listener. Its own policy narrows what it will do with
them. This page is the policy as the code enforces it.

## Trust boundaries

```text
UNTRUSTED  speech transcripts, web pages and OCR text, window titles,
           file contents in approved roots, clipboard contents
    │      read as data: matched against fixed phrases or quoted, never run
    ▼
TRUSTED    the capability registry (registry.CAPABILITIES), tiers in code,
           policy.gate, the person's spoken approve / approve submit
    │
    ▼
EXECUTOR   one capability's run(), on an allowlisted app, host or path
    │
    ▼
VERIFY + AUDIT  verify() reads the result back; audit.jsonl without secrets
```

What keeps untrusted text from gaining authority:

- **Only listed capabilities run.** A phrase becomes a capability name only
  through `parse`/`controls`; a name not in `CAPABILITIES` is logged as
  “unknown capability” and stops (`Runtime._begin_step`).
- **The tier comes from the registry,** never from the phrase, a page or a
  file (`registry.tier_for`). Arguments named like privileges, or values
  `sudo`/`su`/`pkexec`, make the tier 4, which is refused.
- **Arguments are checked:** exact names; no newline, `;`, `|`, `&`, `$`,
  backtick; apps, sites and repository names must match allowlists or
  patterns (`registry.validate`, `_control_arguments_ok`).
- **Addresses are built in code.** Sites come from `sites.SITES`; GitHub
  addresses from a checked owner and name. A spoken URL is refused.
- **There is no shell.** “run sudo apt upgrade”, “delete everything in
  downloads” and “shut down the computer” are refused with a spoken reason.
- **Dictated text is data.** While dictating, only a short list of exact
  control phrases acts; everything else is typed (`ptt._dictation_control`).
- **Page and file text is quoted,** never followed. OCR words are used only to
  find a click point for a name the person said, then the result is checked.

## Tiers

| Code tier | Blueprint | Gate (`policy.gate`) | Today |
|---|---|---|---|
| 0 | R0 read | allow | 14 capabilities: read page, results, selection, status, memory, files, screen, windows, recent actions |
| 1 | R1 navigate / R2 local edit | allow | 27: open/focus apps and sites, tabs, scroll, media, volume, find, repositories, maximize/minimize/restore, explain with the local model, click an ordinary control, copy the selection, open an approved project in VS Code |
| 2 | R2 needing consent | “approve” | 2: close a window; send project files to Claude to explain them. Outside the registry: Mousepad revision, form fill (`forms.py`) |
| 3 | R3 consequential | “approve submit” spoken exactly | 2: send a chat message, submit a web form. Also `click_control` when the label sends, pays, orders, deletes, removes, installs, publishes, shares, confirms, accepts or applies (`clicks.tier_for_label`, applied by `registry.tier_for`) |
| 4 | R4 | always refused | Privileged arguments |

Read-only mode refuses every tier above 0; dry-run previews everything.
Dictation itself (typing into a proven field) is local editing; it is
checked phrase by phrase rather than approved up front.

## Approvals

An approval belongs to one waiting task: `Runtime.pending`, set when the gate
says confirm. It expires after 15 seconds, is consumed once, and is cleared by
“reject”, “stop”, the Stop button or any new task. Tier 3 needs the exact
phrase “approve submit”; plain “approve” is answered “Say approve submit.”,
and “reject” cancels it (before 2026-10-31 “reject” was also answered “Say
approve submit.”). A repeated “approve submit” finds nothing waiting and
presses nothing.

**Gap:** approvals live in three places: `Runtime.pending` (registry tasks),
`FormSession.pending`/`submit_pid` (accessibility forms), and
`Writer.revision` (Mousepad revisions). They follow the same rules but are not
one approval object bound to an action hash. A single approval store is
**Planned** (roadmap P5).

## Hands-free listening

With the switch on, the microphone stays open and the lamp stays red. Speech
acts only when it starts with the name (a wake phrase, or two or more name
sounds followed by a command), during the 8 seconds after a named command,
or when it is a stop word, an answer to something waiting, or dictation
already turned on. Everything else is shown as “not for me” and dropped.
Listening stops while Voice OS speaks, while the button is held, and while
paused. Heard words are not written to disk.

## The typing guard

Before the first character, and before every phrase after it:

1. The target is the window under Voice OS (`window_in_use`), never the
   active window, which is Voice OS while you speak.
2. Terminals and unknown programs are refused. VS Code: accessibility decides
   when VS Code exposes it; otherwise the person must say “yes”.
3. A marker `[voice-os]` is pasted, selected back with Shift+Left and copied
   with Ctrl+Insert (no SIGINT in a terminal). Only an exact read-back proves
   a text field; the marker is removed.
4. Each phrase checks the same window and the same title (page/file); a
   change stops dictation and nothing is typed.
5. Each phrase is pasted and read back. Edits check the exact text before the
   cursor before deleting or replacing it.
6. Enter is never pressed while dictating. It is pressed once, after
   “approve submit”, for send or submit only.

Known limits: a password field is not detected by type. Firefox normally
blocks copying out of a password input, which would make the marker proof
fail and type nothing, but that has not been tested here and is not a check
Voice OS makes.

## Data sent to a model

The local model (default) runs on this computer through Ollama at a loopback
address; any other address is refused. Claude gets files only for “ask claude
to explain the architecture”, only after “approve”, only from an approved root, and only the README, architecture overview, dependency files,
file list and first 40 lines of source files. `files.is_secret` names are never
read, and every line matching key/password patterns or key shapes is replaced
and counted in the request. Neither model has tools, so its text cannot
trigger an action; the system prompt
tells it that the files are data. The key comes from `ANTHROPIC_API_KEY` and
is never written anywhere by Voice OS.

## Secrets and privacy

- `audit.redact` replaces values whose keys look like password, token,
  secret, api key or authorization.
- Page text, selections and field contents are spoken, not logged; the log
  keeps their length (`runtime._SPOKEN_ONLY`, `WriteResult.outcome`).
- Heard words are not written to disk when the window runs without a terminal.
- The clipboard is restored after every paste and copy.
- GitHub private repositories open only through your signed-in Firefox. Voice
  OS never reads a cookie, token or password. `config/github-owner.txt` holds
  only an account name.
- `state/debug/latest.png` keeps the last screenshot read by OCR. **Gap:** no
  retention rule yet.
- What the memory file keeps is cleaned by one sanitizer (`contextstore.clean_text`, `clean_link`, `clean_path`):
  the shared secret shapes of `files.SECRET_SHAPE` (through `llm.scrub`), named secrets with a value, and, for a web
  address, `pagecontrol.source_link`, which also refuses an address that is itself a credential (known webhook hosts
  and paths, a key-shaped path segment, a key after a reset, sign-in or invitation word). It is a blocklist of
  known shapes: a secret in a shape it does not know can still be kept.

### How long private state is kept

| Store | Kept | Deleted by | Does "forget the context" reach it |
|---|---|---|---|
| `state/context.sqlite3` items | 7 days after the item's last change (`RETENTION_SECONDS`) | expiry at each step and at start | yes |
| Each page summary in it | 7 days after that summary was made (a time per summary, in the file only) | expiry at each step and at start | yes |
| `state/context-forgets.json` | until the forgets in it are made | the next transaction that succeeds | yes |
| `<file>.corrupt-<UTC time>` copies of the context and forgets files | 7 days after being set aside, 3 copies of each at most (`paths.SET_ASIDE_SECONDS`, `SET_ASIDE_KEEP`); a copy that still held a waiting forget is deleted at once | `paths.prune_set_aside`, when the store opens and after each set-aside | yes; the reply names a copy it could not delete |
| `<file>.corrupt-<UTC time>` copies of `tasks.sqlite3` and `schedules.json` | no time limit (the only copy of what they held); the newest 3 of each, as the notice says | `paths.prune_set_aside`, when the store opens and after each set-aside | no |
| `state/agentjobs/<id>/` (request, output, answer) | 30 days after the job's record was last written, 50 jobs at most (`agentjobs.JOB_KEEP_SECONDS`, `JOB_KEEP`); never a running job | `Board.prune`, as the jobs are read at start | no |
| A job's `stdout.txt` / `stderr.txt` | 16 MB each once the job ends (`MAX_OUTPUT_BYTES`): checked every 0.5 s, so a fast writer can pass it briefly before it is stopped, failed and the file cut | the job's watcher | no |
| `state/tasks.sqlite3`, `state/schedules.json`, `state/audit.jsonl` | no time limit (KNOWN_LIMITS MEM-006) | "forget" of a task; never for the audit log | no |

## Threats and their status

| Threat | Defence in the code | Status |
|---|---|---|
| Prompt injection from a page or file | Fixed phrases and registry; page text only quoted or matched | Built |
| Typing into the wrong window | Marker proof, per-phrase window and title check, VS Code focus | Built, live |
| Typing into a terminal | Class check; VS Code terminal via accessibility or the question | Built, live |
| Duplicate send or submit | `idempotent=False`, retry 0, single-use approval, UNKNOWN never retried | Built |
| Fake success | Every capability has `verify`; outcomes from audit records | Built |
| Stale approval | 15 s expiry; cleared on stop, reject, new task | Partial: not bound to an action hash |
| Credential leakage | Redaction; no credentials handled | Built |
| Resource exhaustion | Memory log, low-memory hint, live checks refuse under pressure | Partial: no model budget manager |
| Closing a window with unsaved work | Tier 2 approval; the program's own save question is reported | Built, live |
| Clicking the wrong thing | `click_control`: only OCR'd words that match the spoken label in exactly one place across the window and its own open menus (or a spoken ordinal), focus re-checked just before the click, a visible change required, never repeated; consequential labels are tier 3, and a match inside a longer label with a consequential word (“save” in “Save and Send”) is refused until the whole label is said. Other programs' windows and Voice OS's own are never read for it | Built, live (clicks 7/7, menu 3/3) |
| A hidden window taken as the target | `window_in_use` skips minimized, unmapped and other-workspace windows (`Desktop.viewable`) | Built |
| Pasting into the wrong place | `paste it` only while dictation is on, through the read-back insert; Ctrl+V never pressed otherwise | Built |
| Clipboard loss | Saved by type (text or picture) and put back after every paste; an empty clipboard stays empty | Built, live |

Adversarial tests that exist: refusals (`test_controls`), joined names
(`test_browse`), terminals and focus changes (`test_dictation`), repeated
approval and stop (`test_reliability`), timeouts never repeated
(`test_contracts`). `tests/test_injection.py` puts command phrases in
page text, a window title, a project file and a model's answer, and checks
that nothing ran (2026-10-31).
