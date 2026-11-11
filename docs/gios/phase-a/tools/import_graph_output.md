# voice_os import graph (123 modules, 58886 lines)

Edges: 438 module, 174 deferred, 3 typing, 20 dynamic; 635 total. Test files scanned: 125.

Pack modules loaded dynamically by packs.packs(): agentjobs, agentpipes, appcatalog, choose, clispeak, context, desktopitems, fileagent, fileops, folderpick, hints, keyactions, orb, perception, procctl, remember, resultlist, termagents, webcatalog, webplace

## Strongly connected components, module-level imports only

None: this graph is acyclic.

## Strongly connected components, module-level + deferred imports

- (56) agent, agentjobs, agentpipes, appcatalog, assistant, awareness, browse, choose, clicks, codehelp, commands, context, contextstore, contracts, controls, copying, devtools, dictation, editor, fileagent, filejournal, fileplan, files, fixes, folderpick, folders, hints, homefiles, keyactions, llm, makefiles, media, menus, options, organize, packs, pagecontrol, pageverify, parse, patches, patchfiles, perception, procctl, projectreport, projects, registry, research, schedules, sites, targets, taskplan, termagents, testgen, webcatalog, webplace, windows
- (3) autopilot, ptt, stepcheck
- (2) listen, panel

## Strongly connected components, module-level + deferred + dynamic (packs.MODULES)

- (62) agent, agentjobs, agentpipes, appcatalog, assistant, awareness, browse, choose, clicks, clispeak, codehelp, commands, context, contextstore, contracts, controls, copying, desktopitems, devtools, dictation, editor, fileagent, filejournal, fileops, fileplan, files, fixes, folderpick, folders, hints, homefiles, keyactions, llm, makefiles, media, menus, options, orb, organize, packs, pagecontrol, pageverify, parse, patches, patchfiles, perception, procctl, projectreport, projects, registry, remember, research, resultlist, schedules, sites, targets, taskplan, termagents, testgen, webcatalog, webplace, windows
- (3) autopilot, ptt, stepcheck
- (2) listen, panel

## Strongly connected components, added only by TYPE_CHECKING imports (to module-level)

- (2) actorschedules, ptt

## Hubs: top 20 by fan-in (modules importing it, runtime edges)

| module | lines | fan-in | fan-out | test files importing it |
|---|---:|---:|---:|---:|
| paths | 120 | 36 | 0 | 9 |
| files | 983 | 27 | 3 | 34 |
| packs | 129 | 26 | 21 | 3 |
| cancel | 186 | 25 | 0 | 60 |
| dictation | 1386 | 25 | 4 | 7 |
| llm | 876 | 21 | 5 | 8 |
| contracts | 548 | 18 | 3 | 16 |
| pagecontrol | 1279 | 18 | 8 | 16 |
| text | 85 | 18 | 0 | 2 |
| projects | 285 | 16 | 4 | 2 |
| controls | 1415 | 15 | 11 | 12 |
| apps | 199 | 14 | 3 | 6 |
| screen | 593 | 14 | 4 | 17 |
| sites | 2368 | 13 | 10 | 6 |
| desktop | 438 | 12 | 1 | 11 |
| parse | 830 | 12 | 11 | 28 |
| report | 200 | 11 | 1 | 11 |
| folders | 108 | 10 | 1 | 1 |
| a11y | 700 | 9 | 0 | 8 |
| assistant | 352 | 8 | 5 | 20 |

## Hubs: top 20 by fan-out (module + deferred [+ dynamic])

| module | lines | fan-out | fan-in |
|---|---:|---|---:|
| ptt | 1945 | 36 + 10 | 3 |
| registry | 1150 | 38 + 0 | 7 |
| panel | 1397 | 24 + 7 | 2 |
| __main__ | 387 | 8 + 16 | 0 |
| runtime | 1261 | 19 + 4 | 5 |
| packs | 129 | 1 + 0 + 20 | 26 |
| engine | 240 | 11 + 3 | 2 |
| targets | 225 | 1 + 13 | 2 |
| choose | 1258 | 5 + 6 | 3 |
| codehelp | 344 | 3 + 8 | 4 |
| controls | 1415 | 4 + 7 | 15 |
| keyactions | 1922 | 8 + 3 | 6 |
| parse | 830 | 9 + 2 | 12 |
| sites | 2368 | 8 + 2 | 13 |
| agentjobs | 1329 | 3 + 6 | 5 |
| installcap | 207 | 9 + 0 | 3 |
| remember | 720 | 3 + 6 | 1 |
| awareness | 164 | 5 + 3 | 2 |
| clispeak | 517 | 4 + 4 | 1 |
| fileops | 722 | 7 + 1 | 2 |

## Every module

| module | lines | imports (module level) | imports (deferred only) | typing only | imported by | tests |
|---|---:|---|---|---|---:|---:|
| __init__ | 3 | - | - | - | 0 | 0 |
| __main__ | 387 | audit, autopilot, engine, listen, llm, paths, speech, stt | a11y, assistant, bridge, cancel, desktop, files, installcap, lifecycle, media, memwatch, panel, ptt, report, screen, sysinfo, webresults | - | 0 | 7 |
| a11y | 700 | - | - | - | 9 | 8 |
| actorschedules | 384 | approvals, cancel, everyday, runtime, schedules | - | ptt | 1 | 0 |
| agent | 166 | - | apps, controls, parse | - | 5 | 8 |
| agentjobs | 1329 | cancel, packs, paths | commands, devtools, fileagent, llm, options, projects | - | 5 | 5 |
| agentpipes | 949 | agentjobs, cancel, packs, paths | - | - | 4 | 1 |
| agents | 122 | apps | - | - | 3 | 2 |
| amo | 153 | text | - | - | 3 | 3 |
| appcatalog | 608 | apps, memwatch, packs | - | - | 5 | 6 |
| approvals | 261 | paths | - | - | 5 | 6 |
| apps | 199 | cancel, desktop, text | - | - | 14 | 6 |
| assistant | 352 | files, models, paths, projects | llm | - | 8 | 20 |
| audit | 160 | contracts, files, paths | - | - | 5 | 22 |
| autofix | 108 | contracts | devtools | - | 1 | 1 |
| autopilot | 1092 | contracts, llm, paths, stepcheck, taskplan | packs, recipes | - | 3 | 8 |
| awareness | 164 | browse, contracts, dictation, files, pagecontrol | assistant, llm, report | - | 2 | 1 |
| bridge | 656 | a11y, paths | dictation | - | 2 | 11 |
| browse | 556 | pagecontrol, paths, screen, sites, webcatalog | projects | - | 4 | 1 |
| cancel | 186 | - | - | - | 25 | 60 |
| choose | 1258 | clicks, dictation, options, packs, pagecontrol | a11y, fileagent, folderpick, keyactions, llm, report | - | 3 | 1 |
| clicks | 703 | a11y, cancel, dictation, screen, visualcheck | - | - | 6 | 3 |
| clireadings | 420 | - | - | - | 1 | 1 |
| clispeak | 517 | apps, clireadings, packs, text | commands, controls, files, projects | - | 1 | 1 |
| codehelp | 344 | assistant, extract, files | browse, devtools, fixes, llm, pagecontrol, patches, projects, report | - | 4 | 5 |
| commands | 595 | cancel, devtools, files, paths, projects | llm | - | 5 | 7 |
| context | 1609 | contracts, dictation, packs, research, screen | files, sites | - | 3 | 1 |
| contextstore | 1234 | paths | files, llm, pagecontrol | report | 5 | 4 |
| contracts | 548 | - | dictation, pagecontrol, targets | - | 18 | 16 |
| controls | 1415 | agents, packs, research, text | agent, apps, clicks, hints, keyactions, menus, windows | - | 15 | 12 |
| copying | 79 | dictation | - | - | 3 | 2 |
| desktop | 438 | motion | - | - | 12 | 11 |
| desktopitems | 179 | folders, packs | - | - | 1 | 2 |
| devtools | 231 | cancel, files, paths, projects | - | - | 7 | 4 |
| dictate | 205 | a11y, desktop, dictation, screen, session, text | - | - | 1 | 1 |
| dictation | 1386 | pagecontrol, termagents, text, writing | - | - | 25 | 7 |
| draft | 31 | text | - | - | 1 | 1 |
| editor | 120 | contextstore, dictation, files, patches, projects | - | - | 1 | 2 |
| engine | 240 | a11y, amo, appcatalog, desktop, dictate, extension, parse, runtime, screen, session, text | audit, cancel, installcap | - | 2 | 5 |
| everyday | 168 | - | controls | - | 3 | 1 |
| extension | 704 | amo, desktop, paths, screen | cancel, pagecontrol | - | 2 | 4 |
| extract | 86 | - | - | - | 2 | 1 |
| fileagent | 812 | contextstore, options, packs | folderpick, folders, registry | - | 6 | 3 |
| filejournal | 695 | cancel, fileplan, paths | - | - | 2 | 2 |
| fileops | 722 | cancel, fileagent, filejournal, fileplan, options, packs, paths | folders | - | 2 | 1 |
| fileplan | 642 | fileagent, paths | files | - | 3 | 2 |
| files | 983 | controls, paths, sites | - | - | 27 | 34 |
| fixes | 232 | devtools, files, patches, patchfiles | llm | - | 2 | 1 |
| folderpick | 527 | folders, options, packs | a11y, choose, dictation, keyactions | - | 4 | 2 |
| folders | 108 | dictation | - | - | 10 | 1 |
| forms | 1079 | approvals, cancel, pagecontrol, paths, text | - | - | 1 | 7 |
| fuzzy | 682 | apps, controls, parse, paths, text | registry, taskplan | - | 1 | 2 |
| handsfree | 356 | parse, text | agent, appcatalog, autopilot, webcatalog, webplace | - | 1 | 4 |
| hints | 694 | clicks, dictation, packs, pagecontrol, screen, visualcheck | files | - | 3 | 2 |
| homefiles | 190 | files, folders, patches | - | - | 2 | 1 |
| installcap | 207 | amo, cancel, extension, parse, registry, runtime, screen, task, text | - | - | 3 | 5 |
| keyactions | 1922 | clicks, dictation, packs, pagecontrol, screen, text, visualcheck, windows | context, files, projects | - | 6 | 5 |
| layla | 78 | lifecycle, speech | - | - | 3 | 1 |
| lifecycle | 256 | paths | - | - | 3 | 5 |
| listen | 303 | engine | panel, parse | - | 2 | 3 |
| llm | 876 | assistant, cancel, files, paths, report | - | - | 21 | 8 |
| longtask | 365 | agent, controls, makefiles, parse, taskstore | - | - | 2 | 1 |
| makefiles | 291 | files, folders | report | - | 3 | 1 |
| media | 397 | controls | - | - | 3 | 2 |
| memwatch | 197 | paths | - | - | 6 | 2 |
| menus | 180 | dictation, visualcheck | - | - | 2 | 0 |
| models | 288 | paths | - | - | 1 | 1 |
| motion | 102 | paths | - | - | 1 | 3 |
| options | 582 | - | taskplan | - | 8 | 9 |
| orb | 930 | dictation, packs | - | - | 2 | 3 |
| orchestrator | 490 | contracts, recovery, snapshot, taskstore | - | - | 1 | 4 |
| organize | 191 | filejournal, fileplan, folders, homefiles | - | - | 2 | 1 |
| packs | 129 | contracts | agentjobs, agentpipes, appcatalog, choose, clispeak, context, desktopitems, fileagent, fileops, folderpick, hints, keyactions, orb, perception, procctl, remember, resultlist, termagents, webcatalog, webplace (dynamic: packs.MODULES) | - | 26 | 3 |
| pagecontrol | 1279 | cancel, screen | copying, folders, llm, pageverify, sites, webresults | - | 18 | 16 |
| pageverify | 233 | - | pagecontrol | - | 1 | 1 |
| panel | 1397 | a11y, agent, assistant, audit, cancel, context, desktop, dictation, handsfree, layla, lifecycle, listen, llm, media, memwatch, orb, parse, paths, ptt, schedules, screen, sites, speech, sysinfo | agentpipes, bridge, contracts, draft, installcap, stt, webresults | - | 2 | 9 |
| parse | 830 | apps, controls, files, layla, schedules, sites, text, webcatalog, webplace | packs, paths | - | 12 | 28 |
| patches | 706 | cancel, devtools, dictation, files, patchfiles, paths, projects | llm | - | 6 | 4 |
| patchfiles | 198 | cancel, files | - | - | 3 | 1 |
| paths | 120 | - | - | - | 36 | 9 |
| perception | 618 | cancel, clicks, dictation, hints, packs, screen | - | - | 2 | 2 |
| planning | 182 | registry | llm | - | 1 | 1 |
| policy | 18 | - | - | - | 1 | 2 |
| procctl | 736 | apps, desktop, packs | memwatch | - | 2 | 2 |
| projectreport | 242 | dictation, extract, files, paths | codehelp, projects | - | 1 | 3 |
| projects | 285 | browse, dictation, files, stt | - | - | 16 | 2 |
| ptt | 1945 | actorschedules, agent, agents, appcatalog, approvals, apps, audit, autopilot, awareness, cancel, choose, contextstore, controls, copying, dictation, everyday, forms, fuzzy, layla, longtask, orchestrator, parse, paths, planning, recipes, report, resume, rewrite, runtime, schedules, sites, supervise, taskstore, text, webcatalog, writing | agentjobs, agentpipes, assistant, autofix, codehelp, fileops, llm, options, projects, termagents | - | 3 | 25 |
| recall | 91 | - | - | - | 2 | 1 |
| recipes | 184 | - | - | - | 2 | 1 |
| recovery | 115 | contracts | - | - | 3 | 1 |
| registry | 1150 | agents, apps, assistant, awareness, browse, clicks, codehelp, commands, contracts, controls, copying, desktop, devtools, dictation, editor, files, fixes, folders, homefiles, llm, makefiles, media, memwatch, menus, organize, packs, pagecontrol, patches, perception, projectreport, projects, recall, report, research, sites, sysinfo, testgen, windows | - | - | 7 | 37 |
| remember | 720 | contextstore, options, packs | codehelp, fileagent, folderpick, pagecontrol, recall, sites | - | 1 | 3 |
| report | 200 | paths | - | - | 11 | 11 |
| research | 131 | - | sites | - | 4 | 2 |
| resultlist | 62 | packs, pagecontrol | - | - | 1 | 0 |
| resume | 69 | paths | - | - | 1 | 1 |
| revision | 34 | - | - | - | 1 | 0 |
| rewrite | 104 | assistant, files | controls, llm, report | - | 1 | 0 |
| runtime | 1261 | approvals, apps, audit, cancel, commands, contextstore, contracts, controls, dictation, files, packs, parse, policy, registry, report, sites, snapshot, task, text | organize, projects, targets, windows | - | 5 | 25 |
| schedules | 1005 | paths | controls | - | 4 | 1 |
| screen | 593 | cancel, desktop, paths | a11y | - | 14 | 17 |
| session | 204 | paths | - | - | 2 | 6 |
| sites | 2368 | apps, cancel, controls, desktop, research, text, webcatalog, writing | memwatch, parse | - | 13 | 6 |
| snapshot | 149 | contracts | - | - | 3 | 1 |
| speech | 284 | cancel | - | - | 3 | 2 |
| stepcheck | 107 | commands, contracts, llm, registry | controls, everyday, ptt, runtime | - | 1 | 2 |
| stt | 187 | paths | - | - | 3 | 2 |
| supervise | 395 | contracts, longtask, parse, recovery, taskstore | llm | - | 1 | 1 |
| sysinfo | 156 | - | - | - | 3 | 1 |
| targets | 225 | contracts | agentjobs, agentpipes, desktop, dictation, folders, keyactions, makefiles, options, pagecontrol, procctl, projects, registry, windows | - | 2 | 1 |
| task | 51 | contracts | - | snapshot | 2 | 10 |
| taskplan | 505 | contracts, packs | llm | - | 3 | 4 |
| taskstore | 471 | contracts, paths, recovery, snapshot | - | - | 4 | 9 |
| termagents | 380 | - | agentjobs, packs | - | 3 | 0 |
| testgen | 104 | files, patches, patchfiles, projects | llm | - | 1 | 0 |
| text | 85 | - | - | - | 18 | 2 |
| visualcheck | 118 | - | - | - | 4 | 1 |
| webcatalog | 501 | packs, pagecontrol | sites | - | 7 | 1 |
| webplace | 430 | appcatalog, apps, packs, pagecontrol, screen, webcatalog | keyactions, sites | - | 3 | 1 |
| webresults | 96 | - | report | - | 3 | 1 |
| windows | 293 | apps, dictation | - | - | 5 | 10 |
| writing | 519 | approvals, desktop, revision, text | - | - | 3 | 1 |
| xping | 199 | - | - | - | 0 | 1 |

## Modules no test file imports directly (8)

__init__, actorschedules, menus, resultlist, revision, rewrite, termagents, testgen

(Direct import only: a test may still exercise such a module through an importer.)
