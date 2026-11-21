# Final capability inventory

**Canonical for the release.** Every capability Voice OS can run, with its contract and its status. Built on
2026-11-21 from `docs/CAPABILITIES.md` at `19b68814`, which `scripts/capability_catalog.py` generates from
`voice_os.registry.CAPABILITIES` and which the gate's `catalog` check keeps equal to the registry. The one
capability that file leaves out, `install_extension`, is added to the registry when the browser runtime is built
(`src/voice_os/installcap.py:32`, contract at `installcap.py:203-216`) and is listed here from that contract.
The older summary in [RC1_REPORT.md §2](RC1_REPORT.md) (the registry at `c58b4c8`) is history; its totals match this
one.

Release check: this inventory is valid for the release commit only if `docs/CAPABILITIES.md` is unchanged since
`19b68814`. `git diff --stat 19b68814 <release> -- docs/CAPABILITIES.md src/voice_os/installcap.py` on the release
commit: @@FINAL:capability-catalog-diff (empty, or the list of changed capabilities)@@.

## How the status is decided

Two statuses per capability, because the evidence differs:

- **Contract.** The capability's declared tier, arguments, effects, category, reversibility, rollback, timeout and
  verification level. **VERIFIED** for every capability: the gate's `catalog` check (the file equals the registry)
  and `contracts` check (`tests/test_c1_contracts.py`, `tests/test_c1_owners.py`, `tests/test_c0_ratchets.py`; 56
  passed with 1,483 subtests at `19b68814`), and the capability-registry test area (124 passed) in the whole suite
  at `19b68814` (3,571 passed, 0 failed; `docs/verification/2026-11-21/AUTOMATED_VERIFICATION.md` on the local
  branch `verify/post-consolidation`).
- **Behaviour.** What the capability does on the real desktop, browser, files and network.
  - **PARTIAL**: automated against fakes and green at `19b68814`; the live check is MANUAL-PENDING.
  - **BLOCKED**: its live check cannot start, because a precondition is missing. Here that precondition is always
    the Firefox Bridge, which is not enabled or paired (live matrix row D1). The rule applied: category
    `browser-navigation` or `browser-interaction`, or target `tab` or `site`.
  - **VERIFIED** would need its live check done by Ahmad. No live check has been run by a person
    ([FINAL_ACCEPTANCE_MATRIX.md](FINAL_ACCEPTANCE_MATRIX.md)), so no capability's behaviour is VERIFIED.
    Even the tier-0 reads of Voice OS's own records (the agent board, memory recall, file-change history) appear in
    pending live procedures, so they stay PARTIAL too.

"Test files naming it" counts the `tests/test_*.py` files that contain the capability's name as a quoted string
(`"name"` or `'name'`). It is a lower bound on coverage, not a measure of it: a test can reach a capability through
a phrase without naming it. Every capability is named by at least one test file.

Tiers are computed in code (`registry.tier_for`) from the capability and its arguments; the column is the base tier.
22 capabilities can raise their tier from their arguments (`Capability.tier_of` set, counted with a read-only
import of `voice_os.registry` at `19b68814`; for example a picked result becomes tier 3 when it links to an installer,
`pagecontrol.pick_tier`), and `registry.tier_for` also raises a click by its label (a click on "send" is tier 3,
`registry.py:335-339`). 46 keep their replies private in the audit log (`Capability.private`).
Tier meanings: 0 reads; 1 reversible and ordinary; 2 waits for "approve"; 3 waits for "approve submit"; 4 never.

## Totals

160 capabilities: 159 in the registry (84 of them from 23 packs) and the installer.

| Base tier | 0 | 1 | 2 | 3 | Total |
|---|---:|---:|---:|---:|---:|
| Capabilities | 71 | 63 | 19 | 7 | 160 |

| Status | Contract | Behaviour |
|---|---:|---:|
| VERIFIED | 160 | 0 |
| PARTIAL (live pending) | – | 131 |
| BLOCKED (Bridge not paired) | – | 29 |

| Declared effect | Capabilities |
|---|---:|
| pointer | 60 |
| spawn | 42 |
| keys | 31 |
| network | 29 |
| file_write | 25 |
| cloud_send | 17 |
| clipboard | 13 |
| type | 8 |
| memory | 6 |
| signal | 5 |
| none (reads or computes only) | 51 |

Reversible: yes 109, partial 32, no 19. A rollback capability is named by 54. Verification level: the effect itself
84, delivery only 9, the capability's own reply 67.

## By category, and the live check that settles it

| Category | Tier 0 | Tier 1 | Tier 2 | Tier 3 | Total | BLOCKED | Live check (FINAL_ACCEPTANCE_MATRIX.md rows; HW = docs/HARDWARE_ACCEPTANCE_CHECKLIST.md) |
|---|---:|---:|---:|---:|---:|---:|---|
| desktop-app-control | 14 | 26 | 3 | 1 | 44 | 0 | C1–C5; E4, E5 (HW-2.2, HW-2.5, HW-4.8, HW-4.9) |
| search-information | 18 | 10 | 1 | 0 | 29 | 11 | B1, B4; the 11 web searches and page summaries wait for D2–D4 |
| filesystem | 17 | 4 | 7 | 0 | 28 | 0 | E7 (HW-2.6, HW-2.8); RC1 checklist §5 |
| browser-navigation | 0 | 14 | 0 | 0 | 14 | 14 | D2 (waits for D1) |
| system-configuration | 7 | 1 | 3 | 2 | 13 | 0 | RC1 checklist §3; C5 for the installer |
| agent-orchestration | 4 | 4 | 0 | 2 | 10 | 0 | E3 (HW-3.3, HW-4.2) |
| persistent-memory | 8 | 0 | 0 | 0 | 8 | 0 | HW-2.7 (across a restart); A13 |
| recovery-rollback | 0 | 0 | 5 | 0 | 5 | 0 | E7; RC1 checklist 3.2, 3.3, 3.6, 5.1 |
| browser-interaction | 2 | 1 | 0 | 1 | 4 | 4 | D3, D4 (wait for D1) |
| approval-cancellation | 1 | 2 | 0 | 0 | 3 | 0 | E2, E3, B5 (HW-4.3, HW-3.3) |
| clipboard | 0 | 1 | 0 | 0 | 1 | 0 | no row names it; C3 exercises the same keys and clipboard path |
| email-communication | 0 | 0 | 0 | 1 | 1 | 0 | E6 (HW-4.5, a disposable message only) |

Related platform properties that are not capabilities (from the live matrix): microphone recognition and spoken
replies are PENDING (A2–A13, B3); microphone disconnect is BLOCKED (needs a removable microphone, A6); local model
inference is BLOCKED by free memory (`./voice-os check`: not enough for `qwen3:4b`), and the cloud chain answers
the capabilities that use a model (method `model`, 10 capabilities).

## Every capability

Columns: base tier; declared effects; reversible; the capability that undoes it; verification level (`effect`: the
outcome is observed; `delivered`: delivery only; `self_reported`: the capability's reply); test files naming it;
contract status; behaviour status.

### agent-orchestration

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `agent_answer` | 0 | none | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `agent_board` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `compare_agent_answers` | 0 | none | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `pipeline_answer` | 0 | none | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `open_coding_agent` | 1 | keys, pointer, spawn | yes | – | effect | 4 | VERIFIED | PARTIAL |
| `propose_change` | 1 | cloud_send, file_write | partial | `discard_change` | self_reported | 4 | VERIFIED | PARTIAL |
| `propose_fix` | 1 | cloud_send, file_write | partial | `discard_change` | self_reported | 7 | VERIFIED | PARTIAL |
| `propose_tests` | 1 | cloud_send, file_write | partial | `discard_change` | self_reported | 4 | VERIFIED | PARTIAL |
| `start_agent_job` | 3 | cloud_send, spawn | partial | `cancel_agent_job` | delivered | 6 | VERIFIED | PARTIAL |
| `start_agent_pipeline` | 3 | cloud_send, spawn | partial | `cancel_agent_pipeline` | delivered | 6 | VERIFIED | PARTIAL |

### approval-cancellation

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `discard_change` | 0 | file_write | no | – | effect | 3 | VERIFIED | PARTIAL |
| `cancel_agent_job` | 1 | signal | no | – | effect | 5 | VERIFIED | PARTIAL |
| `cancel_agent_pipeline` | 1 | signal | no | – | effect | 3 | VERIFIED | PARTIAL |

### browser-interaction

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `read_page` | 0 | pointer | yes | – | self_reported | 5 | VERIFIED | BLOCKED |
| `read_selection` | 0 | clipboard, keys, pointer | yes | – | self_reported | 2 | VERIFIED | BLOCKED |
| `find_on_page` | 1 | keys, pointer, type | yes | – | self_reported | 4 | VERIFIED | BLOCKED |
| `submit_form` | 3 | keys, network | no | – | effect | 11 | VERIFIED | BLOCKED |

### browser-navigation

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `find_repository` | 1 | clipboard, keys, network, pointer, type | yes | `page_control` | effect | 1 | VERIFIED | BLOCKED |
| `open_again` | 1 | clipboard, keys, network, pointer, spawn | yes | – | effect | 4 | VERIFIED | BLOCKED |
| `open_best` | 1 | cloud_send, keys, network, pointer, spawn | partial | `page_control` | self_reported | 3 | VERIFIED | BLOCKED |
| `open_library` | 1 | network, pointer, spawn | yes | `page_control` | effect | 6 | VERIFIED | BLOCKED |
| `open_own_repositories` | 1 | clipboard, keys, network, pointer, type | yes | `page_control` | effect | 2 | VERIFIED | BLOCKED |
| `open_own_repository` | 1 | clipboard, keys, network, pointer, type | yes | `page_control` | effect | 4 | VERIFIED | BLOCKED |
| `open_readme` | 1 | clipboard, keys, network, pointer, type | yes | `page_control` | effect | 5 | VERIFIED | BLOCKED |
| `open_repository` | 1 | keys, network, pointer | yes | `page_control` | effect | 1 | VERIFIED | BLOCKED |
| `open_section` | 1 | network, pointer, spawn | yes | `page_control` | effect | 5 | VERIFIED | BLOCKED |
| `open_site` | 1 | network, pointer, spawn | yes | `page_control` | effect | 20 | VERIFIED | BLOCKED |
| `open_web_place` | 1 | clipboard, keys, network, pointer, spawn | partial | `page_control` | effect | 6 | VERIFIED | BLOCKED |
| `page_control` | 1 | keys, network, pointer | partial | `page_control` | effect | 13 | VERIFIED | BLOCKED |
| `pick_result` | 1 | keys, network, pointer, spawn | partial | `page_control` | effect | 11 | VERIFIED | BLOCKED |
| `switch_tab` | 1 | keys, pointer | yes | `page_control` | effect | 3 | VERIFIED | BLOCKED |

### clipboard

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `copy_selection` | 1 | clipboard, keys, pointer | no | – | effect | 4 | VERIFIED | PARTIAL |

### desktop-app-control

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `app_status` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `choose_option` | 0 | cloud_send, pointer | partial | – | self_reported | 4 | VERIFIED | PARTIAL |
| `hide_details` | 0 | none | yes | `show_details` | effect | 4 | VERIFIED | PARTIAL |
| `hide_hints` | 0 | none | yes | `show_hints` | effect | 4 | VERIFIED | PARTIAL |
| `inspect_active_window` | 0 | none | yes | – | effect | 6 | VERIFIED | PARTIAL |
| `list_controls` | 0 | none | yes | – | self_reported | 4 | VERIFIED | PARTIAL |
| `list_key_actions` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `list_windows` | 0 | none | yes | – | self_reported | 12 | VERIFIED | PARTIAL |
| `locate_control` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `media_status` | 0 | none | yes | – | effect | 3 | VERIFIED | PARTIAL |
| `read_options` | 0 | none | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `screen_report` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `show_details` | 0 | none | yes | `hide_details` | effect | 4 | VERIFIED | PARTIAL |
| `show_hints` | 0 | none | yes | `hide_hints` | effect | 4 | VERIFIED | PARTIAL |
| `click_control` | 1 | pointer | no | – | delivered | 18 | VERIFIED | PARTIAL |
| `click_hint` | 1 | pointer | no | – | delivered | 9 | VERIFIED | PARTIAL |
| `click_pointer` | 1 | pointer | no | – | delivered | 6 | VERIFIED | PARTIAL |
| `describe_screen` | 1 | cloud_send | partial | – | self_reported | 3 | VERIFIED | PARTIAL |
| `focus_application` | 1 | pointer, spawn | yes | `key_action` | effect | 3 | VERIFIED | PARTIAL |
| `key_action` | 1 | keys, pointer | partial | `key_action` | delivered | 13 | VERIFIED | PARTIAL |
| `launch_application` | 1 | pointer, spawn | yes | `close_window` | effect | 16 | VERIFIED | PARTIAL |
| `media_control` | 1 | network, spawn | partial | `media_control` | effect | 7 | VERIFIED | PARTIAL |
| `media_seek` | 1 | spawn | yes | `media_seek` | effect | 6 | VERIFIED | PARTIAL |
| `menu_key` | 1 | keys, pointer | yes | `menu_key` | delivered | 5 | VERIFIED | PARTIAL |
| `move_pointer` | 1 | pointer | yes | `move_pointer` | effect | 3 | VERIFIED | PARTIAL |
| `nudge_pointer` | 1 | pointer | yes | `nudge_pointer` | effect | 5 | VERIFIED | PARTIAL |
| `open_console` | 1 | spawn | yes | – | effect | 5 | VERIFIED | PARTIAL |
| `open_editor_settings` | 1 | keys | yes | – | effect | 3 | VERIFIED | PARTIAL |
| `open_extension_page` | 1 | spawn | yes | – | effect | 3 | VERIFIED | PARTIAL |
| `open_file` | 1 | pointer, spawn | yes | – | effect | 5 | VERIFIED | PARTIAL |
| `open_file_here` | 1 | pointer, spawn | yes | – | self_reported | 4 | VERIFIED | PARTIAL |
| `open_folder` | 1 | pointer, spawn | yes | – | effect | 3 | VERIFIED | PARTIAL |
| `open_folder_for` | 1 | cloud_send, pointer, spawn | partial | – | self_reported | 4 | VERIFIED | PARTIAL |
| `open_here` | 1 | keys, pointer, spawn | yes | `key_action` | self_reported | 3 | VERIFIED | PARTIAL |
| `open_installed_app` | 1 | pointer, spawn | yes | `close_window` | effect | 4 | VERIFIED | PARTIAL |
| `open_option` | 1 | keys, network, pointer, spawn | partial | `page_control` | self_reported | 8 | VERIFIED | PARTIAL |
| `open_project` | 1 | pointer, spawn | yes | – | effect | 5 | VERIFIED | PARTIAL |
| `press_keys` | 1 | keys, pointer | no | – | delivered | 10 | VERIFIED | PARTIAL |
| `scroll_pointer` | 1 | keys, pointer | yes | `scroll_pointer` | delivered | 3 | VERIFIED | PARTIAL |
| `window_control` | 1 | pointer | yes | `window_control` | effect | 8 | VERIFIED | PARTIAL |
| `close_window` | 2 | pointer | no | – | effect | 20 | VERIFIED | PARTIAL |
| `restart_app` | 2 | pointer, signal, spawn | partial | – | effect | 4 | VERIFIED | PARTIAL |
| `stop_app` | 2 | signal | partial | `launch_application` | effect | 4 | VERIFIED | PARTIAL |
| `force_stop_app` | 3 | signal | no | – | effect | 4 | VERIFIED | PARTIAL |

### email-communication

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `send_message` | 3 | clipboard, cloud_send, keys, type | no | – | effect | 8 | VERIFIED | PARTIAL |

### filesystem

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `explain_project` | 0 | none | yes | – | effect | 2 | VERIFIED | PARTIAL |
| `file_changes` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `find_folder` | 0 | cloud_send | partial | – | self_reported | 3 | VERIFIED | PARTIAL |
| `find_home_file` | 0 | none | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `find_in_files` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `latest_file` | 0 | none | yes | – | self_reported | 4 | VERIFIED | PARTIAL |
| `list_desktop` | 0 | none | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `list_files` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `list_here` | 0 | keys, pointer | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `list_subfolders` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `main_file` | 0 | none | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `plan_change` | 0 | none | yes | – | effect | 2 | VERIFIED | PARTIAL |
| `read_document` | 0 | none | yes | – | effect | 2 | VERIFIED | PARTIAL |
| `recent_downloads` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `run_command` | 0 | file_write, network, spawn | partial | – | effect | 5 | VERIFIED | PARTIAL |
| `search_approved_files` | 0 | none | yes | – | effect | 6 | VERIFIED | PARTIAL |
| `show_change` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `create_file` | 1 | file_write | yes | – | effect | 6 | VERIFIED | PARTIAL |
| `create_folder` | 1 | file_write | yes | – | effect | 6 | VERIFIED | PARTIAL |
| `open_desktop_folder` | 1 | pointer, spawn | yes | `close_window` | effect | 4 | VERIFIED | PARTIAL |
| `save_report` | 1 | file_write | yes | – | effect | 2 | VERIFIED | PARTIAL |
| `apply_change` | 2 | file_write, spawn | partial | `undo_change` | effect | 6 | VERIFIED | PARTIAL |
| `move_download` | 2 | file_write | yes | `move_back` | effect | 8 | VERIFIED | PARTIAL |
| `move_files` | 2 | file_write | yes | `undo_files` | effect | 4 | VERIFIED | PARTIAL |
| `organize_files` | 2 | file_write | yes | `undo_files` | effect | 6 | VERIFIED | PARTIAL |
| `rename_files` | 2 | file_write | yes | `undo_files` | effect | 4 | VERIFIED | PARTIAL |
| `run_tests` | 2 | file_write, spawn | no | – | effect | 13 | VERIFIED | PARTIAL |
| `save_summary_file` | 2 | file_write | yes | – | effect | 8 | VERIFIED | PARTIAL |

### persistent-memory

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `clear_task_context` | 0 | memory | no | – | effect | 5 | VERIFIED | PARTIAL |
| `correct_remembered_place` | 0 | memory | partial | – | effect | 3 | VERIFIED | PARTIAL |
| `correct_wrong_memory` | 0 | memory | no | – | effect | 3 | VERIFIED | PARTIAL |
| `forget_context` | 0 | memory | no | – | self_reported | 4 | VERIFIED | PARTIAL |
| `forget_last` | 0 | memory | no | – | effect | 8 | VERIFIED | PARTIAL |
| `forget_project_context` | 0 | memory | no | – | effect | 3 | VERIFIED | PARTIAL |
| `recall_activity` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `recall_context` | 0 | none | yes | – | self_reported | 4 | VERIFIED | PARTIAL |

### recovery-rollback

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `move_back` | 2 | file_write | yes | – | effect | 4 | VERIFIED | PARTIAL |
| `undo_change` | 2 | file_write | partial | `apply_change` | effect | 6 | VERIFIED | PARTIAL |
| `undo_editor_setting` | 2 | file_write | yes | `set_editor_setting` | effect | 2 | VERIFIED | PARTIAL |
| `undo_files` | 2 | file_write | yes | – | effect | 4 | VERIFIED | PARTIAL |
| `undo_os_setting` | 2 | file_write, spawn | yes | `set_os_setting` | effect | 3 | VERIFIED | PARTIAL |

### search-information

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `cli_answer` | 0 | spawn | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `describe_editor_extension` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `editor_extension_commands` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `explain_failures` | 0 | cloud_send | partial | – | self_reported | 3 | VERIFIED | PARTIAL |
| `explain_file` | 0 | cloud_send | partial | – | self_reported | 4 | VERIFIED | PARTIAL |
| `list_editor_extensions` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `list_first_results` | 0 | keys, network, pointer | yes | – | self_reported | 2 | VERIFIED | BLOCKED |
| `list_results` | 0 | keys, network, pointer | yes | – | self_reported | 2 | VERIFIED | BLOCKED |
| `project_changes` | 0 | none | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `project_tech` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `read_explorer` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `read_report` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `read_status_bar` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `read_window_tabs` | 0 | none | yes | – | self_reported | 2 | VERIFIED | PARTIAL |
| `summarize_it` | 0 | clipboard, cloud_send, keys, pointer | partial | – | self_reported | 7 | VERIFIED | BLOCKED |
| `summarize_page` | 0 | clipboard, cloud_send, keys, pointer | partial | – | self_reported | 5 | VERIFIED | BLOCKED |
| `test_results` | 0 | none | yes | – | self_reported | 3 | VERIFIED | PARTIAL |
| `where_am_i` | 0 | none | yes | – | self_reported | 4 | VERIFIED | PARTIAL |
| `explain_architecture` | 1 | cloud_send | partial | – | self_reported | 5 | VERIFIED | PARTIAL |
| `project_summary` | 1 | file_write, pointer, spawn | yes | – | effect | 3 | VERIFIED | PARTIAL |
| `search_docs` | 1 | network, pointer, spawn | partial | – | effect | 2 | VERIFIED | BLOCKED |
| `search_github` | 1 | network, pointer, spawn | yes | `page_control` | effect | 5 | VERIFIED | BLOCKED |
| `search_here` | 1 | clipboard, keys, network, pointer, type | partial | – | self_reported | 3 | VERIFIED | PARTIAL |
| `search_maps` | 1 | network, pointer, spawn | yes | `page_control` | effect | 5 | VERIFIED | BLOCKED |
| `search_research` | 1 | network, pointer, spawn | partial | – | effect | 5 | VERIFIED | BLOCKED |
| `search_site` | 1 | network, pointer, spawn | yes | `page_control` | effect | 6 | VERIFIED | BLOCKED |
| `search_web` | 1 | network, pointer, spawn | yes | `page_control` | effect | 8 | VERIFIED | BLOCKED |
| `search_web_site` | 1 | network, pointer, spawn | yes | `page_control` | effect | 5 | VERIFIED | BLOCKED |
| `explain_with_claude` | 2 | cloud_send | no | – | self_reported | 4 | VERIFIED | PARTIAL |

### system-configuration

| Capability | Tier | Effects | Reversible | Rollback | Verification | Test files naming it | Contract | Behaviour |
|---|---:|---|---|---|---|---:|---|---|
| `editor_extension_settings` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `list_os_settings` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `read_editor_setting` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `read_os_setting` | 0 | none | yes | – | self_reported | 1 | VERIFIED | PARTIAL |
| `system_status` | 0 | none | yes | – | effect | 5 | VERIFIED | PARTIAL |
| `theme_status` | 0 | none | yes | – | self_reported | 4 | VERIFIED | PARTIAL |
| `volume_status` | 0 | none | yes | – | effect | 4 | VERIFIED | PARTIAL |
| `set_volume` | 1 | spawn | yes | `set_volume` | effect | 5 | VERIFIED | PARTIAL |
| `set_editor_setting` | 2 | file_write | yes | `undo_editor_setting` | effect | 2 | VERIFIED | PARTIAL |
| `set_os_setting` | 2 | file_write, spawn | yes | `undo_os_setting` | effect | 3 | VERIFIED | PARTIAL |
| `use_option` | 2 | clipboard, keys, pointer, type | yes | `use_option` | self_reported | 3 | VERIFIED | PARTIAL |
| `install_extension` | 3 | file_write, network, pointer, spawn | partial | – | effect | 6 | VERIFIED | PARTIAL |
| `install_option` | 3 | file_write, network, pointer | partial | – | self_reported | 5 | VERIFIED | PARTIAL |
