# Modules and tests by plane, boundary and category

Collected: 2434 tests collected in 3.80s. Test files with collected cases: 121. Modules classified: 123 of 123.

## Test inventory by category (scripts/test_report.py CATEGORIES)

| category | files listed | files collected | test cases |
|---|---:|---:|---:|
| unit | 39 | 39 | 635 |
| integration | 13 | 13 | 270 |
| speech | 10 | 10 | 241 |
| browser | 15 | 15 | 296 |
| memory | 3 | 3 | 94 |
| safety | 33 | 33 | 676 |
| agents | 8 | 8 | 222 |
| **all** | 121 | 121 | 2434 |

Collected files in no category: none. Listed files with no collected case: none.

## By primary plane

| group | modules | lines | implemented | partial | experimental | test files importing one | test cases in them |
|---|---:|---:|---:|---:|---:|---:|---:|
| P01 Human Interaction | 18 | 9147 | 16 | 0 | 2 | 45 | 1115 |
| P02 Intent and Goal Understanding | 5 | 3610 | 5 | 0 | 0 | 35 | 1005 |
| P03 Cognitive Intelligence | 9 | 4035 | 9 | 0 | 0 | 31 | 540 |
| P04 Autonomous Planning | 7 | 3077 | 6 | 1 | 0 | 14 | 329 |
| P05 Multi-Agent Orchestration | 5 | 2888 | 3 | 2 | 0 | 8 | 202 |
| P06 Security and Governance | 5 | 2637 | 4 | 1 | 0 | 61 | 1432 |
| P07 Autonomous Execution Kernel (incl. application adapters) | 46 | 22589 | 43 | 3 | 0 | 93 | 2044 |
| P08 Perception and World State | 12 | 6523 | 11 | 1 | 0 | 37 | 1113 |
| P09 Verification and Evaluation | 3 | 582 | 2 | 1 | 0 | 6 | 105 |
| P10 Memory and Knowledge | 4 | 2249 | 2 | 1 | 1 | 12 | 230 |
| P12 Observability and System Management | 3 | 613 | 2 | 1 | 0 | 26 | 667 |
| X Cross-plane (contracts, loaders, helpers) | 6 | 936 | 5 | 1 | 0 | 33 | 656 |

With secondary planes (a module counts for its primary and every listed other plane):

| plane | modules (primary + secondary) | test files importing one | test cases in them |
|---|---:|---:|---:|
| P01 | 27 | 56 | 1412 |
| P02 | 7 | 48 | 1265 |
| P03 | 16 | 38 | 867 |
| P04 | 11 | 47 | 1123 |
| P05 | 7 | 43 | 1136 |
| P06 | 32 | 105 | 2205 |
| P07 | 60 | 107 | 2222 |
| P08 | 21 | 58 | 1481 |
| P09 | 13 | 67 | 1553 |
| P10 | 10 | 74 | 1571 |
| P11 | 1 | 1 | 12 |
| P12 | 9 | 55 | 1357 |
| X | 6 | 33 | 656 |

## By proposed repository boundary (directive section 8)

| group | modules | lines | implemented | partial | experimental | test files importing one | test cases in them |
|---|---:|---:|---:|---:|---:|---:|---:|
| - | 1 | 3 | 1 | 0 | 0 | 0 | 0 |
| adapters/browser | 13 | 8222 | 12 | 1 | 0 | 41 | 823 |
| adapters/coding | 9 | 2481 | 9 | 0 | 0 | 17 | 333 |
| adapters/desktop | 15 | 7843 | 15 | 0 | 0 | 47 | 1216 |
| adapters/filesystem | 8 | 3020 | 8 | 0 | 0 | 9 | 202 |
| adapters/system | 1 | 517 | 1 | 0 | 0 | 1 | 21 |
| adapters/writing | 2 | 588 | 2 | 0 | 0 | 2 | 15 |
| agents | 3 | 2386 | 1 | 2 | 0 | 6 | 172 |
| cognition | 6 | 2964 | 6 | 0 | 0 | 26 | 452 |
| configuration | 3 | 576 | 3 | 0 | 0 | 23 | 548 |
| contracts | 3 | 728 | 2 | 1 | 0 | 24 | 447 |
| dashboard | 2 | 2327 | 2 | 0 | 0 | 10 | 370 |
| execution | 5 | 1789 | 5 | 0 | 0 | 62 | 1450 |
| interaction | 19 | 9240 | 16 | 0 | 3 | 55 | 1360 |
| kernel | 7 | 4371 | 5 | 2 | 0 | 32 | 740 |
| memory | 3 | 2045 | 2 | 1 | 0 | 6 | 120 |
| observability | 2 | 357 | 1 | 1 | 0 | 23 | 571 |
| planning | 7 | 2878 | 6 | 1 | 0 | 20 | 445 |
| security | 5 | 2637 | 4 | 1 | 0 | 61 | 1432 |
| verification | 2 | 351 | 1 | 1 | 0 | 2 | 16 |
| world_state | 7 | 3563 | 6 | 1 | 0 | 17 | 646 |

## Reachability (runtime edges: module-level, deferred, packs.MODULES)

- from __main__: 121 of 123 modules
- from panel: 120 of 123 modules
- from ptt: 109 of 123 modules
- from runtime: 92 of 123 modules
- from registry: 87 of 123 modules
- from autopilot: 109 of 123 modules
- not reachable from __main__: ['__init__', 'xping']

## Boundary-level dependencies (module-level + deferred edges, between different boundaries)

| from | to | module edges |
|---|---|---:|
| interaction | adapters | 48 |
| security | adapters | 31 |
| adapters | interaction | 27 |
| adapters | execution | 17 |
| adapters | security | 16 |
| adapters | configuration | 14 |
| adapters | contracts | 14 |
| adapters | world_state | 13 |
| dashboard | interaction | 10 |
| interaction | configuration | 10 |
| adapters | cognition | 9 |
| interaction | kernel | 9 |
| interaction | planning | 9 |
| kernel | interaction | 9 |
| world_state | adapters | 9 |
| dashboard | adapters | 8 |
| cognition | adapters | 6 |
| cognition | configuration | 6 |
| interaction | cognition | 6 |
| kernel | contracts | 6 |
| kernel | execution | 6 |
| kernel | security | 6 |
| memory | adapters | 6 |
| security | world_state | 6 |
| adapters | verification | 5 |

Boundary pairs that import each other: 29: adapters<->agents, adapters<->cognition, adapters<->contracts, adapters<->execution, adapters<->interaction, adapters<->kernel, adapters<->memory, adapters<->planning, adapters<->security, adapters<->verification, adapters<->world_state, cognition<->execution, cognition<->interaction, cognition<->security, cognition<->world_state, contracts<->interaction, contracts<->security, dashboard<->interaction, execution<->planning, execution<->security, execution<->world_state, interaction<->kernel, interaction<->planning, interaction<->security, interaction<->world_state, kernel<->planning, memory<->security, observability<->security, security<->world_state

What the `contracts` modules import: contracts -> dictation, pagecontrol, targets; packs -> contracts; task -> contracts

What the `security` modules import: approvals -> paths; files -> controls, paths, sites; policy -> nothing; registry -> agents, apps, assistant, awareness, browse, clicks, codehelp, commands, contracts, controls, copying, desktop, devtools, dictation, editor, files, fixes, folders, homefiles, llm, makefiles, media, memwatch, menus, organize, packs, pagecontrol, patches, perception, projectreport, projects, recall, report, research, sites, sysinfo, testgen, windows; targets -> agentjobs, agentpipes, contracts, desktop, dictation, folders, keyactions, makefiles, options, pagecontrol, procctl, projects, registry, windows

## Test files by category with case counts

- **unit**: a11y_focus 10, a11y_target_scope 5, aios 12, appcatalog 24, choose 36, cli_flags 2, clicks 52, clispeak 21, context 51, contracts 12, controls 36, copying 7, draft 2, extract 8, folderpick 10, hints 49, homefiles 15, m2 16, m6 17, makefiles 13, memwatch 9, menus 10, models 12, morning_setup 8, orb 39, packs 4, perception 22, plan_eval 12, planning 11, projectreport 7, projects 26, resultlist 5, resume 3, routes 10, size_budget 1, taskplan 11, visualcheck 9, voice_os 26, windows 12
- **integration**: action_specs 27, benchmark 16, engine 48, fileagent 12, longtask 19, observed 21, orchestrator 20, perception_paths 26, phase7_flow 3, reliability 4, scenario 6, schedules 42, supervise 26
- **speech**: dictation 47, fuzzy 28, handsfree 32, layla 25, m1 21, m4 21, parse_golden 1, readiness 15, voice_conditions 41, voice_regression 10
- **browser**: addon_js 14, addon_prompt 30, bridge 12, bridge_protocol 32, bridge_results 27, browse 27, browser_trials 1, m3 46, m5 14, pagedraft 6, pageverify 7, sourcelinks 9, webcatalog 22, webplace 30, webresults 19
- **memory**: contextstore 52, recall 4, remember 38
- **safety**: approvals 20, audit_log 5, bound_targets 36, cancel_safety 14, cloud_route 25, capability_contract 18, click_context 12, click_tiers 5, commands 18, cross_safety 4, faults 7, file_window_targeting 13, fileops 60, fixes 13, form_fill_target 25, form_submit 18, form_target 32, injection 8, keyactions 100, organize 18, patch_safety 14, patches 11, prepared_specs 5, private_state 17, procctl 38, revision 14, save_check 8, secret_withholding 24, send_verification 25, step_tokens 20, target_binding 17, target_faults 6, task_approvals 26
- **agents**: agentjobs 63, agentpipes 30, assistant 16, autofix 9, autonomy 60, codehelp 20, deepseek_routes 18, devtools 6
