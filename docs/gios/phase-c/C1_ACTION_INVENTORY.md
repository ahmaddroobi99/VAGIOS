# Phase C, C1: action inventory (main at `8fbc3bb`)

**Design input, not a contract yet.** This is the inventory behind `C1_ACTION_REGISTRY.md` §2. Two kinds of column:

- **Facts** (introspection of `installcap.browser_capabilities()` at `8fbc3bb`, nothing run): name, tier, whether
  the tier rises at run time, `verify_level`, `method`, the number of fixed phrases that act without the name
  (`handsfree.direct`), the run function. Reproducible by importing the registry with the worktree's `src` first.
- **Classification** (two code-reading passes over every run and verify function, 2026-11-15; each row cites the
  run function's `file:line`): category (the directive's 14), side effect, whether data can leave the machine
  (`yes`, `no`, `conditional` on `config/agent.txt` or on what the command runs), reversible (`yes` = no lasting
  effect or undone without loss; `partial` = undo only under conditions or part cannot be undone; `no`), and the
  undo as found. These are readings, to be confirmed field by field when C1.1 and C1.2 write them into the
  contracts; four category choices were judgement calls (noted in §1).

## 1. Summary by category

| Category | Capabilities | Base tier 0/1/2/3 | Tier rises at run time | Not effect-verified | Reversible yes/partial/no | Data can leave the machine (yes + conditional) | Act without the name |
|---|---:|---|---:|---:|---|---:|---:|
| desktop-app-control | 41 | 14/23/3/1 | 7 | 20 | 29/6/6 | 9 | 30 |
| browser-navigation | 14 | 0/14/0/0 | 1 | 1 | 10/4/0 | 13 | 12 |
| browser-interaction | 4 | 2/1/0/1 | 0 | 3 | 3/0/1 | 1 | 2 |
| filesystem | 28 | 17/4/7/0 | 1 | 12 | 24/3/1 | 4 | 12 |
| clipboard | 1 | 0/1/0/0 | 0 | 0 | 0/0/1 | 0 | 0 |
| text-entry-dictation | 0 | 0/0/0/0 | 0 | 0 | 0/0/0 | 0 | 0 |
| email-communication | 1 | 0/0/0/1 | 0 | 0 | 0/0/1 | 1 | 0 |
| search-information | 26 | 15/10/1/0 | 4 | 18 | 17/8/1 | 16 | 12 |
| persistent-memory | 8 | 8/0/0/0 | 0 | 3 | 2/1/5 | 0 | 2 |
| task-scheduling | 0 | 0/0/0/0 | 0 | 0 | 0/0/0 | 0 | 0 |
| agent-orchestration | 10 | 4/4/0/2 | 3 | 9 | 5/5/0 | 5 | 4 |
| system-configuration | 7 | 3/1/1/2 | 0 | 3 | 5/2/0 | 2 | 4 |
| approval-cancellation | 3 | 1/2/0/0 | 0 | 0 | 0/0/3 | 0 | 0 |
| recovery-rollback | 3 | 0/0/3/0 | 1 | 0 | 2/1/0 | 0 | 0 |
| **all** | **146** | 64/60/15/7 | 17 | 69 | 97/30/19 | 51 | 78 |

Text entry and dictation, and task scheduling, have no registered capability: they are acting paths of the actor
outside the runtime (`C1_ACTION_REGISTRY.md` §2.2). Judgement calls: `run_command` and `run_tests` are filed under
filesystem (no developer-tools category; both act inside an approved project); `propose_*` under agent
orchestration; `cancel_agent_job`, `cancel_agent_pipeline` and `discard_change` under approval-cancellation;
`send_message` under email-communication although its targets are AI chat sites and coding agents.

Side effects (classification): none-read 43, browser-navigation 21, desktop-input 14, desktop-ui 12, network-local-model 11, process-start-stop 9, file-write 9, memory-store 7, file-move-delete 6, speech-only 5, network-cloud 3, browser-input 2, clipboard 2, settings 2.

## 2. Every capability, by category

Columns: **Tier** = base tier (`Capability.tier`); **Rises** = how the tier can rise at run time (a cloud route
raises to 2, a click's label or dialog to 3, a command line to its own tier, key words or bound arguments to what
`tier_of` returns); **Verify** =
`verify_level`; **Leaves** = data can leave the machine; **Rev.** = reversible; **Direct** = fixed phrases that
act without the name.

### desktop-app-control (41)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `app_status` "is firefox responding" | 0 |  | self_reported | read | none-read | no | yes | none needed (read-only) | 3 | `procctl.py:416` |
| `choose_option` "choose for me" | 0 |  | self_reported | read | network-local-model | conditional | yes | none needed (nothing is pressed) | 4 | `choose.py:412` |
| `click_control` "click accept" | 1 | label → 3 | delivered | click | desktop-input | conditional | no | none | 0 | `clicks.py:565` |
| `click_hint` | 1 | label → 3 | delivered | click | desktop-input | conditional | no | none | 0 | `hints.py:515` |
| `click_pointer` "click here" | 1 | label → 3 | delivered | click | desktop-input | conditional | no | none | 0 | `keyactions.py:1355` |
| `close_window` "close this window" | 2 |  | effect | subprocess | desktop-ui | no | no | none | 0 | `windows.py:266` |
| `describe_screen` "describe my screen" | 1 | route → 2 | self_reported | model | network-local-model | conditional | yes | none needed (no local state change) | 0 | `awareness.py:123` |
| `focus_application` "focus browser" | 1 |  | effect | subprocess | desktop-ui | no | yes | none (key_action switch_window/previous_window can refocus the earlier window) | 17 | `registry.py:351` |
| `force_stop_app` "force quit firefox" | 3 |  | effect | subprocess | process-start-stop | no | no | none | 0 | `procctl.py:532` |
| `hide_details` "hide the details" | 0 |  | effect | speech | speech-only | no | yes | show_details (orb.py:843) | 1 | `orb.py:861` |
| `hide_hints` "hide numbers" | 0 |  | effect | speech | speech-only | no | yes | show_hints (hints.py:393) | 1 | `hints.py:451` |
| `inspect_active_window` "read the screen" | 0 |  | effect | read | none-read | no | yes | none needed (read-only) | 1 | `registry.py:657` |
| `key_action` "close the editor" | 1 | words/bound | delivered | keys | desktop-input | no | partial | inverse named actions in CATALOG: reopen_editor for close_editor (keyactions.py:191-192), undo/redo (228-232), zoom_reset (220), toggles; a… | 47 | `keyactions.py:1082` |
| `launch_application` "can you open browser" | 1 |  | effect | subprocess | process-start-stop | no | yes | none automatic; stop_app (procctl.py:524) for allowlisted apps or close_window (windows.py:266) closes it | 53 | `registry.py:336` |
| `list_controls` "what can i click" | 0 |  | self_reported | read | none-read | no | yes | none needed (read-only) | 1 | `perception.py:380` |
| `list_key_actions` "what can i do here" | 0 |  | self_reported | speech | speech-only | no | yes | none needed (read-only) | 1 | `keyactions.py:1552` |
| `list_windows` "what windows are open" | 0 |  | self_reported | read | none-read | no | yes | none needed (read-only) | 1 | `awareness.py:110` |
| `locate_control` "where is the save button" | 0 |  | self_reported | read | none-read | no | yes | none needed (read-only) | 2 | `perception.py:532` |
| `media_control` "next video" | 1 |  | effect | subprocess | desktop-ui | conditional | partial | inverse actions of the same capability: pause<->play, previous<->next (media.py:212-233) | 7 | `media.py:203` |
| `media_seek` "fast forward" | 1 |  | effect | subprocess | desktop-ui | no | yes | media_seek with the opposite sign (media.py:255-278) | 13 | `media.py:255` |
| `media_status` "what is playing" | 0 |  | effect | read | none-read | no | yes | none needed (read-only) | 1 | `media.py:295` |
| `menu_key` "close the menu" | 1 |  | delivered | keys | desktop-input | no | yes | menu_key action=close (Escape, menus.py:43) | 7 | `menus.py:83` |
| `move_pointer` "move the mouse to the center" | 1 |  | effect | click | desktop-input | no | yes | none (move_pointer/nudge_pointer again) | 1 | `keyactions.py:1231` |
| `nudge_pointer` | 1 |  | effect | click | desktop-input | no | yes | nudge_pointer in the opposite direction | 0 | `keyactions.py:1255` |
| `open_file` "open the file read me dot md" | 1 |  | effect | subprocess | desktop-ui | no | yes | none (close the editor tab by hand) | 1 | `editor.py:59` |
| `open_file_here` | 1 |  | self_reported | subprocess | desktop-ui | no | yes | none (close the editor or viewer by hand) | 0 | `fileagent.py:587` |
| `open_folder` "open my documents folder" | 1 |  | effect | subprocess | desktop-ui | no | yes | none (close the file manager window) | 3 | `folders.py:66` |
| `open_folder_for` "open the folder for my projects" | 1 |  | self_reported | subprocess | desktop-ui | conditional | partial | none (close the file manager window) | 1 | `folderpick.py:233` |
| `open_here` "go into projects" | 1 |  | self_reported | subprocess | desktop-input | no | yes | none ("go up a folder" / "go back a folder" keys, voice_os.keyactions) | 1 | `folderpick.py:382` |
| `open_installed_app` "open the calculator" | 1 |  | effect | subprocess | process-start-stop | no | yes | none automatic; close_window on 'this window' (windows.py:266) | 1 | `appcatalog.py:545` |
| `open_option` "open it" | 1 | words/bound | self_reported | atspi | desktop-input | conditional | partial | page_control back (pagecontrol.py:23) after a result; close_window for an editor/Thunar window; none for other pressed items | 0 | `choose.py:665` |
| `open_project` "open classroom os in vs code" | 1 |  | effect | subprocess | desktop-ui | no | yes | none (close the VS Code window by hand) | 2 | `projects.py:238` |
| `press_keys` "press control shift p" | 1 | words/bound | delivered | keys | desktop-input | conditional | no | none | 3 | `keyactions.py:1133` |
| `read_options` "read more options" | 0 |  | self_reported | read | none-read | no | yes | none needed (read-only) | 2 | `choose.py:346` |
| `restart_app` "restart firefox" | 2 |  | effect | subprocess | process-start-stop | no | partial | none (the app's unsaved state is lost) | 0 | `procctl.py:528` |
| `screen_report` "what is on my screen" | 0 |  | self_reported | read | none-read | no | yes | none needed (read-only) | 1 | `awareness.py:87` |
| `scroll_pointer` "scroll down five times" | 1 |  | delivered | click | desktop-input | no | yes | scroll_pointer in the opposite direction | 1 | `keyactions.py:1476` |
| `show_details` "show the details" | 0 |  | effect | speech | speech-only | no | yes | hide_details (orb.py:861) | 1 | `orb.py:843` |
| `show_hints` "show numbers" | 0 |  | effect | read | speech-only | no | yes | hide_hints (hints.py:451) | 1 | `hints.py:393` |
| `stop_app` "quit firefox" | 2 |  | effect | subprocess | process-start-stop | no | partial | none automatic; launch_application (registry.py:336) reopens; unsaved work is lost | 0 | `procctl.py:524` |
| `window_control` "maximize it" | 1 |  | effect | subprocess | desktop-ui | no | yes | window_control action=restore; after a minimize 'restore it' targets the window Voice OS minimized (ctx.notes['window'], windows.py:134-135… | 5 | `windows.py:213` |

### browser-navigation (14)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `find_repository` | 1 |  | effect | keys | browser-navigation | yes | yes | page_control back (alt+Left, pagecontrol.py:23) | 0 | `browse.py:374` |
| `open_again` "open it again" | 1 |  | effect | subprocess | browser-navigation | conditional | yes | none (close the tab or window) | 3 | `remember.py:410` |
| `open_best` "open the one about robots" | 1 |  | self_reported | atspi | browser-navigation | conditional | partial | page_control back (pagecontrol.py:23) after a result; close_window for a spawned editor/Thunar window | 2 | `choose.py:453` |
| `open_library` "my playlist" | 1 |  | effect | subprocess | browser-navigation | yes | yes | page_control close_tab (pagecontrol.py:27) | 4 | `registry.py:552` |
| `open_own_repositories` "my repositories" | 1 |  | effect | keys | browser-navigation | yes | yes | page_control back (alt+Left, pagecontrol.py:23) | 2 | `browse.py:507` |
| `open_own_repository` "find my classroom os repository" | 1 |  | effect | keys | browser-navigation | yes | yes | page_control back (alt+Left, pagecontrol.py:23) | 2 | `browse.py:437` |
| `open_readme` "open its read me" | 1 |  | effect | keys | browser-navigation | yes | yes | page_control back (alt+Left, pagecontrol.py:23) | 1 | `browse.py:402` |
| `open_repository` "open the repository" | 1 |  | effect | keys | browser-navigation | yes | yes | page_control back (alt+Left, pagecontrol.py:23) | 1 | `browse.py:363` |
| `open_section` "calendar week" | 1 |  | effect | subprocess | browser-navigation | yes | yes | page_control close_tab (pagecontrol.py:27) | 11 | `registry.py:569` |
| `open_site` "go to chat" | 1 |  | effect | subprocess | browser-navigation | yes | yes | page_control close_tab (Ctrl+W, pagecontrol.py:27) when a tab was added; reuse=True may only focus an existing tab | 86 | `registry.py:393` |
| `open_web_place` "open calculator" | 1 |  | effect | subprocess | browser-navigation | conditional | partial | page_control back/close_tab (pagecontrol.py:23, 27); close_window for an app it started; a download a click triggered stays | 1 | `webplace.py:344` |
| `page_control` "close this tab" | 1 |  | effect | keys | browser-navigation | conditional | partial | inverse actions of the same capability: back<->forward, close_tab -> reopen_tab (Ctrl+Shift+T), up<->down, top<->bottom (pagecontrol.py:22-… | 14 | `pagecontrol.py:128` |
| `pick_result` "play one of the videos" | 1 | words/bound | effect | click | browser-navigation | yes | partial | page_control back (alt+Left, pagecontrol.py:23); the next pick goes back to the results itself (pagecontrol.py:601-620); a download it trig… | 0 | `browse.py:534` |
| `switch_tab` "go back to you tube" | 1 |  | effect | keys | browser-navigation | no | yes | page_control previous_tab/next_tab (Ctrl+PgUp/PgDn, pagecontrol.py:29-30) | 2 | `browse.py:245` |

### browser-interaction (4)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `find_on_page` | 1 |  | self_reported | keys | browser-input | no | yes | automatic: Escape closes the find bar after reading (browse.py:220, 227) | 0 | `browse.py:208` |
| `read_page` "read this article" | 0 |  | self_reported | read | none-read | no | yes | none needed (read-only) | 2 | `browse.py:163` |
| `read_selection` "read the selection" | 0 |  | self_reported | read | clipboard | no | yes | automatic: the previous clipboard text is put back in a finally block (browse.py:304-305) | 1 | `browse.py:281` |
| `submit_form` | 3 |  | effect | keys | browser-input | yes | no | none (a submitted form cannot be taken back) | 0 | `dictation.py:1363` |

### filesystem (28)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `apply_change` "apply the change" | 2 |  | effect | file | file-write | conditional | partial | "undo the change" -> patches.run_undo_change (patches.py:609), using the snapshots and .orig backups in state/patches (patches.py:133-135,… | 0 | `patches.py:497` |
| `create_file` "create a text file inside it" | 1 |  | effect | file | file-write | no | yes | none (no voice delete; O_CREAT\|O_EXCL\|O_NOFOLLOW never overwrites, a failed write removes the partial file, makefiles.py:67-88) | 0 | `makefiles.py:137` |
| `create_folder` "create a folder called notes in my home folder" | 1 |  | effect | file | file-write | no | yes | none (mkdir without exist_ok; delete by hand) | 0 | `makefiles.py:114` |
| `explain_project` | 0 |  | effect | read | none-read | no | yes | none needed (read-only) | 0 | `registry.py:674` |
| `file_changes` "what did you do with my files" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `fileops.py:558` |
| `find_folder` "where do i keep my notes" | 0 |  | self_reported | read | network-local-model | conditional | partial | none (spoken; the words may have gone to a cloud plan model) | 2 | `folderpick.py:194` |
| `find_home_file` "where is the file read me dot md" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `homefiles.py:158` |
| `find_in_files` "which project contains my lidar code" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `fileagent.py:372` |
| `latest_file` "find the latest version of my thesis" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `fileagent.py:321` |
| `list_desktop` "what folders are on my desktop" | 0 |  | self_reported | read | none-read | no | yes | none needed (read-only) | 2 | `desktopitems.py:89` |
| `list_files` "show me its python files" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 2 | `fileagent.py:241` |
| `list_here` "what folders are here" | 0 |  | self_reported | read | desktop-input | no | yes | none (transient: Escape closes the location bar again) | 1 | `folderpick.py:358` |
| `list_subfolders` "what is inside lab projects" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `folderpick.py:246` |
| `main_file` "find the main python file" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `fileagent.py:284` |
| `move_download` "move my newest download to my documents folder" | 2 |  | effect | file | file-move-delete | no | yes | "move it back" -> organize.run_move_back (organize.py:152), this session only: the undo record is ctx.notes['moved'], never persisted (cont… | 0 | `organize.py:102` |
| `move_files` "move these documents into a folder called reports" | 2 |  | effect | file | file-move-delete | no | yes | "put everything back" -> fileops.run_undo (fileops.py:491) with the batch journal. | 0 | `fileops.py:414` |
| `open_desktop_folder` | 1 |  | effect | subprocess | desktop-ui | no | yes | none automatic; close_window (windows.py:266) | 0 | `desktopitems.py:65` |
| `organize_files` "organize my robotics notes" | 2 |  | effect | file | file-move-delete | no | yes | "put everything back" -> fileops.run_undo (fileops.py:491) -> filejournal.execute_undo with the write-ahead journal in state/fileops (survi… | 0 | `fileops.py:414` |
| `plan_change` | 0 |  | effect | read | none-read | no | yes | none needed (read-only) | 0 | `registry.py:710` |
| `read_document` | 0 |  | effect | read | none-read | no | yes | none needed (read-only) | 0 | `registry.py:698` |
| `recent_downloads` "what did i download" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `homefiles.py:95` |
| `rename_files` "rename these files consistently" | 2 |  | effect | file | file-move-delete | no | yes | "put everything back" -> fileops.run_undo (fileops.py:491) with the batch journal. | 0 | `fileops.py:414` |
| `run_command` | 0 | line → 2 | effect | subprocess | process-start-stop | conditional | partial | none (some tier-2 lines have allowlisted inverses run by hand, e.g. git stash pop, git switch) | 0 | `commands.py:579` |
| `run_tests` "run its tests" | 2 |  | effect | subprocess | process-start-stop | conditional | no | none (executed test code cannot be undone; normally only a log in state/test-runs and test caches remain) | 0 | `devtools.py:169` |
| `save_report` | 1 |  | effect | file | file-write | no | yes | none (new file only; delete by hand) | 0 | `report.py:163` |
| `save_summary_file` "save that summary" | 2 |  | effect | file | file-write | no | yes | none (new file only, numbered when the name is taken; delete by hand) | 0 | `makefiles.py:246` |
| `search_approved_files` | 0 |  | effect | read | none-read | no | yes | none needed (read-only) | 0 | `registry.py:686` |
| `show_change` "show the change" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `patches.py:425` |

### clipboard (1)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `copy_selection` "copy that" | 1 |  | effect | keys | clipboard | no | no | none (the previous clipboard is restored only when nothing was copied, copying.py:54-56) | 0 | `copying.py:28` |

### email-communication (1)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `send_message` | 3 |  | effect | keys | desktop-input | yes | no | none (a sent message cannot be taken back) | 0 | `dictation.py:1376` |

### search-information (26)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `cli_answer` "how long has the computer been on" | 0 | words/bound | self_reported | subprocess | none-read | no | yes | none (read only; nothing to undo) | 9 | `clispeak.py:404` |
| `explain_architecture` "examine its architecture" | 1 | route → 2 | self_reported | model | network-local-model | conditional | partial | none (spoken only; on a cloud route the project files have been sent) | 0 | `assistant.py:325` |
| `explain_failures` "why did the tests fail" | 0 | route → 2 | self_reported | model | network-local-model | conditional | partial | none (spoken only; on a cloud route the log lines and files have been sent) | 0 | `codehelp.py:145` |
| `explain_file` "explain this file" | 0 | route → 2 | self_reported | model | network-local-model | conditional | partial | none (spoken only; on a cloud route the file has been sent) | 0 | `codehelp.py:307` |
| `explain_with_claude` | 2 |  | self_reported | model | network-cloud | yes | no | none (the project files have been sent to the Claude API) | 0 | `assistant.py:337` |
| `list_first_results` "read the first five results" | 0 |  | self_reported | read | none-read | conditional | yes | automatic: scrolls back to where the results start (pagecontrol.py:1130-1133) | 2 | `resultlist.py:35` |
| `list_results` "read the options" | 0 |  | self_reported | read | none-read | conditional | yes | automatic: scrolls back to where the results start (pagecontrol.py:1130-1133) | 3 | `pagecontrol.py:1111` |
| `project_changes` "what changed in the project" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `codehelp.py:117` |
| `project_summary` "write a summary of my current project" | 1 |  | effect | file | file-write | no | yes | none (new file in state/reports; delete by hand) | 0 | `projectreport.py:194` |
| `project_tech` "what technologies does it use" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `fileagent.py:486` |
| `read_explorer` "read the explorer" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `context.py:1374` |
| `read_report` | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 0 | `report.py:150` |
| `read_status_bar` "read the status bar" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `context.py:1412` |
| `read_window_tabs` "read the tabs" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `context.py:1462` |
| `search_docs` "search the web for its documentation" | 1 |  | effect | subprocess | browser-navigation | yes | partial | none (close the tab; the query has reached DuckDuckGo) | 1 | `fileagent.py:507` |
| `search_github` | 1 |  | effect | subprocess | browser-navigation | yes | yes | page_control close_tab (pagecontrol.py:27) | 0 | `registry.py:457` |
| `search_here` "find a dark theme" | 1 |  | self_reported | keys | desktop-input | yes | partial | none (the box's previous text is replaced, not restored); the clipboard used for read-back is restored (choose.py:963-967) | 3 | `choose.py:1019` |
| `search_maps` | 1 |  | effect | subprocess | browser-navigation | yes | yes | page_control close_tab (pagecontrol.py:27) | 0 | `registry.py:479` |
| `search_research` | 1 |  | effect | subprocess | browser-navigation | yes | partial | none (close the tab; the query has reached DuckDuckGo) | 0 | `research.py:106` |
| `search_site` | 1 |  | effect | subprocess | browser-navigation | yes | yes | page_control close_tab (pagecontrol.py:27) | 0 | `registry.py:501` |
| `search_web` | 1 |  | effect | subprocess | browser-navigation | yes | yes | page_control close_tab (pagecontrol.py:27) | 0 | `registry.py:422` |
| `search_web_site` | 1 |  | effect | subprocess | browser-navigation | yes | yes | page_control close_tab (pagecontrol.py:27) | 0 | `webcatalog.py:417` |
| `summarize_it` "summarize it" | 0 |  | self_reported | model | network-local-model | conditional | partial | none (spoken; on a cloud route the page text has been sent) | 0 | `remember.py:555` |
| `summarize_page` "summarize this page" | 0 |  | self_reported | model | network-local-model | conditional | partial | none (spoken; on a cloud route the page text has been sent) | 0 | `codehelp.py:207` |
| `test_results` "explain the test results" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 3 | `devtools.py:217` |
| `where_am_i` "describe this window" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 2 | `context.py:1344` |

### persistent-memory (8)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `clear_task_context` "clear this task context" | 0 |  | effect | file | memory-store | no | no | none (ContextStore.forget, secure_delete) | 0 | `remember.py:308` |
| `correct_remembered_place` | 0 |  | effect | file | memory-store | no | partial | none (say another correction: 'use the <name> folder'; the old folder's file in use is dropped, remember.py:171-172) | 0 | `remember.py:177` |
| `correct_wrong_memory` "that is wrong" | 0 |  | effect | file | memory-store | no | no | none (same forget as forget_last) | 0 | `remember.py:280` |
| `forget_context` "forget the context" | 0 |  | self_reported | file | memory-store | no | no | none (ContextStore.forget_all deletes every scope's rows with secure_delete and prunes set-aside damaged copies, contextstore.py:1351-1369) | 0 | `fileagent.py:596` |
| `forget_last` "forget that" | 0 |  | effect | file | memory-store | no | no | none (rows deleted with PRAGMA secure_delete, contextstore.py:25-27, 1272-1290) | 0 | `remember.py:260` |
| `forget_project_context` "forget this project" | 0 |  | effect | file | memory-store | no | no | none (ContextStore.forget_scope, secure_delete) | 0 | `remember.py:332` |
| `recall_activity` "what was i doing" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `recall.py:81` |
| `recall_context` "what do you remember" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 2 | `remember.py:196` |

### agent-orchestration (10)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `agent_answer` "is claude done" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 3 | `termagents.py:310` |
| `agent_board` "what are the agents doing" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `agentpipes.py:712` |
| `compare_agent_answers` "compare the answers" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `agentpipes.py:770` |
| `open_coding_agent` | 1 |  | effect | subprocess | desktop-ui | no | yes | none (close the panel or window by hand) | 0 | `agents.py:74` |
| `pipeline_answer` "what did the pipeline find" | 0 |  | self_reported | read | none-read | no | yes | none (read only; nothing to undo) | 1 | `agentpipes.py:717` |
| `propose_change` | 1 | route → 2 | self_reported | model | network-local-model | conditional | partial | "discard the change" -> patches.run_discard_change (patches.py:675) drops the proposal; the project is not touched until apply_change. | 0 | `patches.py:210` |
| `propose_fix` "propose a fix for the failing tests" | 1 | route → 2 | self_reported | model | network-local-model | conditional | partial | "discard the change" -> patches.run_discard_change (patches.py:675). | 0 | `fixes.py:151` |
| `propose_tests` | 1 | route → 2 | self_reported | model | network-local-model | conditional | partial | "discard the change" -> patches.run_discard_change (patches.py:675). | 0 | `testgen.py:44` |
| `start_agent_job` | 3 |  | delivered | subprocess | network-cloud | yes | partial | "cancel the <agent> job" -> agentjobs.run_cancel (agentjobs.py:1332), or Stop / quitting (agentjobs.stop_all), ends the process group; what… | 0 | `agentjobs.py:1304` |
| `start_agent_pipeline` | 3 |  | delivered | subprocess | network-cloud | yes | partial | "cancel the pipeline" -> agentpipes.run_cancel (agentpipes.py:610), or Stop; later steps are then never started; data already sent cannot b… | 0 | `agentpipes.py:552` |

### system-configuration (7)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `install_extension` | 3 |  | effect | click | file-write | yes | partial | none (Step.recovery: never remove an installed extension, installcap.py:107); confined to a throwaway profile folder state/firefox-* (exten… | 0 | `installcap.py:135` |
| `install_option` "install it" | 3 |  | self_reported | atspi | file-write | yes | partial | none (uninstall only by hand in VS Code; code the extension ran is not undone) | 0 | `choose.py:750` |
| `set_volume` "louder" | 1 |  | effect | subprocess | settings | no | yes | none stored (the previous level is not kept); set_volume inverse: mute<->unmute, up<->down or an absolute percent (media.py:325-345) | 22 | `media.py:317` |
| `system_status` "disk space" | 0 |  | effect | read | none-read | no | yes | none needed (read-only) | 4 | `sysinfo.py:131` |
| `theme_status` "what theme am i using" | 0 |  | self_reported | read | none-read | no | yes | none needed (read-only) | 1 | `choose.py:802` |
| `use_option` "set it as my theme" | 2 |  | self_reported | atspi | settings | no | yes | use_option again with the previous theme; run says 'To go back, say change the color theme and pick <before>' (choose.py:931) | 0 | `choose.py:885` |
| `volume_status` "what is the volume" | 0 |  | effect | read | none-read | no | yes | none needed (read-only) | 1 | `media.py:381` |

### approval-cancellation (3)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `cancel_agent_job` "cancel the claude job" | 1 |  | effect | subprocess | process-start-stop | no | no | none (a cancelled job is not resumed; asking again needs new words and approve submit) | 0 | `agentjobs.py:1332` |
| `cancel_agent_pipeline` "cancel the pipeline" | 1 |  | effect | subprocess | process-start-stop | no | no | none (the pipeline is never resumed; running it again needs new words and a new approval) | 0 | `agentpipes.py:610` |
| `discard_change` "discard the change" | 0 |  | effect | file | memory-store | no | no | none (the proposal cannot be brought back by voice; its diff file stays in state/patches) | 0 | `patches.py:675` |

### recovery-rollback (3)

| Capability (example phrase) | Tier | Rises | Verify | Method | Side effect | Leaves | Rev. | Undo (as found) | Direct | Run function |
|---|---:|---|---|---|---|---|---|---|---:|---|
| `move_back` "move it back" | 2 |  | effect | file | file-move-delete | no | yes | none (say the move command again; the move is a lossless rename) | 0 | `organize.py:152` |
| `undo_change` "undo the change" | 2 | words/bound | effect | file | file-write | no | partial | re-apply with "apply the change" (patches.py:497) while that proposal is still the current one; _previous() may make an earlier applied cha… | 0 | `patches.py:609` |
| `undo_files` "put everything back" | 2 |  | effect | file | file-move-delete | no | yes | none (say the original command again to plan it anew) | 0 | `fileops.py:491` |

## 3. Acting paths outside the runtime (60)

A third code-reading pass (2026-11-15) followed every effect primitive (keys, pointer, clipboard, processes, file
writes, network and model requests) that is not reached through `Runtime._run`; 743 `file:line` citations, each
checked to exist at `8fbc3bb`. One main class per path; **Twin** is the registered capability doing the same kind
of thing, if any. These are the candidates for the owner-action table (`C1_ACTION_REGISTRY.md` §3.3). Not
listed: temporary screenshots and WAL copies, audio capture and playback.

### desktop-input (14)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `draft-insert-button` | window 'Draft' mode, button 'Insert into Mousepad' (panel.py:562-564) | Pastes the reviewed draft text into the one open Mousepad window (panel.py:762-780 -> Writer.insert) | none (the button click) | local check: read_only at panel.py:750 (silent return); dry_run handled inside Writer.insert (writing.py:105) | hand-written: ptt.Actor._logged (panel.py:781 -> ptt.py:1900) |  |
| `field-dictation-edit` | while field dictation is on: 'delete the last sentence', 'undo\|scratch that\|delete that', 'replace the last word with… | Keys in the field: BackSpace over the read-back text, ctrl+z (app undo), ctrl+a, ctrl+a+BackSpace, paste replacement, Tab/shift+Tab + ctrl+End (dictation.py:1075, 1089,… | none | indirect, as field-dictation-type | hand-written: ptt.Actor._logged (ptt.py:1450-1472, 1900) | `key_action` |
| `field-dictation-start` | 'start dictation\|start writing [in <app>]' (ptt.py:88-89, 650-652, 1397-1411); 'resume dictation' (ptt.py:457-460); 'y… | Activates the target window, pastes the marker '[voice-os]', selects back with shift+Left, copies with ctrl+Insert, then removes the marker with BackSpace/Right (dictati… | none (the VS Code path asks a yes/no that is no broker request, dictation.py:427-436, 598-614) | local check: read_only/dry_run at dictation.py:399-402 and 404-407, before any key | hand-written: ptt.Actor._logged (ptt.py:1411, 1900) |  |
| `field-dictation-type` | every word while field dictation is on (ptt.py:607-608, 1478); 'paste' (ptt.py:1475-1477); 'replace the last sentence w… | Pastes the phrase into the proven field (clipboard swap + ctrl+v, dictation.py:677, 1234-1238), then shift+Left/ctrl+Insert read-back and Right (dictation.py:679-691) | none; Enter is never pressed here ('send it' goes to the registered send_message/submit_form, ptt.py:1437-1446) | indirect: only after start, which refused in restricted modes (dictation.py:399-407); no check in insert | hand-written: ptt.Actor._logged (ptt.py:1478, 1900) |  |
| `field-read` | 'read this field\|read the field\|read the box\|what is in this field' while dictating in Firefox (ptt.py:99, 1447-1448) | A read that acts: ctrl+a, ctrl+Insert, ctrl+End in the page field and a clipboard swap (dictation.py:1254-1280) | none | indirect, as field-dictation-type | hand-written: ptt.Actor._logged (ptt.py:1448, 1900); only the length is kept (dictation.py:797) | `read_selection` |
| `prototype-dictator` | `voice-os listen` (__main__.py:33, 75-82, 198-202): 'computer, start writing' / 'write ...', then any words in writing… | Activates the window and types with xdotool type (paste for non-ASCII; dictate.py:64-65 -> desktop.py:313-332); ctrl+z; Tab or AT-SPI focus; ctrl+Page_Down or a click on… | none | local check: read-only via Dictator._refusal (dictate.py:172-176) and Dictator.stop (dictate.py:156); dry-run refused by the command line (__main__.p… | none |  |
| `second-launch-raise` | a second `voice-os` launch while one runs (panel.py:269-274) | Writes the request file state/show-details.request (lifecycle.py:185-208); if not answered, activates the running window by title with xdotool windowactivate (lifecycle.… | none | none: owner-allowed exception (policy.py:32-33) | none | `focus_application` |
| `terminal-agent-dictation` | 'ask\|tell <claude code\|claude\|codex> to <request>' with that agent waiting at its prompt in an Xfce terminal (ASK_AG… | Activates the agent's terminal (ptt.py:872), proves its box by pasting the marker with ctrl+shift+v and BackSpace (dictation.py:498-542), then pastes the request into th… | none for typing; sending needs 'approve submit' through the registered send_message (ptt.py:890-891) | local check in _start_terminal (dictation.py:503-506), but only after the activation at ptt.py:872, so a restricted session still brings the terminal… | hand-written: ptt.Actor._logged (ptt.py:886-891, 1900) | `start_agent_job` |
| `vscode-agent-dictation` | 'open\|start\|focus\|talk to\|switch to\|go to <claude code\|codex\|copilot>' (agents.AGENT_PHRASE agents.py:57-61; ptt… | After the registered open_coding_agent opened the agent (ptt.py:825, step path), pastes the marker into the agent's message box and starts dictation there (dictation.py:… | none for the dictation part | local check at ptt.py:654 (restricted sessions take the plain runtime path instead); start_agent checks again (dictation.py:326-329) | hand-written: ptt.Actor._logged (ptt.py:837, 1900); the open itself via Runtime._log | `open_coding_agent` |
| `writer-read-back` | 'read that\|read back\|read it back' outside field dictation (ptt.py:86, 641-642) | A read that acts: activates Mousepad when a window is held (_lock writing.py:324); without AT-SPI text it presses ctrl+a, ctrl+c, End and overwrites then restores the cl… | none | local check: dry_run only (writing.py:134); no read-only check, so read-only sessions can press these keys | hand-written: ptt.Actor._logged (ptt.py:1900), capability 'read_editor' | `read_selection` |
| `writer-revision-apply` | 'approve' or 'approve step' while a revision waits (ptt.py:512-514) | Activates Mousepad, re-reads the draft, ctrl+a, pastes the proposed text over it (writing.py:280-291) | broker grant of the writer's own tier-2 request, bound to window id and both texts (writing.py:234-236, 447-449) | local check: dry_run or read_only at writing.py:272 (after the grant) | hand-written: ptt.Actor._logged (ptt.py:1900), approval 'approved' (ptt.py:1908) |  |
| `writer-revision-undo` | 'undo last action\|undo the last action' after an applied revision (ptt.py:85, 498-500) | Replaces the whole Mousepad draft with the original (activate, ctrl+a, paste; writing.py:280-291) | none: no broker request; the record says approval 'not_required' because only 'replace_text' is logged as approved (ptt… | local check: dry_run or read_only at writing.py:272 | hand-written: ptt.Actor._logged (ptt.py:1900), capability 'restore_text' |  |
| `writer-scratch-ctrl-z` | 'scratch that\|undo that\|delete that' (ptt.py:87, 643-649) when no file change is undoable; 'undo last action' while t… | Activates Mousepad and presses ctrl+z once (writing.py:183-189) | none | local check: dry_run writing.py:179, read_only writing.py:181 (both before any key) | hand-written: ptt.Actor._logged (ptt.py:1900) | `key_action` |
| `writer-type-mousepad` | 'write\|type\|dictate <words>' (ptt.py:146, 675-684); any words while Mousepad writing is on (ptt.py:713-714); site fol… | Activates the Mousepad window (Writer._lock, writing.py:318-333) and pastes the text: clipboard saved, set, ctrl+v, restored (Writer._deliver writing.py:335-345 -> Deskt… | none | local check: dry_run at writing.py:105 (before any key); read_only at writing.py:118, but only after _lock has already activated the window (writing.… | hand-written: ptt.Actor._logged (ptt.py:1898-1916, append at 1900), approval 'not_required' (ptt.py:1908) |  |

### browser-input (5)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `brainstorm-apply-notes` | 'apply the notes' after 'start a brainstorm' / 'gather requirements' (ptt.py:143-145, 688-690, 1808-1826) | Types the collected ideas and requirements (up to 600 characters) into the page or Mousepad in front via _type_follow (ptt.py:1862-1877) | none | local check: read_only at ptt.py:1852, dry_run at ptt.py:1874 | hand-written: ptt.Actor._logged via _type_follow (ptt.py:1609, 1614, 1630) |  |
| `form-fill-apply` | 'approve' while a form fill waits (ptt.py:581-583) | Sets each proposed field's text through AT-SPI EditableText (forms.py:340-351, 883-892) and appends 'fill' metadata to form-drafts.jsonl (forms.py:355) | broker grant tier 2 bound to a digest of the form target and changes (forms.py:318, 1031-1035) | local check after the grant: dry_run or read_only at forms.py:324-326 | hand-written: FormSession._log (forms.py:354, 699) |  |
| `form-submit-forms-path` | 'submit\|submit the form\|submit this form\|send the form' outside field dictation (forms.py:72, 461-462); then 'approv… | Presses the form's submit button through AT-SPI doAction (forms.py:394-404, 897-918) | broker ask tier 3 'approve submit' (forms.py:577-581), grant at forms.py:376 | local check: read_only/dry_run before asking (forms.py:572-575) and again after the grant (forms.py:380-382) | hand-written: FormSession._log (forms.py:378-412, 699) | `submit_form` |
| `page-aim-click` | 'start writing\|start dictation' when window_in_use finds no window (ptt.py:1397-1404; dictation.py:184-205); first wor… | Activates the Firefox window, presses Escape, moves the pointer and clicks the text field the bridge add-on reports (sites.py:2320-2334, 2353) | none | none: PageDraft takes no mode (ptt.py:254; sites.py:2099-2107) and has no read-only/dry-run check; in restricted modes it is reached only indirectly… | hand-written: ptt.Actor._logged of the start result (ptt.py:1403, 1609, 1900) | `click_control` |
| `page-type` | words while page writing is on (ptt.py:702-707); 'write <words>' on a page (ptt.py:679-682); site follow-up words (ptt.… | Pastes text into the page (clipboard swap + ctrl+v, sites.py:2264 -> desktop.py:394-417), after aiming the field (sites.py:2233, 2244) | none | none in PageDraft (sites.py:2221-2285); indirect only, as page-aim-click | hand-written: ptt.Actor._logged (ptt.py:1900) |  |

### network-cloud (7)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `addon-lookup-at-plan` | 'download extension <name>' and the add-on follow-up words (ptt.py:740-751); planned by installcap.browser_planner | HTTPS request to https://addons.mozilla.org/api/v5/addons/search/ with the spoken name (amo.py:14, 47-51) while planning, before any gate | none; the install it plans is tier 3 at the gate | none: runs in read-only and dry-run, before Runtime._begin_step | none | `install_extension` |
| `autopilot-goal` | explicit goals (autopilot.explicit_goal, ptt.py:728-730), whole goals a recipe knows (ptt.py:726-727), and with autonom… | Sends the goal plus window titles, open windows, planner notes, last command output and (if allowed) screen text (ptt.py:989-1009) to the agent chain's 'plan' route (aut… | autonomy 'auto': none for the plan, tier 0-1 steps run unasked (ptt.py:983-987); 'plan': actor question 'run_plan' (ptt… | model send: none; plan file: central (SessionOnlyPilot when not persists, ptt.py:350; restricted.py:20-27); steps: Runtime gate (runtime.py:587) | none for the model requests (only state/logs/model-usage.jsonl, llm.py:28-29, off in restricted modes); each… |  |
| `compose-into-mousepad` | 'write\|compose\|draft a short explanation\|paragraph\|summary ... of\|about <topic>' (COMPOSE ptt.py:148-150, 672-674) | Asks agent_model or local_model (cloud-first chains, panel.py:341-342; llm.py:723-737, 759-765) to write 60-120 words (ptt.py:937-941), then starts Mousepad writing and… | none | none for the model call (ptt.py:941 runs in every mode; restricted.quiet only stops telemetry, restricted.py:30-50, ptt.py:296-299); typing refused b… | hand-written: ptt.Actor._logged of the insert (ptt.py:953, 1900); no record of the model send |  |
| `free-question-answer` | an unrecognised utterance of several words starting what\|why\|how\|who\|... (_QUESTION ptt.py:114) when the runtime sa… | Sends the spoken question to runtime.local_model (ptt.py:1057-1061), which with cloud_files yes is the cloud-first agent chain (panel.py:341; llm.py:759-765, 608-631) | none | none (runs in read-only and dry-run; quiet() only drops telemetry, ptt.py:296) | hand-written at ptt.py:1064-1068 (capability 'answer_question', no text) |  |
| `model-plan-local` | the same unrecognised several-word utterance, not a question, when autonomy is 'plan' or the autopilot is not ready (pt… | Sends the goal and the front window's kind and title to local_model's 'plan' route (ptt.py:1034-1042; planning.py:165-170; cloud-first chain by default), then on approve… | actor question 'run_plan' (ptt.py:1046-1050) before the steps; nothing before the model send | central policy fn: 'run_plan' is DELEGATED, so it is asked in both modes (policy.py:63-65, 86-89) and each step meets the gate; the model send has no… | none for the plan request; each step via Runtime._log |  |
| `write-into-field-model` | 'write\|compose\|draft\|generate\|create <a ...> [into the editor\|field\|box\|here]' (WRITE_INTO ptt.py:157-160, 667-6… | Sends the request to agent_model/local_model for code or prose (ptt.py:909-915; cloud-first chains), then starts field dictation in the window in use and pastes the resu… | none | none for the model call (ptt.py:914, before FieldDictation.start refuses at dictation.py:399-407) | hand-written: ptt.Actor._logged of the insert (ptt.py:931, 1900); no record of the send |  |
| `writer-rewrite-model` | the rewrite phrases of voice_os.rewrite.INSTRUCTIONS, e.g. 'rewrite professionally' (ptt.py:529-538; parse.py:612) | Sends the Mousepad draft to a model: the local model on the local route, the named cloud models on a cloud route (rewrite.py:40-48, 84-103), then the revision preview | cloud route: actor question 'rewrite_draft' (rewrite.py:72-73 -> ptt.py:1190-1200); local route runs at once (rewrite.p… | central policy fn: question_refusal refuses 'rewrite_draft' (EFFECT) in both modes (policy.py:66-67, 86-92; ptt.py:1192); the local route reaches Wri… | none for the send itself; the preview record via ptt.Actor._logged (ptt.py:1900) and the question in the appr… |  |

### file-write (7)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `bridge-start-listener-token` | window start with browser_bridge on in settings.json (panel.py:336, 716-728; bridge.py:480-482) | Writes the pairing token state/browser-bridge.token if missing (bridge.py:289-306) and listens on 127.0.0.1:<PORT> for the add-on (bridge.py:343) | none (the bridge only reads pages, bridge.py:1-17) | none: owner-allowed exception (policy.py:35-36) | none |  |
| `cli-install-autostart` | `voice-os install [--autostart]`, `voice-os uninstall`, `voice-os autostart on\|off` (__main__.py:37-41, 64-65) | Writes or removes the applications-menu entry and ~/.config/autostart/voice-os.desktop (lifecycle.py:87-127) | none (typed command) | none: these subcommands run before --read-only/--dry-run are consulted (__main__.py:64-65) | none |  |
| `fileops-bind-plan-and-recovery` | 'organize my ... files', 'move the ... into a folder called ...', 'rename the ... consistently', 'put everything back'… | Takes the batch lock and settles batches a crash cut off in the journal (fileops.py:170-181; filejournal.py:446-480), and writes the full plan list state/fileops/plan-<i… | none for these writes; the move itself asks | central: keeps(ctx) via _looking_only (fileops.py:165-167, 175, 203) | none | `move_files` |
| `gui-autostart-launcher` | first-run 'Start Layla when you log in?' Yes / Not now (panel.py:584-596); Settings 'Start Layla when I log in' (panel.… | Saves asked_autostart in settings.json; writes or removes ~/.config/autostart/voice-os.desktop and the applications-menu entry (lifecycle.py:87-127) | none (the click) | none: owner-allowed exception (policy.py:29-35) | none |  |
| `memory-watch` | the window's minute timer (panel.py:820, 864-880) | Appends one line to state/logs/memory.log (panel.py:870-872); on low memory asks Ollama to unload the local model (keep_alive 0, panel.py:876-879 -> models.py:243-250) | none | memory.log: central (actor.persist, panel.py:870); the unload: none | none |  |
| `resume-draft-save` | 'save resume draft' (ptt.py:611-624); 'draft resume\|prepare my resume' prepare only (ptt.py:625-631) | Creates a new file state/resume-drafts/resume-NNNN.txt (exclusive create, mode 600; resume.py:55-68) | none | local check: dry_run at ptt.py:612, read_only only for 'save' at ptt.py:614 | hand-written at ptt.py:619-623 (save) and 627-631 (prepare), both with verified True and literal evidence |  |
| `window-start-lock-and-log` | window start (`voice-os` / `voice-os panel`, __main__.py:89 -> panel.py:256-292) | Creates/locks state/panel.lock (panel.py:269; lifecycle.py:164-176); redirects stdout/stderr to state/logs/panel.log when not on a terminal (panel.py:275-277; lifecycle.… | none | none: owner-allowed exception (policy.py:29-33) | none (life lines in panel.log, panel.py:280-290) |  |

### memory-store (1)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `context-expiry-after-steps` | after every step of every capability (Runtime._run's finally -> ContextStore.after -> sync -> expire, runtime.py:682, c… | The page the step opened and every note it changed are written through, and items whose time is up are removed, in ordinary mode in state/context.sqlite3 too (contextstore.py:1107-1126, 1163-1198)… | none | runs in every mode; in read-only and dry run on the in-memory copy only (no file when not persisting, contextstore.py:592-603) | none | `forget_context` |

### task-state (7)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `autopilot-continue-plan` | 'continue the plan\|resume the plan\|continue autopilot\|resume autopilot\|go on with the plan', or 'resume the task' w… | Restores the plan from state/autopilot.json and runs its rest; steps that may have happened re-run unasked when tier 0 (autopilot.py:456-460), otherwise after a 'resume_… | actor question 'resume_plan' only when a non-tier-0 step may have happened; else none | central policy fn: 'resume_plan' is DELEGATED, asked in both modes (policy.py:63-65); steps meet the gate | none for the plan; steps via Runtime._log |  |
| `multi-step-orchestration` | a sentence of several commands (agent.split_steps, ptt.py:737-739); 'long task ...' (longtask.py:282-301); autopilot ro… | Creates and moves task rows, step states, checkpoints and budgets in state/tasks.sqlite3 (orchestrator.py:212-215, 256-375; longtask.py:243-280); each step re-enters Act… | none for the task itself; each step's own gate | central: TaskStore(persist=persists(...)) keeps rows in memory in restricted modes (ptt.py:234, 313); Runtime.spec_for refuses tier >= 1 in read-only… | Runtime._log for steps; the task rows are the record |  |
| `startup-store-maintenance` | Actor construction (window: panel.py:325-350; CLI: __main__.py:254-277) | Marks tasks left running or waiting as interrupted (ptt.py:314); prunes and sets aside damaged schedule/context files (schedules.py:672-686) | none | central: the stores are built with persist=persists(...) (ptt.py:234, 275, 313; actorschedules.py:53) | none (a notice is said once, ptt.py:320-321) |  |
| `task-cancel` | 'cancel the task\|cancel my task\|drop the task' (ptt.py:109, 1242-1243) | Moves the task in hand or the newest unfinished one to cancelled (ptt.py:1286, 1305, 1310), refuses its waiting request (ptt.py:1290-1294), drops the autopilot plan and… | none | central only: the task store and plan file are session-only in restricted modes (ptt.py:234, 313, 350); no check of its own | none (the refused request goes to the approvals trail) |  |
| `task-forget` | 'forget my tasks\|forget my task history\|delete my task history\|clear my task history' (ptt.py:112, 1246-1247) | Deletes the stored tasks counted at ask time, with their budgets and confirmations (taskstore.py:558-) | actor question 'forget_tasks' tier 3, 'approve submit' (longtask.py:355-356) | local check: read_only longtask.py:351, dry_run longtask.py:353; and central question_refusal (policy.py:55-56, 86-92; ptt.py:1192) | none in audit.jsonl; only the question in the approvals trail (approvals.py:236-249) |  |
| `task-pause` | 'pause the task\|pause this task\|pause my task\|hold the task' (parse.py:525; supervise.py:212-226) | Holds the running task before its next step (supervise.py:291-297), or withdraws a waiting step's request and moves the task to interrupted (supervise.py:298-313 -> orch… | none | central only (session-only stores); no check of its own | none (the refused request goes to the approvals trail) |  |
| `task-resume-or-retry` | 'resume the task\|resume my task\|continue the task\|...' (ptt.py:105-108, 1237-1241); 'retry the failed step' (parse.p… | On approve: marks the left-out step skipped (with a 'found' confirmation when probed done), moves the task on or to completed, then runs the rest (longtask.py:371-382) | actor question 'resume_task' (longtask.py:361-362) | central policy fn: 'resume_task' is EFFECT, refused in both modes (policy.py:61-62, 86-92) | none for the resume bookkeeping; steps via Runtime._log |  |

### schedule (4)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `schedule-cancel` | 'cancel schedule one', 'cancel all reminders\|schedules\|my reminders ...', 'cancel the nine o clock reminder' (schedul… | Removes schedules from state/schedules.json (schedules.py:945-951); 'all' also cancels in-memory timers (actorschedules.py:363-370; everyday.py:150-162) | none (approval 'not_required', actorschedules.py:397) | local check: read_only actorschedules.py:358, dry_run actorschedules.py:360 | hand-written at actorschedules.py:396 |  |
| `schedule-create` | schedule words understood by schedules.understand (schedules.py:345), e.g. 'remind me in ten minutes to stretch', 'ever… | On approve writes the schedule into state/schedules.json (schedules.py:689-695, 938-943); an event schedule starts watching ~/Downloads (schedules.py:941-942) | actor question 'create_schedule' (actorschedules.py:314-319) | local check: read_only actorschedules.py:293, dry_run actorschedules.py:312; central question_refusal (policy.py:57-58); the book itself never writes… | hand-written at actorschedules.py:328 (failed write) and 333 |  |
| `schedule-fire` | the window's schedule thread every check (panel.py:805-807, 1361-1383 -> actorschedules.py:108-155) | Says due reminders; runs a due command through Runtime.command bound by Unattended (actorschedules.py:187-195, step path); moves the schedule on and records outcomes in… | none for the run; a tier >= 2 step asks its own approve and never spends a lease (runtime.py:625-630) | local check: a stored command is not run when the book does not persist (actorschedules.py:173-178) | hand-written run_schedule rows (actorschedules.py:248-260, append 251); the step via Runtime._log |  |
| `timers-in-memory` | 'set a timer for <n> minutes', 'remind me in <n> minutes to ...' when no schedule file is kept (command line, read-only… | Starts or cancels in-memory threading.Timer reminders that later speak (everyday.py:121-134, 164-165) | none | none needed: nothing is written (everyday.py:127; actorschedules.py:278-281) | none |  |

### settings (6)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `cli-bridge-settings-pair` | `voice-os bridge on\|off\|pair` (__main__.py:42-43, 66-67) | on/off: saves browser_bridge in settings.json (__main__.py:178-182); pair: creates the pairing token file state/browser-bridge.token if needed (bridge.py:289-306) | none (typed command) | none (__main__.py:66-67) | none |  |
| `gui-hands-free-switch` | Settings 'Hands-free: listen for commands' switch, the big Talk button, a left click on the orb (panel.py:601-605, 518-… | Saves hands_free in state/settings.json and starts or stops the listening thread (panel.py:1130-1140) | none (the click) | none: written in every mode, an owner-allowed exception (policy.py:29-35) | none |  |
| `gui-start-window-setting` | Settings 'Open this window when Layla starts' (panel.py:606-610) | Saves the 'ui' key in state/settings.json (panel.py:661-664) | none (the click) | none: owner-allowed exception (policy.py:29-35) | none |  |
| `listening-pause-resume` | 'pause\|pause listening' (ptt.py:67, 453-456), 'resume\|resume listening' (ptt.py:465-468), the window's Pause button (… | Sets actor.paused: while paused only 'Layla, resume' and stop words are heard (handsfree.py:288-292); the decoder switches grammar (panel.py:1198-1199) | none | none needed (in memory only) | none |  |
| `spoken-hands-free-switch` | layla.HANDS_FREE_ON / HANDS_FREE_OFF phrases, e.g. 'hands free on\|off', 'always listen' (layla.py:23-32; ptt.py:685-68… | Saves hands_free in state/settings.json (panel.py:1151-1153; layla.py:51-53) and, in the window, turns the microphone listening on or off (panel.py:1154 -> 1129-1141) | none | central (persists): panel.py:1148 and layla.py:49 save nothing when not persisting | none |  |
| `spoken-voice-choice` | 'ryan voice\|use ryan\|sound cloud voice', 'amy voice\|use layla\|your own voice ...' (layla.py:33-35, 65-66) | Changes the process-wide voice (speech._ACTIVE) and resets the speaking engine (speech.py:91-93) | none | none needed (in memory only) | none |  |

### process (4)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `agent-jobs-watch-adopt-prune` | window start (panel.py:802, 825-834); every running job's watcher thread (agentjobs.py:928-932) | Adopts jobs a killed Voice OS left running (watched again, stopped past their time limit), settles others as done/interrupted in job.json, ends a job that ran past JOB_S… | none (continuation of an approved start_agent_job) | central: Board(persist=keeps(ctx)) (agentjobs.py:1115); a restricted session neither adopts nor settles (agentjobs.py:793-796) | none | `start_agent_job` |
| `agent-pipeline-later-steps` | an approved start_agent_pipeline ('ask codex to ..., then ask claude code to ...'), steps 2..n | Starts each later step's agent CLI process from a background thread when the previous one answered (agentpipes.py:294, 318 -> agentjobs.Board.start Popen agentjobs.py:90… | the one 'approve submit' of start_agent_pipeline; none per later step | indirect: start_agent_pipeline is blocked in read-only and previewed in dry-run; boards persist by keeps (agentjobs.py:1115) | none: no Runtime._log record for steps 2..n; only the board/pipeline files | `start_agent_job` |
| `quit-ends-agent-jobs` | Quit in Settings (panel.py:611-614, 697-699), window destroyed, SIGTERM/SIGHUP/SIGINT (panel.py:821-822, 858-862) | Reads the jobs board from disk, ends every running coding-agent job and waits for it; marks running pipelines interrupted (agentpipes.py:459-474; agentjobs.py:1125-1129) | none | none by design | none | `cancel_agent_job` |
| `stop-halt` | stop words 'stop\|cancel\|cancel everything\|stop listening\|stop writing\|stop dictation\|stop dictating' (ptt.py:52-6… | Cancels every waiting approval and form request (ptt.py:1076, 1080), drops the autopilot plan and deletes state/autopilot.json (ptt.py:1078 -> autopilot.py:272-284), can… | none (Stop is never asked) | none by design; file saves follow central keeps/persists (agentjobs.py:1115; ptt.py:350) | none for halt itself; a running step logs 'cancelled' via Runtime._stopped (runtime.py:472-479) | `cancel_agent_job` |

### approval-state (5)

| Path | Trigger | What it does | Approval today | Mode handling | Audit | Twin |
|---|---|---|---|---|---|---|
| `approval-deadline-heard` | after every spoken reply in the window (panel.py:1053-1072) and after a schedule's run (actorschedules.py:211) | Restarts the waiting request's deadline once its question has been said in full (approvals.Broker.heard, approvals.py:129-143) | n/a | none | approvals trail: a 'heard' event (approvals.py:141, 236-261); no audit.jsonl row |  |
| `fix-loop-lease` | 'fix the failing tests\|fix the tests\|fix my tests\|make the tests pass' (ptt.py:116, 1244-1245) | Opens a lease (approvals.py:184-195) that lets run_tests/apply_change/undo_change run in this project without asking, up to 3 rounds / 600 s (autofix.py:25-29); the job… | actor question 'lease' (ptt.py:1371); the steps then spend the lease at the gate (runtime.py:625-630) | local check at ptt.py:1356 and central question_refusal ('lease' is EFFECT, policy.py:59-60) | lease events in the approvals trail (approvals.py:228-235); steps via Runtime._log with approval 'lease <id>'… | `run_tests` |
| `form-fill-preview` | 'fill this form [from my profile \| my <field> is <value> ...]' (forms.py:60, 466-468); 'change <field> to <value>' whi… | Reads the focused form through AT-SPI, opens a tier-2 'fill_form' request (forms.py:296-301) and appends form-draft metadata (field lengths, no values) to state/form-dra… | this path asks: broker.ask tier 2 (forms.py:297-301) | local check: read_only forms.py:487, dry_run forms.py:491; _change has none but is reached only while a fill waits | hand-written: FormSession._log (forms.py:686-714, append 699) |  |
| `prototype-private-runtime` | `voice-os listen`: 'computer, open <app>', 'download extension <name>', explain/search/read/plan words, approve/reject… | Runs registered capabilities (launch_application, focus_application, install_extension, ...) through a Runtime with its own Broker (engine.py:184-190, 222-230) and an in… | runtime step path, but the private broker's trail is in memory only | central gate inside the Runtime (runtime.py:587); DryInstaller in dry-run (engine.py:83-84) | Runtime._log into an AuditLog with no path: nothing reaches state/audit.jsonl | `launch_application` |
| `writer-revision-preview` | 'proofread that\|proofread\|clean up that\|clean up the draft' (ptt.py:519-522); 'replace <a> with <b>' outside field d… | Reads the whole Mousepad draft with ctrl+a/ctrl+c/End and a clipboard swap (writing.py:200, 347-376), then opens a tier-2 'replace_text' request in the shared broker (wr… | this path asks: broker.ask tier 2, 15 s (writing.py:217-220) | local check: dry_run or read_only at writing.py:194, before any key | hand-written: ptt.Actor._logged (ptt.py:1900), capability 'preview_revision'; the question goes to the approv… |  |
