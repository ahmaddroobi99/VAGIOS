# Decisions — aios-guard (GATE-3), A8's entries, moved here on 2026-11-21

Commit `52c6ef8` (A8) appended these entries, 7 to 12, to `docs/log.d/2026-11-19-aios-guard.decisions.md`, an entry
file already on `main` (it came with step 0 through the consolidation merge). An entry file on main is never edited
(AGENTS.md §2; the GATE-3 review of 2026-11-21, finding 1 and condition 1: `scripts/gate.py --base 19b68814` failed
`append_only` on exactly that file). So that file is back to its text on main, byte for byte, and A8's entries stand
here unchanged, under their own numbers. Nothing in them is corrected; the later step's corrections are in
`2026-11-21-aios-guard-step2.decisions.md`.

## Step 1: A8, the guard at every primitive, in observe mode

7. **The primitives (`authgate.PRIMITIVES`, 65 by `where`) and their kinds.** RFC-01 §4.6's set and the sink
   reconciliation's §3, read against the code at `7bf83ef`:
   - keys: `Desktop.key`, `key_repeat`, `release_modifiers` (exempt); AT-SPI `a11y.activate_action` (a text box's
     "activate", as Enter);
   - pointer and windows: `Desktop.glide`, `click`, `point`, `click_word`, `press_button`, `wheel`, `scroll`, `move`,
     `resize`, `activate`, `maximize`, `unmaximize`, `minimize`, `close_window`; AT-SPI `a11y.press_action`,
     `a11y.grab_focus`;
   - type: `Desktop.type_text`, `paste_text`, `paste`; AT-SPI `a11y.set_text_contents` (the form fill and the
     location box);
   - clipboard: `Desktop.set_clipboard_text`, `restore_clipboard`;
   - spawn: the launchers of programs opened for the person (`sites._spawn`, `apps._default_spawn`, `folders._spawn`,
     `projects._spawn_code`, `projectreport._spawn`, `console.cli.open_in_browser`) and every caller that hands them
     on (`ctx.spawn or _spawn`); the installer's own Firefox (`extension.ExtensionInstaller._open`); `media.run_tool`;
     `devtools.execute_tests`; `commands._start` (each allowlisted command); `agentjobs.Board.start` (spawn and
     cloud_send: a coding agent sends the repository to its provider);
   - signal: `procctl.send_signal` (stop_app, restart_app, force_stop_app), `agentjobs.Board.cancel` (a capability's
     cancel of a job);
   - file_write: `filejournal.move_noreplace` (the `renameat2` move of fileops and organize), `_make_folder`,
     `_remove_folder`; `patches._save_private`; `patchfiles.replace`, `create`, `remove`; `makefiles._write_new`,
     `_new_folder`; `report.run_save_report`; `projectreport.save_new`; `nav.jsonsettings.replace` (VS Code's
     settings); `nav.desktopconf.write` (the desktop settings `set_os_setting` and its undo change);
   - cloud_send: `llm.CloudModel._ask_model` and `_ask_prompt` (every provider attempt and retry),
     `assistant.Assistant.ask` and `assistant._create` (each SDK `messages.create`);
   - network: `amo.search`, `webresults.fetch_text`, `commands._start_fetch` (`git fetch`);
   - schedule: `schedules.Scheduler.add`, `cancel`; memory: `contextstore.ContextStore.forget`, `forget_summary`,
     `forget_all`, `forget_scope`.
   Reads stay unguarded (RFC-01 §4.6: tier 0 needs no grant): window queries, `xclip -o`, OCR, `git log`, version
   probes. For Ahmad to confirm.
8. **The spawn primitive is at each start, before its process exists, not at `CancelToken.track`** (RFC-01 §4.6 named
   `track`). `track` registers a process that has already started, so a refusal there would come after the effect.
   Each tracked start is guarded at its own function before `Popen`, and `track`'s callers are pinned
   (`tests/test_effect_guard.py`): processes started by a primitive, and Voice OS's own helpers. The audit hook of the
   measurement sees any process started outside a primitive. For Ahmad to confirm.
9. **EXEMPT holds only Stop's key release; Stop's own entries are `authgate.INTERNAL`.** The brief asks that
   `procctl.send_signal`'s exemption by name be replaced with Stop's own entry points. `procctl.send_signal` is now a
   primitive, so stop_app, restart_app and force_stop_app signal only under their grant. Stop's signals reach no
   primitive at all: `cancel.CancelToken.cancel` and its timer's `_kill` signal the helpers Voice OS started, and
   `agentjobs.stop_all` (Stop and Quit, through `Actor.halt` and `Actor.quit`) ends the jobs it started through the
   board's own `_cancel`, not the guarded `cancel`. These, the jobs' own time limits, the console's own page
   (`console.cli.open_own` for the typed `voice-os console`), the installer's end of its own Firefox, and the speech,
   microphone and screen-capture helpers are listed in `INTERNAL`, each with its reason, and their callers are pinned.
   For Ahmad to confirm.
10. **Composition inside a primitive is one observation of its kind.** A click's or a scroll's glide calls the private
    `_glide`; a paste puts the clipboard back through `_restore`, inside the type primitive. A paste's own Ctrl+V and a
    multi-line text's Return still call `Desktop.key`, so they are observed as keys too (the tests patch `key` there).
11. **The observer and the witness.** In observe mode an effect without a live grant of its kind tells `observer`,
    which the gateway sets as it is made (`observe_into`: one per process, I-A4) to its broker's trail:
    `unauthorised_effect` in `state/approvals.jsonl` (BC-4, approved), with the guard's `where`, `kind` and decision
    as added keys. Each observation (`authgate.observation`) carries Ahmad's D1 fields: the site, the operation, the
    decision, the owner and capability, the declared effects, the grant and decision ids and the approval, the
    gateway's verdict, the target and a timestamp; never an argument's value. `witness`, told of every guarded call, is
    set only by the test session's recorder (`tests/guard_recorder.py`, on only with `VOICE_OS_GUARD_RECORD`); nothing
    in src sets it. For Ahmad to confirm.
12. **The console's command line may import the guard** (`tests/test_aios_isolation.py`, `console/cli.py`): its
    `open_in_browser` is the open_console capability's spawn primitive and calls `authgate.require`. The isolation
    pin lists `voice_os.authgate` for `console/cli.py` only; the rest of the console package still imports only
    `paths` and `contracts`. For Ahmad to confirm.
