# Decisions

Append only. The stack is not locked. Locking waits on M0.5 measurements.

## 2026-10-28 — Adopt the kit as the governing spec

- **Decision:** `docs/SPEC.md` is the product, `AGENTS.md` (and the identical `.grok/GROK.md`) is the process, and work proceeds one milestone at a time.
- **Alternatives:** Keep building on the prototype with no milestone gates. Rewrite the repo from an empty tree and delete the prototype.
- **Reason:** You asked to extract and apply the kit. The kit’s own rule is to stop at M0 until you approve.
- **Evidence:** Files match the zip (`cmp` of `AGENTS.md` and `.grok/GROK.md` was identical before the copy).

## 2026-10-28 — Keep the prototype, do not call it the stack

- **Decision:** `src/voice_os/` stays. New milestones wrap or replace pieces only when a spike says so. Nothing in it is a locked dependency.
- **Alternatives:** Delete it before M1. Treat the throwaway-profile install and the GTK dictation run as M3 and M4 already accepted.
- **Reason:** The prototype has no confirmation gate, no visible status panel, and no cancel token. SPEC §9 and §12 require those. The mic path has not been scored on a real utterance.
- **Evidence:** `docs/ENV.md` and `docs/TESTLOG.md`. Unit tests cover parsing and session logic, not the mic or the daily browser.

## 2026-10-28 — Do not touch ClassroomOS or the daily Firefox profile

- **Decision:** Voice OS must not bind ports 3001, 8001, or 5432, and must not restart Docker, containerd, or the running Firefox. Automated browser work stays on a throwaway profile until S5 says the daily profile can be inspected safely.
- **Alternatives:** Attach Marionette to the running snap now. Install extensions into `fygc09xh.default` during spikes.
- **Reason:** Those services were already up. SPEC R13 forbids stopping or reusing them. The daily profile is the user’s browser.
- **Evidence:** `docker ps` and `ss -ltnp` in `docs/ENV.md`. Firefox pid 301690 was still the daily process after the probes.

## 2026-10-28 — M0 gate approved with the recommended choices

- **Decision:** Your reply was `approve`, taken as every recommended option. No apt or pip installs. Keep `src/voice_os/`. Browser spikes use a throwaway profile. M1, when it starts, is push-to-talk first. Extension install is tier 2 (speak the name, wait for “approve”, then the browser’s own button). The C920 stays muted until you unmute it.
- **Alternatives:** The other letters on the M0 gate (install Whisper now, drive the daily profile, always-on mic, one-sentence install).
- **Reason:** The gate said the recommendation was the default if you approved without picking letters.
- **Evidence:** The C920 was still muted at the start of M0.5 (`wpctl get-volume @DEFAULT_SOURCE@` → `0.78 [MUTED]`). It was not unmuted.

## 2026-10-28 — Proposed stack from M0.5 (not started in code)

- **Decision, proposed:** Lock these for M1 and do not apply them until you approve this gate.
  - Command recognition: `models/vosk-model-small-en-us-0.15`.
  - Speech out: `espeak`, already installed. `spd-say` also speaks.
  - Cancel: signal the worker process group. No further step runs.
  - GTK text: clipboard paste, then read back. The terminal paste key is Ctrl+Shift+V.
  - Snap Firefox pages: window-relative click. The install prompt is a separate window and needs a screen click. AT-SPI does not list Firefox.
  - Daily profile: read `extensions.json` only. Do not navigate it.
- **Alternatives:** Keep the 205 MB Vosk model for commands. Require AT-SPI role/name before any Firefox click. Attach Marionette to the running Firefox.
- **Reason:** The small model finished every timed command in under 1.5 s (0.30–0.86 s) at about 166 MB. The large model took 2.67–6.85 s (median 3.80 s) and peaked at 552 MB. espeak produced audio in 5 ms. Cancel died in 3.4 ms with no later effect. The prompt’s Cancel control closed the dialog only with an absolute click, and uBlock Origin was not installed.
- **Evidence:** `docs/TESTLOG.md` entries for S1–S7.
- **Not locked:** Word error on a real voice. The microphone was muted, and espeak is not that test.

## 2026-10-28 — Spec changes proposed, not applied

- **Proposal:** Appendix B S4 should accept an X11 install prompt whose Cancel control is clicked without installing, when Firefox is absent from AT-SPI.
- **Proposal:** On this CPU the command recognizer is the small Vosk model. The 205 MB model misses the 1.5 s budget.
- **Proposal:** Snap Firefox fixtures use a `file://` URL under the home directory. `/tmp` loads as “Problem loading page.”
- **Alternatives:** Leave the spec text unchanged and record the exceptions only here.
- **Reason:** The measured behavior disagrees with those three sentences. The spec files were not edited.

## 2026-10-28 — M1 stack approved and built

- **Decision:** The reply `approved` locks the M0.5 recommendation. M1 uses `models/vosk-model-small-en-us-0.15`, espeak, and push-to-talk in the Voice OS window. The microphone is off until the button or Space is held. Cancel signals the worker process group and does not take another step. Mousepad may be launched. A terminal is launched with `--disable-server` and the title “Voice OS terminal”, so it is not the user’s terminal. Firefox is focused only when it is already open, and M1 did not focus the daily window. Human word error is not locked.
- **Alternatives:** Wait for 20 scored human commands before writing M1. Keep the 205 MB model for commands. Leave the microphone open.
- **Reason:** The small model finished commands in 0.30–0.86 s. espeak is already installed. The user approved that stack.
- **Evidence:** `docs/TESTLOG.md` M1 entries. After the work, `wpctl get-volume @DEFAULT_SOURCE@` was still `0.78 [MUTED]`. Firefox pid 301690 still had the stage-desk command line. This machine’s xdotool has no `getwindowclassname`, so focus is checked by the active window id. `docs/SPEC.md` was not edited.

## 2026-10-28 — M2 runtime approved and built

- **Decision:** The reply `approve` starts M2. Open, focus, and reading the active window go through a typed registry. The tier is computed in code from the capability and the arguments. Tier 0 and 1 run with a visible plan. Tier 2 waits up to 15 seconds for the word approve. Tier 3 waits for “approve submit”. Tier 4 and any unknown tool name are refused. The audit is JSON lines in `state/audit.jsonl`, not SQLite. Dry-run and read-only are flags. The prototype extension command is unchanged until M3.
- **Alternatives:** Add SQLite for the log. Treat a bare “yes” as approval. Put extension installation behind the gate in this milestone and click the browser now.
- **Reason:** No new packages. A spoken “yes” is the false-approval risk in SPEC R7. Extension installation is the M3 workflow, and it still has to use the browser’s own button.
- **Evidence:** `docs/TESTLOG.md` M2 entries. After the live open, Firefox pid 301690 still had the stage-desk command line, and `wpctl get-volume @DEFAULT_SOURCE@` was `0.78 [MUTED]`. `docs/SPEC.md` was not edited.

## 2026-10-28 — M3 extension install approved and built

- **Decision:** The reply `approved` starts M3 with both recommended choices. An extension is installed only into a throwaway profile under `state/`, and only after the spoken word approve. The approval sentence names the exact extension and its publisher. `yes` is not approval. The browser’s own Add button is clicked. The daily profile path and pid 301690 are refused. A longer name that only starts with the request, such as uBlock Origin Lite, is not selected.
- **Alternatives:** Keep the one-sentence install on `./voice-os listen`. Use the daily Firefox window for the test.
- **Reason:** The install changes the browser. The listing has to be the one the person named, and the browser has to show its own Add button. The first prompt click used a zero window origin and landed on the page, so the click now uses the window position from xdotool. Search still runs, and the download opens the exact addons.mozilla.org page from the match instead of clicking a result that can be the publisher link.
- **Evidence:** `docs/TESTLOG.md` M3 entries. `state/firefox-m3-proof/extensions.json` has `uBlock0@raymondhill.net` with `userDisabled` false and `appDisabled` false. The audit line at `2026-10-28T18:59:42Z` is `verified true`. Firefox pid 301690 still had the stage-desk command line, and `wpctl get-volume @DEFAULT_SOURCE@` was `0.78 [MUTED]`. `docs/SPEC.md` was not edited.

## 2026-10-28 — M4 dictation approved and built

- **Decision:** The reply `approved` starts M4 with both recommended choices. The push-to-talk actor inserts into Mousepad and reads that buffer back. Proofreading stays out. The microphone stays muted. “start writing” arms drafting only when the active window is a real Mousepad. “write” inserts one phrase. Later holds insert until “stop writing”. “pause writing” pauses inserts only. The actor refuses pid 301690, pid 275136, a stage-desk command line, a tiny placeholder, and a window that is gone. Keys are sent only after the active window id is that Mousepad.
- **Alternatives:** Leave writing on the listen-mode path, which types after activating a window and does not check the active id again. Add proofreading in this milestone. Unmute the C920.
- **Reason:** The listen-mode typer can hit the terminal or Firefox if focus moves. The first read-back used Ctrl+C and missed the buffer, so the next paste went in at the front. Read-back now uses Mousepad’s accessibility text, and the clipboard copy remains the fallback when that tree is missing. The dictated characters are not put through the argument checker, because a newline or a semicolon would be rejected there. The audit stores the character count.
- **Evidence:** `docs/TESTLOG.md` M4 entries. The passing read-back was “Hello. And goodbye”. The audit line at `2026-10-28T19:28:57Z` is `verified true`, evidence `accessibility`. Firefox pid 301690 still had the stage-desk command line, and `wpctl get-volume @DEFAULT_SOURCE@` was `0.78 [MUTED]`. `docs/SPEC.md` was not edited.

## 2026-10-28 — M5 forms approved and built

- **Decision:** The reply `1. B` `2. any` starts M5. The test form is `tests/fixtures/form_gtk.py`, a local GTK window, not Firefox. The actor inspects the focused window’s process, maps values by accessible name, speaks a preview, and writes with `setTextContents` only after the spoken word approve. Password fields stay blank. Unknown fields stay blank. Facts come from the spoken sentence or from an optional `state/profile.json`. No profile file was created. `yes` does not fill. `submit` asks for `approve submit` and does not click. The live proof did not say `approve submit`. The microphone was not used. `any` was not taken as permission to change the source.
- **Alternatives:** Fill a Firefox page. Treat `STATE_ACTIVE` as proof of focus. Invent a name or an email. Press Submit after the fill. Mute or unmute the source from this session.
- **Reason:** Snap Firefox is not on the accessibility bus. `STATE_ACTIVE` missed the focused form on pid 448538, so inspection uses the focused X window’s pid. Submission is tier 3. A password is not written from speech or from a profile key.
- **Evidence:** `docs/TESTLOG.md` M5 entries. Form pid 449110 left summary and password empty and `submitted` false. The fill audit line at `2026-10-28T19:51:41Z` is `verified true`, evidence `values matched`. The submit line at that time is `verified false`, evidence `not clicked`. 101 tests passed in 1.712 s. Pid 301690 is gone and was not restarted. Terminal pid 275136 is still running. `docs/SPEC.md` was not edited. The default source is the built-in stereo microphone at volume 1.50 and is not muted. The C920 is not that source. This session did not change the volume.

## 2026-10-28 — M6 approved-file reads built

- **Decision:** The reply `approve` starts M6. That is the continuation word in `PROMPTS.md`. The microphone choice stays the recommended one: leave the source. Search, read, explain, and plan use only the roots in `config/approved-roots.txt`. The default root is this repository, named `voice-os`. The capability argument is `project`, because the key `root` is already privileged and would force tier 4. These reads are tier 0. Dry-run does not quote file text. A path with `..`, an absolute path, a symlink that leaves the root, and anything under `state/` or `models/` is refused. Secret-looking names are refused. File text is quoted and is not a command. An edit request is refused. A plan speaks and does not write.
- **Alternatives:** Treat `approve` as “stop” and do not start M6. Scan the home directory. Send file text to a model. Add an editor in this milestone.
- **Reason:** The M6 focus line is read-only understanding of one named repository. The allowlist is the config file. A privileged argument name must not be reused for a project name.
- **Evidence:** `docs/TESTLOG.md` M6 entries. 118 tests passed in 1.781 s. Explain cited `src/voice_os/__main__.py` and `requirements.txt`. Search listed paths. The traversal was refused. The command process peaked at 16928 KB RSS. `wpctl get-volume @DEFAULT_SOURCE@` was `Volume: 1.50` with no mute flag. Firefox pid 465250 and terminal pid 275136 were not touched. `docs/SPEC.md` was not edited.

## 2026-10-28 — Skip a silent microphone

- **Decision:** The push-to-talk window uses the first ranked capture device that is not silent. On this machine that is the laptop DMIC, `plughw:0,6`. The C920 stays muted. A webcam that returns energy is still preferred.
- **Alternatives:** Unmute the C920. Keep recording the muted webcam.
- **Reason:** Nine holds produced empty transcripts. `arecord` on the C920 was exact zeros. The laptop listing uses empty brackets, so those microphones were not in the list. The laptop DMIC measured RMS 490.
- **Evidence:** `docs/TESTLOG.md` entries for the silent holds and the device choice. 119 tests passed in 1.808 s. `pick_device()` returned `('plughw:0,6', 'sof-hda-dsp DMIC')`. The volume control was not changed.

## 2026-10-28 — Spoken open phrases accept a lead-in

- **Decision:** “open”, “focus”, “show”, and “switch to” still name an allowlisted app when polite words come first. A phrase whose only remaining words are an allowlisted name also opens it. `mozilla firefox` is Firefox. `vscode` and `visual studio code` focus Visual Studio Code, or start `code` when that window is absent. Firefox still does not launch. “do not open firefox” does not open it.
- **Alternatives:** Require the verb to be the first word. Start the daily Firefox when it is closed. Treat every sentence that mentions Firefox as an open command.
- **Reason:** The laptop microphone heard “hey i can you open mozilla firefox” and “oh been mozilla firefox”, and both were answered “I did not catch that.”
- **Evidence:** `docs/TESTLOG.md`. 120 tests passed. The same two phrases then said “Firefox is not open.” “can you open visual studio code” said “Visual Studio Code is open.” and the active window was “Welcome - OS - Visual Studio Code.”

## 2026-10-28 — Bias the command recognizer and accept “fire folks”

- **Decision:** While not dictating, the push-to-talk window gives the small model a grammar of the command phrases plus `[unk]`. `fire folks` and `fire fox` mean Firefox. A transcript that is only `[unk]` is treated as silence. The grammar change is local and is not in the 45 commits that were pushed.
- **Alternatives:** Leave recognition unconstrained. Force a command even when the speech matches none of the phrases.
- **Reason:** A live hold heard “open fire folks” for Firefox. espeak audio of an unrelated sentence stayed `[unk]` under the grammar, and “open firefox”, “explain this project”, and “open visual studio code” still came back as those phrases.
- **Evidence:** `docs/TESTLOG.md`. 120 tests passed. The small model accepted the grammar. `vscode` and `readme` are not in its vocabulary, so those exact words are ignored inside a grammar phrase. “visual studio code” is in the vocabulary.

## 2026-10-28 — Status questions from the spec

- **Decision:** The push-to-talk window answers “what did you hear”, “what are you about to do”, “why do you need approval”, “what failed”, “show the current plan”, “repeat the last result”, and “cancel everything”. The window shows the transcript. These questions do not launch an application. M7 has not started.
- **Alternatives:** Start the reliability matrix and screenshot support. Leave the questions as “I did not catch that.”
- **Reason:** You asked for the other features. SPEC §12 lists these questions. Proofreading and a model download stay out.
- **Evidence:** `docs/TESTLOG.md`. 121 tests passed.

## 2026-10-28 — Safe undo and the same answers when typed

- **Decision:** “undo last action” scratches the last dictated phrase, and only that. An open, a focus, a file read, and a step waiting for approval are not undone. The window shows the plan, a waiting approval, and the last reply. `./voice-os run` uses the same actor as the window. Each typed run is a new process.
- **Alternatives:** Undo the last open by closing the window. Leave `./voice-os run` on the older engine sentence. Start M7.
- **Reason:** SPEC §4.2 asks for undo only when a safe undo exists. SPEC §12 asks for the plan and the pending approval on the panel. A typed check of the status questions was still speaking the generic help sentence.
- **Evidence:** `docs/TESTLOG.md`. 122 tests passed. The four typed phrases returned the actor sentences. No application was launched for those phrases.

## 2026-10-28 — One-step open for five pages

- **Decision:** “open grok”, and the spoken stand-in “open rock”, opens https://grok.com/ in Firefox. The same one-step open covers Claude, ChatGPT, Google Docs, and Colab. “search the web for …” opens that query on DuckDuckGo. The address is chosen in code from that list. “open firefox” still does not start Firefox. Dictation on one of those pages pastes text and never presses Enter. Extension download still waits for approve and still uses the throwaway profile.
- **Alternatives:** Open any spoken URL. Start a blank Firefox for “open firefox”. Press Enter so a chat sends in the same step. Install marketplace extensions into the daily profile.
- **Reason:** You asked for one step from “open grok” and the same for Docs, Colab, ChatGPT, and Claude, then dictation on the page. The small model has no word for grok, chatgpt, or colab. Enter on those pages would send a chat or run a Colab cell.
- **Evidence:** `docs/TESTLOG.md`. 128 tests passed. The dry-run phrases did not change Firefox pid 50958.

## 2026-10-28 — Clearer window and a larger page list

- **Decision:** The window shows the phrases it can hear, the next step, and a reply when listening is paused. “what can I say” speaks that list. GitHub, YouTube, Gmail, Wikipedia, Google Maps, Google Calendar, and Google Drive join the same one-step allowlist. Enter is still not pressed on a page.
- **Alternatives:** Leave a paused hold silent. Open any spoken site. Hide the phrase list.
- **Reason:** Four holds after Grok opened produced no spoken reply. The names the model can hear were not on the window. You asked for a clearer window and more features.
- **Evidence:** `docs/TESTLOG.md`. 129 tests passed. Dry run of “open git hub” and “what can i say” did not change Firefox pid 78318. The window widgets were built and then destroyed.
